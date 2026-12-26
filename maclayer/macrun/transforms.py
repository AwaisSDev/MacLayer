"""What -stringByApplyingTransform:reverse: and CFStringTransform do: one of Apple's names, or a chain of rules as ICU writes them
("Any-Latin; Latin-ASCII; [:Punctuation:] Remove; Lower"). Chinese characters stay as they are: their readings need a large table."""

from __future__ import annotations

import re
import unicodedata
from typing import Callable, Dict, List, Optional

_CYRILLIC = dict(zip("абвгдежзийклмнопрстуфхцчшщъыьэюяєіѕјљњћђџ",
                     "a b v g d e ž z i j k l m n o p r s t u f h c č š ŝ ʺ y ʹ è û â ê ì ẑ ǰ l̂ n̂ ć đ d̂".split()))
_GREEK = dict(zip("αβγδεζηθικλμνξοπρσςτυφχψω", "a b g d e z ē th i k l m n x o p r s s t y ph ch ps ō".split()))
_HEBREW = dict(zip("אבגדהוזחטיכךלמםנןסעפףצץקרשת", "ʼ b g d h w z ẖ t y k k l m m n n s ʻ p p ẕ ẕ q r š ţ".split()))
_ARABIC = dict(zip("ابتثجحخدذرزسشصضطظعغفقكلمنهويةىء", "ạ b t tẖ j ḥ kẖ d dẖ r z s sẖ ṣ ḍ ṭ ẓ ʿ gẖ f q k l m n h w y ẗ y̱ ʾ".split()))
_KANA = dict(re.findall(r"(\S+?)=(\S+)", """
あ=a い=i う=u え=e お=o か=ka き=ki く=ku け=ke こ=ko が=ga ぎ=gi ぐ=gu げ=ge ご=go さ=sa し=shi す=su せ=se そ=so ざ=za じ=ji ず=zu ぜ=ze ぞ=zo
た=ta ち=chi つ=tsu て=te と=to だ=da ぢ=ji づ=zu で=de ど=do な=na に=ni ぬ=nu ね=ne の=no は=ha ひ=hi ふ=fu へ=he ほ=ho ば=ba び=bi ぶ=bu べ=be ぼ=bo
ぱ=pa ぴ=pi ぷ=pu ぺ=pe ぽ=po ま=ma み=mi む=mu め=me も=mo や=ya ゆ=yu よ=yo ら=ra り=ri る=ru れ=re ろ=ro わ=wa ゐ=wi ゑ=we を=wo ん=n ゔ=vu
ぁ=a ぃ=i ぅ=u ぇ=e ぉ=o ゃ=ya ゅ=yu ょ=yo ゎ=wa しぇ=she じぇ=je ちぇ=che てぃ=ti でぃ=di ふぁ=fa ふぃ=fi ふぇ=fe ふぉ=fo うぃ=wi うぇ=we うぉ=wo
ゔぁ=va ゔぃ=vi ゔぇ=ve ゔぉ=vo つぁ=tsa とぅ=tu どぅ=du"""))
for _k, _r in list(_KANA.items()):
    if len(_k) == 1 and _r.endswith("i") and len(_r) > 1 and _k not in "ゐぢ":
        for _small, _v in (("ゃ", "a"), ("ゅ", "u"), ("ょ", "o")):
            _KANA[_k + _small] = (_r[:-1] if _r in ("shi", "chi", "ji") else _r[:-1] + "y") + _v
_FROM_ROMAJI: Dict[str, str] = {}
for _k, _r in _KANA.items():
    if _k not in "ぁぃぅぇぉゃゅょゎぢづ":
        _FROM_ROMAJI.setdefault(_r, _k)
_FROM_ROMAJI.update(si="し", ti="ち", tu="つ", hu="ふ", zi="じ", sya="しゃ", syu="しゅ", syo="しょ", tya="ちゃ", tyu="ちゅ", tyo="ちょ")
_FROM_ROMAJI["-"] = "ー"

_LEADS = "g kk n d tt l m b pp s ss  j jj ch k t p h".split(" ")
_VOWELS = "a ae ya yae eo e yeo ye o wa wae oe yo u wo we wi yu eu ui i".split()
_TAILS = " g kk gs n nj nh d l lg lm lb ls lt lp lh m b bs s ss ng j ch k t p h".split(" ")

_ASCII = {"ß": "ss", "ẞ": "SS", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ð": "d", "Ð": "D",
          "þ": "th", "Þ": "TH", "ł": "l", "Ł": "L", "ı": "i", "ħ": "h", "Ħ": "H", "ŧ": "t", "Ŧ": "T", "ŋ": "n", "Ŋ": "N", "ĸ": "q",
          "ſ": "s", "ƒ": "f", "ə": "e", "ʺ": '"', "ʹ": "'", "ʼ": "'", "ʻ": "'", "ʿ": "'", "ʾ": "'", "‘": "'", "’": "'", "‚": ",",
          "‛": "'", "“": '"', "”": '"', "„": ",,", "′": "'", "″": '"', "«": "<<", "»": ">>", "‹": "<", "›": ">", "‐": "-", "‑": "-",
          "‒": "-", "–": "-", "—": "-", "―": "-", "−": "-", "×": "*", "÷": "/", "…": "...", "\u00a0": " ", "©": "(C)", "®": "(R)",
          "⁄": "/", "¡": "!", "¿": "?"}


def _latin(c: str) -> bool:
    return "LATIN" in unicodedata.name(c, "")


def strip_marks(text: str, only: Callable[[str], bool] = lambda base: True) -> str:
    """Without the marks on its letters (those only says yes to)."""
    out: List[str] = []
    base = ""
    for c in unicodedata.normalize("NFD", text):
        if unicodedata.combining(c):
            if base and only(base):
                continue
        else:
            base = c
        out.append(c)
    return unicodedata.normalize("NFC", "".join(out))


def latin_ascii(text: str) -> str:
    out = []
    for c in strip_marks(text, _latin):
        if c in _ASCII:
            out.append(_ASCII[c])
        elif "\uff01" <= c <= "\uff5e" or "\ufb00" <= c <= "\ufb06":      # wide letters, and fi and fl in one piece
            out.append(unicodedata.normalize("NFKC", c))
        else:
            out.append(c)
    return "".join(out)


def _letters(table: Dict[str, str], text: str) -> str:
    """Letter by letter; a capital's first letter is one, all of them in a word of capitals."""
    out: List[str] = []
    for i, c in enumerate(text):
        low = c.lower()
        new = table.get(low)
        if new is None or low == c:
            out.append(c if new is None else new)
        else:
            near = text[i + 1:i + 2] or text[i - 1:i]
            out.append(new.upper() if near.isupper() else new[:1].upper() + new[1:])
    return "".join(out)


def _cyrillic(text: str) -> str:
    whole = {"й": "\uf001", "Й": "\uf002"}                                 # a letter of its own, not one with a mark
    text = unicodedata.normalize("NFC", text)
    text = unicodedata.normalize("NFD", "".join(whole.get(c, c) for c in text)).replace("\uf001", "й").replace("\uf002", "Й")
    return unicodedata.normalize("NFC", _letters(_CYRILLIC, text))


def _greek(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    text = re.sub("γ(?=[γκξχ])", "n", text)
    text = re.sub("([αεοηΑΕΟΗ])υ(?!\u0308|\u0301\u0308)", r"\1u", text)
    return unicodedata.normalize("NFC", _letters(_GREEK, text))


def _to_hiragana(text: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヴ" else c for c in text)


def _to_katakana(text: str) -> str:
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゔ" else c for c in text)


def _kana_latin(text: str) -> str:
    text, out, i, double = _to_hiragana(text), "", 0, False
    while i < len(text):
        two, c = text[i:i + 2], text[i]
        if c == "っ":
            double, i = True, i + 1
            continue
        if c == "ー" and out[-1:] in tuple("aiueo"):
            out, i = out[:-1] + unicodedata.normalize("NFC", out[-1] + "\u0304"), i + 1
            continue
        new = _KANA.get(two) if len(two) == 2 else None
        i += 2 if new else 1
        new = new or _KANA.get(c, c)
        if double:
            new, double = ("t" if new.startswith("ch") else new[:1]) + new, False
        if c == "ん" and text[i:i + 1] and _KANA.get(text[i], "k")[0] in "aiueoy":
            new = "n'"
        out += new
    return out


def _latin_kana(text: str) -> str:
    text = re.sub("([āīūēō])", lambda m: strip_marks(m.group(1)) + "-", unicodedata.normalize("NFC", text.lower()))
    out, i = "", 0
    while i < len(text):
        if i + 1 < len(text) and text[i] == text[i + 1] and text[i] in "bcdfghjklmpqrstvwxyz" or text[i:i + 3] == "tch":
            out, i = out + "っ", i + 1
            continue
        for n in (3, 2, 1):
            if len(text[i:i + n]) == n and text[i:i + n] in _FROM_ROMAJI:
                out, i = out + _FROM_ROMAJI[text[i:i + n]], i + n
                break
        else:
            if text[i] != "'" or text[i - 1:i] != "n":
                out += text[i]
            i += 1
    return out


def _hangul_latin(text: str) -> str:
    out = []
    for c in unicodedata.normalize("NFC", text):
        n = ord(c) - 0xAC00
        out.append(_LEADS[n // 588] + _VOWELS[n % 588 // 28] + _TAILS[n % 28] if 0 <= n < 11172 else c)
    return "".join(out)


def _backwards(table: Dict[str, str]) -> Callable[[str], str]:
    back: Dict[str, str] = {}
    for letter, latin in table.items():
        back.setdefault(unicodedata.normalize("NFC", latin), letter)
    longest = max(map(len, back))

    def apply(text: str) -> str:
        text, out, i = unicodedata.normalize("NFC", text), "", 0
        while i < len(text):
            for n in range(longest, 0, -1):
                part = text[i:i + n]
                if len(part) == n and part.lower() in back:
                    new = back[part.lower()]
                    out, i = out + (new.upper() if part[0].isupper() else new), i + n
                    break
            else:
                out, i = out + text[i], i + 1
        return out
    return apply


def any_latin(text: str) -> str:
    for one in (_kana_latin, _hangul_latin):
        if any(ord(c) > 0x3040 for c in text):
            text = one(text)
    if any("\u0370" <= c <= "\u03ff" or "\u1f00" <= c <= "\u1fff" for c in text):
        text = _greek(text)
    if any("\u0400" <= c <= "\u04ff" for c in text):
        text = _cyrillic(text)
    if any("\u0590" <= c <= "\u06ff" for c in text):
        text = _letters(_ARABIC, _letters(_HEBREW, text))
    return text


def _title(text: str) -> str:
    return re.sub(r"[^\W\d_]+(?:['’][^\W\d_]+)*", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), text)


def _hex_xml(text: str) -> str:
    return "".join(c if ord(c) < 128 else f"&#x{ord(c):X};" for c in text)


def _names(text: str) -> str:
    return "".join("\\N{%s}" % unicodedata.name(c, f"<control-{ord(c):04X}>") for c in text)


def _from_names(text: str) -> str:
    def one(m):
        try:
            return unicodedata.lookup(m.group(1))
        except KeyError:
            return m.group(0)
    return re.sub(r"\\N\{([^}]*)\}", one, text)


def _wide(text: str) -> str:
    return "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else "\u3000" if c == " " else c for c in text)


def _narrow(text: str) -> str:
    return "".join(unicodedata.normalize("NFKC", c) if "\uff01" <= c <= "\uff5e" or c == "\u3000" else c for c in text)


def _unescape(text: str) -> str:
    import html

    return html.unescape(text)


# every rule with the one that undoes it (None: nothing does)
_PAIRS = {
    ("latin", "ascii"): (latin_ascii, None), ("any", "latin"): (any_latin, None),
    ("cyrillic", "latin"): (_cyrillic, _backwards(_CYRILLIC)), ("greek", "latin"): (_greek, _backwards(_GREEK)),
    ("hebrew", "latin"): (lambda t: _letters(_HEBREW, t), _backwards(_HEBREW)),
    ("arabic", "latin"): (lambda t: _letters(_ARABIC, t), _backwards(_ARABIC)),
    ("hiragana", "latin"): (_kana_latin, _latin_kana), ("katakana", "latin"): (_kana_latin, lambda t: _to_katakana(_latin_kana(t))),
    ("hangul", "latin"): (_hangul_latin, None),
    ("hiragana", "katakana"): (_to_katakana, _to_hiragana), ("fullwidth", "halfwidth"): (_narrow, _wide),
    ("any", "hex/xml"): (_hex_xml, _unescape), ("any", "name"): (_names, _from_names),
    ("any", "lower"): (str.lower, str.upper), ("any", "upper"): (str.upper, str.lower), ("any", "title"): (_title, str.lower),
    ("any", "remove"): (lambda t: "", None), ("any", "null"): (str, str),
}
for _form, _back in (("NFC", "NFD"), ("NFD", "NFC"), ("NFKC", "NFKD"), ("NFKD", "NFKC")):
    _PAIRS["any", _form.lower()] = (lambda t, f=_form: unicodedata.normalize(f, t), lambda t, f=_back: unicodedata.normalize(f, t))
_APPLE = {"StripDiacritics": strip_marks, "StripCombiningMarks": strip_marks}
_SETS = {"nonspacing mark": "Mn", "mn": "Mn", "mark": "M", "m": "M", "punctuation": "P", "p": "P", "letter": "L", "l": "L", "number": "N",
         "n": "N", "symbol": "S", "s": "S", "separator": "Z", "z": "Z", "lu": "Lu", "uppercase letter": "Lu", "ll": "Ll", "control": "Cc"}


def _filter(pattern: str) -> Optional[Callable[[str], bool]]:
    """The characters of a set such as [:Mn:], [^[:ascii:]] or [a-z]; None for one that is not understood."""
    inner = pattern[1:-1] if pattern.startswith("[") and not pattern.startswith("[:") else pattern
    negate = inner.startswith("^") or pattern.startswith("[:^")
    inner = inner.lstrip("^").replace("[:^", "[:")
    tests = []
    for name in re.findall(r"\[:([^:]*):\]", inner):
        name = name.strip().lower()
        kind = _SETS.get(name)
        if name == "ascii":
            tests.append(lambda c: ord(c) < 128)
        elif name in ("latin", "greek", "cyrillic", "hiragana", "katakana", "hangul", "hebrew", "arabic", "han"):
            word = "CJK UNIFIED" if name == "han" else name.upper()
            tests.append(lambda c, w=word: unicodedata.name(c, "").startswith(w))
        elif kind:
            tests.append(lambda c, k=kind: unicodedata.category(c).startswith(k))
        else:
            return None
    rest = re.sub(r"\[:[^:]*:\]", "", inner).replace(" ", "")
    if rest:
        try:
            tests.append(lambda c, r=re.compile("[" + rest.replace("[", "").replace("]", "") + "]"): bool(r.match(c)))
        except re.error:
            return None
    return (lambda c: not any(t(c) for t in tests)) if negate else (lambda c: any(t(c) for t in tests))


def _rule(name: str, back: bool) -> Optional[Callable[[str], str]]:
    kind = re.sub(r"^(kCF|NS)StringTransform", "", name)
    if kind in _APPLE:
        return None if back else _APPLE[kind]
    if kind.startswith("To"):
        kind = "Any-" + {"ToLatin": "Latin", "ToXMLHex": "Hex/XML", "ToUnicodeName": "Name"}.get(kind, kind)
    apple = re.fullmatch("(Latin|Hiragana|Mandarin|Fullwidth)(?:To)?([A-Z][a-z]+)", kind)
    if apple:
        kind = "-".join(apple.groups())
    source, _, target = kind.lower().partition("-")
    if not target:
        source, target = "any", source
    source = "mandarin" if source == "han" else source
    if (source, target) in _PAIRS:
        return _PAIRS[source, target][back]
    if (target, source) in _PAIRS:
        return _PAIRS[target, source][not back]
    return str if source == "mandarin" and target == "latin" and not back else None


def transform(text: str, name: str, back: bool = False) -> Optional[str]:
    """The text after a transform; None for one maclayer does not have."""
    steps = []
    for part in [p.strip() for p in name.replace("::", "").split(";") if p.strip()]:
        found = re.match(r"(\[(?:\[:[^:]*:\]|:[^:]*:|[^\]])*\])\s*(.*)", part)
        wanted = _filter(found.group(1)) if found else None
        rule = _rule(found.group(2) if found else part, back)
        if rule is None or found and wanted is None:
            return None
        steps.append((wanted, rule))
    if not steps:
        return None
    for wanted, rule in reversed(steps) if back else steps:
        if wanted is None:
            text = rule(text)
            continue
        text = "".join(rule(run) if yes else run for yes, run in _runs(text, wanted))
    return text


def _runs(text: str, wanted: Callable[[str], bool]):
    from itertools import groupby

    return ((yes, "".join(run)) for yes, run in groupby(text, wanted))
