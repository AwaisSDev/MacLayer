"""NSVisualEffectView: the material of a view. What lies behind it is not blurred: it is covered in the material's colour."""

from __future__ import annotations

from .objc import Runtime
from .shades import grey

WINDOW = 0.925

# NSVisualEffectMaterial -> how light it is over a light desktop (the dark ones of old are left to the program's own drawing)
LIGHT = {0: WINDOW, 1: WINDOW, 3: 0.93, 4: 0.86, 5: 0.96, 6: 0.955, 7: 0.93, 8: 0.94, 10: 0.97, 11: 0.94, 12: WINDOW,
         13: 0.94, 15: 0.94, 17: 0.96, 18: 1.0, 21: 0.9, 22: 0.9}
# (and over a dark one)
DARK = {0: 0.196, 1: 0.196, 12: 0.196, 18: 0.118, 10: 0.22, 21: 0.1, 22: 0.1}


def is_effect(R: Runtime, obj: int) -> str:
    known = R.data_cells.setdefault("effect-views", {})
    cls = R.class_of(obj)
    if cls not in known:
        known[cls] = "effect" if R.is_kind(obj, "NSVisualEffectView") else "glass" if R.is_kind(obj, "NSGlassEffectView") else ""
    return known[cls]


def draw_material(R: Runtime, v, p) -> None:
    """The first thing drawn of such a view, the painter's origin at its top left corner: under its layer's own background."""
    from .appkit_extras import bag_value, draw_image, image_rgba
    from .coreanimation import layer_of, shown_values

    if is_effect(R, v.obj) == "glass":
        from .glass import draw_glass

        return draw_glass(R, v, p)
    material = bag_value(R, v.obj, "material")
    light = LIGHT.get(material)
    w, h = v.frame[2:]
    if light is None or w <= 0 or h <= 0:
        return
    rect, ink = (0.0, 0.0, w, h), grey(light, DARK.get(material, 0.18))
    mask = bag_value(R, v.obj, "maskImage")
    if mask and image_rgba(R, mask) is not None:           # (it covers what the picture covers)
        draw_image(R, mask, rect, p, tint=ink, shape=True)
        return
    st = layer_of(R, v)
    radius = shown_values(R, st)["cornerRadius"] if st is not None else 0.0
    if radius > 0:
        p.round_rect(rect, radius, radius, ink, True, 1)
    else:
        p.fill_rect(rect, ink)
