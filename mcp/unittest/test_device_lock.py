"""Device locks between real server processes, one per agent connection."""

import asyncio
import os
import subprocess
import sys

import pytest
from mcp.server.mcpserver.exceptions import ToolError


def lock(client, device="board-a", **kwargs):
    return client.call_tool("lock_device", {"device": device, "purpose": "test", **kwargs})


def unlock(client, device="board-a"):
    return client.call_tool("unlock_device", {"device": device})


async def devices(client):
    result = await client.call_tool("get_devices", {})
    assert not result.is_error, result.content
    return {device["name"]: device for device in result.structured_content["result"]}


async def wait_until_free(client, device="board-a"):
    async with asyncio.timeout(10):
        while (await devices(client))[device]["locked"]:
            await asyncio.sleep(0.05)


def test_only_the_owner_can_unlock(connect):
    async def scenario():
        async with connect("codex") as codex, connect("claude") as claude:
            assert not (await devices(claude))["board-a"]["locked"]
            assert not (await lock(codex)).is_error

            denied = await lock(claude)
            assert denied.is_error
            assert "locked by codex for 'test'" in denied.content[0].text
            assert (await devices(claude))["board-a"]["holder"]["agent"] == "codex"
            assert not (await lock(claude, "board-b")).is_error

            assert (await unlock(claude)).is_error
            assert (await lock(claude)).is_error

            assert not (await unlock(codex)).is_error
            assert not (await lock(claude)).is_error

    asyncio.run(scenario())


def test_concurrent_requests_have_one_winner(connect):
    async def scenario():
        async with connect("a") as a, connect("b") as b, connect("c") as c, connect("d") as d:
            for _ in range(5):
                clients = [a, b, c, d]
                results = await asyncio.gather(*(lock(client) for client in clients))
                winners = [client for client, result in zip(clients, results) if not result.is_error]
                assert len(winners) == 1
                assert not (await unlock(winners[0])).is_error

    asyncio.run(scenario())


def test_lock_is_released_when_the_connection_closes(connect):
    async def scenario():
        async with connect("claude") as claude:
            async with connect("codex") as codex:
                assert not (await lock(codex)).is_error
                assert (await devices(claude))["board-a"]["locked"]
            await wait_until_free(claude)
            assert not (await lock(claude)).is_error

    asyncio.run(scenario())


def test_lock_expires_unless_extended(connect):
    async def scenario():
        async with connect("codex") as codex, connect("claude") as claude:
            await lock(codex, "board-a", timeout_seconds=1)
            await lock(codex, "board-b", timeout_seconds=1)
            assert not (await lock(codex, "board-b", timeout_seconds=60)).is_error

            await wait_until_free(claude, "board-a")
            await asyncio.sleep(0.5)
            assert (await devices(claude))["board-b"]["locked"]
            assert "may have expired" in (await unlock(codex, "board-a")).content[0].text

    asyncio.run(scenario())


def test_command_in_a_terminal(connect, tmp_path):
    use = [sys.executable, "-m", "main_mcp.main_mcp", "use"]
    environment = {**os.environ, "LNXDEV_MCP_CONFIG": str(tmp_path / "devices.toml")}

    async def scenario():
        async with connect("codex") as codex:
            assert not (await lock(codex)).is_error
            refused = subprocess.run([*use, "board-a", "true"], env=environment, capture_output=True, text=True)
            assert refused.returncode == 2 and "IN USE BY ANOTHER JOB" in refused.stderr
            assert "Used by  codex" in refused.stderr and "For      test" in refused.stderr and "Since    20" in refused.stderr
            assert not (await unlock(codex)).is_error

            # The command ends when its stdin closes; the echo shows that the device is reserved.
            command = [*use, "board-a", "--", "sh", "-c", "echo held; cat; exit 3"]
            with subprocess.Popen(command, env=environment, stdin=-1, stdout=-1) as terminal:
                assert terminal.stdout.readline() == b"held\n"
                assert "locked by terminal" in (await lock(codex)).content[0].text
            assert terminal.returncode == 3
            assert not (await lock(codex)).is_error

    asyncio.run(scenario())


def test_pins_that_a_board_drives(connect, tmp_path):
    (tmp_path / "pytest.test_equipments.ftdi.toml").write_text(
        '[equipment.ft2232]\nusb_id = "0403:6010"\nboard = "ESP-Prog"\n'
        '[equipment.ft2232.input_only_pins]\nADBUS2 = "TDO"\n'
    )

    async def scenario():
        async with connect("codex") as codex:
            devices = (await codex.call_tool("get_devices", {})).structured_content["result"]
            [found] = [device for device in devices if device["name"] == "ft2232"]
            assert (found["board"], found["input_only_pins"], found["uart"]) == ("ESP-Prog", {"ADBUS2": "TDO"}, False)

    asyncio.run(scenario())


def test_board_and_its_equipment_are_one_hardware(connect, tmp_path):
    (tmp_path / "pytest.test_equipments.ftdi.toml").write_text(
        '[equipment.ft2232]\nusb_id = "0403:ffff"\n[equipment.ft2232.input_only_pins]\nADBUS2 = "TDO"\n'
    )
    config = tmp_path / "devices.toml"
    for board in ("board-a", "board-b"):
        config.write_text(config.read_text().replace(f"[devices.{board}]\n", f'[devices.{board}]\nequipments = ["ft2232"]\n'))

    async def scenario():
        async with connect("codex") as codex, connect("claude") as claude:
            assert (await devices(codex))["board-a"]["input_only_pins"] == {"ft2232 ADBUS2": "TDO"}
            assert not (await lock(codex)).is_error
            for name in ("ft2232", "board-b"):
                denied = await lock(claude, name)
                assert denied.is_error and "same hardware as board-a, which is locked by codex" in denied.content[0].text
            assert (await devices(claude))["ft2232"]["holder"]["agent"] == "codex"
            assert not (await lock(codex, "ft2232")).is_error  # the same process may use both
            await unlock(codex)
            assert (await lock(claude)).is_error  # ft2232 is still in use
            await unlock(codex, "ft2232")
            assert not (await lock(claude)).is_error

    asyncio.run(scenario())


def test_rejects_unknown_devices_and_bad_timeouts(connect, tmp_path):
    async def scenario():
        async with connect("codex") as codex:
            assert "Unknown device" in (await lock(codex, "../board-a")).content[0].text
            assert (await lock(codex, timeout_seconds=0)).is_error
            (tmp_path / "devices.toml").unlink()
            result = await codex.call_tool("get_devices", {})
            assert "No configuration" in result.content[0].text

    asyncio.run(scenario())


def test_one_agent_for_each_project(connect, tmp_path):
    project = tmp_path / "project-main"
    (project / ".git").mkdir(parents=True)
    (project / "app").mkdir()
    with (tmp_path / "devices.toml").open("a") as file:
        file.write(f'\n[pipelines.app]\ndirectory = "{project}/app"\nbuild = {{ one = {{ command = ["true"] }}, two = {{ command = ["true"] }} }}\n')

    async def scenario():
        async with connect("codex") as codex, connect("claude") as claude:
            async def build(client):
                return await client.call_tool("build_project", {"pipeline": "app", "wait_seconds": 10})

            assert not (await build(claude)).is_error  # nobody has reserved it
            assert not (await lock(codex, "project-main")).is_error
            assert "locked by codex" in (await lock(claude, "project-main")).content[0].text
            for refused in (await build(claude), await claude.call_tool("run_pipeline", {"pipeline": "app"})):
                assert refused.is_error and "by codex for 'test'" in refused.content[0].text
            assert not (await build(codex)).is_error
            assert (await unlock(claude, "project-main")).is_error
            assert not (await unlock(codex, "project-main")).is_error
            assert not (await build(claude)).is_error

    asyncio.run(scenario())


def test_a_job_gets_its_lock_back(tmp_path, monkeypatch):
    """An agent locks the device of its own running job for a short time: the job must not lose it."""
    import time

    from main_mcp.locks import LockManager

    class Client:
        def claim(self, *_):
            return None

        def release(self, name):
            released.append(name)

    def agent_has(name):
        return locks._held[name].job is None

    released, job = [], object()
    monkeypatch.setattr("main_mcp.locks.main_client", Client)
    monkeypatch.setattr("main_mcp.locks.unregistered_user", lambda name: "")
    locks = LockManager(lambda name: None)
    for end in ("timeout", "unlock"):
        locks.acquire("board-a", "local LLM", "pipeline", 60, job)
        locks.acquire("board-a", "claude", "look at it", 1)
        locks.acquire("board-a", "claude", "look at it longer", 1)
        assert agent_has("board-a") and not locks.held_by_agent("board-a")  # another job must not use it with the agent
        if end == "unlock":
            locks.release("board-a")
        else:
            time.sleep(1.3)
        assert locks.held("board-a") and not agent_has("board-a") and not released
        with pytest.raises(ToolError, match="job of this connection"):
            locks.release("board-a")
        locks.release_job("board-a", job)
        assert released == ["board-a"] and not locks.held("board-a")
        released.clear()
    locks.acquire("board-a", "local LLM", "pipeline", 60, job)
    locks.acquire("board-a", "claude", "look at it", 60)
    locks.release_job("board-a", job)  # the job ends first: the agent keeps the board
    assert locks.held_by_agent("board-a") and not released
    locks.release("board-a")
    assert released == ["board-a"]
