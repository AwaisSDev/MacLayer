"""/Applications: the Mac apps that MacLayer has unpacked are there for the programs it runs, each as <Name>.app, beside those that
programs put there themselves (into a folder of MacLayer's own) and the programs of Windows (windows_programs.py). Launch Services finds them by identifier, and opening one starts it."""

from __future__ import annotations

import os
import plistlib
import subprocess
import sys
import time
from typing import Dict, List, Optional

from . import windows_programs

FOLDER = "/Applications"
LOOKED = 5.0                                               # seconds after which the folders are looked through again
_known: Dict[str, tuple] = {}                              # cache folder -> (when, {name: host path})
_about: Dict[str, dict] = {}                               # host path -> its Info.plist


def own_folder() -> str:
    """Where what programs put into /Applications goes."""
    from ..download import cache_dir

    return str(cache_dir() / "Applications")


def _bundles(top: str, depth: int) -> List[str]:
    """The apps in a folder of an unpacked archive, not those within others."""
    found, deeper = [], []
    try:
        with os.scandir(top) as entries:
            for e in entries:
                if e.name in ("__MACOSX", FOLDER[1:]) or e.is_symlink() or not e.is_dir():
                    continue
                if e.name.endswith(".app"):
                    if os.path.isfile(os.path.join(e.path, "Contents", "Info.plist")) and os.path.isdir(os.path.join(e.path, "Contents", "MacOS")):
                        found.append(e.path)
                else:
                    deeper.append(e.path)
    except OSError:
        return []
    for folder in deeper if depth > 0 else ():
        found += _bundles(folder, depth - 1)
    return found


def unpacked() -> Dict[str, str]:
    """Name.app -> where it is; of several with one name the one unpacked last."""
    from ..download import cache_dir

    top = str(cache_dir() / "apps")
    when, apps = _known.get(top, (0.0, {}))
    if time.monotonic() - when < LOOKED and when:
        return apps
    try:
        with os.scandir(top) as entries:
            folders = sorted((e.stat().st_mtime, e.path) for e in entries if e.is_dir() and not e.name.startswith("unpack-"))
    except OSError:
        folders = []
    apps = {}
    for _stamp, folder in folders:
        for path in _bundles(folder, 3):
            apps[os.path.basename(path)] = path
    _known[top] = (time.monotonic(), apps)
    return apps


def is_place(path: str) -> bool:
    return path == FOLDER or path.startswith(FOLDER + "/")


def host_path(path: str) -> Optional[str]:
    """Where something in /Applications is here (None: a Mac's own folder is meant)."""
    if os.path.isdir(FOLDER):
        return None
    name, _slash, rest = path[len(FOLDER) + 1:].partition("/")
    own = os.path.join(own_folder(), name) if name else own_folder()
    if not name and not os.path.isdir(own):
        os.makedirs(own, exist_ok=True)
    if name and not os.path.lexists(own):
        app = unpacked().get(name) or windows_programs.stand_ins().get(name)
        if app:
            _show(FOLDER + "/" + name, app)
            own = app
    return os.path.join(own, *rest.split("/")) if rest else own


def _show(guest: str, host: str) -> None:
    from .libsystem import GUEST_ALIASES

    pair = (host.replace("\\", "/"), guest)
    if all(h != pair[0] for h, _g in GUEST_ALIASES):
        GUEST_ALIASES.append(pair)


def names(m) -> List[str]:
    """What is in /Applications: the running program itself too."""
    here = [n for n in os.listdir(host_path(FOLDER) or FOLDER)]
    own = [p[len(FOLDER) + 1:] for p in m.path_map if p.startswith(FOLDER + "/") and "/" not in p[len(FOLDER) + 1:]]
    return sorted({*here, *own, *unpacked(), *windows_programs.stand_ins()})


def listdir(m, host: str) -> List[str]:
    """os.listdir for a folder that may be /Applications."""
    if not os.path.isdir(FOLDER) and os.path.basename(host.rstrip("/\\")) == FOLDER[1:] and \
            os.path.normcase(os.path.normpath(host)) == os.path.normcase(os.path.normpath(own_folder())):
        return names(m)
    return os.listdir(host)


def child(m, host: str, name: str) -> str:
    """os.path.join(host, name), for what listdir() answered."""
    full = os.path.join(host, name)
    if name.endswith(".app") and not os.path.lexists(full) and os.path.basename(host.rstrip("/\\")) == FOLDER[1:]:
        return m.map_path(FOLDER + "/" + name)
    return full


# ======================================================================= Launch Services
def information(host: str) -> dict:
    if host not in _about:
        try:
            with open(os.path.join(host, "Contents", "Info.plist"), "rb") as f:
                got = plistlib.load(f)
        except (OSError, ValueError, plistlib.InvalidFileException):
            got = {}
        _about[host] = got if isinstance(got, dict) else {}
    return _about[host]


def all_apps(m) -> Dict[str, str]:
    """Path as a program sees it -> here."""
    out = {}
    for name in names(m):
        guest = f"{FOLDER}/{name}"
        host = m.map_path(guest)
        if name.endswith(".app") and os.path.isdir(host):
            out[guest] = host
    return out


def with_identifier(m, identifier: str) -> Optional[str]:
    """The path of the app with a bundle identifier, as a program sees it; the running one first."""
    if not identifier:
        return None
    apps = all_apps(m)
    for guest in sorted(apps, key=lambda g: g not in m.path_map):
        if str(information(apps[guest]).get("CFBundleIdentifier", "")).lower() == identifier.lower():
            return guest
    return None


def with_name(m, name: str) -> Optional[str]:
    wanted = name[:-4] if name.endswith(".app") else name
    return next((g for g in all_apps(m) if g[len(FOLDER) + 1:-4].lower() == wanted.lower()), None)


def app_of(m, path: str) -> Optional[str]:
    """A path as a program says it -> the app here that it names, if it does."""
    host = m.map_path(path.rstrip("/"))
    return host if path.rstrip("/").endswith(".app") and os.path.isfile(os.path.join(host, "Contents", "Info.plist")) else None


def launch(host: str, arguments: List[str] = (), environment: Optional[Dict[str, str]] = None) -> bool:
    """Start an app, as a program of its own."""
    starts = information(host).get(windows_programs.KEY)
    if starts:
        return windows_programs.start(str(starts))
    if os.environ.get("MACLAYER_GUI") == "image" or os.environ.get("MACLAYER_NO_OPEN"):
        sys.stderr.write(f"[appkit] launch {os.path.basename(host)}\n")
        return True
    env = {k: v for k, v in os.environ.items() if k not in ("MACLAYER_PATHS", "MACLAYER_ARGV0", "MACLAYER_CHILD")}
    env.update(environment or {})
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    env["PYTHONPATH"] = os.pathsep.join(p for p in (root, os.environ.get("PYTHONPATH")) if p)
    how = {"creationflags": 0x00000200 | 0x08000000} if os.name == "nt" else {"start_new_session": True}      # (a group of its own, no console)
    try:
        subprocess.Popen([sys.executable, "-m", "maclayer.macrun", host, *arguments], env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **how)
    except OSError:
        return False
    return True
