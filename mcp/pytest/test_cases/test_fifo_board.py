import random
import time

import pytest

from conftest import CTResultRecorder
from single_parts import FifoPort


@pytest.mark.ct(
    test_id="CT-FIFO-001",
    category="communication",
    interface="FIFO",
    fixture_mode="mock",
    description="Send 64 KiB through the parallel FIFO to an FPGA that sends them back, and measure the speed",
    outputs="the eight data lines of the FIFO channel, together with the FPGA",
)
def test_fifo_board(fifo: FifoPort, ct_result: CTResultRecorder) -> None:
    size, count = 1024, 64
    begin, sent = time.monotonic(), 0
    with ct_result.sub_test("No byte is lost"):
        for number in range(count):
            data = random.Random(number).randbytes(size)
            assert fifo.write(data) == size
            assert fifo.read(size) == data, f"Block {number} is different"
            sent += size
    ct_result.metrics["bytes"] = sent
    ct_result.metrics["kib_per_second"] = round(sent / 1024 / max(time.monotonic() - begin, 1e-6), 1)
