"""An ESP32 without a debug probe: flash and reset through its serial port, with an imitated esptool."""

import json
import os
import sys
import tty
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import config
from sub_mcp.boards import devices
from sub_mcp.debug import esptool

FAKE = """#!{python}
import pathlib, sys
folder = pathlib.Path("{folder}")
with (folder / "esptool.log").open("a") as log:
    log.write(" ".join(sys.argv[1:]) + "\\n")
if (folder / "answer").exists():
    print("Connecting...\\n" + (folder / "answer").read_text())
    sys.exit(2)
"""


@pytest.fixture
def board(tmp_path, monkeypatch):
    """A firmware for an ESP32-S3, an imitated esptool, and a serial port."""
    program = tmp_path / "esptool"
    program.write_text(FAKE.format(python=sys.executable, folder=tmp_path))
    program.chmod(0o755)
    monkeypatch.setattr(esptool, "find_tool", lambda name: str(tmp_path / name))
    (tmp_path / "app.elf").write_bytes(b"\x7fELF" + bytes(14) + (94).to_bytes(2, "little") + bytes(40))
    (tmp_path / "app.bin").write_bytes(b"app")
    settings = {"flash_settings": {"flash_size": "8MB"}, "flash_files": {"0x10000": "app.bin"}, "extra_esptool_args": {"chip": "esp32s3"}}
    (tmp_path / "flasher_args.json").write_text(json.dumps(settings))
    master, slave = os.openpty()
    tty.setraw(slave)
    yield SimpleNamespace(folder=tmp_path, port=os.ttyname(slave), firmware=tmp_path / "app.elf", log=lambda: (tmp_path / "esptool.log").read_text().splitlines())
    os.close(master)
    os.close(slave)


def test_flash_and_compare(board):
    esptool.flash(board.port, "esp32s3", board.firmware)
    assert esptool.other_firmware(board.port, "esp32s3", board.firmware) == ""
    written, compared = board.log()
    assert written == f"--chip esp32s3 --port {board.port} --baud 460800 --after no-reset write-flash 0x10000 {board.folder}/app.bin"
    assert compared.endswith(f"verify-flash 0x10000 {board.folder}/app.bin")


def test_an_error_is_tried_again_slowly(board):
    (board.folder / "answer").write_text("A fatal error occurred: No serial data received.")
    with pytest.raises(ToolError, match="No serial data received"):
        esptool.flash(board.port, "esp32s3", board.firmware)
    assert ["--baud 460800" in line for line in board.log()] == [True, False]
    assert "another firmware" in esptool.other_firmware(board.port, "esp32s3", board.firmware)


def test_a_build_for_another_chip_is_not_written(board):
    with pytest.raises(ToolError, match="for the chip esp32s3, not for esp32"):
        esptool.flash(board.port, "esp32", board.firmware)
    assert not (board.folder / "esptool.log").exists()


@pytest.mark.parametrize("answer", ["", "A fatal error occurred: Wrong boot mode"])
def test_the_board_starts_after_the_port_is_open_again(board, tmp_path, monkeypatch, answer):
    """Otherwise the first lines of the firmware would be lost. Also after an error the board must run again."""
    lines = []

    def open_port(path, baudrate):
        lines.append("open")
        return SimpleNamespace(closed=False, position=0, text=lambda since: "", clear=lambda: lines.append("clear"),
                               close=lambda: lines.append("close"), hold_reset=lambda hold: lines.append(f"reset {hold}"))  # fmt: skip

    (tmp_path / "target_boards.toml").write_text(f'[devices.board-e]\nserial = "{board.port}"\nesptool = "esp32s3"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    monkeypatch.setattr(devices, "open_serial", open_port)
    monkeypatch.setattr(devices, "ports", {})
    monkeypatch.setattr(esptool, "_run", lambda *arguments: lines.append("esptool") or answer)
    held = []

    class Locks:
        def holding(self, name):  # as the real one, it cannot be taken twice
            from contextlib import contextmanager

            @contextmanager
            def once():
                assert not held, "The lock is taken twice, which would wait forever."
                held.append(name)
                try:
                    yield
                finally:
                    held.clear()

            return once()

    monkeypatch.setattr(devices, "locks", Locks())
    devices._connect("board-e")
    if answer:
        with pytest.raises(ToolError, match="Wrong boot mode"):
            devices._flash("board-e", str(board.firmware))
    else:
        devices._flash("board-e", str(board.firmware))
    assert lines == ["open", "close", "esptool", "open", "reset True", "clear", "reset False"]
    del lines[:]
    devices._reset("board-e")
    assert lines == ["reset True", "clear", "reset False"]


@pytest.mark.parametrize(
    "entry, reason",
    [
        ('esptool = "esp32s3"', "needs serial"),
        ('serial = "/dev/ttyUSB0"\nesptool = "stm32"', "must be the chip: esp32, esp32s2, esp32s3"),
        ('serial = "/dev/ttyUSB0"\nesptool = "esp32"\nopenocd = "a.cfg"', "no target or openocd"),
    ],
)
def test_settings(tmp_path, monkeypatch, entry, reason):
    (tmp_path / "target_boards.toml").write_text(f"[devices.board-e]\n{entry}\n")
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    with pytest.raises(ToolError, match=reason):
        config.load_config()


def test_the_method_and_the_chip_must_fit_the_board(monkeypatch):
    entry = SimpleNamespace(target=None, openocd=None, esptool="esp32s3")
    monkeypatch.setattr(config, "load_config", lambda: SimpleNamespace(devices={"board-e": entry}))
    cd = lambda **flash: SimpleNamespace(cd_id="CD-A-001", board="board-e", flash=config.FlashSettings(**flash))  # noqa: E731
    config.check_flash(cd(method="esptool", chip="esp32s3"))
    with pytest.raises(ToolError, match="but board-e has esptool"):
        config.check_flash(cd(method="openocd"))
    with pytest.raises(ToolError, match="but board-e is esp32s3"):
        config.check_flash(cd(method="esptool", chip="esp32"))
