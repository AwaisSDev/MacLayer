// Connections and listeners. The sockets are the host's (maclayer/macrun/nw.py): each has a number there, and says what happens to it
// through one block.
import Dispatch
import Foundation

private enum Event: Int { case ready = 1, data, end, failed, sent, accepted, port, waiting }

/// (kind, bytes, their number or an error's domain, a number)
private typealias Listen = @convention(block) (Int, UnsafeRawPointer?, Int, Int) -> Void

private enum Operation: Int { case connect, listen, send, close, finish, adopt }

@_silgen_name("maclayer_nw")
private func maclayer_nw(_ operation: Int, _ socket: Int, _ bytes: UnsafeRawPointer?, _ count: Int, _ number: Int, _ events: Listen?) -> Int

private func call(_ operation: Operation, _ socket: Int = 0, _ data: Data = Data(), number: Int = 0, events: Listen? = nil) -> Int {
    return data.withUnsafeBytes { maclayer_nw(operation.rawValue, socket, $0.baseAddress, $0.count, number, events) }
}

private func error(_ domain: Int, _ code: Int) -> NWError {
    switch domain {
    case 1: return .dns(Int32(truncatingIfNeeded: code))
    case 2: return .tls(Int32(truncatingIfNeeded: code))
    default: return .posix(POSIXErrorCode(rawValue: Int32(truncatingIfNeeded: code)) ?? .EIO)
    }
}

extension NWEndpoint {
    /// "tcp", a host and a port, or "unix" and a path: how the host is told.
    fileprivate var words: [String]? {
        switch self {
        case .hostPort(let host, let port):
            var name = "\(host)"
            if case .name(let text, _) = host { name = text }
            return [name.split(separator: "%").first.map(String.init) ?? name, "\(port.rawValue)"]
        case .unix(let path): return ["unix", path]
        case .url(let url):
            guard let host = url.host else { return nil }
            return [host, "\(url.port ?? (url.scheme == "https" || url.scheme == "wss" ? 443 : 80))"]
        default: return nil
        }
    }

    fileprivate static func from(_ text: String) -> NWEndpoint? {
        let parts = text.split(separator: "\n", omittingEmptySubsequences: false).map(String.init)
        guard parts.count == 2 else { return nil }
        if parts[0] == "unix" { return .unix(path: parts[1]) }
        return .hostPort(host: Host(parts[0]), port: Port(parts[1]) ?? 0)
    }
}

extension NWParameters {
    fileprivate var isDatagram: Bool { return defaultProtocolStack.transportProtocol is NWProtocolUDP.Options }
    fileprivate var security: NWProtocolTLS.Options? {
        return defaultProtocolStack.applicationProtocols.lazy.compactMap { $0 as? NWProtocolTLS.Options }.first
    }
    fileprivate var webSocket: NWProtocolWebSocket.Options? {
        return defaultProtocolStack.applicationProtocols.lazy.compactMap { $0 as? NWProtocolWebSocket.Options }.first
    }
}

public final class NWConnection: CustomDebugStringConvertible, @unchecked Sendable {
    public enum State: Equatable, Sendable {
        case setup
        case waiting(NWError)
        case preparing
        case ready
        case failed(NWError)
        case cancelled
    }
    public enum SendCompletion {
        case contentProcessed((_ error: NWError?) -> Void)
        case idempotent
    }
    public class ContentContext: @unchecked Sendable {
        public final let identifier: String
        public final let expirationMilliseconds: UInt64
        public final let relativePriority: Double
        public final let isFinal: Bool
        public final let antecedent: ContentContext?
        public let protocolMetadata: [NWProtocolMetadata]
        public init(identifier: String, expiration: UInt64 = 0, priority: Double = 0.5, isFinal: Bool = false, antecedent: ContentContext? = nil,
                    metadata: [NWProtocolMetadata]? = []) {
            self.identifier = identifier
            expirationMilliseconds = expiration
            relativePriority = priority
            self.isFinal = isFinal
            self.antecedent = antecedent
            protocolMetadata = metadata ?? []
        }
        public final func protocolMetadata(definition: NWProtocolDefinition) -> NWProtocolMetadata? {
            return protocolMetadata.first { $0.definition == definition }
        }
        public static let defaultMessage = ContentContext(identifier: "Default message")
        public static let finalMessage = ContentContext(identifier: "Final message", isFinal: true)
        public static let defaultStream = ContentContext(identifier: "Default stream", isFinal: true)
    }

    public let endpoint: NWEndpoint
    public let parameters: NWParameters
    public private(set) var state: State = .setup
    public private(set) var queue: DispatchQueue?
    public var stateUpdateHandler: ((_ state: State) -> Void)?
    public var pathUpdateHandler: ((_ newPath: NWPath) -> Void)?
    public var viabilityUpdateHandler: ((_ isViable: Bool) -> Void)?
    public var betterPathUpdateHandler: ((_ betterPathAvailable: Bool) -> Void)?
    public var currentPath: NWPath? { return state == .ready ? path : nil }
    public var maximumDatagramSize: Int { return parameters.isDatagram ? 1472 : 65535 }

    private var path = NWPath.now
    private var socket: Int
    private let lock = NSRecursiveLock()
    private var arrived = Data(), messages: [Data] = [], ended = false, failure: NWError?
    private struct Reader {
        var least: Int, most: Int, whole: Bool
        var completion: (Data?, ContentContext?, Bool, NWError?) -> Void
    }
    private var readers: [Reader] = []
    private var writers: [Int: (NWError?) -> Void] = [:]
    private var waiting: [() -> Void] = []                       // sends before the connection is there
    private var number = 0
    private var web: WebSocket?, frames: [(Data, ContentContext)] = []

    public init(to endpoint: NWEndpoint, using parameters: NWParameters) {
        self.endpoint = endpoint
        self.parameters = parameters
        socket = 0
        web = parameters.webSocket.map { WebSocket($0, isClient: true) }
    }
    public convenience init(host: NWEndpoint.Host, port: NWEndpoint.Port, using parameters: NWParameters) {
        self.init(to: .hostPort(host: host, port: port), using: parameters)
    }
    /// One a listener accepted.
    fileprivate init(accepted: Int, from endpoint: NWEndpoint, _ parameters: NWParameters) {
        self.endpoint = endpoint
        self.parameters = parameters
        socket = accepted
        web = parameters.webSocket.map { WebSocket($0, isClient: false) }
    }
    deinit { if socket != 0 { _ = call(.close, socket) } }

    public func start(queue: DispatchQueue) {
        lock.lock()
        defer { lock.unlock() }
        guard self.queue == nil else { return }
        self.queue = queue
        become(.preparing)
        let events: Listen = { [weak self] kind, bytes, count, number in
            let data = bytes.map { Data(bytes: $0, count: count) } ?? Data()
            queue.async { self?.happened(kind, data, count, number) }
        }
        if socket != 0 {
            _ = call(.adopt, socket, events: events)
            return
        }
        guard let words = endpoint.words else { return become(.failed(.posix(.EINVAL))) }
        let security = parameters.security
        let said = [parameters.isDatagram ? "udp" : "tcp", security == nil ? "" : "tls", security?.serverName ?? "", security?.anyCertificate == true ? "any" : ""] + words
        socket = call(.connect, 0, Data(said.joined(separator: "\n").utf8), number: tcp?.connectionTimeout ?? 0, events: events)
    }
    private var tcp: NWProtocolTCP.Options? { return parameters.defaultProtocolStack.transportProtocol as? NWProtocolTCP.Options }

    /// (On the connection's queue, or while starting.)
    private func become(_ new: State) {
        guard state != .cancelled, state != new else { return }
        state = new
        guard let handler = stateUpdateHandler, let queue = queue else { return }
        queue.async { handler(new) }
    }

    private func happened(_ kind: Int, _ data: Data, _ count: Int, _ number: Int) {
        lock.lock()
        defer { lock.unlock() }
        switch Event(rawValue: kind) {
        case .ready?:
            path = NWPath(status: .satisfied, local: NWEndpoint.from(String(decoding: data, as: UTF8.self)), remote: endpoint)
            if let web = web { take(web.start(endpoint)) } else { opened() }
        case .data?:
            if let web = web { return take(web.feed(data)) }
            if parameters.isDatagram { messages.append(data) } else { arrived.append(data) }
            answer()
        case .end?:
            if let web = web, !ended {
                guard web.isOpen else { return fail(.posix(.ECONNABORTED)) }
                web.lost(.posix(.ECONNABORTED))
                failure = .posix(.ENODATA)                                            // (a web socket ends with a message that says so)
            }
            ended = true
            answer()
        case .failed?: fail(error(count, number))
        case .sent?: writers.removeValue(forKey: number)?(count == 0 ? nil : error(0, count))
        case .waiting?: become(.waiting(error(count, number)))
        default: break
        }
    }

    private func opened() {
        become(.ready)
        pathUpdateHandler?(path)
        viabilityUpdateHandler?(true)
        let ready = waiting
        waiting = []
        for send in ready { send() }
    }
    private func fail(_ error: NWError) {
        failure = error
        ended = true
        answer()
        let lost = writers.values
        writers = [:]
        waiting = []
        web?.lost(error)
        for writer in lost { writer(error) }
        become(.failed(error))
    }

    /// Does what the web socket says.
    private func take(_ steps: [WebSocket.Step]) {
        for step in steps {
            switch step {
            case .send(let bytes):
                number += 1
                _ = call(.send, socket, bytes, number: number)
            case .open: opened()
            case .message(let data, let metadata):
                frames.append((data, ContentContext(identifier: "WebSocket", metadata: [metadata])))
                answer()
            case .ask(let protocols, let headers):
                guard let (queue, handler) = web?.options.asks else { break }
                queue.async { [weak self] in
                    let response = handler(protocols, headers)
                    self?.queue?.async {
                        guard let self = self else { return }
                        self.lock.lock()
                        defer { self.lock.unlock() }
                        if let web = self.web, self.state != .cancelled { self.take(web.decided(response)) }
                    }
                }
            case .ended:
                failure = .posix(.ENODATA)
                ended = true
                answer()
                _ = call(.finish, socket)
            case .failed(let error):
                fail(error)
                _ = call(.finish, socket)
            }
        }
    }

    /// Gives those who wait for data what there is.
    private func answer() {
        while let reader = readers.first {
            if !frames.isEmpty {
                var (data, context) = frames.removeFirst()
                let rest = Data(data.dropFirst(reader.most))
                data = Data(data.prefix(reader.most))
                if !rest.isEmpty { frames.insert((rest, context), at: 0) }
                readers.removeFirst()
                give(reader, data, context, rest.isEmpty, nil)
                continue
            }
            var out: (Data?, Bool)?
            if parameters.isDatagram {
                if !messages.isEmpty { out = (messages.removeFirst().prefix(reader.most), true) }
            } else if arrived.count >= max(reader.least, 1), !reader.whole {
                let piece = Data(arrived.prefix(reader.most))
                arrived = Data(arrived.dropFirst(piece.count))
                out = (piece, false)
            } else if ended, !arrived.isEmpty {
                let piece = Data(arrived.prefix(reader.most))
                arrived = Data(arrived.dropFirst(piece.count))
                out = (piece, arrived.isEmpty && failure == nil)
            }
            if let (data, whole) = out {
                readers.removeFirst()
                give(reader, data, whole ? (parameters.isDatagram ? .defaultMessage : .defaultStream) : .defaultStream, whole, nil)
            } else if ended {
                readers.removeFirst()
                give(reader, nil, failure == nil ? .defaultStream : nil, failure == nil, failure)
            } else {
                return
            }
        }
    }
    private func give(_ reader: Reader, _ data: Data?, _ context: ContentContext?, _ whole: Bool, _ error: NWError?) {
        queue?.async { reader.completion(data, context, whole, error) }
    }

    private func read(_ reader: Reader) {
        lock.lock()
        defer { lock.unlock() }
        guard queue != nil, state != .cancelled else {
            let completion = reader.completion
            (queue ?? .main).async { completion(nil, nil, false, .posix(.ECANCELED)) }
            return
        }
        readers.append(reader)
        answer()
    }
    public func receive(minimumIncompleteLength: Int, maximumLength: Int,
                        completion: @escaping (_ content: Data?, _ contentContext: ContentContext?, _ isComplete: Bool, _ error: NWError?) -> Void) {
        read(Reader(least: minimumIncompleteLength, most: max(maximumLength, 1), whole: false, completion: completion))
    }
    public func receiveMessage(completion: @escaping (_ completeContent: Data?, _ contentContext: ContentContext?, _ isComplete: Bool, _ error: NWError?) -> Void) {
        read(Reader(least: 1, most: .max, whole: true, completion: completion))
    }

    public func send(content: Data?, contentContext: ContentContext = .defaultMessage, isComplete: Bool = true, completion: SendCompletion) {
        lock.lock()
        defer { lock.unlock() }
        func done(_ error: NWError?) { if case .contentProcessed(let then) = completion { (queue ?? .main).async { then(error) } } }
        if let failure = failure { return done(failure) }
        guard state != .cancelled else { return done(.posix(.ECANCELED)) }
        let now = { [self] in
            number += 1
            let id = number
            writers[id] = done
            var content = content
            if let web = web {
                content = web.sent(content, contentContext.protocolMetadata.lazy.compactMap { $0 as? NWProtocolWebSocket.Metadata }.first, isComplete: isComplete)
                if content == nil {
                    writers.removeValue(forKey: id)
                    return done(.posix(.ENOTCONN))
                }
            }
            if let content = content, !content.isEmpty || parameters.isDatagram {
                _ = call(.send, socket, content, number: id)
            } else {
                writers.removeValue(forKey: id)
                done(nil)
            }
            if contentContext.isFinal, isComplete { _ = call(.finish, socket) }
        }
        if state == .ready { now() } else { waiting.append(now) }
    }

    public func send(discontiguousContent: DispatchData, contentContext: ContentContext = .defaultMessage, isComplete: Bool = true, completion: SendCompletion) {
        send(content: Data(discontiguousContent), contentContext: contentContext, isComplete: isComplete, completion: completion)
    }

    public func batch(_ block: () -> Void) { block() }
    public func cancel() {
        lock.lock()
        defer { lock.unlock() }
        guard state != .cancelled else { return }
        if socket != 0 { _ = call(.close, socket) }
        socket = 0
        let lost = readers
        readers = []
        let unsent = writers.values
        writers = [:]
        waiting = []
        web?.lost(.posix(.ECANCELED))
        for reader in lost { give(reader, nil, nil, false, .posix(.ECANCELED)) }
        for writer in unsent { writer(.posix(.ECANCELED)) }
        become(.cancelled)
        (queue ?? .main).async { [self] in (stateUpdateHandler, pathUpdateHandler, viabilityUpdateHandler) = (nil, nil, nil) }
    }
    public func forceCancel() { cancel() }
    public func cancelCurrentEndpoint() { cancel() }
    public func restart() {}
    public func metadata(definition: NWProtocolDefinition) -> NWProtocolMetadata? {
        guard definition == NWProtocolWebSocket.definition, let web = web, web.isOpen else { return nil }
        let metadata = NWProtocolWebSocket.Metadata(opcode: .binary)
        (metadata.selectedSubprotocol, metadata.additionalServerHeaders) = (web.chosen, web.headers)
        return metadata
    }
    public var debugDescription: String { return "[NWConnection to \(endpoint)]" }
}

open class NWProtocolMetadata: @unchecked Sendable {
    internal let definition: NWProtocolDefinition
    internal init(_ definition: NWProtocolDefinition) { self.definition = definition }
}

public final class NWListener: CustomDebugStringConvertible, @unchecked Sendable {
    public enum State: Equatable, Sendable {
        case setup
        case waiting(NWError)
        case ready
        case failed(NWError)
        case cancelled
    }
    public struct Service: Equatable, CustomDebugStringConvertible, Sendable {
        public var name: String?
        public var type: String
        public var domain: String?
        public var txtRecord: Data?
        public var noAutoRename = false
        public init(name: String? = nil, type: String, domain: String? = nil, txtRecord: Data? = nil) {
            (self.name, self.type, self.domain, self.txtRecord) = (name, type, domain, txtRecord)
        }
        public var debugDescription: String { return "\(name ?? "").\(type)" }
    }
    public enum ServiceRegistrationChange: Equatable, Sendable { case add(NWEndpoint), remove(NWEndpoint) }

    public let parameters: NWParameters
    public private(set) var state: State = .setup
    public private(set) var port: NWEndpoint.Port?
    public private(set) var queue: DispatchQueue?
    public var service: Service?
    public var stateUpdateHandler: ((_ newState: State) -> Void)?
    public var newConnectionHandler: ((_ connection: NWConnection) -> Void)?
    public var serviceRegistrationUpdateHandler: ((_ change: ServiceRegistrationChange) -> Void)?
    public static let InfiniteConnectionLimit = Int.max
    public var newConnectionLimit = NWListener.InfiniteConnectionLimit
    private var socket = 0

    public init(using parameters: NWParameters, on port: NWEndpoint.Port = .any) throws {
        self.parameters = parameters
        self.port = port == .any ? nil : port
    }
    public convenience init(service: Service, using parameters: NWParameters) throws {
        try self.init(using: parameters, on: .any)
        self.service = service
    }
    deinit { if socket != 0 { _ = call(.close, socket) } }

    private func become(_ new: State) {
        guard state != .cancelled, state != new else { return }
        state = new
        guard let handler = stateUpdateHandler, let queue = queue else { return }
        queue.async { handler(new) }
    }
    public func start(queue: DispatchQueue) {
        guard self.queue == nil else { return }
        self.queue = queue
        let events: Listen = { [weak self] kind, bytes, count, number in
            let text = bytes.map { String(decoding: UnsafeRawBufferPointer(start: $0, count: count), as: UTF8.self) } ?? ""
            queue.async { self?.happened(kind, text, count, number) }
        }
        var words = [parameters.acceptLocalOnly ? "127.0.0.1" : "", "\(port?.rawValue ?? 0)"]
        if let local = parameters.requiredLocalEndpoint?.words {
            words = local
            if local[0] != "unix", local[1] == "0", let port = port { words[1] = "\(port.rawValue)" }
        }
        let said = [parameters.isDatagram ? "udp" : "tcp", parameters.security == nil ? "" : "tls", "", ""] + words
        socket = call(.listen, 0, Data(said.joined(separator: "\n").utf8), events: events)
    }
    private func happened(_ kind: Int, _ text: String, _ count: Int, _ number: Int) {
        switch Event(rawValue: kind) {
        case .port?:
            port = NWEndpoint.Port(rawValue: UInt16(truncatingIfNeeded: number))
            become(.ready)
        case .accepted?:
            guard state == .ready, let handler = newConnectionHandler, newConnectionLimit > 0 else {
                _ = call(.close, number)
                return
            }
            if newConnectionLimit != .max { newConnectionLimit -= 1 }
            handler(NWConnection(accepted: number, from: NWEndpoint.from(text) ?? .hostPort(host: "localhost", port: 0), parameters))
        case .failed?: become(.failed(error(count, number)))
        default: break
        }
    }
    public func cancel() {
        if socket != 0 { _ = call(.close, socket) }
        socket = 0
        become(.cancelled)
        (queue ?? .main).async { [self] in (stateUpdateHandler, newConnectionHandler) = (nil, nil) }
    }
    public var debugDescription: String { return "[NWListener on \(port.map { "\($0)" } ?? "any port")]" }
}
