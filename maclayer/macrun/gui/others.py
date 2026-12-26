"""The other programs on this computer, as far as a macOS program has to do with them: which one is in front, and keys for it.

A launcher shows a panel over the program someone works in, hides it, and presses Command-V in that program: here Windows gets Ctrl+V for
the window in front. Nothing is sent while a window of the program's own has the keyboard."""

from __future__ import annotations

import ctypes
import os
from typing import List, NamedTuple, Optional, Tuple

SHIFT, CONTROL, OPTION, COMMAND = 1 << 17, 1 << 18, 1 << 19, 1 << 20
# flag -> virtual key. Control is Ctrl here too: the Windows key, which stands for it in menus, would open what the system has on it
MODIFIERS = ((COMMAND, 0x11), (CONTROL, 0x11), (OPTION, 0x12), (SHIFT, 0x10))
MODIFIER_CODES = {54: 0x11, 55: 0x11, 56: 0x10, 60: 0x10, 58: 0x12, 61: 0x12, 59: 0x11, 62: 0x11}
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E}
SHELL = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}                    # the desktop and the taskbar

Press = Tuple[int, int, bool]                              # virtual key (or 0), character, whether it goes down


class Program(NamedTuple):
    pid: int
    name: str
    path: str
    window: int = 0


def presses(event: dict, virtual_key) -> List[Press]:
    """What is pressed and let go on a Windows keyboard for a key event. virtual_key(code): that of a Mac key code, or 0."""
    from ..appkit_events import KEY_DOWN, KEY_UP

    kind, code, flags = event.get("type"), event.get("keycode", 0), event.get("flags", 0)
    if code in MODIFIER_CODES and kind not in (KEY_DOWN, KEY_UP):
        mask = {0x11: COMMAND | CONTROL, 0x10: SHIFT, 0x12: OPTION}[MODIFIER_CODES[code]]
        return [(MODIFIER_CODES[code], 0, bool(flags & mask))]
    if kind not in (KEY_DOWN, KEY_UP):
        return []
    down = kind == KEY_DOWN
    if event.get("own text"):                              # (a program that types a text)
        data = event.get("chars", "").encode("utf-16-le", "surrogatepass")
        return [(0, int.from_bytes(data[i:i + 2], "little"), down) for i in range(0, len(data), 2)]
    key = virtual_key(code)
    if not key:
        return []
    held = list(dict.fromkeys(vk for flag, vk in MODIFIERS if flags & flag))
    if down:
        return [(vk, 0, True) for vk in held] + [(key, 0, True)]
    return [(key, 0, False)] + [(vk, 0, False) for vk in reversed(held)]


# ======================================================================= Windows

class _Key(ctypes.Structure):
    _fields_ = [("vk", ctypes.c_ushort), ("scan", ctypes.c_ushort), ("flags", ctypes.c_uint32), ("time", ctypes.c_uint32),
                ("extra", ctypes.c_size_t)]


class _Any(ctypes.Union):
    _fields_ = [("key", _Key), ("room", ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24))]


class _Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("any", _Any)]


def send(what: List[Press]) -> bool:
    """These keys for the window in front, whoever's it is."""
    if not what:
        return False
    all_ = (_Input * len(what))()
    for one, (vk, char, down) in zip(all_, what):
        one.type = 1                                       # INPUT_KEYBOARD
        one.any.key.vk, one.any.key.scan = vk, char or ctypes.windll.user32.MapVirtualKeyW(vk, 0)
        one.any.key.flags = (0 if down else 2) | (4 if char else 0) | (1 if vk in EXTENDED else 0)
    return ctypes.windll.user32.SendInput(len(what), all_, ctypes.sizeof(_Input)) == len(what)


def owner(window: int) -> int:
    pid = ctypes.c_uint32()
    ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(window), ctypes.byref(pid))
    return pid.value


def front_window() -> int:
    find = ctypes.windll.user32.GetForegroundWindow
    find.restype = ctypes.c_void_p
    return find() or 0


def behind() -> Optional[Program]:
    """The program whose window is the front one of all that are not this program's."""
    user32, found = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    def look(window, _):
        w = ctypes.c_void_p(window)
        if not user32.IsWindowVisible(w) or user32.IsIconic(w) or user32.GetWindowLongW(w, -20) & 0x80:             # (tool windows)
            return 1
        kind = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(w, kind, 64)
        hidden = ctypes.c_int()                            # (an app of the Store's that is not on this desktop is "visible", but cloaked)
        try:
            ctypes.windll.dwmapi.DwmGetWindowAttribute(w, 14, ctypes.byref(hidden), 4)
        except (AttributeError, OSError):
            pass
        if hidden.value or kind.value in SHELL or not user32.GetWindowTextLengthW(w) or owner(window) == os.getpid():
            return 1
        found.append(window)
        return 0
    user32.EnumWindows(look, None)
    return _program(found[0]) if found else None


def _program(window: int) -> Program:
    pid, kernel32 = owner(window), ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    path, handle = "", kernel32.OpenProcess(0x1000, 0, pid)                                  # PROCESS_QUERY_LIMITED_INFORMATION
    if handle:
        room, size = ctypes.create_unicode_buffer(1024), ctypes.c_uint32(1024)
        if kernel32.QueryFullProcessImageNameW(ctypes.c_void_p(handle), 0, room, ctypes.byref(size)):
            path = room.value
        kernel32.CloseHandle(ctypes.c_void_p(handle))
    stem = os.path.splitext(path.replace("\\", "/").rsplit("/", 1)[-1])[0]
    return Program(pid, _described(path) or stem[:1].upper() + stem[1:] or "Windows", path, window)


def _described(path: str) -> str:
    """The name a program's file has for itself."""
    try:
        version = ctypes.windll.version
        size = version.GetFileVersionInfoSizeW(path, None) if path else 0
        if not size:
            return ""
        room, at, n = ctypes.create_string_buffer(size), ctypes.c_void_p(), ctypes.c_uint()
        version.GetFileVersionInfoW(path, 0, size, room)
        if not version.VerQueryValueW(room, "\\VarFileInfo\\Translation", ctypes.byref(at), ctypes.byref(n)) or n.value < 4:
            return ""
        lang = ctypes.cast(at, ctypes.POINTER(ctypes.c_ushort))
        key = f"\\StringFileInfo\\{lang[0]:04x}{lang[1]:04x}\\FileDescription"
        if not version.VerQueryValueW(room, key, ctypes.byref(at), ctypes.byref(n)) or not n.value:
            return ""
        return ctypes.wstring_at(at, n.value).split("\0")[0].strip()
    except (AttributeError, OSError):
        return ""


def to_front(program: Program) -> bool:
    return bool(ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(program.window)))


def icon(path: str, side: int):
    """The icon in a program's file: width, height, RGBA; None without one."""
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    handle, number = ctypes.c_void_p(), ctypes.c_uint()
    if user32.PrivateExtractIconsW(path, 0, side, side, ctypes.byref(handle), ctypes.byref(number), 1, 0) != 1 or not handle.value:
        return None
    header = (ctypes.c_uint32 * 10)(40, side, -side & 0xFFFFFFFF, 1 | 32 << 16)                # BITMAPINFOHEADER, the top row first
    bits = ctypes.c_void_p()
    gdi32.CreateCompatibleDC.restype = gdi32.CreateDIBSection.restype = gdi32.SelectObject.restype = ctypes.c_void_p
    dc = ctypes.c_void_p(gdi32.CreateCompatibleDC(None))
    picture = ctypes.c_void_p(gdi32.CreateDIBSection(dc, header, 0, ctypes.byref(bits), None, 0))
    before = ctypes.c_void_p(gdi32.SelectObject(dc, picture))
    drawn = user32.DrawIconEx(dc, 0, 0, handle, side, side, 0, None, 3)                       # DI_NORMAL
    gdi32.GdiFlush()
    data = bytearray(ctypes.string_at(bits, side * side * 4)) if drawn else None
    gdi32.SelectObject(dc, before)
    gdi32.DeleteObject(picture)
    gdi32.DeleteDC(dc)
    user32.DestroyIcon(handle)
    if data is None:
        return None
    data[0::4], data[2::4] = data[2::4], data[0::4]
    if not any(data[3::4]):                                # (an old icon, without transparency of its own)
        data[3::4] = bytes(255 if any(data[i:i + 3]) else 0 for i in range(0, len(data), 4))
    return side, side, bytes(data)
