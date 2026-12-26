"""NSNumberFormatter: numbers as text and back, on exact decimals.

What the program sets is kept by the property's name; everything else follows from the style, the locale and the
pattern ("#,##0.00;(#,##0.00)"). The numbers' separators, currencies and per cent signs are the locale's (icu_formats).
"""

from __future__ import annotations

import decimal
import re
from decimal import Decimal
from typing import Dict, Optional, Tuple

from .foundation import new_number, new_string, py_str, py_value
from .foundation_collections import _items, signed
from .foundation_decimal import new_decimal_number, number_value, to_decimal
from .foundation_extras import _set_error
from .foundation_time import _host_locale, locale_id
from .icu_formats import BEFORE, CURRENCY_DIGITS, CURRENCY_NAMES, PERCENT, SPACED, SYMBOLS, by_locale, parts, separators
from .objc import Runtime, classmethod_, method

NONE, DECIMAL, CURRENCY, PER_CENT, SCIENTIFIC, SPELLED, ORDINAL = range(7)
ISO_CODE, PLURAL, ACCOUNTING = 8, 9, 10
MONEY = (CURRENCY, ISO_CODE, PLURAL, ACCOUNTING)
MODES = (decimal.ROUND_CEILING, decimal.ROUND_FLOOR, decimal.ROUND_DOWN, decimal.ROUND_UP, decimal.ROUND_HALF_EVEN,
         decimal.ROUND_HALF_DOWN, decimal.ROUND_HALF_UP)
EXACT = decimal.Context(prec=400, Emax=decimal.MAX_EMAX, Emin=decimal.MIN_EMIN)
CURRENCY_OF = {"US": "USD", "GB": "GBP", "JP": "JPY", "CN": "CNY", "IN": "INR", "KR": "KRW", "BR": "BRL", "CA": "CAD", "AU": "AUD", "MX": "MXN",
               "NZ": "NZD", "HK": "HKD", "TW": "TWD", "IL": "ILS", "VN": "VND", "PH": "PHP", "AE": "AED", "AR": "ARS", "BG": "BGN", "CH": "CHF",
               "LI": "CHF", "CL": "CLP", "CO": "COP", "CZ": "CZK", "DK": "DKK", "EG": "EGP", "HU": "HUF", "ID": "IDR", "IS": "ISK", "KE": "KES",
               "MA": "MAD", "MY": "MYR", "NG": "NGN", "NO": "NOK", "PE": "PEN", "PK": "PKR", "PL": "PLN", "RO": "RON", "RS": "RSD", "RU": "RUB",
               "SA": "SAR", "SE": "SEK", "SG": "SGD", "TH": "THB", "TR": "TRY", "UA": "UAH", "ZA": "ZAR", "KW": "KWD", "TN": "TND", "JO": "JOD",
               **{c: "EUR" for c in "AT BE CY DE EE ES FI FR GR HR IE IT LT LU LV MT NL PT SI SK".split()}}
REGION_OF = {"en": "US", "de": "DE", "fr": "FR", "it": "IT", "es": "ES", "ja": "JP", "ko": "KR", "zh": "CN", "nl": "NL", "pt": "BR", "pl": "PL",
             "sv": "SE", "da": "DK", "nb": "NO", "fi": "FI", "tr": "TR", "ru": "RU", "uk": "UA", "cs": "CZ", "el": "GR"}

# property -> what it is: a whole number, yes or no, a text, a number object
KINDS: Dict[str, str] = {
    **{k: "q" for k in ("numberStyle", "minimumFractionDigits", "maximumFractionDigits", "minimumIntegerDigits", "maximumIntegerDigits",
                        "groupingSize", "secondaryGroupingSize", "roundingMode", "formatWidth", "paddingPosition", "minimumSignificantDigits",
                        "maximumSignificantDigits")},
    **{k: "B" for k in ("usesGroupingSeparator", "lenient", "allowsFloats", "alwaysShowsDecimalSeparator", "usesSignificantDigits",
                        "generatesDecimalNumbers")},
    **{k: "@" for k in ("groupingSeparator", "decimalSeparator", "currencyGroupingSeparator", "currencyDecimalSeparator", "currencySymbol",
                        "currencyCode", "internationalCurrencySymbol", "percentSymbol", "perMillSymbol", "minusSign", "plusSign", "exponentSymbol",
                        "positivePrefix", "positiveSuffix", "negativePrefix", "negativeSuffix", "nilSymbol", "zeroSymbol", "notANumberSymbol",
                        "positiveInfinitySymbol", "negativeInfinitySymbol", "paddingCharacter", "positiveFormat", "negativeFormat")},
    **{k: "n" for k in ("multiplier", "minimum", "maximum", "roundingIncrement")}}


class Pattern:
    """One half of "#,##0.00;(#,##0.00)": what stands before and behind the digits, and how many there are."""

    def __init__(self, text: str):
        self.values: Dict[str, object] = {}
        found = re.search(r"(?:[^'#0-9@]|'[^']*')*", text)
        start = found.end() if found else 0
        digits = re.match(r"[#0-9@,.]*(?:E\+?0+)?", text[start:]).group()
        self.before, self.behind = (self._plain(t) for t in (text[:start], text[start + len(digits):]))
        body, _, power = digits.partition("E")
        whole, _, fraction = body.partition(".")
        groups = whole.split(",")
        v = self.values
        if "@" in whole:
            v.update(usesSignificantDigits=True, minimumSignificantDigits=whole.count("@"),
                     maximumSignificantDigits=whole.count("@") + whole[whole.rindex("@"):].count("#"))
        v.update(minimumIntegerDigits=sum(c.isdigit() for c in whole), minimumFractionDigits=sum(c.isdigit() for c in fraction),
                 maximumFractionDigits=len(fraction.replace(",", "")), usesGroupingSeparator=len(groups) > 1)
        if len(groups) > 1:
            v["groupingSize"] = len(groups[-1])
            if len(groups) > 2 and len(groups[-2]) != len(groups[-1]):
                v["secondaryGroupingSize"] = len(groups[-2])
        self.power = power.count("0")
        self.scale = 100 if "%" in text else 1000 if "‰" in text else 1

    @staticmethod
    def _plain(text: str) -> str:
        """Without the quotes; ¤, % and ‰ that were not quoted keep their meaning."""
        return re.sub(r"'([^']*)'", lambda m: m.group(1) or "'", text)


class NumberFormat:
    """What a formatter was told."""

    def __init__(self, style: int = NONE):
        self.set: Dict[str, object] = {"numberStyle": style} if style else {}
        self.locale = 0
        self.name = ""                                     # the locale's

    def copy(self) -> "NumberFormat":
        new = NumberFormat()
        new.set, new.locale, new.name = dict(self.set), self.locale, self.name
        return new

    def pattern(self, sign: str) -> Optional[Pattern]:
        text = self.set.get(f"{sign}Format")
        return Pattern(str(text)) if text else None

    def currency(self) -> str:
        code = self.set.get("currencyCode")
        p = parts(self.name or _host_locale())
        return str(code) if code else CURRENCY_OF.get(str(p["region"] or REGION_OF.get(str(p["language"]), "")), "USD")

    def __getitem__(self, key: str):
        """What the program set, or else what the pattern, the style and the locale say."""
        if key in self.set:
            value = self.set[key]
            low, high = self.set.get(key.replace("maximum", "minimum")), self.set.get(key.replace("minimum", "maximum"))
            if key.startswith("maximum") and key != "maximum" and isinstance(low, int):
                return max(value, low)
            return min(value, high) if key == "minimumIntegerDigits" and isinstance(high, int) else value
        half = self.pattern("positive")
        if half and key in half.values:
            return half.values[key]
        return self.default(key)

    def default(self, key: str):
        style, name = self["numberStyle"] if key != "numberStyle" else NONE, self.name or _host_locale()
        if key in ("decimalSeparator", "currencyDecimalSeparator"):
            return self.set.get("decimalSeparator", separators(name)[0])
        if key in ("groupingSeparator", "currencyGroupingSeparator"):
            return self.set.get("groupingSeparator", separators(name)[1])
        if key in ("minimumFractionDigits", "maximumFractionDigits"):
            digits = CURRENCY_DIGITS.get(self.currency(), 2) if style in MONEY else 0
            if key[:3] == "min":
                return digits if "maximumFractionDigits" not in self.set else min(digits, self.set["maximumFractionDigits"])
            return max({DECIMAL: 3, SCIENTIFIC: 340}.get(style, digits), self.set.get("minimumFractionDigits", 0))
        if key == "currencySymbol":
            code = self.currency()
            home = CURRENCY_OF.get(str(parts(name)["region"] or ""), "")
            symbol = SYMBOLS.get(code, code + "\u00a0").rstrip("\u00a0")
            return symbol[-1] if code == home and symbol[-1:] in "$¥" else symbol      # (at home it is a plain $)
        if key in ("positivePrefix", "positiveSuffix"):
            return self.around(False)[key == "positiveSuffix"]
        if key in ("negativePrefix", "negativeSuffix"):
            return self.around(True)[key == "negativeSuffix"]
        if key in ("positiveFormat", "negativeFormat"):
            return ("-" if key[0] == "n" else "") + {DECIMAL: "#,##0.###", CURRENCY: "¤#,##0.00", PER_CENT: "#,##0%", SCIENTIFIC: "#E0"}.get(style, "#")
        return {"numberStyle": NONE, "minimumIntegerDigits": 0 if style == NONE else 1, "maximumIntegerDigits": 2000000000 if style else 42,
                "groupingSize": 3 if style not in (NONE, SCIENTIFIC) else 0, "roundingMode": 4, "usesGroupingSeparator": style not in (NONE, SCIENTIFIC),
                "allowsFloats": True, "minimumSignificantDigits": 1, "maximumSignificantDigits": 6, "currencyCode": self.currency(),
                "internationalCurrencySymbol": self.currency(), "percentSymbol": "%", "perMillSymbol": "‰", "minusSign": "-", "plusSign": "+",
                "exponentSymbol": "E", "notANumberSymbol": "NaN", "positiveInfinitySymbol": "+∞", "negativeInfinitySymbol": "-∞",
                "paddingCharacter": " ", "zeroSymbol": None, "multiplier": Decimal(100) if style == PER_CENT else None,
                }.get(key, {"q": 0, "B": False, "@": ""}.get(KINDS.get(key, "")))

    def around(self, negative: bool) -> Tuple[str, str]:
        """What stands before and behind the digits."""
        style, name, minus = self["numberStyle"], self.name or _host_locale(), self["minusSign"]
        up = self.pattern("positive")
        if up:
            down = self.pattern("negative") if negative else None
            before, behind = (down.before, down.behind) if down else ((minus if negative else "") + up.before, up.behind)
            signs = {"¤¤": self["internationalCurrencySymbol"], "¤": self["currencySymbol"], "%": self["percentSymbol"], "‰": self["perMillSymbol"]}
            return tuple(re.sub("¤¤|[¤%‰]", lambda m: str(signs[m.group()]), t) for t in (before, behind))  # type: ignore[return-value]
        before = behind = ""
        if style == PER_CENT:
            behind = by_locale(PERCENT, name, "") + self["percentSymbol"]
        elif style == PLURAL:
            behind = " " + CURRENCY_NAMES.get(self.currency(), self.currency())
        elif style in MONEY:
            symbol = self.currency() if style == ISO_CODE else self["currencySymbol"]
            if by_locale(BEFORE, name, False):
                before = symbol + ("\u00a0" if by_locale(SPACED, name, False) or symbol[-1:].isalpha() else "")
            else:
                behind = "\u00a0" + symbol
        if negative:
            return ("(" + before, behind + ")") if style == ACCOUNTING else (minus + before, behind)
        return before, behind


# ======================================================================= numbers as text

def grouped(digits: str, separator: str, first: int, more: int = 0) -> str:
    if first < 1 or len(digits) <= first:
        return digits
    out, rest, more = [digits[-first:]], digits[:-first], more or first
    while rest:
        out.insert(0, rest[-more:])
        rest = rest[:-more]
    return separator.join(out)


def _rounded(f: NumberFormat, v: Decimal) -> Tuple[Decimal, int]:
    """The number as it will be written, and how many digits it shows behind the point at least."""
    mode, step = MODES[f["roundingMode"] % len(MODES)], f["roundingIncrement"]
    if step:
        return EXACT.multiply(EXACT.divide(v, step).to_integral_value(mode), step), f["minimumFractionDigits"]
    if f["usesSignificantDigits"]:
        most, least = max(1, f["maximumSignificantDigits"], f["minimumSignificantDigits"]), f["minimumSignificantDigits"]
        if v:
            v = v.quantize(Decimal(1).scaleb(v.adjusted() - most + 1), mode, EXACT)
        return v, max(0, least - 1 - (v.adjusted() if v else 0))
    most = min(f["maximumFractionDigits"], 340)
    return (v.quantize(Decimal(1).scaleb(-most), mode, EXACT) if -v.as_tuple().exponent > most else v), min(f["minimumFractionDigits"], most)


def _digits(f: NumberFormat, v: Decimal, least: int, money: bool) -> str:
    whole, _, fraction = format(abs(v), "f").partition(".")
    fraction = fraction.rstrip("0").ljust(least, "0")
    whole = whole.lstrip("0")[-max(1, f["maximumIntegerDigits"]):].rjust(f["minimumIntegerDigits"], "0")
    if not whole and not fraction:
        whole = "0"
    if f["usesGroupingSeparator"]:
        whole = grouped(whole, f["currencyGroupingSeparator" if money else "groupingSeparator"], f["groupingSize"], f["secondaryGroupingSize"])
    point = f["currencyDecimalSeparator" if money else "decimalSeparator"]
    return whole + (point + fraction if fraction or f["alwaysShowsDecimalSeparator"] else "")


def _scientific(f: NumberFormat, v: Decimal, power_digits: int) -> str:
    power = v.adjusted() if v else 0
    v, least = _rounded(f, v.scaleb(-power, EXACT))
    if abs(v) >= 10:                                       # 9.99 became 10
        v, power = v.scaleb(-1, EXACT), power + 1
    return _digits(f, v, least, False) + f["exponentSymbol"] + ("-" if power < 0 else "") + str(abs(power)).rjust(power_digits, "0")


def _spelled(v: Decimal) -> str:
    from .foundation_misc import _spell

    whole, _, fraction = format(abs(v), "f").partition(".")
    fraction = fraction.rstrip("0")
    return ("minus " if v < 0 else "") + _spell(int(whole)) + (" point " + " ".join(_spell(int(c)) for c in fraction) if fraction else "")


def format_with(f: NumberFormat, v: Decimal) -> str:
    style = f["numberStyle"]
    if v.is_nan():
        return f["notANumberSymbol"]
    if v.is_infinite():
        return f["negativeInfinitySymbol" if v < 0 else "positiveInfinitySymbol"]
    if not v and f["zeroSymbol"]:
        return f["zeroSymbol"]
    pattern = f.pattern("positive")
    if style == SPELLED and not pattern:
        return _spelled(v)
    if style == ORDINAL and not pattern:
        n = int(v.to_integral_value(MODES[f["roundingMode"] % len(MODES)]))
        last = abs(n) % 100
        return ("-" if n < 0 else "") + grouped(str(abs(n)), f["groupingSeparator"], 3) + (
            "th" if 10 <= last <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(last % 10, "th"))
    times = f["multiplier"] or (Decimal(pattern.scale) if pattern and pattern.scale != 1 else None)
    if times:
        v = EXACT.multiply(v, times)
    negative = v.is_signed()
    if pattern.power if pattern else style == SCIENTIFIC:
        body = _scientific(f, v, pattern.power if pattern else 1)
    else:
        v, least = _rounded(f, v)
        body = _digits(f, v, least, style in MONEY or bool(pattern and "¤" in pattern.before + pattern.behind))
    before, behind = f["negativePrefix" if negative else "positivePrefix"], f["negativeSuffix" if negative else "positiveSuffix"]
    pad = (f["paddingCharacter"] or " ")[0] * (f["formatWidth"] - len(before + body + behind))
    at = f["paddingPosition"]
    return (pad if at == 0 else "") + before + (pad if at == 1 else "") + body + (pad if at == 2 else "") + behind + (pad if at == 3 else "")


# ======================================================================= texts as numbers

def parse_start(f: NumberFormat, text: str) -> Tuple[Optional[Decimal], int]:
    """The number that a text begins with, and how much of it that is."""
    money = f["numberStyle"] in MONEY
    point, comma = f["currencyDecimalSeparator" if money else "decimalSeparator"], f["currencyGroupingSeparator" if money else "groupingSeparator"]
    blank = len(text) - len(text.lstrip())
    commas = comma and (f["usesGroupingSeparator"] or f["lenient"])
    whole = rf"\d(?:\d|{re.escape(comma)}(?=\d))*" if commas else r"\d+"
    number = re.compile(rf"(?:{whole}(?:{re.escape(point)}\d*)?|{re.escape(point)}\d+)(?:{re.escape(f['exponentSymbol'])}[-+]?\d+)?",
                        re.IGNORECASE)
    ways = [(f["positivePrefix"], f["positiveSuffix"], 1), (f["negativePrefix"], f["negativeSuffix"], -1)]
    if f["lenient"]:                                       # with or without the signs
        ways += [(p, "", s) for p, _s, s in ways] + [("", ways[0][1], 1), ("", "", 1), ("-", ways[0][1], -1), ("-", "", -1)]
    best: Tuple[Optional[Decimal], int] = (None, 0)
    for before, behind, sign in ways:
        for b, e in {(before, behind), (before.replace("\u00a0", " "), behind.replace("\u00a0", " "))}:
            at = blank + len(b)
            found = number.match(text, at) if text.startswith(b, blank) else None
            if found and text.startswith(e, found.end()) and found.end() + len(e) > best[1]:
                plain = found.group().replace(comma, "") if commas else found.group()
                plain = plain.replace(point, ".").upper().replace(f["exponentSymbol"].upper(), "E")
                best = (Decimal(plain) * sign, found.end() + len(e))
    v, end = best
    if v is None:
        for key, value in (("notANumberSymbol", "NaN"), ("negativeInfinitySymbol", "-Infinity"), ("positiveInfinitySymbol", "Infinity")):
            if f[key] and text.startswith(f[key], blank):
                return Decimal(value), blank + len(f[key])
        return None, 0
    pattern = f.pattern("positive")
    times = f["multiplier"] or (Decimal(pattern.scale) if pattern else None)
    return (decimal.Context(prec=38).divide(v, times) if times else v), end


def refused(f: NumberFormat, v: Decimal) -> str:
    """Why a number may not be entered."""
    if v.is_nan():
        return ""
    if f["minimum"] is not None and v < f["minimum"]:
        return "The value is too small."
    if f["maximum"] is not None and v > f["maximum"]:
        return "The value is too large."
    return "Floating point is not allowed." if not f["allowsFloats"] and v != v.to_integral_value() else ""


def _parse(R: Runtime, f: NumberFormat, text: str, whole: bool = True) -> Tuple[int, int, str]:
    """(the number object or 0, how much was read, what is wrong)"""
    v, end = parse_start(f, text)
    if v is None or whole and text[end:].strip():
        return 0, 0, "The value is invalid."
    wrong = refused(f, v)
    if wrong:
        return 0, end, wrong
    if f["generatesDecimalNumbers"]:
        return new_decimal_number(R, v), end, ""
    if v.is_finite() and v == v.to_integral_value() and abs(v) < 1 << 63 and f["numberStyle"] != SCIENTIFIC:
        return new_number(R, int(v), "q"), end, ""
    return new_number(R, float(v), "d"), end, ""


# ======================================================================= the messages

def _format(R: Runtime, obj: int) -> NumberFormat:
    st = R.state.get(obj)
    if not isinstance(st, NumberFormat):
        st = R.state[obj] = NumberFormat()
    return st


def _value(R: Runtime, obj: int) -> Decimal:
    if R.is_kind(obj, "NSNumber"):
        return number_value(R, obj)
    kind, value = py_value(R, obj) or ("", None)
    if kind == "s":
        try:
            return Decimal(value.strip())
        except decimal.InvalidOperation:
            return Decimal(0)
    return to_decimal(R.send(obj, "doubleValue", float_result=True))


@method("NSNumberFormatter", "init")
def _init(R, obj, sel):
    _format(R, obj)
    R.ret(obj)


@method("NSNumberFormatter", "copyWithZone:")
def _copy(R, obj, sel):
    new = R.send(R.send(R.class_of(obj).addr, "alloc"), "init")
    f = R.state[new] = _format(R, obj).copy()
    if f.locale:
        R.send(f.locale, "retain")
    R.ret(new)


@method("NSNumberFormatter", "initWithCoder:")
def _init_coder(R, obj, sel):
    """From a window's file: a dictionary of the properties."""
    f, given = _format(R, obj), R.send(R.x(2), "decodeObjectForKey:", new_string(R, "NS.attributes"))
    for key in _items(R, R.send(given, "allKeys")) if given else ():
        name, value = py_str(R, key), R.send(given, "objectForKey:", key)
        if name == "locale":
            R.send(obj, "setLocale:", value)
        elif name in KINDS and R.is_kind(value, "NSString") == (KINDS[name] == "@"):
            _keep(R, f, name, value if KINDS[name] in "@n" else R.send(value, "integerValue"))
    R.ret(obj)


@method("NSNumberFormatter", "stringFromNumber:", "stringForObjectValue:", "editingStringForObjectValue:")
def _string(R, obj, sel):
    f, number = _format(R, obj), R.x(2)
    if not number:
        return R.ret(new_string(R, f["nilSymbol"]) if f["nilSymbol"] else 0)
    if not R.is_kind(number, "NSNumber") and not (sel != "stringFromNumber:" and R.is_kind(number, "NSString")):
        return R.ret(0)
    R.ret(new_string(R, format_with(f, _value(R, number))))


@classmethod_("NSNumberFormatter", "localizedStringFromNumber:numberStyle:")
def _string_of(R, cls, sel):
    R.ret(new_string(R, format_with(NumberFormat(R.x(3)), _value(R, R.x(2)))) if R.x(2) else 0)


@method("NSNumberFormatter", "numberFromString:")
def _number(R, obj, sel):
    R.ret(_parse(R, _format(R, obj), py_str(R, R.x(2)))[0] if R.x(2) else 0)


@method("NSNumberFormatter", "getObjectValue:forString:errorDescription:")
def _get(R, obj, sel):
    into, text, why = R.x(2), R.x(3), R.x(4)
    number, _end, wrong = _parse(R, _format(R, obj), py_str(R, text) if text else "")
    if into and number:
        R.m.put_u64(into, number)
    if why and wrong:
        R.m.put_u64(why, new_string(R, wrong))
    R.ret(0 if wrong else 1)


@method("NSNumberFormatter", "getObjectValue:forString:range:error:")
def _get_part(R, obj, sel):
    into, text, room, error = R.x(2), py_str(R, R.x(3)) if R.x(3) else "", R.x(4), R.x(5)
    units = text.encode("utf-16-le", "surrogatepass")
    start, length = (R.m.u64(room), R.m.u64(room + 8)) if room else (0, len(units) // 2)
    part = units[2 * start:2 * (start + length)].decode("utf-16-le", "replace")
    number, end, wrong = _parse(R, _format(R, obj), part, not room)
    if wrong:
        _set_error(R, error, wrong, 2048)
        return R.ret(0)
    if into:
        R.m.put_u64(into, number)
    if room:
        R.m.put_u64(room + 8, len(part[:end].encode("utf-16-le")) // 2)
    R.ret(1)


@method("NSNumberFormatter", "setLocale:")
def _set_locale(R, obj, sel):
    f, new = _format(R, obj), R.x(2)
    f.locale = R.send(new, "retain") if new else 0
    f.name = locale_id(R, new) if new else ""


@method("NSNumberFormatter", "locale")
def _locale(R, obj, sel):
    R.ret(_format(R, obj).locale or R.send(R.host("NSLocale").addr, "currentLocale"))


@method("NSNumberFormatter", "setFormat:")
def _set_format(R, obj, sel):
    """Both halves in one, or three with the text for zero."""
    halves = py_str(R, R.x(2)).split(";") if R.x(2) else []
    keys = ("positiveFormat", "negativeFormat") if len(halves) < 3 else ("positiveFormat", "zeroSymbol", "negativeFormat")
    for key, half in zip(keys, halves):
        _format(R, obj).set[key] = half


@method("NSNumberFormatter", "format")
def _get_format(R, obj, sel):
    f = _format(R, obj)
    R.ret(new_string(R, ";".join(str(t) for t in (f["positiveFormat"], f["zeroSymbol"], f["negativeFormat"]) if t)))


def _keep(R: Runtime, f: NumberFormat, name: str, value: int) -> None:
    kind = KINDS[name]
    if kind in "@n" and not value:
        f.set.pop(name, None)
        return
    f.set[name] = (signed(value) if kind == "q" else bool(value & 0xFF) if kind == "B" else py_str(R, value) if kind == "@" else _value(R, value))
    if name == "minimumFractionDigits" and f.set.get("maximumFractionDigits", value) < value:
        f.set["maximumFractionDigits"] = value
    if name == "maximumFractionDigits" and f.set.get("minimumFractionDigits", 0) > value:
        f.set["minimumFractionDigits"] = value


def _setter(name: str) -> str:
    return f"set{name[0].upper()}{name[1:]}:"


_SET = {_setter(name): name for name in KINDS}
_GET = {"isLenient" if name == "lenient" else name: name for name in KINDS}


@method("NSNumberFormatter", *_SET)
def _set_property(R, obj, sel):
    _keep(R, _format(R, obj), _SET[sel], R.x(2))


@method("NSNumberFormatter", *_GET)
def _get_property(R, obj, sel):
    name = _GET[sel]
    value, kind = _format(R, obj)[name], KINDS[name]
    if kind == "@":
        return R.ret(new_string(R, str(value)) if value is not None else 0)
    if kind == "n":
        return R.ret(0 if value is None else new_number(R, int(value), "q") if value == value.to_integral_value() else new_decimal_number(R, value))
    R.ret(int(value))
