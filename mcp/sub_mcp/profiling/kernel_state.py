"""The state of a Linux kernel from /proc and /sys, of this server or of a board: memory, load, heat, network, and USB."""

import re
import subprocess
from dataclasses import dataclass, field

FILES = (
    "/proc/uptime /proc/loadavg /proc/meminfo /proc/pressure/cpu /proc/pressure/memory /proc/pressure/io /proc/sys/kernel/tainted"
    " /sys/class/thermal/thermal_zone*/temp /sys/class/net/*/operstate /sys/class/net/*/statistics/*_errors"
    " /sys/class/net/*/statistics/*_dropped /sys/bus/usb/devices/*/product"
)
# Only reads, and works with BusyBox on a board as well.
SCRIPT = f'for f in {FILES}; do [ -r "$f" ] || continue; echo "==> $f"; head -c 4000 "$f"; echo; done; echo "==> disk"; df -Pk /'
COMMAND = ["sh", "-c", SCRIPT]
LOW_MEMORY, FULL_DISK, HOT, PRESSURE = 5, 95, 90, 40  # percent, percent, degrees Celsius, percent of the time


@dataclass
class KernelState:
    values: dict[str, float]  # such as memory_available_percent, load_1m, and temperature_thermal_zone0
    usb: list[str]  # names of the connected USB devices
    warnings: list[str] = field(default_factory=list)  # what is unusual; empty is good


def parse(text: str) -> KernelState:
    files = {name.strip(): content.strip() for name, _, content in (part.partition("\n") for part in text.split("==> ")[1:])}
    values: dict[str, float] = {}
    warnings = []

    def number(path: str, name: str, index: int = 0) -> None:
        try:
            values[name] = float(files[path].split()[index])
        except (KeyError, IndexError, ValueError):
            pass  # this kernel does not have it

    number("/proc/uptime", "uptime_s")
    number("/proc/loadavg", "load_1m")
    memory = {name: int(size) for name, size in re.findall(r"^(\w+):\s+(\d+) kB", files.get("/proc/meminfo", ""), re.MULTILINE)}
    if memory.get("MemTotal") and "MemAvailable" in memory:
        values["memory_available_percent"] = share = round(100 * memory["MemAvailable"] / memory["MemTotal"], 1)
        if share < LOW_MEMORY:
            warnings.append(f"Only {share:g}% of the memory is free")
    for name in ("cpu", "memory", "io"):
        if match := re.search(r"some avg10=([\d.]+)", files.get(f"/proc/pressure/{name}", "")):
            values[f"waiting_for_{name}_percent"] = share = float(match[1])
            if share > PRESSURE:
                warnings.append(f"Programs waited {share:g}% of the last 10 seconds for {name}")
    for path in files:
        if match := re.fullmatch(r"/sys/class/thermal/(\w+)/temp", path):
            number(path, name := f"temperature_{match[1]}")
            if name in values:
                values[name] /= 1000
                if values[name] > HOT:
                    warnings.append(f"{match[1]} has {values[name]:g} °C")
        elif (match := re.fullmatch(r"/sys/class/net/([^/]+)/statistics/(rx_errors|tx_errors|rx_dropped|tx_dropped)", path)) and files[path] not in ("", "0"):
            number(path, f"{match[1]}_{match[2]}")
            if match[2].endswith("errors"):
                warnings.append(f"{match[1]} has {files[path]} {match[2]} since the start")
    if match := re.search(r"(\d+)%\s+/$", files.get("disk", ""), re.MULTILINE):
        values["disk_used_percent"] = float(match[1])
        if int(match[1]) > FULL_DISK:
            warnings.append(f"The disk is {match[1]}% full")
    usb = [files[path] for path in files if path.startswith("/sys/bus/usb/")]
    return KernelState(values, usb, warnings)


def read_server() -> str:
    try:
        return subprocess.run(COMMAND, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
