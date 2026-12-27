"""The Wi-Fi of the target board, heard by the sniffer and read by Wireshark, a program that is not from this project."""

from collections.abc import Iterator
from dataclasses import dataclass

import pytest

from conftest import effective_fixture_mode
from fixtures.compose import connected
from test_equipments.wifi_sniffer.frames import Frame
from test_equipments.wifi_sniffer.hil import HILWiFiSniffer
from test_equipments.wifi_sniffer.mock import MockWiFiSniffer
from test_interfaces.uart.hil import HILBoardUART
from test_interfaces.uart.mock import MockBoardUART
from test_tools.packets import Wireshark, missing_program

FIXTURE_META = {
    "fixture_id": "FIXTURE-006",
    "interfaces": ["USB-UART"],
    "equipments": ["Wi-Fi Sniffer"],
    "tools": ["Wireshark"],
    "board": ["serial"],
    "modes": {
        "mock": {"enabled": True},
        "hil": {"enabled": True, "tried": "2026-12-27"},
    },
}


@dataclass(frozen=True)
class Fixture006:
    sniffer: MockWiFiSniffer | HILWiFiSniffer
    uart: MockBoardUART | HILBoardUART
    wireshark: Wireshark
    mode: str

    def listen(self) -> list[Frame]:
        """Let the board send 100 frames to everyone and 100 to an address that nobody has, and return all that is heard."""
        self.uart.write(b"!test radio\n")
        frames = self.sniffer.listen(7)
        self.uart.wait_for(b"radio error=0 ", 5)
        return frames


@pytest.fixture
def fixture_006(request: pytest.FixtureRequest) -> Iterator[Fixture006]:
    mode = effective_fixture_mode(request)
    if missing := missing_program():
        pytest.skip(missing)
    sniffer = HILWiFiSniffer() if mode == "hil" else MockWiFiSniffer()
    uart = HILBoardUART() if mode == "hil" else MockBoardUART()
    wireshark = Wireshark()
    with connected(wireshark, sniffer, uart):
        yield Fixture006(sniffer=sniffer, uart=uart, wireshark=wireshark, mode=mode)
