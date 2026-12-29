"""What agents see of each Sub MCP while boards, instruments, and tools are in use."""

import os
import asyncio
import subprocess
import sys
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from main_mcp.channels import Channel, channels_of_work
from main_mcp.config import load_local_llm_config, load_pipelines
from main_mcp.locks import Waiting
from main_mcp.main_mcp import Claim
from main_mcp.mcp_status import McpStatus, RunTime, _channels_of_job, all_in_use, describe_waiting, items_of, read_mocks, read_mcp_status, run_time, status_of_main
from pipeline_runner.results import TimeEstimate
from sub_mcp.boards.devices import used_mcps
from sub_mcp.equipment import usb
from sub_mcp.local_llm.work_queue import ticket

EXTRA = """
[devices.meter]
description = "Script-controlled meter"

[pipelines.measure]
directory = "DIR"
device = "sim-1"
build = { wait = { command = ["sh", "-c", "until [ -e go ]; do sleep 0.05; done"], timeout_seconds = 20 } }
test = { voltage = { command = ["true"], uses = ["meter"] } }

[pipelines.debug]
directory = "DIR"
device = "sim-1"
firmware = "x.elf"
test = { stack = { gdb = ["bt"], expect = "main" }, time = { profile_seconds = 1 } }

[pipelines.unit]
directory = "DIR"
test = { all = { command = ["true"] } }
"""


@pytest.fixture
def config(tmp_path, connect, monkeypatch):
    path = tmp_path / "devices.toml"
    with path.open("a") as file:
        file.write(EXTRA.replace("DIR", str(tmp_path)))
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(path))


async def read(client):
    result = await client.call_tool("get_mcp_status", {})
    assert not result.is_error, result.content
    return {entry["name"]: (entry["status"], [user.split(", running for ")[0] for user in entry["used_by"]]) for entry in result.structured_content["result"]}


async def call(client, tool, **arguments):
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content
    return result.structured_content


def test_which_sub_mcps_belong_to_a_pipeline(config):
    pipelines, _ = load_pipelines()
    assert used_mcps(pipelines["measure"]) == ["Build MCP", "Target Board MCP sim-1", "Equipment MCP meter"]
    assert used_mcps(pipelines["debug"]) == ["Profiling MCP", "Debug MCP", "Target Board MCP sim-1"]
    assert used_mcps(pipelines["unit"]) == ["Build MCP"]


def test_adapter_of_a_board_belongs_to_its_pipeline(config, tmp_path, monkeypatch):
    (tmp_path / "pytest.test_equipments.ftdi.toml").write_text('[equipment.adapter]\ndescription = "UART adapter"\n')
    with (tmp_path / "devices.toml").open("a") as file:
        file.write('\n[devices.board-usb]\nserial = "/dev/null"\nequipments = ["adapter"]\n')
    claim = Claim("pipeline/b in /p", "1", 1, None, "a", "b", datetime.now().astimezone().isoformat(), "", "run-001, test.boot", ["Target Board MCP board-usb"])
    monkeypatch.setattr("main_mcp.mcp_status.main_client", lambda: SimpleNamespace(status=lambda: [claim], waiting=lambda: [], request=lambda _: {"areas": {}}))
    status = {entry.name: entry for entry in read_mcp_status()}
    for name in ("Target Board MCP board-usb", "Equipment MCP adapter"):
        assert (status[name].status, status[name].used_by) == ("busy", ["pipeline/b in /p, run-001, test.boot, running for 0 s"])
    assert status["Target Board MCP sim-1"].status in ("idle", "error")


def test_times_of_a_repeated_run_and_of_who_waits(config, monkeypatch):
    now = datetime.now().astimezone()
    monkeypatch.setattr("main_mcp.mcp_status.run_estimate", lambda claim: TimeEstimate(5, 100, 150, "", "") if "/" in claim.resource else None)
    claim = Claim("pipeline/b in /p", "1", 1, None, "a", "sim-1", (now - timedelta(seconds=40)).isoformat(), "", "run-037 of 100, test.boot")
    assert run_time(claim).describe() == "running for 40 s, usually 1 min 40 s, about 1 min left, all runs about 1 h 46 min"
    claim.progress = "run-001, test.boot"
    assert run_time(claim).describe() == "running for 40 s, usually 1 min 40 s, about 1 min left"
    line = [Waiting("codex", "test x", now.timestamp() - 5, ["sim-1"]), Waiting("claude", "test y", now.timestamp(), ["sim-1"])]
    first, second = describe_waiting(line, [claim], {claim.resource: run_time(claim)})
    assert first.endswith("waiting for 5 s, starts in about 1 min, latency 1 min 5 s") and "starts" not in second  # nobody knows how long the first one takes
    claim.since = (now - timedelta(seconds=200)).isoformat()
    assert run_time(claim).describe() == "running for 3 min 20 s, usually 1 min 40 s, longer than usual"


def test_expected_end(config, connect, tmp_path):
    with (tmp_path / "devices.toml").open("r+") as file:
        text = file.read()
        file.seek(0)
        file.write(f'result_dir = "{tmp_path}/result"\n{text}')
    (tmp_path / "go").touch()

    async def scenario():
        async with connect("claude") as claude:
            await call(claude, "lock_device", device="sim-1", purpose="test")
            for _ in range(5):
                run = await call(claude, "run_pipeline", pipeline="measure")
                assert (await call(claude, "get_pipeline_result", run_id=run["run_id"], wait_seconds=20))["passed"]
            (tmp_path / "go").unlink()
            await call(claude, "run_pipeline", pipeline="measure")
            jobs = {job["resource"].split(" ")[0]: job for job in (await call(claude, "get_job_status"))["result"]}
            assert jobs["sim-1"]["estimate"] is None
            estimate = jobs["pipeline/measure"]["estimate"]
            assert estimate["runs"] == 5 and estimate["usual_seconds"] <= estimate["slow_seconds"] < 10
            command = [sys.executable, "-m", "main_mcp.main_mcp", "status"]
            text = (await asyncio.to_thread(subprocess.run, command, capture_output=True, text=True, timeout=20)).stdout
            assert ", usually " in text
            (tmp_path / "go").touch()

    asyncio.run(scenario())


def test_missing_cables_and_tools(config, tmp_path, monkeypatch):
    with (tmp_path / "devices.toml").open("a") as file:
        file.write(f'\n[devices.board-u]\nserial = "{tmp_path}/ttyUSB0"\n[devices.psu]\nscpi = "{tmp_path}/ttyUSB1"\n')
    monkeypatch.setattr("main_mcp.mcp_status.which", lambda name: None if "gdb" in name else name)
    (tmp_path / "ttyUSB1").touch()
    status = {entry.name: entry for entry in read_mcp_status()}
    board = status["Target Board MCP board-u"]
    assert board.status == "error" and "ttyUSB0 does not exist" in board.error
    assert status["Debug MCP"].error == "gdb-multiarch is not installed."
    assert status["Equipment MCP psu"].status == status["Profiling MCP"].status == "idle"


def test_local_llm(config, tmp_path, monkeypatch):
    assert "Local LLM MCP" not in [entry.name for entry in read_mcp_status()]
    with (tmp_path / "devices.toml").open("a") as file:
        file.write('\n[local_llm]\nmodel = "a"\nurl = "http://127.0.0.1:9"\n')
    stopped = read_mcp_status()[-1]  # nothing listens on this port
    assert stopped.status == "error" and "127.0.0.1:9" in stopped.error
    monkeypatch.setattr("main_mcp.mcp_status.list_models", lambda config, timeout: ["b:latest"])
    assert read_mcp_status()[-1].error == "The model a is not installed in Ollama."
    monkeypatch.setattr("main_mcp.mcp_status.list_models", lambda config, timeout: ["a:latest"])
    assert read_mcp_status()[-1] == McpStatus("Local LLM MCP", "idle", [])
    loaded = {"a": 61}
    monkeypatch.setattr("main_mcp.mcp_status.loaded_models", lambda config, timeout: loaded)
    assert "Only 61 % of a are in the graphics card" in read_mcp_status()[-1].error
    loaded.clear()  # Ollama unloads it after some minutes, which repairs nothing
    assert read_mcp_status()[-1].status == "error"
    loaded["a"] = 100
    assert read_mcp_status()[-1].status == "idle"
    with ticket(load_local_llm_config(), "codex", "Summarize the log") as job:
        assert read_mcp_status()[-1] == McpStatus("Local LLM MCP", "busy", [f"codex: Summarize the log, RUN_ID {job.record.id}, running"])
        used, free = "IF-TA-UART-A-0403:6010-B", "IF-EQ-USB-scope-0403:6014"
        claim = Claim("board-a", "1", 1, None, "codex", "PL-A", datetime.now().astimezone().isoformat(), "", run_id=job.record.id, equipments=[used])
        waits = Waiting("codex", "PL-B", 0, ["scope"], run_id=job.record.id, hardware=[free])
        assert _channels_of_job(job.record.id, [claim], [waits]) == f", uses {used}, waits for {free}"
        assert _channels_of_job("another", [claim], [waits]) == ""
    assert read_mcp_status()[-1].status == "idle"


def test_processes_and_jobs(config, main_mcp, monkeypatch):
    """GDB runs in the process of the board, but the Debug MCP shows it. A process that hangs is an error."""
    now = datetime.now().timestamp()
    state = {"since": now - 60, "silent_seconds": 0, "restarts": 0, "jobs": []}
    sub_mcps = [
        state | {"kind": "device", "name": "sim-1", "state": "running", "restarts": 2, "jobs": [{"action": "gdb", "state": "running", "since": now - 3}]},
        state | {"kind": "area", "name": "build", "state": "silent", "silent_seconds": 8},
        state | {"kind": "device", "name": "removed", "state": "running"},  # no longer in devices.toml
    ]
    monkeypatch.setattr(main_mcp.sub_mcps, "jobs", lambda: {"ok": True, "areas": {}, "sub_mcps": sub_mcps})
    status = {entry.name: entry for entry in read_mcp_status()}
    board, debug, build = status["Target Board MCP sim-1"], status["Debug MCP"], status["Build MCP"]
    assert board.process == "running for 1 min, was started again 2 times" and board.jobs == ["gdb, running for 3 s"]
    assert debug.status == "busy" and debug.used_by == ["sim-1: gdb, running for 3 s"]
    assert build.status == "error" and "no sign of life for 8 s" in build.error
    assert status["Profiling MCP"].process == "not started"


def test_status_during_a_lock_and_a_pipeline(config, connect, tmp_path):
    async def scenario():
        async with connect("claude") as claude, connect("codex") as codex:
            before = await read(codex)
            assert {status for status, _ in before.values()} <= {"idle", "error"}  # error if a tool is not installed
            assert {"Build MCP", "Debug MCP", "Target Board MCP sim-1", "Equipment MCP meter"} <= set(before)

            await call(claude, "lock_device", device="sim-1", purpose="find a crash")
            locked = await read(codex)
            assert locked["Target Board MCP sim-1"] == ("busy", ["claude: find a crash"])
            assert locked["Build MCP"] == ("idle", [])

            run = await call(claude, "run_pipeline", pipeline="measure")
            async with asyncio.timeout(10):
                while "build.wait" not in str((running := await read(codex))["Build MCP"]):
                    await asyncio.sleep(0.05)
            for name in ("Build MCP", "Target Board MCP sim-1", "Equipment MCP meter"):
                status, [user] = running[name]
                assert status == ("used" if name == "Build MCP" else "busy")
                assert user.startswith("pipeline/measure in ") and user.endswith("run-001, build.wait")
            assert running["Debug MCP"][0] in ("idle", "error")

            command = [sys.executable, "-m", "main_mcp.main_mcp", "status"]
            text = (await asyncio.to_thread(subprocess.run, command, capture_output=True, text=True, timeout=20)).stdout
            assert "  busy      Equipment MCP meter\n            job       pipeline/measure in " in text and " Debug MCP" in text

            (tmp_path / "go").touch()
            assert (await call(claude, "get_pipeline_result", run_id=run["run_id"], wait_seconds=20))["passed"]
            async with asyncio.timeout(10):  # the run is released right after its result
                while (after := await read(codex))["Build MCP"][0] != "idle":
                    await asyncio.sleep(0.05)
            assert after["Equipment MCP meter"] == ("idle", [])
            assert after["Target Board MCP sim-1"][0] == "busy"  # the lock of the agent stays

    asyncio.run(scenario())


def test_adapter_that_is_also_an_instrument(config, tmp_path, monkeypatch):
    """A plain serial chip needs no mark. An adapter that is in the equipment settings does."""
    port = tmp_path / "ttyUSB0"
    port.touch()
    (tmp_path / "usb/1-1/1-1:1.0/ttyUSB0").mkdir(parents=True)
    for file, text in {"idVendor": "0403", "idProduct": "6010", "serial": "TESTA"}.items():
        (tmp_path / "usb/1-1" / file).write_text(text)
    (tmp_path / "by-id").mkdir()
    (tmp_path / "by-id/usb-ftdi").symlink_to(port)
    monkeypatch.setattr(usb, "SYSFS", tmp_path / "usb")
    monkeypatch.setattr(usb, "BY_ID", tmp_path / "by-id")
    path = tmp_path / "devices.toml"
    text = path.read_text().replace("[devices.board-a]", f'[devices.board-a]\nserial = "{port}"')
    path.write_text(text)

    def status():
        found = {entry.name: entry for entry in read_mcp_status()}
        return found["Target Board MCP board-a"], found.get("Equipment MCP ft2232")

    monkeypatch.setattr(usb, "_ports", lambda device: [str(port)])
    assert (status()[0].status, status()[0].same_hardware) == ("idle", [])

    (tmp_path / "pytest.test_equipments.ftdi.toml").write_text('[equipment.ft2232]\nusb_id = "0403:6010"\n')
    assert 'belongs to ft2232. Add equipments = ["ft2232"]' in status()[0].error

    path.write_text(text.replace("[devices.board-a]", '[devices.board-a]\nequipments = ["ft2232"]'))
    board, adapter = status()
    assert (board.status, board.same_hardware) == ("idle", ["ft2232"])
    assert (adapter.status, adapter.same_hardware) == ("idle", ["board-a"])
    output = subprocess.run([sys.executable, "-m", "main_mcp.main_mcp", "status"], capture_output=True, text=True).stdout
    assert "Target Board MCP board-a (same hardware as ft2232)" in output


def test_a_job_is_shown_in_items():
    """One line for each, so that people can tell them apart."""
    time = "running for 40 s, usually 1 min 40 s, about 1 min left"
    assert items_of(f"pipeline/PL-A in /p, RUN_ID 20260115-100000-PL-A, run-001 of 3, test.boot, {time}") == [
        ("job", "pipeline/PL-A in /p"), ("RUN_ID", "20260115-100000-PL-A"), ("step", "run-001 of 3, test.boot"), ("time", time)
    ]  # fmt: skip
    assert items_of("terminal: sleep 6, twice, running for 3 s") == [("job", "terminal: sleep 6, twice"), ("time", "running for 3 s")]
    assert items_of("RUN_ID 20260115-100000-PL-A, me/arm-build:1.1, for 3 s, 20 % CPU")[0] == ("RUN_ID", "20260115-100000-PL-A")
    assert items_of("picocom, which was started without the Main MCP") == [("job", "picocom, which was started without the Main MCP")]


def test_mock_tests_have_interfaces_of_their_own():
    claims = [Claim(f"test/test in /p, {name} mock", "c", number, None, "test", "no board", "2026-01-15T10:00:00+00:00", "") for number, name in enumerate(("CT-UART-*", "CT-SPI-001", "DV-ERC-001"))]
    claims.append(Claim("test/test in /p, CT-UART-002 hil", "c", 9, None, "test", "BD-A", "2026-01-15T10:00:00+00:00", ""))
    entry = read_mocks(claims, {claim.resource: RunTime(3, None, None, None) for claim in claims})
    assert [one.id for one in entry.channels] == ["IF-MO-UART-CT-UART", "IF-MO-SPI-CT-SPI-001"] and {one.phase for one in entry.channels} == {"busy"}
    assert len(entry.used_by) == 3 and entry.status == ("used" if (os.cpu_count() or 1) > 3 else "busy") and entry.capacity.startswith(f"{os.cpu_count()} at the same time")
    assert read_mocks([], {}).status == "idle"


def test_each_ci_id_and_cd_id_is_a_channel(monkeypatch):
    cd = SimpleNamespace(board="BD-A", ci_id="CI-A-001")
    monkeypatch.setattr("main_mcp.config.load_ids", lambda: ({"CI-A-001": None, "CI-B-001": None}, {"CD-A-001": cd}, {}))
    monkeypatch.setattr("pipeline_runner.result_folders.board_of_build", lambda ci_id: f"BD-{ci_id[3]}")

    def phases(resource, progress=""):
        builds, deploys = channels_of_work([Claim(resource, "c", 1, None, "x", "BD-A", "2026-01-15T10:00:00+00:00", "", progress=progress)])
        return [(one.id, one.phase, one.device) for one in (*builds, *deploys)]

    assert phases("pipeline/PL-A in /p", "run-001, build.CI-A-001.build") == [("CI-A-001", "busy", "BD-A"), ("CI-B-001", "idle", "BD-B"), ("CD-A-001", "idle", "BD-A")]
    assert [phase for _, phase, _ in phases("CI/CI-B-001 in /p")] == ["idle", "busy", "idle"]
    assert [phase for _, phase, _ in phases("pipeline/PL-A in /p", "run-001, deploy.CD-A-001.flash")] == ["idle", "idle", "busy"]


@pytest.mark.parametrize(("phases", "busy"), [(["busy", "idle"], False), (["busy", "busy"], True), (["busy", "missing"], True), (["missing"], False), ([], False)])
def test_busy_means_that_every_channel_is_in_use(phases, busy):
    assert all_in_use([Channel(f"CI-A-00{number}", "CI", "", "Build", "BD-A", "", phase) for number, phase in enumerate(phases)]) is busy


@pytest.mark.parametrize(("phases", "in_use", "status"), [
    (["idle", "idle"], False, "idle"), (["busy", "idle"], True, "used"), (["busy", "busy"], True, "busy"), (["idle", "missing"], False, "idle"), (["missing", "missing"], False, "error"), ([], False, "idle"),
])  # fmt: skip
def test_the_main_mcp_has_the_same_status_from_all_channels(phases, in_use, status):
    """With "used", other jobs still run in parallel."""
    found, reason = status_of_main([Channel(f"IF-TA-UART-{number}", "UART", "HIL", "Target Board", "BD-A", "", phase) for number, phase in enumerate(phases)], in_use)
    assert found == status and bool(reason) == (status == "error")
