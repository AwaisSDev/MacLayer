"""Colours that are one thing in the light look and another in the dark one.

A Shade is a tuple of red, green, blue and alpha that gives the numbers of the look that is drawn in at the moment they are
read, so it can be kept wherever a plain colour can. Which look that is, appearance.py says.
"""

from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Callable, Optional, Tuple, Union

LIGHT, DARK = "NSAppearanceNameAqua", "NSAppearanceNameDarkAqua"


class _Here(threading.local):
    name: Optional[str] = None                             # what this thread draws in, while it draws


_here = _Here()
_app = LIGHT                                               # and what the program as a whole has


def name() -> str:
    """The look of what is being drawn; else the program's."""
    return _here.name or _app


def drawing_name() -> Optional[str]:
    return _here.name


def is_dark(look: Optional[str] = None) -> bool:
    return "Dark" in (look or name())


def set_app(look: str) -> None:
    global _app
    _app = look


def set_drawing(look: Optional[str]) -> None:
    _here.name = look


@contextmanager
def under(look: Optional[str]):
    before, _here.name = _here.name, look
    try:
        yield
    finally:
        _here.name = before


class Shade(tuple):
    """What the tuple itself holds is the light one; everything that reads it gets the one of the look now."""

    def __new__(cls, light, dark: Union[Tuple[float, ...], Callable[[], Tuple[float, ...]]]):
        self = tuple.__new__(cls, light)
        self._light, self._dark = tuple.__getitem__(self, slice(None)), dark
        return self

    def now(self) -> Tuple[float, ...]:
        return self.dark() if is_dark() else self._light

    def light(self) -> Tuple[float, ...]:
        return self._light

    def dark(self) -> Tuple[float, ...]:
        if callable(self._dark):
            self._dark = tuple(self._dark())
        return self._dark

    def each(self, change: Callable) -> "Shade":
        """The same change to both."""
        return Shade(change(*self.light()), change(*self.dark()))

    def __iter__(self):
        return iter(self.now())

    def __getitem__(self, i):
        return self.now()[i]

    def __eq__(self, other):
        if isinstance(other, Shade):
            return self is other or (self.light(), self.dark()) == (other.light(), other.dark())
        return self.now() == other

    def __ne__(self, other):
        return not self == other

    def __hash__(self):
        return hash(self.now())

    def __add__(self, other):
        return self.now() + tuple(other)

    def __radd__(self, other):
        return tuple(other) + self.now()

    def __repr__(self):
        return f"Shade({self._light}, {self._dark})"


def identity(color):
    """For telling colours apart, and the same in every look: black is not what is black in the light look only."""
    return ("both", color.light(), color.dark()) if isinstance(color, Shade) else color


def changed(color, change: Callable) -> tuple:
    """change(r, g, b, a) of a colour, in both looks if it has two."""
    return color.each(change) if isinstance(color, Shade) else change(*color)


def shade(light, dark=None) -> tuple:
    """A colour for each look. Without a dark one, greys are turned round: 0.9 -> 0.2, black -> white."""
    if dark is None:
        def turned(v):
            return round(0.13 + (1.0 - v) * 0.77, 3)
        dark = tuple(turned(v) for v in light[:3]) + tuple(light[3:])
    return Shade(light, dark)


def grey(light: float, dark: Optional[float] = None, alpha: float = 1.0) -> tuple:
    return shade((light, light, light, alpha), None if dark is None else (dark, dark, dark, alpha))
