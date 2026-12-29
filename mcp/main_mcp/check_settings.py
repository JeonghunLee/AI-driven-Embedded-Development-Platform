"""The second part of lnxdev-cli config --check: are the devices in the settings, connected, and are the pipelines right?

It opens no device and changes nothing.
"""

from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry, cross_compilers, dockerfiles, load_config, load_ids, load_pipelines, load_projects, target_tools_dir
from main_mcp.mcp_status import is_board
from sub_mcp.equipment.usb import UsbAdapter, read_adapters

NEW, WRONG, FOUND, ABSENT = "Not in the settings", "Wrong", "Found", "Not installed"
LATER = "Not here yet"  # an image: the first build gets it


def in_wsl() -> bool:
    try:
        return "microsoft" in Path("/proc/sys/kernel/osrelease").read_text().lower()
    except OSError:
        return False


def settings_rows(is_known) -> list[tuple[str, str, str, str]]:
    """Return group, name, state, and description of each device, connection, and wrong pipeline."""
    from main_mcp.mcp_status import find_conflicts
    from pipeline_runner.server_info import equipment_row, interface_rows

    entries = load_config().devices
    rows, states = [], {}
    for name, entry in entries.items():
        if not is_board(entry):
            _, what, _, usb_id, _, state = equipment_row(name, entry, "")
            states[name] = state
            rows.append(("Instruments in the settings", name, state, f"{what}, {usb_id}" if usb_id != "-" else what))
    for name, entry in entries.items():
        if is_board(entry):
            for interface, _, through, _, state in interface_rows(name, entry, states):
                rows.append(("Boards in the settings", name, state, f"{interface}, {through}"))
    rows += [("Conflicts of the settings", name, WRONG, text) for name, text in find_conflicts(entries).items()]
    rows += [("Connected, but new", adapter.id, NEW, _describe(adapter)) for adapter in read_adapters() if not _is_used(adapter, entries, is_known)]
    projects = load_projects().names
    for project, paths in cross_compilers().items():
        file = f"target_tools/{project}.toml"
        if project not in projects:
            rows.append(("Cross compilers of the projects", project, WRONG, f"There is no project with this name. Rename or delete {file}"))
        for name, path in paths.items():
            if path.is_dir():
                row = FOUND, f"{name}, {path}"
            elif path.is_relative_to(target_tools_dir()):  # a new server does not have it yet
                row = ABSENT, f"{name}: lnxdev-cli install esp-idf" if name == "esp-idf" else f"{name}: install it in {path}, or correct {file}"
            else:
                row = WRONG, f"{path} does not exist. Correct {name} in {file}"
            rows.append(("Cross compilers of the projects", project, *row))
    rows += _docker_rows()
    rows += [("Pipelines", name, WRONG, reason) for name, reason in (load_pipelines()[1] | load_ids()[2]).items()]
    return rows


def _docker_rows() -> list[tuple[str, str, str, str]]:
    from sub_mcp.docker import docker_status

    if not (place := docker_status.folder()) or not dockerfiles(place):
        return []
    status = docker_status.read_status()
    if status.problem:
        return [("Docker", "docker", ABSENT, docker_status.describe_problem(status))]
    rows = [("Docker", entry.image, FOUND if entry.state == docker_status.READY else LATER, f"{entry.kind}, for {', '.join(entry.projects)}") for entry in status.images if entry.projects]
    return rows + [("Docker", "settings", WRONG, text) for text in status.findings]


def _describe(adapter: UsbAdapter) -> str:
    return adapter.chip or adapter.product or adapter.kind


def _is_used(adapter: UsbAdapter, entries: dict[str, DeviceEntry], is_known) -> bool:
    """Return whether an instrument or the USB-UART of a board describes this adapter."""
    ports = {Path(port).resolve() for port in adapter.ports}
    return bool(is_known(adapter, entries)) or any(entry.serial and Path(entry.serial).resolve() in ports for entry in entries.values())


def as_text(is_known) -> str:
    try:
        rows = settings_rows(is_known)
    except ToolError as exc:
        return f"Settings\n  [ ] {exc}"
    lines, group = [], ""
    for title, name, state, what in rows:
        if title != group:
            group = title
            lines += ["", title]
        good = state.startswith("Connected") or state.startswith("No hardware") or state == FOUND
        lines.append(f"  [{'x' if good else '-' if state in ('Not checked', ABSENT, LATER) else ' '}] {name:17} {state:20} {what}")
    if not rows:
        lines += ["", "Settings", "  No device is in the settings yet."]
    states = {state for _, _, state, _ in rows}
    if "Not connected" in states:
        lines += ["", "Not connected: check the cable and the power of the device."]
        if in_wsl():
            lines += ["  In WSL, a device has to be attached again after each restart. In Windows, the task \"Host Setup: Attach USB to WSL\", or:", "  usbipd list", "  usbipd attach --wsl --busid <id>"]
    if NEW in states:
        lines += ["", 'Not in the settings: lnxdev-cli config shows the entry, and lnxdev-cli config --write adds it']
    if WRONG in states:
        lines += ["", "Wrong: correct the file that the line names. The file of a pipeline is in mcp/pipeline_runner."]
    return "\n".join(lines[1:])
