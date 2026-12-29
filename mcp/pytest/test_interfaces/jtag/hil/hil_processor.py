"""The processor of a real board, through OpenOCD. The board always runs again afterwards. Its flash is never touched."""

from __future__ import annotations

import re

from test_equipments.settings import board_with
from test_record import dialog


# Where the code of each chip is: ROM and RAM, and the flash. A chip that is not here is refused, because the tests write to its RAM.
CODE = {"esp32": [(0x40000000, 0x40400000)], "esp32s3": [(0x40000000, 0x403E0000), (0x42000000, 0x44000000)]}


class HILProcessor:
    reset_address = 0x40000400  # of both chips, in their ROM
    free_ram = 0x50000000  # of both chips, RTC slow memory: the tests put back what was there

    def __init__(self) -> None:
        self._board, self._code = None, []

    def connect(self) -> None:
        from sub_mcp.debug.openocd import OpenOcd

        config = board_with("openocd")[1].openocd
        with open(config, encoding="utf-8") as file:
            chip = re.search(r"^\s*source \[find target/(\w+)\.cfg\]", file.read(), re.MULTILINE)
        if not chip or chip[1] not in CODE:
            raise PermissionError(f"These tests know the addresses of {' and '.join(CODE)}, and the board is another one.")
        self._code = CODE[chip[1]]
        self._board = OpenOcd(config)
        self._board.__enter__()
        self._board.run = dialog("OpenOCD", self._board.run)

    def disconnect(self) -> None:
        if self._board:
            try:
                if self.state() != "running":
                    self.resume()
            finally:
                self._board.__exit__(None, None, None)
                self._board = None

    def state(self) -> str:
        self._board.run("poll")
        return self._board.run("[target current] curstate").strip()

    def halt(self) -> None:
        self._board.run("halt")

    def resume(self) -> None:
        self._board.run("resume")

    def reset_and_halt(self) -> None:
        self._board.run("reset halt", 20)

    def program_counter(self) -> int:
        answer = self._board.run("reg pc")
        if not (found := re.search(r"pc \(/32\): (0x[0-9a-f]+)", answer, re.IGNORECASE)):
            raise RuntimeError(f"OpenOCD did not tell the program counter: {answer!r}")
        return int(found[1], 16)

    def in_code(self, address: int) -> bool:
        return any(start <= address < end for start, end in self._code)

    def write_words(self, address: int, words: list[int]) -> None:
        self._board.run(f"write_memory {address:#x} 32 {{{' '.join(map(hex, words))}}}")

    def read_words(self, address: int, count: int) -> list[int]:
        return [int(word, 0) for word in self._board.run(f"read_memory {address:#x} 32 {count}").split()]
