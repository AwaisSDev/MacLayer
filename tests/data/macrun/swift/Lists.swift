// Collection views and tables with diffable data sources, attributes of AppKit in attributed strings, tokens and languages, measurements.
import AppKit
import Foundation
import NaturalLanguage

final class Fruit: NSCollectionViewItem {
  override func loadView() { view = NSView(frame: NSRect(x: 0, y: 0, width: 40, height: 20)) }
}

func lists() {
  let name = NSUserInterfaceItemIdentifier("fruit")
  let layout = NSCollectionViewFlowLayout()
  layout.itemSize = NSSize(width: 40, height: 20)
  let view = NSCollectionView(frame: NSRect(x: 0, y: 0, width: 200, height: 200))
  view.collectionViewLayout = layout
  let window = NSWindow(contentRect: view.frame, styleMask: [.titled], backing: .buffered, defer: false)
  window.contentView!.addSubview(view)
  window.orderFront(nil)
  view.isSelectable = true
  view.register(Fruit.self, forItemWithIdentifier: name)
  var asked = Set<String>()
  let source = NSCollectionViewDiffableDataSource<Int, String>(collectionView: view) { view, path, fruit in
    asked.insert("\(fruit) \(path.section).\(path.item)")
    let item = view.makeItem(withIdentifier: name, for: path)
    item.representedObject = fruit
    return item
  }
  var now = NSDiffableDataSourceSnapshot<Int, String>()
  now.appendSections([1, 2])
  now.appendItems(["apple", "pear"], toSection: 1)
  now.appendItems(["plum"])
  source.apply(now, animatingDifferences: false)
  view.layoutSubtreeIfNeeded()
  view.displayIfNeeded()
  print("shown", asked.sorted(), view.numberOfSections, view.numberOfItems(inSection: 0))
  view.selectionIndexPaths = [IndexPath(item: 1, section: 0)]
  now = source.snapshot()
  now.insertItems(["fig"], beforeItem: "apple")
  now.deleteItems(["plum"])
  now.moveSection(2, beforeSection: 1)
  source.apply(now, animatingDifferences: true) { print("applied") }
  print("then", source.snapshot().itemIdentifiers, source.indexPath(for: "pear")!, view.selectionIndexPaths == [IndexPath(item: 2, section: 1)],
        source.itemIdentifier(for: IndexPath(item: 0, section: 1)) ?? "none", source.indexPath(for: "plum") == nil)

  let table = NSTableView(frame: NSRect(x: 0, y: 0, width: 100, height: 200))
  table.addTableColumn(NSTableColumn(identifier: NSUserInterfaceItemIdentifier("one")))
  let rows = NSTableViewDiffableDataSource<String, Int>(tableView: table) { _, _, _, number in NSTextField(labelWithString: "\(number)") }
  rows.sectionHeaderViewProvider = { _, _, section in NSTextField(labelWithString: section) }
  var numbers = NSDiffableDataSourceSnapshot<String, Int>()
  numbers.appendSections(["odd", "even"])
  numbers.appendItems([1, 3], toSection: "odd")
  numbers.appendItems([2], toSection: "even")
  rows.apply(numbers, animatingDifferences: false)
  let shown = (0..<table.numberOfRows).map { (table.view(atColumn: 0, row: $0, makeIfNecessary: true) as? NSTextField)?.stringValue ?? "?" }
  print("rows", shown, rows.row(forItemIdentifier: 2)!, rows.sectionIdentifier(forRow: 0)!)
}

func texts() throws {
  var text = AttributedString("red and big")
  let red = text.range(of: "red")!, big = text.range(of: "big")!
  text[red].foregroundColor = NSColor.red
  text[big].appKit.font = NSFont.systemFont(ofSize: 24)
  text[big].appKit.underlineStyle = .single
  let old = try NSAttributedString(text, including: \.appKit)
  print("attributes", (old.attribute(.foregroundColor, at: 0, effectiveRange: nil) as? NSColor) == .red,
        (old.attribute(.font, at: 8, effectiveRange: nil) as? NSFont)?.pointSize ?? 0, old.attribute(.underlineStyle, at: 8, effectiveRange: nil) as? Int ?? 0)
  let back = try AttributedString(old, including: \.appKit)
  print("and back", back.runs.count, back[back.range(of: "big")!].appKit.underlineStyle == .single)
}

func languages() {
  let words = NLTokenizer(unit: .word), text = "Hello 👋🏽, it's 3.14 o'clock. Größe? 日本"
  words.string = text
  print("words", words.tokens(for: text.startIndex..<text.endIndex).map { String(text[$0]) })
  var kinds: [UInt] = []
  words.enumerateTokens(in: text.startIndex..<text.endIndex) { _, kind in
    kinds.append(kind.rawValue)
    return kinds.count < 5
  }
  print("kinds", kinds, text[words.tokenRange(at: text.index(text.startIndex, offsetBy: 9))])
  let sentences = NLTokenizer(unit: .sentence)
  sentences.string = text
  print("sentences", sentences.tokens(for: text.startIndex..<text.endIndex).count)
  print("languages", ["Where is the library?", "Wo ist denn die Bibliothek?", "Où est la bibliothèque ?", "図書館はどこですか", "Где здесь библиотека?"].map {
    NLLanguageRecognizer.dominantLanguage(for: $0)?.rawValue ?? "?"
  }, NLLanguageRecognizer.dominantLanguage(for: "42") == nil)
  let r = NLLanguageRecognizer()
  r.languageConstraints = [.german, .french]
  r.processString("Danke für die Blumen")
  print("only", r.dominantLanguage == .german, r.languageHypotheses(withMaximum: 5).count)
}

func measures() {
  let us = Locale(identifier: "en_US"), de = Locale(identifier: "de_DE"), warm = Measurement(value: 21.5, unit: UnitTemperature.celsius)
  print("system", us.measurementSystem == .us, de.measurementSystem == .metric, UnitTemperature(forLocale: us).symbol, UnitLength(forLocale: de).symbol)
  print("warm", warm.formatted(.measurement(width: .abbreviated).locale(us)), warm.formatted(.measurement(width: .narrow, usage: .asProvided).locale(us)),
        warm.formatted(.measurement(width: .wide).locale(us)),
        warm.formatted(.measurement(width: .abbreviated, usage: .weather, hidesScaleName: true, numberFormatStyle: .number.precision(.fractionLength(1))).locale(de)))
  let far = Measurement(value: 5000, unit: UnitLength.meters)
  print("far", far.formatted(.measurement(width: .abbreviated, usage: .road).locale(us)), far.formatted(.measurement(width: .wide).locale(Locale(identifier: "en_CA"))),
        far.formatted(.measurement(width: .abbreviated, usage: .asProvided).locale(us)))
  func value(_ text: String, _ args: CVarArg...) -> Any { NSExpression(format: text, argumentArray: args).expressionValue(with: ["n": 5], context: nil) ?? "none" }
  print("expression", NSExpression(format: "%d * 3 + %@", 4, NSNumber(value: 2)).expressionValue(with: nil, context: nil) ?? "none",
        value("1 + 2 * 3 - 4"), value("(1 + 2) * -3"), value("10 / 4"), value("10 / 4.0"), value("2 ** 3 ** 2"), value("n-1"), value("sum({1, n, 2.5})"),
        value("sqrt(16) + abs(-2)"), value("add:to:(%@, 1)", 6), value("5 -3"))
  print("written", NSExpression(format: "(a + 2) * 3 - max({b, 1})").description,
        NSPredicate(format: "(n + %d) * 2 == 12 AND n > %d", 1, 4).evaluate(with: ["n": 5]))
  print("cache", URLCache(memoryCapacity: 1000, diskCapacity: 2000, directory: nil).memoryCapacity)
}

_ = NSApplication.shared
lists()
try texts()
languages()
measures()
