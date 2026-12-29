"""The project that is built and flashed is a shared resource like a board, for agents, commands, and issues alike."""

import asyncio
import json
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_id, load_pipelines
from main_mcp.locks import DeviceBusy, LockManager, hardware_of, main_client, unregistered_user
from main_mcp.main_mcp import ENDS, STATE, STOPS, Registry, shared
from main_mcp.mcp_status import read_mcp_status
from main_mcp.config import PipelineConfig, load_config
from main_mcp import channels
from main_mcp.channels import count_channels, all_channels, describe_capacity
from pipeline_runner import pipeline as pipeline_module
from sub_mcp.boards.devices import channels_of, check_project, locks, lock_name, pipeline_runs, project_name, projects_of, work_of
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
    assert work_of(found["job"]) == ["CI-APP-001", "CD-APP-001"] and not any(one.startswith(("CI-", "CD-")) for one in channels_of(found["job"]))


def test_ci_of_the_same_source_runs_once(project, tmp_path):
    """The source is reserved, not a channel: the same CI_ID never runs twice at the same time, also not inside of a pipeline."""
    first = start("first")
    until(project / "build-runs")
    again = start("CI-APP-001")
    text = again.communicate(timeout=30)[0]
    assert again.returncode != 0 and "The project project is" in text, text
    for name in ("build-go", "test-go"):
        (project / name).touch()
    assert first.wait(30) == 0


def test_a_second_command_does_not_build_in_the_same_project(project, tmp_path):
    first = start("first")
    until(project / "build-runs")
    for name, reason in (("first", "pipeline/first"), ("second", "The project project is")):  # the same one again, and another one
        again = start(name)
        text = again.communicate(timeout=30)[0]
        assert again.returncode != 0 and reason in text and "locked by pipeline for" in text, text
    assert start("only-tests").wait(30) == 0  # it neither builds nor flashes
    [status] = [entry for entry in read_mcp_status() if entry.name == "Project project"]
    assert status.status == "busy" and status.used_by[0].startswith("pipeline: first")

    waiting = start("second", "--wait", "60")
    (project / "build-go").touch()
    until(project / "test-runs")  # its tests use what it has built here
    assert waiting.poll() is None
    (project / "test-go").touch()
    assert first.wait(30) == 0 and waiting.wait(30) == 0
    assert [entry.status for entry in read_mcp_status() if entry.name == "Project project"] == ["idle"]


def test_the_same_id_never_runs_twice(project, tmp_path):
    """Also when the agent has reserved the source itself, so that all its runs may build there."""
    write_job(tmp_path, "step build --ci CI-APP-001\nstep unit true\n")
    actions, job, alone = pipeline_runs._actions, load_pipelines()[0]["job"], load_id("CI-APP-001")
    locks.acquire(project_name(project), "claude", "work", 60)
    try:
        release = actions.reserve(job)
        with pytest.raises(DeviceBusy, match="CI-APP-001 is"):
            actions.reserve(alone)
        actions.leave_projects(job)  # its build is kept: only tests follow
        actions.reserve(alone)()
        release()
        actions.reserve(job)()
    finally:
        locks.release(project_name(project))


def test_two_ci_ids_of_one_source_run_at_the_same_time(project, tmp_path):
    """Each one has its own build folder. The whole project is only free when none of them is in use, and the other way round."""
    for name in ("A", "B"):
        with (tmp_path / "pipelines/ci_cd_ids.toml").open("a") as file:
            file.write(f"""\n[CI-{name}-001]\nsteps = ["build sh -c 'mkdir -p out-{name}; touch run-{name}; until [ -e go ]; do sleep 0.05; done; touch out-{name}/app'"]\n"""
                       f'keep = ["out-{name}/app"]\nbuild_folder = "out-{name}"\n')  # fmt: skip
    first, second = start("CI-A-001"), start("CI-B-001")
    until(project / "run-A")
    until(project / "run-B")  # both wait for the same file now
    for name, reason in (("CI-A-001", "CI-A-001"), ("CI-APP-001", "The project project"), ("second", "The project project")):  # the same ID, and two that need the whole source
        again = start(name)
        text = again.communicate(timeout=30)[0]
        assert again.returncode != 0 and reason in text and "locked by" in text, text
    (project / "go").touch()
    assert first.wait(30) == 0 and second.wait(30) == 0
    locks.acquire(project_name(project), "claude", "work", 60)
    try:
        again = start("CI-A-001")
        assert "The project project" in again.communicate(timeout=30)[0] and again.returncode != 0
        check_project(project)  # its own reservation
    finally:
        locks.release(project_name(project))


def test_an_agent_comes_before_builds_of_a_command(project, tmp_path):
    """It needs the whole source, so the command that uses one build folder of it ends."""
    with (tmp_path / "pipelines/ci_cd_ids.toml").open("a") as file:
        file.write("""\n[CI-A-001]\nsteps = ["build sh -c 'mkdir -p out; touch run-A; sleep 60'"]\nkeep = ["out/app"]\nbuild_folder = "out"\n""")
    first = start("CI-A-001")
    until(project / "run-A")
    locks.acquire(project_name(project), "claude", "work", 60)
    try:
        assert first.wait(30) != 0
    finally:
        locks.release(project_name(project))


def test_a_project_has_all_its_build_folders():
    """Also one that the settings do not name any more. Two folders, and boards with similar names, have nothing in common."""
    assert shared({"project/p"}, {"project/p#out-a"}) and shared({"project/p#out-a"}, {"project/p"}) and shared({"project/p#a"}, {"project/p#a"})
    assert not shared({"project/p#a"}, {"project/p#b"}) and not shared({"project/p"}, {"project/p2#a"}) and not shared({"BD-A"}, {"BD-A2"})


def test_the_same_cd_id_never_runs_twice(project, tmp_path):
    for name in ("one", "two"):
        pipeline(tmp_path, name, "step flash --cd CD-APP-001\nstep unit true\n", 'device = "sim-1"\n')
    actions, found = pipeline_runs._actions, load_pipelines()[0]
    release = actions.reserve(found["one"])
    with pytest.raises(DeviceBusy, match="CD-APP-001 is"):
        actions.reserve(found["two"])
    release()
    actions.reserve(found["two"])()


def test_an_issue_knows_what_its_run_waits_for(project, monkeypatch):
    """Only the script of this pipeline knows that it builds here, so the run waits after it has begun."""
    from pipeline_runner import issues

    config = load_pipelines()[0]["only-tests"]
    command = [sys.executable, "-m", "main_mcp.main_mcp", "use", "project", "sh", "-c", "touch build-runs; until [ -e build-go ]; do sleep 0.05; done"]
    used = subprocess.Popen(command, cwd=project)
    until(project / "build-runs")
    release = pipeline_runs._actions.reserve(config)
    assert issues.waits_for(config) == set()
    stop, name = threading.Event(), project_name(project)
    waiting = threading.Thread(target=pipeline_runs._actions.hold_project, args=(config, project, stop))
    waiting.start()
    end = time.monotonic() + 20
    while issues.waits_for(config) != {name}:
        assert time.monotonic() < end
        time.sleep(0.05)
    (project / "build-go").touch()
    waiting.join(20)
    assert used.wait(20) == 0 and issues.waits_for(config) == set()
    release()


def test_ftrace_belongs_to_one_job(project):
    """The kernel has one buffer for it: a second recording at the same time is empty, and looks like a good one."""
    good, order, stop = load_pipelines()[0], [], threading.Event()
    actions, first, second = pipeline_runs._actions, good["first"], good["only-tests"]
    releases = [actions.reserve(first), actions.reserve(second)]

    def record():
        with actions.tool(second, "ftrace", stop):
            order.append("second")

    with actions.tool(first, "ftrace", stop):
        other = threading.Thread(target=record)
        other.start()
        time.sleep(1.2)
        assert not order and any(claim.resource == "tool/ftrace" for claim in main_client().status())
        order.append("first")
    other.join(20)
    assert order == ["first", "second"] and not any(claim.resource == "tool/ftrace" for claim in main_client().status())
    for release in releases:
        release()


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


def test_delegated_work_waits_for_the_project(project, connect, tmp_path):
    with (tmp_path / "target_boards.toml").open("a") as config:
        config.write('\n[local_llm]\nmodel = "small:1b"\n')  # nothing fails, so it is not asked

    async def run():
        async with connect("codex") as codex, connect("claude-code") as claude:
            assert not (await codex.call_tool("lock_device", {"device": "project", "purpose": "change it"})).is_error
            job = json.loads((await claude.call_tool("delegate_work", {"pipeline": "second"})).content[0].text)["run_id"]
            waiting = await claude.call_tool("get_delegated_work", {"run_id": job, "wait_seconds": 3})
            assert not waiting.is_error, waiting.content[0].text
            work = json.loads(waiting.content[0].text)
            assert not work["finished"] and "Waiting: The project project is locked by codex" in work["record"]["results"][-1]["text"]
            assert not (await codex.call_tool("unlock_device", {"device": "project"})).is_error
            work = json.loads((await claude.call_tool("get_delegated_work", {"run_id": job, "wait_seconds": 20})).content[0].text)
            assert work["finished"] and work["result"]["passed"]

    asyncio.run(run())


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

    with (tmp_path / "target_boards.toml").open("a") as file:
        file.write(f'\n[devices.board-usb]\nserial = "{port}"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    assert unregistered_user("board-usb") == "openocd (process 101)" and unregistered_user("board-a") == ""
    with pytest.raises(DeviceBusy, match="which the Main MCP does not know"):
        LockManager(lambda _: None).acquire("board-usb", "claude", "test", 60)
    assert not main_client().status()  # nothing stays reserved
    [status] = [entry for entry in read_mcp_status() if entry.name == "Target Board MCP board-usb"]
    assert status.status == "busy" and "started without the Main MCP" in status.used_by[0]


def test_two_names_of_the_same_usb_device_are_one(monkeypatch, tmp_path):
    """The Main MCP knows it from the USB, although the settings do not say it. Another USB device is free."""
    for place, number in (("1-3", "6001"), ("1-4", "6014")):
        (tmp_path / "usb" / place).mkdir(parents=True)
        for file, text in (("idVendor", "0403"), ("idProduct", number)):
            (tmp_path / "usb" / place / file).write_text(text)
    monkeypatch.setattr(usb, "SYSFS", tmp_path / "usb")
    monkeypatch.setattr(usb, "_ports", lambda device: [str(tmp_path / f"tty-{device.name}")])
    names = {"uart": "tty-1-3", "same": "tty-1-3", "other": "tty-1-4"}
    with (tmp_path / "target_boards.toml").open("a") as file:
        file.write(f'lock_dir = "{tmp_path}"\n' + "".join(f'\n[devices.{name}]\nserial = "{tmp_path / port}"\n' for name, port in names.items()))
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    first, second = object(), object()
    locks = LockManager(lambda _: None)
    locks.acquire("uart", "test", "CT-A-001", 60, first)
    locks.acquire("other", "test", "CT-B-001", 60, second)
    with pytest.raises(DeviceBusy, match="CT-A-001"):
        locks.acquire("same", "test", "CT-C-001", 60, second)
    [status] = [entry for entry in read_mcp_status() if entry.name == "Target Board MCP uart"]
    assert status.usb == ["1-3, 0403:6001, tty-1-3"]
    locks.release_job("uart", first)
    locks.release_job("other", second)


def test_every_channel_has_an_id(monkeypatch, tmp_path):
    """Two real UARTs, one virtual, and the JTAG of the board, which is a channel of its adapter and counted once."""
    for place, number in (("1-1", "6010"), ("1-3", "ea60"), ("1-2", "6014")):
        (tmp_path / "usb" / place).mkdir(parents=True)
        for file, text in (("idVendor", "0403"), ("idProduct", number), ("manufacturer", "Digilent" if place == "1-2" else "")):
            (tmp_path / "usb" / place / file).write_text(text)
    for channel in ("1-1/1-1:1.0", "1-2/1-2:1.0", "1-1/1-1:1.1/ttyUSB0", "1-3/1-3:1.0/ttyUSB2", "1-3/1-3:1.1/ttyUSB3"):
        (tmp_path / "usb" / channel).mkdir(parents=True)
    (tmp_path / "ttyUSB2").touch()
    monkeypatch.setattr(usb, "SYSFS", tmp_path / "usb")
    monkeypatch.setattr(usb, "_ports", lambda device: [str(tmp_path / "ttyUSB2")] if device.name == "1-3" else [])
    (tmp_path / "a.cfg").touch()
    settings = tmp_path / "interfaces.toml"
    settings.write_text(f"""lock_dir = "{tmp_path}"
[devices.BD-A]
serial = "{tmp_path / "ttyUSB2"}"
openocd = "{tmp_path}/a.cfg"
equipments = ["ft2232"]
[devices.BD-Gone]
serial = "{tmp_path / "gone"}"
[devices.BD-Sim_1]
target = "qemu-mps2-an385"
""")
    (tmp_path / "test_equipments.ftdi.toml").write_text('[equipment.ft2232]\nusb_id = "0403:6010"\nchannels = { A = ["jtag"], B = ["uart"] }\n')
    (tmp_path / "test_equipments.digilent.toml").write_text('[equipment.ad2]\ndigilent = "auto"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    job, locks = object(), LockManager(lambda _: None)
    locks.acquire("BD-A", "test", "CT-A-001", 60, job)
    found = {one.name(): one for entry in read_mcp_status() for one in entry.channels}
    locks.release_job("BD-A", job)
    assert describe_capacity(load_config().devices["ft2232"], list(found.values())) == "2 in all, 0 free: A IF-TA-JTAG-A, B IF-EQ-UART-ft2232-B"
    assert {name: (one.mode, one.phase, one.owner) for name, one in found.items()} == {
        "IF-TA-UART-A": ("HIL", "busy", "Target Board"), "IF-TA-JTAG-A": ("HIL", "busy", "Target Board"), "IF-TA-UART-Gone": ("HIL", "missing", "Target Board"),
        "IF-MO-UART-Sim_1": ("MOCK", "idle", "Target Board"), "IF-EQ-UART-ft2232-B": ("HIL", "busy", "Equipment"), "IF-EQ-USB-ad2": ("HIL", "idle", "Equipment"),
    }  # fmt: skip
    assert found["IF-TA-UART-A"].place == "USB 1-3:1.0, 0403:ea60, ttyUSB2" and found["IF-TA-JTAG-A"].place == "USB 1-1:1.0, 0403:6010" and "CT-A-001" in found["IF-TA-UART-A"].used_by[0]
    assert found["IF-EQ-UART-ft2232-B"].place == "USB 1-1:1.1, 0403:6010, ttyUSB0"
    assert not any("ttyUSB3" in one.place for one in all_channels(load_config().devices))  # it is not in the settings, so it is no channel
    config = PipelineConfig("PL-A", tmp_path, "BD-A", None, [], [], [], [])
    assert channels_of(config) == ["IF-TA-JTAG-A-0403:6010-A", "IF-TA-UART-A-0403:ea60-A"]
    mock = PipelineConfig("test", tmp_path, None, None, [], [], [], [], kind="test", variables={"TEST_ID": "CT-UART-*", "FIXTURE_MODE": "mock"})
    assert channels_of(mock) == ["IF-MO-UART-CT-UART"]
    assert lock_name("IF-TA-JTAG-A") == lock_name("IF-TA-UART-A-0403:ea60-A") == "BD-A" and lock_name("IF-EQ-UART-ft2232-B") == "ft2232"
    assert {"ft2232", "usb/1-3", "IF-TA-UART-A-0403:ea60-A", "IF-TA-JTAG-A-0403:6010-A"} <= set(hardware_of("BD-A"))
    assert "IF-TA-JTAG-A-0403:6010-A" in hardware_of("ft2232")  # a CT_ID names the debug probe, and gets the channels of the board behind it
    with pytest.raises(ToolError, match="There are: IF-TA-UART-A"):
        lock_name("IF-TA-UART-B")
    assert count_channels(list(found.values())) == "6 in all: 2 idle, 3 busy, 1 missing. UART 3 HIL (2 busy, 1 missing), 1 MOCK; JTAG 1 HIL (1 busy); USB 1 HIL"


def test_two_boards_with_the_same_uart(monkeypatch, tmp_path):
    """Both of them say which line to correct, and which port is free. An FTDI channel that is the UART of a board is counted once."""
    for channel in ("1-1/1-1:1.0", "1-1/1-1:1.1/ttyUSB0", "1-3/1-3:1.0/ttyUSB2"):
        (tmp_path / "usb" / channel).mkdir(parents=True)
    for place in ("1-1", "1-3"):
        (tmp_path / "usb" / place / "idVendor").write_text("0403")
        (tmp_path / "usb" / place / "idProduct").write_text("6010" if place == "1-1" else "6001")
    (tmp_path / "ttyUSB0").touch()
    monkeypatch.setattr(usb, "SYSFS", tmp_path / "usb")
    settings = tmp_path / "same.toml"
    board = f'serial = "{tmp_path / "ttyUSB0"}"\nequipments = ["ft2232"]\n'
    settings.write_text(f'lock_dir = "{tmp_path}"\n[devices.BD-A]\n{board}[devices.BD-B]\n{board}')
    (tmp_path / "test_equipments.ftdi.toml").write_text('[equipment.ft2232]\nusb_id = "0403:6010"\nchannels = { B = ["uart"] }\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    errors = {entry.name: entry.error for entry in read_mcp_status()}
    assert "The same UART as BD-B" in errors["Target Board MCP BD-A"] and "The same UART as BD-A" in errors["Target Board MCP BD-B"]
    assert f"[target.BD-A] or [target.BD-B] in {settings}" in errors["Target Board MCP BD-A"] and errors["Target Board MCP BD-A"].endswith("Not used by a board: /dev/ttyUSB2")
    assert [one.id for one in all_channels(load_config().devices)] == ["IF-TA-UART-A-0403:6010-B", "IF-TA-UART-B-0403:6010-B"]


def test_a_board_in_the_network_has_the_name_of_ifconfig(monkeypatch, tmp_path):
    settings = tmp_path / "network.toml"
    settings.write_text(f'lock_dir = "{tmp_path}"\n[devices.BD-N]\nssh = "root@127.0.0.1"\n[devices.BD-Name]\nssh = "root@board.invalid"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    monkeypatch.setattr(channels, "_address", lambda ssh: ssh.partition("@")[2])
    monkeypatch.setattr(usb, "SYSFS", tmp_path / "usb")  # not the ports of this computer
    first, second = all_channels(load_config().devices)
    port = first.place.removeprefix("network ")
    assert port in ("lo", "loopback0")  # the second one is that of WSL
    assert (first.id, first.name()) == (f"IF-TA-MAC-N-{port}", "IF-TA-MAC-N")
    assert (second.id, second.phase) == ("IF-TA-MAC-Name", "idle")  # a name is not looked up


def cli_status():
    return next(entry for entry in read_mcp_status() if entry.name == "CLI MCP")


def test_a_command_stops_for_an_agent_and_goes_on_afterwards(project):
    command = start("first", "--wait", "60")
    until(project / "build-runs")
    assert cli_status().status == "used" and "pipeline/first" in cli_status().used_by[0]
    agent = LockManager(lambda _: None)
    begin = time.monotonic()
    agent.acquire(project_name(project), "claude", "change it", 60)
    assert time.monotonic() - begin < 15
    until_waiting = time.monotonic() + 15
    while not cli_status().waiting:
        assert time.monotonic() < until_waiting
        time.sleep(0.1)
    (project / "build-runs").unlink()
    agent.release(project_name(project))
    until(project / "build-runs")  # the same run again, from its first step
    (project / "build-go").touch()
    (project / "test-go").touch()
    text = command.communicate(timeout=30)[0]
    assert command.returncode == 0 and "claude: change it needs a device or project of this command" in text, text
    assert "1 run" in text or "runs: 1" in text or "0 of 1" in text, text  # the stopped one does not count
    assert cli_status().status == "idle"


def test_a_command_without_wait_ends_for_an_agent(project):
    command = start("first", "--repeat", "3")
    until(project / "build-runs")
    agent = LockManager(lambda _: None)
    agent.acquire(project_name(project), "claude", "change it", 60)
    text = command.communicate(timeout=30)[0]
    assert command.returncode == 2 and "comes first. With --wait, it goes on afterwards" in text, text
    agent.release(project_name(project))


def test_a_flash_is_finished_before_a_command_stops(project, tmp_path):
    script = "step flash sh -c 'touch flash-runs; sleep 3; touch flash-done'\nstep unit sh -c 'touch tested; sleep 30'\n"
    pipeline(tmp_path, "flashing", script, 'device = "sim-1"\n')
    command = start("flashing")
    until(project / "flash-runs")
    agent = LockManager(lambda _: None)
    agent.acquire("sim-1", "claude", "debug", 60)
    assert (project / "flash-done").exists() and not (project / "tested").exists()
    assert command.wait(30) == 2
    agent.release("sim-1")


def test_agents_come_before_waiting_commands():
    def entry(resource, command=""):
        return {"resource": resource, "agent": "x", "purpose": "y", "since": "", "expires_at": "", "mcps": [], "equipments": [], "command": command}

    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / STATE).parent.mkdir(exist_ok=True)
        registry = Registry(Path(folder))
        for number, client in enumerate(("user", "command", "agent")):
            registry.hello(object(), client, 100000 + number, [])
        assert registry.claim("user", 100000, entry("b", ENDS))["ok"]
        early, late = {"place": "1", "since": 1}, {"place": "2", "since": 2}
        assert not registry.claim("command", 100001, entry("b", STOPS), early)["ok"]
        assert not registry.claim("agent", 100002, entry("b"), late)["ok"]
        assert registry.wanted("user")["who"] == ""  # nobody knows whether this program can be stopped
        registry.release("user", "b")
        assert not registry.claim("command", 100001, entry("b", STOPS), early)["ok"]  # it came first, but is a command
        assert registry.claim("agent", 100002, entry("b"), late)["ok"]
        registry.release("agent", "b")
        registry.leave("agent", "2")
        assert registry.claim("command", 100001, entry("b", STOPS), early)["ok"]
        assert not registry.claim("agent", 100002, entry("b"))["ok"]
        assert registry.wanted("command")["who"] == "x: y"
        registry.release("command", "b")
        assert registry.wanted("command")["who"] == ""


def test_a_stopped_test_cleans_up_first(tmp_path):
    code = "import time, pathlib\ntry:\n    pathlib.Path('runs').touch(); time.sleep(60)\nfinally:\n    time.sleep(0.5); pathlib.Path('clean').touch()"
    stop = threading.Event()
    threading.Thread(target=lambda: (until(tmp_path / "runs"), time.sleep(0.2), stop.set())).start()
    assert pipeline_module.run_command([sys.executable, "-c", code], tmp_path, 60, tmp_path / "log", stop, cleanup_seconds=10) == pipeline_module.STOPPED
    assert (tmp_path / "clean").exists()  # for example, the processor goes on


def test_a_stopped_script_is_no_failure(project, monkeypatch, tmp_path):
    original = pipeline_module.run_command

    def script_ends_first(*arguments, limited=True, **options):
        failure = original(*arguments, limited=limited, **options)
        return failure if limited else failure and "Exit code 1."  # it has seen that its step was stopped

    monkeypatch.setattr(pipeline_module, "run_command", script_ends_first)
    good, _ = load_pipelines()
    run_id = pipeline_runs.start(good["first"], pipeline_runs.result_folder(good["first"], tmp_path / "results"))
    until(project / "build-runs")
    report = pipeline_runs.stop(run_id)
    assert report.stopped and not any(step.status == "failed" for step in report.steps), report
