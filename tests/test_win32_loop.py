"""The Windows event loop's timers, without a window: Windows' own functions are stood in for, so this runs on any system."""

import collections
import ctypes
import importlib
import sys
import time
from unittest import mock

import pytest


@pytest.fixture
def win32(monkeypatch):
    name = "maclayer.macrun.gui.win32"
    if sys.platform != "win32":
        monkeypatch.setattr(ctypes, "WinDLL", lambda *a, **k: mock.MagicMock(), raising=False)
        monkeypatch.setattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE, raising=False)
        monkeypatch.delitem(sys.modules, name, raising=False)
    module = importlib.import_module(name)
    numbers = iter(range(1, 1 << 30))
    windows = mock.MagicMock()
    windows.SetTimer.side_effect = lambda *a: next(numbers)
    windows.GetQueueStatus.return_value = 0x40000                    # input waits, all the time
    monkeypatch.setattr(module, "user32", windows)
    monkeypatch.setattr(module, "guarded", lambda R, fn: fn())
    yield module
    if sys.platform != "win32":
        sys.modules.pop(name, None)


def loop(win32):
    b = object.__new__(win32.Win32Backend)
    b.R, b.error, b.helper, b.hinst = None, None, 1, None
    b.timers, b.due, b.soon, b.soon_number = {}, {}, {}, 0
    return b


def test_what_is_to_be_done_soon_does_not_begin_within_itself(win32):
    """A program that always has more to do, each piece taking its time, while input waits: every piece gets its turn, one after the other."""
    b = loop(win32)
    done, depth, deepest, others = [], [0], [0], []

    def piece():
        depth[0] += 1
        deepest[0] = max(deepest[0], depth[0], sum(1 for _ in stack()))
        done.append(1)
        if len(done) < 60:
            b.after(0.0, piece)
        time.sleep(0.007)                                             # (longer than a timer may be late)
        depth[0] -= 1

    def stack():
        f = sys._getframe()
        while f is not None:
            if f.f_code.co_name == "_run_soon":
                yield f
            f = f.f_back

    b.after(0.0, piece)
    b.after(0.001, lambda: others.append(len(done)))
    for _turn in range(400):                                          # what the message loop does: the timer that is due first
        if not b.timers:
            break
        b._fire(min(b.due, key=b.due.get))
    assert b.error is None and len(done) == 60
    assert deepest[0] <= 1, deepest
    assert others and others[0] < 60                                  # (and other timers were not kept waiting)


def test_a_timer_that_is_late_goes_before_a_newer_one(win32):
    b = loop(win32)
    order = collections.deque()
    first = b.after(0.001, lambda: order.append("first"))
    second = b.after(0.002, lambda: order.append("second"))
    time.sleep(0.01)
    b._fire(second)
    assert list(order) == ["first"] and first not in b.timers and second in b.timers
    b._fire(second)
    assert list(order) == ["first", "second"] and not b.timers
