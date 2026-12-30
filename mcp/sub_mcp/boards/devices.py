"""Shared devices: locks, serial ports, virtual boards, and power. Used by the MCP server and by the commands.

A pipeline uses its board directly in its own process. A board that an agent has reserved with lock_device belongs to
a Target Board MCP, a process that the Main MCP starts for it. board_job() finds the right one. The Main MCP keeps
all other processes away from the devices.
"""

import json
import re
import shlex
import tempfile
import threading
import time
import uuid
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry, CiId, PipelineConfig, PipelineStep, board_of_today, bus_bytes, find_ci, has_connection, load_config, load_pipelines, load_projects, load_result_dir
from main_mcp.channels import device_of
from main_mcp.locks import DeviceBusy, Holder, LockManager, hardware_of, main_client, when_free
from main_mcp.main_mcp import STOPS, shared
from main_mcp.board_channels import NO_BOARD
from main_mcp.mcp_status import BUILD, DEBUG, PROFILING, device_mcp, is_board
from main_mcp.sub_mcp import ask
from pipeline_runner.result_folders import board_of, board_of_job
from pipeline_runner.pipeline import NotAvailable, PipelineRuns
from sub_mcp.boards.console import log_in
from sub_mcp.boards.qemu import ESP32, QemuTarget, read_firmware
from sub_mcp.boards.ssh import run_ssh_command
from sub_mcp.boards.uart import KEEP_LIMIT, SharedUart, Uart, open_serial
from sub_mcp.debug.cortex_m import to_hex
from sub_mcp.debug import esptool, openocd
from sub_mcp.debug.elf import checksum
from sub_mcp.debug.gdb import run_gdb
from sub_mcp.equipment import digilent_bus
from sub_mcp.equipment.capture_files import important_part, save_capture
from sub_mcp.equipment.digilent import Digilent, Trigger, describe
from sub_mcp.equipment.logic2 import HILLogic2Controller
from sub_mcp.equipment.logic_capture import SaleaeCapture
from sub_mcp.equipment.scpi import PowerSupply, Scpi
from sub_mcp.profiling import kernel_state
from sub_mcp.profiling.kernel_log import COMMAND, CONSOLE_COMMAND, KernelMessage, parse

JOB_LOCK_SECONDS = 86400  # a job releases the device when it ends
PROJECT_WAIT_SECONDS = 600  # a script that builds in a project which nobody could know at its start

# Running virtual boards, open serial ports, and opened Digilent devices, guarded by the device locks.
boards: dict[str, QemuTarget] = {}
ports: dict[str, Uart] = {}
_shared: dict[str, SharedUart] = {}  # the UART of a virtual ESP32 while tests use it
scopes: dict[str, Digilent] = {}
_begin: dict[str, int] = {}  # where the UART output of the current run begins
_earlier: dict[str, str] = {}  # UART output of the current run from before the port was given to a test
_in_sub_mcp: set[str] = set()  # boards that a Target Board MCP works on for this process


def _stop_board(device: str) -> None:
    if board := boards.pop(device, None):
        board.stop()


def _close_port(device: str) -> None:
    if port := ports.pop(device, None):
        port.close()


def disconnect(device: str) -> None:
    _in_sub_mcp.discard(device)
    _begin.pop(device, None)
    _earlier.pop(device, None)
    _stop_board(device)
    _close_port(device)
    if scope := scopes.pop(device, None):
        scope.close()


locks = LockManager(on_release=disconnect)


def find_device(device: str) -> DeviceEntry:
    config = load_config()
    if device not in config.devices:
        if (today := board_of_today(device, config.devices)) in config.devices:  # only named: a lock and its device must have the same name
            raise ToolError(f"{device} is now {today}.")
        raise ToolError(f"Unknown device {device!r}. Use get_devices to list the devices.")
    return config.devices[device]


def _project(directory: Path) -> Path:
    """Return the folder of the Git repository that a directory belongs to."""
    return next((folder for folder in (directory, *directory.parents) if (folder / ".git").exists()), directory)


def project_name(directory: Path) -> str:
    """Return the name of the project of this directory at the Main MCP."""
    return f"project/{_project(directory)}"


def source_name_of(ci: CiId) -> str:
    """Return what a CI_ID reserves: its own build folder, or the whole project if it does not name one.

    Who reserves the project also gets all build folders in it, see hardware_of. So other builds go on beside this one, but
    no agent, patch, or step without a CI_ID changes the source meanwhile.
    """
    return f"{project_name(ci.directory)}#{ci.directory.relative_to(_project(ci.directory)) / ci.build_folder}" if ci.build_folder else project_name(ci.directory)


def lock_name(name: str) -> str:
    """Return the name of a device, a project, or an issue at the Main MCP. A project is the folder that a pipeline works in, and a channel is its board."""
    if name.startswith("IF-"):
        return device_of(name, load_config().devices)
    if name not in load_config().devices:
        if issue := re.fullmatch(r"issue-([1-9]\d*)", name):
            return f"issue/{issue[1]}"
        projects = {folder for config in load_pipelines()[0].values() if (folder := _project(config.directory)).name == name}
        if name in (known := load_projects()).names:  # also one that no pipeline builds yet
            projects.add(_project(known.find(name)))
        if len(projects) == 1:
            return f"project/{projects.pop()}"
        if projects:
            raise ToolError(f"There are several projects with the name {name}: {', '.join(sorted(map(str, projects)))}.")
    return name


def projects_of(config: PipelineConfig) -> list[str]:
    """Return the projects that a run builds in or flashes from, by their names at the Main MCP. A CI_ID with a build folder takes only this.

    Only one job at a time does this in a project or build folder, else a board could get the firmware of another job. Tests alone need
    no project, and a CD_ID needs none either: it takes a build that CI has kept.
    """
    names = [project_name(config.directory)] if config.build or config.deploy or (config.firmware and not config.script) else []
    for line in config.script.splitlines():
        if not (step := re.match(r"\s*step\s+([\w.-]+)(\s.*)?$", line.partition(" #")[0])):
            continue
        name, options = step[1], step[2] or ""
        if ci := re.search(r"\s--ci[ =]+[\"']?(CI-[A-Z0-9-]+)", options):
            try:
                names.append(source_name_of(find_ci(ci[1])))
            except ToolError:
                pass  # the step tells what is wrong
        elif re.fullmatch(r"(build|deploy|flash)(\..+)?", name) and not re.search(r"\s--c[id]\b", options):
            names.append(project_name(config.directory))
    return list(dict.fromkeys(names))


def id_name(work_id: str) -> str:
    """Return the name of a CI_ID or CD_ID at the Main MCP. The same ID never runs twice at the same time, also not for one agent."""
    return f"id/{work_id}"


def reserve_project(name: str, agent: str, purpose: str, timeout_seconds: int) -> Holder:
    """Reserve a project for an agent, or extend it. A run of the same agent that still builds there comes first."""
    if locks.held(name) and not locks.held_by_agent(name):
        raise DeviceBusy(f"A run of this connection still builds in {Path(name).name}. Wait for its end.")
    return locks.acquire(name, agent, purpose, timeout_seconds)


def check_project(directory: Path, config: PipelineConfig | None = None) -> None:
    """Refuse to work in a project that another agent has reserved. With config, only what this build needs: a CI_ID can have a build folder of its own."""
    wanted = set(projects_of(config)) if config else {project_name(directory)}
    for claim in main_client().status():
        if shared(claim.hardware(), wanted) and claim.command != STOPS and not locks.held(claim.resource):  # a command stops for an agent
            raise ToolError(f"The project {_project(directory).name} is reserved by {claim.agent} for {claim.purpose!r} until {claim.expires_at}. Only one agent works in a project at a time.")


def connected_uart(device: str) -> Uart:
    if device not in ports and find_device(device).serial:
        _open_port(device)  # a test had the port, and it could not be opened again after it
    return ports[device] if device in ports else running_board(device).uart


def running_board(device: str) -> QemuTarget:
    if device not in boards:
        entry = find_device(device)
        if entry.target is None:
            raise ToolError(f"{device} does not support this. It needs openocd in target_boards.toml, or target for a virtual board. With esptool, only flash, reset, and UART work.")
        raise ToolError(f"{device} has no firmware. Call flash_firmware first.")
    return boards[device]


def lock_for(
    device: str, agent: str, purpose: str, timeout_seconds: int, job: object | None = None, sub_mcp: bool = False
) -> Holder:
    """Lock a device or extend its lock, and open its serial port. With sub_mcp, a Target Board MCP works on it."""
    entry = find_device(device)
    known = locks.held(device)  # then its connection stays where it is
    holder = locks.acquire(device, agent, purpose, timeout_seconds, job)
    if sub_mcp and not known and main_client().same_account():
        _in_sub_mcp.add(device)
    if entry.serial:
        try:
            board_job(device, "connect")
        except ToolError:
            locks.release(device, job_too=True)
            raise
    return holder


def board_job(device: str, action: str, **arguments: object) -> Any:
    """Do one of the BOARD_ACTIONS on a locked board, in this process or in its Target Board MCP."""
    if device not in _in_sub_mcp:
        return BOARD_ACTIONS[action](device, **arguments)
    with locks.holding(device):
        pass
    sub_mcp = {"board": device, "equipment": not is_board(find_device(device))}
    response = ask(sub_mcp, {"action": action, "arguments": arguments})
    if response is None:
        name = device_mcp(device, find_device(device))
        raise ToolError(f"The {name} ended during {action!r}. Check the state of the device.")
    if "error" in response:
        raise (NotAvailable if response.get("not_available") else ToolError)(response["error"])
    return response["result"]


def _connect(device: str) -> None:
    with locks.holding(device):
        _open_port(device)


def _open_port(device: str) -> None:
    """For a caller that holds the lock already."""
    entry = find_device(device)
    if device in ports and ports[device].closed:
        _close_port(device)  # it was unplugged
    if device not in ports:
        ports[device] = open_serial(entry.serial, entry.baudrate)


def _free_uart(device: str) -> None:
    """Close the serial port, so that a test can open it. The next action opens it again."""
    with locks.holding(device):
        _keep_log_and_close(device)


def _keep_log_and_close(device: str) -> None:
    """For a caller that holds the lock already."""
    if port := ports.get(device):
        _earlier[device] = (_earlier.get(device, "") + port.text(_begin.get(device, 0)))[-KEEP_LIMIT:]
        _close_port(device)
        _begin[device] = 0  # the next port starts to count again


def _share_uart(device: str) -> str:
    """Let a test program talk to the firmware on a virtual ESP32. Return the address of its UART."""
    _end_share(device)
    with locks.holding(device):
        uart = running_board(device).uart

    def write(data: bytes) -> None:
        with locks.holding(device):
            uart.write(data)

    _shared[device] = SharedUart(uart, write)
    return _shared[device].path


def _end_share(device: str) -> None:
    if share := _shared.pop(device, None):
        share.close()


def _flash(device: str, firmware: str, speed_khz: int = 0) -> None:
    entry = find_device(device)
    if entry.target is None and not entry.openocd and not entry.esptool:
        raise ToolError(f"{device} has neither target, openocd, nor esptool in target_boards.toml, so it cannot be flashed.")
    with locks.holding(device):
        if entry.openocd:
            openocd.flash(entry.openocd, Path(firmware), lambda: _new_log(device), speed_khz)
            return
        if entry.esptool:
            with _esptool_uses_port(device):
                esptool.flash(entry.serial, entry.esptool, Path(firmware))
            return
        _stop_board(device)
        _begin[device] = 0  # the virtual board is new
        boards[device] = QemuTarget(Path(firmware), entry.target)


def _other_firmware(device: str, firmware: str) -> str:
    """Return why the firmware on the board is not this file, or "" if it is the same or if nobody can know it."""
    entry = find_device(device)
    with locks.holding(device):
        try:
            if entry.openocd:
                return openocd.other_firmware(entry.openocd, Path(firmware), lambda: _new_log(device))
            if entry.esptool:
                with _esptool_uses_port(device):
                    return esptool.other_firmware(entry.serial, entry.esptool, Path(firmware))
            if entry.target is None:
                return ""  # flashed by a command of the pipeline
            return "" if running_board(device).firmware_checksum == checksum(read_firmware(Path(firmware), entry.target)) else "The virtual board runs another firmware."
        except ToolError as exc:
            return str(exc)


@contextmanager
def _esptool_uses_port(device: str) -> Iterator[None]:
    """Close the serial port for esptool. Afterwards open it again and restart the board, also when esptool has failed."""
    _keep_log_and_close(device)
    try:
        yield
    finally:
        _open_port(device)
        _restart_through_uart(device)


def _restart_through_uart(device: str) -> None:
    ports[device].hold_reset(True)
    _new_log(device)
    ports[device].hold_reset(False)


def _new_log(device: str) -> None:
    """Forget what a real board has sent before its firmware starts again."""
    if port := ports.get(device):
        time.sleep(0.05)  # the last bytes are still on the way
        port.clear()
        _begin[device] = port.position


def _reset(device: str) -> None:
    entry = find_device(device)
    with locks.holding(device):
        if entry.openocd:
            openocd.reset(entry.openocd, lambda: _new_log(device))
            return
        if entry.esptool:
            _open_port(device)
            _restart_through_uart(device)
            return
        running_board(device).reset()


def _read_uart(device: str, wait_for: str | None = None, timeout_seconds: float = 0) -> dict:
    with locks.holding(device):
        uart = connected_uart(device)
    text, truncated = uart.read_log(wait_for, timeout_seconds)
    return {"text": text, "truncated": truncated, "running": not uart.closed}


def _write_uart(device: str, text: str) -> None:
    with locks.holding(device):
        connected_uart(device).write(text.encode())


def _parse_address(text: str) -> int:
    try:
        address = int(text, 16) if text.startswith("0x") else -1
    except ValueError:
        address = -1
    if not 0 <= address <= 0xFFFFFFFC or address % 4:
        raise ToolError(f"{text!r} is neither a core register nor a word-aligned address such as 0x40004004.")
    return address


def _read_register(device: str, name: str) -> str:
    probe = find_device(device).openocd
    with locks.holding(device):
        if probe:
            return openocd.read_register(probe, name, None if name in openocd.CORE else _parse_address(name))
        board = running_board(device)
        registers = board.read_registers()
        return to_hex(registers[name] if name in registers else board.read_word(_parse_address(name)))


def _crash_dump(device: str) -> dict:
    probe = find_device(device).openocd
    with locks.holding(device):
        if probe:
            return asdict(openocd.crash_dump(probe))
        return asdict(running_board(device).crash_dump())


def _debug(device: str, firmware: str, commands: list[str], timeout_seconds: float) -> tuple[str, bool]:
    """Run GDB commands and return their output and whether the time ran out."""
    entry = find_device(device)
    with locks.holding(device):
        if entry.gdb:
            return run_gdb(entry.gdb, Path(firmware), commands, timeout_seconds)
        if entry.openocd:
            with tempfile.TemporaryDirectory(prefix="openocd-") as folder:
                address = openocd.gdb_address(entry.openocd, f"{folder}/log")
                return run_gdb(address, Path(firmware), commands, timeout_seconds)
        board = running_board(device)
        result = run_gdb(board.gdb_address, Path(firmware), commands, timeout_seconds)
        if board.running:
            board.resume()
        return result


def _profile(device: str, seconds: float, firmware: str | None = None) -> list[tuple[float, str]]:
    """Return the share of time in percent of each function, on all processors of the board together."""
    probe = find_device(device).openocd
    if probe and not firmware:
        raise ToolError(f"Name the ELF file of the firmware that runs on {device}, for the names of its functions.")
    with locks.holding(device):
        if probe:
            samples = sum(openocd.profile(probe, Path(firmware), seconds).values(), Counter())
        else:
            samples = running_board(device).profile(seconds)
    total = samples.total()
    return [(round(100 * count / total, 1), name) for name, count in samples.most_common()]


def run_uart_command(device: str, command: list[str], timeout_seconds: float) -> tuple[int, str]:
    """Run a command in the shell on the serial console and return its exit code and output."""
    with locks.holding(device):
        uart = connected_uart(device)
    if login := find_device(device).console_login:
        log_in(uart, login["user"], login.get("password_file", ""))
    mark = f"ldm-{uuid.uuid4().hex[:12]}"
    # The console echoes this line. There the marks are followed by a space or a quote, so only the output matches.
    line = f"printf '%s:start\\n' {mark}; {shlex.join(command)}; printf '\\n%s:end:%d\\n' {mark} $?\n"
    pattern = re.compile(rf"{mark}:start\r*\n(.*?)\r*\n{mark}:end:(\d+)\r*\n".encode(), re.DOTALL)
    received = uart.exchange(line.encode(), f"{mark}:end:".encode(), pattern, timeout_seconds)
    match = pattern.search(received)
    if match:
        return int(match[2]), re.sub(r"\r+\n", "\n", match[1].decode(errors="replace"))
    if not uart.closed:
        uart.write(b"\x03")  # stop the command, so that the console can be used again
    reason = "did not end." if f"{mark}:start".encode() in received else "did not start; is a shell open on the console?"
    text = received.decode(errors="replace").strip()
    raise ToolError(f"The command {reason} Waited {timeout_seconds:g} seconds. Received: {text[-2000:] or 'nothing'}")


def switch_power(device: str, step: PipelineStep) -> tuple[str, str]:
    """Switch or measure the power of a board. Return why it failed, or "", and the log."""
    entry = find_device(device)
    if entry.target:
        if step.power != "cycle":
            raise NotAvailable("A virtual board has no power supply.")
        with locks.holding(device):
            board = running_board(device)
            board.reset()
        return _wait_for_output(board.uart, 0, step, lambda: "")
    if entry.power is None:
        if step.power == "measure":
            raise NotAvailable(f"No power supply is connected to {device}.")
        raise ToolError(f"{device} has no power supply in the configuration, so its power cannot be switched.")

    with locks.holding(device):
        uart = connected_uart(device) if step.expect else None  # before the power changes
    supply_entry = find_device(entry.power.supply)
    with Scpi(supply_entry.scpi, supply_entry.baudrate) as connection:
        supply = PowerSupply(connection, entry.power.channel)
        log: list[str] = []
        if step.power in ("cycle", "off"):
            supply.switch(on=False)
            log.append("Output off.")
        if step.power == "off":
            return "", "\n".join(log)
        if step.power == "cycle":
            time.sleep(step.off_seconds)
        since = uart.position if uart else 0
        if step.power in ("cycle", "on"):
            supply.switch(on=True)
            log.append("Output on.")

        over_limit = 0

        def measure() -> str:
            nonlocal over_limit
            voltage, current = supply.measure()
            log.append(f"voltage: {voltage:g} V, current: {current:g} A")
            over_limit = over_limit + 1 if current > entry.power.max_current else 0
            if over_limit < 2:  # a single high value can be the inrush current
                return ""
            supply.switch(on=False)
            log.append("Output off.")
            return f"The current of {current:g} A is above the limit of {entry.power.max_current:g} A. Switched off."

        failure = ""
        if uart:
            failure, text = _wait_for_output(uart, since, step, measure)
            log += ["", text]
        if not failure:
            for _ in range(3):  # the last values are those that are checked
                time.sleep(0.2)
                if failure := measure():
                    break
        return failure, "\n".join(log)


def _wait_for_output(uart: Uart, since: int, step: PipelineStep, poll: Callable[[], str]) -> tuple[str, str]:
    """Wait for the text that a board prints after power on. poll() returns why to stop earlier."""
    if not step.expect:
        return "", "The board was reset."
    deadline = time.monotonic() + step.timeout_seconds
    failure = f"{step.expect!r} did not appear on the UART within {step.timeout_seconds:g} seconds."
    while time.monotonic() < deadline and not uart.closed:
        if stopped := poll():
            failure = stopped
            break
        uart.read_log(step.expect, min(0.2, max(0.0, deadline - time.monotonic())), since)
        if uart.contains(step.expect, since):
            failure = ""
            break
    return failure, uart.text(since)


def _measure_supply(device: str, channel: int | None) -> tuple[float, float]:
    entry = find_device(device)
    with locks.holding(device), Scpi(entry.scpi, entry.baudrate) as connection:
        return PowerSupply(connection, channel).measure()


def _measure_voltage(device: str, channel: int | None = None) -> dict:
    entry = find_device(device)
    if entry.scpi:
        voltage, _ = _measure_supply(device, channel)
        return {"volts": voltage, "minimum": None, "maximum": None, "out_of_range": False}
    channel = channel or 1
    # 100 ms are full periods of 50 Hz and of 60 Hz, so that mains hum does not change the mean.
    rate, [values] = _capture(device, [channel], 80_000, 8000, 50)
    result = describe(channel, values, rate, 50)
    return {
        "volts": result.mean, "minimum": result.minimum, "maximum": result.maximum, "out_of_range": result.out_of_range
    }  # fmt: skip


def _measure_current(device: str, channel: int | None = None) -> float:
    if not find_device(device).scpi:
        raise ToolError(f"{device} cannot measure a current. Only instruments with scpi can.")
    return _measure_supply(device, channel)[1]


def _capture(device: str, channels: list[int], sample_rate: float, samples: int, range_volts: int,
             trigger: Trigger | None = None) -> tuple[float, list[list[float]]]:  # fmt: skip
    entry = find_device(device)
    if not entry.digilent:
        raise ToolError(f"{device} is not an instrument that this tool can use. See digilent in test_equipments.digilent.toml.")
    with locks.holding(device):
        return _opened_digilent(device, entry).capture(channels, sample_rate, samples, range_volts, trigger)


def _opened_digilent(device: str, entry: DeviceEntry) -> Digilent:
    if device in scopes and scopes[device].failed:
        scopes.pop(device).close()
    if device not in scopes:
        scopes[device] = Digilent(entry.digilent)  # stays open until the device is released
    return scopes[device]


def _measure_value(device: str) -> float:
    """Ask an SCPI instrument the question in its settings, for example the voltage of a multimeter."""
    entry = find_device(device)
    if not entry.query:
        raise ToolError(f'{device} needs scpi and a query such as "MEAS:VOLT:DC?" in test_equipments.<name>.toml.')
    with locks.holding(device), Scpi(entry.scpi, entry.baudrate) as connection:
        answer = connection.query(entry.query)
    try:
        value = float(answer.split(",")[0])
    except ValueError:
        raise ToolError(f"{device} answered {answer[:100]!r} instead of a number.") from None
    if not abs(value) < 9.9e37:  # SCPI has this number for "overload", and another one for "no number"
        raise ToolError(f"{device} is out of its range, or its input is open.")
    return value


@contextmanager
def _logic2(device: str, entry: DeviceEntry) -> Iterator[HILLogic2Controller]:
    analyzer = HILLogic2Controller(device, entry)
    try:
        analyzer.connect()
        try:
            yield analyzer
        finally:
            analyzer.disconnect()
    except ToolError:
        raise
    except Exception as exc:  # Logic 2 has many errors of its own
        raise ToolError(f"{device}: {exc}") from exc


def _record_logic(device: str, digital: list[int], analog: list[int], seconds: float | None) -> tuple[float, SaleaeCapture]:
    entry = find_device(device)
    if entry.logic2:
        entry = replace(entry, capture_seconds=seconds or entry.capture_seconds)
        with locks.holding(device), _logic2(device, entry) as analyzer:
            return entry.sample_rate if digital else entry.analog_sample_rate, analyzer.capture(digital, analog)
    if not entry.digilent:
        raise ToolError(f"{device} cannot record logic signals. It needs logic2 or digilent in test_equipments.<name>.toml.")
    if analog:
        raise ToolError(f"Use capture_waveform for the voltages of {device}.")
    with locks.holding(device):
        return _opened_digilent(device, entry).capture_logic(digital, seconds or 0.01)


def record_logic(device: str, digital: list[int], analog: list[int], seconds: float | None) -> dict:
    """Check the recording settings and capture logic on a locked instrument."""
    if not digital and not analog or len(set(digital)) != len(digital) or len(set(analog)) != len(analog):
        raise ToolError("Name at least one channel, and each one once.")
    if any(not 0 <= channel <= 15 for channel in (*digital, *analog)):
        raise ToolError("Use logic channels from 0 to 15.")
    if seconds is not None and not 0 < seconds <= 30:
        raise ToolError("The logic recording must last more than 0 and at most 30 seconds.")
    return board_job(device, "capture_logic", digital=digital, analog=analog, seconds=seconds)


def _capture_logic(device: str, digital: list[int], analog: list[int], seconds: float | None = None) -> dict:
    rate, capture = _record_logic(device, digital, analog, seconds)
    files: dict[str, str | None] = {"svg": None, "vcd": None, "analog_svg": None}
    if results := load_result_dir():
        now = datetime.now()
        base = results / board_of(device) / "captures" / f"{now:%Y%m%d-%H%M%S-%f}-{device}"
        title = f"{device}, {now:%Y-%m-%d %H:%M:%S}"
        texts = {}
        if digital:
            waves = capture.digital_waves(title)
            texts |= {"svg": (f"{base}.svg", waves.svg), "vcd": (f"{base}.vcd", waves.vcd)}
        if analog:
            texts["analog_svg"] = (f"{base}-analog.svg", capture.analog_waves(title).svg)
        try:
            base.parent.mkdir(parents=True, exist_ok=True)
            for key, (name, text) in texts.items():
                Path(name).write_text(text, encoding="utf-8")
                files[key] = name
        except OSError as exc:
            raise ToolError(f"Cannot write {base}: {exc.strerror}") from exc
    return {**files, "seconds": capture.seconds, "sample_rate": rate, "values": capture.metrics()}


# The names of a protocol in Logic 2, and of its signals there.
PROTOCOLS = {
    "uart": ("Async Serial", {"data": "Input Channel"}, {"data"}),
    "spi": ("SPI", {"mosi": "MOSI", "miso": "MISO", "clock": "Clock", "enable": "Enable"}, {"clock"}),
    "i2c": ("I2C", {"sda": "SDA", "scl": "SCL"}, {"sda", "scl"}),
}


def _decode_protocol(device: str, protocol: str, signals: dict[str, int], baudrate: int, seconds: float | None = None) -> list[dict]:
    name, known, needed = PROTOCOLS[protocol]
    if signals.keys() - known.keys() or needed - signals.keys():
        raise ToolError(f"{protocol} has the signals {', '.join(known)}, and needs {', '.join(sorted(needed))}.")
    entry = find_device(device)
    if not entry.logic2:
        raise ToolError(f"{device} cannot decode a protocol. Only a Saleae with logic2 can.")
    settings: dict[str, object] = {known[signal]: channel for signal, channel in signals.items()}
    if protocol == "uart":
        settings["Bit Rate (Bits/s)"] = baudrate
    entry = replace(entry, capture_seconds=seconds or entry.capture_seconds)
    with locks.holding(device), _logic2(device, entry) as analyzer:
        return analyzer.decode(name, settings, sorted(set(signals.values())))


def _measure(device: str, channels: list[str]) -> dict[str, float]:
    """Return what an instrument measures now, for a step of a pipeline. The names are those of its limits."""
    entry = find_device(device)
    if entry.query:
        return {"value": _measure_value(device)}
    if channels and all(re.fullmatch(r"[DA]\d+", channel) for channel in channels):
        numbers = {kind: [int(channel[1:]) for channel in channels if channel[0] == kind] for kind in "DA"}
        return _record_logic(device, numbers["D"], numbers["A"], None)[1].metrics()
    if wrong := [channel for channel in channels if not re.fullmatch(r"[1-9]\d?", channel)]:
        raise ToolError(f"{wrong[0]!r} is not a channel such as 1 for a voltage, or D0 or A0 for a logic analyzer.")
    if entry.logic2:
        raise ToolError(f"{device} needs channels such as D0 or A0.")
    found: dict[str, float] = {}
    for channel in channels or [None]:
        end = f"_{channel}" if len(channels) > 1 else ""
        number = channel and int(channel)
        if entry.scpi:
            found[f"volts{end}"], found[f"amperes{end}"] = _measure_supply(device, number)
        else:
            voltage = _measure_voltage(device, number)
            found |= {f"volts{end}": voltage["volts"], f"volts_min{end}": voltage["minimum"], f"volts_max{end}": voltage["maximum"]}
    return found


def _transfer(device: str, step: dict) -> tuple[str, str]:
    """Send on SPI or I2C. Return why the answer is wrong, or "", and the log."""
    entry, step = find_device(device), PipelineStep(**step)
    if not entry.digilent:
        raise ToolError(f"{device} cannot send on SPI or I2C. Only a Digilent device can.")
    pins = [int(channel[1:]) for channel in step.channels]
    if not entry.allow_outputs:
        raise ToolError(f"This step drives the pins {', '.join(step.channels)} of {device} with 3.3 V. Check the wires, then set allow_outputs = true for it.")
    if locked := [f"DIO{pin}: {entry.input_only_pins[f'DIO{pin}']}" for pin in pins if f"DIO{pin}" in entry.input_only_pins]:
        raise ToolError(f"{device} must not drive {locked[0]}.")
    sent = bus_bytes(step.send) if step.send else b""
    with locks.holding(device):
        try:
            scope = _opened_digilent(device, entry)
            if step.spi:
                received = digilent_bus.spi(scope, *pins, sent, step.hertz)
            else:
                received = digilent_bus.i2c(scope, *pins, int(step.address, 16), sent, step.read, step.hertz)
        finally:
            if device in scopes:  # nothing stays driven until the next step
                scopes.pop(device).close()
    log = f"sent: {sent.hex(' ') or '-'}\nreceived: {received.hex(' ') or '-'}\n"
    log += "".join(f"byte_{index} = {value}\n" for index, value in enumerate(received))
    if step.expect and bus_bytes(step.expect) not in received:
        return f"Received {received.hex(' ') or 'nothing'}, expected {bus_bytes(step.expect).hex(' ')}.", log
    return "", log


def record_waveform(
    device: str,
    channels: list[int],
    sample_rate: float,
    samples: int,
    range_volts: int,
    trigger_level: float | None = None,
    trigger_edge: str = "rising",
    trigger_channel: int | None = None,
    trigger_timeout_seconds: float = 5,
) -> dict:
    """Check the recording settings and capture a waveform on a locked instrument."""
    if not 1 <= len(channels) <= 4 or any(channel < 1 for channel in channels):
        raise ToolError("Name one to four positive channel numbers.")
    if len(set(channels)) != len(channels):
        raise ToolError("Name each channel once.")
    if not 0 < sample_rate < float("inf"):
        raise ToolError("The sample rate must be a positive, finite number.")
    if not 16 <= samples <= 65536:
        raise ToolError("Use 16 to 65536 samples.")
    if samples / sample_rate > 15:
        raise ToolError("The recording may last at most 15 seconds. Use fewer samples or a higher sample rate.")
    trigger = None
    if trigger_level is not None:
        if not -25 <= trigger_level <= 25:
            raise ToolError("The trigger level must be between -25 V and 25 V.")
        channel = channels[0] if trigger_channel is None else trigger_channel
        if channel not in channels:
            raise ToolError("trigger_channel must be one of channels.")
        trigger = {
            "channel": channel, "level": trigger_level, "edge": trigger_edge,
            "timeout_seconds": trigger_timeout_seconds,
        }  # fmt: skip
    return board_job(
        device, "capture_waveform", channels=channels, sample_rate=sample_rate, samples=samples,
        range_volts=range_volts, trigger=trigger,
    )  # fmt: skip


def _capture_waveform(device: str, channels: list[int], sample_rate: float, samples: int, range_volts: int,
                      trigger: dict | None = None) -> dict:  # fmt: skip
    rate, columns = _capture(device, channels, sample_rate, samples, range_volts, trigger and Trigger(**trigger))
    described = [describe(channel, values, rate, range_volts) for channel, values in zip(channels, columns)]
    files: dict[str, str] = {}
    if results := load_result_dir():
        now = datetime.now()
        part = important_part(columns, [entry.frequency_hz for entry in described], rate, 0.01 * range_volts)
        base = results / board_of(device) / "captures" / f"{now:%Y%m%d-%H%M%S-%f}-{device}"
        try:
            files = save_capture(base, f"{device}, {now:%Y-%m-%d %H:%M:%S}", channels, rate, columns, part)
        except OSError as exc:
            raise ToolError(f"Cannot write {base}: {exc.strerror}") from exc
    return {"file": files.get("csv"), "svg": files.get("svg"), "mat": files.get("mat"),
            "vcd": files.get("vcd"), "sample_rate": rate, "samples": samples,
            "channels": [asdict(entry) for entry in described]}  # fmt: skip


def other_devices(config: PipelineConfig) -> list[str]:
    """Return the instruments that a pipeline uses besides its board."""
    steps = [*config.test, *config.check]
    names = [*config.uses, *(name for step in steps for name in step.uses)]
    if config.device and (config.script or any(step.power for step in steps)):  # a script can always use the power
        entry = find_device(config.device)
        if entry.power:
            names.append(entry.power.supply)
    names += [power.supply for name in config.uses if (power := find_device(name).power)]
    return [name for name in dict.fromkeys(names) if name != config.device]


def run_name(config: PipelineConfig) -> str:
    """Return the name of a run at the Main MCP. The slash keeps it apart from the devices. Different tests have different names, so they run at the same time."""
    board = f" on {config.board_id}" if config.board_id not in ("", NO_BOARD) else ""
    test = f", {config.variables.get('TEST_ID', '')} {config.variables.get('FIXTURE_MODE', '')}{board}" if config.kind == "test" else ""
    return f"{config.kind}/{config.name} in {config.directory}{test}"


def resources_of(config: PipelineConfig) -> set[str]:
    """Return everything that a run has to get from the Main MCP before it starts."""
    names = [*([config.device] if config.device else []), *other_devices(config), *projects_of(config)]
    return {run_name(config), *map(id_name, work_of(config)), *names, *(other for name in names for other in hardware_of(name))}


def channels_of_board(name: str) -> list[str]:
    """Return the name of each channel of a board or an instrument, for example of a CD_ID."""
    return sorted(other for other in hardware_of(name) if other.startswith("IF-"))


def channels_of(config: PipelineConfig) -> list[str]:
    """Return the name of each channel that a pipeline, a CD_ID, or a test uses, real ones and simulated ones. The Main MCP reserves the real ones before the start."""
    from main_mcp.channels import channel_of_mock  # it needs the boards

    mock = config.kind == "test" and config.variables.get("FIXTURE_MODE") == "mock"
    found = [one.id for one in channel_of_mock(config.variables.get("TEST_ID", ""))] if mock else []
    return found + sorted(name for name in resources_of(config) if name.startswith("IF-"))


def work_of(config: PipelineConfig) -> list[str]:
    """Return each CI_ID and CD_ID of a run. They have no channel: the ID, with its target board and number, is reserved itself."""
    script = re.sub(r"^\s*#.*$", "", config.script, flags=re.MULTILINE)
    return list(dict.fromkeys(re.findall(r"\bC[ID]-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}\b", script)))


def used_mcps(config: PipelineConfig) -> list[str]:
    """Return the Sub MCPs that belong to a pipeline."""
    steps = [*config.test, *config.check]
    names = []
    if config.build or "step build" in config.script or (not config.device and config.kind == "pipeline"):  # without a board, tests are unit tests or simulations
        names.append(BUILD)
    if "--profile" in config.script or any(step.profile_seconds for step in steps):
        names.append(PROFILING)
    if "--gdb" in config.script or any(step.gdb for step in steps):
        names.append(DEBUG)
    devices = ([config.device] if config.device else []) + other_devices(config)
    return names + [device_mcp(name, find_device(name)) for name in devices]


def uses_hardware(config: PipelineConfig) -> bool:
    """Return whether a pipeline uses anything real, so that the user has to approve it."""
    if other_devices(config):
        return True
    return config.device is not None and find_device(config.device).target is None


def board_label(config: PipelineConfig) -> str:
    """Every report tells apart virtual (MOCK) and real (HIL) boards."""
    if config.kind == "test" and config.board_id not in ("", NO_BOARD):
        return f"{config.variables['FIXTURE_MODE'].upper()} {config.board_id}"
    if config.device is None and (mode := config.variables.get("FIXTURE_MODE")):
        return " ".join([mode.upper(), *(config.uses if mode == "hil" else [])])
    if config.device is None:
        return " ".join(["HIL", *others]) if (others := other_devices(config)) else NO_BOARD
    return f"{'MOCK' if find_device(config.device).target else 'HIL'} {config.device}"


def tested_hardware(config: PipelineConfig) -> tuple[str, str]:
    """Return the target board and the instruments of a run, for its report. A board counts too if it is only connected."""
    entries = load_config().devices
    names = [*([config.device] if config.device else []), *other_devices(config)]
    boards = [f"{name} (virtual)" if entries[name].target else name for name in names if is_board(entries[name])]
    instruments = [name for name in names if not is_board(entries[name])]
    if not boards:
        boards = [f"{name}, connected to {used}" for used in instruments for name, entry in entries.items() if used in entry.equipments and has_connection(entry)]  # a board that only measures is the instrument
    imitated = config.variables.get("FIXTURE_MODE") == "mock"
    if not boards and config.kind in ("test", "pipeline"):  # each of them has a BOARD_ID; a build has none
        boards = [config.board if config.board == NO_BOARD else f"{config.board} (mock)"]
    return ", ".join(boards) or "none", ", ".join(instruments) or ("imitated (mock)" if imitated else "none")


def _begin_run(device: str) -> None:
    """Output of an earlier run must not let a test of this run pass."""
    with locks.holding(device):
        _earlier.pop(device, None)
        has_uart = device in ports or device in boards
        _begin[device] = connected_uart(device).position if has_uart else 0


def _add_to_uart_log(device: str, text: str) -> None:
    """Add what a test has read from the port, before the output that comes now."""
    with locks.holding(device):
        _earlier[device] = (_earlier.get(device, "") + text)[-KEEP_LIMIT:]


def _uart_of_run(device: str) -> str:
    """Return the output of the current run, or "" without a UART."""
    with locks.holding(device):
        if device not in ports and device not in boards:
            return _earlier.get(device, "")
        uart, since = connected_uart(device), _begin.get(device, 0)
        missing = f"[{lost} older bytes were not kept]\n" if (lost := uart.lost(since)) else ""
        return _earlier.get(device, "") + missing + uart.text(since)


def _test(device: str, firmware: str | None, step: dict) -> tuple[str, str]:
    """Run one test step. Return why it failed, or "", and its log."""
    step = PipelineStep(**step)
    if step.power:
        return switch_power(device, step)
    if command := step.uart_command or step.ssh_command:
        if step.uart_command:
            code, output = run_uart_command(device, command, step.timeout_seconds)
        else:
            if not (host := find_device(device).ssh):
                raise ToolError(f"{device} has no ssh in the configuration.")
            with locks.holding(device):
                pass
            code, output = run_ssh_command(host, command, step.timeout_seconds)
        if code == 127:
            raise NotAvailable(f"{command[0]} is not available on {device}.")
        if code:
            return f"Exit code {code}.", output
        found = step.expect in output
        return "" if found else f"{step.expect!r} is not in the output.", output
    if step.gdb:
        output, timed_out = _debug(device, firmware, step.gdb, step.timeout_seconds)
        if timed_out:
            return f"GDB did not finish within {step.timeout_seconds:g} seconds.", output
        found = step.expect in output
        return "" if found else f"{step.expect!r} is not in the GDB output.", output
    if step.profile_seconds:
        functions = _profile(device, step.profile_seconds, firmware)
        return "", "".join(f"{percent:5.1f}%  {function}\n" for percent, function in functions)
    with locks.holding(device):
        uart = connected_uart(device)
        since = uart.position if step.send else _begin.get(device, 0)
        if step.send:
            uart.write(step.send.encode())
    uart.read_log(step.expect, step.timeout_seconds, since)
    log = uart.text(_begin.get(device, 0))
    if uart.contains(step.expect, since):
        return "", log
    return f"{step.expect!r} did not appear on the UART within {step.timeout_seconds:g} seconds.", log


def _kernel_log(device: str) -> list[dict]:
    """Read all messages of the kernel on a board with Linux."""
    lines = dict.fromkeys(_ask_kernel(device, COMMAND, CONSOLE_COMMAND).splitlines())  # the console gives some of them twice
    return [asdict(message) for message in sorted(parse("\n".join(lines)), key=lambda message: message.seconds)]


def _kernel_state(device: str) -> str:
    return _ask_kernel(device, kernel_state.COMMAND, kernel_state.COMMAND)


def _ask_kernel(device: str, command: list[str], console_command: list[str]) -> str:
    """Ask on the serial console, which works without the network of the board, and through SSH if it does not answer."""
    entry = find_device(device)
    if not entry.ssh and not entry.console:
        raise ToolError(f'{device} has neither ssh nor console = "linux" in the configuration, so its kernel cannot be asked.')
    with locks.holding(device):
        pass
    problem = ""
    ways = []
    if entry.console:
        ways.append(lambda: run_uart_command(device, console_command, 10))
    if entry.ssh:
        ways.append(lambda: run_ssh_command(entry.ssh, command, 10))
    for ask in ways:
        try:
            code, output = ask()
        except ToolError as exc:
            problem = str(exc)
            continue
        if not code:
            return output
        problem = output[-300:].strip()
    raise ToolError(f"The kernel of {device} did not answer: {problem}")


def _diagnose(device: str) -> tuple[str, str] | None:
    probe = find_device(device).openocd
    with locks.holding(device):
        if probe:
            try:
                dump = openocd.crash_dump(probe)
            except ToolError:
                return None  # not a Cortex-M, or not reachable; the step that failed has the reason
            return (dump.summary, json.dumps(asdict(dump), indent=2)) if dump.crashed else None
        if device not in boards:
            return None
        try:
            dump = boards[device].crash_dump()
        except ToolError:
            return None  # an ESP32: its report is in the UART log
    return (dump.summary, json.dumps(asdict(dump), indent=2)) if dump.crashed else None


BOARD_ACTIONS: dict[str, Callable] = {
    "connect": _connect,
    "free_uart": _free_uart,
    "share_uart": _share_uart,
    "end_share": _end_share,
    "flash": _flash,
    "reset": _reset,
    "other_firmware": _other_firmware,
    "read_uart": _read_uart,
    "write_uart": _write_uart,
    "read_register": _read_register,
    "crash_dump": _crash_dump,
    "gdb": _debug,
    "profile": _profile,
    "measure_voltage": _measure_voltage,
    "measure_current": _measure_current,
    "capture_waveform": _capture_waveform,
    "measure_value": _measure_value,
    "capture_logic": _capture_logic,
    "decode_protocol": _decode_protocol,
    "measure": _measure,
    "transfer": _transfer,
    "begin_run": _begin_run,
    "uart_of_run": _uart_of_run,
    "add_to_uart_log": _add_to_uart_log,
    "test": _test,
    "diagnose": _diagnose,
    "kernel_log": _kernel_log,
    "kernel_state": _kernel_state,
}


class PipelineActions:
    def __init__(self) -> None:
        self._runs: dict[str, tuple[object, list[str]]] = {}  # each run with its job and what it has reserved

    """What pipelines do with devices."""

    def label(self, config: PipelineConfig) -> str:
        return board_label(config)

    def folder(self, config: PipelineConfig) -> str:
        return board_of_job(config, other_devices(config))

    def begin(self, device: str) -> None:
        board_job(device, "begin_run")

    def require_lock(self, device: str) -> None:
        find_device(device)
        with locks.holding(device):
            pass

    def reserve(self, config: PipelineConfig) -> Callable[[], None]:
        """Register a run with its projects and instruments, and return the function that releases them.

        The run itself is registered too, so that the same pipeline never runs twice in the same directory. The Main MCP
        gives everything, so it makes no difference whether an AI agent, a command, or a GitHub issue asks.
        """
        run, job, taken = run_name(config), object(), []

        def release() -> None:
            if self._runs.get(run, (None,))[0] is job:
                del self._runs[run]
            for name in taken:
                locks.release_job(name, job)
            if config.device and locks.held_by_agent(config.device):
                with suppress(ToolError):
                    main_client().tag([config.device], "")  # the agent keeps the board, but this run has ended

        try:
            self._register(config, job)
            taken.append(run)
            self._runs[run] = job, taken
            for name in map(id_name, work_of(config)):
                locks.acquire(name, *self._user(config), JOB_LOCK_SECONDS, job)
                taken.append(name)
            for name in projects_of(config):
                self._take_project(config, name)
            if config.kind == "test" and config.device and not locks.held_by_agent(config.device):  # a pipeline has its board already
                lock_for(config.device, config.kind, config.variables.get("TEST_ID", config.name), JOB_LOCK_SECONDS, job)
                taken.append(config.device)
            for name in self._instruments(config):
                find_device(name)
                if not locks.held_by_agent(name):  # the agent that started the run keeps its own lock
                    locks.acquire(name, config.kind, config.variables.get("TEST_ID", config.name) if config.kind == "test" else config.name, JOB_LOCK_SECONDS, job, beside=config.device)
                    taken.append(name)
        except ToolError:
            release()
            raise
        return release

    def started(self, config: PipelineConfig, run_id: str) -> None:
        """Tell the Main MCP the RUN_ID, so that everybody sees which run uses the board, the instruments, and the project."""
        main_client().tag([*self._runs[run_name(config)][1], *([config.device] if config.device else [])], run_id)

    def _register(self, config: PipelineConfig, job: object) -> None:
        locks.acquire(run_name(config), config.kind, config.device or NO_BOARD, JOB_LOCK_SECONDS, job, used_mcps(config))

    def _instruments(self, config: PipelineConfig) -> list[str]:
        return other_devices(config)

    def _user(self, config: PipelineConfig) -> tuple[str, str]:
        """Return what the status tells about who uses a project, and for what."""
        return config.kind, config.name

    def _take_project(self, config: PipelineConfig, name: str) -> None:
        job, taken = self._runs[run_name(config)]
        if not {name, name.partition("#")[0]} & set(taken) and not locks.held_by_agent(name):  # the agent that started the run keeps its own reservation
            locks.acquire(name, *self._user(config), JOB_LOCK_SECONDS, job)
            taken.append(name)

    def hold_project(self, config: PipelineConfig, source: Path | CiId, stop: threading.Event) -> None:
        """Reserve the project of a step that builds or flashes. Normally the run has it since its start."""
        names = [id_name(source.ci_id), source_name_of(source)] if isinstance(source, CiId) else [project_name(source)]  # the ID is free since its last build of this run

        def take() -> None:
            for name in names:
                self._take_project(config, name)

        when_free(take, PROJECT_WAIT_SECONDS, lambda text: self.progress(config, f"waiting: {text}"), stop.is_set)

    @contextmanager
    def tool(self, config: PipelineConfig, name: str, stop: threading.Event) -> Iterator[None]:
        """Reserve a tool that only one job of this server can use at a time, for one step."""
        resource = f"tool/{name}"
        when_free(lambda: self._take_project(config, resource), PROJECT_WAIT_SECONDS, lambda text: self.progress(config, f"waiting: {text}"), stop.is_set)
        try:
            yield
        finally:
            job, taken = self._runs[run_name(config)]
            locks.release_job(resource, job)
            taken.remove(resource)

    def leave_projects(self, config: PipelineConfig) -> None:
        """Others can build again: the board has a build that CI has kept, so the tests do not need the project."""
        job, taken = self._runs[run_name(config)]
        for name in [name for name in taken if name.startswith(("project/", "id/CI-"))]:
            locks.release_job(name, job)
            taken.remove(name)

    def restart(self, device: str) -> None:
        """Start the firmware again that is already on a virtual board. A real board goes on as it is."""
        if find_device(device).target:
            board_job(device, "reset")

    @contextmanager
    def uart_for_tests(self, device: str) -> Iterator[str]:
        """Leave the USB-UART of a real board to the tests of one step. For a virtual ESP32, return the address of its UART."""
        if find_device(device).target == ESP32:
            address = board_job(device, "share_uart")
            try:
                yield address
            finally:
                board_job(device, "end_share")
            return
        if not find_device(device).serial:
            yield ""
            return
        board_job(device, "free_uart")
        try:
            yield ""
        finally:
            board_job(device, "connect")

    def uart_log(self, device: str) -> str:
        return board_job(device, "uart_of_run")

    def add_uart_log(self, device: str, text: str) -> None:
        if find_device(device).serial:  # a virtual board keeps its whole output itself
            board_job(device, "add_to_uart_log", text=text)

    def progress(self, config: PipelineConfig, text: str) -> None:
        locks.progress(run_name(config), text)

    def output(self, config: PipelineConfig, text: str) -> None:
        locks.output(run_name(config), text)

    def other_firmware(self, device: str, firmware: Path) -> str:
        return board_job(device, "other_firmware", firmware=str(firmware))

    def flash(self, device: str, firmware: Path, speed_khz: int = 0) -> tuple[str, str]:
        board_job(device, "flash", firmware=str(firmware), speed_khz=speed_khz)
        return "", f"{device} is running {firmware}."

    def test(self, device: str, firmware: Path | None, step: PipelineStep) -> tuple[str, str]:
        failure, log = board_job(device, "test", firmware=firmware and str(firmware), step=asdict(step))
        return failure, log

    def measure(self, instrument: str, channels: list[str]) -> tuple[str, str]:
        try:
            values = board_job(instrument, "measure", channels=channels)
        finally:
            if instrument not in _in_sub_mcp and instrument in scopes:  # a script of the next step may open it
                scopes.pop(instrument).close()
        return "", "".join(f"{name} = {value:g}\n" for name, value in values.items())

    def transfer(self, step: PipelineStep) -> tuple[str, str]:
        failure, log = board_job(step.instrument, "transfer", step=asdict(step))
        return failure, log

    def kernel_log(self, device: str) -> list[KernelMessage]:
        entry = find_device(device)
        if not entry.ssh and not entry.console:
            return []
        return [KernelMessage(**entry) for entry in board_job(device, "kernel_log")]

    def kernel_state(self, device: str) -> str:
        entry = find_device(device)
        return board_job(device, "kernel_state") if entry.ssh or entry.console else ""

    def diagnose(self, device: str) -> tuple[str, str] | None:
        return board_job(device, "diagnose")

    def finished(self, job: dict) -> None:
        """Tell the Main MCP the result of a job, so that every agent can ask for it. Repeated runs update it."""
        main_client().request("report", job=job)


pipeline_runs = PipelineRuns(PipelineActions())
