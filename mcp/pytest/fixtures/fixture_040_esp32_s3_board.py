"""The development board of Espressif for the ESP32-S3 as the start of an own board, from its files. No hardware is needed."""

from collections.abc import Iterator
from dataclasses import dataclass

import pytest

from conftest import effective_fixture_mode
from fixtures.compose import connected
from test_tools import boards, kicad, pcb_tools

FIXTURE_META = {
    "fixture_id": "FIXTURE-040",
    "interfaces": [],
    "equipments": [],
    "tools": ["KiCad", "ngspice"],
    "modes": {
        "mock": {"enabled": True},
        "hil": {"enabled": False},
    },
}


@dataclass(frozen=True)
class Fixture040:
    board: boards.Board
    kicad: kicad.KiCad
    pcb: pcb_tools.PCBTools
    mode: str


@pytest.fixture
def fixture_040(request: pytest.FixtureRequest) -> Iterator[Fixture040]:
    mode = effective_fixture_mode(request)
    if missing := kicad.missing_program() or pcb_tools.missing_program():
        pytest.skip(missing)
    if not boards.folder_of("ESP32-S3"):
        pytest.skip("The board of Espressif is missing: bash scripts/setup_pcb_tools.sh boards     # in the repository of the server")
    board, circuit, tools = boards.Board("ESP32-S3"), kicad.KiCad(), pcb_tools.PCBTools()
    with connected(board, circuit, tools):
        yield Fixture040(board=board, kicad=circuit, pcb=tools, mode=mode)
