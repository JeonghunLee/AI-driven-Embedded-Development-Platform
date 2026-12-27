"""Simulates Verilog with its own testbench, with Icarus Verilog, and reads the recorded waveforms (.vcd)."""

import os
import re
import shutil
import signal
import subprocess
import tempfile
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_result_dir
from pipeline_runner.result_folders import NO_BOARD
from pipeline_runner.pipeline import find_issues
from sub_mcp.equipment.capture_svg import logic_chart
from sub_mcp.equipment.capture_vcd import Level, read_vcd

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_$]{0,99}")
MOST_BYTES = 200_000_000  # of the waveform and of the output, so that a testbench without an end does not fill the disk
READ_BYTES = 50_000_000
POINTS = 2000  # in a picture
LOG_END = 4000
WAVES = """module lnxdev_waves;
    initial begin
        $dumpfile("waves.vcd");
        $dumpvars(0, {top});
    end
endmodule
"""


def simulate(sources: list[str], top: str, seconds: float) -> dict:
    """Compile the files, run the testbench, and keep its waveform. The testbench ends itself with $finish."""
    if not NAME.fullmatch(top):
        raise ToolError(f"{top!r} is not the name of a Verilog module.")
    files = [Path(source) for source in sources]
    for file in files:
        if not file.is_absolute() or file.suffix not in (".v", ".sv") or not file.is_file():
            raise ToolError(f"{file} must be the absolute path of a .v or .sv file on the server.")
    compiler, runner = shutil.which("iverilog"), shutil.which("vvp")
    if not compiler or not runner:
        raise ToolError("Icarus Verilog is not installed. On Ubuntu: sudo apt install iverilog")
    if not (results := load_result_dir()):
        raise ToolError("result_dir is missing in the configuration, so the waveform cannot be kept.")
    with tempfile.TemporaryDirectory(prefix="simulation-") as folder:
        Path(folder, "lnxdev_waves.v").write_text(WAVES.format(top=top), encoding="ascii")
        folders = [argument for parent in dict.fromkeys(file.parent for file in files) for argument in ("-I", str(parent))]
        log = Path(folder, "output.log")
        compiled = _run([compiler, "-g2012", "-Wall", "-Wno-timescale", *folders, "-s", top, "-s", "lnxdev_waves", "-o", "simulation",
                              *map(str, files), "lnxdev_waves.v"], folder, seconds, log)  # fmt: skip
        failure = "" if compiled == 0 else "It could not be compiled."
        if not failure:
            code = _run(["prlimit", f"--fsize={MOST_BYTES}", runner, "-n", "simulation"], folder, seconds, log)
            if code is None:
                failure = f"The testbench did not end within {seconds:g} seconds. Does it call $finish?"
            elif code == -signal.SIGXFSZ:
                failure = f"The waveform or the output has more than {MOST_BYTES // 1_000_000} MB."
            elif code:
                failure = f"Exit code {code}."
        with log.open(encoding="utf-8", errors="replace") as lines:
            issues = find_issues(lines)  # of the whole output, because an early error decides whether it has passed
        with log.open("rb") as file:
            file.seek(max(0, log.stat().st_size - 4 * LOG_END))  # a character has up to 4 bytes
            output = file.read().decode(errors="replace")[-LOG_END:]
        if not failure and (errors := [issue for issue in issues if issue.level == "error"]):
            failure = errors[0].text
        waveform = None
        if (waves := Path(folder, "waves.vcd")).is_file():
            waveform = results / NO_BOARD / "captures" / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{top}.vcd"
            waveform.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(waves, waveform)
    return {"passed": not failure, "failure": failure, "waveform": waveform and str(waveform),
            "issues": [asdict(issue) for issue in issues], "output": output}  # fmt: skip


def _run(command: list[str], folder: str, seconds: float, output: Path) -> int | None:
    """Return the exit code, or None after the time limit. What the command prints is added to the output."""
    with output.open("ab") as log:
        process = subprocess.Popen(["setpriv", "--pdeathsig", "KILL", *command], cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = process.wait(seconds)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        return code


def waveform(file: str, signals: list[str], start_ns: float, end_ns: float | None, limit: int) -> dict:
    """Return the changes of some signals in a part of the time, and draw those with one bit."""
    results = load_result_dir()
    path = Path(file).resolve()
    if not results or path.suffix != ".vcd" or not path.match(f"{results.resolve()}/*/captures/*.vcd") or not path.is_file():
        raise ToolError(f"{file} is not a .vcd file in result/<BOARD_ID>/captures of the server.")
    if path.stat().st_size > READ_BYTES:
        raise ToolError(f"The waveform has more than {READ_BYTES // 1_000_000} MB. Simulate a shorter time, or open it with GTKWave.")
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        found = read_vcd(text)
    except (AttributeError, KeyError, StopIteration, ValueError) as exc:
        raise ToolError(f"{file} cannot be read as a waveform: {exc!r}") from exc
    if missing := [name for name in signals if name not in found]:
        raise ToolError(f"No signal {missing[0]!r}. Known: {', '.join(sorted(found)[:100]) or 'none with whole numbers'}.")
    chosen = signals or sorted(found)[:16]
    last = max((changes[-1][0] for changes in found.values() if changes), default=0.0)
    stamps = re.findall(r"^#(\d+)\s*$", text[-10_000:], re.MULTILINE)
    if stamps and (unit := re.search(r"\$timescale\s+(\d+)\s*(\w+)", text)):
        last = max(last, int(stamps[-1]) * int(unit[1]) * {"s": 1e9, "ms": 1e6, "us": 1e3, "ns": 1.0, "ps": 1e-3, "fs": 1e-6}[unit[2]])
    end = last if end_ns is None else min(end_ns, last)
    if not start_ns < end:
        raise ToolError(f"The waveform ends at {last:g} ns, so nothing is left from {start_ns:g} ns.")

    changes, truncated = {}, False
    for name in chosen:
        before = [value for time, value in found[name] if time <= start_ns]
        rows = [(start_ns, before[-1] if before else "x")] + [(time, value) for time, value in found[name] if start_ns < time <= end]
        truncated |= len(rows) > limit
        changes[name] = [{"time_ns": time, "value": value} for time, value in rows[:limit]]
    rate = POINTS / (end - start_ns)
    rows = [(name, _levels(found[name], start_ns, rate)) for name in chosen if {value for _, value in found[name]} <= {0, 1, "x", "z"}]
    picture = None
    if rows:
        picture = path.with_name(f"{path.stem}-{datetime.now():%H%M%S-%f}.svg")
        picture.write_text(logic_chart(f"{path.stem}, {start_ns:g} to {end:g} ns", rows, rate * 1e9), encoding="utf-8")
    return {"signals": changes, "all_signals": sorted(found), "end_ns": last, "truncated": truncated, "svg": picture and str(picture)}


def _levels(changes: list[tuple[float, Level]], start: float, rate: float) -> list[Level]:
    levels: list[Level] = []
    position, value = 0, "x"  # nothing is known before the first value
    for index in range(POINTS):
        while position < len(changes) and changes[position][0] <= start + index / rate:
            value = changes[position][1]
            position += 1
        levels.append(value)
    return levels
