"""Which fonts stand for the Mac's, and characters that a font lacks."""

import os

import pytest

pytest.importorskip("PIL")
from maclayer.macrun.fonts import Face                                                # noqa: E402
from maclayer.macrun.gui import emoji, fontchoice                                            # noqa: E402
from maclayer.macrun.gui.image import _font, _parts, _path                            # noqa: E402


def test_the_windows_font_for_a_face():
    assert fontchoice.on_windows(False)[0] == "Segoe UI"
    assert fontchoice.on_windows(Face("Menlo")) == ("Consolas", 1.095)
    assert fontchoice.file_on_windows(Face("Helvetica", True))[0] == "arialbd.ttf"
    assert fontchoice.file_on_windows(True)[0] == "segoeuib.ttf"


def test_texts_are_cut_only_where_a_character_is_missing():
    font = _font(14.0, False)
    assert [p for p, _f in _parts("plain text – é…", font)] == ["plain text – é…"]
    for text in ("\u2325\u2318Y", "a \U0001F600 b", "\u65e5\u672c\u8a9e text"):
        parts = _parts(text, font)
        assert "".join(p for p, _f in parts) == text
    assert fontchoice.pieces("\u2325", None) == [("\u2325", -1)]


WAVE, FAMILY, FLAG = "\U0001F44B\U0001F3FD", "\U0001F468\u200d\U0001F469\u200d\U0001F467", "\U0001F1E9\U0001F1EA"


def test_what_is_an_emoji():
    whole = [WAVE, FAMILY, FLAG, "\u2764\ufe0f", "\U0001F602", "1\ufe0f\u20e3", "\u270d\U0001F3FD", "\U0001F3F3\ufe0f\u200d\U0001F308"]
    assert [m.group() for m in emoji._EMOJI.finditer("a" + "b".join(whole))] == whole
    assert not emoji._EMOJI.search("\u2764 \u2318\u2325 \u2122 \u23fb \u2600\ufe0e \u231a\ufe0e 1# \U0001F1E9 \u65e5\u672c \ue000")


@pytest.mark.skipif(emoji._font() is None, reason="no emoji font")
def test_emoji_are_pictures_in_the_text():
    from PIL import Image, ImageDraw

    from maclayer.macrun.gui.image import PilPainter

    face = "\U0001F602"
    assert emoji.cut(f"a {face}b") == [("a ", False), (face, True), ("b", False)]
    adv = [5.0] * 4
    emoji.widths("a\u2764\ufe0fb", adv, lambda i: 20.0)
    assert adv == [5.0, 25.0, 0.0, 5.0]                                    # (one letter, as wide as in Apple's font)
    img = Image.new("RGB", (80, 60), (255, 255, 255))
    PilPainter(ImageDraw.Draw(img, "RGBA"), 0, 0).text_on(10, 45, face, 32, False, (0, 0, 0, 1))
    r, g, b = img.getpixel((30, 28 if os.name != "nt" else 25))[:3]
    assert r > 180 and g > 120 and b < 140, (r, g, b)                      # (yellow, though the text is black)


@pytest.mark.skipif(os.name != "nt", reason="Windows' fonts")
def test_windows_has_the_signs_of_the_keys():
    font = _font(14.0, False)
    assert os.path.basename(_path(font)).lower() == "segoeui.ttf"
    parts = fontchoice.pieces("\u2325\u2318Y", _path(font))
    assert parts[-1] == ("Y", -1) and all(which >= 0 for _p, which in parts[:-1]), parts


def test_faint_letters():
    """Letters that are half there mix with what is below them, and where nothing is they are half there themselves."""
    Image = pytest.importorskip("PIL.Image")
    from PIL import ImageDraw

    from maclayer.macrun.gui.image import PilPainter

    for paper, expected in (((255, 255, 255, 255), (158, 158, 158, 255)), ((0, 0, 0, 0), (13, 13, 13, 102)), ((0, 0, 255, 255), (5, 5, 158, 255)),
                            ((255, 255, 255), (158, 158, 158))):
        img = Image.new("RGB" if len(paper) == 3 else "RGBA", (120, 40), paper)
        PilPainter(ImageDraw.Draw(img, "RGBA"), 0, 0).text_on(5, 34, "\u2588\u2588", 30, False, (0.05, 0.05, 0.05, 0.4))
        inked = [img.getpixel((x, 25)) for x in range(8, 24)]
        assert any(all(abs(a - b) <= 2 for a, b in zip(one, expected)) for one in inked), (paper, inked)


def test_faint_letters_stand_where_others_do():
    """At every fraction of a pixel, by their baseline and by their top: the same letters, only fainter."""
    Image = pytest.importorskip("PIL.Image")
    from PIL import ImageChops, ImageDraw

    from maclayer.macrun.gui.image import PilPainter

    for size in (9.25, 13.0, 14.5, 22.75):
        for bold in (False, True):
            for by in (0.0, 0.25, 0.5, 0.75, 0.99):
                for name in ("text", "text_on"):
                    full, faint = (Image.new("RGB", (240, 60), (255, 255, 255)) for _ in range(2))
                    for img, alpha in ((full, 1.0), (faint, 254 / 255)):
                        getattr(PilPainter(ImageDraw.Draw(img, "RGBA"), 0, 0), name)(20 + by, 25 + by, "details, fly", size, bold, (0.0, 0.0, 0.0, alpha))
                    apart = max(high for _low, high in ImageChops.difference(full, faint).getextrema())
                    assert apart <= 3, (size, bold, by, name, apart)
