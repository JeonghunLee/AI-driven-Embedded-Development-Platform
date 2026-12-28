"""lnxdev-cli debug connects the GDB of VS Code with a board."""

import json
import re
import sys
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
    command = server.debug_command("BD-Sim-1", board(target=server.ARM), tmp_path / "hello.elf")
    assert command[-3:] == ["-gdb", "stdio", "-S"] and str(tmp_path / "hello.elf") in command
    assert f"file,id=uart,path={tmp_path}/mcp/sub_mcp/boards/BD-Sim-1/uart.txt" in command and (tmp_path / "mcp/sub_mcp/boards/BD-Sim-1").is_dir()
    with pytest.raises(ToolError, match="ELF"):
        server.debug_command("BD-Sim-1", board(target=server.ARM), None)
    with pytest.raises(ToolError, match="cannot be debugged"):
        server.debug_command("BD-Sim-ESP32", board(target="qemu-esp32"), tmp_path / "hello.elf")


def test_nothing_is_printed_for_gdb(monkeypatch, capsys):
    """stdout carries the protocol of GDB."""
    monkeypatch.setattr(server, "load_config", lambda: type("Config", (), {"devices": {}}))
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli", "debug", "BD-X"])
    assert cli.main() == 1
    output = capsys.readouterr()
    assert not output.out and "Unknown board 'BD-X'" in output.err


def test_the_menu_fits_to_the_server():
    read = lambda name: json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "scripts" / name).read_text(encoding="utf-8")))  # noqa: E731
    entries, tasks = read("server_launch.json")["configurations"], {task["label"] for task in read("server_tasks.json")["tasks"]}
    assert {entry["type"] for entry in entries} == {"debugpy", "cppdbg"}
    assert {entry["preLaunchTask"] for entry in entries if "preLaunchTask" in entry} <= tasks
    for entry in entries:
        if entry["type"] == "cppdbg":
            assert entry["miDebuggerServerAddress"].startswith("| ${userHome}/.local/bin/lnxdev-cli debug BD-")
            assert (ROOT / entry["cwd"].removeprefix("${workspaceFolder}/")).is_dir()
    page = (ROOT / "docs/vscode-debug.md").read_text(encoding="utf-8")
    assert all(f"`{entry['name']}`" in page for entry in entries)
    assert all(f"`{name}`" in page for name in read("server_extensions.json")["recommendations"])
