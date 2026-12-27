// maclayer's Swift overlay of AppKit: the attributes of texts that AppKit draws, for AttributedString.
import AppKit
import Foundation

extension AttributeScopes {
  public var appKit: AppKitAttributes.Type { return AppKitAttributes.self }

  public struct AppKitAttributes: AttributeScope {
    public let font: FontAttribute
    public let foregroundColor: ForegroundColorAttribute
    public let backgroundColor: BackgroundColorAttribute
    public let strikethroughColor: StrikethroughColorAttribute
    public let underlineColor: UnderlineColorAttribute
    public let strokeColor: StrokeColorAttribute
    public let paragraphStyle: ParagraphStyleAttribute
    public let shadow: ShadowAttribute
    public let attachment: AttachmentAttribute
    public let glyphInfo: GlyphInfoAttribute
    public let cursor: CursorAttribute
    public let kern: KernAttribute
    public let tracking: TrackingAttribute
    public let strokeWidth: StrokeWidthAttribute
    public let baselineOffset: BaselineOffsetAttribute
    public let obliqueness: ObliquenessAttribute
    public let expansion: ExpansionAttribute
    public let ligature: LigatureAttribute
    public let superscript: SuperscriptAttribute
    public let markedClauseSegment: MarkedClauseSegmentAttribute
    public let toolTip: ToolTipAttribute
    public let textEffect: TextEffectAttribute
    public let strikethroughStyle: StrikethroughStyleAttribute
    public let underlineStyle: UnderlineStyleAttribute
    public let foundation: FoundationAttributes

    public enum FontAttribute: AttributedStringKey {
      public typealias Value = NSFont
      public static let name = "NSFont"
    }
    public enum ForegroundColorAttribute: AttributedStringKey {
      public typealias Value = NSColor
      public static let name = "NSColor"
    }
    public enum BackgroundColorAttribute: AttributedStringKey {
      public typealias Value = NSColor
      public static let name = "NSBackgroundColor"
    }
    public enum StrikethroughColorAttribute: AttributedStringKey {
      public typealias Value = NSColor
      public static let name = "NSStrikethroughColor"
    }
    public enum UnderlineColorAttribute: AttributedStringKey {
      public typealias Value = NSColor
      public static let name = "NSUnderlineColor"
    }
    public enum StrokeColorAttribute: AttributedStringKey {
      public typealias Value = NSColor
      public static let name = "NSStrokeColor"
    }
    public enum ParagraphStyleAttribute: AttributedStringKey {
      public typealias Value = NSParagraphStyle
      public static let name = "NSParagraphStyle"
    }
    public enum ShadowAttribute: AttributedStringKey {
      public typealias Value = NSShadow
      public static let name = "NSShadow"
    }
    public enum AttachmentAttribute: AttributedStringKey {
      public typealias Value = NSTextAttachment
      public static let name = "NSAttachment"
    }
    public enum GlyphInfoAttribute: AttributedStringKey {
      public typealias Value = NSGlyphInfo
      public static let name = "NSGlyphInfo"
    }
    public enum CursorAttribute: AttributedStringKey {
      public typealias Value = NSCursor
      public static let name = "NSCursor"
    }
    public enum KernAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = CGFloat
      public static let name = "NSKern"
    }
    public enum TrackingAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = CGFloat
      public static let name = "CTTracking"
    }
    public enum StrokeWidthAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = CGFloat
      public static let name = "NSStrokeWidth"
    }
    public enum BaselineOffsetAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = CGFloat
      public static let name = "NSBaselineOffset"
    }
    public enum ObliquenessAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = CGFloat
      public static let name = "NSObliqueness"
    }
    public enum ExpansionAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = CGFloat
      public static let name = "NSExpansion"
    }
    public enum LigatureAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = Int
      public static let name = "NSLigature"
    }
    public enum SuperscriptAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = Int
      public static let name = "NSSuperScript"
    }
    public enum MarkedClauseSegmentAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = Int
      public static let name = "NSMarkedClauseSegment"
    }
    public enum ToolTipAttribute: AttributedStringKey, CodableAttributedStringKey {
      public typealias Value = String
      public static let name = "NSToolTip"
    }
    public enum TextEffectAttribute: AttributedStringKey {
      public typealias Value = NSAttributedString.TextEffectStyle
      public static let name = "NSTextEffect"
    }
    public enum StrikethroughStyleAttribute: ObjectiveCConvertibleAttributedStringKey, CodableAttributedStringKey {
      public typealias Value = NSUnderlineStyle
      public typealias ObjectiveCValue = NSNumber
      public static let name = "NSStrikethrough"
      public static func objectiveCValue(for value: Value) throws -> NSNumber { return NSNumber(value: value.rawValue) }
      public static func value(for object: NSNumber) throws -> Value { return Value(rawValue: object.intValue) }
      public static func encode(_ value: Value, to encoder: Encoder) throws { try value.rawValue.encode(to: encoder) }
      public static func decode(from decoder: Decoder) throws -> Value { return Value(rawValue: try Int(from: decoder)) }
    }
    public enum UnderlineStyleAttribute: ObjectiveCConvertibleAttributedStringKey, CodableAttributedStringKey {
      public typealias Value = NSUnderlineStyle
      public typealias ObjectiveCValue = NSNumber
      public static let name = "NSUnderline"
      public static func objectiveCValue(for value: Value) throws -> NSNumber { return NSNumber(value: value.rawValue) }
      public static func value(for object: NSNumber) throws -> Value { return Value(rawValue: object.intValue) }
      public static func encode(_ value: Value, to encoder: Encoder) throws { try value.rawValue.encode(to: encoder) }
      public static func decode(from decoder: Decoder) throws -> Value { return Value(rawValue: try Int(from: decoder)) }
    }
  }
}

extension AttributeDynamicLookup {
  public subscript<T: AttributedStringKey>(dynamicMember keyPath: KeyPath<AttributeScopes.AppKitAttributes, T>) -> T { return self[T.self] }
}
