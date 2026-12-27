// maclayer's Swift overlay of AppKit: collection views and tables whose contents are given as a list of sections and their items.
import AppKit
import Foundation

public struct NSDiffableDataSourceSnapshot<SectionIdentifierType: Hashable, ItemIdentifierType: Hashable> {
  private struct Part {
    var section: SectionIdentifierType
    var items: [ItemIdentifierType]
  }
  private var parts: [Part] = []
  /// Items whose views are to be made anew, or told what they show.
  internal var renewed: Set<ItemIdentifierType> = []
  private var renewedSections: Set<SectionIdentifierType> = []

  public init() {}

  public var numberOfItems: Int { return parts.reduce(0) { $0 + $1.items.count } }
  public var numberOfSections: Int { return parts.count }
  public var sectionIdentifiers: [SectionIdentifierType] { return parts.map { $0.section } }
  public var itemIdentifiers: [ItemIdentifierType] { return parts.flatMap { $0.items } }
  public var reloadedItemIdentifiers: [ItemIdentifierType] { return itemIdentifiers.filter { renewed.contains($0) } }
  public var reconfiguredItemIdentifiers: [ItemIdentifierType] { return reloadedItemIdentifiers }
  public var reloadedSectionIdentifiers: [SectionIdentifierType] { return sectionIdentifiers.filter { renewedSections.contains($0) } }

  private func place(of section: SectionIdentifierType) -> Int {
    guard let i = parts.firstIndex(where: { $0.section == section }) else { fatalError("There is no section \(section) in the snapshot.") }
    return i
  }
  private func place(of item: ItemIdentifierType) -> (Int, Int)? {
    for (s, part) in parts.enumerated() { if let i = part.items.firstIndex(of: item) { return (s, i) } }
    return nil
  }
  private func known(_ item: ItemIdentifierType) -> (Int, Int) {
    guard let at = place(of: item) else { fatalError("There is no item \(item) in the snapshot.") }
    return at
  }

  public func numberOfItems(inSection identifier: SectionIdentifierType) -> Int { return parts[place(of: identifier)].items.count }
  public func itemIdentifiers(inSection identifier: SectionIdentifierType) -> [ItemIdentifierType] { return parts[place(of: identifier)].items }
  public func sectionIdentifier(containingItem identifier: ItemIdentifierType) -> SectionIdentifierType? {
    return place(of: identifier).map { parts[$0.0].section }
  }
  public func indexOfItem(_ identifier: ItemIdentifierType) -> Int? {
    return place(of: identifier).map { at in parts[..<at.0].reduce(at.1) { $0 + $1.items.count } }
  }
  public func indexOfSection(_ identifier: SectionIdentifierType) -> Int? { return parts.firstIndex { $0.section == identifier } }

  public mutating func appendItems(_ identifiers: [ItemIdentifierType], toSection sectionIdentifier: SectionIdentifierType? = nil) {
    guard let s = sectionIdentifier.map({ place(of: $0) }) ?? (parts.isEmpty ? nil : parts.count - 1) else {
      fatalError("There are no sections in the snapshot yet, so items cannot be added to the last one.")
    }
    parts[s].items += identifiers
  }
  public mutating func insertItems(_ identifiers: [ItemIdentifierType], beforeItem beforeIdentifier: ItemIdentifierType) {
    let (s, i) = known(beforeIdentifier)
    parts[s].items.insert(contentsOf: identifiers, at: i)
  }
  public mutating func insertItems(_ identifiers: [ItemIdentifierType], afterItem afterIdentifier: ItemIdentifierType) {
    let (s, i) = known(afterIdentifier)
    parts[s].items.insert(contentsOf: identifiers, at: i + 1)
  }
  public mutating func deleteItems(_ identifiers: [ItemIdentifierType]) {
    let gone = Set(identifiers)
    for s in parts.indices { parts[s].items.removeAll { gone.contains($0) } }
  }
  public mutating func deleteAllItems() { parts = [] }
  public mutating func moveItem(_ identifier: ItemIdentifierType, beforeItem toIdentifier: ItemIdentifierType) {
    guard identifier != toIdentifier else { return }
    deleteItems([identifier])
    insertItems([identifier], beforeItem: toIdentifier)
  }
  public mutating func moveItem(_ identifier: ItemIdentifierType, afterItem toIdentifier: ItemIdentifierType) {
    guard identifier != toIdentifier else { return }
    deleteItems([identifier])
    insertItems([identifier], afterItem: toIdentifier)
  }
  public mutating func reloadItems(_ identifiers: [ItemIdentifierType]) { renewed.formUnion(identifiers) }
  public mutating func reconfigureItems(_ identifiers: [ItemIdentifierType]) { renewed.formUnion(identifiers) }

  public mutating func appendSections(_ identifiers: [SectionIdentifierType]) { parts += identifiers.map { Part(section: $0, items: []) } }
  public mutating func insertSections(_ identifiers: [SectionIdentifierType], beforeSection toIdentifier: SectionIdentifierType) {
    parts.insert(contentsOf: identifiers.map { Part(section: $0, items: []) }, at: place(of: toIdentifier))
  }
  public mutating func insertSections(_ identifiers: [SectionIdentifierType], afterSection toIdentifier: SectionIdentifierType) {
    parts.insert(contentsOf: identifiers.map { Part(section: $0, items: []) }, at: place(of: toIdentifier) + 1)
  }
  public mutating func deleteSections(_ identifiers: [SectionIdentifierType]) {
    let gone = Set(identifiers)
    parts.removeAll { gone.contains($0.section) }
  }
  public mutating func moveSection(_ identifier: SectionIdentifierType, beforeSection toIdentifier: SectionIdentifierType) {
    guard identifier != toIdentifier else { return }
    let part = parts.remove(at: place(of: identifier))
    parts.insert(part, at: place(of: toIdentifier))
  }
  public mutating func moveSection(_ identifier: SectionIdentifierType, afterSection toIdentifier: SectionIdentifierType) {
    guard identifier != toIdentifier else { return }
    let part = parts.remove(at: place(of: identifier))
    parts.insert(part, at: place(of: toIdentifier) + 1)
  }
  public mutating func reloadSections(_ identifiers: [SectionIdentifierType]) {
    renewedSections.formUnion(identifiers)
    for s in identifiers { renewed.formUnion(itemIdentifiers(inSection: s)) }
  }

  // ---- for the data sources
  internal func items(at section: Int) -> [ItemIdentifierType] { return parts.indices.contains(section) ? parts[section].items : [] }
  internal func path(of item: ItemIdentifierType) -> IndexPath? { return place(of: item).map { IndexPath(item: $0.1, section: $0.0) } }
  internal mutating func settled() {
    renewed = []
    renewedSections = []
  }
}

open class NSCollectionViewDiffableDataSource<SectionIdentifierType: Hashable, ItemIdentifierType: Hashable>: NSObject, NSCollectionViewDataSource {
  public typealias ItemProvider = (_ collectionView: NSCollectionView, _ indexPath: IndexPath, _ itemIdentifier: ItemIdentifierType) -> NSCollectionViewItem?
  public typealias SupplementaryViewProvider = (_ collectionView: NSCollectionView, _ kind: String, _ indexPath: IndexPath) -> (NSView & NSCollectionViewElement)?

  public var supplementaryViewProvider: SupplementaryViewProvider?
  private weak var shown: NSCollectionView?
  private let provider: ItemProvider
  private var now = NSDiffableDataSourceSnapshot<SectionIdentifierType, ItemIdentifierType>()

  public init(collectionView: NSCollectionView, itemProvider: @escaping ItemProvider) {
    shown = collectionView
    provider = itemProvider
    super.init()
    collectionView.dataSource = self
  }

  /// What changed slides nowhere: the view shows the new contents at once, with what was selected still selected.
  open func apply(_ snapshot: NSDiffableDataSourceSnapshot<SectionIdentifierType, ItemIdentifierType>, animatingDifferences: Bool = true,
                  completion: (() -> Void)? = nil) {
    let selected = (shown?.selectionIndexPaths ?? []).compactMap { itemIdentifier(for: $0) }
    now = snapshot
    now.settled()
    if let view = shown {
      view.reloadData()
      let still = Set(selected.compactMap { now.path(of: $0) })
      if view.selectionIndexPaths != still { view.selectionIndexPaths = still }
    }
    completion?()
  }
  open func applySnapshotUsingReloadData(_ snapshot: NSDiffableDataSourceSnapshot<SectionIdentifierType, ItemIdentifierType>,
                                         completion: (() -> Void)? = nil) {
    apply(snapshot, animatingDifferences: false, completion: completion)
  }
  open func snapshot() -> NSDiffableDataSourceSnapshot<SectionIdentifierType, ItemIdentifierType> { return now }
  open func itemIdentifier(for indexPath: IndexPath) -> ItemIdentifierType? {
    guard indexPath.count == 2 else { return nil }
    let items = now.items(at: indexPath.section)
    return items.indices.contains(indexPath.item) ? items[indexPath.item] : nil
  }
  open func indexPath(for itemIdentifier: ItemIdentifierType) -> IndexPath? { return now.path(of: itemIdentifier) }
  open func sectionIdentifier(for index: Int) -> SectionIdentifierType? {
    return now.sectionIdentifiers.indices.contains(index) ? now.sectionIdentifiers[index] : nil
  }
  open func index(for sectionIdentifier: SectionIdentifierType) -> Int? { return now.indexOfSection(sectionIdentifier) }

  @objc(numberOfSectionsInCollectionView:) open func numberOfSections(in collectionView: NSCollectionView) -> Int { return now.numberOfSections }
  @objc open func collectionView(_ collectionView: NSCollectionView, numberOfItemsInSection section: Int) -> Int { return now.items(at: section).count }
  @objc open func collectionView(_ collectionView: NSCollectionView, itemForRepresentedObjectAt indexPath: IndexPath) -> NSCollectionViewItem {
    guard let identifier = itemIdentifier(for: indexPath), let item = provider(collectionView, indexPath, identifier) else {
      fatalError("The item provider gave no item for \(indexPath).")
    }
    return item
  }
  @objc open func collectionView(_ collectionView: NSCollectionView, viewForSupplementaryElementOfKind kind: String, at indexPath: IndexPath) -> NSView {
    return supplementaryViewProvider?(collectionView, kind, indexPath) ?? NSView(frame: .zero)
  }
}

open class NSTableViewDiffableDataSource<SectionIdentifierType: Hashable, ItemIdentifierType: Hashable>: NSObject, NSTableViewDataSource, NSTableViewDelegate {
  public typealias CellProvider = (_ tableView: NSTableView, _ tableColumn: NSTableColumn, _ row: Int, _ identifier: ItemIdentifierType) -> NSView
  public typealias RowProvider = (_ tableView: NSTableView, _ row: Int, _ identifier: AnyHashable) -> NSTableRowView
  public typealias SectionHeaderViewProvider = (_ tableView: NSTableView, _ row: Int, _ section: SectionIdentifierType) -> NSView

  open var rowViewProvider: RowProvider?
  /// With one, every section has a row of its own above its items.
  open var sectionHeaderViewProvider: SectionHeaderViewProvider?
  open var defaultRowAnimation: NSTableView.AnimationOptions = .effectFade
  private weak var shown: NSTableView?
  private let provider: CellProvider
  private var now = NSDiffableDataSourceSnapshot<SectionIdentifierType, ItemIdentifierType>()
  private enum Row {
    case head(SectionIdentifierType), item(ItemIdentifierType)
  }
  private var rows: [Row] = []

  public init(tableView: NSTableView, cellProvider: @escaping CellProvider) {
    shown = tableView
    provider = cellProvider
    super.init()
    tableView.dataSource = self
    if tableView.delegate == nil { tableView.delegate = self }
  }

  open func apply(_ snapshot: NSDiffableDataSourceSnapshot<SectionIdentifierType, ItemIdentifierType>, animatingDifferences: Bool,
                  completion: (() -> Void)? = nil) {
    let selected = (shown?.selectedRowIndexes ?? []).compactMap { itemIdentifier(forRow: $0) }
    now = snapshot
    now.settled()
    rows = now.sectionIdentifiers.flatMap { section -> [Row] in
      (sectionHeaderViewProvider == nil ? [] : [.head(section)]) + now.itemIdentifiers(inSection: section).map { .item($0) }
    }
    if let view = shown {
      view.reloadData()
      let still = IndexSet(selected.compactMap { row(forItemIdentifier: $0) })
      if view.selectedRowIndexes != still { view.selectRowIndexes(still, byExtendingSelection: false) }
    }
    completion?()
  }
  open func snapshot() -> NSDiffableDataSourceSnapshot<SectionIdentifierType, ItemIdentifierType> { return now }
  open func itemIdentifier(forRow row: Int) -> ItemIdentifierType? {
    guard rows.indices.contains(row), case .item(let item) = rows[row] else { return nil }
    return item
  }
  open func row(forItemIdentifier identifier: ItemIdentifierType) -> Int? {
    return rows.firstIndex { if case .item(identifier) = $0 { return true } else { return false } }
  }
  open func sectionIdentifier(forRow row: Int) -> SectionIdentifierType? {
    guard rows.indices.contains(row), case .head(let section) = rows[row] else { return nil }
    return section
  }
  open func row(forSectionIdentifier identifier: SectionIdentifierType) -> Int? {
    return rows.firstIndex { if case .head(identifier) = $0 { return true } else { return false } }
  }

  @objc(numberOfRowsInTableView:) open func numberOfRows(in tableView: NSTableView) -> Int { return rows.count }
  @objc open func tableView(_ tableView: NSTableView, viewFor tableColumn: NSTableColumn?, row: Int) -> NSView? {
    guard rows.indices.contains(row) else { return nil }
    switch rows[row] {
    case .head(let section): return sectionHeaderViewProvider?(tableView, row, section)
    case .item(let item): return (tableColumn ?? tableView.tableColumns.first).map { provider(tableView, $0, row, item) }
    }
  }
  @objc open func tableView(_ tableView: NSTableView, isGroupRow row: Int) -> Bool { return sectionIdentifier(forRow: row) != nil }
  @objc open func tableView(_ tableView: NSTableView, rowViewForRow row: Int) -> NSTableRowView? {
    guard let make = rowViewProvider, rows.indices.contains(row) else { return nil }
    switch rows[row] {
    case .head(let section): return make(tableView, row, AnyHashable(section))
    case .item(let item): return make(tableView, row, AnyHashable(item))
    }
  }
}
