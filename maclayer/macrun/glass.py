"""The glass of macOS 26: NSGlassEffectView (a pane around one view of the program), NSGlassEffectContainerView (several panes that
flow together) and NSBackgroundExtensionView (a view whose edges go on under sidebars). As with other materials, what lies behind
the glass is not bent or blurred: the pane is a bright, nearly opaque one with a fine edge."""

from __future__ import annotations

from . import appkit
from .appkit_extras import bag_value
from .autolayout import BOTTOM, LEADING, TOP, TRAILING, Constraint, new_constraint
from .foundation_collections import _new
from .objc import Runtime, host_class
from .shades import grey, shade
from .video import _bag, kept

for _name in ("NSGlassEffectView", "NSGlassEffectContainerView", "NSBackgroundExtensionView"):
    host_class(_name, "NSView")

kept("NSGlassEffectView", style=0, tintColor="@")
kept("NSBackgroundExtensionView", automaticallyPlacesContentView=1)


def _pinned(R: Runtime, obj: int, sel: str) -> None:
    """setContentView: the view fills the pane, and a pane laid out by constraints is as large as its content."""
    new, bag = R.x(2), _bag(R, obj)
    old = bag.get("contentView", (0, 0.0))[0]
    if new == old:
        return
    if old:
        R.send(old, "removeFromSuperview")
    bag["contentView"] = (R.send(new, "retain") if new else 0, 0.0)
    if new:
        R.send(new, "setFrame:", fargs=(0.0, 0.0, *appkit.view(R, obj).frame[2:]))
        R.send(obj, "addSubview:", new)
        R.send(new, "setTranslatesAutoresizingMaskIntoConstraints:", 0)
        for side in (LEADING, TRAILING, TOP, BOTTOM):
            R.send(new_constraint(R, Constraint(new, side, 0, obj, side, 1.0, 0.0)), "setActive:", 1)
    if old:
        R.send(old, "release")
    R.send(obj, "setNeedsLayout:", 1)
    R.send(obj, "setNeedsDisplay:", 1)


for _name in ("NSGlassEffectView", "NSGlassEffectContainerView", "NSBackgroundExtensionView"):
    _new(_name, "contentView")(lambda R, obj, sel: R.ret(bag_value(R, obj, "contentView", 0)))
    _new(_name, "setContentView:")(_pinned)


# CGFloat properties: how round the corners are, how near panes flow together
def _number(cls: str, name: str) -> None:
    @_new(cls, name)
    def read(R, obj, sel):
        R.ret_d(_bag(R, obj).get(name, (0, 0.0))[1])

    @_new(cls, f"set{name[0].upper()}{name[1:]}:")
    def write(R, obj, sel):
        _bag(R, obj)[name] = (0, R.d(0))
        R.send(obj, "setNeedsDisplay:", 1)


_number("NSGlassEffectView", "cornerRadius")
_number("NSGlassEffectContainerView", "spacing")

REGULAR, CLEAR = grey(0.975, 0.2, 0.98), grey(1.0, 0.25, 0.45)        # NSGlassEffectViewStyle
EDGE = shade((0.0, 0.0, 0.0, 0.12), (1.0, 1.0, 1.0, 0.16))


def draw_glass(R: Runtime, v, p) -> None:
    """The first thing drawn of the view, the painter's origin at its top left corner."""
    from .coreanimation import rgba_of

    w, h = v.frame[2:]
    if w <= 0 or h <= 0:
        return
    radius = min(_bag(R, v.obj).get("cornerRadius", (0, 0.0))[1], w / 2, h / 2)
    rect = (0.0, 0.0, w, h)
    p.round_rect(rect, radius, radius, CLEAR if bag_value(R, v.obj, "style") == 1 else REGULAR, True, 1)
    tint = rgba_of(R, bag_value(R, v.obj, "tintColor"))
    if tint is not None:
        p.round_rect(rect, radius, radius, tint, True, 1)
    p.round_rect(rect, radius, radius, EDGE, False, 1)
