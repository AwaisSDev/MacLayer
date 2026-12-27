// Web sockets of the Network framework: a server and its clients, one of which speaks the protocol byte by byte.
import Dispatch
import Foundation
import Network

typealias WS = NWProtocolWebSocket
nonisolated(unsafe) let queue = DispatchQueue(label: "net")
nonisolated(unsafe) var held: [AnyObject] = []

func parameters(_ change: (WS.Options) -> Void = { _ in }) -> NWParameters {
  let p = NWParameters.tcp, options = WS.Options()
  options.autoReplyPing = true
  change(options)
  p.defaultProtocolStack.applicationProtocols.insert(options, at: 0)
  return p
}

func text(_ s: String) -> NWConnection.ContentContext { return .init(identifier: "text", metadata: [WS.Metadata(opcode: .text)]) }

func serve(_ c: NWConnection) {
  c.receiveMessage { data, context, whole, error in
    let said = context?.protocolMetadata(definition: WS.definition) as? WS.Metadata
    if said?.opcode == .close { print("server: closed", said!.closeCode, String(decoding: data ?? Data(), as: UTF8.self)) }
    if let data, let said, said.opcode == .text || said.opcode == .binary {
      let answer = Data("\(said.opcode) \(data.count) \(whole) ".utf8) + data.prefix(12)
      c.send(content: answer, contentContext: text("answer"), completion: .contentProcessed { _ in })
    }
    if error == nil { serve(c) }
  }
}

func client(_ port: NWEndpoint.Port) async {
  await withCheckedContinuation { (done: CheckedContinuation<Void, Never>) in
    let c = NWConnection(to: .url(URL(string: "ws://127.0.0.1:\(port.rawValue)/raycast?a=1")!), using: parameters {
      $0.setSubprotocols(["one", "two"])
      $0.setAdditionalHeaders([("X-Who", "me")])
    })
    held.append(c)
    c.stateUpdateHandler = { state in
      print("client:", state)
      guard state == .ready else { return }
      let agreed = c.metadata(definition: WS.definition) as? WS.Metadata
      print("client: agreed", agreed?.selectedSubprotocol ?? "-", agreed?.additionalServerHeaders?.map { "\($0.name)=\($0.value)" } ?? [])
    }
    c.start(queue: queue)
    c.send(content: Data("hello".utf8), contentContext: text("a"), completion: .contentProcessed { _ in })
    c.send(content: Data("in ".utf8), contentContext: text("b"), isComplete: false, completion: .idempotent)
    c.send(content: Data("parts".utf8), contentContext: text("b"), completion: .idempotent)
    c.send(content: Data(repeating: 120, count: 70000), completion: .idempotent)
    var left = 3
    func next() {
      c.receiveMessage { data, _, whole, _ in
        print("client: got", String(decoding: data ?? Data(), as: UTF8.self), whole)
        left -= 1
        if left > 0 { return next() }
        let ping = WS.Metadata(opcode: .ping)
        ping.setPongHandler(queue) { error in
          print("client: pong", error == nil)
          let close = WS.Metadata(opcode: .close)
          close.closeCode = .privateCode(4001)
          c.send(content: Data("bye".utf8), contentContext: .init(identifier: "close", metadata: [close]), completion: .contentProcessed { _ in })
          c.receiveMessage { _, context, _, _ in
            print("client: closed", (context?.protocolMetadata.first as? WS.Metadata)?.closeCode as Any)
            c.receiveMessage { data, _, _, error in
              print("client: then", data == nil, error == .posix(.ENODATA))
              c.cancel()
              done.resume()
            }
          }
        }
        c.send(content: Data("?".utf8), contentContext: .init(identifier: "ping", metadata: [ping]), completion: .idempotent)
      }
    }
    next()
  }
}

/// The example of RFC 6455 (1.3, 5.7), and a request the server's handler refuses.
func bytes(_ port: NWEndpoint.Port, _ who: String) async {
  await withCheckedContinuation { (done: CheckedContinuation<Void, Never>) in
    let c = NWConnection(host: "127.0.0.1", port: port, using: .tcp)
    held.append(c)
    c.start(queue: queue)
    c.send(content: Data(("GET /chat HTTP/1.1\r\nHost: server.example.com\r\nUpgrade: websocket\r\nConnection: keep-alive, Upgrade\r\nX-Who: \(who)\r\n"
      + "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n").utf8) + Data([0x81, 0x85, 0x37, 0xfa, 0x21, 0x3d, 0x7f, 0x9f, 0x4d, 0x51, 0x58]),
      completion: .contentProcessed { _ in })
    var all = Data()
    func more() {
      c.receive(minimumIncompleteLength: 1, maximumLength: 10000) { data, _, end, _ in
        all += data ?? Data()
        if !end, data != nil, all.last != UInt8(ascii: "o") { return more() }
        let head = all.range(of: Data("\r\n\r\n".utf8))!
        let lines = String(decoding: all[..<head.lowerBound], as: UTF8.self).components(separatedBy: "\r\n")
        print("bytes:", lines[0], lines.filter { $0.hasPrefix("Sec-") }, Array(all[head.upperBound...].prefix(2)))
        c.cancel()
        done.resume()
      }
    }
    more()
  }
}

let listener = try NWListener(using: parameters {
  $0.setClientRequestHandler(queue) { protocols, headers in
    let who = headers.first { $0.name == "X-Who" }?.value ?? "-"
    print("server: asked", protocols, who)
    return .init(status: who == "stranger" ? .reject : .accept, subprotocol: protocols.last, additionalHeaders: [("X-Server", "here")])
  }
}, on: .any)
listener.newConnectionHandler = { c in held.append(c); c.start(queue: queue); serve(c) }
let port = await withCheckedContinuation { (ready: CheckedContinuation<NWEndpoint.Port, Never>) in
  listener.stateUpdateHandler = { if $0 == .ready { ready.resume(returning: listener.port!) } }
  listener.start(queue: queue)
}
await client(port)
await bytes(port, "example")
await bytes(port, "stranger")
listener.cancel()
