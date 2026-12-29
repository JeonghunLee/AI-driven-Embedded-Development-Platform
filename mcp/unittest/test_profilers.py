"""Speed of the network, and the start of the server: how the answers of the programs are read."""

import json
import shutil
import subprocess
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from sub_mcp.equipment.capture_svg import time_chart
from sub_mcp.profiling import profiler
from sub_mcp.profiling.profiler import (
    profiler_command,
    profiler_result,
    summarize_calls,
    summarize_disks,
    summarize_events,
    summarize_kernel,
    summarize_processes,
    summarize_waiting,
)


@pytest.fixture(autouse=True)
def folder(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "pytest"))


def test_iperf():
    from profilers.iperf import read_speed

    parts = [{"sum": {"end": 1.0, "bits_per_second": 9e8}}]
    sent, received = {"bits_per_second": 9.5e8, "retransmits": 7}, {"bits_per_second": 9.4e8}
    tcp = read_speed(json.dumps({"intervals": parts, "end": {"sum_sent": sent, "sum_received": received}}))
    assert (tcp.bits_per_second, tcp.repeated, tcp.times, tcp.parts) == (9.4e8, 7, [1.0], [9e8])
    udp = read_speed(json.dumps({"intervals": parts, "end": {"sum": {"bits_per_second": 5e7, "lost_percent": 2.5, "jitter_ms": 0.1}}}))
    assert (udp.bits_per_second, udp.lost_percent, udp.jitter_ms, udp.repeated) == (5e7, 2.5, 0.1, 0)
    with pytest.raises(RuntimeError, match="unable to connect"):
        read_speed(json.dumps({"intervals": [], "end": {}, "error": "unable to connect"}))


def test_boot_chart():
    from profilers.boot_chart import read_plot

    def unit(name, begin, seconds):
        return {"name": name, "activating": begin * 10**6, "activated": (begin + seconds) * 10**6, "time": seconds * 10**6}

    units = [unit("a.service", 1, 2), unit("b.service", 3, 5), unit("late.service", 5, 90), unit("c.mount", 1, 1), unit("none.service", 0, 0), unit("multi-user.target", 9, 0)]
    end, services = read_plot(json.dumps(units) + "\n\n[]\n", "multi-user.target")
    assert end == 9 and [(service.name, service.begin, service.seconds) for service in services] == [("b", 3, 5), ("a", 1, 2)]
    with pytest.raises(RuntimeError, match="not reached graphical.target"):
        read_plot(json.dumps(units), "graphical.target")
    picture = time_chart("Start", [("<b>", 3, 5), ("n" * 50, 1, 2)], end)
    assert picture.count("<rect") == 3 and "&lt;b&gt;" in picture and "n" * 35 not in picture


def test_callgrind():
    text = """Profile data file 'x' (creator: callgrind-3.22.0)
1,234,567 (100.0%)  PROGRAM TOTALS
  900,000 (72.90%)  /src/app.c:main [/home/me/app]
   10,000 ( 0.81%)  ???:_dl_start [/usr/lib/ld-linux.so.2]
"""
    assert summarize_calls(text) == ["1234567 instructions", "72.90% /src/app.c:main [app]", "0.81% _dl_start [ld-linux.so.2]"]
    assert summarize_calls("") == []


def test_bars_begin_at_zero_and_the_change_is_drawn_as_points():
    from sub_mcp.equipment.capture_svg import bar_chart

    svg = bar_chart("Speed", "Time (s)", "Speed (Gbit/s)", [0.2, 0.4, 0.6], [4.0, 5.0, 5.0])
    assert svg.count('fill="#257de0"') == 3 and svg.count("<circle") == 2  # the first bar has none before it
    assert ">+25</text>" in svg and ">0.2</text>" in svg and "Average: 4.67" in svg
    many = bar_chart("Speed", "Time (s)", "Speed", [index + 1 for index in range(30)], [1.0] * 30)
    assert many.count("<circle") == 29 and ">1</text>" in many
    for ends, values in (([], []), ([1], [1, 2]), ([1], [0])):
        with pytest.raises(ValueError):
            bar_chart("Speed", "", "", ends, values)


PIDSTAT = """Linux 6.6 (server) 	12/27/26 	_x86_64_	(12 CPU)

# Time        UID       PID    %usr %system  %guest   %wait    %CPU   CPU  minflt/s  majflt/s     VSZ     RSS   %MEM   kB_rd/s   kB_wr/s kB_ccwr/s iodelay  Command
09:54:49     1000       399    90.00   10.00    0.00    0.00  100.00     7    158.42      0.00 1941688    2000   2.03      0.00    500.00      0.00       0  my app
09:54:49        0         7     1.00    0.00    0.00    0.00    1.00     5      2.97      0.00    3124     900   0.01     -1.00     -1.00     -1.00       0  other

# Time        UID       PID    %usr %system  %guest   %wait    %CPU   CPU  minflt/s  majflt/s     VSZ     RSS   %MEM   kB_rd/s   kB_wr/s kB_ccwr/s iodelay  Command
09:54:50     1000       399    50.00    0.00    0.00    0.00   50.00     7    158.42      0.00 1941688    3000   2.03      0.00      0.00      0.00       0  my app
"""
IOSTAT = """Linux 6.6 (server) 	12/27/26 	_x86_64_	(12 CPU)

Device            r/s     rkB/s   rrqm/s  %rrqm r_await rareq-sz     w/s     wkB/s   wrqm/s  %wrqm w_await wareq-sz  aqu-sz  %util
sda              0.00      0.00     0.00   0.00    0.00     0.00    0.00      0.00     0.00   0.00    0.00     0.00    0.00   0.00
sdd             10.00    100.00     0.00   0.00    0.10    10.00   20.00    400.00     0.00   0.00    2.50    20.00    0.10  20.00

Device            r/s     rkB/s   rrqm/s  %rrqm r_await rareq-sz     w/s     wkB/s   wrqm/s  %wrqm w_await wareq-sz  aqu-sz  %util
sdd              0.00      0.00     0.00   0.00    0.00     0.00   40.00    800.00     0.00   0.00    9.50    20.00    0.10  60.00
"""


def test_sysstat():
    assert summarize_processes(PIDSTAT.splitlines()) == [
        "75.0% of a processor  my app (399), 3000 KiB of memory, 500 KiB written",
        "0.5% of a processor  other (7), 900 KiB of memory, 0 KiB written",
    ]
    assert summarize_disks(IOSTAT.splitlines()) == ["sdd: 40% busy, at most 60%, 50 KiB/s read, 600 KiB/s written, a write took at most 9.5 ms"]
    assert summarize_processes([]) == summarize_disks([]) == []


def test_events_of_the_kernel_and_of_programs():
    report = """cpus=2
          <idle>-0     [001]  100.000001: sched_switch:         swapper/1:0 [120] R ==> my app:399 [120]
          my app-399   [001]  100.000200: irq_handler_entry:    irq=24 name=xhci_hcd
          my app-399   [001]  100.000300: sched_switch:         prev_comm=my app prev_pid=399 prev_prio=120 prev_state=S ==> next_comm=other next_pid=7 next_prio=120
          other-7      [001]  100.000400: sched_switch:         other:7 [120] S ==> my app:399 [120]
"""
    assert summarize_kernel(report) == [
        "3 changes of the running program, 1 interrupts", "2 times  my app got a processor", "1 times  other got a processor", "1 interrupts  xhci_hcd",
    ]  # fmt: skip
    events = ["[10:00:00.1] (+?.?????????) server my_app:begin: { cpu_id = 1 }, { size = 5 }", "[10:00:00.2] (+0.1) server sched_switch: { cpu_id = 1 }, { }"]
    assert summarize_events(events * 2) == ["4 events", "2 times  my_app:begin", "2 times  sched_switch"]
    assert "No events" in summarize_events([])[0]
    maps = ["@longest_us[my app]: 90", "@longest_us[other]: 1200", "@wait_us[my app]: count 5, average 10, total 50", "@wait_us[other]: count 2, average 700, total 1400"]
    assert summarize_waiting(maps)[0] == "other waited at most 1200 µs for a processor, 700 µs on average" and len(summarize_waiting(maps)) == 2


def test_latency_and_disk():
    from profilers.disk import read_speed
    from profilers.latency import read_latency

    found = read_latency("# Histogram\n000003 000100\n000004 000000\n000050 000001\n# Total: 000000101\n# Min Latencies: 00003\n# Avg Latencies: 00004\n# Max Latencies: 00050\n")
    assert (found.average, found.highest, found.histogram) == (4, 50, {3: 100, 50: 1})
    with pytest.raises(RuntimeError, match="no result"):
        read_latency("")
    job = {"read": {"bw_bytes": 4096000, "iops": 1000.0, "clat_ns": {"mean": 90000.0, "max": 5000000}}}
    speed = read_speed("note: something\n" + json.dumps({"jobs": [job]}), "read")
    assert (speed.operations_per_second, speed.average_us, speed.slowest_us) == (1000, 90, 5000)
    with pytest.raises(RuntimeError, match="no result"):
        read_speed("", "read")


@pytest.mark.parametrize("profiler", ["pidstat", "iostat"])
def test_sysstat_around_a_command(tmp_path, profiler):
    if not shutil.which(profiler):
        pytest.skip("not installed: sysstat")
    output = tmp_path / profiler
    command = profiler_command(profiler, ["sh", "-c", "timeout 2.5 sh -c 'while :; do :; done'; exit 3"], output)
    assert subprocess.run(command, timeout=30).returncode == 3  # that of the command, not of the profiler
    found = profiler_result(profiler, output)
    assert found and "Nothing was measured" not in found[0]
    if profiler == "pidstat":
        assert any("% of a processor  sh (" in line for line in found), found  # another test can need more of it


@pytest.mark.parametrize("name", ["ftrace", "bpftrace"])
def test_the_kernel_is_only_for_root(name, monkeypatch, tmp_path):
    monkeypatch.setattr(profiler.shutil, "which", lambda program: f"/usr/bin/{program}")
    monkeypatch.setattr(profiler.os, "geteuid", lambda: 1000, raising=False)
    with pytest.raises(ToolError, match="only for root"):
        profiler.profiler_command(name, ["true"], tmp_path / "out")
    monkeypatch.setattr(profiler.os, "geteuid", lambda: 0, raising=False)
    assert "true" in profiler.profiler_command(name, ["true"], tmp_path / "out")


def test_own_ebpf_program(monkeypatch, tmp_path):
    monkeypatch.setattr(profiler.shutil, "which", lambda program: f"/usr/bin/{program}")
    monkeypatch.setattr(profiler.os, "geteuid", lambda: 0, raising=False)
    output = profiler.profiler_output("bpftrace=trace/disk.bt", tmp_path / "run-001-profiling-disk.log")
    assert output.name == "run-001-profiling-disk.bpftrace"
    command = profiler.profiler_command("bpftrace=trace/disk.bt", ["true"], output)
    assert command[-3:] == ["trace/disk.bt", "--", "true"] and "-e" not in command
    output.write_text("Attaching 2 probes...\n\n@us[dd]: 7\n")
    assert profiler.profiler_result("bpftrace=trace/disk.bt", output) == ["@us[dd]: 7"]
    output.write_text("Attaching 2 probes...\n")
    assert "printed nothing" in profiler.profiler_result("bpftrace=trace/disk.bt", output)[0]


def test_lttng_without_events(tmp_path):
    """babeltrace2 fails when nothing was recorded. The step keeps the exit code of the program, and shows no errors."""
    fake = tmp_path / "lttng"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    output = tmp_path / "out.txt"
    result = subprocess.run(["sh", "-c", profiler.LTTNG, str(fake), str(output), "sh", "-c", "exit 3"], capture_output=True, text=True)
    assert (result.returncode, result.stderr) == (3, "") and profiler.profiler_result("lttng", output)[0].startswith("No events")


def test_firmware_belongs_to_the_board(monkeypatch, tmp_path):
    """BD-ESP32 finds the firmware of its pipelines, whatever their names are."""
    import main_mcp.config as config
    from profilers.firmware_profiler import firmware_of

    entry = lambda device, firmware: SimpleNamespace(device=device, directory=str(tmp_path), firmware=firmware)  # noqa: E731
    good = {"PL-Z": entry("BD-ESP32", "board.elf"), "PL-B": entry("BD-ESP32", ""), "PL-C": entry("BD-B", "other.elf")}
    monkeypatch.setattr(config, "load_pipelines", lambda: (good, {}))
    with pytest.raises(RuntimeError, match="lnxdev-cli run PL-Z --approved"):
        firmware_of("BD-ESP32")
    (tmp_path / "board.elf").touch()
    assert firmware_of("BD-ESP32") == tmp_path / "board.elf"
    with pytest.raises(RuntimeError, match="No pipeline of BD-A has"):
        firmware_of("BD-A")
    settings = Path(__file__).resolve().parents[1] / "pipeline_runner" / "PL-ESP32-CI-CD-CT-MULTI-Debug-001" / "PL-ESP32-CI-CD-CT-MULTI-Debug-001.toml"
    assert {"device": "BD-ESP32", "firmware": "build-board/esp32_test.elf"}.items() <= tomllib.loads(settings.read_text(encoding="utf-8")).items()


@pytest.mark.parametrize("tool", ["strace", "ltrace"])
def test_a_function_with_many_short_calls_is_not_cut_off(tmp_path, tool):
    """CT-TOOL-LTRACE-001 has read "0 calls of write" once: nine other functions had needed more time."""
    output = tmp_path / "calls"
    output.write_text("% time seconds usecs/call calls function\n------\n" + "".join(f" 5.00 0.1 1 1 other{number}\n" for number in range(12)) + " 0.80 0.01 5 20 write\n")
    assert profiler_result(tool, output)[-1].endswith("20 write")
