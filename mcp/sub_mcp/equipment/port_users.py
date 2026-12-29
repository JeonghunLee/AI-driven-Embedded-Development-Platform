"""Find programs that use a device without the Main MCP, such as openocd or minicom in a terminal.

Linux tells which files a process has open. The programs of another account, such as root, are not visible.
"""

import os
import re
from pathlib import Path

from main_mcp.config import DeviceEntry
from sub_mcp.equipment import usb

PROC = Path("/proc")


def _usb_devices(entry: DeviceEntry) -> list[Path]:
    """Return the USB devices of a board or instrument: its adapter, or the instrument itself."""
    port, found = entry.serial and Path(entry.serial).resolve(), []
    for device in usb.SYSFS.glob("*"):
        if ":" in device.name or not (vendor := usb._read(device / "idVendor").lower()):
            continue
        digilent = "digilent" in (usb._read(device / "manufacturer") + usb._read(device / "product")).lower()
        number, usb_id = usb._read(device / "serial"), f"{vendor}:{usb._read(device / 'idProduct').lower()}"
        if (
            (port and port in [Path(name).resolve() for name in usb._ports(device)])
            or (entry.digilent and digilent and (entry.digilent == "auto" or not number or number in entry.digilent))
            or (entry.usb_id and not digilent and usb_id == entry.usb_id.lower() and entry.serial_number in (None, number) and entry.usb_port in (None, device.name))
        ):
            found.append(device)
    return found


def usb_places(entry: DeviceEntry) -> list[str]:
    """Return where a board or an instrument is connected, such as "usb/1-3". Two names with the same place are the same hardware."""
    return sorted(f"usb/{device.name}" for device in _usb_devices(entry))


def describe_usb(entry: DeviceEntry) -> list[str]:
    """Return for example "1-3, 10c4:ea60, ttyUSB2", without a serial number."""
    found = []
    for device in sorted(_usb_devices(entry)):
        ports = [Path(port).resolve().name for port in usb._ports(device)]
        found.append(", ".join([device.name, f"{usb._read(device / 'idVendor')}:{usb._read(device / 'idProduct')}", *ports]))
    return found


def _files(entry: DeviceEntry) -> set[str]:
    """Return the files through which programs use a device: its serial port, and the USB device for programs such as OpenOCD."""
    files = {str(Path(port).resolve()) for port in (entry.serial, entry.scpi) if port and port.startswith("/")}
    for device in _usb_devices(entry):
        if entry.usb_id:
            files |= {str(Path(port).resolve()) for port in usb._ports(device)}
        bus, number = usb._read(device / "busnum"), usb._read(device / "devnum")
        if bus and number:
            files.add(f"/dev/bus/usb/{int(bus):03}/{int(number):03}")
    return {file for file in files if not file.startswith("/dev/pts/")}  # a terminal, not hardware


def _family(pid: int) -> set[int]:
    """Return a process and those that have started it. The programs of a job belong to the job."""
    found: set[int] = set()
    while pid > 1 and pid not in found:
        found.add(pid)
        parent = re.search(r"^PPid:\s*(\d+)", usb._read(PROC / str(pid) / "status"), re.MULTILINE)
        pid = int(parent[1]) if parent else 0
    return found


def unregistered_user(entries: list[DeviceEntry], registered: set[int]) -> str:
    """Return the program that has a device open although the Main MCP does not know it, or ""."""
    if not (files := set().union(*map(_files, entries))):
        return ""
    for folder in PROC.glob("[0-9]*"):
        try:
            links = {os.readlink(link) for link in (folder / "fd").iterdir()}
        except OSError:
            continue  # it has ended, or belongs to another account
        if files & links and not _family(int(folder.name)) & registered:
            return f"{usb._read(folder / 'comm') or 'a program'} (process {folder.name})"
    return ""
