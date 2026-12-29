"""One channel of an FTDI adapter that is wired to a board for one purpose, such as A = ["spi"] in pytest.test_equipments.ftdi.toml."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any

from test_equipments.ftdi.hil import HILFTDIController
from test_equipments.settings import instrument


def channel_for(function: str) -> str:
    """Return the letter of the channel that is wired only to this function. This is the permission to use its pins."""
    name, entry = instrument("ftdi")
    found = [letter for letter, functions in entry.channels.items() if functions == [function]]
    if len(found) != 1:
        now = ", ".join(f"{letter} = {' or '.join(functions)}" for letter, functions in entry.channels.items()) or "none"
        raise PermissionError(f'{name} needs one channel for {function} alone, such as A = ["{function}"] in [equipment.{name}.channels]. Now: {now}.')
    return found[0]


class FTDIChannel:
    """Opens the channel, and makes all pins inputs again at the end."""

    function = ""  # as in the settings
    outputs = 0  # the pins that this function drives, as bits of ADBUS

    def __init__(self) -> None:
        self._ftdi = HILFTDIController()
        self._opened: AbstractContextManager[Any] | None = None
        self.channel = ""

    def _open(self) -> Any:
        letter = channel_for(self.function)
        self._ftdi.connect()
        try:
            self.channel = next(name for name in self._ftdi.channels if name.endswith(letter))
            if self.outputs & self._ftdi._forbidden(self.channel):
                raise PermissionError(f"{self.function} would drive a pin that is in input_only_pins")
            opened = self._enter()
            session = opened.__enter__()
        except BaseException:
            self._ftdi.disconnect()
            raise
        self._opened = opened
        return session

    def _enter(self) -> AbstractContextManager[Any]:
        return self._ftdi.session(self.channel)

    def disconnect(self) -> None:
        opened, self._opened = self._opened, None
        try:
            if opened:
                opened.__exit__(None, None, None)
        finally:
            self._ftdi.disconnect()
