"""The programs of Windows' Start menu, in /Applications for the programs that run here: launchers find them and open them.

Each is a stand-in, <Name>.app with an Info.plist that says what Windows starts for it; its icon comes from Windows when it is asked for.
MACLAYER_WINDOWS_APPS=0: there are none. (=<file>: those of a JSON list of [name, what starts it], for tests.)"""

from __future__ import annotations

import ctypes
import json
import os
import plistlib
import re
import sys
import time
from typing import Dict, List, Optional, Tuple

KEY = "MacLayerStarts"                                     # in the Info.plist of a stand-in
LOOKED = 60.0                                              # seconds after which Windows is asked again
NOT_PROGRAMS = re.compile(r"^(un|de)install|\buninstall\b|^read ?me|\.(html?|txt|pdf|chm|url|rtf|md)$|^https?:", re.I)
_known: Dict[str, object] = {}


def folder() -> str:
    from ..download import cache_dir

    return str(cache_dir() / "Windows programs")


def stand_ins() -> Dict[str, str]:
    """Name.app -> where it is."""
    said = os.environ.get("MACLAYER_WINDOWS_APPS", "")
    if said == "0" or os.name != "nt" and not said:
        return {}
    if _known.get("for") == said and time.monotonic() - _known["when"] < LOOKED:
        return _known["apps"]                              # type: ignore[return-value]
    apps = {}
    for name, starts in _listed(said):
        plain = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", name).strip(" .")
        if plain and plain + ".app" not in apps and not NOT_PROGRAMS.search(name) and not NOT_PROGRAMS.search(starts):
            place = _stand_in(plain, name, starts)
            if place:
                apps[plain + ".app"] = place
    _known.update({"for": said, "when": time.monotonic(), "apps": apps})
    return apps


def _listed(said: str) -> List[Tuple[str, str]]:
    if said not in ("", "1"):
        try:
            with open(said, encoding="utf-8") as f:
                return [(str(name), str(starts)) for name, starts in json.load(f)]
        except (OSError, ValueError, TypeError):
            return []
    return _apps_folder() or _start_menu()


def identifier(name: str) -> str:
    """The bundle identifier of a program of Windows, which has none."""
    return "windows." + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "program")


def _stand_in(plain: str, name: str, starts: str) -> Optional[str]:
    place = os.path.join(folder(), plain + ".app")
    info = {"CFBundleIdentifier": identifier(name), "CFBundleName": name, "CFBundleDisplayName": name, "CFBundlePackageType": "APPL",
            "CFBundleExecutable": "program", "CFBundleInfoDictionaryVersion": "6.0", KEY: starts}
    file = os.path.join(place, "Contents", "Info.plist")
    data = plistlib.dumps(info)
    try:
        try:
            with open(file, "rb") as f:
                if f.read() == data:
                    return place
        except OSError:
            pass
        os.makedirs(os.path.join(place, "Contents", "MacOS"), exist_ok=True)
        with open(os.path.join(place, "Contents", "MacOS", "program"), "w", encoding="utf-8") as f:
            f.write(f"A program of Windows: {starts}\n")
        with open(file, "wb") as f:
            f.write(data)
    except OSError:
        return None
    return place


def start(starts: str) -> bool:
    """What the Start menu does for it."""
    if os.environ.get("MACLAYER_GUI") == "image" or os.environ.get("MACLAYER_NO_OPEN") or os.name != "nt":
        sys.stderr.write(f"[appkit] start {starts}\n")
        return True
    try:
        os.startfile(starts)                               # type: ignore[attr-defined]
        return True
    except OSError:
        return False


# ======================================================================= what Windows has

def _start_menu() -> List[Tuple[str, str]]:
    """The shortcuts, where Windows cannot be asked."""
    found = []
    for root in ("ProgramData", "APPDATA"):
        top = os.path.join(os.environ.get(root, ""), "Microsoft", "Windows", "Start Menu", "Programs")
        for where, _folders, files in os.walk(top) if os.environ.get(root) else ():
            found += [(f[:-4], os.path.join(where, f)) for f in files if f.lower().endswith((".lnk", ".appref-ms"))]
    return found


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


def _guid(text: str) -> _GUID:
    import uuid

    return _GUID.from_buffer_copy(uuid.UUID(text).bytes_le)


APPS, ENUM_ITEMS = "1e87508d-89c2-42f0-8a7e-645a0f50ca58", "94f60519-2850-4924-aa5a-d15e84868039"
SHELL_ITEM, ENUM, PICTURES = ("43826d1e-e718-42ee-bc55-a1e261c37bfe", "70629033-e363-4a28-a567-0db78006e6d7",
                              "bcc18b79-ba16-442f-80c4-8a59c30c463b")


def _call(obj, slot: int, *args) -> int:
    """A method of a COM object, by its place; the arguments are ctypes values."""
    table = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    kind = ctypes.WINFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, *(type(a) if isinstance(a, (ctypes._SimpleCData, ctypes.Structure)) else
                                                                 ctypes.c_void_p for a in args))
    return kind(table[slot])(obj, *args)


def _shell_text(item, which: int) -> str:
    text = ctypes.c_void_p()
    if _call(item, 5, ctypes.c_int32(which - (1 << 32) if which >> 31 else which), ctypes.byref(text)) or not text.value:
        return ""
    try:
        return ctypes.wstring_at(text)
    finally:
        ctypes.windll.ole32.CoTaskMemFree(text)


def _apps_folder() -> List[Tuple[str, str]]:
    """All that the Start menu lists, the Store's apps too."""
    found: List[Tuple[str, str]] = []
    try:
        ctypes.windll.ole32.CoInitializeEx(None, 2)
        top, items = ctypes.c_void_p(), ctypes.c_void_p()
        if ctypes.windll.shell32.SHGetKnownFolderItem(ctypes.byref(_guid(APPS)), 0, None, ctypes.byref(_guid(SHELL_ITEM)), ctypes.byref(top)):
            return []
        failed = _call(top, 3, None, ctypes.byref(_guid(ENUM_ITEMS)), ctypes.byref(_guid(ENUM)), ctypes.byref(items))
        _call(top, 2)
        if failed:
            return []
        while True:
            item, n = ctypes.c_void_p(), ctypes.c_uint32()
            if _call(items, 3, ctypes.c_uint32(1), ctypes.byref(item), ctypes.byref(n)) or not n.value:
                break
            name, known_as = _shell_text(item, 0), _shell_text(item, 0x80018001)                # (as people read it; as Windows finds it)
            _call(item, 2)
            if name and known_as:
                found.append((name, known_as if NOT_PROGRAMS.search(known_as) else "shell:AppsFolder\\" + known_as))
        _call(items, 2)
    except (AttributeError, OSError, ValueError):
        pass
    return found


def picture(starts: str, side: int):
    """The icon Windows shows for it: width, height, RGBA."""
    if os.name != "nt":
        return None
    try:
        ctypes.windll.ole32.CoInitializeEx(None, 2)
        item, bitmap = ctypes.c_void_p(), ctypes.c_void_p()
        if ctypes.windll.shell32.SHCreateItemFromParsingName(ctypes.c_wchar_p(starts), None, ctypes.byref(_guid(PICTURES)), ctypes.byref(item)):
            return None

        class Size(ctypes.Structure):
            _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32)]
        failed = _call(item, 3, Size(side, side), ctypes.c_int32(4), ctypes.byref(bitmap))    # SIIGBF_ICONONLY
        _call(item, 2)
        if failed or not bitmap.value:
            return None
        gdi32, user32 = ctypes.windll.gdi32, ctypes.windll.user32
        header, room = (ctypes.c_uint32 * 10)(40, side, -side & 0xFFFFFFFF, 1 | 32 << 16), ctypes.create_string_buffer(side * side * 4)
        user32.GetDC.restype = ctypes.c_void_p
        screen = ctypes.c_void_p(user32.GetDC(None))
        rows = gdi32.GetDIBits(screen, bitmap, 0, side, room, header, 0)
        user32.ReleaseDC(None, screen)
        gdi32.DeleteObject(bitmap)
    except (AttributeError, OSError, ValueError):
        return None
    if rows != side:
        return None
    from PIL import Image

    b, g, r, a = Image.frombytes("RGBA", (side, side), room.raw).split()
    if not a.getbbox():
        return side, side, Image.merge("RGBA", (r, g, b, a.point(lambda _: 255))).tobytes()
    # (each colour has been multiplied by how solid it is)
    whole = Image.frombytes("RGBa", (side, side), Image.merge("RGBA", (r, g, b, a)).tobytes()).convert("RGBA")
    return side, side, whole.tobytes()
