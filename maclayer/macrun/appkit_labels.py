"""How a label or text field breaks its text: on one line, cut short, or wrapped over as many lines as fit
its width (what Interface Builder calls "Wrap", and +wrappingLabelWithString:)."""

from __future__ import annotations

from typing import Tuple

from .objc import Runtime, method

BY_WORD, BY_CHAR, CLIP, HEAD, TAIL, MIDDLE = range(6)       # NSLineBreakMode


def nib_mode(flags: int, flags2: int) -> Tuple[bool, int]:
    """(wraps, line break mode) from an archived cell's flags (checked against real nibs)."""
    mode = flags2 >> 9 & 7
    return not flags & 0x40 and mode in (BY_WORD, BY_CHAR), mode


def text_mode(R: Runtime, v) -> Tuple[bool, int, int]:
    """(wraps, line break mode, most lines or 0) of a label or field: what the program set, on the control
    or its cell, else what the nib says."""
    wraps, mode = getattr(v, "text_mode", None) or (True, BY_WORD)
    single, lines = False, 0
    for obj in (R.state.get(("cell", v.obj), 0), v.obj):
        bag = R.state.get(("props", obj)) if obj else None
        if not bag:
            continue
        if "lineBreakMode" in bag:
            mode = bag["lineBreakMode"][0]
            wraps = mode in (BY_WORD, BY_CHAR)
        if "wraps" in bag:
            wraps = bool(bag["wraps"][0] & 0xFF)
        single |= bool(bag.get("usesSingleLineMode", (0, 0.0))[0] & 0xFF)
        lines = bag.get("maximumNumberOfLines", (lines, 0.0))[0]
    return wraps and not single and lines != 1, mode, lines


def frame_style(R: Runtime, v) -> Tuple[bool, bool]:
    """(whether a field has a bezel or border, whether it draws its background)."""
    bezel, back = getattr(v, "frame_style", None) or (True, True)
    if v.kind == "search":
        return True, True
    bag = R.state.get(("props", v.obj)) or {}
    if "bezeled" in bag or "bordered" in bag:
        bezel = any(bag.get(k, (0, 0.0))[0] & 0xFF for k in ("bezeled", "bordered"))
    if "drawsBackground" in bag:
        back = bool(bag["drawsBackground"][0] & 0xFF)
    cell = R.state.get(("cell", v.obj))                     # a cell of the program's own may always say no
    if cell:
        own = R.lookup(R.class_of(cell), "isBezeled")
        if own and own[0] == "guest":
            bezel = bool(R.send(cell, "isBezeled") & 0xFF)
    return bezel, back


def styled_layout(R: Runtime, v, width: float = 0.0):
    """The lines of a label whose text has looks of its own: fonts, colours, pictures. None for one with plain text."""
    value = R.state.get(("attributed-value", v.obj))
    if not value or v.kind != "label" or not v.text:
        return None
    from .attributed import _atext
    from .textlayout import FAR, Layout

    wraps, _mode, most = text_mode(R, v)
    lay = Layout(R, _atext(R, value), width if width > 0 else FAR, v.font)
    lay.wraps = wraps
    if width > 0:
        lay.limit(most if wraps else 1 if "\n" not in v.text else 0, 0.0)
    lay.ensure()
    return lay


def draw_styled(R: Runtime, p, v, rect, ink) -> bool:
    x, y, w, h = rect
    lay = styled_layout(R, v, max(1.0, w - 3.9))
    if lay is None:
        return False
    wide, high = lay.size()
    spare = 0.0 if any(ln.x for q in lay.paragraphs for ln in q.lines) else max(0.0, w - 4 - wide)
    x += 2 + (spare / 2 if v.alignment == 1 else spare if v.alignment == 2 else 0.0)
    if high < h and sum(len(q.lines) for q in lay.paragraphs) == 1:
        y += (h - high) / 2
    from .appkit import painting

    with painting(R, v, p):                                # (attachment cells of the program's own draw themselves in it)
        lay.draw_background(p, x, y, 0, len(lay.text.text))
        lay.draw(p, x, y, ink=ink)
    return True


def label_size(R: Runtime, v, width: float) -> Tuple[float, float]:
    """The size of a label's text when it may be no wider than this."""
    styled = styled_layout(R, v, max(1.0, width - 3.9))
    if styled is not None:
        wide, high = styled.size()
        return min(wide + 4.0, width), high + 2.0
    from .appkit import gui
    from .gui.draw import line_height, wrap

    _wraps, _mode, most = text_mode(R, v)
    backend = gui(R)
    lines = wrap(backend, v.text, v.font, max(1.0, width - 4.0))
    if most:
        lines = lines[:most]
    wide = max((backend.text_width(line, v.font) for line in lines), default=0.0) + 4.0
    if len(lines) == 1:
        measured = backend.measure_text(lines[0], v.font)
        return min(wide, width), (measured[1] if measured else line_height(v.font)) + 2.0
    return min(wide, width), len(lines) * line_height(v.font) + 2.0


def preferred_width(R: Runtime, v) -> float:
    return R.state.get(("max-layout-width", v.obj), 0.0)


@method("NSTextField", "setPreferredMaxLayoutWidth:")
def _set_preferred(R, obj, sel):
    from .autolayout import request_layout

    R.state[("max-layout-width", obj)] = R.d(0)
    request_layout(R)


@method("NSTextField", "preferredMaxLayoutWidth")
def _preferred(R, obj, sel):
    R.ret_d(R.state.get(("max-layout-width", obj), 0.0))
