"""Texts cut into words, sentences and paragraphs, and the language a text is in: NaturalLanguage's NLTokenizer and
NLLanguageRecognizer, and Core Foundation's CFStringTokenizer.

A language is told by its script, and among those that share one by the small words every text has and the letters only some use.
Chinese has no spaces, and without a dictionary each of its characters counts as a word; Japanese is cut where its script changes."""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Tuple

from .foundation import from_python, new_array, new_string, py_str
from .foundation_collections import _cls_new, _new
from .foundation_extras import SCALARS_OF, new_range_value
from .foundation_misc import _py_index, utf16_offsets
from .foundation_strings import _stop_cell
from .libsystem import libc
from .objc import KNOWN_STRING_CONSTANTS, Runtime, _R, call_block, host_class

Span = Tuple[int, int]
WORD, SENTENCE, PARAGRAPH, DOCUMENT = range(4)          # NLTokenUnit
NUMERIC, SYMBOLIC, EMOJIC = 1, 2, 4                     # NLTokenizerAttributes

_HAN, _KANA = "\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003ffff", "\u30a0-\u30ff\u31f0-\u31ff"
_EMOJI = "[\u203c\u2049\u2600-\u27bf\u2b00-\u2bff\U0001f000-\U0001faff]"
_LETTER = f"[^\\W{_HAN}{_KANA}\u3040-\u309f]"
_WORDS = re.compile(f"{_LETTER}+(?:['\u2019.,:]{_LETTER}+)*|[{_HAN}]|[\u3040-\u309f]+|[{_KANA}]+|"
                    f"(?:[\U0001f1e6-\U0001f1ff]{{2}}|{_EMOJI}[\ufe0f\u20e3\U0001f3fb-\U0001f3ff]*(?:\u200d{_EMOJI}[\ufe0f\U0001f3fb-\U0001f3ff]*)*)")
_INSIDE = re.compile("[.,:]")
_SENTENCES = re.compile("[^.!?\u2026\u3002\uff01\uff1f\n\u2029]*(?:[.!?\u2026\u3002\uff01\uff1f]+[\"'\u201d\u2019)\\]]*(?:[ \t\r]*\n|\\s+|$|(?<=[\u3002\uff01\uff1f]))"
                        "|[.!?\u2026]+(?=\\S)|[\n\u2029]+|$)")
_SHORT = re.compile(r"(?:^|[\s(])(?:[A-Za-z]|Mr|Mrs|Ms|Dr|Prof|St|vs|etc|approx|No|Nr|bzw|usw|ca|e\.g|i\.e|z\.B)\.\s*$")
_PARAGRAPHS = re.compile("[^\n\r\u2029]*(?:\r\n|[\n\r\u2029]|$)")


def words(text: str) -> List[Span]:
    out: List[Span] = []
    for m in _WORDS.finditer(text):
        start, end = m.span()
        at = start                                       # (3.14, 1,000 and 12:30 are one; "one,two" and "a.b" are not)
        for dot in _INSIDE.finditer(text, start, end):
            i = dot.start()
            if text[i - 1].isdigit() and text[i + 1].isdigit() or dot[0] == "." and text[i - 1].isalpha() and text[i + 1].isalpha():
                continue
            out.append((at, i))
            at = i + 1
        out.append((at, end))
    return out


def sentences(text: str) -> List[Span]:
    out: List[Span] = []
    start = 0
    for m in _SENTENCES.finditer(text):
        end = m.end()
        if end == start:
            continue
        piece = text[start:end]
        if end < len(text) and (not piece[-1].isspace() and piece[-1] not in "\u3002\uff01\uff1f" or _SHORT.search(piece) and "\n" not in piece
                                or not piece.strip()):
            continue                                     # (a dot within a word or after an abbreviation)
        out.append((start, end))
        start = end
    return out


def paragraphs(text: str) -> List[Span]:
    return [m.span() for m in _PARAGRAPHS.finditer(text) if m[0]]


def pieces(text: str, unit: int) -> List[Span]:
    if unit == WORD:
        return words(text)
    return sentences(text) if unit == SENTENCE else paragraphs(text) if unit == PARAGRAPH else [(0, len(text))] if text else []


def attributes(token: str) -> int:
    if any(c.isdigit() for c in token):
        return NUMERIC if all(c.isdigit() or c in ".,:" for c in token) else 0
    if any(c.isalpha() for c in token):
        return 0
    return EMOJIC if re.match(f"{_EMOJI}|[\U0001f1e6-\U0001f1ff]", token) else SYMBOLIC


# ======================================================================= which language

# the small words of languages that share a script; letters that others do not have
_SMALL = {
    "en": "the and of to in is that it was for on are with as at be this have from or had by not but what all were we when your can there an which their if do will how about up out them then she many some so these would other into has more her two him see could no make than first been its who now my over did down only way find use may after also where most well just because any new",
    "de": "der die und in den von zu das mit sich des auf für ist im dem nicht ein eine als auch es an werden aus er hat dass sie nach wird bei einer um am sind noch wie einem über einen so zum war haben nur oder aber vor zur bis mehr durch man sein wurde ich wir ihr mein kein guten",
    "fr": "le la les de des et est un une du en que qui dans pour pas sur au avec ce il elle je vous nous sont plus par mais ou où été cette ses son se ne aux ont mon tout très bien être avoir fait comme bonjour merci",
    "es": "el la los las de y que en un una es por con no para su al lo como más pero sus le ya o este sí porque esta entre cuando muy sin sobre también me hasta hay donde quien desde todo nos durante uno ni contra ese eso había ante ellos hola gracias está",
    "it": "il lo la gli le di e che un una in non per è si da con del della dei delle sono come ma anche più al alla nel nella questo questa ci se ha ho io mi ti suo sua essere stato molto quando perché ciao grazie",
    "pt": "o a os as de e que do da em um uma para com não por mais dos como mas foi ao ele das tem à seu sua ou ser quando muito há nos já está eu também só pelo pela até isso ela entre era depois sem mesmo você obrigado olá são",
    "nl": "de het een en van ik te dat die in is niet zijn op aan met als voor had er maar om hem dan zou of wat mijn men dit zo door over ze bij ook tot je mij uit der daar haar naar heb hoe heeft hebben deze u want nog zal zich wij geen goed",
    "sv": "och i att det som en på är av för med till den har de inte om ett han men var jag sig från vi så kan när nu över efter eller också hur vad mycket alla bara skulle tack hej",
    "da": "og i at det en den til er som på de med han af for ikke der var mig sig men et har om vi min havde ham hun nu over da fra du ud sin dem os op man hans hvor eller hvad skal selv her alle vil blev kunne ind når være tak af jeg",
    "nb": "og i å det som en på er av for med til den har de ikke om et han men var jeg seg fra vi så kan når nå etter eller også hvordan hva mye alle bare skulle takk hei være meg deg fra av etter noe",
    "fi": "ja on ei että se hän oli olla mutta kuin joka niin myös ovat sen minä sinä me te he tämä mitä kun jos vain kanssa nyt hyvä ole en tai kaikki voi siitä kiitos hei",
    "pl": "i w na z się do nie że to jest o jak ale po co tak za od przez czy dla ma tylko są był być już ich jego może który która jej tego mnie oraz ze dziękuję cześć jestem",
    "cs": "a v se na je že to s z do o i ale jako za by k po pro tak jsem už jen jeho si má jsou byl nebo když být které také co ne ve od děkuji dobrý",
    "tr": "ve bir bu da de için ile ne çok o ama gibi daha var ben sen mi mı kadar sonra olan olarak en değil her şey ki ya biz siz onu yok teşekkür merhaba",
    "ro": "și în de la a că pe cu nu este o un din mai pentru se care ce au sunt fost dar sau ca prin după fi lui să mulțumesc bună",
    "hu": "a az és hogy nem is egy ez van de meg csak ha már mint volt még el azt vagy ki lesz minden nagyon én te ő köszönöm jó",
    "id": "yang dan di itu dengan untuk tidak ini dari dalam akan pada juga saya ke karena tersebut bisa ada mereka lebih kata tahun sudah atau saat oleh menjadi orang kami kita anda terima kasih adalah",
    "vi": "và của là có không được cho một người trong với các những này đã tôi khi đến về như để ra cũng rất nhiều bạn chúng nhưng cảm ơn xin chào",
    "ru": "и в не на что я с он как это по но они мы все она так его из у к же вы за бы от то о для быть был если или когда только меня еще нет вот привет спасибо",
    "uk": "і в не на що я з він як це по але вони ми все вона так його із у до же ви за від то про для бути був якщо або коли тільки мене ще ні ось та є привіт дякую",
    "bg": "и в не на че с той как това по но те ние тя така за от да е се са ще си има към или когато само още ако бъде здравей благодаря съм",
}
_OWN = {"de": "ßäöü", "fr": "çœèêëîïùûàâ", "es": "ñ¿¡íóúá", "it": "ìòàèù", "pt": "ãõçâêô", "sv": "åäö", "da": "æøå", "nb": "æøå", "fi": "äö",
        "pl": "ąćęłńśźż", "cs": "ěščřžýůďťň", "tr": "ğışçöü", "ro": "ășțâî", "hu": "őűáéíóöü", "vi": "ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ",
        "ru": "ыэъё", "uk": "іїєґ", "bg": "ъщ"}
_SMALL = {k: frozenset(v.split()) for k, v in _SMALL.items()}
_CYRILLIC = ("ru", "uk", "bg")
_SCRIPTS = {"GREEK": "el", "HEBREW": "he", "ARABIC": "ar", "THAI": "th", "HANGUL": "ko", "DEVANAGARI": "hi", "ARMENIAN": "hy", "GEORGIAN": "ka",
            "BENGALI": "bn", "TAMIL": "ta", "TELUGU": "te", "KANNADA": "kn", "MALAYALAM": "ml", "GUJARATI": "gu", "GURMUKHI": "pa", "SINHALA": "si",
            "KHMER": "km", "LAO": "lo", "MYANMAR": "my", "TIBETAN": "bo", "ETHIOPIC": "am", "HIRAGANA": "ja", "KATAKANA": "ja", "CJK": "zh",
            "LATIN": "", "CYRILLIC": "cy"}


def guesses(text: str) -> Dict[str, float]:
    """{language: how likely}, the likeliest first; nothing for a text without letters."""
    text = unicodedata.normalize("NFC", text[:20000]).lower()
    scripts: Dict[str, int] = {}
    for c in text:
        if c.isalpha():
            name = unicodedata.name(c, "").split(" ")[0]
            if name in _SCRIPTS:
                scripts[_SCRIPTS[name]] = scripts.get(_SCRIPTS[name], 0) + (1 if name not in ("CJK", "HIRAGANA", "KATAKANA", "HANGUL") else 3)
    if not scripts:
        return {}
    if scripts.get("ja") and scripts.get("zh"):
        scripts["ja"] += scripts.pop("zh")               # (Japanese has Chinese characters; Chinese no kana)
    script = max(scripts, key=lambda s: scripts[s])
    if script == "ar":
        return {"fa": 0.9, "ar": 0.1} if any(c in text for c in "پچژگی") else {"ar": 0.95, "fa": 0.05}
    if script == "zh":
        old = sum(text.count(c) for c in "們這國說時會學對來個為與過還後開關問題體應點麼")
        new = sum(text.count(c) for c in "们这国说时会学对来个为与过还后开关问题体应点么")
        return {"zh-Hant": 0.9, "zh-Hans": 0.1} if old > new else {"zh-Hans": 0.9, "zh-Hant": 0.1}
    if script not in ("", "cy"):
        return {script: 1.0}
    among = _CYRILLIC if script else tuple(k for k in _SMALL if k not in _CYRILLIC)
    said = [text[a:b] for a, b in words(text)]
    score = {k: sum(w in _SMALL[k] for w in said) * 3.0 / max(len(said), 1) for k in among}
    for k in among:
        score[k] += sum(min(text.count(c), 3) for c in _OWN.get(k, "")) * 2.0 / max(len(said), 3)
        score[k] -= sum(c.isalpha() and not c.isascii() and c not in _OWN.get(k, "") + "é" for c in text) * (0 if script else 1.0) / max(len(said), 3)
    if not script:
        score["en"] += 0.05                              # (nothing told: a word like any other)
    low = min(score.values())
    powered = {k: 2.718281828 ** (min(v - low, 6.0) * 4.0) for k, v in score.items()}
    whole = sum(powered.values())
    return dict(sorted(((k, v / whole) for k, v in powered.items()), key=lambda e: -e[1]))


# ======================================================================= NLTokenizer

for _name in ("NLTokenizer", "NLLanguageRecognizer"):
    host_class(_name, "NSObject")
SCALARS_OF[("NLTokenizer", "unit")] = "q"
_NAMES = {
    "Undetermined": "und", "Amharic": "am", "Arabic": "ar", "Armenian": "hy", "Bengali": "bn", "Bulgarian": "bg", "Burmese": "my", "Catalan": "ca",
    "Cherokee": "chr", "Croatian": "hr", "Czech": "cs", "Danish": "da", "Dutch": "nl", "English": "en", "Finnish": "fi", "French": "fr",
    "Georgian": "ka", "German": "de", "Greek": "el", "Gujarati": "gu", "Hebrew": "he", "Hindi": "hi", "Hungarian": "hu", "Icelandic": "is",
    "Indonesian": "id", "Italian": "it", "Japanese": "ja", "Kannada": "kn", "Kazakh": "kk", "Khmer": "km", "Korean": "ko", "Lao": "lo",
    "Malay": "ms", "Malayalam": "ml", "Marathi": "mr", "Mongolian": "mn", "Norwegian": "nb", "Oriya": "or", "Persian": "fa", "Polish": "pl",
    "Portuguese": "pt", "Punjabi": "pa", "Romanian": "ro", "Russian": "ru", "SimplifiedChinese": "zh-Hans", "Sinhalese": "si", "Slovak": "sk",
    "Spanish": "es", "Swedish": "sv", "Tamil": "ta", "Telugu": "te", "Thai": "th", "Tibetan": "bo", "TraditionalChinese": "zh-Hant",
    "Turkish": "tr", "Ukrainian": "uk", "Urdu": "ur", "Vietnamese": "vi"}
KNOWN_STRING_CONSTANTS.update({f"_NLLanguage{k}": v for k, v in _NAMES.items()})


class Cutter:
    def __init__(self, unit: int):
        self.unit, self.text, self.offsets, self._spans = unit, "", range(1), None

    def give(self, text: str) -> None:
        self.text, self.offsets, self._spans = text, utf16_offsets(text), None

    def tokens(self) -> List[Tuple[int, int, int]]:
        """[(start, length in UTF-16, attributes)]"""
        if self._spans is None:
            off = self.offsets
            self._spans = [(off[a], off[b] - off[a], attributes(self.text[a:b]) if self.unit == WORD else 0) for a, b in pieces(self.text, self.unit)]
        return self._spans

    def within(self, start: int, length: int) -> List[Tuple[int, int, int]]:
        return [t for t in self.tokens() if t[0] < start + length and t[0] + t[1] > start]


def _cutter(R: Runtime, obj: int) -> Cutter:
    st = R.state.get(obj)
    if not isinstance(st, Cutter):
        st = R.state[obj] = Cutter(WORD)
    return st


@_new("NLTokenizer", "initWithUnit:")
def _tokenizer_init(R, obj, sel):
    R.state[obj] = Cutter(R.x(2) & 3)
    R.ret(obj)


@_new("NLTokenizer", "unit")
def _tokenizer_unit(R, obj, sel):
    R.ret(_cutter(R, obj).unit)


@_new("NLTokenizer", "string")
def _tokenizer_string(R, obj, sel):
    text = _cutter(R, obj).text
    R.ret(new_string(R, text) if text else 0)


@_new("NLTokenizer", "setString:")
def _tokenizer_set(R, obj, sel):
    _cutter(R, obj).give(py_str(R, R.x(2)) if R.x(2) else "")


@_new("NLTokenizer", "setLanguage:")
def _tokenizer_language(R, obj, sel):
    pass


@_new("NLTokenizer", "tokenRangeAtIndex:", "tokenRangeForRange:")
def _tokenizer_at(R, obj, sel):
    from .corefoundation import _ret_range

    c, at = _cutter(R, obj), R.x(2)
    found = c.within(at, max(R.x(3), 1) if sel.endswith("Range:") else 1)
    if found:                                            # (from where the first begins to where the last ends)
        _ret_range(R, found[0][0], found[-1][0] + found[-1][1] - found[0][0])
    else:
        _ret_range(R, 0x7FFFFFFFFFFFFFFF, 0)


@_new("NLTokenizer", "tokensForRange:")
def _tokenizer_all(R, obj, sel):
    R.ret(new_array(R, [new_range_value(R, a, n) for a, n, _k in _cutter(R, obj).within(R.x(2), R.x(3))]))


@_new("NLTokenizer", "enumerateTokensInRange:usingBlock:")
def _tokenizer_each(R, obj, sel):
    found, block, stop = _cutter(R, obj).within(R.x(2), R.x(3)), R.x(4), _stop_cell(R)
    for a, n, kind in found:
        call_block(R, block, a, n, kind, stop)
        if R.m.u64(stop) & 0xFF:
            break


# ======================================================================= NLLanguageRecognizer

def _likely(R: Runtime, obj: int) -> Dict[str, float]:
    st = R.state.get(obj) or {}
    found = guesses(st.get("text", ""))
    for k, much in (st.get("hints") or {}).items():
        if k in found:
            found[k] *= 1.0 + 10.0 * float(much)
    only = st.get("only")
    if only:
        found = {k: v for k, v in found.items() if k in only} or {k: 1.0 / len(only) for k in only if found}
    whole = sum(found.values())
    return dict(sorted(((k, v / whole) for k, v in found.items()), key=lambda e: -e[1])) if whole else {}


@_cls_new("NLLanguageRecognizer", "dominantLanguageForString:")
def _recognize(R, cls, sel):
    found = guesses(py_str(R, R.x(2)) if R.x(2) else "")
    R.ret(new_string(R, next(iter(found))) if found else 0)


@_new("NLLanguageRecognizer", "init", "reset")
def _recognizer_init(R, obj, sel):
    R.state[obj] = {}
    R.ret(obj)


@_new("NLLanguageRecognizer", "processString:")
def _recognizer_process(R, obj, sel):
    st = R.state.setdefault(obj, {})
    st["text"] = st.get("text", "") + (py_str(R, R.x(2)) if R.x(2) else "")


@_new("NLLanguageRecognizer", "dominantLanguage")
def _recognizer_dominant(R, obj, sel):
    found = _likely(R, obj)
    R.ret(new_string(R, next(iter(found))) if found else 0)


@_new("NLLanguageRecognizer", "languageHypothesesWithMaximum:")
def _recognizer_all(R, obj, sel):
    R.ret(from_python(R, dict(list(_likely(R, obj).items())[:R.x(2) & 0xFFFF])))


@_new("NLLanguageRecognizer", "languageHints", "languageConstraints")
def _recognizer_told(R, obj, sel):
    st = R.state.get(obj) or {}
    R.ret(from_python(R, st.get("hints") or {} if sel.endswith("Hints") else st.get("only") or []))


@_new("NLLanguageRecognizer", "setLanguageHints:", "setLanguageConstraints:")
def _recognizer_tell(R, obj, sel):
    from .foundation import to_python

    R.state.setdefault(obj, {})["hints" if sel == "setLanguageHints:" else "only"] = to_python(R, R.x(2)) if R.x(2) else None


# ======================================================================= CFStringTokenizer

@libc("CFStringTokenizerCreate")
def _cf_tokenizer(L):
    """(allocator, string, CFRange range, options, locale)"""
    R = _R(L)
    obj = R.alloc(R.host("__NSCFType"), 16)
    _cf_give(R, obj, L.arg(1), L.arg(2), L.arg(3), L.arg(4) & 0xFF)
    L.ret(obj)


def _cf_give(R: Runtime, obj: int, string: int, start: int, length: int, unit: int) -> None:
    text = py_str(R, string)
    offsets = utf16_offsets(text)
    part = text[_py_index(offsets, start):_py_index(offsets, start + length)]
    if unit < 3:                                         # kCFStringTokenizerUnitWord, ...Sentence, ...Paragraph
        found = pieces(part, unit)
    else:                                                # ...LineBreak, ...WordBoundary
        found = [m.span() for m in re.finditer(r"\S+\s*|^\s+" if unit == 3 else r"\w+|\s+|[^\w\s]", part)]
    off = utf16_offsets(part)
    R.state[obj] = {"pieces": [(start + off[a], off[b] - off[a]) for a, b in found if b > a], "at": -1, "unit": unit}


@libc("CFStringTokenizerSetString")
def _cf_set_string(L):
    R = _R(L)
    _cf_give(R, L.arg(0), L.arg(1), L.arg(2), L.arg(3), R.state[L.arg(0)]["unit"])


@libc("CFStringTokenizerAdvanceToNextToken")
def _cf_next(L):
    t = _R(L).state[L.arg(0)]
    t["at"] += 1
    L.ret(1 if t["at"] < len(t["pieces"]) else 0)


@libc("CFStringTokenizerGoToTokenAtIndex")
def _cf_go(L):
    t = _R(L).state[L.arg(0)]
    t["at"] = next((i for i, (a, n) in enumerate(t["pieces"]) if a <= L.arg(1) < a + n), len(t["pieces"]))
    L.ret(1 if t["at"] < len(t["pieces"]) else 0)


@libc("CFStringTokenizerGetCurrentTokenRange")
def _cf_range(L):
    from .corefoundation import _ret_range

    t = _R(L).state[L.arg(0)]
    _ret_range(L, *(t["pieces"][t["at"]] if 0 <= t["at"] < len(t["pieces"]) else (0xFFFFFFFFFFFFFFFF, 0)))


@libc("CFStringTokenizerCopyBestStringLanguage")
def _cf_language(L):
    R = _R(L)
    text = py_str(R, L.arg(0))
    offsets = utf16_offsets(text)
    found = guesses(text[_py_index(offsets, L.arg(1)):_py_index(offsets, L.arg(1) + L.arg(2))])
    L.ret(new_string(R, next(iter(found))) if found else 0)


# ======================================================================= Dictionary Services

@libc("DCSGetTermRangeInString")
def _term_range(L):
    """Which words from a place on a dictionary has something about: none, as there is no dictionary here."""
    L.ret(-1)                                               # kCFNotFound
    L.m.set_x(1, 0)


@libc("DCSCopyTextDefinition")
def _text_definition(L):
    L.ret(0)
