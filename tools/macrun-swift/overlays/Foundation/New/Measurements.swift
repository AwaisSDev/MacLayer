// maclayer's Swift Foundation overlay: measurements as texts (`formatted(.measurement(...))`) and the units of a place.

/// What a measurement is for, which decides the unit it is written in.
public struct MeasurementFormatUnitUsage<UnitType: Dimension>: Hashable, Codable, Sendable {
  fileprivate var name: String
  /// As people of the place write it.
  public static var general: Self { return .init(name: "general") }
  /// In the unit it has.
  public static var asProvided: Self { return .init(name: "asProvided") }
}
extension MeasurementFormatUnitUsage where UnitType == UnitTemperature {
  public static var person: Self { return .init(name: "person") }
  public static var weather: Self { return .init(name: "weather") }
}
extension MeasurementFormatUnitUsage where UnitType == UnitLength {
  public static var person: Self { return .init(name: "person") }
  public static var personHeight: Self { return .init(name: "personHeight") }
  public static var road: Self { return .init(name: "road") }
  public static var focalLength: Self { return .init(name: "focalLength") }
  public static var rainfall: Self { return .init(name: "rainfall") }
  public static var snowfall: Self { return .init(name: "snowfall") }
  public static var visibility: Self { return .init(name: "visibility") }
}
extension MeasurementFormatUnitUsage where UnitType == UnitSpeed {
  public static var wind: Self { return .init(name: "wind") }
  public static var snowfall: Self { return .init(name: "snowfall") }
}
extension MeasurementFormatUnitUsage where UnitType == UnitPressure { public static var barometric: Self { return .init(name: "barometric") } }
extension MeasurementFormatUnitUsage where UnitType == UnitMass { public static var personWeight: Self { return .init(name: "personWeight") } }
extension MeasurementFormatUnitUsage where UnitType == UnitVolume { public static var liquid: Self { return .init(name: "liquid") } }
extension MeasurementFormatUnitUsage where UnitType == UnitEnergy {
  public static var food: Self { return .init(name: "food") }
  public static var workout: Self { return .init(name: "workout") }
}

/// The unit in which the people of a place give such a quantity (nil: any will do), a small and a large one.
private func usual(_ unit: Dimension, _ usage: String, _ size: Double, _ locale: Locale) -> Dimension? {
  let system = locale.measurementSystem, us = system == .us, miles = system != .metric
  switch unit {
  case is UnitTemperature: return us ? UnitTemperature.fahrenheit : UnitTemperature.celsius
  case is UnitLength:
    switch usage {
    case "rainfall": return us ? UnitLength.inches : UnitLength.millimeters
    case "snowfall": return us ? UnitLength.inches : UnitLength.centimeters
    case "focalLength": return UnitLength.millimeters
    case "person", "personHeight": return us ? UnitLength.feet : UnitLength.centimeters
    case "visibility": return miles ? UnitLength.miles : UnitLength.kilometers
    default:                                              // (size: metres)
      if miles { return size >= 160 ? UnitLength.miles : size >= 0.3048 || usage == "road" ? UnitLength.feet : UnitLength.inches }
      return size >= 1000 ? UnitLength.kilometers : size >= 1 || usage == "road" ? UnitLength.meters : size >= 0.01 ? UnitLength.centimeters : UnitLength.millimeters
    }
  case is UnitSpeed: return miles ? UnitSpeed.milesPerHour : UnitSpeed.kilometersPerHour
  case is UnitMass:                                       // (size: kilograms)
    if us { return size >= 0.45359237 ? UnitMass.pounds : UnitMass.ounces }
    return size >= 1 || usage == "personWeight" ? UnitMass.kilograms : UnitMass.grams
  case is UnitPressure: return us ? UnitPressure.inchesOfMercury : UnitPressure.hectopascals
  case is UnitVolume: return us ? UnitVolume.gallons : UnitVolume.liters
  case is UnitArea: return us ? UnitArea.squareFeet : UnitArea.squareMeters
  case is UnitEnergy: return usage == "food" || usage == "workout" ? UnitEnergy.kilocalories : nil
  default: return nil
  }
}

extension Dimension {
  /// The unit of its kind in which the people of a place count.
  public convenience init(forLocale locale: Locale) {
    let base = type(of: self).baseUnit(), unit = usual(base, "general", 1, locale) ?? base
    self.init(symbol: unit.symbol, converter: unit.converter)
  }
}

private let names: [String: (String, String)] = [
  "°C": ("degree Celsius", "degrees Celsius"), "°F": ("degree Fahrenheit", "degrees Fahrenheit"), "K": ("kelvin", "kelvins"),
  "mm": ("millimeter", "millimeters"), "cm": ("centimeter", "centimeters"), "m": ("meter", "meters"), "km": ("kilometer", "kilometers"),
  "in": ("inch", "inches"), "ft": ("foot", "feet"), "yd": ("yard", "yards"), "mi": ("mile", "miles"),
  "g": ("gram", "grams"), "kg": ("kilogram", "kilograms"), "mg": ("milligram", "milligrams"), "oz": ("ounce", "ounces"), "lb": ("pound", "pounds"),
  "km/h": ("kilometer per hour", "kilometers per hour"), "mph": ("mile per hour", "miles per hour"), "m/s": ("meter per second", "meters per second"),
  "L": ("liter", "liters"), "mL": ("milliliter", "milliliters"), "gal": ("gallon", "gallons"), "hPa": ("hectopascal", "hectopascals"),
  "inHg": ("inch of mercury", "inches of mercury"), "sec": ("second", "seconds"), "s": ("second", "seconds"), "min": ("minute", "minutes"),
  "hr": ("hour", "hours"), "°": ("degree", "degrees"), "%": ("percent", "percent"),
]

extension Measurement where UnitType: Dimension {
  public struct FormatStyle: Foundation.FormatStyle, Sendable {
    public struct UnitWidth: Codable, Hashable, Sendable {
      fileprivate var rank: Int
      /// "20 degrees Celsius"
      public static var wide: Self { return .init(rank: 0) }
      /// "20 °C"
      public static var abbreviated: Self { return .init(rank: 1) }
      /// "20°"
      public static var narrow: Self { return .init(rank: 2) }
    }
    public var width: UnitWidth
    public var locale: Locale
    public var usage: MeasurementFormatUnitUsage<UnitType>?
    public var numberFormatStyle: FloatingPointFormatStyle<Double>?
    /// Temperatures without their scale: "20°".
    public var hidesScaleName = false

    public init(width: UnitWidth, locale: Locale = .autoupdatingCurrent, usage: MeasurementFormatUnitUsage<UnitType> = .general,
                numberFormatStyle: FloatingPointFormatStyle<Double>? = nil) {
      (self.width, self.locale, self.usage, self.numberFormatStyle) = (width, locale, usage, numberFormatStyle)
    }
    public func locale(_ locale: Locale) -> Self {
      var style = self
      style.locale = locale
      style.numberFormatStyle = numberFormatStyle?.locale(locale)
      return style
    }

    public func format(_ value: Measurement<UnitType>) -> String {
      let own: Dimension = value.unit, how = usage?.name ?? "general", inBase = own.converter.baseUnitValue(fromValue: value.value)
      let unit = how == "asProvided" ? own : usual(own, how, abs(inBase), locale) ?? own
      let much = unit.isEqual(own) ? value.value : unit.converter.value(fromBaseUnitValue: inBase)
      let number = (numberFormatStyle ?? FloatingPointFormatStyle<Double>(locale: locale).precision(.fractionLength(0...(unit is UnitTemperature ? 0 : 2)))).format(much)
      let degrees = unit is UnitTemperature && unit.symbol.hasPrefix("°")
      if degrees && (hidesScaleName || width.rank == 2) { return number + (width.rank == 0 ? " " + (much == 1 ? "degree" : "degrees") : "°") }
      if width.rank == 0, let name = names[unit.symbol], locale.language.languageCode?.identifier == "en" || locale.identifier.isEmpty {
        return number + " " + (much == 1 ? name.0 : name.1)
      }
      return number + (width.rank == 2 || degrees || unit.symbol == "°" ? "" : " ") + unit.symbol
    }
  }

  public func formatted<S: Foundation.FormatStyle>(_ style: S) -> S.FormatOutput where S.FormatInput == Measurement<UnitType> { return style.format(self) }
  public func formatted() -> String { return FormatStyle(width: .abbreviated).format(self) }
}

extension FormatStyle {
  public static func measurement<UnitType: Dimension>(
    width: Measurement<UnitType>.FormatStyle.UnitWidth, usage: MeasurementFormatUnitUsage<UnitType> = .general,
    numberFormatStyle: FloatingPointFormatStyle<Double>? = nil
  ) -> Self where Self == Measurement<UnitType>.FormatStyle {
    return .init(width: width, usage: usage, numberFormatStyle: numberFormatStyle)
  }
  public static func measurement(
    width: Measurement<UnitTemperature>.FormatStyle.UnitWidth, usage: MeasurementFormatUnitUsage<UnitTemperature> = .general,
    hidesScaleName: Bool = false, numberFormatStyle: FloatingPointFormatStyle<Double>? = nil
  ) -> Self where Self == Measurement<UnitTemperature>.FormatStyle {
    var style = Self(width: width, usage: usage, numberFormatStyle: numberFormatStyle)
    style.hidesScaleName = hidesScaleName
    return style
  }
}

extension Locale {
  /// How long, how much and how warm is counted there.
  public var measurementSystem: MeasurementSystem {
    switch (self as NSLocale).object(forKey: .measurementSystem) as? String {
    case "U.S.": return .us
    case "U.K.": return .uk
    default: return .metric
    }
  }
}

extension URLCache {
  public convenience init(memoryCapacity: Int, diskCapacity: Int, directory: URL? = nil) {
    self.init(__memoryCapacity: memoryCapacity, diskCapacity: diskCapacity, directoryURL: directory)
  }
}
