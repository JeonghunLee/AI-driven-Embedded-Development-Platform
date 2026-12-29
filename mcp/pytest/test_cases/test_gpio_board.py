import pytest

from conftest import CTResultRecorder
from single_parts import GpioPins


@pytest.mark.ct(
    test_id="CT-GPIO-001",
    category="communication",
    interface="GPIO",
    fixture_mode="mock",
    description="Read the pins of the board 200 times without driving one: none may flicker",
)
def test_gpio_board(gpio: GpioPins, ct_result: CTResultRecorder) -> None:
    levels = [gpio.levels() for _ in range(200)]
    steady = levels[0]
    changed = 0
    for level in levels:
        changed |= level ^ steady
    names = [name for pin, name in enumerate(gpio.names) if changed >> pin & 1]
    ct_result.statistics["high"] = ", ".join(name for pin, name in enumerate(gpio.names) if steady >> pin & 1) or "None"
    ct_result.statistics["low"] = ", ".join(name for pin, name in enumerate(gpio.names) if not steady >> pin & 1) or "None"
    ct_result.metrics["pins_that_flicker"] = len(names)
    with ct_result.sub_test("Each pin keeps its level"):
        assert not names, f"These pins change: {', '.join(names)}"
