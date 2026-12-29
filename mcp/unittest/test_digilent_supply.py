"""Each Digilent model has other power supplies."""

import sys
from pathlib import Path

import pytest


@pytest.fixture
def supply(monkeypatch):
    before = set(sys.modules)
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "pytest"))
    from test_equipments.digilent import supply

    yield supply
    for name in set(sys.modules) - before:  # other tests load them from another folder
        if name.split(".")[0] == "test_equipments":
            del sys.modules[name]


def test_the_limits_are_those_of_the_model(supply):
    both = [supply.Supply("V+", 0.5, 5.0), supply.Supply("V-", -5.0, -0.5, channel=1)]
    assert supply.supply_for(3.3, both).channel == 0 and supply.supply_for(-3.3, both).channel == 1
    for voltage in (12, 0.1, -0.1, 0):
        with pytest.raises(ValueError, match="outside"):
            supply.supply_for(voltage, both)


def test_another_supply_is_never_used_instead(supply):
    """VIO of a Digital Discovery gives at most 3.3 V, and is the level of its pins."""
    with pytest.raises(RuntimeError, match=r"no supply V\+. It has: VIO: 1.2 to 3.3 V"):
        supply.supply_for(3.3, [supply.Supply("VIO", 1.2, 3.3)])
