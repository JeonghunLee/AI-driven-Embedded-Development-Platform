"""The Monitor MCP finds dead Sub MCPs, missing cables, and runs that make no progress."""

import os
import signal
import time
from contextlib import nullcontext

from dataclasses import replace
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.channels import Channel
from main_mcp.config import MonitorConfig, load_monitor_config
from main_mcp.locks import main_client
from main_mcp.main_mcp import Claim
from main_mcp.mcp_status import read_mcp_status
from pipeline_runner.results import TimeEstimate
from sub_mcp.monitor import monitor_mcp
from sub_mcp.monitor.monitor_mcp import Monitor
from sub_mcp.profiling.profiling_mcp import profiling_job


@pytest.fixture
def settings(tmp_path, monkeypatch):
    path = tmp_path / "target_boards.toml"
    path.write_text(f'lock_dir = "{tmp_path}"\n[devices.Board-X]\nserial = "{tmp_path}/tty"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(path))
    return tmp_path


def wait_for(condition, seconds=30):
    end = time.monotonic() + seconds
    while not (found := condition()):
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.1)
    return found


def texts(monitor):
    return [(event["name"], event["text"]) for event in monitor.take_events()]


def test_dead_processes():
    monitor = Monitor()
    state = {"kind": "area", "name": "build", "state": "running", "silent_seconds": 0, "restarts": 2}
    assert monitor.look_at_processes([state]) == [] and texts(monitor) == []  # it was started again before the monitor came
    assert monitor.look_at_processes([state | {"state": "ended"}]) == [["area", "build"]]
    assert monitor.look_at_processes([state | {"state": "silent", "silent_seconds": 8}]) == []  # it can still answer
    assert monitor.look_at_processes([state | {"state": "silent", "silent_seconds": 31}]) == [["area", "build"]]
    monitor.look_at_processes([state | {"restarts": 3}])
    assert texts(monitor) == [("area build", "it was dead and has been started again")]


def test_a_cable_is_reported_once_and_when_it_is_back():
    monitor = Monitor()
    for _ in range(2):
        monitor.look_at_parts({"Target Board MCP Board-X": "no cable"})
    assert texts(monitor) == [("Target Board MCP Board-X", "no cable")]
    monitor.look_at_parts({})
    assert texts(monitor) == [("Target Board MCP Board-X", "works again")]


@pytest.mark.parametrize("name", ["pipeline/PL-Sim_1-CI-CD-CT-MULTI-Hello-001 in /project", "test/CT-UART-001 in /project", "CI/CI-HELLO-001 in /project", "CD/CD-HELLO-001 in /project"])
def test_a_run_without_progress(monkeypatch, name):
    estimate = TimeEstimate(5, 80.0, 100.0, "", "")
    monkeypatch.setattr(monitor_mcp, "run_estimate", lambda claim: estimate)
    monitor = Monitor()

    def look(progress, now):
        monitor.look_at_runs([Claim(name, "c", 1, None, "a", "p", "", "", progress), Claim("Board-X", "c", 1, None, "a", "p", "", "")], now)
        return monitor.stalled

    assert look("run-001, build.a", 1000) == {} and look("run-001, build.a", 1099) == {}
    assert look("run-001, build.a", 1101) == {name: "no progress for 1 min 41 s"}
    look("run-001, build.a", 1110)
    assert texts(monitor) == [(name, "stalled: no progress for 1 min 41 s")]  # only once
    assert look("run-001, test.b", 1111) == {} and look("run-001, test.b", 1205) == {}
    estimate = None  # with too few earlier runs, only a very long time is suspicious
    assert look("run-001, test.b", 1111 + 1700) == {} and name in look("run-001, test.b", 1111 + 1801)


def test_the_local_llm_tells_why_a_run_makes_no_progress(tmp_path, monkeypatch):
    folder = tmp_path / "Board-X" / "20260115-100000-PL-A"
    folder.mkdir(parents=True)
    (folder / "run-001-build-a.log").write_text("old\n")
    os.utime(folder / "run-001-build-a.log", (1, 1))
    (folder / "run-001-test-b.log").write_text("x" * 9000 + "\nwaiting for tick 3\n")
    asked, job = [], SimpleNamespace(add=lambda name, text: None)
    monkeypatch.setattr(monitor_mcp, "load_result_dir", lambda: tmp_path)
    monkeypatch.setattr(monitor_mcp, "load_local_llm_config", lambda: SimpleNamespace(model="m"))
    monkeypatch.setattr(monitor_mcp, "ticket", lambda *arguments: nullcontext(job))

    def run_task(ticket, config, model, task, inputs, private):
        asked.extend(inputs)
        return SimpleNamespace(answers=[SimpleNamespace(answer="It waits\nfor tick 3.")])

    monkeypatch.setattr(monitor_mcp, "run_task", run_task)
    run, monitor = Claim("pipeline/PL-A in /p", "c", 1, None, "a", "p", "", "", "run-001, test.b", output="last output 10:00:05, 2 lines", run_id=folder.name), Monitor()
    monitor_mcp.explain(monitor, run)
    name, text = asked[0]
    assert name == "run-001-test-b.log" and "last output 10:00:05" in text and text.endswith("waiting for tick 3\n") and len(text) < 6200
    assert texts(monitor) == [(run.resource, "the local LLM about run-001-test-b.log: It waits for tick 3.")]

    def not_configured():
        raise ToolError("no [local_llm]")

    monkeypatch.setattr(monitor_mcp, "load_local_llm_config", not_configured)
    monitor_mcp.explain(monitor, run)  # the run is only shown as stalled
    assert texts(monitor) == []


def test_only_a_run_that_was_not_stalled_before_is_explained(monkeypatch):
    monkeypatch.setattr(monitor_mcp, "run_estimate", lambda claim: TimeEstimate(5, 80.0, 100.0, "", ""))
    monitor, run = Monitor(), Claim("CI/CI-A in /p", "c", 1, None, "a", "p", "", "", "run-001, build.a", output="last output 10:00:05, 2 lines")
    assert [monitor.look_at_runs([run], now) for now in (1000, 1101, 1111)] == [[], [run], []]
    assert monitor.stalled == {run.resource: "no progress for 1 min 51 s, last output 10:00:05, 2 lines"}


def test_the_times_can_be_set(settings, monkeypatch):
    assert load_monitor_config() == MonitorConfig()  # without [monitor]
    path = settings / "server.toml"
    path.write_text("[monitor]\nstalled_seconds = 120\n")
    monkeypatch.setattr(monitor_mcp, "missing_parts", dict)
    monkeypatch.setattr(monitor_mcp, "run_estimate", lambda claim: None)
    monitor, run = Monitor(), Claim("CI/CI-A in /p", "c", 1, None, "a", "p", "", "", "run-001, build.a")
    client = SimpleNamespace(status=lambda: [])
    monitor_mcp.check_all(monitor, client, str)
    assert monitor.times.stalled_seconds == 120 and monitor.problems == {}
    assert [len(monitor.look_at_runs([run], now)) for now in (1000, 1119, 1121)] == [0, 0, 1]
    for wrong in ("stalled_seconds = 5", "check_seconds = true", 'check_seconds = "10"', "seconds = 5"):
        path.write_text(f"[monitor]\n{wrong}\n")
        monitor_mcp.check_all(monitor, client, str)
        assert "[monitor]" in monitor.problems["Settings"] and monitor.times.stalled_seconds == 120  # the times from before go on


def test_the_monitor_beside_the_main_mcp(settings, main_mcp):
    sub_mcps = main_mcp.sub_mcps
    assert "Monitor MCP" not in {entry.name for entry in read_mcp_status()}
    sub_mcps.start_monitor()

    def status(name):
        return next((entry for entry in read_mcp_status() if entry.name == name), None)

    board = wait_for(lambda: status("Target Board MCP Board-X").events and status("Target Board MCP Board-X"))
    assert "does not exist" in board.events[0] and board.status == "error"
    assert status("Monitor MCP").process.startswith("running for ")

    # It finds a dead Sub MCP. The Main MCP does not look at the others while the monitor is alive.
    profiling_job("memory", limit=1)
    [area] = sub_mcps.areas.values()
    first = area.process._process.pid
    os.kill(first, signal.SIGKILL)
    wait_for(lambda: area.process.state()["restarts"] == 1)
    assert area.process._process.pid != first
    assert wait_for(lambda: status("Profiling MCP").events)[-1].endswith("it was dead and has been started again")
    assert len(profiling_job("memory", limit=1)) == 1

    # The Main MCP starts the monitor again.
    first = sub_mcps.monitor.process._process.pid
    os.kill(first, signal.SIGKILL)
    wait_for(lambda: sub_mcps.monitor.process.state()["restarts"] == 1 and sub_mcps.monitor.process.state()["state"] == "running")
    assert "was started again 1 time" in status("Monitor MCP").process


def test_the_main_mcp_checks_all_itself_while_the_monitor_is_dead(settings, main_mcp, monkeypatch):
    profiling_job("memory", limit=1)
    main_mcp.sub_mcps.start_monitor()
    monkeypatch.setattr(main_mcp.sub_mcps.monitor.process, "state", lambda: {"state": "silent"})
    [area] = main_mcp.sub_mcps.areas.values()
    os.kill(area.process._process.pid, signal.SIGKILL)
    wait_for(lambda: area.process._restarts == 1)


def test_nobody_else_can_report(settings, main_mcp):
    main_mcp.sub_mcps.start_monitor()
    with pytest.raises(ToolError, match="only the Monitor MCP"):
        main_client().request("monitor", dead=[["area", "profiling"]], problems={}, stalled={}, events=[])


def test_mistake_in_the_settings(settings, main_mcp):
    (settings / "target_boards.toml").write_text(f'lock_dir = "{settings}"\n[devices.Board-X]\nserial = "COM3"\n')
    monitor = Monitor()
    monitor_mcp.check_all(monitor, main_client_of(settings), lambda: "")
    assert "must be an absolute path" in monitor.problems["Settings"]


def main_client_of(directory):
    from main_mcp.locks import MainClient

    return MainClient(directory / "main_mcp" / "main.sock")


def test_an_interface_that_dies_is_named_with_its_place(settings, monkeypatch):
    """The Main MCP can then tell which USB port it was, although Linux has already forgotten it."""
    real = Channel("IF-TA-UART-A-10c4:ea60", "UART", "HIL", "Target Board", "board-a", "USB 1-3:1.0, 10c4:ea60, ttyUSB2", usb_id="10c4:ea60")
    mock = Channel("IF-MO-UART-sim-1", "UART", "MOCK", "Target Board", "sim-1", "qemu-mps2-an385")
    monitor, found = Monitor(), [real, mock]
    monkeypatch.setattr(monitor_mcp, "all_channels", lambda devices: [replace(one) for one in found])
    assert len(monitor.look_at_channels()) == 2 and not monitor.take_events()
    found[0] = replace(real, id="IF-TA-UART-A", place="", phase="missing", usb_id="")
    for _ in range(2):  # it is told once, and remembered
        assert monitor.look_at_channels()[0]["last_place"] == real.place
    [event] = monitor.take_events()
    assert event["name"] == "device board-a" and event["text"] == "IF-TA-UART-A-10c4:ea60 has died: USB 1-3:1.0, 10c4:ea60, ttyUSB2 is gone"
    found[0] = real
    assert monitor.look_at_channels()[0]["last_place"] == ""
    assert ["is back" in event["text"] for event in monitor.take_events()] == [True]


def test_a_channel_is_new_until_its_sub_mcp_has_taken_it(settings, monkeypatch):
    first, second = (Channel(f"IF-TA-UART-{name}", "UART", "HIL", "Target Board", f"BD-{name}", f"USB 1-{name}") for name in "12")
    monitor, found = Monitor(), [first]
    monkeypatch.setattr(monitor_mcp, "all_channels", lambda devices: [replace(one) for one in found])

    def phases():
        return [one["phase"] for one in monitor.look_at_channels()]

    assert phases() == ["idle"]  # it was there before the server
    found.append(second)  # registered in the settings
    assert phases() == ["idle", "new"] and [event["text"] for event in monitor.take_events()] == ["IF-TA-UART-2 is new: USB 1-2"]
    monkeypatch.setattr(monitor_mcp.time, "monotonic", lambda now=monitor_mcp.time.monotonic: now() + monitor_mcp.NEW_SECONDS)
    assert phases() == ["idle", "idle"]
    found[0] = replace(first, place="", phase="missing")
    assert phases() == ["missing", "idle"]
    found[0] = first  # connected again
    assert phases() == ["new", "idle"]
    monitor.take_events()
    found[1] = replace(second, place="USB 1-2, ttyUSB1")  # gone and back so fast that nobody has seen it missing
    assert phases() == ["new", "new"]
    assert [event["text"] for event in monitor.take_events()] == ["IF-TA-UART-2 is back: USB 1-2, ttyUSB1, before USB 1-2"]
