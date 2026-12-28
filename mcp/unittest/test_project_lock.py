"""The project that is built and flashed is a shared resource like a board, for agents, commands, and issues alike."""

import asyncio
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from main_mcp.config import load_pipelines
from main_mcp.locks import DeviceBusy, LockManager, main_client, unregistered_user
from main_mcp.mcp_status import read_mcp_status
from sub_mcp.boards.devices import project_name, projects_of
from sub_mcp.equipment import port_users, usb
from test_ci_cd_ids import server, write_job  # noqa: F401

WAIT = "sh -c 'touch {0}-runs; until [ -e {0}-go ]; do sleep 0.05; done'"


def start(name, *arguments):
    command = [sys.executable, "-m", "pipeline_runner.pipeline_cli", "run", name, *arguments]
    return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def until(path, seconds=20):
    end = time.monotonic() + seconds
    while not path.exists():
        assert time.monotonic() < end, path
        time.sleep(0.02)


def pipeline(folder, name, script, settings=""):
    path = folder / "pipelines" / name
    path.mkdir()
    (path / f"{name}.toml").write_text(settings)
    (path / f"{name}.sh").write_text(script)


@pytest.fixture
def project(server, tmp_path):  # noqa: F811
    pipeline(tmp_path, "first", f"step build {WAIT.format('build')}\nstep unit {WAIT.format('test')}\n")
    pipeline(tmp_path, "second", "step build true\nstep unit true\n")
    pipeline(tmp_path, "only-tests", "step unit true\nstep other true\n")
    return tmp_path / "project"


def test_which_runs_need_a_project(project, tmp_path):
    write_job(tmp_path, "step build --ci CI-APP-001\nstep flash --cd CD-APP-001\nstep unit true\n")
    pipeline(tmp_path, "flash", "# step build make\nstep flash\nstep unit true\n", 'device = "sim-1"\nfirmware = "app"\n')
    pipeline(tmp_path, "kept", "step flash --cd CD-APP-001\nstep unit true\n", 'device = "sim-1"\n')
    found, bad = load_pipelines()
    assert not bad
    name = project_name(project)
    assert {key: projects_of(found[key]) for key in ("first", "only-tests", "job", "flash", "kept")} == {
        "first": [name], "only-tests": [], "job": [name], "flash": [name], "kept": [],
    }  # fmt: skip


def test_a_second_command_does_not_build_in_the_same_project(project, tmp_path):
    first = start("first")
    until(project / "build-runs")
    for name, reason in (("first", "pipeline/first"), ("second", "The project project is")):  # the same one again, and another one
        again = start(name)
        text = again.communicate(timeout=30)[0]
        assert again.returncode != 0 and reason in text and "locked by pipeline for" in text, text
    assert start("only-tests").wait(30) == 0  # it neither builds nor flashes
    [status] = [entry for entry in read_mcp_status() if entry.name == "Project project"]
    assert status.status == "pipeline" and status.used_by[0].startswith("pipeline: first")

    waiting = start("second", "--wait", "60")
    with pytest.raises(DeviceBusy, match="locked by pipeline for 'first'"):  # an agent cannot change the source meanwhile
        LockManager(lambda _: None).acquire(project_name(project), "claude", "change it", 60)
    (project / "build-go").touch()
    until(project / "test-runs")  # its tests use what it has built here
    assert waiting.poll() is None
    (project / "test-go").touch()
    assert first.wait(30) == 0 and waiting.wait(30) == 0
    assert [entry.status for entry in read_mcp_status() if entry.name == "Project project"] == ["idle"]


def test_project_of_an_agent(project, connect, tmp_path):
    async def scenario():
        async with connect("codex") as codex:
            async def call(tool, **arguments):
                return await codex.call_tool(tool, arguments)

            assert not (await call("lock_device", device="project", purpose="change it")).is_error
            refused = await asyncio.to_thread(lambda: start("second").communicate(timeout=30)[0])
            assert "locked by codex for 'change it'" in refused
            own = await call("run_pipeline", pipeline="second", wait_seconds=20)  # its own runs are allowed
            assert not own.is_error and own.structured_content["passed"], own.content
            assert not (await call("unlock_device", device="project")).is_error

            assert not (await call("run_pipeline", pipeline="first")).is_error
            await asyncio.to_thread(until, project / "build-runs")
            refused = await call("lock_device", device="project", purpose="change it")
            assert refused.is_error and "still builds" in refused.content[0].text
            (project / "build-go").touch()
            (project / "test-go").touch()

    asyncio.run(scenario())


def test_a_kept_build_leaves_the_project_to_others(project, tmp_path):
    write_job(tmp_path, f"step build --ci CI-APP-001\nstep flash --cd CD-APP-001\nstep unit {WAIT.format('test')}\n")
    first = start("job")
    until(project / "test-runs")
    second = start("second")
    text = second.communicate(timeout=30)[0]
    (project / "test-go").touch()
    assert second.returncode == 0, text
    assert first.wait(30) == 0


def test_a_command_reserves_the_project(project):
    command = [sys.executable, "-m", "main_mcp.main_mcp", "use", "project", "sh", "-c", "touch build-runs; until [ -e build-go ]; do sleep 0.05; done"]
    used = subprocess.Popen(command, cwd=project)
    until(project / "build-runs")
    refused = start("second").communicate(timeout=30)[0]
    (project / "build-go").touch()
    assert used.wait(30) == 0 and "locked by terminal" in refused
    unknown = subprocess.run([*command[:4], "nothing", "true"], capture_output=True, text=True)
    assert unknown.returncode and "Unknown device or project" in unknown.stderr


def test_a_program_that_nobody_has_registered(connect, tmp_path, monkeypatch):
    port, proc, device = tmp_path / "ttyUSB0", tmp_path / "proc", tmp_path / "usb" / "1-1"
    port.touch()
    (device / "1-1:1.0" / "ttyUSB0").mkdir(parents=True)
    for name, text in {"idVendor": "0403", "idProduct": "6010", "busnum": "1", "devnum": "5"}.items():
        (device / name).write_text(text)

    def process(pid, parent, opened=None):
        (proc / str(pid) / "fd").mkdir(parents=True)
        (proc / str(pid) / "status").write_text(f"Name:\tx\nPPid:\t{parent}\n")
        (proc / str(pid) / "comm").write_text("openocd\n")
        if opened:
            (proc / str(pid) / "fd" / "3").symlink_to(opened)

    process(100, 1)
    process(101, 100, port)
    monkeypatch.setattr(port_users, "PROC", proc)
    monkeypatch.setattr(usb, "SYSFS", tmp_path / "usb")
    monkeypatch.setattr(usb, "_ports", lambda _: [str(port)])
    entry = SimpleNamespace(serial=str(port), scpi=None, digilent=None, usb_id=None, serial_number=None)
    assert port_users.unregistered_user([entry], {7}) == "openocd (process 101)"
    assert port_users.unregistered_user([entry], {100}) == ""  # a job of the Main MCP has started it
    (proc / "101" / "fd" / "3").unlink()
    assert port_users.unregistered_user([entry], {7}) == ""
    (proc / "101" / "fd" / "4").symlink_to("/dev/bus/usb/001/005")  # OpenOCD does not open the serial port
    assert port_users.unregistered_user([entry], {7}) == "openocd (process 101)"

    with (tmp_path / "devices.toml").open("a") as file:
        file.write(f'\n[devices.board-usb]\nserial = "{port}"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "devices.toml"))
    assert unregistered_user("board-usb") == "openocd (process 101)" and unregistered_user("board-a") == ""
    with pytest.raises(DeviceBusy, match="which the Main MCP does not know"):
        LockManager(lambda _: None).acquire("board-usb", "claude", "test", 60)
    assert not main_client().status()  # nothing stays reserved
    [status] = [entry for entry in read_mcp_status() if entry.name == "Target Board MCP board-usb"]
    assert status.status == "busy" and "started without the Main MCP" in status.used_by[0]
