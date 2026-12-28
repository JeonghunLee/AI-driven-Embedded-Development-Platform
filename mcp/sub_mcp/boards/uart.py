"""UART output collected in the background, from a virtual board or a serial port."""

import re
import select
import socket
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import serial
from mcp.server.mcpserver.exceptions import ToolError

LOG_LIMIT = 32 * 1024  # what an agent gets with one call
KEEP_LIMIT = 2 * 1024 * 1024  # what the log of a run can have: 3 minutes without a pause at 115200 baud
ANSWER_LIMIT = 1024 * 1024


class Uart:
    """Keep the latest output of a UART.

    receive() returns the available bytes, returns b"" when the UART is gone, and raises
    BlockingIOError when there is nothing to read.
    """

    def __init__(
        self, receive: Callable[[], bytes], send: Callable[[bytes], None], close: Callable[[], None],
        hold_reset: Callable[[bool], None] | None = None,
    ) -> None:  # fmt: skip
        self._receive, self._send, self._close = receive, send, close
        self.hold_reset = hold_reset  # keeps an ESP32 in reset, and lets it start
        self._log = bytearray()
        self._cut = 0  # the bytes before this position were not kept
        self._total = 0  # bytes received so far
        self._closed = False
        self._answers: list[bytearray] = []  # being received by exchange()
        self._changed = threading.Condition()
        self._thread = threading.Thread(target=self._collect, daemon=True)
        self._thread.start()

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def position(self) -> int:
        """The current end of the output, for read_log(since=...)."""
        return self._total

    def write(self, data: bytes) -> None:
        if self._closed:
            raise ToolError("The UART is closed.")
        try:
            self._send(data)
        except OSError as exc:  # includes serial.SerialException
            raise ToolError(f"Cannot write to the UART: {exc}") from exc

    def clear(self) -> None:
        """Drop everything received so far, including bytes that are still waiting."""
        with self._changed:
            self._drain()
            self._log.clear()
            self._cut = 0

    def read_log(self, wait_for: str | None, timeout_seconds: float, since: int = 0) -> tuple[str, bool]:
        """Return the log and whether its start was dropped. Wait for text that arrives after since."""
        with self._changed:
            if wait_for:
                needle = wait_for.encode()
                self._changed.wait_for(lambda: self._find(needle, since) or self._closed, timeout_seconds)
            return self._log[-LOG_LIMIT:].decode(errors="replace"), self._cut > 0 or len(self._log) > LOG_LIMIT

    def text(self, since: int = 0) -> str:
        """Return the kept output that arrived after since."""
        with self._changed:
            return self._log[max(0, len(self._log) - (self._total - since)) :].decode(errors="replace")

    def lost(self, since: int = 0) -> int:
        """Return how many bytes after since are missing at the start of text()."""
        with self._changed:
            return max(0, self._cut - since)

    def contains(self, text: str, since: int = 0) -> bool:
        with self._changed:
            return self._find(text.encode(), since)

    def exchange(self, data: bytes, hint: bytes, done: re.Pattern[bytes], timeout_seconds: float) -> bytes:
        """Send data and return all output after it, until done matches or the time runs out.

        done is only tried when hint is near the end, so that long output stays cheap. Unlike the log,
        the answer has its own limit.
        """
        answer = bytearray()

        def finished() -> bool:
            if self._closed or len(answer) > ANSWER_LIMIT:
                return True
            return answer.rfind(hint, max(0, len(answer) - 8192)) >= 0 and done.search(answer) is not None

        with self._changed:
            self._answers.append(answer)
        try:
            self.write(data)
            with self._changed:
                self._changed.wait_for(finished, timeout_seconds)
                return bytes(answer)
        finally:
            with self._changed:
                self._answers = [other for other in self._answers if other is not answer]

    @contextmanager
    def listening(self) -> Iterator[Callable[[], bytes]]:
        """Return a function that gives all output since its last call. The log keeps it as well."""
        new = bytearray()

        def take() -> bytes:
            with self._changed:
                data = bytes(new)
                new.clear()
                return data

        with self._changed:
            self._answers.append(new)
        try:
            yield take
        finally:
            with self._changed:
                self._answers = [other for other in self._answers if other is not new]

    def _find(self, needle: bytes, since: int) -> bool:
        start = max(0, len(self._log) - (self._total - since))
        return self._log.find(needle, start) >= 0

    def close(self) -> None:
        with self._changed:
            self._closed = True
            self._changed.notify_all()
        self._thread.join()
        self._close()

    def _collect(self) -> None:
        while not self._closed:
            with self._changed:
                self._drain()
            time.sleep(0.02)

    def _drain(self) -> None:
        for _ in range(64):  # let other threads in while the board floods the UART
            if self._closed:
                return
            try:
                data = self._receive()
            except BlockingIOError:
                return
            except OSError:
                data = b""
            if data:
                self._log += data
                self._total += len(data)
                for answer in self._answers:
                    answer += data
                if len(self._log) > KEEP_LIMIT:
                    del self._log[:-KEEP_LIMIT]
                    self._cut = self._total - KEEP_LIMIT
            else:
                self._closed = True
            self._changed.notify_all()


class SharedUart:
    """Gives the UART of a virtual board to a test program, through a socket that only this account can open."""

    def __init__(self, uart: Uart, write: Callable[[bytes], None]) -> None:
        self._uart, self._write = uart, write
        self._folder = tempfile.TemporaryDirectory(prefix="ldm-uart-")
        self.path = f"{self._folder.name}/uart"
        self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._socket.bind(self.path)
        self._socket.listen()
        self._socket.settimeout(0.1)
        self._ended = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._ended.set()
        self._thread.join()
        self._socket.close()
        self._folder.cleanup()

    def _serve(self) -> None:
        while not self._ended.is_set():
            try:
                connection, _ = self._socket.accept()
            except TimeoutError:
                continue
            with connection, self._uart.listening() as take:
                try:
                    self._carry(connection, take)
                except (OSError, ToolError):
                    pass  # the test program has ended, or the board has stopped: the test sees a closed connection

    def _carry(self, connection: socket.socket, take: Callable[[], bytes]) -> None:
        connection.settimeout(5)
        while not self._ended.is_set() and not self._uart.closed:
            if select.select([connection], [], [], 0.005)[0]:
                if not (data := connection.recv(4096)):
                    return
                self._write(data)
            if data := take():
                connection.sendall(data)


def open_serial(path: str, baudrate: int) -> Uart:
    try:
        # exclusive keeps out other programs that open the port the same way
        port = serial.Serial(path, baudrate, timeout=0, write_timeout=5, exclusive=True)
    except (OSError, ValueError) as exc:
        raise ToolError(f"Cannot open serial port {path}: {exc}") from exc

    def receive() -> bytes:
        data = port.read(4096)  # raises SerialException when the port is unplugged
        if not data:
            raise BlockingIOError
        return data

    def hold_reset(hold: bool) -> None:
        # The adapter of an ESP32 resets it while RTS is on and DTR is off. With both on, it starts from its flash.
        port.rts = True
        port.dtr = not hold

    return Uart(receive, port.write, port.close, hold_reset)
