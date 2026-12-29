import pytest

from conftest import CTResultRecorder
from single_parts import Digilent


@pytest.mark.ct(
    test_id="CT-DIGILENT-030",
    category="functional",
    equipment="Digilent",
    fixture_mode="mock",
    description="Ask the Digilent device which power supplies its model has, and their voltages, without switching one on",
)
def test_digilent_supplies(digilent: Digilent, ct_result: CTResultRecorder) -> None:
    supplies = digilent.supplies()
    ct_result.metrics["supplies"] = len(supplies)
    ct_result.statistics["device"] = digilent.device_name
    for supply in supplies:
        ct_result.statistics[supply.name] = f"{supply.lowest:g} to {supply.highest:g} V"
        with ct_result.sub_test(supply.name):
            assert supply.lowest < supply.highest
