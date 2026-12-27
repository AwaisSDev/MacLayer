// Objects that are made and forgotten, and some that are kept: in variables, arrays, dictionaries, threads.
import Foundation

final class Holder: NSObject { var text = NSString(string: ""); var list: NSArray = []; var table: NSMutableDictionary = [:] }

let holder = Holder()
var kept: [NSString] = []
let shared = NSMutableArray()
func churn(_ n: Int) -> Int {
    var total = 0
    for i in 0..<n {
        let s = NSString(string: "number \(i) of many")
        let a = NSArray(array: [s, NSNumber(value: i), NSURL(string: "https://example.com/\(i)")!])
        let d = NSDictionary(objects: [a, s], forKeys: ["list" as NSString, "text" as NSString])
        total += (d["list"] as! NSArray).count + (d["text"] as! NSString).length
        if i % 5000 == 0 {
            kept.append(s)
            shared.add(d)
            holder.text = NSString(string: "held \(i)")
            holder.list = a
            holder.table.setObject(a, forKey: s)
        }
    }
    return total
}
print("sum", churn(36_000))
print("kept", kept.map { $0 as String }.joined(separator: ", "))
print("held", holder.text, holder.list, holder.table.count)
for d in shared { print("shared", (d as! NSDictionary)["text"]!, ((d as! NSDictionary)["list"] as! NSArray)[2]) }

/// Copies of Swift's own collections, whose elements nobody but the copy has.
@inline(never) func copies() -> [NSObject] {
    let n = kept.count
    let list = (0..<3).map { "a text of Swift's own, number \($0 + n)" }
    let table = Dictionary(uniqueKeysWithValues: list.map { ($0 + " as a key", $0 + " as a value") })
    let task = Process()
    task.arguments = list.map { $0 + " as an argument" }
    return [(list as NSArray).copy() as! NSObject, (table as NSDictionary).copy() as! NSObject, (Set(list) as NSSet).copy() as! NSObject, task]
}
let copied = copies()
print("sum", churn(14_000))
var room: [String] = []
for i in 0..<2000 { room.append("something else in the same place, \(i)") }
print("copies", copied[0] as! [String], (copied[1] as! [String: String]).sorted { $0.key < $1.key }.map { $0.key + ": " + $0.value },
      (copied[2] as! Set<String>).sorted(), (copied[3] as! Process).arguments!)
