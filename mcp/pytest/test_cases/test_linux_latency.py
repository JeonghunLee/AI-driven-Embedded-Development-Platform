"""How late this server reacts, and how fast its disk is. The real programs run, but only inside this computer."""

import pytest

from sub_mcp.equipment.capture_svg import line_chart

from conftest import CTResultRecorder
from profilers import disk, latency


@pytest.mark.ct(
    test_id="CT-PROFILE-CYCLICTEST-001",
    category="timing",
    profiler="cyclictest",
    fixture_mode="mock",
    description="Measure with cyclictest how late Linux wakes up a program that has to run every millisecond",
    picture="How often each delay was seen. A narrow peak on the left is good. Single points far to the right are rare long delays: they decide whether a deadline can be missed.",
)
def test_latency(ct_result: CTResultRecorder) -> None:
    if missing := latency.missing_program():
        pytest.skip(missing)
    found = latency.measure(seconds=5)
    ct_result.metrics.update({"average_us": found.average, "highest_us": found.highest})
    times = sorted(found.histogram)
    picture = line_chart("Delay of the wake-up", "Delay (µs)", "How often", [("count", times, [found.histogram[time] for time in times])]) if len(times) > 1 else None
    with ct_result.sub_test("At most 1 ms late on average", picture):
        assert found.average <= 1000


@pytest.mark.ct(
    test_id="CT-PROFILE-FIO-001",
    category="timing",
    profiler="fio",
    fixture_mode="mock",
    description="Measure with fio how fast the disk of the server writes a file, and reads small blocks at random places",
)
def test_disk(ct_result: CTResultRecorder) -> None:
    if missing := disk.missing_program():
        pytest.skip(missing)
    written = disk.measure("write", "1M", seconds=2)
    read = disk.measure("randread", "4k", seconds=2)
    ct_result.metrics.update({
        "write_mb_per_s": written.bytes_per_second / 1e6, "read_operations_per_s": read.operations_per_second,
        "read_average_us": read.average_us, "read_slowest_us": read.slowest_us,
    })  # fmt: skip
    with ct_result.sub_test("Writes at least 10 MB/s"):  # slower than a memory card: logs would delay the tests
        assert written.bytes_per_second >= 10e6
    with ct_result.sub_test("Reads at least 100 blocks per second"):
        assert read.operations_per_second >= 100
