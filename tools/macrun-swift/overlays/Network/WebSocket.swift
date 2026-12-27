// Web sockets (RFC 6455): the opening handshake and the frames, over what NWConnection carries.
import Dispatch
import Foundation

public class NWProtocolWebSocket {
    public static let definition = NWProtocolDefinition(name: "websocket")

    public enum Opcode: Equatable, Hashable, Sendable {
        case cont, text, binary, close, ping, pong

        fileprivate init?(number: UInt8) {
            switch number {
            case 0: self = .cont
            case 1: self = .text
            case 2: self = .binary
            case 8: self = .close
            case 9: self = .ping
            case 10: self = .pong
            default: return nil
            }
        }
        fileprivate var number: UInt8 {
            switch self {
            case .cont: return 0
            case .text: return 1
            case .binary: return 2
            case .close: return 8
            case .ping: return 9
            case .pong: return 10
            }
        }
        fileprivate var isControl: Bool { return number >= 8 }
    }

    public enum CloseCode: Equatable, Sendable {
        public enum Defined: UInt16, Sendable {
            case normalClosure = 1000
            case goingAway = 1001
            case protocolError = 1002
            case unsupportedData = 1003
            case noStatusReceived = 1005
            case abnormalClosure = 1006
            case invalidFramePayloadData = 1007
            case policyViolation = 1008
            case messageTooBig = 1009
            case mandatoryExtension = 1010
            case internalServerError = 1011
            case tlsHandshake = 1015
        }
        case protocolCode(Defined)
        case applicationCode(UInt16)
        case privateCode(UInt16)

        fileprivate init(number: UInt16) {
            if let known = Defined(rawValue: number) { self = .protocolCode(known) } else { self = number < 4000 ? .applicationCode(number) : .privateCode(number) }
        }
        fileprivate var number: UInt16 {
            switch self {
            case .protocolCode(let code): return code.rawValue
            case .applicationCode(let code), .privateCode(let code): return code
            }
        }
    }

    public enum Version: Equatable, Sendable { case version13 }

    public struct Response: Sendable {
        public enum Status: Equatable, Sendable { case accept, reject }
        public let status: Status
        public let subprotocol: String?
        public let additionalHeaders: [(name: String, value: String)]?
        public init(status: Status, subprotocol: String?, additionalHeaders: [(name: String, value: String)]? = nil) {
            (self.status, self.subprotocol, self.additionalHeaders) = (status, subprotocol, additionalHeaders)
        }
    }

    public class Options: NWProtocolOptions {
        public var autoReplyPing = false
        public var skipHandshake = false
        public var maximumMessageSize = 0
        internal var protocols: [String] = []
        internal var headers: [(name: String, value: String)] = []
        internal var asks: (queue: DispatchQueue, handler: ([String], [(name: String, value: String)]) -> Response)?
        public init(_ version: Version = .version13) { super.init() }
        public func setAdditionalHeaders(_ headers: [(name: String, value: String)]) { self.headers = headers }
        public func setSubprotocols(_ subprotocols: [String]) { protocols = subprotocols }
        public func setClientRequestHandler(_ queue: DispatchQueue,
                                            handler: @escaping (_ subprotocols: [String], _ additionalHeaders: [(name: String, value: String)]) -> Response) {
            asks = (queue, handler)
        }
    }

    public class Metadata: NWProtocolMetadata, @unchecked Sendable {
        public final let opcode: Opcode
        public final var closeCode: CloseCode = .protocolCode(.normalClosure)
        public final internal(set) var selectedSubprotocol: String?
        public final internal(set) var additionalServerHeaders: [(name: String, value: String)]?
        internal final var pong: (queue: DispatchQueue, handler: (NWError?) -> Void)?
        public init(opcode: Opcode) {
            self.opcode = opcode
            super.init(NWProtocolWebSocket.definition)
        }
        public final func setPongHandler(_ queue: DispatchQueue, handler: @escaping (_ error: NWError?) -> Void) { pong = (queue, handler) }
    }
}

/// One end of a web socket. It is given the bytes that arrive, and says what is to happen; it has no lock and no queue of its own.
internal final class WebSocket {
    enum Step {
        case send(Data)
        case open
        case message(Data, NWProtocolWebSocket.Metadata)
        case ask([String], [(name: String, value: String)])
        case ended
        case failed(NWError)
    }
    private enum Stage { case handshake, asking, open, over }

    let options: NWProtocolWebSocket.Options
    let isClient: Bool
    private(set) var chosen: String?
    private(set) var headers: [(name: String, value: String)] = []
    private var stage = Stage.handshake
    private var arrived: [UInt8] = []
    private var key = "", opcode: NWProtocolWebSocket.Opcode?, message = Data()
    private var sending = false, closed = false
    private var pongs: [(payload: Data, queue: DispatchQueue, handler: (NWError?) -> Void)] = []

    init(_ options: NWProtocolWebSocket.Options, isClient: Bool) {
        self.options = options
        self.isClient = isClient
    }
    var isOpen: Bool { return stage == .open }

    /// The transport is there.
    func start(_ endpoint: NWEndpoint) -> [Step] {
        if options.skipHandshake {
            stage = .open
            return [.open]
        }
        guard isClient else { return [] }
        key = Data((0..<16).map { _ in UInt8.random(in: 0...255) }).base64EncodedString()
        var path = "/", host = endpoint.debugDescription
        switch endpoint {
        case .url(let url):
            let parts = URLComponents(url: url, resolvingAgainstBaseURL: true)
            path = (parts?.percentEncodedPath).flatMap { $0.isEmpty ? nil : $0 } ?? "/"
            if let query = parts?.percentEncodedQuery { path += "?" + query }
            host = (url.host ?? "") + (url.port.map { ":\($0)" } ?? "")
        case .unix: host = "localhost"
        default: break
        }
        var lines = ["GET \(path) HTTP/1.1", "Host: \(host)", "Upgrade: websocket", "Connection: Upgrade", "Sec-WebSocket-Key: \(key)", "Sec-WebSocket-Version: 13"]
        if !options.protocols.isEmpty { lines.append("Sec-WebSocket-Protocol: " + options.protocols.joined(separator: ", ")) }
        lines += options.headers.map { "\($0.name): \($0.value)" }
        return [.send(WebSocket.text(lines))]
    }

    func feed(_ data: Data) -> [Step] {
        arrived.append(contentsOf: data)
        var steps: [Step] = []
        if stage == .handshake { steps = shake() }
        if stage == .open { steps += frames() }
        return steps
    }

    /// What the program's handler said about a client.
    func decided(_ response: NWProtocolWebSocket.Response) -> [Step] {
        guard stage == .asking else { return [] }
        return accept(response) + (stage == .open ? frames() : [])
    }

    private static func text(_ lines: [String]) -> Data { return Data((lines.joined(separator: "\r\n") + "\r\n\r\n").utf8) }
    private func refuse(_ status: String) -> [Step] {
        stage = .over
        let answer: [Step] = isClient ? [] : [.send(WebSocket.text(["HTTP/1.1 \(status)", "Connection: close", "Content-Length: 0"]))]
        return answer + [.failed(.posix(.ECONNABORTED))]
    }

    private func shake() -> [Step] {
        guard let end = arrived.indices.first(where: { $0 >= 3 && arrived[$0] == 10 && arrived[$0 - 1] == 13 && arrived[$0 - 2] == 10 && arrived[$0 - 3] == 13 }) else {
            return arrived.count > 65536 ? refuse("431 Request Header Fields Too Large") : []
        }
        var lines = String(decoding: arrived[..<end], as: UTF8.self).components(separatedBy: "\r\n").filter { !$0.isEmpty }
        arrived.removeFirst(end + 1)
        let first = lines.isEmpty ? [] : lines.removeFirst().split(separator: " ").map(String.init)
        var own: [String: String] = [:], others: [(name: String, value: String)] = []
        for line in lines {
            guard let colon = line.firstIndex(of: ":") else { continue }
            let name = String(line[..<colon]), value = line[line.index(after: colon)...].trimmingCharacters(in: .whitespaces), low = name.lowercased()
            if ["upgrade", "connection"].contains(low) || low.hasPrefix("sec-websocket-") {
                own[low] = own[low].map { $0 + ", " + value } ?? value
            } else {
                others.append((name, value))
            }
        }
        func says(_ header: String, _ word: String) -> Bool {
            return (own[header] ?? "").lowercased().split(separator: ",").contains { $0.trimmingCharacters(in: .whitespaces) == word }
        }
        let upgrades = says("upgrade", "websocket") && says("connection", "upgrade")
        let named = (own["sec-websocket-protocol"] ?? "").split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }
        if isClient {
            guard first.count > 1, first[1] == "101", upgrades, own["sec-websocket-accept"] == WebSocket.answer(to: key), own["sec-websocket-extensions"] == nil,
                  named.allSatisfy(options.protocols.contains) else { return refuse("") }
            (chosen, headers, stage) = (named.first, others, .open)
            return [.open]
        }
        guard first.count == 3, first[0] == "GET", upgrades, let key = own["sec-websocket-key"] else { return refuse("400 Bad Request") }
        guard own["sec-websocket-version"] == "13" else { return refuse("426 Upgrade Required") }
        self.key = key
        if options.asks != nil {
            stage = .asking
            return [.ask(named, others)]
        }
        return accept(.init(status: .accept, subprotocol: options.protocols.first(where: named.contains)))
    }

    private func accept(_ response: NWProtocolWebSocket.Response) -> [Step] {
        guard response.status == .accept else { return refuse("403 Forbidden") }
        var lines = ["HTTP/1.1 101 Switching Protocols", "Upgrade: websocket", "Connection: Upgrade", "Sec-WebSocket-Accept: \(WebSocket.answer(to: key))"]
        chosen = response.subprotocol
        if let chosen = chosen { lines.append("Sec-WebSocket-Protocol: \(chosen)") }
        lines += (options.headers + (response.additionalHeaders ?? [])).map { "\($0.name): \($0.value)" }
        stage = .open
        return [.send(WebSocket.text(lines)), .open]
    }

    // ------------------------------------------------------------------------ frames

    private func end(_ code: NWProtocolWebSocket.CloseCode.Defined, _ error: POSIXErrorCode) -> [Step] {
        stage = .over
        let told: [Step] = closed ? [] : [.send(frame(.close, Data([UInt8(code.rawValue >> 8), UInt8(code.rawValue & 255)]), true))]
        closed = true
        return told + [.failed(.posix(error))]
    }

    private func frames() -> [Step] {
        var steps: [Step] = [], at = 0
        defer { arrived.removeFirst(min(at, arrived.count)) }
        while stage == .open, arrived.count - at >= 2 {
            let first = arrived[at], second = arrived[at + 1], masked = second & 0x80 != 0
            var size = Int(second & 0x7F), start = at + 2
            let more = size == 126 ? 2 : size == 127 ? 8 : 0
            guard first & 0x70 == 0, let code = NWProtocolWebSocket.Opcode(number: first & 15), masked != isClient, !code.isControl || first & 0x80 != 0 && more == 0 else {
                return steps + end(.protocolError, .EPROTO)
            }
            guard arrived.count >= start + more else { break }
            if more > 0 {
                let long = arrived[start..<start + more].reduce(UInt64(0)) { $0 << 8 | UInt64($1) }
                guard long < 1 << 40 else { return steps + end(.messageTooBig, .EMSGSIZE) }
                size = Int(long)
            }
            start += more
            if options.maximumMessageSize > 0, size + (code.isControl ? 0 : message.count) > options.maximumMessageSize { return steps + end(.messageTooBig, .EMSGSIZE) }
            guard arrived.count >= start + (masked ? 4 : 0) + size else { break }
            let mask = masked ? Array(arrived[start..<start + 4]) : [0, 0, 0, 0]
            start += masked ? 4 : 0
            var bytes = Array(arrived[start..<start + size])
            if masked { for i in bytes.indices { bytes[i] ^= mask[i & 3] } }
            at = start + size
            steps += frame(code, Data(bytes), last: first & 0x80 != 0)
        }
        return steps
    }

    private func frame(_ code: NWProtocolWebSocket.Opcode, _ data: Data, last: Bool) -> [Step] {
        switch code {
        case .ping where options.autoReplyPing: return closed ? [] : [.send(frame(.pong, data, true))]
        case .pong:
            if let i = pongs.firstIndex(where: { $0.payload == data }) {
                for pong in pongs[...i] { pong.queue.async { pong.handler(nil) } }          // (one answer may be for several)
                pongs.removeFirst(i + 1)
                return []
            }
            return [.message(data, .init(opcode: .pong))]
        case .ping: return [.message(data, .init(opcode: .ping))]
        case .close:
            guard data.count != 1 else { return end(.protocolError, .EPROTO) }
            let metadata = NWProtocolWebSocket.Metadata(opcode: .close), bytes = [UInt8](data)
            metadata.closeCode = bytes.isEmpty ? .protocolCode(.noStatusReceived) : .init(number: UInt16(bytes[0]) << 8 | UInt16(bytes[1]))
            stage = .over
            let told: [Step] = closed ? [] : [.send(frame(.close, data.prefix(2), true))]
            closed = true
            return told + [.message(data.dropFirst(2), metadata), .ended]
        case .cont where opcode == nil: return end(.protocolError, .EPROTO)
        case .text where opcode != nil, .binary where opcode != nil: return end(.protocolError, .EPROTO)
        case .text, .binary: opcode = code
        case .cont: break
        }
        message.append(data)
        guard last, let kind = opcode else { return [] }
        let whole = message
        (opcode, message) = (nil, Data())
        if kind == .text, String(validatingUTF8: whole.map { CChar(bitPattern: $0) }.filter { $0 != 0 } + [0]) == nil { return end(.invalidFramePayloadData, .EPROTO) }
        return [.message(whole, .init(opcode: kind))]
    }

    /// The bytes of what the program sends (nil: nothing may be sent any more).
    func sent(_ content: Data?, _ metadata: NWProtocolWebSocket.Metadata?, isComplete: Bool) -> Data? {
        guard !closed else { return nil }
        guard content != nil || metadata != nil else { return Data() }
        var data = content ?? Data()
        let kind = metadata?.opcode ?? .binary
        if kind.isControl {
            if kind == .close {
                let code = (metadata?.closeCode ?? .protocolCode(.normalClosure)).number
                data = code == 1005 ? Data() : Data([UInt8(code >> 8), UInt8(code & 255)]) + data
                closed = true
            }
            if kind == .ping, let pong = metadata?.pong { pongs.append((data, pong.queue, pong.handler)) }
            return frame(kind, data.prefix(125), true)
        }
        defer { sending = !isComplete }
        return frame(sending ? .cont : kind, data, isComplete)
    }

    func lost(_ error: NWError) {
        for pong in pongs { pong.queue.async { pong.handler(error) } }
        pongs = []
    }

    private func frame(_ code: NWProtocolWebSocket.Opcode, _ data: Data, _ last: Bool) -> Data {
        var out = Data([(last ? 0x80 : 0) | code.number])
        let mark: UInt8 = isClient ? 0x80 : 0, n = data.count
        if n < 126 {
            out.append(mark | UInt8(n))
        } else {
            let size = n < 65536 ? 2 : 8
            out.append(mark | (size == 2 ? 126 : 127))
            for i in (0..<size).reversed() { out.append(UInt8(truncatingIfNeeded: n >> (8 * i))) }
        }
        guard isClient else { return out + data }
        let mask = (0..<4).map { _ in UInt8.random(in: 0...255) }
        var bytes = [UInt8](data)
        for i in bytes.indices { bytes[i] ^= mask[i & 3] }
        return out + mask + bytes
    }

    // ------------------------------------------------------------------------ Sec-WebSocket-Accept

    static func answer(to key: String) -> String { return sha1([UInt8]((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").utf8)).base64EncodedString() }

    private static func sha1(_ message: [UInt8]) -> Data {
        var h: [UInt32] = [0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0], bytes = message + [0x80]
        while bytes.count % 64 != 56 { bytes.append(0) }
        for i in (0..<8).reversed() { bytes.append(UInt8(truncatingIfNeeded: (message.count * 8) >> (8 * i))) }
        func turned(_ x: UInt32, _ n: UInt32) -> UInt32 { return x << n | x >> (32 - n) }
        for block in stride(from: 0, to: bytes.count, by: 64) {
            var w = (0..<16).map { i in bytes[block + 4 * i..<block + 4 * i + 4].reduce(UInt32(0)) { $0 << 8 | UInt32($1) } }
            for i in 16..<80 { w.append(turned(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1)) }
            var (a, b, c, d, e) = (h[0], h[1], h[2], h[3], h[4])
            for i in 0..<80 {
                let (f, k): (UInt32, UInt32)
                switch i / 20 {
                case 0: (f, k) = (b & c | ~b & d, 0x5A827999)
                case 1: (f, k) = (b ^ c ^ d, 0x6ED9EBA1)
                case 2: (f, k) = (b & c | b & d | c & d, 0x8F1BBCDC)
                default: (f, k) = (b ^ c ^ d, 0xCA62C1D6)
                }
                (a, b, c, d, e) = (turned(a, 5) &+ f &+ e &+ k &+ w[i], a, turned(b, 30), c, d)
            }
            h = [h[0] &+ a, h[1] &+ b, h[2] &+ c, h[3] &+ d, h[4] &+ e]
        }
        return Data(h.flatMap { word in (0..<4).reversed().map { UInt8(truncatingIfNeeded: word >> (8 * $0)) } })
    }
}
