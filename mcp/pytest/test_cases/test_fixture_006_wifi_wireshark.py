import pytest

from test_equipments.wifi_sniffer.frames import frames_of, pcap

from conftest import CTResultRecorder
from fixtures.fixture_006_wifi_wireshark import Fixture006, fixture_006


@pytest.mark.ct(
    test_id="CT-SNIFFER-005",
    category="communication",
    fixture_id="FIXTURE-006",
    fixture_mode="mock",
    description="Read the recording of the target board with Wireshark: no damaged frame, only this sender, and as many repeated frames as the server has counted",
)
def test_recording_in_wireshark(fixture_006: Fixture006, ct_result: CTResultRecorder) -> None:
    board = fixture_006.sniffer.board
    frames = frames_of(fixture_006.listen(), board)
    with ct_result.sub_test("The board is recorded"):
        assert frames
    report = fixture_006.wireshark.read(pcap(frames))
    ct_result.statistics.update({
        "frames": report.frames, "repeated": report.repeated, "damaged": report.damaged,
        "repeated_percent": 100 * report.repeated / max(report.frames, 1),
    })  # fmt: skip
    with ct_result.sub_test("Wireshark reads every frame"):
        assert report.frames == len(frames) and report.damaged == 0
    with ct_result.sub_test("Only the target board is in the recording"):
        assert report.senders == {board.hex(":"): len(frames)}
    with ct_result.sub_test("Wireshark counts the same repeated frames"):
        assert report.repeated == sum(frame.repeated for frame in frames) > 0
    with ct_result.sub_test("An incomplete recording is an error, not a good result"), pytest.raises(RuntimeError, match="cut short"):
        fixture_006.wireshark.read(pcap(frames)[:-10])
