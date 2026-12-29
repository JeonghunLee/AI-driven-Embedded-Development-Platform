"""In which functions the firmware of a real board spends its time, sampled through JTAG."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from test_equipments.settings import board_with
from test_record import tool_report


def firmware_of(board: str) -> Path:
    """Return the firmware of the pipeline that builds it for this board: "device" and "firmware" in its settings."""
    from main_mcp.config import load_pipelines

    pipelines = {name: entry for name, entry in load_pipelines()[0].items() if entry.device == board and entry.firmware}
    if not pipelines:
        raise RuntimeError(f"No pipeline of {board} has a firmware in its settings, so the names of the functions are unknown.")
    built = [firmware for entry in pipelines.values() if (firmware := Path(entry.directory) / entry.firmware).is_file()]
    if not built:
        raise RuntimeError(f"The firmware is not built. Run: lnxdev-cli run {min(pipelines)} --approved")
    return max(built, key=lambda firmware: firmware.stat().st_mtime)  # the board has the last one


def _reported(found: dict[str, Counter[str]]) -> dict[str, Counter[str]]:
    """Write the functions with the most samples of each processor into the log."""
    lines = [f"{cpu}: {100 * count / counts.total():5.1f}%  {count:6} samples  {name}" for cpu, counts in found.items() for name, count in counts.most_common(20)]
    tool_report("the profiler of the firmware", lines)
    return found


class FirmwareProfiler:
    def __init__(self) -> None:
        self._name, self._entry = board_with("openocd")

    def connect(self) -> None:
        self._firmware = firmware_of(self._name)

    def disconnect(self) -> None:
        pass

    def profile(self, seconds: float) -> dict[str, Counter[str]]:
        """Return how often each function was running, for each processor."""
        from sub_mcp.debug.openocd import profile

        return _reported(profile(self._entry.openocd, self._firmware, seconds))


class MockFirmwareProfiler:
    def connect(self) -> None:
        pass

    def disconnect(self) -> None:
        pass

    def profile(self, seconds: float) -> dict[str, Counter[str]]:
        return _reported({"cpu0": Counter({"esp_cpu_wait_for_intr": 99, "tick": 1}), "cpu1": Counter({"esp_cpu_wait_for_intr": 75, "busy": 25})})
