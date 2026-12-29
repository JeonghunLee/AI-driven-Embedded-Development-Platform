"""The virtual ARM64 board with Linux: its small system, and, if it is installed on this server, a real start in QEMU."""

import io
import shutil
import sys
import tarfile
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import config
from main_mcp.config import LINUX
from sub_mcp.boards.qemu import QemuTarget, read_firmware

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))
import setup_linux_board as setup  # noqa: E402

IMAGE = Path.home() / "workspace/target_projects/linux-arm64/vmlinuz"


def test_system_is_put_together():
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as archive:
        for name, kind, content in (("./bin", tarfile.DIRTYPE, ""), ("./bin/busybox", tarfile.REGTYPE, "odd"), ("./bin/sh", tarfile.SYMTYPE, "busybox"), (".PKGINFO", tarfile.REGTYPE, "x")):
            entry = tarfile.TarInfo(name)
            entry.type, entry.mode, entry.size = kind, 0o755, len(content) if kind == tarfile.REGTYPE else 0
            entry.linkname = content if kind == tarfile.SYMTYPE else ""
            archive.addfile(entry, io.BytesIO(content.encode()))
    drivers = {f"usr/lib/modules/7/{name}": (setup.FILE | 0o644, name.encode()) for name in setup.DRIVERS}
    system = setup.make_system(setup.read_tar(packed.getvalue()), setup.read_cpio(setup.write_cpio(drivers)), [])
    assert setup.read_cpio(setup.write_cpio(system)) == system
    assert system["bin/sh"] == (setup.LINK | 0o777, b"busybox") and system["bin/busybox"][1] == b"odd" and ".PKGINFO" not in system
    assert system["drivers/virtio_net.ko"][1] == b"virtio_net.ko" and system["init"][0] & 0o111


def test_a_changed_download_is_refused(tmp_path):
    (tmp_path / "file").write_text("x")
    with pytest.raises(SystemExit, match="another checksum"):
        setup.download((tmp_path / "file").as_uri(), "0" * 64)


def test_wrong_kernels(tmp_path):
    kernel = tmp_path / "Image"
    with pytest.raises(ToolError, match="install linux-board"):
        read_firmware(kernel, LINUX)
    kernel.write_bytes(bytes(64))
    with pytest.raises(ToolError, match="not a kernel for ARM64"):
        read_firmware(kernel, LINUX)
    kernel.write_bytes(bytes(56) + b"ARM\x64" + bytes(4))
    with pytest.raises(ToolError, match="initrd.gz"):
        read_firmware(kernel, LINUX)


def test_its_console_is_known(tmp_path, monkeypatch):
    path = tmp_path / "target_boards.toml"
    path.write_text(f'[devices.Sim-Linux]\ntarget = "{LINUX}"\n[devices.sim-1]\ntarget = "qemu-mps2-an385"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(path))
    devices = config.load_config().devices
    assert devices["Sim-Linux"].console == "linux" and devices["sim-1"].console == ""


@pytest.mark.skipif(not IMAGE.is_file() or not shutil.which("qemu-system-aarch64"), reason="not installed: lnxdev-cli install linux-board")
def test_linux_starts():
    board = QemuTarget(IMAGE, LINUX)
    try:
        assert "sim-linux is ready" in board.uart.read_log("sim-linux is ready", 60)[0]
        with pytest.raises(ToolError, match="Ask it on its console"):
            board.read_registers()
    finally:
        board.stop()
