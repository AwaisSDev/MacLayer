"""Real Mac apps, as their makers publish them, opened on this computer: which of them run, with pictures of their windows.

    python tests/real_apps.py out [app...]

The apps are downloaded from where Homebrew's catalogue says their makers publish them (cask:<name>), older versions from the makers' own servers. Nothing of them is kept in this
repository. (On Linux: MACLAYER_GUI=image, off-screen.) For each app: does it start, does it open a window (or an item in the menu bar), does it quit without an error?"""

import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# name: what to do before the picture; the slower ones get more time
APPS = {
    "hex-fiend": "", "itsycal": "status:;wait:1500;", "vienna": "wait:4000;", "skim": "", "textmate": "", "hammerspoon": "",
    "transmission": "", "quicksilver": "", "selfcontrol": "answer:Don't Send Reports;", "keepingyouawake": "", "mounty": "", "rectangle": "wait:3000;",
    "sequel-ace": "answer:Don't Share;wait:4000;", "iterm2": "wait:60000;keys:echo $((6*7)) > {proof};key:return;wait:4000;", "macdown": "wait:3000;", "gas-mask": "", 
    # (closes what it has to announce; its own tool must reach it from its terminal. Typed again later: the first time it may not be ready)
    "cmux": "wait:40000;clickat:435,24;wait:3000;keys:cmux ping > {proof};key:return;wait:15000;clickat:600,400;wait:1000;keys:cmux ping > {proof};"
            "key:return;wait:25000;",
    "alt-tab": "wait:3000;", "pearcleaner": "wait:4000;", "jordanbaird-ice": "status:;wait:1500;menu:Permissions;wait:3000;", "stats": "wait:3000;",
    "hiddenbar": "wait:3000;", "linearmouse": "wait:3000;", "monitorcontrol": "wait:3000;", "the-unarchiver": "", "latest": "wait:8000;",
    "swiftbar": "answer:{plugins};wait:8000;",              # (asks for its folder of plugins while it starts; ours has one)
    # (through the five pages of its first start into the launcher, where it reckons; copies the result, comes back by its global key,
    # and finds it in its clipboard history)
    "raycast-1.50": "wait:56000;" + "key:return;wait:7000;" * 5 + "keys:12*7;wait:12000;key:return;wait:8000;hotkey:alt+space;"
                    "wait:8000;keys:clipboard history;wait:12000;key:return;wait:15000;",
}


def script(name: str, out: Path) -> str:
    # (what is typed into a terminal: a file with a name of its own in the home folder, where its shell begins)
    steps = APPS.get(name, "")
    first = steps[:steps.index(";") + 1] if steps.startswith("answer:") else ""
    return f"{first}wait:4000;{steps[len(first):]}dump;shot:{out / (name + '.png')};quit;wait:1000;key:return".replace("{proof}", proof(name).name).replace(
        "{plugins}", str(out / "plugins"))


PLUGIN = """#!/bin/bash
echo "Pears $((6*7))"
echo "---"
echo "A line of its menu"
"""
# versions the catalogue no longer has: where the maker publishes them, and the file's SHA-256
SOURCES = {"raycast-1.50": ("https://releases.raycast.com/releases/1.50.0/download?build=arm", "a6fb8f2e097768b74b5ddf9e9f9c127b1fdfa980993a20c0d3b593a2e3fa0534")}
REAL_TIME = {"alt-tab", "swiftbar", "raycast-1.50"}                      # wait for what others do, also off-screen
SHOWN = {"swiftbar": "status item title='Pears 42'", "raycast-1.50": "'Paste to "}     # what has to be there at the end


ANSWERS = {"iterm2": "42", "cmux": "PONG"}              # what is typed there has to put into a file


def proof(name: str) -> Path:
    return Path.home() / f"maclayer-{name}.txt"


def source(name: str) -> str:
    """What maclayer is to run: the app's name in the catalogue, or the file, downloaded."""
    if name not in SOURCES:
        return f"cask:{name}"
    url, digest = SOURCES[name]
    file = Path(tempfile.gettempdir()) / f"maclayer-{name}.dmg"
    if not file.is_file():
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "maclayer"}), timeout=120) as answer:
            data = answer.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise OSError(f"{url} is not the file it was")
        file.write_bytes(data)
    return str(file)


def run(name: str, out: Path) -> dict:
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8", MACLAYER_NO_OPEN="1", MACLAYER_STUCK="130", MACLAYER_GC=os.environ.get("MACLAYER_GC", "log"),
               MACLAYER_GUI_SCRIPT=script(name, out))
    asked = "{proof}" in APPS.get(name, "")
    proof(name).unlink(missing_ok=True)
    if name == "swiftbar":
        (out / "plugins").mkdir(exist_ok=True)
        (out / "plugins" / "pears.10s.sh").write_text(PLUGIN, "utf-8", newline="\n")
        (out / "plugins" / "pears.10s.sh").chmod(0o755)
    if env.get("MACLAYER_GUI") == "image":                  # its seconds are not real ones, but full of frames to draw
        env["MACLAYER_GUI_SCRIPT"] = re.sub(r"wait:(\d+)", lambda m: f"wait:{min(int(m[1]), 3000)}", env["MACLAYER_GUI_SCRIPT"]) \
            if name not in SOURCES else env["MACLAYER_GUI_SCRIPT"]
        if name in REAL_TIME:
            env.update(MACLAYER_GUI_REALTIME="1", MACLAYER_GUI_TIMEOUT="400")
    try:
        what = source(name)
    except OSError as e:
        return {"name": name, "code": "none", "windows": 0, "items": 0, "missing": [], "seconds": 0, "error": f"not downloaded: {e}"[:200], "ok": False}
    start = time.monotonic()
    log = out / f"{name}.log"
    if log.exists():
        log = out / f"{name}-{len(list(out.glob(name + '*.log'))) + 1}.log"
    with open(log, "wb") as f:
        try:
            code = subprocess.run([sys.executable, "-m", "maclayer", "run", what], stdout=f, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, env=env, cwd=out, timeout=float(os.environ.get("APP_TIMEOUT", "420"))).returncode
        except subprocess.TimeoutExpired:
            code = "too slow"
    text = log.read_text("utf-8", "replace")
    windows = len(re.findall(r"^window .*visible=True", text, re.M))
    items = len(re.findall(r"^status item ", text, re.M))
    answered = not asked or proof(name).is_file() and proof(name).read_text().strip() == ANSWERS[name]
    shown = SHOWN.get(name, "") in text
    errors = re.findall(r"^(?:maclayer: .*|[A-Za-z.]*Error: .*|\[macrun\] .*(?:trap|fault).*)$", text, re.M)
    return {"name": name, "code": code, "windows": windows, "items": items, "missing": re.findall(r"^\[maclayer\] missing: (.*)$", text, re.M), "seconds": round(time.monotonic() - start),
            "error": errors[-1][:200] if errors else "" if answered and shown else f"not there: {SHOWN[name]}" if answered else "its shell did not do what was typed",
            "ok": code == 0 and bool(windows or items) and answered and shown}


def main() -> int:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    names = sys.argv[2:] or list(APPS)
    if len(set(names)) < len(names):                      # (one several times: one after the other)
        os.environ["APPS_AT_ONCE"] = "1"
    with ThreadPoolExecutor(int(os.environ.get("APPS_AT_ONCE", "3"))) as pool:
        results = []
        for r in pool.map(lambda n: run(n, out), names):
            results.append(r)
            print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['name']:<16} exit {r['code']}, {r['windows']} windows, {r['items']} menu bar items, "
                  f"{r['seconds']} s  {r['error']}", flush=True)
            for what in r["missing"]:                     # (the app went on without: something to add to maclayer)
                print(f"       {what}", flush=True)
    good = sum(r["ok"] for r in results)
    print(f"{good} of {len(results)} apps")
    return 0 if good == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
