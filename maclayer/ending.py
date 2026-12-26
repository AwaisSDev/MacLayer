"""The end of a run. Python takes itself apart at the end of a process, while windows, sounds and threads of the program that ran are
still there: Windows may then call a function that has just been freed. So once everything is written, the process ends at once."""

from __future__ import annotations

import atexit
import os
import sys
import threading
from typing import Callable, NoReturn, Optional


def finish(code: Optional[int]) -> NoReturn:
    """End this process: what threads and modules still have to do is done, what is said is written."""
    try:
        threading._shutdown()                              # type: ignore[attr-defined] - (threads that are to be waited for)
        atexit._run_exitfuncs()
    except KeyboardInterrupt:
        code = code or 130
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None:
                stream.flush()
        except (OSError, ValueError):                      # (nobody reads it any more)
            pass
    code = (code or 0) & 0xFFFFFFFF
    os._exit(code - (1 << 32) if code >> 31 else code)     # (Windows has codes such as 0xC0000005)


def run(main: Callable[[], Optional[int]]) -> NoReturn:
    """main() as a process of its own; what it raises goes the usual way."""
    finish(main())
