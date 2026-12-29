"""dmesg comes first: what the kernel has reported is in the report of a failed run, before the other checks."""

import asyncio
import json
import os
import shlex

import pytest

from pipeline_runner.pipeline import StepReport
from sub_mcp.profiling import kernel_log, kernel_state
from test_script import pipeline, run  # noqa: F401

BEFORE = "<6>[    1.000000] Linux version 6.6\n<3>[    5.000000] old: I/O error\n"
DURING = """<6>[   10.000000] usb 1-1: new high-speed USB device
<6>[   11.000000] usb 1-1: USB disconnect, device number 3
<4>[   12.000000] ftdi_sio ttyUSB0: lost packets
<11>[   13.000000] app: user-level error
<3>[   14.000000] WSL (243) ERROR: CheckConnection: getaddrinfo() failed: -5
<4>[   15.000000] misc dxg: dxgk: dxgkio_escape: Ioctl failed: -22
"""


def test_levels_and_noise():
    messages = kernel_log.parse(BEFORE + DURING)
    assert [entry.level for entry in messages] == ["info", "err", "info", "info", "warn", "err"]
    assert [entry.seconds for entry in kernel_log.select(messages, "warn", since=5)] == [11, 12, 13]
    assert [entry.seconds for entry in kernel_log.select(messages, "err", since=5)] == [11, 13]  # a lost cable always matters
    assert len(kernel_log.select(messages, "info")) == 6 and kernel_log.parse("no kernel") == []


def test_routine_messages_of_usb_do_not_hide_a_warning():
    many = "".join(f"<6>[  {20 + number}.5] vhci_hcd: unlink->seqnum {number}\n<6>[  {20 + number}.6] vhci_hcd: urb->status -104\n" for number in range(200))
    text = DURING + many + "<6>[  900.0] vhci_hcd: the urb (seqnum 7) was already given back\n<6>[  901.0] vhci_hcd: connection closed\n"
    found = kernel_log.select(kernel_log.parse(text), "warn", since=11)
    assert [entry.seconds for entry in found] == [12, 13, 901]
    assert len(kernel_log.select(kernel_log.parse(text), "info")) > 400  # still there for who asks for everything


def test_long_messages_and_a_kernel_without_time():
    [entry] = kernel_log.select(kernel_log.parse("<6>[   10.0] " + "x" * 700 + " segfault"), "warn")
    assert entry.text.endswith("segfault")
    [entry] = kernel_log.select(kernel_log.parse("<3>mmc0: I/O error\n<6>random: ready"), "warn")
    assert (entry.seconds, entry.level, entry.text) == (0, "err", "mmc0: I/O error")


@pytest.fixture
def dmesg(tmp_path, monkeypatch):
    """A dmesg that prints the file "kernel"."""
    program = tmp_path / "bin" / "dmesg"
    program.parent.mkdir()
    program.write_text(f'#!/bin/sh\n[ "$1" = -r ] && exec cat "{tmp_path}/kernel"\n')
    program.chmod(0o755)
    (tmp_path / "kernel").write_text(BEFORE)
    monkeypatch.setenv("PATH", f"{program.parent}{os.pathsep}{os.environ['PATH']}")
    return tmp_path / "kernel"


def test_a_failed_run_begins_with_the_kernel(pipeline, dmesg):  # noqa: F811
    script = f"on_failure() {{ step look true; }}\nstep build true\nstep test sh -c 'cat >> {dmesg} <<END\n{DURING}END\nexit 1'\n"
    [report] = run(pipeline(script), 1)["runs"]
    step = next(StepReport(**entry) for entry in report["steps"] if entry["stage"] == "diagnose")
    assert step.name == "dmesg" and step.log.endswith("run-001-log-dmesg.log")
    assert [(issue["level"], issue["text"]) for issue in step.issues] == [
        ("error", "app: user-level error"), ("warning", "usb 1-1: USB disconnect, device number 3"), ("warning", "ftdi_sio ttyUSB0: lost packets"),
    ]  # fmt: skip
    log = open(step.log).read()
    assert "old:" not in log  # only what is new, but all of it: also what is no warning
    assert "new high-speed USB device" in log and [log.splitlines()[issue["line"] - 1].split(": ", 1)[1] for issue in step.issues] == [issue["text"] for issue in step.issues]


def test_a_passed_run_and_a_quiet_kernel_add_nothing(pipeline, dmesg):  # noqa: F811
    for script, code in ((f"step test sh -c 'echo \"<3>[ 20.0] x: broken\" >> {dmesg}'", 0), ("step test false", 1)):
        assert not [step for step in run(pipeline(script), code)["runs"][0]["steps"] if step["name"] == "dmesg"]


def test_the_agent_reads_the_kernel(connect, dmesg):
    dmesg.write_text(BEFORE + DURING)

    async def scenario():
        async with connect("claude") as client:
            found = await client.call_tool("get_kernel_log", {"level": "err", "limit": 2})
            assert [entry["text"] for entry in found.structured_content["messages"]] == ["usb 1-1: USB disconnect, device number 3", "app: user-level error"]
            shown = found.structured_content["older_not_shown"]
            everything = (await client.call_tool("get_kernel_log", {"level": "err"})).structured_content
            assert shown == len(everything["messages"]) - 2 > 0 and everything["older_not_shown"] == 0
            await client.call_tool("lock_device", {"device": "board-a", "purpose": "test"})
            refused = await client.call_tool("get_kernel_log", {"device": "board-a"})
            assert refused.is_error and "neither ssh nor console" in refused.content[0].text, json.dumps(refused.structured_content)

    asyncio.run(scenario())


STATE = """==> /proc/loadavg
0.50 0.40 0.30 1/200 999

==> /proc/meminfo
MemTotal:       1000 kB
MemFree:          10 kB
MemAvailable:     40 kB

==> /proc/pressure/io
some avg10=55.00 avg60=1.00 avg300=0.00 total=5
full avg10=0.00 avg60=0.00 avg300=0.00 total=1

==> /sys/class/thermal/thermal_zone0/temp
95000

==> /sys/class/net/eth0/statistics/rx_errors
7

==> /sys/class/net/eth0/statistics/tx_errors
0

==> /sys/bus/usb/devices/1-1/product
USB Serial Converter

==> disk
Filesystem 1024-blocks Used Available Capacity Mounted on
/dev/sda1 100 97 3 97% /
"""


def test_state_from_proc_and_sys():
    state = kernel_state.parse(STATE)
    assert state.values == {
        "load_1m": 0.5, "memory_available_percent": 4, "waiting_for_io_percent": 55, "temperature_thermal_zone0": 95, "eth0_rx_errors": 7, "disk_used_percent": 97,
    }  # fmt: skip
    assert state.usb == ["USB Serial Converter"] and len(state.warnings) == 5
    assert kernel_state.parse("") == kernel_state.KernelState({}, [])


def test_the_state_of_this_computer(connect):
    async def scenario():
        async with connect("claude") as client:
            state = (await client.call_tool("get_kernel_state", {})).structured_content
            assert 0 < state["values"]["memory_available_percent"] < 100 and state["values"]["uptime_s"] > 0

    asyncio.run(scenario())


def test_the_question_fits_on_a_console():
    assert len(shlex.join(kernel_state.COMMAND)) < 900
