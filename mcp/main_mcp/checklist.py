"""The checklist of a server: which programs and permissions are there, what they are for, and how to get the missing ones."""

import ctypes.util
import importlib.util
import os
import resource
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import LINUX, DeviceEntry, dockerfiles, load_config, load_local_llm_config, load_tools_dir, own_tools_path, target_dockers_dir

OK, MISSING, NO_PERMISSION, NOT_NEEDED, NOT_POSSIBLE = "OK", "MISSING", "NO PERMISSION", "not needed", "not possible"
TASK = 'the task "Remote Setup-2: Install Missing Tools" in VS Code Remote (Linux server), or lnxdev-cli config --check --install'
MENU_FOLDERS = ("/etc/xdg/menus", "/usr/share/desktop-directories")  # WaveForms does not install without them on a server
PCB_TOOLS = "lnxdev-cli install"
SIZES = {  # of the commands that install the tools of this server
    f"{PCB_TOOLS} esp-idf": "0.3 GB with Docker, else 6 GB", f"{PCB_TOOLS} esp-idf-full": "6 GB, about 4 minutes", f"{PCB_TOOLS} host-tools": "0.7 GB, the image", f"{PCB_TOOLS} copper": "230 MB", f"{PCB_TOOLS} boards": "90 MB, needs KiCad and copper", f"{PCB_TOOLS} libraries": "400 MB",
    f"{PCB_TOOLS} wifi-sniffer": "20 MB, only the source", f"{PCB_TOOLS} linux-board": "15 MB",
    f"{PCB_TOOLS} gnuradio": "2.4 GB", f"{PCB_TOOLS} openems": "3 GB, is built here, takes long", f"{PCB_TOOLS} xyce": "3 GB with its libraries, is built here, takes long",
    "lnxdev-cli report install": "160 MB",
}  # fmt: skip
PACKAGES, FILES, PERMISSION = "packages", "files", "permission: "  # what can be chosen besides these commands
OLDEST_KICAD = 8  # the first one that checks the rules without a window


@dataclass(frozen=True)
class Item:
    group: str
    name: str
    purpose: str
    package: str = ""  # of Ubuntu
    repository: str = ""  # where the package comes from, if not from Ubuntu
    download: str = ""  # the page where only a person can download it
    file: str = ""  # the name of this file: <package>_*
    how: str = ""  # what to do if it is none of them
    find: Callable[[], bool] | None = None  # instead of looking for a program with this name
    allowed: Callable[[], bool] | None = None  # may this account use it?
    permission: str = ""  # the command that allows it
    needed: Callable[[], bool] | None = None  # is it needed with the settings of this server?
    possible: Callable[[], bool] | None = None  # can this computer have it at all?


@dataclass(frozen=True)
class Row:
    item: Item
    state: str


def find(name: str) -> str | None:
    """Return a cross compiler, or a program of mcp/tools or of the system."""
    path = os.pathsep.join([os.environ.get("PATH", ""), "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"])
    return shutil.which(name, path=os.pathsep.join([*map(str, own_tools_path()), path]))


def _perf() -> bool:
    from sub_mcp.profiling.profiler import find_perf

    try:
        return bool(find_perf())
    except ToolError:
        return False


def _kicad() -> bool:
    if not (program := find("kicad-cli")):
        return False
    done = subprocess.run([program, "version"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    number = done.stdout.partition(".")[0].strip()
    return number.isdigit() and int(number) >= OLDEST_KICAD


def _cocotb() -> bool:
    return importlib.util.find_spec("cocotb") is not None


def _may_use_perf() -> bool:
    return int(Path("/proc/sys/kernel/perf_event_paranoid").read_text()) <= 2 or os.geteuid() == 0


def _may_use_real_time() -> bool:
    limit = resource.getrlimit(resource.RLIMIT_RTPRIO)[0]
    return os.geteuid() == 0 or limit == resource.RLIM_INFINITY or limit >= 80


ONLY_ROOT = "Only root can use it: run it on a board through SSH, or by hand with sudo"


def _is_root() -> bool:
    return os.geteuid() == 0


def _may_capture() -> bool:
    if os.geteuid() == 0:
        return True
    try:
        return bool(os.getxattr(os.path.realpath(find("tcpdump")), "security.capability"))
    except OSError:
        return False


def _kernel_has_usbmon() -> bool:
    """The kernel of WSL is built without it."""
    if Path("/dev/usbmon0").exists():
        return True
    modinfo = find("modinfo")
    return not modinfo or subprocess.run([modinfo, "usbmon"], stdin=subprocess.DEVNULL, capture_output=True, timeout=10).returncode == 0


NVIDIA_GPU = ("/dev/nvidia0", "/usr/lib/wsl/lib/nvidia-smi", "/etc/nv_tegra_release")  # a graphics card, the driver of Windows seen from WSL, and a Jetson board


def _nvidia_gpu() -> bool:
    return any(Path(path).exists() for path in NVIDIA_GPU)


def _any_device(test: Callable[[DeviceEntry], object]) -> Callable[[], bool]:
    def needed() -> bool:
        return any(map(test, load_config().devices.values()))

    return needed


def _serial_ports_open() -> bool:
    ports = [entry.serial for entry in load_config().devices.values() if entry.serial and Path(entry.serial).exists()]
    return all(os.access(port, os.R_OK | os.W_OK) for port in ports)


def _installed(name: str) -> Callable[[], bool]:
    """For large programs that only a few servers want: they are never called missing."""
    return lambda: bool(find(name))


def _esp32(entry: DeviceEntry) -> bool:
    return bool(entry.esptool) or "esp32" in f"{entry.target} {entry.openocd}".lower()


def _esp32_tools() -> bool:
    """Is everything for an ESP32 there? With Docker, ESP-IDF itself is in the image."""
    return all(map(find, ("openocd-esp32", "xtensa-esp32-elf-gdb", "xtensa-esp32s3-elf-gdb", "qemu-system-xtensa", "esptool"))) and bool(find("docker") or find("idf.py"))


def _project(name: str, file: str) -> Callable[[], bool]:
    """Is what runs on a board there, in target_projects?"""
    return lambda: (load_tools_dir().parents[1] / "target_projects" / name / file).is_file()


_sniffer, _linux_board = _project("wifisniffer", "CMakeLists.txt"), _project("linux-arm64", "vmlinuz")


def _design(name: str) -> Callable[[], bool]:
    """Is the design of a reference board there? Without it, its tests are skipped."""
    return lambda: (load_tools_dir().parents[1] / "target_reference" / name / "board.kicad_pcb").is_file()


def _kicad_libraries() -> bool:
    return (load_tools_dir() / "kicad-libraries" / "usr" / "share" / "kicad").is_dir()


def _dockerfile() -> bool:
    """Has a project a Dockerfile, so that it is best built in a container?"""
    folder = target_dockers_dir()
    return bool(folder and dockerfiles(folder))


def _only_installed() -> bool:
    """Must KiCad, ngspice, and Gerbv be installed? With Docker they run in it, and their packages are only an option."""
    return not (find("docker") and _dockerfile())


def _host_tools() -> bool:
    return (load_tools_dir() / "host-tool").is_file()


def _has_local_llm() -> bool:
    try:
        return bool(load_local_llm_config())
    except ToolError:
        return False


ITEMS = [  # the groups have the names and the order of the menu of the documentation
    Item("Linux Server", "python3-venv", "Install this server and the PCB tools", "python3-venv", find=lambda: importlib.util.find_spec("ensurepip") is not None),
    Item("Linux Server", "ssh", "Connection of the AI agents and to boards with Linux", "openssh-client"),
    Item("Linux Server", "pandoc", "Reports as Word and other files", how="lnxdev-cli report install"),
    Item("Source Control", "git", "Versions of your source; in VS Code: Source Control", "git"),
    Item("GitHub", "gh", "Pull requests, and the state of the CI", "gh"),
    Item("GitHub", "crontab", "Look for new GitHub issues every 10 minutes", "cron"),
    Item("Local LLM", "ollama", "Easy work of the agents", how="See the page Local LLM of the documentation", needed=_has_local_llm),
    Item("Toolchains", "gcc", "Build programs of the server", "gcc"),
    Item("Toolchains", "g++", "Build FastCap, a PCB tool", "g++"),
    Item("Toolchains", "cmake", "Build FastCap, a PCB tool", "cmake"),
    Item("Toolchains", "make", "Build the source of a project", "make"),
    Item("Toolchains", "arm-none-eabi-as", "Build the example firmware of the virtual board", "binutils-arm-none-eabi"),
    Item("Toolchains", "docker", "Build a project in a container", how="lnxdev-cli install docker", needed=_dockerfile),
    Item("Target Boards - Virtual Board", "qemu-system-arm", "Virtual Cortex-M3 board", "qemu-system-arm"),
    Item("Target Boards - Virtual Board", "Linux for ARM64", "Virtual board with Linux, for PL-Sim_Linux-CD-CT-UART-Boot-001", how="lnxdev-cli install linux-board", find=_linux_board,
         needed=_any_device(lambda entry: entry.target == LINUX)),
    Item("Target Boards - ESP32", "ESP32 tools", "Flash and debug an ESP32, also the virtual one; without Docker, also build", how="lnxdev-cli install esp-idf", find=_esp32_tools,
         needed=lambda: _esp32_tools() or _any_device(_esp32)()),
    Item("Hardware Verification - PCB", "host tools", "KiCad, ngspice, and Gerbv in Docker", how="lnxdev-cli install host-tools", find=_host_tools, needed=lambda: not _only_installed()),
    Item("Hardware Verification - PCB", "kicad-cli", "Check a design, and make the files for the factory", "kicad", repository="ppa:kicad/kicad-10.0-releases", find=_kicad, needed=_only_installed),
    Item("Hardware Verification - PCB", "KiCad libraries", "Symbols and footprints, to draw your own circuits", how=f"{PCB_TOOLS} libraries", find=_kicad_libraries, needed=_kicad_libraries),
    Item("Hardware Verification - PCB", "gerbv", "Check the files for the factory", "gerbv", needed=_only_installed),
    Item("Hardware Verification - PCB", "ngspice", "Simulate an analog circuit", "ngspice", needed=_only_installed),
    Item("Hardware Verification - PCB", "fasthenry", "Resistance and inductance of a track", how=f"{PCB_TOOLS} copper"),
    Item("Hardware Verification - PCB", "fastcap", "Capacitance between tracks", how=f"{PCB_TOOLS} copper"),
    Item("Hardware Verification - PCB", "pcb-python", "Impedance of a track from the layers of the board", how=f"{PCB_TOOLS} copper"),
    Item("Hardware Verification - PCB", "gnuradio-python", "Frequencies of a signal, with GNU Radio (2.4 GB)", how=f"{PCB_TOOLS} gnuradio", needed=_installed("gnuradio-python")),
    Item("Hardware Verification - PCB", "openems-python", "Fields of fast signals, with openEMS (3 GB)", how=f"{PCB_TOOLS} openems", needed=_installed("openems-python")),
    Item("Hardware Verification - PCB", "Xyce", "Simulate a very large circuit", how=f"{PCB_TOOLS} xyce", needed=_installed("Xyce")),
    Item("Hardware Verification - RTL and Waveform", "iverilog", "Simulate the logic of an FPGA; its waveform opens in GTKWave", "iverilog"),
    Item("Hardware Verification - RTL and Waveform", "cocotb", "Python part of the same simulation", how="It comes with the server, by the task Host Setup-2: Install on Server", find=_cocotb),
    Item("Hardware Verification - RTL and Waveform", "gtkwave", "Waveforms (.vcd) as a graph; in VS Code: VaporView", "gtkwave"),
    Item("Target Reference Boards", "AM62A7 design", "Board of TI to start an own one from, for the tests of PL-AM62A7_Custom-DV-MULTI-Design-001", how=f"{PCB_TOOLS} boards", find=_design("AM62A7"), needed=_kicad),
    Item("Target Reference Boards", "ESP32-S3 design", "Board of Espressif to start an own one from, for the tests of PL-ESP32_S3_Custom-DV-MULTI-Design-001", how=f"{PCB_TOOLS} boards", find=_design("ESP32-S3"), needed=_kicad),
    Item("Test Interfaces", "serial ports", "Read and write the UART", find=lambda: True, allowed=_serial_ports_open,
         permission='sudo usermod -aG dialout "$USER"     # then restart the server'),
    Item("Test Interfaces", "lsusb", "Is the USB device connected?", "usbutils"),
    Item("Test Interfaces", "setfacl", "Allow one user to use a device", "acl"),
    Item("Test Equipment", "Adept Runtime", "USB connection to a Digilent device", file="digilent.adept.runtime_*amd64.deb",
         download="https://digilent.com/reference/software/adept/runtime-previous-versions",
         find=lambda: bool(ctypes.util.find_library("dmgr")), needed=_any_device(lambda entry: entry.digilent)),
    Item("Test Equipment", "WaveForms SDK", "Measure with a Digilent device; its waveform opens in GTKWave", file="digilent.waveforms_*amd64.deb",
         download="https://digilent.com/reference/software/waveforms/waveforms-3/previous-versions",
         find=lambda: bool(ctypes.util.find_library("dwf")), needed=_any_device(lambda entry: entry.digilent)),
    Item("Test Equipment", "wifisniffer", "Record the Wi-Fi of a board with an ESP32-S3; the file opens in Wireshark", how="lnxdev-cli install wifi-sniffer", find=_sniffer, needed=_sniffer),
    Item("Test Tools - Debug", "openocd", "Flash and debug through JTAG or SWD; in VS Code: Run and Debug", "openocd"),
    Item("Test Tools - Debug", "gdb-multiarch", "Debug a board; in VS Code: Run and Debug", "gdb-multiarch"),
    Item("Test Tools - Debug", "gdb", "Crash of a program", "gdb"),
    Item("Test Tools - Tools", "strace", "Calls of the kernel", "strace"),
    Item("Test Tools - Tools", "ltrace", "Calls of libraries", "ltrace"),
    Item("Test Tools - Tools", "valgrind", "memcheck, helgrind, massif, and callgrind; callgrind as a graph: KCachegrind", "valgrind"),
    Item("Test Tools - Tools", "tcpdump", "Record network packets; the file opens in Wireshark", "tcpdump", allowed=_may_capture,
         permission='sudo setcap cap_net_raw,cap_net_admin=eip "$(command -v tcpdump)"     # every user can then see all packets'),
    Item("Test Tools - Tools", "tshark", "What is in the recorded packets; Wireshark without a window", "tshark"),
    Item("Test Tools - Tools", "usbmon", "Record USB transfers, the kernel must have it; the file opens in Wireshark", possible=_kernel_has_usbmon, how="sudo modprobe usbmon", find=lambda: Path("/dev/usbmon0").exists(),
         allowed=lambda: os.access("/dev/usbmon0", os.R_OK), permission='sudo setfacl -m "u:$USER:r" /dev/usbmon*     # until the next restart'),
    Item("Profilers - System", "perf", "Functions that need the CPU; as a graph: speedscope", "linux-tools-generic", find=_perf, allowed=_may_use_perf,
         permission="sudo sysctl kernel.perf_event_paranoid=2     # until the next restart"),
    Item("Profilers - System", "time", "Time and memory of a program", "time", find=lambda: bool(find("time"))),
    Item("Profilers - System", "gprof", "Time and calls of each function", "binutils"),
    Item("Profilers - System", "uftrace", "Exact time of each call of a function; as a graph: Perfetto", "uftrace"),
    Item("Profilers - System", "vmstat", "Load of the server", "procps"),
    Item("Profilers - System", "pidstat", "Which process loads the processor, and which the disk; also iostat", "sysstat"),
    Item("Profilers - System", "fio", "Speed of the disk", "fio"),
    Item("Profilers - System", "iperf3", "Speed of the network", "iperf3"),
    Item("Profilers - System", "systemd-analyze", "What was slow when the server started; draws a picture", "systemd"),
    Item("Profilers - Kernel", "cyclictest", "How late Linux reacts; the test draws a picture", "rt-tests", allowed=_may_use_real_time,
         permission='echo "$USER - rtprio 80" | sudo tee /etc/security/limits.d/lnxdev.conf     # then restart the server'),
    Item("Profilers - Kernel", "trace-cmd", "What happens inside the kernel (ftrace), only for root; as a graph: KernelShark", "trace-cmd", allowed=_is_root, permission=ONLY_ROOT),
    Item("Profilers - Kernel", "bpftrace", "Small programs inside the kernel (eBPF); works only for root", "bpftrace", allowed=_is_root, permission=ONLY_ROOT),
    Item("Profilers - Kernel", "lttng", "Events that programs send (LTTng); as a graph: Trace Compass", "lttng-tools"),
    Item("Profilers - Kernel", "babeltrace2", "Read the events of LTTng", "babeltrace2"),
    Item("Profilers - NVIDIA GPU", "nsys", "Nsight Systems, only for NVIDIA: when the CPU and the GPU work; draws a time line", how="Download: https://developer.nvidia.com/nsight-systems/get-started", possible=_nvidia_gpu),
    Item("Profilers - NVIDIA GPU", "ncu", "Nsight Compute, only for NVIDIA: why one CUDA kernel is slow; as a graph: its window", how="Download: https://developer.nvidia.com/tools-overview/nsight-compute/get-started", possible=_nvidia_gpu),
]  # fmt: skip


def _installed_anyway(item: Item) -> bool:
    """Tell if a program is there although the settings do not need it, such as WaveForms before the device is in target_boards.toml."""
    try:
        return bool(item.find() if item.find else find(item.name))
    except (OSError, subprocess.TimeoutExpired):
        return False


def check(item: Item) -> str:
    try:
        if item.needed and not item.needed():
            return OK if _installed_anyway(item) else NOT_NEEDED
        if item.possible and not item.possible():
            return NOT_POSSIBLE
        if not (item.find() if item.find else find(item.name)):
            return MISSING
        return OK if not item.allowed or item.allowed() else NO_PERMISSION
    except OSError:
        return NO_PERMISSION
    except subprocess.TimeoutExpired:  # one program that hangs does not end the whole list
        return MISSING


def checklist() -> list[Row]:
    return [Row(item, check(item)) for item in ITEMS]


def missing_packages(rows: list[Row]) -> list[str]:
    return [row.item.package for row in rows if row.state == MISSING and row.item.package]


def open_permissions(rows: list[Row]) -> dict[str, str]:
    """Return the permissions that a command can give, by the name of the program."""
    return {row.item.name: row.item.permission for row in rows if row.state == NO_PERMISSION and row.item.permission != ONLY_ROOT}


def own_commands(rows: list[Row]) -> list[str]:
    """Return the commands of this server that install what is missing, each one once."""
    return list(dict.fromkeys(row.item.how for row in rows if row.state == MISSING and row.item.how.startswith("lnxdev-cli ")))


def downloaded(item: Item) -> Path | None:
    """Return the newest file that a person has downloaded for this program, also in the folder of Windows behind WSL."""
    found = []
    for folder in (Path.home() / "Downloads", *Path("/mnt/c/Users").glob("*/Downloads")):
        try:
            found += [path for path in folder.glob(item.file) if path.is_file()]
        except OSError:  # the folder of somebody else
            continue
    return max(found, key=lambda path: path.stat().st_mtime, default=None)


def as_text(rows: list[Row]) -> str:
    lines, group = [], ""
    for row in rows:
        if row.item.group != group:
            group = row.item.group
            lines += ["", group]
        mark = "x" if row.state == OK else "-" if row.state in (NOT_NEEDED, NOT_POSSIBLE) else " "
        lines.append(f"  [{mark}] {row.item.name:17} {row.state:14} {row.item.purpose}")
    count = sum(row.state in (OK, NOT_NEEDED, NOT_POSSIBLE) for row in rows)
    lines += ["", f"{count} of {len(rows)} are ready or not needed."]
    missing = [row.item for row in rows if row.state == MISSING]
    packages, commands = missing_packages(rows), own_commands(rows)
    if packages or commands:
        lines += ["", f"Automatic: {TASK}", *([f"  {' '.join(packages)}"] if packages else []), *(f"  {command}" for command in commands)]
    optional = [row.item for row in rows if row.state == NOT_NEEDED and row.item.file]
    for title, items in (("Download by hand in a browser, then start the same task:", [item for item in missing if item.file]),
                         (f"Only if you want to connect such a device: download these in a browser, then start {TASK}", optional)):  # fmt: skip
        if items:
            lines += ["", title]
        for item in items:
            path = downloaded(item)
            lines += [f"  {item.name:17} {item.file}", f"  {'':17} {f'downloaded: {path}' if path else item.download}"]
    if own := [item for item in missing if not item.package and not item.file and item.how not in commands]:
        lines += ["", "With a way of its own:", *(f"  {item.name:17} {item.how}" for item in own)]
    if closed := [row.item for row in rows if row.state == NO_PERMISSION]:
        lines += ["", "Permissions, which only you decide; the same task offers those with a command:", *(f"  {item.name:17} {item.permission}" for item in closed)]
    return "\n".join(lines[1:])


def choose(offers: dict[str, str], extra: dict[str, str]) -> list[str]:
    """Ask which of them to install. Without a terminal, take all offers and nothing extra."""
    if not sys.stdin.isatty():
        return list(offers)
    names = [*offers, *extra]
    print("\nWhat shall be installed?\n")
    for number, name in enumerate(names, 1):
        print(f"  {number:2}  {offers.get(name) or f'{extra[name]}  (only if you want it)'}")
    while True:
        try:
            answer = input(f'\nNumbers such as "1 3", Enter for {"1" if len(offers) == 1 else f"1 to {len(offers)}" if offers else "nothing"}, 0 for nothing: ').replace(",", " ").split()
        except EOFError:
            return []
        if not answer:
            return list(offers)
        if answer == ["0"]:
            return []
        if all(word.isascii() and word.isdigit() and 1 <= int(word) <= len(names) for word in answer):
            return [name for number, name in enumerate(names, 1) if str(number) in {str(int(word)) for word in answer}]
        print(f"Only numbers from 0 to {len(names)}.")


def _offers(rows: list[Row], packages: list[str], files: dict[str, Path]) -> tuple[dict[str, str], dict[str, str]]:
    """Return what is missing, and what the settings do not need: large tools, and files that were downloaded."""
    def line(command: str) -> str:
        names = ", ".join(row.item.name for row in rows if row.item.how == command)
        return f"{names}: {command} ({SIZES.get(command, 'size not known')})"

    offers = {PACKAGES: f"Packages: {' '.join(packages)} (asks for your password)"} if packages else {}
    downloads = {FILES: f"Downloaded files: {', '.join(files)} (asks for your password)"} if files else {}
    needed = any(row.state == MISSING and row.item.file for row in rows)
    extra = {row.item.how: line(row.item.how) for row in rows if row.state == NOT_NEEDED and row.item.how in SIZES}
    extra |= {f"{PERMISSION}{name}": f"Permission for {name}: {command}" for name, command in open_permissions(rows).items()}
    return offers | (downloads if needed else {}) | {command: line(command) for command in own_commands(rows)}, extra | ({} if needed else downloads)


def install(rows: list[Row]) -> int:
    """Install what a person chooses of what is missing: packages, also of other repositories, files that were downloaded, and the tools in mcp/tools. A permission is given only if a person chooses it."""
    missing = [row.item for row in rows if row.state == MISSING or row.state == NOT_NEEDED and row.item.file]
    packages, files = missing_packages(rows), {item.name: downloaded(item) for item in missing if item.file}
    if absent := [name for name, path in files.items() if not path]:
        print(f"\nNot downloaded yet: {', '.join(absent)}. See the addresses above.")
        files = {}  # they need each other
    offers, extra = _offers(rows, packages, files)
    chosen = choose(offers, extra) if offers or extra else []
    if not chosen:
        print("\nNothing was installed." if offers or extra else "\nNothing can be installed automatically.")
        return 0
    packages, files = packages if PACKAGES in chosen else [], files if FILES in chosen else {}
    if (packages or files) and (code := _install_packages(missing, packages, files)):
        return code
    failed = []
    allowed = [name for name in chosen if name.startswith(PERMISSION)]
    for name in allowed:
        command = open_permissions(rows)[name.removeprefix(PERMISSION)]
        print(f"\n{command}\n", flush=True)
        if subprocess.run(["bash", "-c", command]).returncode:  # a fixed text of ITEMS, never input
            failed.append(command)
    for command in [name for name in chosen if name not in (PACKAGES, FILES, *allowed)]:  # after the packages, because some of them need a compiler or KiCad
        print(f"\n{command} ({SIZES.get(command, 'size not known')})\n", flush=True)
        # The command of this installation, because a task of VS Code may not have ~/.local/bin in its PATH.
        if subprocess.run([str(Path(sys.executable).with_name("lnxdev-cli")), *command.split()[1:]]).returncode:
            failed.append(command)
    print(f"\n{as_text(checklist())}")
    if failed:  # at the very end: a tool that nobody needs is not MISSING in the list above
        print("\nFAILED, the reason is above the list:\n" + "\n".join(f"  {command}" for command in failed))
    return 1 if failed else 0


def _install_packages(missing: list[Item], packages: list[str], files: dict[str, Path]) -> int:
    if not shutil.which("apt-get"):
        raise ToolError(f"This is not Ubuntu or Debian. Install these yourself: {' '.join([*packages, *files])}")
    for item in missing:
        if files and item.file:
            path, expected = files[item.name], item.file.partition("_")[0]
            done = subprocess.run(["dpkg-deb", "-f", str(path), "Package"], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            if done.stdout.strip() != expected:
                raise ToolError(f"{path} is not the package {expected}. Download it again.")
    commands = [["add-apt-repository", "-y", item.repository] for item in missing if item.repository and item.package in packages]
    commands.append(["apt-get", "update", "-q"])
    if files:
        commands.append(["mkdir", "-p", *MENU_FOLDERS])
    commands.append(["apt-get", "install", "-y", "--no-install-recommends", *packages, *map(str, files.values())])
    for command in commands:
        command = [*([] if os.geteuid() == 0 else ["sudo"]), *command]
        print(f"\n{' '.join(command)}\n", flush=True)
        if code := subprocess.run(command).returncode:
            return code
    return 0
