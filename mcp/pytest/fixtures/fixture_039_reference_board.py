"""A reference board of TI: it checks the PCB tools with known values, and is the start of an own board. No hardware is needed."""

from collections.abc import Iterator
from dataclasses import dataclass

import pytest

from conftest import effective_fixture_mode
from fixtures.compose import connected
from test_tools import boards, kicad, pcb_tools, stackup

FIXTURE_META = {
    "fixture_id": "FIXTURE-039",
    "interfaces": [],
    "equipments": [],
    "tools": ["KiCad", "Cross Section", "ngspice"],
    "modes": {
        "mock": {"enabled": True},
        "hil": {"enabled": False},
    },
}


@dataclass(frozen=True)
class Fixture039:
    board: boards.Board
    section: stackup.CrossSection
    kicad: kicad.KiCad
    pcb: pcb_tools.PCBTools
    mode: str


@pytest.fixture
def fixture_039(request: pytest.FixtureRequest) -> Iterator[Fixture039]:
    mode = effective_fixture_mode(request)
    if missing := stackup.missing_program() or kicad.missing_program() or pcb_tools.missing_program():
        pytest.skip(missing)
    if not boards.folder_of("AM62A7"):
        pytest.skip("The reference board of TI is missing: bash scripts/setup_pcb_tools.sh boards     # in the repository of the server")
    board, section, circuit, tools = boards.Board("AM62A7"), stackup.CrossSection(), kicad.KiCad(), pcb_tools.PCBTools()
    with connected(board, section, circuit, tools):
        yield Fixture039(board=board, section=section, kicad=circuit, pcb=tools, mode=mode)
