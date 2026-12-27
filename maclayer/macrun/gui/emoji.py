"""Emoji in texts: which characters are some, and their pictures in color, from this computer's own emoji font."""

from __future__ import annotations

import functools
import re
from typing import List, Optional, Tuple

FONTS = ("seguiemj.ttf", "NotoColorEmoji.ttf", "TwemojiMozilla.ttf", "Apple Color Emoji.ttc")
WIDE, INK, BELOW = 1.25, 1.17, 0.22          # an emoji in Apple's font: its place, its picture and how far that goes below the line (of the size)

# the characters that are emoji by themselves (the others only before U+FE0F): Unicode's Emoji_Presentation
_OWN = ("\u231a\u231b\u23e9-\u23ec\u23f0\u23f3\u25fd\u25fe\u2614\u2615\u2648-\u2653\u267f\u2693\u26a1\u26aa\u26ab\u26bd\u26be\u26c4\u26c5"
        "\u26ce\u26d4\u26ea\u26f2\u26f3\u26f5\u26fa\u26fd\u2705\u270a\u270b\u2728\u274c\u274e\u2753-\u2755\u2757\u2795-\u2797\u27b0\u27bf"
        "\u2b1b\u2b1c\u2b50\u2b55\U0001f004\U0001f0cf\U0001f18e\U0001f191-\U0001f19a\U0001f201\U0001f21a\U0001f22f\U0001f232-\U0001f236"
        "\U0001f238-\U0001f23a\U0001f250\U0001f251\U0001f300-\U0001f320\U0001f32d-\U0001f335\U0001f337-\U0001f37c\U0001f37e-\U0001f393"
        "\U0001f3a0-\U0001f3ca\U0001f3cf-\U0001f3d3\U0001f3e0-\U0001f3f0\U0001f3f4\U0001f3f8-\U0001f43e\U0001f440\U0001f442-\U0001f4fc"
        "\U0001f4ff-\U0001f53d\U0001f54b-\U0001f54e\U0001f550-\U0001f567\U0001f57a\U0001f595\U0001f596\U0001f5a4\U0001f5fb-\U0001f64f"
        "\U0001f680-\U0001f6c5\U0001f6cc\U0001f6d0-\U0001f6d2\U0001f6d5-\U0001f6d7\U0001f6dc-\U0001f6df\U0001f6eb\U0001f6ec"
        "\U0001f6f4-\U0001f6fc\U0001f7e0-\U0001f7eb\U0001f7f0\U0001f90c-\U0001f93a\U0001f93c-\U0001f945\U0001f947-\U0001f9ff"
        "\U0001fa70-\U0001faff")
_TONE = "[\U0001f3fb-\U0001f3ff]"
_ONE = f"(?:[{_OWN}](?!\ufe0e)(?:\ufe0f|{_TONE})?|[^\\s\ufe0e\ufe0f\u200d]\ufe0f|[\u261d\u26f9\u270c\u270d\U0001f3cb\U0001f3cc\U0001f574\U0001f575\U0001f590]{_TONE})"
_MORE = f"(?:{_ONE}|[\u2640\u2642\u2695\u2696\u2708\u2764\U0001f5e8])"
_EMOJI = re.compile(f"[0-9#*]\ufe0f?\u20e3|[\U0001f1e6-\U0001f1ff]{{2}}|{_ONE}(?:[\U000e0020-\U000e007f]+|(?:\u200d{_MORE})*)")
_MAYBE = re.compile("[\u20e3\u231a-\u2b55\ufe0f\U0001f004-\U0001faff]")


def runs(s: str) -> List[Tuple[int, int]]:
    """Where a text's emoji are: (start, end), each one emoji as one sees it. None if this computer has no pictures of them."""
    if s.isascii() or not _MAYBE.search(s) or _font() is None:
        return []
    return [m.span() for m in _EMOJI.finditer(s) if picture(m.group(), 32) is not None]


def cut(s: str) -> List[Tuple[str, bool]]:
    """A text in pieces: (piece, whether it is one emoji)."""
    out, at = [], 0
    for a, b in runs(s):
        if a > at:
            out.append((s[at:a], False))
        out.append((s[a:b], True))
        at = b
    if at < len(s) or not out:
        out.append((s[at:], False))
    return out


def widths(text: str, adv: List[float], size_at, start: int = 0) -> None:
    """Each emoji of a text is one letter wide, however many characters it is made of: its first one gets the width."""
    for a, b in runs(text):
        size = size_at(a)
        if size:
            adv[start + a:start + b] = [size * WIDE] + [0.0] * (b - a - 1)


@functools.lru_cache(None)
def _font():
    try:
        from PIL import ImageFont, features
    except ImportError:
        return None
    for name in FONTS:
        for size in (109, 160):                       # (a font of pictures has them in one size only)
            try:
                return ImageFont.truetype(name, size), features.check("raqm")
            except OSError:
                continue
    return None


@functools.lru_cache(4096)
def _drawn(s: str):
    """Its picture as large as the font has it, a square; None if the font has none in color."""
    from PIL import Image, ImageDraw

    font, joins = _font()
    if not joins:                                     # letters are not put together here: the first one stands for all
        if len(s) == 2 and "\U0001f1e6" <= s[0] <= "\U0001f1ff":
            return None
        s = s[0]
    size = int(font.size)
    img = Image.new("RGBA", (size * 5, size * 3), (0, 0, 0, 0))
    try:
        ImageDraw.Draw(img).text((size, size // 2), s, font=font, embedded_color=True, fill=(1, 2, 3, 255))
    except (OSError, ValueError):
        return None
    box = img.getbbox()
    if box is None or box[2] - box[0] > 1.8 * size:                  # (nothing, or more than one)
        return None
    img = img.crop(box)
    colors = img.getcolors(4096)
    if colors is not None and all(c[:3] == (1, 2, 3) or not c[3] for _n, c in colors):
        return None
    side = max(img.size)
    out = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    out.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    return out


@functools.lru_cache(2048)
def picture(s: str, side: int) -> Optional[bytes]:
    """The pixels of an emoji (RGBA), side pixels wide and high."""
    from PIL import Image

    img = _drawn(s)
    if img is None:
        return None
    return img.convert("RGBa").resize((side, side), Image.LANCZOS).convert("RGBA").tobytes()


def draw(p, x: float, baseline: float, s: str, size: float, alpha: float = 1.0) -> float:
    """One emoji of a text onto a painter; how wide it is."""
    side = max(1, round(size * INK))
    p.image((x + (size * WIDE - side) / 2, baseline + round(size * BELOW) - side, side, side), side, side, picture(s, side), alpha)
    return size * WIDE
