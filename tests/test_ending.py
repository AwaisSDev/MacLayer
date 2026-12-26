"""How a run ends: everything is written and cleaned up, and Python does not take itself apart around what still runs."""

import os
import subprocess
import sys

import pytest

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
