"""The buses of an FTDI adapter as interfaces of a board: SPI, I2C, MDIO, GPIO, and FIFO."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from main_mcp.config import DeviceEntry

TESTS = Path(__file__).parents[1] / "pytest"


@pytest.fixture(autouse=True)
def board_tests(monkeypatch):
    before = set(sys.modules)
    monkeypatch.syspath_prepend(str(TESTS))
    yield
    for name in set(sys.modules) - before:  # other tests load them from another folder
        if name.split(".")[0] in ("test_interfaces", "test_equipments"):
            del sys.modules[name]


def adapter(monkeypatch, channels, **values):
    from test_interfaces import ftdi_channel

    entry = DeviceEntry("Adapter", None, None, 0, None, usb_id="0403:6010", channels=channels, **values)
    monkeypatch.setattr(ftdi_channel, "instrument", lambda kind: ("ft2232", entry))
    return ftdi_channel


def test_a_channel_for_something_else_is_never_used(monkeypatch):
    """An ESP-Prog is wired to JTAG and UART: SPI must not drive these pins."""
    module = adapter(monkeypatch, {"A": ["jtag"], "B": ["uart"]})
    with pytest.raises(PermissionError, match=r'A = \["spi"\].*Now: A = jtag, B = uart'):
        module.channel_for("spi")
    module = adapter(monkeypatch, {"A": ["uart", "spi", "i2c"], "B": ["uart"]})  # what the chip can do is not what is wired
    with pytest.raises(PermissionError, match="spi alone"):
        module.channel_for("spi")
    assert adapter(monkeypatch, {"A": ["jtag"], "B": ["spi"]}).channel_for("spi") == "B"


def test_a_pin_that_the_board_drives_stays_an_input(monkeypatch):
    from test_interfaces.spi import HILSPI

    adapter(monkeypatch, {"A": ["spi"]})
    spi, closed = HILSPI(), []
    spi._ftdi = SimpleNamespace(channels=("FT2232H A",), connect=lambda: None, disconnect=lambda: closed.append(True), _forbidden=lambda channel: 0x01)
    with pytest.raises(PermissionError, match="input_only_pins"):
        spi.connect()
    assert closed


def test_mdio_reads_and_writes_only_its_phy():
    from test_equipments.ftdi.buses import MDIO
    from test_interfaces.mdio.mock.mock_mdio import SimulatedPHY

    phy = SimulatedPHY(address=7)
    bus = MDIO(phy)
    assert bus.read(7, 2) == 0x2000 and bus.read(7, 3) == 0xA231 and bus.read(6, 2) is None
    bus.write(6, 4, 0x1234)
    assert phy.registers[4] == 0x01E1
    bus.write(7, 4, 0x1234)
    assert bus.read(7, 4) == 0x1234
    with pytest.raises(ValueError):
        bus.read(32, 0)


@pytest.mark.parametrize(("changes", "expected"), [
    ({}, (True, "1000 Mbit/s full duplex")), ({10: 0}, (True, "100 Mbit/s full duplex")),
    ({10: 0, 5: 0x4061}, (True, "10 Mbit/s full duplex")), ({1: 0x7949}, (False, "")),
])  # fmt: skip
def test_the_link_is_what_both_ends_can_do(changes, expected):
    from test_interfaces.mdio import MockMDIO

    mdio = MockMDIO()
    mdio.simulated.registers.update(changes)
    with mdio:
        link = mdio.link(3)
        assert (link.up, link.mode) == expected


def test_a_line_that_is_stuck_low_is_no_phy():
    from test_interfaces.mdio import MockMDIO

    mdio = MockMDIO()
    with mdio:
        mdio.simulated.command = lambda data, answer=0: bytes(answer)
        assert len(mdio.scan()) == 32 and not any(mdio.chip_number(phy) for phy in range(32))


def test_i2c_and_spi_have_the_common_methods():
    from test_interfaces.i2c import MockI2C
    from test_interfaces.spi import MockSPI

    with MockI2C() as i2c:
        assert i2c.scan() == [0x48, 0x50]
        i2c.write(b"\x10AB")
        i2c.write(b"\x10")
        assert i2c.read(2) == b"AB"
    with MockSPI() as spi:
        assert spi.write(b"\x9f\0\0\0") == 4 and spi.read()[1:] == spi.number and spi.read() == b""


def test_the_fifo_needs_the_eeprom_and_never_writes_it():
    from test_equipments.ftdi.hil import HILFTDIController

    asked = []

    def control(kind, request, value, index, size, timeout):
        asked.append((kind, request))
        return words.pop(0)

    ftdi = HILFTDIController()
    ftdi._use_chip("FT2232H")
    ftdi._device = SimpleNamespace(ctrl_transfer=control)
    words = [b"\xff\xff", b"\x00\x01", b"\x00\x01"]
    assert [ftdi.eeprom_mode(channel) for channel in ("FT2232H A", "FT2232H A", "FT2232H B")] == [0, 0, 1]
    words.append(b"\x00\x00")
    with pytest.raises(PermissionError, match="FT_PROG"), ftdi.fifo("FT2232H A"):
        pass
    assert set(asked) == {(0xC0, 0x90)}  # only reads
