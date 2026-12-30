"""Show a message on stderr when an operation takes a while."""

import shutil
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Event, Thread


@contextmanager
def waiting(what: str, after: float = 3.0) -> Iterator[None]:
    """After a delay, show the elapsed time once on redirected stderr, or update it on a terminal until the block ends."""
    stderr = sys.stderr
    terminal = stderr.isatty()
    stopped = Event()
    started = time.monotonic()
    shown = False

    def show() -> None:
        nonlocal shown
        delay = after
        while not stopped.wait(delay):
            elapsed = int(time.monotonic() - started)
            line = f"waiting for {what}, {elapsed} s"
            if terminal:
                line = line[:shutil.get_terminal_size().columns - 1]
            print(line, end="\r" if terminal else "\n", file=stderr, flush=True)
            shown = True
            if not terminal:
                return
            delay = 1

    thread = Thread(target=show, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join()
        if terminal and shown:
            print("\r\x1b[2K", end="", file=stderr, flush=True)
