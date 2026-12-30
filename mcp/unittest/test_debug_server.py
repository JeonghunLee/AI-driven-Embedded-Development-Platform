"""lnxdev-cli debug connects the GDB of VS Code with a board."""

import json
import re
import signal
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry
from sub_mcp.cli import cli
from sub_mcp.debug import server

ROOT = Path(__file__).parents[2]


def board(**values):
    return DeviceEntry("Board", values.pop("target", None), None, 0, None, **values)


def test_a_real_board_answers_through_openocd(monkeypatch, tmp_path):
    (tmp_path / "BD-A.cfg").write_text("source [find target/stm32f4x.cfg]\n")
    monkeypatch.setattr("sub_mcp.debug.openocd.which", lambda name: f"/usr/bin/{name}")
    command = server.debug_command("BD-A", board(openocd=str(tmp_path / "BD-A.cfg")), None)
    assert "gdb_port pipe" in command and "telnet_port disabled" in command and "set ESP_RTOS none" not in command
    assert command[-1].endswith("gdb-detach {resume}") and "gdb-end" not in " ".join(command)
    monkeypatch.setattr(server, "needs_own_openocd", lambda _: True)
    command = server.debug_command("BD-A", board(openocd=str(tmp_path / "BD-A.cfg")), None)
    assert command.index("set ESP_RTOS none") < command.index("--file")  # too late after the configuration


def test_a_virtual_board_waits_for_gdb(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "find_qemu", lambda _: "qemu")
    monkeypatch.setattr(server, "read_firmware", lambda path, target: b"")
    monkeypatch.setattr(server, "load_tools_dir", lambda: tmp_path / "mcp/tools")
    command = server.debug_command("BD-Sim_1", board(target=server.ARM), tmp_path / "hello.elf")
    assert command[-3:] == ["-gdb", "stdio", "-S"] and str(tmp_path / "hello.elf") in command
    assert f"file,id=uart,path={tmp_path}/mcp/sub_mcp/boards/BD-Sim_1/uart.txt" in command and (tmp_path / "mcp/sub_mcp/boards/BD-Sim_1").is_dir()
    with pytest.raises(ToolError, match="ELF"):
        server.debug_command("BD-Sim_1", board(target=server.ARM), None)
    with pytest.raises(ToolError, match="cannot be debugged"):
        server.debug_command("BD-Sim_Linux", board(target="qemu-arm64-linux"), tmp_path / "vmlinuz")
    monkeypatch.setattr(server, "flash_image", lambda _: b"flash")
    command = server.debug_command("BD-Sim_ESP32", board(target=server.ESP32), tmp_path / "app.elf")
    flash = tmp_path / "mcp/sub_mcp/boards/BD-Sim_ESP32/debug-flash.bin"
    assert flash.read_bytes() == b"flash" and f"file={flash},if=mtd,format=raw" in command and "-kernel" not in command


def test_the_board_is_free_when_vscode_leaves_gdb_behind(monkeypatch):
    """Shift+F5 while the firmware runs: VS Code ends, but GDB waits for the firmware."""
    vscode = subprocess.Popen(["bash", "-c", "sleep 60 & echo $!; wait"], stdout=subprocess.PIPE, text=True)
    gdb, ended = int(vscode.stdout.readline()), []
    kill, this = server.os.kill, server.os.getpid()
    monkeypatch.setattr(server.os, "kill", lambda pid, sent: ended.append(sent) if pid == this else kill(pid, sent))
    watch = server.threading.Thread(target=server.end_with_vscode, args=(gdb, 0.01), daemon=True)
    try:
        watch.start()
        time.sleep(0.1)
        assert server.parent_of(gdb) == vscode.pid and not ended
        vscode.kill()
        vscode.wait()
        watch.join(5)
        assert ended == [signal.SIGTERM]
    finally:
        kill(gdb, signal.SIGKILL)
        vscode.stdout.close()


def test_nothing_is_printed_for_gdb(monkeypatch, capsys):
    """stdout carries the protocol of GDB."""
    monkeypatch.setattr(server, "load_config", lambda: type("Config", (), {"devices": {}}))
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli", "debug", "BD-X"])
    assert cli.main() == 1
    output = capsys.readouterr()
    assert not output.out and "Unknown board 'BD-X'" in output.err


def test_the_menu_fits_to_the_server():
    read = lambda name: json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "scripts" / name).read_text(encoding="utf-8")))  # noqa: E731
    entries = read("server_launch.json")["configurations"]
    tasks = {task["label"]: task for task in read("server_tasks.json")["tasks"]}
    builds = tomllib.loads((ROOT / "mcp/pipeline_runner/ci_cd_ids.toml").read_text(encoding="utf-8"))
    assert {entry["type"] for entry in entries} == {"debugpy", "cppdbg"}
    assert {entry["preLaunchTask"] for entry in entries if "preLaunchTask" in entry} <= tasks.keys()
    for entry in entries:
        if entry["type"] == "cppdbg":
            address = entry["miDebuggerServerAddress"]
            assert address.startswith("| env -u PYTHONHOME -u PYTHONPATH ${userHome}/.local/bin/lnxdev-cli debug BD-")  # the GDB of the ESP32 sets both
            assert (ROOT / entry["cwd"].removeprefix("${workspaceFolder}/")).is_dir()
            board_id = address.split(" debug ", 1)[1].split()[0]
            task_label = f"Build: {board_id}"
            assert entry["preLaunchTask"] == task_label
            args = tasks[task_label]["args"]
            if args[:1] == ["run"]:
                ci_id = args[1]
                assert "--no-publish" in args  # otherwise it asks, and F5 waits
                assert ci_id.startswith("CI-") and ci_id in builds
                build = builds[ci_id]
                directory = build["directory"].format(target_projects="target_projects", mcp="mcp")
                assert Path(directory) / build["firmware"] == Path(entry["program"].removeprefix("${workspaceFolder}/"))
    page = (ROOT / "docs/vs-code-debugging.md").read_text(encoding="utf-8")
    assert all(f"`{entry['name']}`" in page for entry in entries)
    assert all(f"`{name}`" in page for name in read("server_extensions.json")["recommendations"])
