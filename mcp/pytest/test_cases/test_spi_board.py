import pytest

from conftest import CTResultRecorder
from single_parts import SpiBus


@pytest.mark.ct(
    test_id="CT-SPI-001",
    category="communication",
    interface="SPI",
    fixture_mode="mock",
    description="Read the number of a flash memory on the board through SPI, 10 times at 0.1, 1, and 10 MHz",
    outputs="SCK, MOSI, and CS of the SPI channel",
)
def test_spi_board(spi: SpiBus, ct_result: CTResultRecorder) -> None:
    numbers = set()
    for frequency in (100_000, 1_000_000, 10_000_000):
        spi.set_clock(frequency)
        with ct_result.sub_test(f"{frequency / 1e6:g} MHz"):
            found = {spi.chip_number() for _ in range(10)}
            assert len(found) == 1, f"The number changes: {', '.join(sorted(number.hex(' ') for number in found))}"
            assert found not in ({bytes(3)}, {b"\xff" * 3}), "No chip answers: check the wires, CS, and the supply"
            numbers |= found
    ct_result.statistics["chip_number"] = " or ".join(sorted(number.hex(" ") for number in numbers))
    with ct_result.sub_test("The same number at each clock"):
        assert len(numbers) == 1
