"""How a run ends: everything is written and cleaned up, and Python does not take itself apart around what still runs."""

import os
import subprocess
import sys

import pytest

ONLY_WITH_THE_CONVERTER = {"icons.py", "launcher_build.py"}                   # (what `wrap` itself uses)

STEPS = """
import atexit, sys, threading, time
from maclayer.ending import run

class Late:                                       # (what a window's function is: Python would take it away while others may still call it)
    def __del__(self):
        print("taken apart", flush=True)

late = Late()
late.itself = late

def slow():
    time.sleep(0.2)
    print("thread done")

def main():
    atexit.register(print, "cleaned up")
    threading.Thread(target=slow).start()
    threading.Thread(target=time.sleep, args=(60,), daemon=True).start()
    sys.stdout.write("no end of line ")
    return CODE
run(main)
"""


@pytest.mark.parametrize("code, seen", [("0", 0), ("None", 0), ("7", 7), ("255", 255)])
def test_everything_is_written_before_the_end(code, seen):
    r = subprocess.run([sys.executable, "-c", STEPS.replace("CODE", code)], capture_output=True, text=True, timeout=30)
    assert (r.returncode, r.stdout.split("\n"), r.stderr) == (seen, ["no end of line thread done", "cleaned up", ""], "")


@pytest.mark.skipif(os.name != "nt", reason="codes of Windows")
def test_codes_of_windows():
    r = subprocess.run([sys.executable, "-c", STEPS.replace("CODE", "0xC0000005")], capture_output=True, timeout=30)
    assert r.returncode == 0xC0000005


def test_errors_go_the_usual_way():
    r = subprocess.run([sys.executable, "-c", "from maclayer.ending import run\nrun(lambda: 1 / 0)"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "ZeroDivisionError" in r.stderr


def test_the_command_ends_with_its_code():
    r = subprocess.run([sys.executable, "-m", "maclayer", "run", "there-is-no-such-program"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and "there-is-no-such-program" in r.stderr + r.stdout


def test_wrapped_programs_have_what_they_import():
    """`maclayer wrap` puts maclayer.macrun beside a program, and only those of the other modules that it names."""
    import ast
    from pathlib import Path

    import maclayer
    from maclayer.macrun.cli import BESIDE

    top = Path(maclayer.__file__).parent
    todo, needed = [(f, len(f.relative_to(top).parts) - 1) for f in (top / "macrun").rglob("*.py")], set()
    while todo:
        file, depth = todo.pop()
        for node in ast.walk(ast.parse(file.read_text("utf-8"))):
            if not isinstance(node, ast.ImportFrom) or node.level != depth + 1:
                continue
            for name in [node.module.split(".")[0]] if node.module else [a.name for a in node.names]:
                f = top / f"{name}.py"
                if f.exists() and f.name not in needed:
                    needed.add(f.name)
                    if f.name in BESIDE:                   # (what is not there is named below)
                        todo.append((f, 0))
    assert "ending.py" in needed and "util.py" in needed
    assert needed - set(BESIDE) <= ONLY_WITH_THE_CONVERTER
