"""What the parts of a test do, and what goes through its serial ports. The log of each test shows it, see conftest.py.

fixtures/compose.py watches every part, and a serial port is wrapped with logged_port(). A test itself does nothing for it.
"""

from __future__ import annotations

import dataclasses
import enum
import functools
import inspect
import re
import sys
import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import _GeneratorContextManager, contextmanager, suppress
from pathlib import PurePath
from typing import Any

ENDS = 300  # so many lines from the beginning and from the end are kept of each list; a test of a night would fill the memory
SHORT, FEW, ROW = 160, 8, 32  # characters of a value, entries of a list, and bytes in a line
DEEP = 4  # lists inside each other; one that contains itself has no end
JOINED = 0.05  # seconds: what comes sooner belongs to the same line
PRIVATE = re.compile(r"serial|mac\b|ssid|bssid|address_of|password|token|secret|host", re.IGNORECASE)  # names of values that are never shown
TEXT = re.compile(rb"[\t\r\n\x20-\x7e]+")

_inside = threading.local()  # a part that calls itself is one action
_now: Record | None = None


class Lines:
    """The first and the last lines, and how many were between them."""

    def __init__(self) -> None:
        self.first, self.last, self.count = [], deque(maxlen=ENDS), 0

    def add(self, at: float, text: str) -> None:
        self.count += 1
        (self.first if len(self.first) < ENDS else self.last).append((at, text))

    def __iter__(self) -> Iterator[str]:
        """Yield them in the order of time: a call is only known when it has ended."""
        yield from (f"{at:9.3f} s  {text}" for at, text in sorted(self.first, key=lambda line: line[0]))
        if left := self.count - len(self.first) - len(self.last):
            yield f"... {left} lines are left out"
        yield from (f"{at:9.3f} s  {text}" for at, text in sorted(self.last, key=lambda line: line[0]))


class Record:
    """The record of one test, with the seconds since its start."""

    def __init__(self) -> None:
        self._start, self._lock = time.monotonic(), threading.Lock()
        self.actions, self._serial = Lines(), Lines()
        self.reports: list[tuple[str, list[str]]] = []  # what each Linux tool has found
        self._open: tuple[float, float, str, bytearray] | None = None  # first and last time, direction, and bytes of the line that is not ready yet

    def seconds(self) -> float:
        return time.monotonic() - self._start

    def action(self, text: str, at: float | None = None) -> None:
        with self._lock:
            self.actions.add(self.seconds() if at is None else at, " ".join(text.split()))

    def serial(self, direction: str, data: bytes) -> None:
        """Collect bytes to lines: one for each line of a text, or for what comes without a pause."""
        with self._lock:
            now = self.seconds()
            for piece in data.splitlines(keepends=True):
                if self._open and (self._open[2] != direction or now - self._open[1] > JOINED or self._open[3].endswith(b"\n") or len(self._open[3]) >= 1024):
                    self._close()
                begin, _, _, line = self._open or (now, now, direction, bytearray())
                line += piece
                self._open = (begin, now, direction, line)

    def _close(self) -> None:
        begin, _, direction, data = self._open
        self._open = None
        if TEXT.fullmatch(data):
            self._serial.add(begin, f"{direction}  {data.decode('ascii').rstrip()}".rstrip())
            return
        for place in range(0, len(data), ROW):
            self._serial.add(begin, f"{direction}  {bytes(data[place : place + ROW]).hex(' ')}")

    def serial_lines(self) -> list[str]:
        with self._lock:
            if self._open:
                self._close()
            return list(self._serial)


def begin() -> Record:
    """Start the record of the next test."""
    global _now
    _now = Record()
    return _now


def end() -> None:
    global _now
    _now = None


def note(text: str) -> None:
    """Write one line into the log of the running test."""
    if _now:
        _now.action(text)


def tool_report(tool: str, lines: list[str]) -> None:
    """Write what a Linux tool has found into the log of the running test, complete and in its own words."""
    if _now and lines:
        _now.reports.append((tool, lines[:ENDS]))


def note_silence() -> None:
    """Tell it if nothing came through the serial port, so that nobody takes the log for incomplete."""
    if _now and not _now.serial_lines():
        _now.action("serial log: the port was open, and the board has printed nothing during this test")


def dialog(name: str, run: Callable[..., str]) -> Callable[..., str]:
    """Write each command to a program, such as OpenOCD, and its answer into the log of the test."""

    def ask(command: str, *args: Any) -> str:
        try:
            answer = run(command, *args)
        except Exception as error:
            note(f"{name} > {command}  < {_cut(f'{type(error).__name__}: {error}')}")
            raise
        note(f"{name} > {command}  < {_cut(answer) or 'done'}")
        return answer

    return ask


def show(value: Any, name: str = "", depth: int = 0) -> str:
    """Show a value in a few characters, and nothing that tells who or where somebody is. It never fails, because the test goes on."""
    try:
        return _show(value, name, depth + 1)
    except Exception:  # such as a value that another thread changes
        return type(value).__name__


def _show(value: Any, name: str, depth: int) -> str:
    if PRIVATE.search(name) and isinstance(value, str | bytes):
        return "<private>"
    if isinstance(value, enum.Enum):
        return value.name
    if value is None or isinstance(value, bool | int | float):
        return f"{value:g}" if isinstance(value, float) else str(value)
    if isinstance(value, bytes | bytearray):
        is_text = bool(TEXT.fullmatch(value[:64]))
        text, shown = (repr(bytes(value[:64]).decode("ascii")), 64) if is_text else (bytes(value[:16]).hex(" "), 16)
        return f"{len(value)} bytes {text}{'...' if len(value) > shown else ''}" if value else "0 bytes"
    if isinstance(value, PurePath):
        return value.name
    if isinstance(value, str):
        return repr(value if len(value) <= SHORT else value[:SHORT] + "...")
    if depth > DEEP:
        return "..."
    if isinstance(value, dict):
        shown = [f"{key}: {show(entry, str(key), depth)}" for key, entry in list(value.items())[:FEW]]
        return "{" + ", ".join(shown + (["..."] if len(value) > FEW else [])) + "}"
    if isinstance(value, list | tuple | set | frozenset):
        shown = [show(entry, "", depth) for entry in list(value)[: FEW if len(value) <= FEW else 3]]
        return f"[{', '.join(shown)}]" if len(value) <= FEW else f"{len(value)} entries [{', '.join(shown)}, ...]"
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return f"{type(value).__name__}({', '.join(f'{entry.name}={show(getattr(value, entry.name), entry.name, depth)}' for entry in dataclasses.fields(value)[:FEW])})"
    return type(value).__name__


def _cut(text: str) -> str:
    return text if len(text) <= 2 * SHORT else text[: 2 * SHORT] + "..."


@contextmanager
def watched(*parts: Any) -> Iterator[None]:
    """Write every call of these parts into the log: what was asked, the answer, and how long it took.

    A part with record_content = False only shows how much it returns: what a sniffer hears belongs to other devices.
    """
    changed = []
    for part in parts:
        for name, _ in inspect.getmembers(type(part), inspect.isfunction):
            if not name.startswith("_") and name not in getattr(part, "__dict__", {}):
                with suppress(AttributeError):  # a part with __slots__ cannot be watched
                    setattr(part, name, _watch(part, name, getattr(part, name)))
                    changed.append((part, name))
    try:
        yield
    finally:
        for part, name in changed:
            with suppress(AttributeError):
                delattr(part, name)


@contextmanager
def _follow(manager: _GeneratorContextManager) -> Iterator[Any]:
    """Watch what a part gives for a while too, such as one channel of an FTDI adapter."""
    with manager as inner, watched(inner):
        yield inner


def _watch(part: Any, name: str, call: Callable) -> Callable:
    content = getattr(part, "record_content", True)

    @functools.wraps(call)
    def watch(*args: Any, **options: Any) -> Any:
        if _now is None or getattr(_inside, "part", None) is part:
            return call(*args, **options)
        record, earlier, begin_of_call = _now, getattr(_inside, "part", None), _now.seconds()
        _inside.part = part
        answer = "did not end"
        try:
            result = call(*args, **options)
            if isinstance(result, _GeneratorContextManager):
                return _follow(result)
            answer = "" if result is None else show(result) if content else f"{len(result)} entries" if hasattr(result, "__len__") else type(result).__name__
            return result
        except BaseException as error:
            answer = f"{type(error).__name__}: {error if content else ''}"
            raise
        finally:
            _inside.part = earlier
            asked = ", ".join([*(show(value) for value in args), *(f"{key}={show(value, key)}" for key, value in options.items())]) if content else "..." if args or options else ""
            took = record.seconds() - begin_of_call
            record.action(_cut(f"{type(part).__name__}.{name}({asked})") + (f" -> {_cut(answer)}" if answer else "") + f"  ({1000 * took:.1f} ms)", begin_of_call)

    return watch


class LoggedPort:
    """A serial port that writes what is sent (TX) and received (RX) into the log of the test. Everything else goes to the port itself."""

    def __init__(self, port: Any) -> None:
        object.__setattr__(self, "_port", port)
        object.__setattr__(self, "_record", _now)  # of the test that has opened it, also if a thread reads longer

    def read(self, size: int = 1) -> bytes:
        data = self._port.read(size)
        if data and self._record:
            self._record.serial("RX", bytes(data))
        return data

    def write(self, data: bytes) -> int:
        sent = self._port.write(data)
        if self._record:
            self._record.serial("TX", bytes(data[:sent]))
        return sent

    def __getattr__(self, name: str) -> Any:
        return getattr(self._port, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in ("dtr", "rts") and self._record:
            self._record.action(f"serial port: {name.upper()} {'on' if value else 'off'}")
        setattr(self._port, name, value)

    def __enter__(self) -> LoggedPort:
        self._port.__enter__()
        return self

    def __exit__(self, *reason: object) -> None:
        self._port.__exit__(*reason)


def _program(event: str, details: tuple) -> None:
    """Write each program that a test starts into its log, without what a login needs."""
    if event != "subprocess.Popen" or _now is None:
        return
    with suppress(Exception):  # a line of a log must never stop a program
        arguments = details[1] if isinstance(details[1], list | tuple) else [details[1]]
        words = [PurePath(str(arguments[0])).name, *(str(word) for word in arguments[1:])]
        _now.action("program: " + (words[0] if words[0] in ("ssh", "scp", "sshpass") else _cut(" ".join(words))))


sys.addaudithook(_program)
