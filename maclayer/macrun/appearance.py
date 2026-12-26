"""NSAppearance: the light and the dark look, for the program, a window or a view, and what is told when it changes.

A view looks as it says itself, else as the view it lies in, its window, or the program; that is as the system, unless the
program chose. The system's look is MACLAYER_APPEARANCE: light (without it), dark, or system, which is what Windows says.
"""

from __future__ import annotations

import os
from typing import Optional

from . import shades
from .appkit import app_state, gui, method, view, window
from .foundation import new_string, py_str
from .objc import Runtime, classmethod_

KEY = "appearance"


def system_look() -> str:
    asked = os.environ.get("MACLAYER_APPEARANCE", "light").lower()
    if asked == "system" and os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                asked = "light" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "dark"
        except OSError:
            pass
    return shades.DARK if asked == "dark" else shades.LIGHT


def named(R: Runtime, name: str) -> int:
    known = R.data_cells.setdefault("appearances", {})
    if name not in known:
        known[name] = R.alloc(R.host("NSAppearance"))
        R.state[known[name]] = name
    return known[name]


def _own(R: Runtime, obj: int) -> Optional[str]:
    """What was set for an object itself."""
    got = R.state.get((KEY, obj), 0)
    return R.state.get(got) if got else None


def app_look(R: Runtime) -> str:
    return _own(R, app_state(R).app) or system_look()


def window_look(R: Runtime, obj: int) -> str:
    return _own(R, obj) or app_look(R)


def look_of(R: Runtime, v) -> str:
    """The look of a view."""
    if not R.data_cells.get("own-looks"):                  # (hardly any program gives one to a view)
        return shades._app
    at = v
    while at is not None:
        got = _own(R, at.obj)
        if got:
            return got
        at = view(R, at.superview) if at.superview else None
    return window_look(R, v.window) if v.window else app_look(R)


def start(R: Runtime) -> None:
    shades.set_app(system_look())


# ======================================================================= a change

def _below(R: Runtime, v):
    yield v
    for sub in list(v.subviews):
        yield from _below(R, view(R, sub))


def _tell(R: Runtime, obj: int, views) -> None:
    """The look of obj (the program, a window or a view) and of these views has changed."""
    from .appkit import _changed
    from .kvo import did_change

    did_change(R, obj, "effectiveAppearance")
    for v in views:
        if _own(R, v.obj) and v.obj != obj:
            continue
        R.state.pop(("layer-updated", v.obj), None)
        with shades.under(look_of(R, v)):
            R.send(v.obj, "viewDidChangeEffectiveAppearance")
        if v.obj != obj:
            did_change(R, v.obj, "effectiveAppearance")
        R.send(v.obj, "setNeedsDisplay:", 1)
        _changed(R, v)


def _of_window(R: Runtime, obj: int):
    w = window(R, obj)
    if w.native is not None:
        gui(R).set_look(w, shades.is_dark(window_look(R, obj)))
    return [v for root in {w.top, w.bar_view} - {0} for v in _below(R, view(R, root))]


def _set(R: Runtime, obj: int, value: int) -> bool:
    """Whether that made a difference."""
    if R.state.get((KEY, obj), 0) == value:
        return False
    R.state[(KEY, obj)] = value
    if obj != app_state(R).app:
        R.data_cells["own-looks"] = True
    return True


@method("NSApplication", "setAppearance:")
def _app_set(R, obj, sel):
    before = app_look(R)
    _set(R, obj, R.x(2))
    look = app_look(R)
    shades.set_app(look)
    if look == before:
        return
    _tell(R, obj, [])
    for w in list(app_state(R).windows):
        if not _own(R, w):
            views = _of_window(R, w)
            _tell(R, w, views)


@method("NSWindow", "setAppearance:")
def _window_set(R, obj, sel):
    before = window_look(R, obj)
    if _set(R, obj, R.x(2)) and window_look(R, obj) != before:
        _tell(R, obj, _of_window(R, obj))


@method("NSView", "setAppearance:")
def _view_set(R, obj, sel):
    v = view(R, obj)
    before = look_of(R, v)
    if _set(R, obj, R.x(2)) and look_of(R, v) != before:
        _tell(R, obj, _below(R, v))


@method("NSApplication", "appearance")
@method("NSWindow", "appearance")
@method("NSView", "appearance")
def _appearance(R, obj, sel):
    R.ret(R.state.get((KEY, obj), 0))


@method("NSApplication", "effectiveAppearance")
@method("NSWindow", "effectiveAppearance")
@method("NSView", "effectiveAppearance")
def _effective(R, obj, sel):
    R.ret(named(R, app_look(R) if R.is_kind(obj, "NSApplication") else window_look(R, obj) if R.is_kind(obj, "NSWindow") else
                look_of(R, view(R, obj))))


@method("NSView", "viewDidChangeEffectiveAppearance")
def _nothing(R, obj, sel):
    pass


# ======================================================================= NSAppearance itself

@classmethod_("NSAppearance", "appearanceNamed:")
def _named(R, cls, sel):
    R.ret(named(R, py_str(R, R.x(2)) if R.x(2) else shades.LIGHT))


@classmethod_("NSAppearance", "currentAppearance", "currentDrawingAppearance")
def _current(R, cls, sel):
    R.ret(named(R, shades.name()))


@classmethod_("NSAppearance", "setCurrentAppearance:")
def _set_current(R, cls, sel):
    shades.set_drawing(R.state.get(R.x(2)) if R.x(2) else None)


@method("NSAppearance", "name")
def _name(R, obj, sel):
    R.ret(new_string(R, R.state.get(obj, shades.LIGHT)))


@method("NSAppearance", "bestMatchFromAppearancesWithNames:")
def _best(R, obj, sel):
    from .foundation_collections import _items

    mine, names = R.state.get(obj, shades.LIGHT), {py_str(R, n): n for n in reversed(_items(R, R.x(2)))}
    plain = shades.DARK if shades.is_dark(mine) else shades.LIGHT
    # (the same, else what it is made from; a dark one is shown as a light one to who knows no dark one)
    R.ret(next((names[n] for n in (mine, plain, shades.LIGHT) if n in names), 0))


@method("NSAppearance", "performAsCurrentDrawingAppearance:")
def _perform(R, obj, sel):
    from .foundation_objects import call_block

    with shades.under(R.state.get(obj, shades.LIGHT)):
        call_block(R, R.x(2))


@method("NSAppearance", "allowsVibrancy")
def _vibrancy(R, obj, sel):
    R.ret(1 if "Vibrant" in R.state.get(obj, "") else 0)
