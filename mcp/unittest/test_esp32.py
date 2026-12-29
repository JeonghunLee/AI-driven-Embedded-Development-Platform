"""ESP32: the image for QEMU, and which programs are used. The board itself is tested by the pipelines PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001 and PL-ESP32-CI-CD-CT-MULTI-Debug-001."""

import json
import struct
from pathlib import Path

import pytest

from main_mcp.config import ToolError
from sub_mcp.boards import qemu
from sub_mcp.debug import esp32, gdb, openocd


@pytest.fixture
def firmware(tmp_path):
    elf = tmp_path / "app.elf"
    elf.write_bytes(b"\x7fELF\x01\x01" + bytes(12) + (94).to_bytes(2, "little") + bytes(40))
    (tmp_path / "boot.bin").write_bytes(b"BOOT")
    (tmp_path / "app.bin").write_bytes(b"APP")
    files = {"flash_settings": {"flash_size": "2MB"}, "flash_files": {"0x1000": "boot.bin", "0x10000": "app.bin"}}
    (tmp_path / "flasher_args.json").write_text(json.dumps(files))
    return elf


def test_flash_image(firmware):
    image = esp32.flash_image(firmware)
    assert len(image) == 2 * 2**20 and image[:4] == b"\xff" * 4
    assert image[0x1000:0x1005] == b"BOOT\xff" and image[0x10000:0x10004] == b"APP\xff"


def test_firmware_that_is_not_complete(firmware):
    (firmware.parent / "app.bin").unlink()
    with pytest.raises(ToolError, match="Cannot read the firmware"):
        esp32.flash_image(firmware)
    (firmware.parent / "flasher_args.json").unlink()
    with pytest.raises(ToolError, match="idf.py build"):
        esp32.flash_image(firmware)
    firmware.write_bytes(firmware.read_bytes()[:18] + (40).to_bytes(2, "little") + bytes(40))
    with pytest.raises(ToolError, match="not a firmware for the ESP32"):
        esp32.flash_image(firmware)


def test_openocd_of_espressif_only_for_its_boards(tmp_path, monkeypatch):
    monkeypatch.setattr(openocd, "find_openocd", lambda: "openocd")
    monkeypatch.setattr(openocd, "find_tool", lambda name: name)
    other = tmp_path / "board-a.cfg"
    other.write_text("source [find target/stm32f4x.cfg]\n")
    board = Path(__file__).parents[1] / "configs" / "BD-ESP32.cfg"
    assert openocd.openocd_command(str(other))[0] == "openocd" and openocd.openocd_command(str(board))[0] == "openocd-esp32"


def elf_with(section: str, address: int) -> bytes:
    """A 32-bit ELF file with this section, and the names of the sections as the last one."""
    names = b"\0" + section.encode() + b"\0"
    entries = [bytes(40), struct.pack("<10I", 1, 1, 2, address, 0, 0, 0, 0, 0, 0), struct.pack("<10I", 0, 3, 0, 0, 52, len(names), 0, 0, 0, 0)]
    header = b"\x7fELF\x01\x01" + bytes(10) + struct.pack("<HHIIIIIHHHHHH", 2, 94, 1, 0, 0, 52 + len(names), 0, 52, 0, 0, 40, len(entries), 2)
    return header + names + b"".join(entries)


def test_each_chip_and_build_keeps_its_checksum_elsewhere(tmp_path):
    elf = tmp_path / "app.elf"
    elf.write_bytes(elf_with(".flash.appdesc", 0x3C080020))  # an ESP32-S3: behind its code, so it moves with each build
    assert esp32.running_address(elf) == 0x3C080020 + 144
    elf.write_bytes(elf_with(".text", 0x1000))
    assert esp32.running_address(elf) == 0x3F400020 + 144
    elf.write_bytes(elf_with(".flash.appdesc", 0x3C080020)[:70])
    assert esp32.running_address(elf) == 0x3F400020 + 144


@pytest.mark.parametrize(("chip", "name"), [("esp32", "xtensa-esp32-elf-gdb"), ("esp32s3", "xtensa-esp32s3-elf-gdb"), (None, "xtensa-esp32-elf-gdb")])
def test_gdb_fits_the_chip(firmware, chip, name):
    if chip:
        path = firmware.parent / "flasher_args.json"
        path.write_text(json.dumps(json.loads(path.read_text()) | {"extra_esptool_args": {"chip": chip}}))
    assert esp32.gdb_of(firmware) == name


def test_gdb_of_an_agent_is_recorded(tmp_path):
    folder = tmp_path / "boards" / "BD-A"
    gdb.record(folder, "codex", "/a/app.elf", ["break main", "bt"], "#0 main ()\n")
    gdb.record(folder, "claude", "/a/app.elf", ["bt"], "#0 idle ()")
    text = (folder / "gdb.txt").read_text()
    assert "codex, /a/app.elf" in text and "(gdb) break main\n(gdb) bt\n#0 main ()" in text and "#0 idle ()" in text
    (tmp_path / "file").write_text("")
    gdb.record(tmp_path / "file", "codex", "/a/app.elf", ["bt"], "")  # it cannot be written, and nothing fails


def test_registers_of_both_processors():
    assert qemu._parse_registers("PC=400d1234 PS=00060030\nA00=800d5678 A01=3ffb0000") == {"pc": 0x400D1234, "a0": 0x800D5678, "a1": 0x3FFB0000}
    assert qemu._parse_registers("R00=00000001 R15=00000200 XPSR=41000000") == {"r0": 1, "pc": 0x200, "xpsr": 0x41000000}
