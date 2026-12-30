"""Single tests of mcp/pytest: the command lnxdev-cli run and the tools run_test, get_test_result, and stop_test."""

import asyncio
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

TESTS = Path(__file__).parents[1] / "pytest"
CASE = """
import os, time
def test_a():
    time.sleep(float(os.environ.get("WAIT", 0)))
    open("{count}", "a").write("x")
    assert len(open("{count}").read()) % 3
"""


@pytest.fixture
def settings(tmp_path, connect, monkeypatch):
    config = tmp_path / "target_boards.toml"
    config.write_text(f'result_dir = "{tmp_path}/result"\n{config.read_text()}\n[folders]\nmcp = "{tmp_path}/mcp"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))
    (tmp_path / "mcp").mkdir()
    return tmp_path / "mcp" / "pytest"


@pytest.fixture
def flaky(settings, tmp_path):
    """A test without the options of the real ones, of which every third run fails."""
    (settings / "test_cases").mkdir(parents=True)
    (settings / "conftest.py").write_text(
        'def pytest_addoption(parser):\n    parser.addoption("--test-id")\n    parser.addoption("--fixture-mode")\n'
    )
    (settings / "test_cases" / "test_a.py").write_text(CASE.format(count=tmp_path / "count"))


def command(*arguments):
    return subprocess.run([sys.executable, "-m", "sub_mcp.boards.board_test", *arguments], capture_output=True, text=True, timeout=90)


async def ok(client, tool, **arguments):
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content
    return result.structured_content


def test_command(settings, tmp_path):
    settings.symlink_to(TESTS)
    shown = command("list")
    assert "CT-UART-001               mock " in shown.stdout and "smoke                     group" in shown.stdout, shown.stderr
    done = command("run", "CT-UART-001", "--repeat", "2", "--json")
    result = json.loads(done.stdout)
    assert done.returncode == 0 and result["statistics"]["runs"] == 2 and result["board"] == "MOCK"
    assert result["folder"].endswith("-CT-UART-001")
    refused = command("run", "CT-USB-001", "--fixture-mode", "hil")
    assert refused.returncode == 2 and "CT-USB-001 has no hil mode yet" in refused.stderr
    refused = command("run", "CT-FTDI-001", "--fixture-mode", "hil")
    assert refused.returncode == 2 and "cannot run on NoBoard" in refused.stderr
    assert "is not a CT_ID or DV_ID" in command("run", "nothing").stderr


def test_tools_count_failures(settings, flaky, connect):
    async def scenario():
        async with connect("claude") as claude:
            started = await ok(claude, "run_test", test_id="CT-A-001", repeat=6)
            assert not started["finished"] and started["planned_runs"] == 6
            [job] = (await ok(claude, "get_job_status"))["result"]
            assert job["resource"].startswith("test/board-test in ")
            result = await ok(claude, "get_test_result", run_id=started["run_id"], wait_seconds=50)
            assert (result["finished"], result["runs"], result["failed_runs"]) == (True, 6, 2), result
            assert started["run_id"] == result["run_id"] == Path(result["folder"]).name  # the same ID for the tools and the results
            assert [job["run_id"] for job in (await ok(claude, "get_job_results"))["result"]] == [started["run_id"]]
            assert "2 of 6 runs failed" in result["statistics"] and "test.tests" in result["failures"]
            assert (await claude.call_tool("get_test_result", {"run_id": "2"})).is_error

    asyncio.run(scenario())


def test_stop(settings, flaky, connect, monkeypatch):
    monkeypatch.setenv("WAIT", "60")

    async def scenario():
        async with connect("claude") as claude:
            (settings / "test_cases" / "test_a.py").write_text("import time\ndef test_a():\n    time.sleep(60)\n")
            started = await ok(claude, "run_test", test_id="CT-A-001", repeat=6)
            again = await ok(claude, "run_test", test_id="CT-A-001")  # the same test waits for its turn
            assert "still running" in again["statistics"] and again["run_id"] != started["run_id"]
            again = await ok(claude, "stop_test", run_id=again["run_id"])
            assert again["finished"] and again["stopped"] == "Stopped before the first run."
            result = await ok(claude, "stop_test", run_id=started["run_id"])
            assert result["finished"] and result["runs"] == 0 and result["stopped"]
            assert (await ok(claude, "get_job_status"))["result"] == []

    asyncio.run(scenario())


def test_stop_while_a_waiting_run_starts(monkeypatch):
    from sub_mcp.boards import board_test

    job, stopped = board_test._Job.__new__(board_test._Job), []
    job._config = job._results = None
    job.run_id, job._waiting, job._end, job.thread = "reserved", "busy", threading.Event(), threading.current_thread()

    def when_free(start, *_):
        job.stop()  # it still waits, so there is no run to stop
        return start()

    monkeypatch.setattr(board_test, "when_free", when_free)
    monkeypatch.setattr(board_test, "resources_of", lambda _: ())
    monkeypatch.setattr(board_test, "pipeline_runs", SimpleNamespace(start=lambda *_: "started", request_stop=stopped.append))
    assert job._start_when_free() and stopped == ["started"]


def test_pause_between_runs(settings, flaky):
    begin = time.monotonic()
    done = command("run", "CT-A-001", "--repeat", "2", "--interval", "3", "--json")
    seconds = time.monotonic() - begin
    result = json.loads(done.stdout)
    assert result["statistics"]["runs"] == 2 and seconds >= 3, done.stderr
    report = Path(result["folder"], "report.json")
    summary = json.loads(report.read_text())
    assert summary["sec_run_interval"] == 3
    runs = [json.loads(Path(result["folder"], f"run-00{number}-report.json").read_text()) for number in (1, 2)]
    for entry in (summary, *runs):  # the total time of the job has the pause, that of a run has not
        length = datetime.fromisoformat(entry["ended"]) - datetime.fromisoformat(entry["started"])
        assert abs(length.total_seconds() - entry["total_seconds"]) <= 1 and entry["total_seconds"] > 0
    assert summary["started"] == runs[0]["started"] and summary["ended"] >= runs[1]["ended"]
    assert seconds >= summary["total_seconds"] >= sum(run["total_seconds"] for run in runs) + 2.9
    assert "| **Total time** | " in report.with_suffix(".md").read_text()
    assert "| Pause between runs | 3 s |" in report.with_suffix(".md").read_text()
    begin = time.monotonic()
    assert command("run", "CT-A-001", "--repeat", "1", "--interval", "60").returncode == 1  # the third run fails
    assert time.monotonic() - begin < 30  # no pause after the last run
    assert command("run", "CT-A-001", "--interval", "-1").returncode == 2


def test_stop_in_a_pause(settings, flaky, connect):
    async def scenario():
        async with connect("claude") as claude:
            started = await ok(claude, "run_test", test_id="CT-A-001", repeat=2, sec_run_interval=600)
            for _ in range(100):
                if (await ok(claude, "get_test_result", run_id=started["run_id"]))["runs"] == 1:
                    break
                await asyncio.sleep(0.2)
            result = await ok(claude, "stop_test", run_id=started["run_id"])
            assert result["finished"] and result["runs"] == 1 and "between two runs" in result["stopped"]

    asyncio.run(scenario())


def test_different_tests_run_at_the_same_time(settings, flaky, connect, tmp_path):
    """Also of two agents. Only the one whose instrument is in use waits, and it gets it as soon as it is free."""
    (settings / "tests.toml").write_text('needs_equipments = { "CT-H-*" = ["test_equipments.ft2232.toml"] }\n')
    (settings / "single_parts.py").write_text('PARTS = {"FTDI": {"field": "equipment", "hil": True}}\n')
    go = tmp_path / "go"
    (settings / "test_cases" / "test_a.py").write_text(
        f"import time\nimport pytest\nfrom pathlib import Path\nMARK = pytest.mark.ct(test_id='CT-H-001', equipment='FTDI', description='x')\ndef test_a():\n    while not Path({str(go)!r}).exists():\n        time.sleep(0.1)\n"
    )
    (tmp_path / "test_equipments.ft2232.toml").write_text('[equipment.instrument]\nftdi = { serial = "none" }\n')

    async def scenario():
        async with connect("claude") as claude, connect("codex") as codex:
            await ok(codex, "lock_device", device="instrument", purpose="look")
            runs = [
                (claude, await ok(claude, "run_test", test_id="CT-A-001")), (claude, await ok(claude, "run_test", test_id="CT-A-002")),
                (codex, await ok(codex, "run_test", test_id="CT-A-003")), (claude, await ok(claude, "run_test", test_id="CT-H-001", fixture_mode="hil")),
            ]  # fmt: skip
            listed = {test["test_id"]: test for test in (await ok(claude, "get_test_list"))["tests"]}
            assert all(not test["channels"] and not test["busy"] for test in listed.values() if test["modes"] == ["mock"])  # mock uses no channel
            assert len({run["run_id"] for _, run in runs}) == 4 and "locked by codex" in runs[3][1]["statistics"]
            jobs = [job["resource"].rpartition(", ")[2] for job in (await ok(claude, "get_job_status"))["result"] if job["resource"].startswith("test/")]
            assert sorted(jobs) == ["CT-A-001 mock", "CT-A-002 mock", "CT-A-003 mock"]
            go.touch()
            await ok(codex, "unlock_device", device="instrument")
            for client, run in runs:
                result = await ok(client, "get_test_result", run_id=run["run_id"], wait_seconds=30)
                assert result["finished"] and result["runs"] == 1 and result["run_id"] == run["run_id"], result

    asyncio.run(scenario())
