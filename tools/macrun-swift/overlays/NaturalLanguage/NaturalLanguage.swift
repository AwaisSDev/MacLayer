// maclayer's Swift overlay of NaturalLanguage: tokens and languages with Swift's ranges and numbers.
@_exported import NaturalLanguage
import Foundation

extension NLTokenizer {
  private var text: String { return string ?? "" }
  private func swiftRange(_ range: NSRange) -> Range<String.Index> { return Range(range, in: text) ?? text.endIndex..<text.endIndex }

  @nonobjc public func tokenRange(at index: String.Index) -> Range<String.Index> {
    return swiftRange(__tokenRange(at: index.utf16Offset(in: text)))
  }
  @nonobjc public func tokenRange(for range: Range<String.Index>) -> Range<String.Index> {
    return swiftRange(__tokenRange(for: NSRange(range, in: text)))
  }
  @nonobjc public func tokens(for range: Range<String.Index>) -> [Range<String.Index>] {
    let text = self.text
    return __tokens(for: NSRange(range, in: text)).compactMap { Range($0.rangeValue, in: text) }
  }
  @nonobjc public func enumerateTokens(in range: Range<String.Index>, using block: (Range<String.Index>, NLTokenizer.Attributes) -> Bool) {
    let text = self.text
    __enumerateTokens(in: NSRange(range, in: text)) { token, kind, stop in
      if let token = Range(token, in: text), !block(token, kind) { stop.pointee = true }
    }
  }
}

extension NLLanguageRecognizer {
  @nonobjc public func languageHypotheses(withMaximum maxHypotheses: Int) -> [NLLanguage: Double] {
    return __languageHypotheses(withMaximum: maxHypotheses).mapValues { $0.doubleValue }
  }
  @nonobjc public var languageHints: [NLLanguage: Double] {
    get { return __languageHints.mapValues { $0.doubleValue } }
    set { __languageHints = newValue.mapValues { NSNumber(value: $0) } }
  }
}
