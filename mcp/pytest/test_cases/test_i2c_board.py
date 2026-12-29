import pytest

from conftest import CTResultRecorder
from single_parts import I2cBus


@pytest.mark.ct(
    test_id="CT-I2C-001",
    category="communication",
    interface="I2C",
    fixture_mode="mock",
    description="Find the chips on the I2C bus of the board, and ask each one 10 times",
    outputs="SCL and SDA of the I2C channel, only low",
)
def test_i2c_board(i2c: I2cBus, ct_result: CTResultRecorder) -> None:
    with ct_result.sub_test("Bus idle"):
        assert i2c.is_idle(), "SCL or SDA is low: check the pull-up resistors"
    found = i2c.scan()
    ct_result.metrics["devices"] = len(found)
    ct_result.statistics["addresses"] = ", ".join(f"0x{address:02X}" for address in found) or "None"
    with ct_result.sub_test("Scan"):
        assert 0 < len(found) < 112, "No chip answers" if not found else "SDA is stuck low"
    for address in found:
        with ct_result.sub_test(f"0x{address:02X} answers 10 times"):
            assert all(i2c.answers(address) for _ in range(10))
    with ct_result.sub_test("Bus idle afterwards"):
        assert i2c.is_idle(), "A chip holds SCL or SDA"
