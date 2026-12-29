"""The status of each Sub MCP area, from what is registered with the Main MCP.

A missing tool or cable is noticed here, but not whether a board or a tool that is present also works.
"""

import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from shutil import which

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry, config_path, dockerfiles, has_local_llm, is_board, load_config, load_ids, load_local_llm_config, load_pipelines, load_result_dir
from main_mcp.locks import Waiting, main_client, unregistered_user
from main_mcp.main_mcp import Claim
from main_mcp.queue_plan import QueuedJob, describe_start, plan_queue
from main_mcp.request_queue import SILENT_SECONDS
from main_mcp.sub_mcp import PARALLEL_JOBS
from pipeline_runner.results import TimeEstimate, estimate_end
from sub_mcp.boards.qemu import find_qemu
from sub_mcp.debug.esp32 import find_tool
from sub_mcp.debug.openocd import openocd_command
from main_mcp.channels import BUSY, MISSING, MOCK, NEW, Channel, describe_capacity, channel_of_mock, all_channels, count_channels
from sub_mcp.equipment.port_users import describe_usb
from sub_mcp.equipment.usb import adapter_of, digilent_error, read_channels, usb_error
from sub_mcp.local_llm.local_llm import list_models, loaded_models
from sub_mcp.local_llm.work_queue import Queue
from sub_mcp.profiling.profiler import find_perf

MAIN = "Main MCP"  # it has the number of all channels of the others
BUILD = "Build MCP"
PROFILING = "Profiling MCP"
DEBUG = "Debug MCP"
CLI = "CLI MCP"  # the commands in a terminal; they come last
MOCKS = "Mock tests"  # no Sub MCP: tests with a simulated interface, which use no device
DOCKER = "Docker MCP"  # the images that build the projects
LOCAL_LLM = "Local LLM MCP"
MONITOR = "Monitor MCP"
MOST_EVENTS = 3  # of each MCP in the status
EVENT_HOURS = 24
MOST_LINES = 30  # of the state that the local LLM gets: its context is small
SINGLE_BUILD = "build"  # the purpose of a job of build_project
PROJECT = "Project"  # the source that is built and flashed; no Sub MCP, but reserved in the same way
RUNS = ("pipeline", "test", "CI", "CD")  # the kinds of runs, which register themselves
NOT_STARTED = "not started"  # normal: a Sub MCP starts with its first job, or when its device is reserved
IN_BOARD_MCP = {"read_register": DEBUG, "crash_dump": DEBUG, "gdb": DEBUG, "profile": PROFILING}  # jobs of other areas that run in the Target Board MCP
NO_BOARD = "no board"  # the purpose of a run without a device


@dataclass
class McpStatus:
    name: str
    status: str  # "idle", "used" (a part of it, others can still use it), "busy" (all of it: the next job waits), or "error" (a tool or a cable is missing, or Ollama does not answer)
    used_by: list[str]  # several pipelines can use the same tools at the same time
    error: str = ""  # what is missing, also while it is in use
    same_hardware: list[str] = field(default_factory=list)  # a board and the instruments that it is connected through
    waiting: list[str] = field(default_factory=list)  # the jobs that wait for it, the next one first
    process: str = NOT_STARTED  # is it alive: "running for 3 min", also how often it was started again, or "no sign of life for 8 s"
    jobs: list[str] = field(default_factory=list)  # the single jobs that it does now, such as "gdb, running for 3 s"
    usb: list[str] = field(default_factory=list)  # where it is on the USB, such as "1-3, 10c4:ea60, ttyUSB2"
    channels: list[Channel] = field(default_factory=list)  # its UART and JTAG, each with its ID; HIL is real, MOCK is virtual
    capacity: str = ""  # how many there are at most, and how many are free: of an FTDI chip, and for tests with "mock"
    work: list[str] = field(default_factory=list)  # the CI_ID or CD_ID that runs in it now, and its target board; it has no channel, because the source and the board are reserved
    containers: str = ""  # only of the Docker MCP: how many run now, for builds and for others
    queue: list[QueuedJob] = field(default_factory=list)  # only of the Main MCP: all waiting jobs with their channels, and when they start
    events: list[str] = field(default_factory=list)  # what the Monitor MCP has noticed in the last 24 hours, the latest one last


def device_mcp(name: str, entry: DeviceEntry) -> str:
    """Every board and every instrument has its own Sub MCP."""
    return f"{'Target Board' if is_board(entry) else 'Equipment'} MCP {name}"


def run_estimate(claim: Claim) -> TimeEstimate | None:
    """Estimate when a run ends. Its claim has the name "pipeline/<name> in <directory>", or "test/..." for a test job."""
    kind, _, rest = claim.resource.partition("/")
    name, found, directory = rest.partition(" in ")
    if not found or kind not in RUNS:
        return None
    directory = directory.rpartition(", ")[0] if kind == "test" else directory  # behind it: which test, and mock or hil
    device = None if claim.purpose == NO_BOARD else claim.purpose
    return estimate_end(load_result_dir(), name, directory, device, claim.since)


@dataclass
class RunTime:
    """How long something has been in use, and how long it still takes, from earlier runs."""

    running_seconds: int
    estimate: TimeEstimate | None  # None for a device, and with fewer than 5 passed runs
    left_seconds: int | None  # of this run
    all_left_seconds: int | None  # of all runs of a repeated test, without the pauses between them

    def describe(self) -> str:
        text = f"running for {describe_seconds(self.running_seconds)}"
        if self.estimate is None:
            return text
        text += f", usually {describe_seconds(self.estimate.usual_seconds)}"
        text += ", longer than usual" if self.running_seconds > self.estimate.slow_seconds else f", about {describe_seconds(self.left_seconds)} left"
        if self.all_left_seconds != self.left_seconds:
            text += f", all runs about {describe_seconds(self.all_left_seconds)}"
        return text


def describe_seconds(seconds: float) -> str:
    """Return for example "45 s", "3 min 20 s", or "2 h 5 min"."""
    seconds = max(0, round(seconds))
    if seconds < 60:
        return f"{seconds} s"
    if seconds < 3600:
        return f"{seconds // 60} min" + (f" {seconds % 60} s" if seconds % 60 else "")
    return f"{seconds // 3600} h" + (f" {seconds % 3600 // 60} min" if seconds % 3600 >= 60 else "")


def describe_run(claim: Claim) -> str:
    """Return the RUN_ID and the step of a run, to put behind its name."""
    return "".join(f", {text}" for text in (claim.run_id and f"RUN_ID {claim.run_id}", claim.progress) if text)


def items_of(user: str) -> list[tuple[str, str]]:
    """Return what "used_by" says as items for people, one for each line: the job, its RUN_ID, its step, and its time."""
    text, found, time = user.partition("running for ")
    text = text.removesuffix(", ")
    job, run, rest = re.split(r"(?:^|, )RUN_ID ", text, maxsplit=1)[0], "", ""
    if len(text) > len(job):
        run, _, rest = text[len(job) :].removeprefix(", ").removeprefix("RUN_ID ").partition(", ")
    items = {"job": job, "RUN_ID": run, "step": rest, "time": found + time}
    return [(label, value) for label, value in items.items() if value]


def run_time(claim: Claim) -> RunTime:
    since = datetime.fromisoformat(claim.since)
    running, estimate = max(0, round((datetime.now(since.tzinfo) - since).total_seconds())), run_estimate(claim)
    if estimate is None:
        return RunTime(running, None, None, None)
    left = max(0, round(estimate.usual_seconds - running))
    number = re.match(r"run-(\d+) of (\d+)", claim.progress)
    more = int(number[2]) - int(number[1]) if number else 0
    return RunTime(running, estimate, left, round(left + more * estimate.usual_seconds))


def describe_waiting(line: list[Waiting], claims: list[Claim], times: dict[str, RunTime], whole: list[Waiting] | None = None) -> list[str]:
    """Return the waiting jobs of a device, and when each one probably starts. whole is the line of all devices: a job before it can need something else, too."""
    whole = line if whole is None else whole
    plan = {id(waiter): job for waiter, job in zip(whole, plan_queue(whole, claims, times))} if line else {}
    texts = []
    for waiter in line:
        job = plan[id(waiter)]
        text = f"{waiter.describe()}, waiting for {describe_seconds(job.waited_seconds)}"
        if job.starts_in_seconds is not None:
            text += f", starts {describe_start(job)}"
        texts.append(text)
    return texts


def read_projects(claims: list[Claim], waiting: list[Waiting], times: dict[str, RunTime]) -> list[McpStatus]:
    """Return the status of each project that somebody builds in. It is a shared resource like a board."""
    from sub_mcp.boards.devices import projects_of  # it needs this module

    names = [name for config in load_pipelines()[0].values() if "{worktree}" not in str(config.directory) for name in projects_of(config)]
    names += [claim.resource for claim in claims if claim.resource.startswith("project/")]
    result = []
    for name in sorted(set(names)):
        holder = next((claim for claim in claims if claim.resource == name), None)
        line = describe_waiting([waiter for waiter in waiting if name in waiter.resources], claims, times, waiting)
        used_by = [f"{holder.agent}: {holder.purpose}{describe_run(holder)}, {times[name].describe()}"] if holder else []
        result.append(McpStatus(f"{PROJECT} {describe_project(name)}", "busy" if holder else "idle", used_by, waiting=line))
    return result


def read_commands(claims: list[Claim], waiting: list[Waiting], times: dict[str, RunTime]) -> McpStatus:
    """Return the status of the CLI MCP: the commands that run in a terminal or by cron, and those that wait."""
    jobs: dict[str, Claim] = {}
    for claim in claims:
        if claim.command and (claim.client not in jobs or claim.resource.partition("/")[0] in RUNS):
            jobs[claim.client] = claim  # its run says more than its board
    used_by = [f"{claim.resource}{describe_run(claim)}" + f", {times[claim.resource].describe()}" for claim in jobs.values()]
    line = describe_waiting([waiter for waiter in waiting if waiter.command], claims, times, waiting)
    return McpStatus(CLI, "used" if jobs else "idle", used_by, waiting=line)  # any number of commands: each one waits for its own device


def read_mocks(claims: list[Claim], times: dict[str, RunTime]) -> McpStatus:
    """Return the tests that run with "mock" now. They need no USB, so the processors are the limit: more of them only make each other slower."""
    jobs = [claim for claim in claims if claim.resource.startswith("test/") and claim.resource.endswith(" mock")]
    places = os.cpu_count() or 1
    used_by = [f"{claim.resource}{describe_run(claim)}, {times[claim.resource].describe()}" for claim in jobs]
    entry = McpStatus(MOCKS, "idle" if not jobs else "used" if len(jobs) < places else "busy", used_by)
    entry.capacity = f"{places} at the same time, {max(0, places - len(jobs))} free"
    entry.channels = [one for claim in jobs for one in channel_of_mock(claim.resource.split()[-2])]
    return entry


def work_now(claims: list[Claim]) -> dict[str, str]:
    """Return each CI_ID and CD_ID that runs now, with its target board. The ID tells apart the target boards of one source."""
    from pipeline_runner.result_folders import board_of_build

    ci_ids, cd_ids, _ = load_ids()
    names = {claim.resource.split()[0].partition("/")[2] for claim in claims if claim.resource.startswith(("CI/", "CD/"))}
    steps = [claim.progress for claim in claims]
    boards = {name: board_of_build(name) for name in ci_ids} | {name: cd.board for name, cd in cd_ids.items()}
    return {name: board for name, board in boards.items() if name in names or any(f".{name}." in step for step in steps)}


def read_docker(claims: list[Claim], times: dict[str, RunTime], answer: dict) -> list[McpStatus]:
    """Return who builds in a container and who waits for it. Nothing without a Dockerfile in the workspace."""
    from pipeline_runner import docker_build
    from sub_mcp.docker import docker_status  # it needs the pipelines, which need this module

    place = docker_status.folder()
    if not place or not dockerfiles(place):
        return []
    if status := docker_status.reported(answer):  # every few seconds
        problem, builds, count = docker_status.describe_problem(status), status.builds, status.containers
    else:
        problem = docker_status.describe_problem(docker_status.read_status()) if docker_status.state()[1] else ""
        count, builds = (None, []) if problem else docker_status.read_containers()
    used_by = [f"RUN_ID {build.run_id}, {build.image}, for {build.running}, {docker_status.describe_use(build)}" for build in builds]
    line = [f"{claim.resource}{describe_run(claim)}, {times[claim.resource].describe()}" for claim in claims if claim.progress.endswith("waiting for Docker")]
    entry = McpStatus(DOCKER, "busy" if len(used_by) >= docker_build.PLACES else "used" if used_by else "error" if problem else "idle", used_by, problem, waiting=line)
    entry.containers = docker_status.describe_containers(count) if count and not problem else ""
    return [_with_process(entry, [answer["docker"]] if answer.get("docker") else [])]


def describe_project(name: str) -> str:
    """Return the name of a project, or its folder below the workspace if it is not the one of the target board."""
    path = Path(name.removeprefix("project/"))
    try:
        folder = path.relative_to(load_result_dir().parent)
    except (ToolError, ValueError, AttributeError):
        return str(path)
    return folder.as_posix()


def _missing_perf() -> str:
    try:
        find_perf()
    except ToolError as exc:
        return str(exc)
    return ""


def _missing_tool(*names: str) -> str:
    """Any one of the tools is enough."""
    return "" if any(which(name) for name in names) else f"{names[0]} is not installed."


def missing_of(entry: DeviceEntry) -> str:
    """Return which cable or tool of a board or an instrument is missing, or "". It opens nothing."""
    if entry.target:
        try:
            find_qemu(entry.target)
        except ToolError as exc:
            return str(exc)
        return ""
    if entry.openocd:
        try:
            openocd_command(entry.openocd)
        except ToolError as exc:
            return str(exc)
    if entry.esptool:
        try:
            find_tool("esptool")
        except ToolError as exc:
            return str(exc)
    for port in (entry.serial, entry.scpi):
        if port and port.startswith("/") and not Path(port).exists():
            return f"{port} does not exist. Is the cable connected?"
    if entry.digilent:  # does not open the device, because that could disturb a program that uses it
        found = any(any(Path(folder).glob("libdwf.so*")) for folder in ("/usr/lib", "/usr/local/lib"))
        return digilent_error(entry.digilent) if found else "The Digilent WaveForms SDK is not installed."
    if entry.usb_id:
        return usb_error(entry.usb_id, entry.serial_number)
    return _missing_tool("ssh") if entry.ssh else ""


def _unmarked_equipment(entry: DeviceEntry, devices: dict[str, DeviceEntry]) -> str:
    """Tell if the UART of a board belongs to an instrument in the settings that the board does not name."""
    if not entry.serial or not (adapter := adapter_of(entry.serial)):
        return ""
    for name, other in devices.items():
        same = other.usb_id == adapter.id and other.serial_number in (None, adapter.serial_number)
        if same and bool(other.digilent) == (adapter.kind == "digilent") and name not in entry.equipments:
            return f'{entry.serial} belongs to {name}. Add equipments = ["{name}"] to the board in devices.toml.'
    return ""


def _same_port(name: str, devices: dict[str, DeviceEntry]) -> str:
    """Tell if two boards have the same UART, and what to correct. Which one is right, only the wiring can tell."""
    port = devices[name].serial and Path(devices[name].serial).resolve()
    others = [other for other, entry in devices.items() if port and other != name and entry.serial and Path(entry.serial).resolve() == port]
    if not others:
        return ""
    free = [f"/dev/{one.port}" for one in read_channels() if one.port and not any(entry.serial and Path(entry.serial).resolve().name == one.port for entry in devices.values())]
    return (f"The same UART as {', '.join(others)}: {port}. Correct serial below [devices.{name}] or [devices.{others[0]}] in {config_path()}. "
            f"Not used by a board: {', '.join(free) or 'no other port, so is a cable missing?'}")  # fmt: skip


def find_conflicts(devices: dict[str, DeviceEntry]) -> dict[str, str]:
    """Return for each board whose UART also belongs to something else what to correct in the settings."""
    found = {name: _same_port(name, devices) or _unmarked_equipment(entry, devices) for name, entry in devices.items()}
    return {name: text for name, text in found.items() if text}


def missing_parts() -> dict[str, str]:
    """Return for each MCP what is missing, or "". It opens no device."""
    entries = load_config().devices
    conflicts = find_conflicts(entries)
    errors = {PROFILING: _missing_perf(), DEBUG: _missing_tool("gdb-multiarch", "arm-none-eabi-gdb")}
    return errors | {device_mcp(name, entry): conflicts.get(name) or missing_of(entry) for name, entry in entries.items()}


_gpu_shares: dict[tuple[str, str], int] = {}  # of each model, when it was loaded last


def local_llm_missing() -> str:
    return _local_llm_error() if has_local_llm() else ""


def _channels_of_job(run_id: str, claims: list[Claim], waiting: list[Waiting]) -> str:
    """The Local LLM MCP asks the Main MCP for the channels of its work, like every agent. Which ones has it, or which ones does it wait for?"""
    used = {name for claim in claims if claim.run_id == run_id for name in claim.hardware() if name.startswith("IF-")}
    wanted = {name for waiter in waiting if waiter.run_id == run_id for name in waiter.hardware if name.startswith("IF-")}
    return (f", uses {', '.join(sorted(used))}" if used else "") + (f", waits for {', '.join(sorted(wanted))}" if wanted else "")


def describe_server() -> str:
    """Return the state for the local LLM, in few lines: how many channels in which phase, and everything that is not idle."""
    main, *entries = read_mcp_status()
    lines = [f"Main MCP: {main.status}. Channels: {main.capacity}"]
    for entry in entries:
        if entry.status != "idle" and entry.name != LOCAL_LLM:
            lines.append(f"{entry.name}: {entry.status}" + (f", {entry.error}" if entry.error else ""))
        for one in entry.channels:
            if one.phase != "idle":
                run = next(iter(re.findall(r"RUN_ID ([^\s,]+)", " ".join(one.used_by))), "")
                lines.append(f"- {one.id}: {one.phase}" + (f" by RUN_ID {run}" if run and one.phase == BUSY else ""))
    return "\n".join(lines[:MOST_LINES])


def _local_llm_error() -> str:
    try:
        config = load_local_llm_config()
        models = list_models(config, timeout=2)
    except ToolError as exc:
        return str(exc)
    installed = config.model in models or f"{config.model}:latest" in models
    if not installed:
        return f"The model {config.model} is not installed in Ollama."
    key = config.url, config.model
    share = loaded_models(config, timeout=2).get(config.model)
    if share is not None:
        _gpu_shares[key] = share
    share = _gpu_shares.get(key, 100)  # Ollama unloads the model after some minutes; the last one that is known still counts
    return "" if share == 100 else f"Only {share} % of {config.model} are in the graphics card, so it is slow: lnxdev-cli model --check"


def describe_process(state: dict | None) -> str:
    if not state or state["state"] == "not started":
        return NOT_STARTED
    if state["state"] == "ended":
        text = "ended, and is started again"
    elif state["state"] == "silent":
        text = f"no sign of life for {describe_seconds(state['silent_seconds'])}, is started again after {SILENT_SECONDS} s"
    else:
        text = f"running for {describe_seconds(time.time() - state['since'])}"
    times = state["restarts"]
    return text + (f", was started again {times} time{'s' if times > 1 else ''}" if times else "")


def describe_job(job: dict) -> str:
    return f"{job['action']}, " + ("waiting" if job["state"] == "waiting" else f"running for {describe_seconds(time.time() - job['since'])}")


def all_in_use(channels: list[Channel]) -> bool:
    """A Sub MCP is "busy" when no channel is left: one is in use, and the others are too, or are missing."""
    phases = {one.phase for one in channels}
    return BUSY in phases and "idle" not in phases


def status_of_main(channels: list[Channel], in_use: bool) -> tuple[str, str]:
    """Return the status of the Main MCP, and the reason of an error. "used": jobs with other channels can still start. One missing channel is no error: the others go on."""
    if in_use:
        return "busy" if all_in_use(channels) else "used", ""
    if channels and all(one.phase == MISSING for one in channels):
        return "error", "Every channel is missing, so no job can start. Are the cables connected?"
    return "idle", ""


def _with_process(entry: McpStatus, states: list[dict]) -> McpStatus:
    """Add whether the process of a Sub MCP is alive, and its jobs. An area has one process for each file of settings."""
    if not states:
        return entry
    state = min(states, key=lambda state: ("ended", "silent", "running", "not started").index(state["state"]))
    entry.process = describe_process(state)
    entry.jobs += [describe_job(job) for one in states for job in one["jobs"] if job["action"]]
    if state["state"] in ("ended", "silent"):
        entry.error = entry.error or f"Its process: {entry.process}."
        entry.status = "error" if entry.status == "idle" else entry.status
    return entry


def read_mcp_status() -> list[McpStatus]:
    claims, waiting = main_client().status(), main_client().waiting()
    entries = load_config().devices
    devices = {device_mcp(name, entry): name for name, entry in entries.items()}
    errors = missing_parts()
    times = {claim.resource: run_time(claim) for claim in claims}
    shared = {name: [*entry.equipments, *(board for board, other in entries.items() if name in other.equipments)]
              for name, entry in entries.items()}  # fmt: skip
    answer = main_client().request("jobs")
    sub_mcps = answer.get("sub_mcps", [])  # a Main MCP that has not been restarted since the update does not send it
    monitor = answer.get("monitor") or {"state": "not started", "stalled": {}, "events": []}
    stalled = monitor["stalled"] if monitor["state"] == "running" else {}
    states: dict[str, list[dict]] = {}
    for state in sub_mcps:
        names = {"local_llm": LOCAL_LLM, "area": {"build": BUILD, "profiling": PROFILING}.get(state["name"])}
        name = names.get(state["kind"]) or (device_mcp(state["name"], entries[state["name"]]) if state["name"] in entries else "")
        states.setdefault(name, []).append(state)
    guests: dict[str, list[str]] = {}  # jobs of the Debug MCP and the Profiling MCP in the process of a board
    for state in sub_mcps:
        for job in state["jobs"]:
            if state["kind"] == "device" and (area := IN_BOARD_MCP.get(job["action"])):
                guests.setdefault(area, []).append(f"{state['name']}: {describe_job(job)}")
    boards = sum(is_board(entry) for entry in entries.values())

    def in_use(mcp: str, jobs: int) -> str:
        """Return "used" as long as another job still fits. A board or an instrument belongs to one job, so it is "busy" at once."""
        places = 1 if mcp in devices else boards if mcp == DEBUG else PARALLEL_JOBS  # the Debug MCP works on each board once
        return "used" if jobs < places else "busy"

    result = []
    for mcp in [BUILD, PROFILING, DEBUG, *devices]:
        # A pipeline on a board also uses the adapter that the board is connected through, and the other way round.
        same = {mcp, *(device_mcp(name, entries[name]) for name in shared.get(devices.get(mcp), []) if name in entries)}
        runs = [claim for claim in claims if same & set(claim.mcps)]
        own = {devices.get(mcp), *shared.get(devices.get(mcp), [])}
        line = describe_waiting([waiter for waiter in waiting if own & set(waiter.resources)], claims, times, waiting)
        if runs:
            used_by = [f"{run.resource}{describe_run(run)}" + f", {times[run.resource].describe()}"
                       + (f", stalled: {stalled[run.resource]}" if run.resource in stalled else "") for run in runs]  # fmt: skip
            entry = McpStatus(mcp, in_use(mcp, len(runs) + len(guests.get(mcp, []))), used_by, errors.get(mcp, ""), shared.get(devices.get(mcp), []), line, jobs=guests.get(mcp, []))
            result.append(_with_process(entry, states.get(mcp, [])))
            continue
        holders = [f"{claim.agent}: {claim.purpose}{describe_run(claim)}, {times[claim.resource].describe()}" for claim in claims if devices.get(mcp) in claim.hardware()]
        jobs = answer["areas"].get("profiling", 0) if mcp == PROFILING else 0
        if jobs:
            holders = [f"{jobs} single job{'s' if jobs > 1 else ''}"]
        holders += guests.get(mcp, [])
        if mcp in devices and not holders and (program := unregistered_user(devices[mcp])):
            holders = [f"{program}, which was started without the Main MCP"]
        error = errors.get(mcp, "")
        status = in_use(mcp, jobs or len(holders)) if holders else "error" if error else "idle"
        result.append(_with_process(McpStatus(mcp, status, holders, error, shared.get(devices.get(mcp), []), line), states.get(mcp, [])))
    reported = monitor.get("channels") if monitor["state"] == "running" else None  # every second; without the Monitor MCP, look now
    channels = [Channel(**one) for one in reported] if reported else all_channels(entries)
    for entry in result:
        if entry.name in devices:
            entry.usb = describe_usb(entries[devices[entry.name]])
            entry.capacity = describe_capacity(entries[devices[entry.name]], channels)
            entry.channels = [one for one in channels if one.device == devices[entry.name]]
            for one in entry.channels:
                dead = one.phase == MISSING or (one.mode == MOCK and entry.error)  # such as a virtual board without its QEMU
                one.phase, one.used_by = MISSING if dead else BUSY if entry.used_by else NEW if one.phase == NEW else "idle", entry.used_by
    work = work_now(claims)
    result[0].work = [f"{name} for {board}" for name, board in work.items() if name.startswith("CI-")]  # the Build MCP
    for entry in result:
        entry.work += [f"{name} for {board}" for name, board in work.items() if name.startswith("CD-") and board == devices.get(entry.name)]
    result.append(read_mocks(claims, times))
    result += read_projects(claims, waiting, times)
    result += read_docker(claims, times, answer)
    result.append(read_commands(claims, waiting, times))
    if has_local_llm():
        jobs = [job for job in Queue().records(100) if job.status in ("waiting", "running")]
        users = [f"{job.who}: {job.what[:200]}, RUN_ID {job.id}, {job.status}{_channels_of_job(job.id, claims, waiting)}" for job in jobs]
        error = _local_llm_error()
        result.append(_with_process(McpStatus(LOCAL_LLM, "busy" if jobs else "error" if error else "idle", users, error), states.get(LOCAL_LLM, [])))
    if monitor["state"] != "not started":
        result.append(_with_process(McpStatus(MONITOR, "idle", []), [monitor]))
    names = {"local_llm": LOCAL_LLM, "area build": BUILD, "area profiling": PROFILING}
    names |= {f"device {name}": device_mcp(name, entry) for name, entry in entries.items()}
    for event in monitor["events"]:
        when = datetime.fromisoformat(event["time"])
        if (datetime.now(when.tzinfo) - when).total_seconds() < EVENT_HOURS * 3600:
            name = names.get(event["name"], event["name"])
            entry = next((entry for entry in result if entry.name == name), None)
            if entry:
                entry.events = [*entry.events, f"{when:%Y-%m-%d %H:%M:%S} {event['text']}"][-MOST_EVENTS:]
            elif result[-1].name == MONITOR:  # of a run or of the settings
                result[-1].events = [*result[-1].events, f"{when:%Y-%m-%d %H:%M:%S} {name}: {event['text']}"][-MOST_EVENTS:]
    known = [one for entry in result for one in entry.channels]
    status, reason = status_of_main(known, bool(claims))
    return [McpStatus(MAIN, status, [], reason, capacity=count_channels(known), process="running", queue=plan_queue(waiting, claims, times)), *result]
