"""Views entering and leaving superviews and windows, in AppKit's order: what a view hears about it
(viewWillMoveToWindow:, viewDidMoveToWindow, ...), and view controllers whose view appears or goes."""

from __future__ import annotations

from typing import List

from . import appkit
from .appkit import view, window
from .appkit_extras import APPKIT_MODULES
from .objc import Runtime, method

APPKIT_MODULES.add("appkit_tree")


@method("NSView", "viewWillMoveToWindow:", "viewDidMoveToWindow", "viewWillMoveToSuperview:", "viewDidMoveToSuperview",
        "didAddSubview:", "willRemoveSubview:")
def _nothing(R, obj, sel):
    pass


def tell(R: Runtime, obj: int, sel: str, *args: int) -> None:
    """Send one of these messages, if anybody but NSView itself listens."""
    found = R.lookup(R.class_of(obj), sel)
    if found and found[1] is not _nothing:
        R.send(obj, sel, *args)


def subtree(R: Runtime, v) -> List:
    out = [v]
    for s in v.subviews:
        out += subtree(R, view(R, s))
    return out


# ======================================================================= view controllers

def controllers(R: Runtime, views) -> List[int]:
    found = []
    for v in views:
        c = R.data_cells.get(("controller-of", v.obj), 0)
        if c and c not in found:
            found.append(c)
    return found


def appearing(R: Runtime, which: List[int]) -> List[int]:
    """viewWillAppear for the controllers that are not on view yet; those are returned for appeared()."""
    fresh = [c for c in which if not R.state.get(("on-view", c))]
    for c in fresh:
        R.state[("on-view", c)] = True
        R.send(c, "viewWillAppear")
    return fresh


def appeared(R: Runtime, which: List[int]) -> None:
    for c in which:
        if R.state.get(("on-view", c)):
            R.send(c, "viewDidAppear")


def appeared_soon(R: Runtime, which: List[int]) -> None:
    """viewDidAppear for views that came into a window on the screen: once the program is through with them (they have their
    constraints and children only then) and the window is laid out again."""
    st = appkit.app_state(R)
    if not which:
        return
    if st.backend is None or not st.running:
        return appeared(R, which)
    waiting = R.state.setdefault("appearing", [])
    for c in which:
        R.send(c, "retain")
    waiting += which
    if len(waiting) > len(which):
        return

    def run():
        from .autolayout import layout_window

        for w in st.backend.windows():
            if w.visible:
                layout_window(R, w)
        now, waiting[:] = list(waiting), []
        appeared(R, now)
        for c in now:
            R.send(c, "release")
    st.backend.after(0.0, run)


def disappearing(R: Runtime, which: List[int]) -> List[int]:
    gone = [c for c in which if R.state.get(("on-view", c))]
    for c in gone:
        R.send(c, "viewWillDisappear")
    return gone


def disappeared(R: Runtime, which: List[int]) -> None:
    for c in which:
        R.state[("on-view", c)] = False
        R.send(c, "viewDidDisappear")


def window_controllers(R: Runtime, win: int) -> List[int]:
    """The view controllers of all views in a window, the outermost first."""
    content = window(R, win).content
    first = R.state.get(("content-vc", win), 0)
    found = controllers(R, subtree(R, view(R, content))) if content else []
    return ([first] if first else []) + [c for c in found if c != first]


# ======================================================================= windows

def enter(R: Runtime, root, win: int) -> None:
    """A view and what is in it get a window, or lose theirs (0)."""
    moved = [v for v in subtree(R, root) if v.window != win]
    if not moved:
        return
    was = moved[0].window
    held = R.state.get(("first-responder", was), 0) if was else 0
    if held and any(v.obj == held for v in moved):        # the keyboard does not stay with a view that goes
        R.send(was, "makeFirstResponder:", 0)
    gone = disappearing(R, controllers(R, moved)) if was and window(R, was).visible else []
    new = appearing(R, controllers(R, moved)) if win and window(R, win).visible else []
    for v in moved:
        tell(R, v.obj, "viewWillMoveToWindow:", win)
    for v in moved:
        v.window = win
    for v in moved:
        tell(R, v.obj, "viewDidMoveToWindow")
    disappeared(R, gone)
    appeared_soon(R, new)


# ======================================================================= superviews

@method("NSView", "addSubview:")
def _add(R, obj, sel):
    from .appkit import _detect_custom, gui

    child_obj = R.x(2)
    if not child_obj:
        return
    parent, child = view(R, obj), view(R, child_obj)
    tell(R, child_obj, "viewWillMoveToSuperview:", obj)
    if child.superview:
        old = view(R, child.superview)
        if child.superview != obj:
            tell(R, child.superview, "willRemoveSubview:", child_obj)
        if child_obj in old.subviews:
            old.subviews.remove(child_obj)
        if child.window and child.window != parent.window and window(R, child.window).native is not None:
            gui(R).remove_view(window(R, child.window), child)
    parent.subviews.append(child_obj)
    child.superview = obj
    child.placed = False
    _detect_custom(R, child)
    enter(R, child, parent.window)
    if parent.window and window(R, parent.window).native is not None:
        gui(R).add_view(window(R, parent.window), child)
    tell(R, child_obj, "viewDidMoveToSuperview")
    tell(R, obj, "didAddSubview:", child_obj)


@method("NSView", "removeFromSuperview")
def _remove(R, obj, sel):
    from .appkit import gui

    v = view(R, obj)
    if not v.superview:
        return
    parent = view(R, v.superview)
    tell(R, obj, "viewWillMoveToSuperview:", 0)
    tell(R, parent.obj, "willRemoveSubview:", obj)
    if obj in parent.subviews:
        parent.subviews.remove(obj)
    if v.window and window(R, v.window).native is not None:
        gui(R).remove_view(window(R, v.window), v)
    v.superview = 0
    enter(R, v, 0)
    tell(R, obj, "viewDidMoveToSuperview")
    appkit._changed(R, parent, layout=True)
