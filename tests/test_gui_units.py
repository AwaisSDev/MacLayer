"""Small parts of the window drawing that need no program: who gets which pixels and how much room; keys for other programs."""

import os

import pytest

from maclayer.macrun.appkit_controls import segment_widths
from maclayer.macrun.autolayout import parse_visual_format
from maclayer.macrun.corelocation import Place, distance
from maclayer.macrun.gui import others
from maclayer.macrun.gui.draw import bezel, pixels


def test_hairlines_stay_in_their_view():
    assert pixels(3.0, 1.0) == (3, 4)
    assert pixels(3.5, 0.5) == (3, 4)                     # the lower half of a view one point high
    assert pixels(3.0, 0.5) == (3, 4)
    assert pixels(2.4, 5.0) == (2, 7)


class Ruler:
    def text_width(self, text, font):
        return 10.0 * len(text)


def test_segments_share_their_room():
    def segs(*words, width=0):
        return [(w, None, width, False) for w in words]
    assert segment_widths(Ruler(), segs("aa", "bb"), None, 100) == [50, 50]
    wide = segment_widths(Ruler(), segs("a", "bbbbbbbb"), None, 128)               # "b..." needs more than its half
    assert wide == [29, 99] and sum(wide) == 128
    assert segment_widths(Ruler(), segs("a", "bbbbbbbb"), None, 128, equal=True) == [64, 64]
    assert segment_widths(Ruler(), segs("a", "b", width=30), None, 128) == [30, 30]


def test_keys_for_other_programs():
    """Command is Ctrl there and is held around the key; a text a program types goes as it is; a modifier key alone; no mouse."""
    def keys(**event):
        return others.presses(event, {9: 0x56, 124: 0x27}.get)
    down, up, flags, command, shift = 10, 11, 12, 1 << 20, 1 << 17
    assert keys(type=down, keycode=9, flags=command) == [(0x11, 0, True), (0x56, 0, True)]
    assert keys(type=up, keycode=9, flags=command) == [(0x56, 0, False), (0x11, 0, False)]
    assert keys(type=up, keycode=124, flags=command | shift) == [(0x27, 0, False), (0x10, 0, False), (0x11, 0, False)]
    assert keys(type=down, keycode=0, chars="\u00e9\U0001F600", **{"own text": True}) == [(0, 0xE9, True), (0, 0xD83D, True), (0, 0xDE00, True)]
    assert keys(type=flags, keycode=55, flags=command) == [(0x11, 0, True)] and keys(type=flags, keycode=55) == [(0x11, 0, False)]
    assert keys(type=down, keycode=3) == [] and keys(type=1) == []


@pytest.mark.skipif(os.name != "nt", reason="needs Windows' windows")
def test_the_program_in_front():
    there = others.behind()
    assert there is None or there.pid not in (0, os.getpid()) and there.name and there.window
    assert others.owner(others.front_window()) >= 0
    notepad = os.path.join(os.environ["SystemRoot"], "System32", "notepad.exe")
    width, height, data = others.icon(notepad, 64)
    assert (width, height, len(data)) == (64, 64, 64 * 64 * 4) and any(data)
    assert others._described(notepad)


def test_visual_format_gaps():
    def gaps(text):
        return [(c.relation, c.constant, c.priority) for c in parse_visual_format(text, {"v": 5}, {})]
    assert gaps("H:|->=7-[v]-<=3@250-|") == [(1, 7.0, 1000), (-1, 3.0, 250.0)]
    assert gaps("H:|-(>=7)-[v]-3-|") == [(1, 7.0, 1000), (0, 3.0, 1000)]
    assert gaps("H:|-[v]|") == [(0, 20.0, 1000), (0, 0.0, 1000)]


def test_buttons_have_room_for_their_words():
    assert bezel((0, 0, 80, 32)) == (5, 4, 70, 22)
    x, y, w, h = bezel((0, 0, 80, 28))
    assert h == 22 and 0 <= y and y + h <= 28


def test_distances():
    berlin, paris = Place(52.52, 13.405), Place(48.8566, 2.3522)
    assert distance(berlin, paris) == pytest.approx(877_500, rel=0.01) and distance(paris, paris) == 0
