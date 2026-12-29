"""Tests in mock mode talk to the firmware of a virtual ESP32, so that they find its mistakes."""

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from sub_mcp.boards.uart import SharedUart, Uart

TESTS = Path(__file__).parents[1] / "pytest"


class Firmware:
    """Ticks once a second and sends back what it gets, as the test firmware does. It can lose a tick."""

    def __init__(self, lost=0):
        self._waiting, self._ended, self._lost = bytearray(), False, lost
        self.uart = Uart(self._receive, self._waiting.extend, lambda: None)
        threading.Thread(target=self._tick, daemon=True).start()

    def _tick(self):
        clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW)  # noqa: E731  as a board, and as the test measures it: the other clocks run up to 5 % slower while Linux corrects its time
        number, start = 0, clock()
        for count in range(1, 60):
            number += 1
            if self._lost and number % self._lost == 0:
                number += 1
            self._waiting.extend(f"tick {number}\r\n".encode())
            while (left := start + count - clock()) > 0:
                time.sleep(min(left, 0.02))
            if self._ended:
                return

    def _receive(self):
        if not self._waiting:
            raise BlockingIOError
        data = bytes(self._waiting)
        del self._waiting[: len(data)]
        return data

    def close(self):
        self._ended = True
        self.uart.close()


@pytest.mark.parametrize("lost, passed", [(0, True), (4, False)])
def test_mistake_of_the_firmware_is_found(lost, passed):
    firmware = Firmware(lost)
    share = SharedUart(firmware.uart, firmware.uart.write)
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_cases/test_board_uart.py", "--fixture-mode", "mock"]
    try:
        result = subprocess.run(command, cwd=TESTS, env={**os.environ, "BOARD_UART": share.path}, capture_output=True, text=True, timeout=60)
    finally:
        share.close()
        firmware.close()
    assert "PASS CT-UART-002 MOCK" in result.stdout and "board virtual ESP32" in result.stdout, result.stdout
    assert ("PASS" if passed else "FAIL") == re.search(r"(\w+) CT-UART-003 MOCK", result.stdout)[1], result.stdout
    assert not Path(share.path).exists()
