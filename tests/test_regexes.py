"""Patterns as ICU reads them, carried out by Python (macrun/regexes.py)."""

import re

import pytest

from maclayer.macrun.regexes import expression


def found(pattern, text, **how):
    return [m.group() for m in expression(pattern, **how).of(text).finditer(text)]


@pytest.mark.parametrize("pattern,text,want", [
    (r"(?:^|[^\p{Letter}\p{Number}\-])(:[\w\-]*:?)$", "well :smi", [" :smi"]),
    (r"\p{Lu}\p{Ll}+", "Ärger über Öl", ["Ärger", "Öl"]),
    (r"\p{Script=Han}+", "日本 kana かな", ["日本"]),
    (r"\p{Greek}+|\P{ASCII}", "abγδ é", ["γδ", "é"]),
    (r"\p{Emoji_Presentation}", "1 ☎ 😀⌚", ["😀", "⌚"]),
    (r"[[:upper:][:digit:]]+", "ab12CDe", ["12CD"]),
    (r"[^[:space:]]+", "a b\u00a0c", ["a", "b", "c"]),
    # sets of sets
    (r"[a-z&&[^aeiou]]+", "hello world", ["h", "ll", "w", "rld"]),
    (r"[[a-z]--[lo]]+", "hello world", ["he", "w", "r", "d"]),
    (r"[\w-]+", "a-b c", ["a-b", "c"]),
    (r"[]a]+", "x]a", ["]a"]),
    (r"[^\W\d]+", "ab1_é", ["ab", "_é"]),
    # (?i) from here on, over what follows a | too, and in a group only up to its end
    (r"a(?i)b|c", "aB C ab Ab", ["aB", "C", "ab"]),
    (r"(?:(?i)x)x", "Xx XX", ["Xx"]),
    (r"(?i-s:A).", "ab", ["ab"]),
    # looking back at things of several lengths
    (r"(?<=a|bc)d", "ad bcd xd", ["d", "d"]),
    (r"(?<!\ba{1,3})x", "ax aax bx", ["x"]),
    (r"(?<=\$|EUR ?)\d+", "$5 EUR 6 EUR7 8", ["5", "6", "7"]),
    # what a letter is
    (r"\w+", "e\u0301te\u0301 हिन्दी", ["e\u0301te\u0301", "हिन्दी"]),
    (r"\bé\b", "é été", ["é"]),
    (r"\X", "e\u0301🇩🇪👋🏽a", ["e\u0301", "🇩🇪", "👋🏽", "a"]),
    (r"\Qa.b\E+", "a.bbb axb", ["a.bbb"]),
    (r"\x{1F600}|\u00e9|\N{EURO SIGN}", "😀é€", ["😀", "é", "€"]),
    (r"a\Rb", "a\r\nb a\nb", ["a\r\nb", "a\nb"]),
    (r"(?x) a \  b  # nothing", "a b", ["a b"]),
    (r"(?<n>.)\k<n>|(o)\2", "aab", ["aa"]),
])
def test_patterns(pattern, text, want):
    assert found(pattern, text) == want


def test_lines():
    text = "one\r\ntwo\rthree\u2028four\n"
    assert found("^.*$", text, m=True) == ["one", "two", "three", "four"]
    assert [m.start() for m in expression("^", m=True).of("a\n").finditer("a\n")] == [0]           # (nothing begins after the last end)
    assert found(".+", "a\rb") == ["a", "b"] and found(".+", "a\rb", s=True) == ["a\rb"] and found(".+", "a\rb", unix=True) == ["a\rb"]
    for text, at in (("ab\n", 2), ("ab\r\n", 2), ("ab", 2)):
        assert expression("$").of(text).search(text).start() == at


def test_any_case():
    assert found("[^a]", "aAb", i=True) == ["b"]
    assert found(r"[\p{Ll}&&[^b]]+", "aAbB", i=True) == ["aA"]
    assert found("ÄB", "äb Äb", i=True) == ["äb", "Äb"]


def test_groups_keep_their_numbers():
    e = expression(r"(a)(?<name>b)(?<=(x|bb|b))(c)")
    assert e.groups == 4 and e.names == {"name": 2}
    m = e.of("abc").search("abc")
    assert (m.group(1), m.group("name"), m.group(4)) == ("a", "b", "c")


@pytest.mark.parametrize("pattern", ["{", "(", ")", "[a", "a{2,1}", r"\p{Foo}", "*a", r"(?<=a*)b", r"\y", "a\\", r"\2(a)", "(?<n>a)(?<n>b)"])
def test_mistakes(pattern):
    with pytest.raises(re.error):
        expression(pattern)
