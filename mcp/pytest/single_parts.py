"""Parts that a test uses alone. It names the part in its ct marker, such as equipment="Digilent", and needs no fixture number.

A combination of two or more parts for a custom test belongs in fixtures/.
"""

import os
from collections.abc import Iterator

import pytest

from conftest import CTResultRecorder, effective_fixture_mode
from fixtures.compose import connected
from profilers.iperf import Iperf, missing_program
from test_equipments.digilent.hil import HILWaveFormsController
from test_equipments.digilent.mock import MockWaveFormsController
from test_equipments.ftdi.hil import HILFTDIController
from test_equipments.ftdi.mock import MockFTDIController
from test_equipments.saleae.hil import HILLogic2Controller
from test_equipments.saleae.mock.mock_logic2 import MockLogic2
from test_equipments.settings import instrument
from test_equipments.thermal_camera.mock import MockThermalCamera
from test_interfaces.fifo import HILFIFO, MockFIFO
from test_interfaces.gpio import HILGPIO, MockGPIO
from test_interfaces.i2c import HILI2C, MockI2C
from test_interfaces.jtag.hil import HILChipNumber, HILProcessor
from test_interfaces.jtag.mock import MockChipNumber, MockProcessor
from test_interfaces.mdio import HILMDIO, MockMDIO
from test_interfaces.network.mock import MockNetworkInterface
from test_interfaces.spi import HILSPI, MockSPI
from test_interfaces.uart.hil import HILBoardUART, Listener
from test_interfaces.uart.mock import ADDRESS, MockBoardUART, VirtualBoardUART

# It is read without starting a test. hil tells whether real hardware works, and board what target_boards.toml has to describe.
# JTAG has no "instrument": allow_outputs = true would also allow every other test to drive pins. Its permission is a channel
# with only "jtag" in test_equipments.ft2232.toml, or a board with openocd. The other buses of an FTDI adapter have the same rule:
# "channel" names what one channel has to be wired for, and without it the test is left out of a group.
PARTS = {
    "USB-UART": {"field": "interface", "hil": True, "board": ["serial"]},
    "USB-JTAG": {"field": "interface", "hil": True, "board": ["openocd"]},
    "USB-JTAG chain": {"field": "interface", "hil": True},
    "SPI": {"field": "interface", "hil": True, "channel": "spi"},
    "I2C": {"field": "interface", "hil": True, "channel": "i2c"},
    "MDIO": {"field": "interface", "hil": True, "channel": "mdio"},
    "GPIO": {"field": "interface", "hil": True, "channel": "gpio"},
    "FIFO": {"field": "interface", "hil": True, "channel": "fifo"},
    "Network": {"field": "interface", "hil": False},
    "Digilent": {"field": "equipment", "hil": True, "instrument": "digilent"},
    "FT2232H": {"field": "equipment", "hil": True, "instrument": "ftdi"},
    "Saleae": {"field": "equipment", "hil": True, "instrument": "saleae"},
    "Thermal Camera": {"field": "equipment", "hil": False},
    "iperf3": {"field": "profiler", "hil": False},
    "systemd-analyze": {"field": "profiler", "hil": False},
    "cyclictest": {"field": "profiler", "hil": False},
    "fio": {"field": "profiler", "hil": False},
}

Digilent = MockWaveFormsController | HILWaveFormsController
Ftdi = MockFTDIController | HILFTDIController
Saleae = MockLogic2 | HILLogic2Controller
BoardUart = MockBoardUART | VirtualBoardUART | HILBoardUART
Processor = MockProcessor | HILProcessor
JtagChain = MockChipNumber | HILChipNumber
SpiBus = MockSPI | HILSPI
I2cBus = MockI2C | HILI2C
MdioBus = MockMDIO | HILMDIO
GpioPins = MockGPIO | HILGPIO
FifoPort = MockFIFO | HILFIFO


@pytest.fixture
def uart(request: pytest.FixtureRequest, ct_result: CTResultRecorder) -> Iterator[BoardUart]:
    """In mock mode, this is the virtual ESP32 of the pipeline if there is one, and else an imitation."""
    if effective_fixture_mode(request) == "hil":
        part = HILBoardUART()
    elif os.environ.get(ADDRESS):
        part, ct_result.statistics["board"] = VirtualBoardUART(), "virtual ESP32"
    else:
        part = MockBoardUART()
    with connected(part):
        yield part


@pytest.fixture
def processor(request: pytest.FixtureRequest) -> Iterator[Processor]:
    hil = effective_fixture_mode(request) == "hil"
    part = HILProcessor() if hil else MockProcessor()
    with connected(*([Listener()] if hil else []), part):  # what the board prints meanwhile belongs into the log
        yield part


@pytest.fixture
def chip(request: pytest.FixtureRequest) -> Iterator[JtagChain]:
    part = HILChipNumber() if effective_fixture_mode(request) == "hil" else MockChipNumber()
    with connected(part):
        yield part


@pytest.fixture
def spi(request: pytest.FixtureRequest) -> Iterator[SpiBus]:
    part = HILSPI() if effective_fixture_mode(request) == "hil" else MockSPI()
    with connected(part):
        yield part


@pytest.fixture
def i2c(request: pytest.FixtureRequest) -> Iterator[I2cBus]:
    part = HILI2C() if effective_fixture_mode(request) == "hil" else MockI2C()
    with connected(part):
        yield part


@pytest.fixture
def mdio(request: pytest.FixtureRequest) -> Iterator[MdioBus]:
    part = HILMDIO() if effective_fixture_mode(request) == "hil" else MockMDIO()
    with connected(part):
        yield part


@pytest.fixture
def gpio(request: pytest.FixtureRequest) -> Iterator[GpioPins]:
    part = HILGPIO() if effective_fixture_mode(request) == "hil" else MockGPIO()
    with connected(part):
        yield part


@pytest.fixture
def fifo(request: pytest.FixtureRequest) -> Iterator[FifoPort]:
    part = HILFIFO() if effective_fixture_mode(request) == "hil" else MockFIFO()
    with connected(part):
        yield part


@pytest.fixture
def network() -> Iterator[MockNetworkInterface]:
    part = MockNetworkInterface()
    with connected(part):
        yield part


@pytest.fixture
def digilent(request: pytest.FixtureRequest) -> Iterator[Digilent]:
    part = HILWaveFormsController() if effective_fixture_mode(request) == "hil" else MockWaveFormsController()
    with connected(part):
        yield part


@pytest.fixture
def ftdi(request: pytest.FixtureRequest) -> Iterator[Ftdi]:
    part = HILFTDIController() if effective_fixture_mode(request) == "hil" else MockFTDIController()
    with connected(part):
        yield part


@pytest.fixture
def saleae(request: pytest.FixtureRequest) -> Iterator[Saleae]:
    part = HILLogic2Controller(*instrument("saleae")) if effective_fixture_mode(request) == "hil" else MockLogic2()
    with connected(part):
        yield part


@pytest.fixture
def camera() -> Iterator[MockThermalCamera]:
    part = MockThermalCamera()
    with connected(part):
        yield part


@pytest.fixture
def iperf() -> Iterator[Iperf]:
    if missing := missing_program():
        pytest.skip(missing)
    part = Iperf()
    with connected(part):
        yield part
