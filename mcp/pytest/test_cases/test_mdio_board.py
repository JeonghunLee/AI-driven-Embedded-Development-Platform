import pytest

from conftest import CTResultRecorder
from single_parts import MdioBus


@pytest.mark.ct(
    test_id="CT-MDIO-001",
    category="communication",
    interface="MDIO",
    fixture_mode="mock",
    description="Find the Ethernet PHY of the board through MDIO, read its number 10 times, and tell whether it has a link and how fast",
    outputs="MDC and MDIO of the MDIO channel, MDIO only low",
)
def test_mdio_board(mdio: MdioBus, ct_result: CTResultRecorder) -> None:
    found = mdio.scan()
    ct_result.metrics["phys"] = len(found)
    ct_result.statistics["addresses"] = ", ".join(map(str, found)) or "None"
    with ct_result.sub_test("A PHY answers"):
        assert found, "No PHY answers: check MDC, MDIO, its pull-up resistor, and whether the PHY is out of reset"
        assert any(mdio.chip_number(phy) for phy in found), "Every number is 0: MDIO is stuck low"
    for phy in found:
        with ct_result.sub_test(f"PHY {phy}: the same number 10 times"):
            numbers = {mdio.chip_number(phy) for _ in range(10)}
            assert len(numbers) == 1, f"The number changes: {', '.join(f'0x{number:08X}' for number in sorted(numbers))}"
        ct_result.statistics[f"phy_{phy}_number"] = f"0x{numbers.pop():08X}"
        link = mdio.link(phy)  # without a cable there is no link, and this is no failure
        ct_result.statistics[f"phy_{phy}_link"] = (link.mode or "up, without negotiation") if link.up else "down"
