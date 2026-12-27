"""Regular expressions as ICU reads them (NSRegularExpression, NSString, predicates, libicucore), carried out by Python's re.

A pattern is read into a tree and written again for Python, for the kind of text it is used on: texts in ASCII (nearly all) get short
classes, others the full ones of Unicode. Groups keep their numbers and names.
"""

from __future__ import annotations

import functools
import itertools
import re
import sys
import unicodedata
from typing import Callable, Dict, List, Optional, Tuple

Ranges = List[Tuple[int, int]]
ASCII, BMP, ALL = 0x7F, 0xFFFF, 0x10FFFF
_ENDS = "\n\x0b\x0c\r\x85\u2028\u2029"                       # what ends a line
_NEW = sys.version_info >= (3, 11)                          # possessive quantifiers and atomic groups
MOST = 512                                                  # ways to write what a look-behind may see

_error = getattr(re, "PatternError", re.error)


# ======================================================================= sets of characters

def joined(ranges) -> Ranges:
    out: Ranges = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1] + 1:
            if b > out[-1][1]:
                out[-1] = out[-1][0], b
        else:
            out.append((a, b))
    return out


def inverted(ranges: Ranges, limit: int) -> Ranges:
    out, at = [], 0
    for a, b in ranges:
        if a > at:
            out.append((at, a - 1))
        at = b + 1
    if at <= limit:
        out.append((at, limit))
    return out


def common(one: Ranges, two: Ranges) -> Ranges:
    out, i, j = [], 0, 0
    while i < len(one) and j < len(two):
        a, b = max(one[i][0], two[j][0]), min(one[i][1], two[j][1])
        if a <= b:
            out.append((a, b))
        if one[i][1] < two[j][1]:
            i += 1
        else:
            j += 1
    return out


def _known(limit: int):
    """The characters worth asking about up to a limit."""
    if limit <= BMP:
        return range(limit + 1)
    return itertools.chain(range(0x323B0), range(0xE0000, 0xE01F0))


def _where(limit: int, test: Callable[[str], bool]) -> Ranges:
    return joined((c, c) for c in _known(limit) if test(chr(c)))


@functools.lru_cache(None)
def _categories(limit: int) -> Dict[str, Ranges]:
    found: Dict[str, list] = {}
    for c in _known(limit):
        kind = unicodedata.category(chr(c))
        runs = found.setdefault(kind, [])
        if runs and runs[-1][1] == c - 1:
            runs[-1][1] = c
        else:
            runs.append([c, c])
    if limit > BMP:
        found.setdefault("Cn", []).extend([[0x323B0, 0xDFFFF], [0xE01F0, 0xEFFFF], [0xFFFFE, 0xFFFFF], [0x10FFFE, 0x10FFFF]])
        found.setdefault("Co", []).extend([[0xF0000, 0xFFFFD], [0x100000, 0x10FFFD]])
    return {k: [(a, b) for a, b in v] for k, v in found.items()}


_LONG = {
    "letter": "L", "casedletter": "LC", "uppercaseletter": "Lu", "lowercaseletter": "Ll", "titlecaseletter": "Lt", "modifierletter": "Lm",
    "otherletter": "Lo", "mark": "M", "combiningmark": "M", "nonspacingmark": "Mn", "spacingmark": "Mc", "enclosingmark": "Me",
    "number": "N", "decimalnumber": "Nd", "letternumber": "Nl", "othernumber": "No", "punctuation": "P", "connectorpunctuation": "Pc",
    "dashpunctuation": "Pd", "openpunctuation": "Ps", "closepunctuation": "Pe", "initialpunctuation": "Pi", "finalpunctuation": "Pf",
    "otherpunctuation": "Po", "symbol": "S", "mathsymbol": "Sm", "currencysymbol": "Sc", "modifiersymbol": "Sk", "othersymbol": "So",
    "separator": "Z", "spaceseparator": "Zs", "lineseparator": "Zl", "paragraphseparator": "Zp", "other": "C", "control": "Cc", "format": "Cf",
    "surrogate": "Cs", "privateuse": "Co", "unassigned": "Cn"}
_SHORT = {k.lower(): k for k in {*_LONG.values()}}
_SPACE = [(9, 13), (32, 32), (0x85, 0x85), (0xA0, 0xA0), (0x1680, 0x1680), (0x2000, 0x200A), (0x2028, 0x2029), (0x202F, 0x202F),
          (0x205F, 0x205F), (0x3000, 0x3000)]
_HAN = [(0x2E80, 0x2E99), (0x2E9B, 0x2EF3), (0x2F00, 0x2FD5), (0x3005, 0x3005), (0x3007, 0x3007), (0x3021, 0x3029), (0x3038, 0x303B),
        (0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFA6D), (0xFA70, 0xFAD9), (0x20000, 0x323AF)]
_EMOJI = """23 2a 30-39 a9 ae 203c 2049 2122 2139 2194-2199 21a9-21aa 231a-231b 2328 23cf 23e9-23f3 23f8-23fa 24c2 25aa-25ab 25b6 25c0
 25fb-25fe 2600-2604 260e 2611 2614-2615 2618 261d 2620 2622-2623 2626 262a 262e-262f 2638-263a 2640 2642 2648-2653 265f-2660 2663 2665-2666
 2668 267b 267e-267f 2692-2697 2699 269b-269c 26a0-26a1 26a7 26aa-26ab 26b0-26b1 26bd-26be 26c4-26c5 26c8 26ce-26cf 26d1 26d3-26d4
 26e9-26ea 26f0-26f5 26f7-26fa 26fd 2702 2705 2708-270d 270f 2712 2714 2716 271d 2721 2728 2733-2734 2744 2747 274c 274e 2753-2755 2757
 2763-2764 2795-2797 27a1 27b0 27bf 2934-2935 2b05-2b07 2b1b-2b1c 2b50 2b55 3030 303d 3297 3299 1f004 1f0cf 1f170-1f171 1f17e-1f17f 1f18e
 1f191-1f19a 1f1e6-1f1ff 1f201-1f202 1f21a 1f22f 1f232-1f23a 1f250-1f251 1f300-1f321 1f324-1f393 1f396-1f397 1f399-1f39b 1f39e-1f3f0
 1f3f3-1f3f5 1f3f7-1f4fd 1f4ff-1f53d 1f549-1f54e 1f550-1f567 1f56f-1f570 1f573-1f57a 1f587 1f58a-1f58d 1f590 1f595-1f596 1f5a4-1f5a5 1f5a8
 1f5b1-1f5b2 1f5bc 1f5c2-1f5c4 1f5d1-1f5d3 1f5dc-1f5de 1f5e1 1f5e3 1f5e8 1f5ef 1f5f3 1f5fa-1f64f 1f680-1f6c5 1f6cb-1f6d2 1f6d5-1f6d7
 1f6dc-1f6e5 1f6e9 1f6eb-1f6ec 1f6f0 1f6f3-1f6fc 1f7e0-1f7eb 1f7f0 1f90c-1f93a 1f93c-1f945 1f947-1f9ff 1fa70-1faff"""


def _emoji() -> Ranges:
    return [(int(a, 16), int(b or a, 16)) for a, _dash, b in (one.partition("-") for one in _EMOJI.split())]


def _presented(limit: int) -> Ranges:
    from .gui.emoji import _OWN

    return joined((ord(m[1]), ord(m[2] or m[1])) for m in re.finditer("(.)(?:-(.))?", _OWN))


def _of(*kinds: str):
    return lambda limit: joined(r for k, rs in _categories(limit).items() if k in kinds or k[0] in kinds for r in rs)


_PROPERTIES: Dict[str, Callable[[int], Ranges]] = {
    "any": lambda limit: [(0, limit)], "assigned": lambda limit: inverted(property_of("Cn", limit), limit), "ascii": lambda limit: [(0, ASCII)],
    "alphabetic": lambda limit: joined([*_of("L", "Nl", "Mc")(limit), (0x24B6, 0x24E9)]),
    "uppercase": lambda limit: joined([*_of("Lu")(limit), (0x2160, 0x216F), (0x24B6, 0x24CF)]),
    "lowercase": lambda limit: joined([*_of("Ll")(limit), (0xAA, 0xAA), (0xBA, 0xBA), (0x2170, 0x217F), (0x24D0, 0x24E9)]),
    "whitespace": lambda limit: _SPACE, "space": lambda limit: _SPACE,
    "blank": lambda limit: joined([(9, 9), *_of("Zs")(limit)]), "hexdigit": lambda limit: [(48, 57), (65, 70), (97, 102), (0xFF10, 0xFF19),
                                                                                           (0xFF21, 0xFF26), (0xFF41, 0xFF46)],
    "asciihexdigit": lambda limit: [(48, 57), (65, 70), (97, 102)], "xdigit": lambda limit: joined([*_of("Nd")(limit), (65, 70), (97, 102)]),
    "word": lambda limit: joined([*property_of("alphabetic", limit), *_of("M", "Nd", "Pc")(limit), (0x200C, 0x200D)]),
    "alnum": lambda limit: joined([*property_of("alphabetic", limit), *_of("Nd")(limit)]),
    "graph": lambda limit: inverted(joined([*_SPACE, *_of("Cc", "Cs", "Cn")(limit)]), limit),
    "print": lambda limit: joined([*property_of("graph", limit), *_of("Zs")(limit)]),
    "ideographic": lambda limit: _HAN, "emoji": lambda limit: _emoji(), "emojipresentation": _presented,
    "extendedpictographic": lambda limit: [r for r in _emoji() if r[0] > 0x39 and r != (0x1F1E6, 0x1F1FF)],
    "emojimodifier": lambda limit: [(0x1F3FB, 0x1F3FF)], "regionalindicator": lambda limit: [(0x1F1E6, 0x1F1FF)],
    "variationselector": lambda limit: [(0x180B, 0x180D), (0xFE00, 0xFE0F), (0xE0100, 0xE01EF)],
    "lc": _of("Lu", "Ll", "Lt"), "idstart": _of("L", "Nl"), "idcontinue": lambda limit: joined(_of("L", "Nl", "M", "Nd", "Pc")(limit)),
    "han": lambda limit: _HAN, "dash": _of("Pd"), "math": _of("Sm"), "graphemeextend": _of("Mn", "Me"),
}
_SAME = {"alpha": "alphabetic", "upper": "uppercase", "lower": "lowercase", "digit": "nd", "punct": "p", "cntrl": "cc", "wspace": "whitespace",
         "hex": "hexdigit", "ahex": "asciihexdigit", "ideo": "ideographic", "hani": "han", "xids": "idstart", "xidstart": "idstart", "ids": "idstart",
         "xidc": "idcontinue", "xidcontinue": "idcontinue", "idc": "idcontinue", "epres": "emojipresentation", "extpict": "extendedpictographic",
         "ri": "regionalindicator", "vs": "variationselector", "latn": "latin", "grek": "greek", "cyrl": "cyrillic", "hira": "hiragana",
         "kana": "katakana", "hang": "hangul", "hebr": "hebrew", "deva": "devanagari", "armn": "armenian", "geor": "georgian", "grext": "graphemeextend"}


def _script(name: str, limit: int) -> Ranges:
    """The letters of a script, by their names (Python has no table of scripts)."""
    first = name.upper()

    def test(c: str) -> bool:
        said = unicodedata.name(c, "")
        said = said[10:] if said.startswith(("FULLWIDTH ", "HALFWIDTH ")) else said
        return said.startswith(first + " ") and unicodedata.category(c)[0] in "LMN"
    return _where(limit, test)


@functools.lru_cache(None)
def property_of(name: str, limit: int) -> Ranges:
    r"""The characters with a property, as in \p{name} and [:name:]."""
    key = re.sub(r"[\s_-]", "", name).lower()
    kind, equals, value = key.partition("=")
    if equals:
        if value in ("yes", "y", "t", "true", "no", "n", "f", "false") and kind not in ("gc", "generalcategory", "sc", "script", "scx"):
            found = property_of(kind, limit)
            return found if value[0] in "yt" else inverted(found, limit)
        if kind not in ("gc", "generalcategory", "sc", "script", "scx", "scriptextensions"):
            raise _error(f"unknown property {name}")
        key = value
    key = _SAME.get(key, key)
    if key in _PROPERTIES:
        found = _PROPERTIES[key](limit)
    else:
        short = _LONG.get(key) or _SHORT.get(key)
        found = _of(short)(limit) if short else _script(key, limit) if key.isalpha() and len(key) > 2 else []
        if not short and not found and not (key.isalpha() and len(key) > 2 and _script(key, ALL)):
            raise _error(f"unknown property {name}")
    return common(joined(found), [(0, limit)])


@functools.lru_cache(None)
def _cased(limit: int) -> List[Tuple[int, int]]:
    """Letters and what they are in the other case."""
    out = []
    for c in _known(limit):
        for other in {chr(c).lower(), chr(c).upper(), chr(c).title()}:
            if len(other) == 1 and ord(other) != c:
                out.append((c, ord(other)))
    return out


def in_any_case(ranges: Ranges, limit: int) -> Ranges:
    if not any(b >= 65 for _a, b in ranges):
        return ranges
    from bisect import bisect_right

    starts = [a for a, _b in ranges]

    def has(c: int) -> bool:
        i = bisect_right(starts, c) - 1
        return i >= 0 and c <= ranges[i][1]
    more = [(other, other) for c, other in _cased(limit) if has(c)]
    return common(joined([*ranges, *more]), [(0, limit)]) if more else ranges


def value_of(tree: tuple, limit: int, fold: bool) -> Ranges:
    """The characters of a set as it was read."""
    what = tree[0]
    if what == "range":
        found = common([(tree[1], tree[2])], [(0, limit)])
        return in_any_case(found, limit) if fold else found
    if what == "named":
        found = property_of(tree[1], limit)
        return in_any_case(found, limit) if fold else found
    if what == "not":
        return inverted(value_of(tree[1], limit, fold), limit)
    if what == "any of":
        plain = [t for t in tree[1] if t[0] == "range"]
        found = joined(r for t in tree[1] if t[0] != "range" for r in value_of(t, limit, fold))
        simple = common(joined((t[1], t[2]) for t in plain), [(0, limit)])
        return joined([*found, *(in_any_case(simple, limit) if fold else simple)])
    one, two = value_of(tree[1], limit, fold), value_of(tree[2], limit, fold)
    return common(one, two if what == "both" else inverted(two, limit))


def _char(c: int) -> str:
    return chr(c) if 48 <= c <= 57 or 65 <= c <= 90 or 97 <= c <= 122 else f"\\x{c:02x}" if c < 256 else f"\\u{c:04x}" if c < 65536 else f"\\U{c:08x}"


def written(ranges: Ranges, limit: int) -> str:
    """A set for Python."""
    if not ranges:
        return "(?!)"
    others = inverted(ranges, limit)
    if not others:
        return r"[\s\S]"
    no = len(others) < len(ranges) or ranges[-1][1] == limit
    return "[" + ("^" if no else "") + "".join(_char(a) if a == b else f"{_char(a)}-{_char(b)}" for a, b in (others if no else ranges)) + "]"


# ======================================================================= reading

class Flags:
    __slots__ = ("i", "s", "m", "x", "d")

    def __init__(self, i=False, s=False, m=False, x=False, d=False):
        self.i, self.s, self.m, self.x, self.d = i, s, m, x, d

    def copy(self):
        return Flags(self.i, self.s, self.m, self.x, self.d)


_CLASSES = {"d": "nd", "w": "word", "s": "space", "h": "blank"}
_SIGNS = {"n": 10, "t": 9, "r": 13, "f": 12, "a": 7, "e": 27}
_LINE_ENDS = ("any of", [("range", 10, 13), ("range", 0x85, 0x85), ("range", 0x2028, 0x2029)])


class Reader:
    """Trees: ("char", c)  ("set", tree, fold)  ("dot", s, d)  ("start"|"end", m, d)  ("text", for Python)  ("edge", yes)  ("line end",)
    ("cluster",)  ("all", [parts])  ("either", [ways])  ("group", number, name, tree)  ("plain", tree)  ("atomic", tree)  ("look", ahead, yes, tree)
    ("times", tree, least, most, how)  ("case", fold, tree)  ("back", number or name)."""

    def __init__(self, source: str, flags: Flags):
        self.s, self.i, self.flags, self.groups = source, 0, flags, 0
        self.names: Dict[str, int] = {}
        self.backs: List[object] = []

    def fail(self, why: str):
        raise _error(why, self.s, min(self.i, len(self.s)))

    def read(self) -> tuple:
        fold = self.flags.i
        tree = self.ways(fold)
        if self.i < len(self.s):
            self.fail("unbalanced parenthesis")
        for back in self.backs:
            if back not in self.names if isinstance(back, str) else back > self.groups:
                self.fail(f"no such group: {back}")
        return ("case", True, tree) if fold else tree

    def ways(self, fold: bool) -> tuple:
        """Up to the end of the group. fold: whether what this stands in takes letters in any case."""
        ways = [self.way(fold)]
        while self.i < len(self.s) and self.s[self.i] == "|":
            self.i += 1
            ways.append(self.way(fold))
        return ways[0] if len(ways) == 1 else ("either", ways)

    def skip(self) -> None:
        while self.flags.x and self.i < len(self.s):
            if self.s[self.i] in " \t\n\r\x0b\x0c\x85\u200e\u200f\u2028\u2029":
                self.i += 1
            elif self.s[self.i] == "#":
                while self.i < len(self.s) and self.s[self.i] not in _ENDS:
                    self.i += 1
            else:
                break

    def way(self, fold: bool) -> tuple:
        done: List[tuple] = []
        parts: List[tuple] = []
        now = self.flags.i

        def close():
            if parts:
                done.append(("case", now, ("all", list(parts))) if now != fold else ("all", list(parts)))
                parts.clear()
        while True:
            self.skip()
            if self.i >= len(self.s) or self.s[self.i] in "|)":
                break
            part = self.one()
            if self.flags.i != now:                       # (?i) counts from here to the end of the group
                close()
                now = self.flags.i
            if part is None:
                continue
            if isinstance(part, list):                    # \Q...\E: a quantifier belongs to the last one
                parts.extend(part[:-1])
                part = part[-1]
            parts.append(self.times(part))
        close()
        return done[0] if len(done) == 1 else ("all", done)

    def times(self, part: tuple) -> tuple:
        while True:
            self.skip()
            c = self.s[self.i:self.i + 1]
            if c == "{":
                m = re.compile(r"\{\s*(\d+)\s*(,)?\s*(\d+)?\s*\}").match(self.s, self.i)
                if not m:
                    self.fail("error in {min,max} interval")
                least = int(m[1])
                most = int(m[3]) if m[3] else None if m[2] else least
                if most is not None and most < least:
                    self.fail("the least of an interval is more than the most")
                self.i = m.end()
            elif c and c in "*+?":
                least, most = {"*": (0, None), "+": (1, None), "?": (0, 1)}[c]
                self.i += 1
            else:
                return part
            how = self.s[self.i:self.i + 1]
            how = how if how and how in "?+" else ""
            self.i += len(how)
            part = ("times", part, least, most, how)

    def one(self):
        s, c = self.s, self.s[self.i]
        self.i += 1
        if c == "\\":
            return self.escape()
        if c == "[":
            return ("set", self.set(), self.flags.i)
        if c == "(":
            return self.parenthesis()
        if c == ".":
            return ("dot", self.flags.s, self.flags.d)
        if c == "^":
            return ("start", self.flags.m, self.flags.d)
        if c == "$":
            return ("end", self.flags.m, self.flags.d)
        if c in "*+?{":
            self.i -= 1
            self.fail("nothing to repeat" if c != "{" else "a { that is not an interval must be escaped")
        if "\ud800" <= c <= "\udbff" and "\udc00" <= s[self.i:self.i + 1] <= "\udfff":
            return ("char", ord(c))                       # (text by UTF-16 units: the other half comes by itself)
        return ("char", ord(c))

    # ---------------------------------------------------------------- (...)
    def parenthesis(self):
        s = self.s
        if s[self.i:self.i + 1] != "?":
            self.groups += 1
            return self.inside(lambda tree, n=self.groups: ("group", n, None, tree))
        for sign, make in (("?:", lambda t: ("plain", t)), ("?>", lambda t: ("atomic", t)), ("?=", lambda t: ("look", True, True, t)),
                           ("?!", lambda t: ("look", True, False, t)), ("?<=", lambda t: ("look", False, True, t)),
                           ("?<!", lambda t: ("look", False, False, t))):
            if s.startswith(sign, self.i):
                self.i += len(sign)
                return self.inside(make)
        if s.startswith("?#", self.i):
            end = s.find(")", self.i)
            if end < 0:
                self.fail("missing ), unterminated comment")
            self.i = end + 1
            return None
        m = re.compile(r"\?<([A-Za-z][A-Za-z0-9]*)>").match(s, self.i)
        if m:
            self.i = m.end()
            self.groups += 1
            if m[1] in self.names:
                self.fail(f"the group name {m[1]} is there twice")
            self.names[m[1]] = self.groups
            return self.inside(lambda tree, n=self.groups, name=m[1]: ("group", n, name, tree))
        m = re.compile(r"\?([ismxdw]*)(?:-([ismxdw]*))?([:)])").match(s, self.i)
        if not m:
            self.fail("unknown kind of parenthesis")
        self.i = m.end()
        changed = self.flags.copy()
        for letters, on in ((m[1], True), (m[2] or "", False)):
            for c in letters:
                if c != "w":
                    setattr(changed, c, on)
        if m[3] == ")":
            self.flags = changed
            return None
        fold, before, self.flags = self.flags.i, self.flags, changed
        tree = self.inside(lambda tree: ("plain", tree), changed.i)
        self.flags = before
        return ("plain", ("case", changed.i, tree)) if changed.i != fold else tree

    def inside(self, make, fold: Optional[bool] = None):
        before = self.flags
        self.flags = before.copy()
        tree = self.ways(before.i if fold is None else fold)
        self.flags = before
        if self.s[self.i:self.i + 1] != ")":
            self.fail("missing ), unterminated subpattern")
        self.i += 1
        return make(tree)

    # ---------------------------------------------------------------- \...
    def code(self, c: str) -> Optional[int]:
        """What stands for one character; None if it is something else."""
        s = self.s
        if c in _SIGNS:
            return _SIGNS[c]
        if c in "uU":
            m = re.compile("[0-9a-fA-F]{%d}" % (4 if c == "u" else 8)).match(s, self.i)
            if not m:
                self.fail(f"incomplete escape \\{c}")
            self.i = m.end()
            n = int(m[0], 16)
            low = re.compile(r"\\u([dD][c-fC-F][0-9a-fA-F]{2})").match(s, self.i) if 0xD800 <= n < 0xDC00 else None
            if low:
                self.i = low.end()
                n = 0x10000 + ((n - 0xD800) << 10) + int(low[1], 16) - 0xDC00
            if n > ALL:
                self.fail("no such character")
            return n
        if c == "x":
            m = re.compile(r"\{\s*([0-9a-fA-F]{1,8})\s*\}|([0-9a-fA-F]{1,2})").match(s, self.i)
            if not m or int(m[1] or m[2], 16) > ALL:
                self.fail("incomplete escape \\x")
            self.i = m.end()
            return int(m[1] or m[2], 16)
        if c == "0":
            m = re.compile("[0-3]?[0-7]{1,2}").match(s, self.i)
            if not m:
                self.fail("an octal number must follow \\0")
            self.i = m.end()
            return int(m[0], 8)
        if c == "c" and self.i < len(s):
            self.i += 1
            return ord(s[self.i - 1]) & 0x1F
        if c == "N":
            m = re.compile(r"\{([^}]+)\}").match(s, self.i)
            try:
                found = ord(unicodedata.lookup(m[1])) if m else None
            except KeyError:
                found = None
            if found is None:
                self.fail("no such character name")
            self.i = m.end()
            return found
        return None if c.isascii() and c.isalnum() else ord(c)

    def named(self, c: str) -> Optional[tuple]:
        r"""\p{...} and the classes with a letter."""
        if c in "pP":
            m = re.compile(r"\{\s*(\^?)([^}]+)\}|()([A-Za-z])").match(self.s, self.i)
            if not m:
                self.fail(f"incomplete escape \\{c}")
            self.i = m.end()
            tree = ("named", m[2] or m[4])
            property_of(tree[1], ASCII)                          # (an unknown one is a mistake)
            return ("not", tree) if (c == "P") != bool(m[1]) else tree
        if c in "vV":
            return ("not", _LINE_ENDS) if c == "V" else _LINE_ENDS
        if c.lower() in _CLASSES:
            tree = ("named", _CLASSES[c.lower()])
            return ("not", tree) if c.isupper() else tree
        return None

    def escape(self):
        s = self.s
        if self.i >= len(s):
            self.fail("a backslash at the end")
        c = s[self.i]
        self.i += 1
        if c == "Q":
            end = s.find("\\E", self.i)
            text = s[self.i:end] if end >= 0 else s[self.i:]
            self.i = end + 2 if end >= 0 else len(s)
            return [("char", ord(q)) for q in text] or None
        if c == "E":
            return None
        if c in "dDwW":
            return ("class", c)
        found = self.named(c)
        if found is not None:
            return ("set", found, self.flags.i)
        if c in "bB":
            return ("edge", c == "b")
        if c in "AG":                                          # (\G: where the last one ended; only right for the first)
            return ("text", r"\A")
        if c == "Z":
            return ("end", False, self.flags.d)
        if c == "z":
            return ("text", r"\Z")
        if c == "R":
            return ("line end",)
        if c == "X":
            return ("cluster",)
        if c == "k":
            m = re.compile(r"<([A-Za-z][A-Za-z0-9]*)>").match(s, self.i)
            if not m:
                self.fail("a group's name must follow \\k")
            self.i = m.end()
            self.backs.append(m[1])
            return ("back", m[1])
        if c in "123456789":
            all_groups = len(re.findall(r"(?<!\\)\((?!\?)|\(\?<[A-Za-z]", s))
            n = int(c)
            while s[self.i:self.i + 1].isdigit() and n * 10 + int(s[self.i]) <= all_groups:
                n = n * 10 + int(s[self.i])
                self.i += 1
            self.backs.append(n)
            return ("back", n)
        code = self.code(c)
        if code is None:
            self.fail(f"bad escape \\{c}")
        return ("char", code)

    # ---------------------------------------------------------------- [...]
    def set(self) -> tuple:
        """After the [. Operators bind less than what stands side by side."""
        s = self.s
        m = re.compile(r":(\^?)([\w\s=-]+):\]").match(s, self.i)
        if m:
            self.i = m.end()
            property_of(m[2], ASCII)
            return ("not", ("named", m[2])) if m[1] else ("named", m[2])
        no = s[self.i:self.i + 1] == "^"
        self.i += no
        left: Optional[tuple] = None
        op, items, first = "", [], True

        def close():
            nonlocal left, items
            now = ("any of", items)
            left = now if left is None else ("both" if op == "&&" else "without", left, now)
            items = []
        while True:
            if self.i >= len(s):
                self.fail("unterminated character set")
            c = s[self.i]
            if c == "]" and not first:
                self.i += 1
                close()
                return ("not", left) if no else left
            first = False
            if s.startswith(("&&", "--"), self.i) and (c == "&" or s[self.i + 2:self.i + 3] == "[" or items and s[self.i + 2:self.i + 3] != "]"):
                close()
                op = s[self.i:self.i + 2]
                self.i += 2
                continue
            self.i += 1
            if self.flags.x and c in " \t\n\r\x0b\x0c":
                continue
            if c == "[":
                items.append(self.set())
                continue
            if c == "\\":
                e = s[self.i:self.i + 1]
                self.i += 1
                if e == "Q":
                    end = s.find("\\E", self.i)
                    text = s[self.i:end] if end >= 0 else s[self.i:]
                    self.i = end + 2 if end >= 0 else len(s)
                    items += [("range", ord(q), ord(q)) for q in text]
                    continue
                found = self.named(e) if e else None
                if found is not None:
                    items.append(found)
                    continue
                code = 8 if e == "b" else self.code(e) if e else None
                if code is None:
                    self.fail(f"bad escape \\{e}")
            else:
                code = ord(c)
            last = code
            if s[self.i:self.i + 1] == "-" and s[self.i + 1:self.i + 2] not in ("]", "", "-", "["):
                at = self.i
                self.i += 1
                d = s[self.i]
                self.i += 1
                if d == "\\":
                    e = s[self.i:self.i + 1]
                    if e and e in "dDwWsShHvVpP":                 # (a dash beside a class is one)
                        self.i, last = at, code
                    else:
                        self.i += 1
                        last = 8 if e == "b" else self.code(e) if e else None
                        if last is None:
                            self.fail(f"bad escape \\{e}")
                else:
                    last = ord(d)
                if last < code:
                    self.fail("a range that ends before it begins")
            items.append(("range", code, last))


# ======================================================================= writing for Python

_MARKS = ("any of", [("named", "m"), ("range", 0x200D, 0x200D), ("range", 0x1F3FB, 0x1F3FF), ("range", 0xE0020, 0xE007F)])
_ZERO = ("start", "end", "text", "edge", "look")


class Writer:
    """limit: the last character texts have; odd: whether there are some for which Python's own \\w and \\b are not ICU's."""

    def __init__(self, limit: int, odd: bool):
        self.limit, self.odd = limit, odd

    def set(self, tree, fold: bool) -> str:
        return written(value_of(tree, self.limit, fold), self.limit)

    def atom(self, t: tuple) -> str:
        """So that a quantifier takes all of it."""
        text = self.write(t)
        return text if t[0] in ("char", "set", "dot", "class", "group", "plain", "atomic") and not text.startswith("(?!") else f"(?:{text})"

    def write(self, t: tuple) -> str:
        what = t[0]
        if what == "char":
            return _char(t[1])
        if what == "all":
            return "".join(f"(?:{self.write(p)})" if p[0] == "either" else self.write(p) for p in t[1])
        if what == "times":
            _what, inner, least, most, how = t
            sign = {(0, None): "*", (1, None): "+", (0, 1): "?"}.get((least, most)) or \
                (f"{{{least}}}" if least == most else f"{{{least},{'' if most is None else most}}}")
            return self.atom(inner) + sign + (how if how != "+" or _NEW else "")
        if what == "set":
            return self.set(t[1], t[2])
        if what == "class":
            return self.set(("not", ("named", _CLASSES[t[1].lower()])) if t[1].isupper() else ("named", _CLASSES[t[1]]), False) if self.odd else "\\" + t[1]
        if what == "either":
            return "|".join(map(self.write, t[1]))
        if what == "group":
            return f"(?P<{t[2]}>{self.write(t[3])})" if t[2] else f"({self.write(t[3])})"
        if what == "plain":
            return f"(?:{self.write(t[1])})"
        if what == "atomic":
            return f"(?{'>' if _NEW else ':'}{self.write(t[1])})"
        if what == "case":
            return f"(?{'i' if t[1] else '-i'}:{self.write(t[2])})"
        if what == "back":
            return f"(?P={t[1]})" if isinstance(t[1], str) else f"(?:\\{t[1]})"
        if what == "text":
            return t[1]
        if what == "look":
            return f"(?{'=' if t[2] else '!'}{self.write(t[3])})" if t[1] else self.behind(t[3], t[2])
        ends = "\n" if self.limit == ASCII or t[-1] is True else _ENDS
        if what == "dot":
            return "(?s:.)" if t[1] else "." if ends == "\n" else f"[^{ends}]"
        if what == "start":
            if not t[1]:
                return r"\A"
            return r"(?:\A|(?<=\n)(?!\Z))" if ends == "\n" else rf"(?:\A|(?<=[{ends}])(?<!\r(?=\n))(?!\Z))"
        if what == "end":
            if ends == "\n":
                return r"(?=\n|\Z)" if t[1] else r"(?=\n?\Z)"
            return rf"(?:(?=[{ends}]|\Z)(?<!\r(?=\n)))" if t[1] else rf"(?:(?=(?:\r\n|[{ends}])?\Z)(?<!\r(?=\n)))"
        if what == "edge":
            if not self.odd:
                return r"\b" if t[1] else r"(?!\b)"
            w = self.set(("named", "word"), False)
            return f"(?:(?<={w})(?!{w})|(?<!{w})(?={w}))" if t[1] else f"(?:(?<={w})(?={w})|(?<!{w})(?!{w}))"
        if what == "line end":
            return f"(?{'>' if _NEW else ':'}\\r\\n|[{_ENDS}])"
        if what == "cluster":
            marks = self.set(_MARKS, False)
            return f"(?{'>' if _NEW else ':'}\\r\\n|[\U0001f1e6-\U0001f1ff]{{2}}|(?s:.)(?:{marks}|(?<=\u200d)(?s:.))*)"
        raise AssertionError(what)

    # ---------------------------------------------------------------- (?<=...)
    def behind(self, tree: tuple, yes: bool) -> str:
        """Python looks back over one length only: each length gets a look of its own."""
        ways: Dict[int, List[str]] = {}
        lost: List[tuple] = []
        for width, way in self.lengths(tree, lost):
            text = self.write(way)
            if text not in ways.setdefault(width, []):
                ways[width].append(text)
        looks = [f"(?<{'=' if yes else '!'}{'|'.join(texts)})" for _w, texts in sorted(ways.items())]
        text = looks[0] if len(looks) == 1 else f"(?:{'|'.join(looks)})" if yes else "".join(looks)
        # (groups that had to be taken apart: their numbers stay, they never catch anything)
        return "".join(f"(?:|(?!)(?P<{g[2]}>))" if g[2] else "(?:|(?!)())" for g in lost) + text

    def lengths(self, t: tuple, lost: List[tuple]) -> List[Tuple[int, tuple]]:
        """(width, a tree that is as wide as that) for all the ways a tree can match."""
        what = t[0]
        if what in _ZERO:
            return [(0, t)]
        if what in ("char", "set", "dot", "class"):
            return [(1, t)]
        if what == "line end":
            return [(2, ("text", r"\r\n")), (1, ("text", f"[{_ENDS}]"))]
        if what == "either":
            out = [w for way in t[1] for w in self.lengths(way, lost)]
        elif what in ("plain", "atomic"):
            out = [(n, (what, way)) for n, way in self.lengths(t[1], lost)]
        elif what == "case":
            out = [(n, ("case", t[1], way)) for n, way in self.lengths(t[2], lost)]
        elif what == "group":
            inner = self.lengths(t[3], lost)
            if len(inner) == 1 and not lost:
                return [(inner[0][0], ("group", t[1], t[2], inner[0][1]))]
            lost.append(t)
            out = [(n, ("plain", way)) for n, way in inner]
        elif what == "all":
            out = [(0, ("all", []))]
            for part in t[1]:
                more = self.lengths(part, lost)
                if len(out) * len(more) > MOST:
                    break
                out = [(a + b, ("all", [*one[1], two])) for a, one in out for b, two in more]
            else:
                return out
            raise _error("look-behind pattern matches must have a bounded maximum length")
        elif what == "times" and t[3] is not None:
            inner = self.lengths(t[1], lost)
            if len(inner) == 1:
                return [(inner[0][0] * k, ("times", inner[0][1], k, k, "")) for k in range(t[2], t[3] + 1)][:MOST]
            out = []
            for k in range(t[2], t[3] + 1):
                if len(inner) ** k > MOST:
                    raise _error("look-behind pattern matches must have a bounded maximum length")
                out += [(sum(w for w, _x in ways), ("all", [("plain", x) for _w, x in ways])) for ways in itertools.product(inner, repeat=k)]
        else:
            raise _error("look-behind pattern matches must have a bounded maximum length")
        if len(out) > MOST:
            raise _error("look-behind pattern matches must have a bounded maximum length")
        return out


@functools.lru_cache(None)
def _odd(limit: int):
    """Finds a character for which Python's \\w, \\d or \\b are not ICU's."""
    ours = _where(limit, lambda c: c.isalnum() or c == "_")
    theirs = property_of("word", limit)
    return re.compile(written(joined([*common(ours, inverted(theirs, limit)), *common(theirs, inverted(ours, limit))]), limit))


class Expression:
    """A pattern; of(text) is what to search a text with."""

    def __init__(self, source: str, i=False, x=False, s=False, m=False, unix=False, literal=False):
        self.source = source
        self._made: Dict[tuple, re.Pattern] = {}
        if literal:
            self.tree = ("case", True, ("text", re.escape(source))) if i else ("text", re.escape(source))
        else:
            self.tree = Reader(source, Flags(i, s, m, x, unix)).read()
        first = self._for(ASCII, False)                         # (mistakes show now)
        self.groups, self.names = first.groups, dict(first.groupindex)

    def _for(self, limit: int, odd: bool) -> re.Pattern:
        made = self._made.get((limit, odd))
        if made is None:
            made = self._made[limit, odd] = re.compile(Writer(limit, odd).write(self.tree))
        return made

    def of(self, text: str) -> re.Pattern:
        if text.isascii():
            if "\r" in text or "\x0b" in text or "\x0c" in text:
                return self._for(BMP, False)
            return self._for(ASCII, False)
        limit = BMP if max(text) <= "\uffff" else ALL
        return self._for(limit, _odd(limit).search(text) is not None)


@functools.lru_cache(512)
def expression(source: str, i=False, x=False, s=False, m=False, unix=False, literal=False) -> Expression:
    return Expression(source, i, x, s, m, unix, literal)
