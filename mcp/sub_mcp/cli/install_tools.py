"""Install programs that Ubuntu does not have, into the workspace: ESP-IDF into target_tools, what runs on a
board into target_projects, the reference boards into target_reference, and only tools into mcp/tools. No sudo, and nothing in the system changes.

lnxdev-cli install shows the names, and lnxdev-cli install copper boards installs two of them.
What Ubuntu has comes with: lnxdev-cli config --check --install
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_tools_dir
from main_mcp.process_name import program, show_command

ESP_IDF, DOCKER, HOST, PCB, SNIFFER, LINUX_BOARD = "setup_esp_idf.sh", "setup_docker.sh", "setup_host_tools.sh", "setup_pcb_tools.sh", "setup_wifi_sniffer.sh", "setup_linux_board.py"
TOOLS = {  # name: script, what it is
    "esp-idf": (ESP_IDF, "esptool, QEMU, GDB, and OpenOCD for the ESP32 (0.3 GB); without Docker also ESP-IDF (6 GB)"),
    "esp-idf-full": (ESP_IDF, "The same with ESP-IDF and its compilers, to build also when Docker does not run (6 GB)"),
    "docker": (DOCKER, "Docker of this account, to build a project in a container; its packages of Ubuntu come first"),
    "host-tools": (HOST, "KiCad, ngspice, and Gerbv in Docker instead of the packages of Ubuntu (0.7 GB); needs docker"),
    "wifi-sniffer": (SNIFFER, "Source of the firmware for an ESP32-S3 that listens to the Wi-Fi of a board"),
    "linux-board": (LINUX_BOARD, "Small Linux for the virtual ARM64 board BD-Sim_Linux (15 MB)"),
    "copper": (PCB, "FastHenry, FastCap, and the impedance of tracks (1 minute)"),
    "libraries": (PCB, "Symbols and footprints of KiCad"),
    "boards": (PCB, "Reference boards of TI and Espressif (90 MB); needs KiCad and copper"),
    "gnuradio": (PCB, "GNU Radio: signals and spectra (2.4 GB)"),
    "openems": (PCB, "openEMS: fields of fast signals (3 GB, is built here)"),
    "xyce": (PCB, "Xyce: very large circuits (is built here, takes long)"),
}


def scripts() -> Path:
    """Return the folder of the scripts: of the installed server, or of this repository."""
    for folder in (Path(sys.prefix) / "setup" / "scripts", Path(__file__).parents[3] / "scripts"):
        if (folder / PCB).is_file():
            return folder
    raise ToolError("The scripts are missing. Install the server again: python scripts/install_server.py <server>")


def commands(names: list[str], workspace: Path) -> list[list[str]]:
    """Return what to run: one command for each script, in the order of the list above."""
    chosen = [name for name in TOOLS if name in names]
    pcb = [name for name in chosen if TOOLS[name][0] == PCB]
    folder = scripts()
    return [
        *([["bash", str(folder / ESP_IDF), str(workspace), *(["full"] if "esp-idf-full" in chosen else [])]] if {"esp-idf", "esp-idf-full"} & set(chosen) else []),
        *([["bash", str(folder / DOCKER)]] if "docker" in chosen else []),
        *([["bash", str(folder / HOST)]] if "host-tools" in chosen else []),
        *([["bash", str(folder / SNIFFER)]] if "wifi-sniffer" in chosen else []),
        *([[sys.executable, str(folder / LINUX_BOARD), str(workspace)]] if "linux-board" in chosen else []),
        *([["bash", str(folder / PCB), *pcb]] if pcb else []),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(prog=program("lnxdev-cli install"), description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", nargs="*", help="one or more names; without one, show them")
    arguments = parser.parse_args()
    show_command()
    if not arguments.name:
        print("\n".join(f"{name:12} {what}" for name, (_, what) in TOOLS.items()))
        return 0
    if unknown := [name for name in arguments.name if name not in TOOLS]:
        parser.error(f"unknown: {', '.join(unknown)}. Known: {', '.join(TOOLS)}")
    try:
        tools = load_tools_dir()
        if not tools or not tools.is_dir():
            raise ToolError("There is no folder mcp/tools. Install the server first.")
        workspace = tools.parents[1]
        for command in commands(arguments.name, workspace):
            if code := subprocess.run(command, env=os.environ | {"WORKSPACE": str(workspace)}).returncode:
                return code
    except ToolError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
