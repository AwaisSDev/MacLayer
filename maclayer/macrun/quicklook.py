"""Quick Look: QLPreviewView and QLPreviewPanel. Pictures, PDF files, rich and plain text are shown; of anything else its icon, name
and size."""

from __future__ import annotations

import os

from .appkit import view
from .appkit_extras import APPKIT_MODULES, FRAME_HOOKS
from .foundation import new_string, py_str
from .objc import Runtime, host_class, method, classmethod_

APPKIT_MODULES.add("quicklook")
host_class("QLPreviewView", "NSView")
host_class("QLPreviewPanel", "NSPanel")
MOST = 1 << 20                                             # of a text
SOME = 16.0                                                # points: less is no room to show anything in


def _new(R: Runtime, cls: str, sel: str, *args, fargs=()) -> int:
    return R.send(R.send(R.host(cls).addr, "alloc"), sel, *args, fargs=fargs)


# ======================================================================= what is shown
@method("NSURL", "previewItemURL")
def _url_itself(R, obj, sel):
    R.ret(obj)


@method("NSURL", "previewItemTitle")
def _url_title(R, obj, sel):
    R.ret(R.send(obj, "lastPathComponent"))


def item_path(R: Runtime, item: int) -> str:
    url = R.send(item, "previewItemURL") if item and R.responds(item, "previewItemURL") else 0
    path = R.send(url, "path") if url and R.send(url, "isFileURL") & 0xFF else 0
    return py_str(R, path) if path else ""


def item_title(R: Runtime, item: int) -> str:
    title = R.send(item, "previewItemTitle") if item and R.responds(item, "previewItemTitle") else 0
    return py_str(R, title) if title else os.path.basename(item_path(R, item))


def kind_of(R: Runtime, path: str) -> str:
    from .uniform_types import conforms, for_extension

    ext = os.path.splitext(path)[1][1:]
    kind = for_extension(R, ext) if ext else ""
    for name, of in (("pdf", "com.adobe.pdf"), ("picture", "public.image"), ("rich", "public.rtf"), ("text", "public.text")):
        if kind and conforms(kind, of):
            return name
    try:                                                   # (by what is in it)
        with open(path, "rb") as f:
            head = f.read(4096)
    except OSError:
        return ""
    if b"\0" in head or not head:
        return ""
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as e:
        if e.start < len(head) - 4:
            return ""
    return "text"


def _text_view(R: Runtime, size, text: str, rich: str) -> int:
    scroll = _new(R, "NSScrollView", "initWithFrame:", fargs=(0.0, 0.0, *size))
    R.send(scroll, "setHasVerticalScroller:", 1)
    R.send(scroll, "setAutohidesScrollers:", 1)
    words = _new(R, "NSTextView", "initWithFrame:", fargs=(0.0, 0.0, *size))
    R.send(words, "setEditable:", 0)
    if rich:
        R.send(words, "readRTFDFromFile:", new_string(R, rich))
    else:
        R.send(words, "setFont:", R.send(R.host("NSFont").addr, "userFixedPitchFontOfSize:", fargs=(11.0,)))
        R.send(words, "setString:", new_string(R, text))
    R.send(words, "setAutoresizingMask:", 2)
    R.send(scroll, "setDocumentView:", words)
    return scroll


def _about(R: Runtime, size, path: str, title: str) -> int:
    """An icon, and below it a name and what else there is to say."""
    from .foundation_misc import ByteCount, format_bytes

    whole = _new(R, "NSView", "initWithFrame:", fargs=(0.0, 0.0, *size))
    side = min(128.0, max(16.0, size[1] - 60))
    middle = size[1] / 2
    icon = _new(R, "NSImageView", "initWithFrame:", fargs=((size[0] - side) / 2, middle - side / 2 + 20, side, side))
    R.send(icon, "setImage:", R.send(R.send(R.host("NSWorkspace").addr, "sharedWorkspace"), "iconForFile:", new_string(R, path)))
    R.send(icon, "setImageScaling:", 3)
    R.send(icon, "setAutoresizingMask:", 1 | 4 | 8 | 32)
    R.send(whole, "addSubview:", icon)
    try:
        more = "" if os.path.isdir(R.m.map_path(path)) else format_bytes(os.path.getsize(R.m.map_path(path)), ByteCount())
    except OSError:
        more = ""
    for i, line in enumerate(x for x in (title, more) if x):
        label = R.send(R.host("NSTextField").addr, "labelWithString:", new_string(R, line))
        R.send(label, "setFrame:", fargs=(0.0, middle - side / 2 - 6 - 18 * i, size[0], 17.0))
        R.send(label, "setAlignment:", 1)
        R.send(label, "setAutoresizingMask:", 2 | 8 | 32)
        R.send(whole, "addSubview:", label)
    return whole


def show(R: Runtime, obj: int) -> None:
    """Fill a QLPreviewView with what its item is."""
    for old in list(view(R, obj).subviews):
        R.send(old, "removeFromSuperview")
    item = R.state.get(("ql-item", obj), 0)
    path = item_path(R, item)
    if not path:
        return
    size = view(R, obj).frame[2:]
    if min(size) < SOME:                                   # (nothing can be laid out in that: once it has a size)
        R.state[("ql-waits", obj)] = True
        return
    R.state.pop(("ql-waits", obj), None)
    host, inside = R.m.map_path(path), 0
    kind = kind_of(R, host) if os.path.isfile(host) else ""
    if kind == "picture":
        picture = _new(R, "NSImage", "initWithContentsOfFile:", new_string(R, path))
        if picture:
            inside = _new(R, "NSImageView", "initWithFrame:", fargs=(0.0, 0.0, *size))
            R.send(inside, "setImageScaling:", 0)          # (no larger than it is)
            R.send(inside, "setImage:", picture)
    elif kind == "pdf":
        document = _new(R, "PDFDocument", "initWithURL:", R.send(item, "previewItemURL"))
        if document:
            inside = _new(R, "PDFView", "initWithFrame:", fargs=(0.0, 0.0, *size))
            R.send(inside, "setAutoScales:", 1)
            R.send(inside, "setDocument:", document)
    elif kind == "rich":
        inside = _text_view(R, size, "", path)
    elif kind == "text":
        with open(host, "rb") as f:
            inside = _text_view(R, size, f.read(MOST).decode("utf-8", "replace"), "")
    inside = inside or _about(R, size, path, item_title(R, item))
    R.send(inside, "setAutoresizingMask:", 2 | 16)
    R.send(obj, "addSubview:", inside)


def _frame_changed(R: Runtime, v, _old) -> None:
    if ("ql-waits", v.obj) in R.state and min(v.frame[2:]) >= SOME:
        show(R, v.obj)


FRAME_HOOKS.append(_frame_changed)


# ======================================================================= QLPreviewView
@method("QLPreviewView", "initWithFrame:style:", "initWithFrame:")
def _view_init(R, obj, sel):
    obj = R.send(obj, "initWithFrame:", cls=R.host("NSView"), fargs=tuple(R.d(i) for i in range(4)))
    R.ret(obj)


@method("QLPreviewView", "previewItem")
def _view_item(R, obj, sel):
    R.ret(R.state.get(("ql-item", obj), 0))


@method("QLPreviewView", "setPreviewItem:")
def _view_set_item(R, obj, sel):
    item = R.x(2)
    old = R.state.get(("ql-item", obj), 0)
    R.state[("ql-item", obj)] = R.send(item, "retain") if item else 0
    show(R, obj)
    if old:
        R.send(old, "release")


@method("QLPreviewView", "refreshPreviewItem")
def _view_refresh(R, obj, sel):
    show(R, obj)


@method("QLPreviewView", "close")
def _view_close(R, obj, sel):
    R.send(obj, "setPreviewItem:", 0)


def _keeps(cls: str, *names: str) -> None:
    """Settings that are only kept."""
    for name in names:
        def get(R, obj, sel, name=name):
            R.ret(R.state.get(("ql-" + name, obj), 0))

        def put(R, obj, sel, name=name):
            R.state[("ql-" + name, obj)] = R.x(2)
        method(cls, name)(get)
        method(cls, f"set{name[0].upper()}{name[1:]}:")(put)


_keeps("QLPreviewView", "autostarts", "shouldCloseWithWindow", "displayState")
_keeps("QLPreviewPanel", "dataSource", "displayState")


# ======================================================================= QLPreviewPanel
@classmethod_("QLPreviewPanel", "sharedPreviewPanelExists")
def _panel_exists(R, cls, sel):
    R.ret(int("ql-panel" in R.data_cells))


@classmethod_("QLPreviewPanel", "sharedPreviewPanel")
def _panel(R, cls, sel):
    if "ql-panel" not in R.data_cells:
        panel = R.send(R.send(cls, "alloc"), "initWithContentRect:styleMask:backing:defer:", 1 | 2 | 8, 2, 1, fargs=(200.0, 200.0, 640.0, 480.0))
        inside = _new(R, "QLPreviewView", "initWithFrame:", fargs=(0.0, 0.0, 640.0, 480.0))
        R.send(panel, "setContentView:", inside)
        R.send(panel, "setReleasedWhenClosed:", 0)
        R.data_cells["ql-panel"] = panel
        R.state[("ql-panel", panel)] = {"index": 0, "controller": 0}
    R.ret(R.data_cells["ql-panel"])


def _panel_state(R: Runtime, obj: int) -> dict:
    return R.state.setdefault(("ql-panel", obj), {"index": 0, "controller": 0})


def _source(R: Runtime, obj: int) -> int:
    return R.send(obj, "dataSource")


def _count(R: Runtime, obj: int) -> int:
    source = _source(R, obj)
    return R.send(source, "numberOfPreviewItemsInPreviewPanel:", obj) if source else 0


@method("QLPreviewPanel", "currentPreviewItem")
def _panel_item(R, obj, sel):
    at = _panel_state(R, obj)["index"]
    R.ret(R.send(_source(R, obj), "previewPanel:previewItemAtIndex:", obj, at) if 0 <= at < _count(R, obj) else 0)


@method("QLPreviewPanel", "currentPreviewItemIndex")
def _panel_index(R, obj, sel):
    R.ret(_panel_state(R, obj)["index"] if _count(R, obj) else 0x7FFFFFFFFFFFFFFF)


@method("QLPreviewPanel", "setCurrentPreviewItemIndex:")
def _panel_set_index(R, obj, sel):
    _panel_state(R, obj)["index"] = R.x(2)
    R.send(obj, "refreshCurrentPreviewItem")


@method("QLPreviewPanel", "reloadData")
def _panel_reload(R, obj, sel):
    st = _panel_state(R, obj)
    st["index"] = max(0, min(st["index"], _count(R, obj) - 1))
    R.send(obj, "refreshCurrentPreviewItem")


@method("QLPreviewPanel", "refreshCurrentPreviewItem")
def _panel_refresh(R, obj, sel):
    item = R.send(obj, "currentPreviewItem")
    R.send(obj, "setTitle:", new_string(R, item_title(R, item) if item else ""))
    R.send(R.send(obj, "contentView"), "setPreviewItem:", item)


@method("QLPreviewPanel", "currentController")
def _panel_controller(R, obj, sel):
    R.ret(_panel_state(R, obj)["controller"])


@method("QLPreviewPanel", "updateController")
def _panel_update(R, obj, sel):
    """The first in the responder chain that says it would have the panel controls it."""
    from .appkit import app_state

    st, found = _panel_state(R, obj), 0
    main = R.send(app_state(R).app, "mainWindow") or R.send(app_state(R).app, "keyWindow")
    chain = [R.send(main, "firstResponder"), main, R.send(main, "delegate")] if main and main != obj else []
    chain += [app_state(R).app, R.send(app_state(R).app, "delegate")]
    seen = set()
    for start in chain:
        cur = start
        while cur and cur not in seen and not found:
            seen.add(cur)
            if R.responds(cur, "acceptsPreviewPanelControl:") and R.send(cur, "acceptsPreviewPanelControl:", obj) & 0xFF:
                found = cur
            cur = R.send(cur, "nextResponder") if R.responds(cur, "nextResponder") else 0
        if found:
            break
    if found == st["controller"]:
        return
    _let_go(R, obj)
    st["controller"] = found
    if found and R.responds(found, "beginPreviewPanelControl:"):
        R.send(found, "beginPreviewPanelControl:", obj)


def _let_go(R: Runtime, obj: int) -> None:
    st = _panel_state(R, obj)
    old, st["controller"] = st["controller"], 0
    if old and R.responds(old, "endPreviewPanelControl:"):
        R.send(old, "endPreviewPanelControl:", obj)


@method("QLPreviewPanel", "makeKeyAndOrderFront:", "orderFront:")
def _panel_front(R, obj, sel):
    sender = R.x(2)
    R.send(obj, "updateController")
    R.send(obj, "reloadData")
    R.send(obj, sel, sender, cls=R.host("NSPanel"))


@method("QLPreviewPanel", "orderOut:", "close")
def _panel_out(R, obj, sel):
    R.send(obj, sel, *([R.x(2)] if sel != "close" else []), cls=R.host("NSPanel"))
    _let_go(R, obj)


@method("QLPreviewPanel", "keyDown:")
def _panel_key(R, obj, sel):
    """The program first; then arrows go to the next item, space and Escape close the panel."""
    event, target = R.x(2), R.send(obj, "delegate")
    if target and R.responds(target, "previewPanel:handleEvent:") and R.send(target, "previewPanel:handleEvent:", obj, event) & 0xFF:
        return
    code, at, count = R.send(event, "keyCode") & 0xFFFF, _panel_state(R, obj)["index"], _count(R, obj)
    if code in (49, 53):
        R.send(obj, "close")
    elif code in (123, 126, 124, 125) and count:
        R.send(obj, "setCurrentPreviewItemIndex:", max(0, min(count - 1, at + (-1 if code in (123, 126) else 1))))


@method("QLPreviewPanel", "enterFullScreenMode:withOptions:", "isInFullScreenMode")
def _panel_full(R, obj, sel):
    R.ret(0)


@method("QLPreviewPanel", "exitFullScreenModeWithOptions:")
def _panel_no_longer(R, obj, sel):
    pass
