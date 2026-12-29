#!/usr/bin/env python3
"""Make a small Linux for the virtual ARM64 board, in target_projects/linux-arm64 of the workspace. No sudo, nothing in the system.

Run it on the server:  lnxdev-cli install linux-board

It downloads Alpine Linux and compares each file with its checksum. The whole system is in memory: a restart makes it new.
"""

import argparse
import gzip
import hashlib
import io
import re
import sys
import tarfile
import urllib.request
from pathlib import Path

SOURCE = "https://dl-cdn.alpinelinux.org/alpine/v3.25"
KERNEL, MODULES, ROOT, IPERF = (
    (f"{SOURCE}/releases/aarch64/netboot-3.25.1/vmlinuz-virt", "76c75d9e2f489ff3616ab70108891d4a5966e5dd96065a4bd17f0738c213e85a"),
    (f"{SOURCE}/releases/aarch64/netboot-3.25.1/initramfs-virt", "bcb5d2b6662334fe1aaa75b1d04e0a7f66215bc8594b6f25e2c112c1b28dc2be"),
    (f"{SOURCE}/releases/aarch64/alpine-minirootfs-3.25.1-aarch64.tar.gz", "ec3045bc27d4fdb0a6f4405f7f8a71058477832225c03f853f062e949d442964"),
    (f"{SOURCE}/main/aarch64/iperf3-3.22.2-r0.apk", "56df2fdb4246e2821bdad6a9dff0ee794325dae609e44bf1d4f8cb326879ec68"),
)
DRIVERS = ("failover.ko", "net_failover.ko", "virtio_net.ko")  # in the order in which they need each other
DIRECTORY, FILE, LINK = 0o040000, 0o100000, 0o120000

INIT = b"""#!/bin/busybox sh
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sys /sys
/bin/busybox mount -t devtmpfs dev /dev
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
for driver in failover net_failover virtio_net; do insmod /drivers/$driver.ko; done
hostname sim-linux
ip link set lo up
ip addr add 10.0.2.15/24 dev eth0
ip link set eth0 up
ip route add default via 10.0.2.2
echo "sim-linux is ready"
exec /sbin/init
"""
INITTAB = b"ttyAMA0::respawn:-/bin/sh\n"

Files = dict[str, tuple[int, bytes]]  # name: mode with the kind of file, and content


def download(address: str, checksum: str) -> bytes:
    print(f"   {address.rpartition('/')[2]}")
    with urllib.request.urlopen(address, timeout=60) as answer:
        data = answer.read()
    if hashlib.sha256(data).hexdigest() != checksum:
        raise SystemExit(f"{address} has another checksum than expected. Nothing was installed.")
    return data


def read_tar(data: bytes) -> Files:
    """Read a tar.gz, or a package of Alpine, which is several of them one after another."""
    files: Files = {}
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(data)), ignore_zeros=True) as archive:
        for entry in archive:
            name = entry.name.removeprefix("./").rstrip("/")
            if not name or name.startswith("."):  # the folder itself, and what only the package manager needs
                continue
            if entry.isdir():
                files[name] = DIRECTORY | entry.mode, b""
            elif entry.issym():
                files[name] = LINK | 0o777, entry.linkname.encode()
            elif entry.islnk():
                files[name] = files[entry.linkname.removeprefix("./")]
            elif entry.isreg():
                files[name] = FILE | entry.mode, archive.extractfile(entry).read()
    return files


def read_cpio(data: bytes) -> Files:
    files, position = {}, 0
    while data[position : position + 6] == b"070701":
        fields = [int(data[position + 6 + 8 * index : position + 14 + 8 * index], 16) for index in range(13)]
        mode, size, length = fields[1], fields[6], fields[11]
        name = data[position + 110 : position + 109 + length].decode()
        begin = position + 110 + length + -(110 + length) % 4
        if name == "TRAILER!!!":
            break
        files[name] = mode, data[begin : begin + size]
        position = begin + size + -size % 4
    return files


def write_cpio(files: Files) -> bytes:
    """Return the files in the format that Linux unpacks into its memory. All belong to root."""
    archive = bytearray()
    for number, (name, (mode, data)) in enumerate([*sorted(files.items()), ("TRAILER!!!", (0, b""))], 1):
        text = name.encode() + b"\0"
        fields = (number, mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(text), 0)
        archive += b"070701" + "".join(f"{value:08X}" for value in fields).encode() + text
        archive += bytes(-len(archive) % 4) + data
        archive += bytes(-len(archive) % 4)
    return bytes(archive)


def make_system(root: Files, modules: Files, packages: list[Files]) -> Files:
    system = dict(root)
    for package in packages:
        system |= package
    system["drivers"] = DIRECTORY | 0o755, b""
    for driver in DRIVERS:
        [found] = [content for name, content in modules.items() if name.endswith(f"/{driver}")]
        system[f"drivers/{driver}"] = found
    return system | {"init": (FILE | 0o755, INIT), "etc/inittab": (FILE | 0o644, INITTAB)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Make a small Linux for the virtual ARM64 board.")
    parser.add_argument("workspace", nargs="?", type=Path, default=Path.home() / "workspace", help="default: ~/workspace")
    workspace = parser.parse_args().workspace
    if not (workspace / "mcp" / "tools").is_dir():
        print(f"{workspace} does not exist. Install the server first.", file=sys.stderr)
        return 1
    print("1. Download Alpine Linux")
    kernel, modules, root = (download(*entry) for entry in (KERNEL, MODULES, ROOT))
    packages = []
    try:
        packages.append(read_tar(download(*IPERF)))
    except OSError as exc:  # Alpine removes a package when there is a newer one
        print(f"   iperf3 is left out: {exc}")
    print("2. Put it together")
    folder = workspace / "target_projects" / "linux-arm64"
    folder.mkdir(parents=True, exist_ok=True)
    system = make_system(read_tar(root), read_cpio(gzip.decompress(modules)), packages)
    (folder / "initrd.gz").write_bytes(gzip.compress(write_cpio(system), 6))
    (folder / "vmlinuz").write_bytes(kernel)
    version = re.search(r"minirootfs-([\d.]+)-", ROOT[0])[1]
    print(f"3. Alpine Linux {version} is in {folder}")
    print('   Add the board to target_boards.toml:\n\n[target.BD-Sim-Linux]\ndescription = "QEMU ARM64 board with Linux"\ntarget = "qemu-arm64-linux"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
