"""Reads the UART of a board while a test uses another connection, such as JTAG, so that the log shows what the board has printed."""

from __future__ import annotations

import threading

from test_equipments.settings import board_with
from test_record import note, note_silence

from .hil_board_uart import HILBoardUART


class Listener:
    """It sends nothing. A board with JTAG without a serial port in target_boards.toml, or whose port is in use, is tested without it."""

    def __init__(self) -> None:
        self._uart, self._stop = HILBoardUART(), threading.Event()
        self._thread: threading.Thread | None = None

    def connect(self) -> None:
        try:
            if board_with("serial")[0] != board_with("openocd")[0]:
                raise PermissionError("the board with JTAG has no serial port in target_boards.toml")
            self._uart.connect()
        except (RuntimeError, PermissionError) as error:
            note(f"no serial log: {error}")
            return
        self._thread = threading.Thread(target=self._listen, daemon=True)
        self._thread.start()

    def _listen(self) -> None:
        while not self._stop.is_set():
            try:
                self._uart.read(timeout_seconds=0.05)
            except OSError as error:
                note(f"the serial log ends: {error}")
                return

    def disconnect(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join()
            note_silence()
        self._uart.disconnect()
