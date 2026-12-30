"""Build (CI), deploy and flash (CD), and test (CT) in the background.

The steps run strictly one after another, and the first failure ends the run. If something failed on the
device, the check steps then look for the cause.
"""

import atexit
import copy
import itertools
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext, suppress
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Literal, Protocol

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import FIXTURE_MODES, PAUSES, TEST_ID, CiId, Environment, MonitorConfig, PipelineConfig, PipelineStep, check_flash, find_cd, find_ci, load_config, load_monitor_config, parse_script_step, sec_pause_in_run, tests_folder
from main_mcp.locks import DeviceBusy
from pipeline_runner import build_environment, docker_build
from pipeline_runner.builds import Builds
from pipeline_runner.result_folders import STEP_FILE, run_file, run_files
from pipeline_runner.results import ResultFolder
from pipeline_runner.script import StepServer, script_command, script_environment
from sub_mcp.build.build_state import source_name
from sub_mcp.debug.esp32 import name_of_firmware
from sub_mcp.profiling import kernel_state
from sub_mcp.profiling.kernel_log import KernelMessage, as_text, last_moment, read_server, select
from sub_mcp.profiling.profiler import ONE_AT_A_TIME, profiler_command, profiler_failure, profiler_output, profiler_result

MAX_ISSUES = 50
ISSUE_LENGTH = 300
LOG_READ_LIMIT = 8 * 1024 * 1024
LOG_END = 2000
STOPPED = "Stopped by stop_pipeline."
SAME_BUILD = "Same build as in the run before."
CLEANUP_SECONDS = 20  # for a stopped test: it starts a halted processor again and closes the instruments
SERIAL_LOG = "--- Serial log"  # the start of this part in the log of a CT_ID, see mcp/pytest/conftest.py
STOP_SECONDS = 5  # how long stop_pipeline waits for the end of the run

_ECHO = re.compile(r"^.*\bldm-[0-9a-f]{12}\b.*$", re.MULTILINE)  # commands that a uart_command step has typed
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_NO_ISSUE = re.compile(r"\b(?:0|no) (?:errors?|warnings?|failed|failures?)\b", re.IGNORECASE)
_ERROR = re.compile(
    r"\b(?:errors?|fatal|failed|failures?|(?!\w*default\b)\w*fault|panic|\w*exception|traceback|undefined reference|\w*assert\w*)\b"
    r"|(?<!-)\b\w+Error\b",  # not the compiler option -Werror, and above not the word "default"
    re.IGNORECASE,
)
_MAYBE = re.compile(r"\x1b|error|fatal|fail|fault|panic|exception|traceback|undefined|assert|warn", re.IGNORECASE)  # every line that the others can find, but faster
_WARNING = re.compile(r"\bwarn(?:ings?)?\b", re.IGNORECASE)

# Limit commands, which may be heavy builds. Steps that wait for a device do not count.
_command_slots = threading.Semaphore(max(2, os.cpu_count() or 1))
_processes: set[subprocess.Popen] = set()


@dataclass
class Issue:
    level: Literal["error", "warning"]
    line: int  # first line in the log
    count: int  # how often the same text appears
    text: str


@dataclass
class StepReport:
    stage: Literal["build", "deploy", "test", "check", "diagnose"]
    name: str
    status: Literal["waiting", "running", "passed", "failed", "skipped"] = "waiting"
    seconds: float = 0
    failure: str = ""  # also why a step that was not available is skipped
    issues: list[Issue] = field(default_factory=list)  # errors first
    log: str = ""  # path on the development server
    log_end: str = ""  # only for failed steps
    values: dict[str, float] = field(default_factory=dict)  # numbers in the output that have limits
    profile: list[str] = field(default_factory=list)  # the top lines of a profiler; its whole output is next to the log
    sec_pause_in_run: float = 0  # how long the runner waited before the step; not part of seconds


class NotAvailable(Exception):
    """A step could not run because the board or the setup lacks something. This is not a failure of the board."""


@dataclass
class PipelineReport:
    run_id: str  # RUN_ID, the name of the result folder; all repetitions have the same
    pipeline: str
    directory: str
    folder: str  # of the job on the development server, with the files of all repetitions
    finished: bool
    passed: bool
    steps: list[StepReport]
    stopped: bool = False  # by stop_pipeline, so passed says nothing
    repetition: str = "run-001"  # the files in the folder start with it
    builds: dict[str, str] = field(default_factory=dict)  # each CI_ID with the commit that it has kept, each CD_ID with the build on the board
    started: str = ""  # of this repetition, with the time zone
    ended: str = ""
    total_seconds: float = 0  # from started to ended: all steps, the pauses, and the work between them


class DeviceActions(Protocol):
    """What a pipeline does with a device. Each action returns why it failed, or "", and its log."""

    def require_lock(self, device: str) -> None: ...
    def reserve(self, config: PipelineConfig) -> Callable[[], None]: ...
    def started(self, config: PipelineConfig, run_id: str) -> None: ...
    def hold_project(self, config: PipelineConfig, source: Path | CiId, stop: threading.Event) -> None: ...
    def leave_projects(self, config: PipelineConfig) -> None: ...
    def tool(self, config: PipelineConfig, name: str, stop: threading.Event) -> AbstractContextManager[None]: ...
    def label(self, config: PipelineConfig) -> str: ...
    def folder(self, config: PipelineConfig) -> str: ...
    def begin(self, device: str) -> None: ...
    def restart(self, device: str) -> None: ...
    def other_firmware(self, device: str, firmware: Path) -> str: ...
    def uart_log(self, device: str) -> str: ...
    def add_uart_log(self, device: str, text: str) -> None: ...
    def uart_for_tests(self, device: str) -> AbstractContextManager[str]: ...
    def progress(self, config: PipelineConfig, text: str) -> None: ...
    def output(self, config: PipelineConfig, text: str) -> None: ...
    def flash(self, device: str, firmware: Path, speed_khz: int = 0) -> tuple[str, str]: ...
    def test(self, device: str, firmware: Path | None, step: PipelineStep) -> tuple[str, str]: ...
    def measure(self, instrument: str, channels: list[str]) -> tuple[str, str]: ...
    def transfer(self, step: PipelineStep) -> tuple[str, str]: ...
    def kernel_log(self, device: str) -> list[KernelMessage]: ...
    def kernel_state(self, device: str) -> str: ...
    def diagnose(self, device: str) -> tuple[str, str] | None: ...
    def finished(self, job: dict) -> None: ...


def _part_around(text: str, word: str) -> str:
    """Return a text that is short enough for a report. If the word comes late, the part around it."""
    end = text.find(word) + len(word)
    if end <= ISSUE_LENGTH:
        return text[:ISSUE_LENGTH]
    start = min(end - ISSUE_LENGTH // 2, len(text) - ISSUE_LENGTH + 1)
    return "…" + text[start : start + ISSUE_LENGTH - 1]


def find_issues(log: str | Iterable[str]) -> list[Issue]:
    """Collect the lines that look like errors and warnings, each different text once. A long log can be an open file."""
    issues: dict[str, Issue] = {}
    found = {"error": 0, "warning": 0}
    for number, line in enumerate(log.splitlines() if isinstance(log, str) else log, start=1):
        if not _MAYBE.search(line):
            continue
        checked = _NO_ISSUE.sub("", _ANSI.sub("", line).strip())  # the whole line: the error can be at its end
        match = _ERROR.search(checked)
        level = "error" if match else "warning" if (match := _WARNING.search(checked)) else None
        # A compiler warning may mention an error, for example "warning: ... [-Werror=...]".
        if level == "error" and re.search(r"\bwarning:", checked, re.IGNORECASE):
            level = "warning"
        text = _part_around(_ANSI.sub("", line).strip(), match.group()) if match else ""
        if level and text in issues:
            issues[text].count += 1
        elif level and found[level] < MAX_ISSUES:
            found[level] += 1
            issues[text] = Issue(level, number, 1, text)
    return sorted(issues.values(), key=lambda issue: issue.level != "error")[:MAX_ISSUES]


def check_values(text: str, limits: dict[str, dict[str, float]]) -> tuple[dict[str, float], str]:
    """Return the numbers that follow the names in a text, and why they are not within their limits, or "".

    The last one counts if a name appears more than once. The name "number" is the first number of the text.
    """
    values, failures = {}, []
    for name, limit in limits.items():
        number = r"(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)"
        pattern = number if name == "number" else rf"(?<![\w.]){re.escape(name)}(?!\w)[^\d\n]*?{number}"
        found = re.findall(pattern, text)
        if not found:
            failures.append(f"No value for {name} in the output.")
            continue
        values[name] = value = float(found[0] if name == "number" else found[-1])
        if value < limit.get("min", value):
            failures.append(f"{name} is {value:g}, below {limit['min']:g}.")
        if value > limit.get("max", value):
            failures.append(f"{name} is {value:g}, above {limit['max']:g}.")
    return values, " ".join(failures)


def _kill(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


@atexit.register
def _kill_all() -> None:
    for process in list(_processes):
        _kill(process)


def run_command(
    command: list[str], directory: Path, timeout_seconds: float, log: Path, stop: threading.Event | None = None,
    environment: dict[str, str] | None = None, limited: bool = True, cleanup_seconds: float = 0,
) -> str:  # fmt: skip
    """Run a command and return why it failed, or "". Setting stop ends it early, after cleanup_seconds at the latest."""
    with _command_slots if limited else nullcontext(), log.open("wb") as output:
        if stop and stop.is_set():  # while it waited for its turn
            return STOPPED
        try:
            process = subprocess.Popen(
                ["setpriv", "--pdeathsig", "KILL", *command],  # do not outlive this server
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=output,  # stdout of the server carries the MCP protocol
                stderr=subprocess.STDOUT,
                start_new_session=True,
                env=environment,
            )
        except OSError as exc:
            return f"Cannot run in {directory}: {exc.strerror}"
        _processes.add(process)
        deadline = time.monotonic() + timeout_seconds
        try:
            while True:
                left = deadline - time.monotonic()
                try:
                    code = process.wait(min(left, 0.2) if stop else left)
                    break
                except subprocess.TimeoutExpired:
                    if stop and stop.is_set():
                        return STOPPED
                    if time.monotonic() >= deadline:
                        return f"Stopped after {timeout_seconds:g} seconds."
        finally:
            if cleanup_seconds and process.poll() is None:
                process.send_signal(signal.SIGINT)  # only to the command: OpenOCD, which it has started, has to let the processor go on
                with suppress(subprocess.TimeoutExpired):
                    process.wait(cleanup_seconds)
            _kill(process)  # also anything it left in the background
            process.wait()
            _processes.discard(process)
    return f"Exit code {code}." if code else ""


class Run:
    def __init__(
        self, config: PipelineConfig, actions: DeviceActions, results: ResultFolder, same_build: bool
    ) -> None:
        self.config = config
        self._skipped = ("build", "deploy") if same_build else ()  # stages
        self._flash_reason = self._flash_text = ""
        self._flash_speed = 0
        self._kernel_since = last_moment()
        self._uart_log = ""
        self._serial_added: dict[Path, int] = {}  # the logs of tests that are in the UART log already
        self._release = actions.reserve(config)
        self._actions = actions
        self._results = results
        try:
            if config.device:
                actions.begin(config.device)
            self._repetition = results.add_run()
            actions.started(config, results.reserve())
        except ToolError:
            self._release()
            raise
        self._kinds = {step.name: _kind_of_step(step) for step in [*config.test, *config.check]}
        self._firmware = config.directory / config.firmware if config.firmware else None
        self._mutex = threading.Lock()
        self._done = threading.Event()
        self._stop = threading.Event()
        self._script_stopped = False
        self._built: dict[str, Path] = {}  # the build of each CI_ID in this run
        self._source_text: dict[str, str] = {}  # one line about the source of each CI_ID, for its log
        self._built_again = False  # although only tests should run
        self._needs_project = not config.script  # its steps use files of the project itself, not only a build that CI has kept
        stages = {"build": config.build, "deploy": config.deploy, "test": config.test, "check": config.check}
        steps = [StepReport(stage, step.name) for stage, group in stages.items() for step in group]
        if self._firmware and not config.script:
            position = len(config.build) + len(config.deploy)
            steps.insert(position, StepReport("deploy", "flash"))
        self._report = PipelineReport(results.reserve(), config.name, str(config.directory), str(self._repetition.parent), False, False, steps, repetition=self._repetition.name)
        try:
            threading.Thread(target=self._run, daemon=True).start()
        except Exception:
            self._release()
            raise

    @property
    def done(self) -> bool:
        return self._done.is_set()

    def report(self, wait_seconds: float) -> PipelineReport:
        self._done.wait(wait_seconds)
        with self._mutex:
            return copy.deepcopy(self._report)

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        config = self.config
        try:
            if self._skipped and self._firmware and (reason := self._actions.other_firmware(config.device, self._firmware)):
                self._skipped, self._flash_reason = ("build",), f"{reason} So it is flashed again.\n"
            if config.script:
                passed = self._run_script()
            else:
                self._skip_stages()
                passed = all(stage in self._skipped or self._stage(stage, steps) for stage, steps in (("build", config.build), ("deploy", config.deploy)))
            if passed and self._firmware and not config.script and "deploy" not in self._skipped and not self._stop.is_set():
                passed = self._device_step(self._find("deploy", "flash"), self._flash)
            passed = passed and self._stage("test", config.test)
            if not passed and not self._stop.is_set():
                self._keep_uart_log()
                self._save_kernel_log()  # first of all: a driver or the memory can be the cause of everything else
                self._save_kernel_state()
            if not passed and not self._stop.is_set() and (self._find_started("deploy") or self._find_started("test")):
                for step in config.check:  # each one is a separate hint, so go on after a failure
                    if not self._stop.is_set():
                        self._run_step("check", step)
                if config.device:
                    self._diagnose()
        except Exception as exc:  # a bug here must not leave the run unfinished
            passed = False
            with self._mutex:
                self._report.steps.append(StepReport("diagnose", "pipeline", "failed", failure=repr(exc)))
        finally:
            if config.device:
                self._save_uart_log(config.device)
            self._release()
        if passed and _all_skipped(self._test_files()):
            passed = False  # else a missing program would look like a design or a board without a mistake
            with self._mutex:
                self._report.steps.append(StepReport("test", "nothing-tested", "failed", failure="Nothing was tested: every test of this run was skipped. The steps say why."))
        with self._mutex:
            # A run that has failed or finished all steps before it was stopped keeps its result.
            self._report.stopped = self._stop.is_set() and self._ended_early()
            for step in self._report.steps:
                if step.status in ("waiting", "running"):
                    step.status = "skipped"
            self._report.passed = passed and not self._report.stopped
            report = copy.deepcopy(self._report)
        report.finished = True
        try:
            self._results.finish_run(self._repetition, report)
            if self._results.summary and not report.stopped:
                with suppress(OSError, ToolError):  # the result is saved, and only the message about it is missing
                    self._actions.finished({**self._results.summary, "folder": str(self._results.path)})
        except ToolError:
            pass  # the agent still gets the report
        except OSError as exc:  # such as a full disk: a result that is missing in the statistics must not look like a good one
            report.passed = False
            report.steps.append(StepReport("diagnose", "result", "failed", failure=f"The result of this run could not be saved: {exc.strerror or exc}"))
        with self._mutex:  # only now, because the next run can start as soon as this one is finished
            self._report = report  # finished, and with its times
            self._done.set()

    def _file(self, name: str) -> Path:
        """Its name starts with the repetition and then its kind, such as run-001-test-boot.log."""
        return run_file(self._repetition, name)

    def _run_script(self) -> bool:
        """Run the script of the pipeline. A step that failed counts, even if the script goes on after it."""
        script, log = self._repetition.parent / f"{self.config.name}.sh", self._file("log-script.log")
        script.write_text(self.config.script, encoding="utf-8")  # so a change of the original cannot change this run; all runs of the job have the same
        with StepServer(self._script_step) as server:
            environment = script_environment({**self.config.variables, "RUN_DIR": str(self._repetition.parent), "RUN_PREFIX": str(self._repetition)}, server)
            failure = run_command(script_command(script), self.config.directory, self.config.timeout_seconds, log,
                                  self._stop, environment, limited=False)  # fmt: skip
        # The script can see that its step was stopped, and end with a mistake, before it is stopped itself.
        self._script_stopped = failure == STOPPED or bool(failure and self._stop.is_set())
        with self._mutex:
            if any(step.status == "failed" for step in self._report.steps):
                return False
            if not failure and not self._report.steps:
                failure = "The script has no step, so nothing was tested."
            if failure and not self._script_stopped:  # a command that is not a step, or a mistake in the script
                text = log.read_text(encoding="utf-8", errors="replace")
                self._report.steps.append(
                    StepReport("test", "script", "failed", 0, failure, find_issues(text), str(log), text[-LOG_END:])
                )
        if not failure and not log.stat().st_size:  # keep only what says something
            log.unlink()
            if not any(log.parent.iterdir()):
                log.parent.rmdir()
        return not failure

    def _script_step(self, message: dict) -> dict:
        """Do a step for the script. Names such as build.app tell the stage; without one it is a test."""
        if self._stop.is_set():
            return {"ok": False, "text": STOPPED}
        config, name, entry = self.config, message["name"], message["entry"]
        stage, dot, rest = name.partition(".")
        if dot and stage in ("build", "deploy", "test"):
            name = rest
        else:
            stage = {"build": "build", "deploy": "deploy", "flash": "deploy"}.get(name, "test")
        pause = sec_pause_in_run(f"{name} of {config.name}.sh", entry)
        flash = (stage, name) == ("deploy", "flash") and not entry.keys() - PAUSES
        if message["check"]:
            stage = "check"
        if entry.keys() & {"ci", "cd"}:
            return self._id_step(message)
        if entry.keys() & {"tests", "mode"}:
            entry = self._test_ids(name, entry, message["environment"])
        if flash and (stage == "check" or not self._firmware):
            raise ToolError("step flash needs firmware in the TOML file, and is not possible in on_failure.")
        step = None if flash else parse_script_step(config, stage, name, entry)
        report = self._add_step(stage, name)
        name = report.name
        if stage in self._skipped:
            self._skip(report)
            if flash:
                self._actions.restart(config.device)
        elif not self._pause(report, pause):
            pass
        elif flash:
            self._device_step(report, lambda: self._in_project(self._flash))
        else:
            self._kinds[name] = _kind_of_step(step)
            if step.command:
                directory, environment = Path(message["directory"]), message["environment"]
                run = lambda log: self._command(report, step, log, directory, environment)  # noqa: E731
                self._step(report, (lambda log: self._in_project(lambda: run(log))) if stage in ("build", "deploy") else run, step.values)
            else:
                self._device_step(report, lambda: self._test(step), step)
        return _answer([report])

    def _in_project[T](self, action: Callable[[], T]) -> T:
        """Build or flash in the project of the pipeline. It stays reserved until the run ends, because the tests use its files."""
        self._needs_project = True
        self._actions.hold_project(self.config, self.config.directory, self._stop)
        return action()

    def _add_step(self, stage: str, name: str) -> StepReport:
        with self._mutex:
            names, number, first = {report.name for report in self._report.steps}, 2, name
            while name in names:  # for example in a loop
                name, number = f"{first}-{number}", number + 1
            report = StepReport(stage, name)
            self._report.steps.append(report)
            return report

    def _skip(self, report: StepReport) -> None:
        with self._mutex:
            report.status, report.failure = "skipped", SAME_BUILD

    def _test_ids(self, name: str, entry: dict, environment: dict[str, str]) -> dict:
        """Return the settings of a step that runs tests by their CT_ID or DV_ID."""
        where = f"{name} of {self.config.name}.sh"
        ids = [text.strip() for text in entry.get("tests", "").split(",")]
        if wrong := [text for text in ids if not TEST_ID.fullmatch(text)]:
            raise ToolError(f"{where}: {wrong[0]!r} is not a CT_ID or DV_ID such as CT-UART-001 or DV-ERC-*.")
        chosen, wanted = self.config.variables.get("FIXTURE_MODE"), entry.get("mode")
        if chosen and wanted and chosen != wanted:
            raise ToolError(f"{where} always uses --mode {wanted}, so {chosen} cannot be chosen.")
        mode = wanted or environment.get("FIXTURE_MODE") or "mock"
        if mode not in FIXTURE_MODES:
            raise ToolError(f"{where}: --mode must be {' or '.join(FIXTURE_MODES)}.")
        pytest = Path(sys.executable).with_name("lnxdev-pytest")
        program = [str(pytest)] if pytest.exists() else [sys.executable, "-m", "pytest"]  # when the server itself is developed
        command = [*program, "-q", str(tests_folder() / "test_cases"), "--test-id", ",".join(ids), "--fixture-mode", mode]
        return {key: value for key, value in entry.items() if key not in ("tests", "mode")} | {"command": command}

    def _id_step(self, message: dict) -> dict:
        """Do all steps of a CI_ID or CD_ID. Each one is in the report, with the ID in its name."""
        entry = message["entry"]
        if message["check"] or len(entry.keys() - PAUSES) != 1:
            raise ToolError("--ci and --cd need no other options, and are not possible in on_failure.")
        pause = sec_pause_in_run(f"{message['name']} of {self.config.name}.sh", entry)
        steps = self._do_ci(entry["ci"], pause, message["environment"]) if "ci" in entry else self._do_cd(entry["cd"], pause, message["environment"])
        reports = []
        for report in steps:
            reports.append(report)
            if report.status == "failed" or report.failure == STOPPED:
                break
        if "cd" in entry and not self._needs_project:
            self._actions.leave_projects(self.config)
        return _answer(reports)

    def _do_ci(self, ci_id: str, pause: float, environment: dict[str, str]) -> Iterator[StepReport]:
        """Build, verify, and keep the build. The caller stops after a failure, so a bad build is never kept."""
        ci, builds = find_ci(ci_id), Builds(self._results.results)
        if "build" in self._skipped and (source := source_name(ci.directory)):
            try:
                self._built[ci_id] = builds.find(ci_id, source)
            except ToolError:
                pass  # its source is not in the directory of the pipeline, and has changed
            else:
                report = self._add_step("build", ci_id)
                self._skip(report)
                self._note(ci_id, self._built[ci_id].name)
                yield report
                return
        self._built_again = "build" in self._skipped
        try:
            self._actions.hold_project(self.config, ci, self._stop)
        except ToolError as exc:  # another job has built there for too long, or this run was stopped
            report = self._add_step("build", ci_id)
            with self._mutex:
                report.status, report.failure = ("skipped", STOPPED) if self._stop.is_set() else ("failed", str(exc))
            yield report
            return
        with builds.building(ci_id, self._stop) as alone:
            if not alone:  # another run still builds in the same directory
                report = self._add_step("build", ci_id)
                with self._mutex:
                    report.status, report.failure = "skipped", STOPPED
                yield report
                return
            source = source_name(ci.directory)  # before the build: a change during it belongs to the next one
            self._record_source(ci)
            ci = build_environment.choose(ci)
            environment, built_with = build_environment.variables_of(ci, environment), {}
            if ci.environment != Environment():
                report = self._add_step("build", f"{ci_id}.environment")
                self._device_step(report, lambda: self._check_environment(ci, environment, built_with))
                yield report
            for number, (name, entry) in enumerate(ci.steps):
                step = parse_script_step(self.config, "build", name, entry)
                report = self._add_step("build", f"{ci_id}.{name}")
                if self._pause(report, step.sec_pause_in_run + (0 if number else pause)):
                    self._step(report, lambda log: self._ci_command(ci, report, step, log, environment), step.values)
                yield report
            report = self._add_step("build", f"{ci_id}.keep")
            self._device_step(report, lambda: self._keep_build(builds, ci, source, built_with))
            yield report

    def _ci_command(self, ci: CiId, report: StepReport, step: PipelineStep, log: Path, environment: dict[str, str]) -> str:
        if not ci.environment.docker:
            return self._command(report, step, log, ci.directory, environment)
        if step.profiler:  # it would measure the command docker, not the program in the container
            return f"{step.profiler} cannot look into a container. Remove --with {step.profiler}, or give the CI_ID its own tools."
        command, container = docker_build.command(ci.environment.docker, ci.directory, ci.environment.variables, step.command, self._results.path.name)
        place = f"{self._results.progress(self._repetition)}, {report.stage}.{report.name}"
        with docker_build.turn(ci.environment.docker, self._stop, lambda: self._actions.progress(self.config, f"{place}, waiting for Docker"), docker_build.PLACES) as alone:
            if not alone:
                return STOPPED
            self._actions.progress(self.config, f"{place}, in Docker")
            started = datetime.now().astimezone()
            failure = self._command(report, replace(step, command=command), log, ci.directory, environment)
            docker_build.record(self._file(docker_build.LOG), ci.environment.docker, container, step.command, started, "failed" if failure else "passed")
            if failure:
                docker_build.remove(container)  # before the next build begins
                if not self._stop.is_set() and not docker_build.runs():
                    failure = f"{failure} The cause is Docker, not the source: it does not run any more. {docker_build.MISSING}"
        return failure

    def _check_environment(self, ci: CiId, environment: dict[str, str], built_with: dict) -> tuple[str, str]:
        failure, versions = build_environment.check(ci, environment, self._stop, self._results.path.name, self._file(docker_build.LOG))
        built_with.update(build_environment.describe(ci, versions))
        if failure and self._stop.is_set():  # while it waited for the image
            failure = STOPPED
        return failure, build_environment.as_text(built_with)

    def _record_source(self, ci: CiId) -> None:
        """Keep what is in the source of this build. It never stops a build."""
        from sub_mcp.patch import source_changes  # it needs the records of the patches, which need the results

        try:
            changes = source_changes.read_changes(ci.directory)
            source_changes.save(changes, self._file(f"source-{ci.ci_id}"))
            self._source_text[ci.ci_id] = source_changes.in_words(changes)
        except (ToolError, OSError) as exc:
            self._source_text[ci.ci_id] = f"The changes of the source are not recorded: {type(exc).__name__}\n"

    def _keep_build(self, builds: Builds, ci: CiId, source: str | None, built_with: dict) -> tuple[str, str]:
        from sub_mcp.patch import source_changes

        self._built[ci.ci_id] = folder = builds.keep(ci, source, self._results.path.name, built_with)
        self._note(ci.ci_id, folder.name)
        with suppress(OSError):
            source_changes.keep(self._file(f"source-{ci.ci_id}"), folder)
        return "", f"{ci.ci_id} is kept in {folder}.\n{self._source_text.get(ci.ci_id, '')}"

    def _note(self, name: str, build: str) -> None:
        with self._mutex:
            self._report.builds[name] = build

    def _do_cd(self, text: str, pause: float, environment: dict[str, str]) -> Iterator[StepReport]:
        """Bring a kept build onto the board. Without a commit, the one of this run, or else the newest."""
        cd, ci, wanted = find_cd(text)
        if cd.board != self.config.device:
            raise ToolError(f"{cd.cd_id} is for {cd.board}, but the board of {self.config.name} is {self.config.device or 'not set: add device'}.")
        report = self._add_step("deploy", f"{cd.cd_id}.{'flash' if ci.firmware else 'build'}")
        try:
            build = None if wanted else self._built.get(ci.ci_id)
            build = build or Builds(self._results.results).find(ci.ci_id, wanted)
            check_flash(cd)
            self._flash_text = f"{name_of_firmware(build / ci.firmware, cd.flash.chip)}{build_environment.as_text(Builds.environment(build))}" if ci.firmware else ""
            self._flash_speed = cd.flash.speed_khz
        except ToolError as exc:
            with self._mutex:
                report.status, report.failure = "failed", str(exc)
            yield report
            return
        device, name = self.config.device, f"{ci.ci_id}@{build.name}"
        if ci.firmware:  # GDB and the profiler need the symbols of this build
            self._firmware = build / ci.firmware
            self.config = replace(self.config, firmware=str(self._firmware))
        if "deploy" in self._skipped and not self._built_again:
            reason = self._actions.other_firmware(device, self._firmware) if ci.firmware else ""
            if not reason:
                self._skip(report)
                self._note(cd.cd_id, name)
                if ci.firmware:
                    self._actions.restart(device)
                yield report
                return
            self._flash_reason = f"{reason} So it is flashed again.\n"
        if self._pause(report, pause):
            self._device_step(report, self._flash if ci.firmware else lambda: ("", f"The build is in {build}.\n"))
        if report.status == "passed":
            self._note(cd.cd_id, name)
        yield report
        for step_name, entry in cd.steps:
            step = parse_script_step(self.config, "deploy" if entry.get("command") else "test", step_name, entry)
            report = self._add_step("deploy", f"{cd.cd_id}.{step_name}")
            if self._pause(report, step.sec_pause_in_run):
                if step.command:
                    self._step(report, lambda log: self._command(report, step, log, build, environment), step.values)
                else:
                    self._device_step(report, lambda: self._test(step), step)
            yield report

    def _skip_stages(self) -> None:
        with self._mutex:
            for step in self._report.steps:
                if step.stage in self._skipped:
                    step.status, step.failure = "skipped", SAME_BUILD
        if self._firmware and "deploy" in self._skipped:
            self._actions.restart(self.config.device)

    def _keep_uart_log(self) -> None:
        """Keep the log from before the kernel is asked: its answers come on the console as well, and would push out the start."""
        if self._used_board():
            try:
                self._uart_log = self._actions.uart_log(self.config.device)
            except ToolError:
                pass

    def _used_board(self) -> bool:
        return bool(self.config.device and (self._find_started("deploy") or self._find_started("test")))

    def _save_kernel_log(self) -> None:
        """Keep what the kernel has reported: on this server during the run, and on a board with Linux since its start."""
        found = []
        if self._kernel_since is not None:
            try:
                found.append(("dmesg", select(read_server(), "debug", self._kernel_since)))
            except ToolError:
                pass
        if self._used_board():
            try:
                found.append(("dmesg-board", self._actions.kernel_log(self.config.device)))
            except ToolError:
                pass
        for name, messages in found:
            if not messages:
                continue
            path = self._file(f"log-{name}.log")  # a step has another prefix
            try:
                path.write_text(as_text(messages), encoding="utf-8")
            except OSError:
                continue
            important = {id(entry) for entry in select(messages, "warn")}  # the file has all of them
            issues = [
                Issue("error" if entry.level in ("emerg", "alert", "crit", "err") else "warning", number, 1, entry.text[:ISSUE_LENGTH])
                for number, entry in enumerate(messages, 1) if id(entry) in important
            ]  # fmt: skip
            if not issues:
                continue
            issues.sort(key=lambda issue: issue.level != "error")
            with self._mutex:
                self._report.steps.append(StepReport("diagnose", name, "passed", issues=issues[:MAX_ISSUES], log=str(path)))

    def _save_kernel_state(self) -> None:
        """Keep what /proc and /sys tell at the moment of the failure. Only something unusual is in the report."""
        texts = {"proc-sys": kernel_state.read_server()}
        if self._used_board():
            try:
                texts["proc-sys-board"] = self._actions.kernel_state(self.config.device)
            except ToolError:
                pass
        for name, text in texts.items():
            if not text:
                continue
            path = self._file(f"log-{name}.log")
            try:
                path.write_text(text, encoding="utf-8")
            except OSError:
                continue
            if warnings := kernel_state.parse(text).warnings:
                issues = [Issue("warning", 1, 1, warning) for warning in warnings]
                with self._mutex:
                    self._report.steps.append(StepReport("diagnose", name, "passed", issues=issues, log=str(path)))

    def _save_uart_log(self, device: str) -> None:
        """Keep what the board printed during the whole run: a crash during another step appears only there."""
        path = self._file("log-uart.log")
        try:
            if not (text := self._uart_log or self._actions.uart_log(device)):
                return
            path.write_text(text, encoding="utf-8")
        except (OSError, ToolError):
            return
        with self._mutex:
            failed = any(step.status == "failed" for step in self._report.steps)
            if failed and (issues := find_issues(_ECHO.sub("", text))):
                self._report.steps.append(StepReport("diagnose", "uart", "passed", issues=issues, log=str(path)))

    def _ended_early(self) -> bool:
        steps = [step for step in self._report.steps if step.stage != "check"]
        if self._script_stopped:
            return not any(step.status == "failed" for step in steps)
        return not any(step.status == "failed" for step in steps) and any(
            step.status == "waiting" or step.failure == STOPPED for step in steps
        )

    def _find(self, stage: str, name: str) -> StepReport:
        return next(step for step in self._report.steps if (step.stage, step.name) == (stage, name))

    def _find_started(self, stage: str) -> bool:
        return any(step.stage == stage and step.status != "waiting" for step in self._report.steps)

    def _stage(self, stage: str, steps: list[PipelineStep]) -> bool:
        """Run steps one after another until one fails, and return whether all of them passed."""
        return all(not self._stop.is_set() and self._run_step(stage, step) for step in steps)

    def _run_step(self, stage: str, step: PipelineStep) -> bool:
        report = self._find(stage, step.name)
        if not self._pause(report, step.sec_pause_in_run):
            return False
        if step.command:
            return self._step(report, lambda log: self._command(report, step, log), step.values)
        return self._device_step(report, lambda: self._test(step), step)

    def _pause(self, report: StepReport, seconds: float) -> bool:
        """Wait before a step, and return whether it can start. The board and the instruments stay reserved."""
        if not seconds and not self._stop.is_set():
            return True
        with self._mutex:
            report.status, report.sec_pause_in_run = "running", seconds
        self._actions.progress(
            self.config, f"{self._results.progress(self._repetition)}, pause of {seconds:g} s before {report.stage}.{report.name}"
        )
        if self._stop.wait(seconds):
            with self._mutex:
                report.status, report.failure = "skipped", STOPPED
            return False
        return True

    def _command(
        self, report: StepReport, step: PipelineStep, log: Path, directory: Path | None = None, environment: dict | None = None
    ) -> str:
        if self.config.device and report.stage != "build":
            self._actions.require_lock(self.config.device)
        stop = None if report.stage == "deploy" else self._stop  # a deployment that is cut off can leave a broken board
        command, output = step.command, profiler_output(step.profiler, log)
        if step.profiler:
            command = profiler_command(step.profiler, command, output)
        is_pytest = report.stage in ("test", "check") and any("lnxdev-pytest" in part or part == "--test-id" for part in step.command)
        opens_uart = self.config.device and is_pytest
        alone = self._actions.tool(self.config, step.profiler, self._stop) if step.profiler in ONE_AT_A_TIME else nullcontext()
        with alone, self._actions.uart_for_tests(self.config.device) if opens_uart else nullcontext() as virtual_uart:
            if virtual_uart:  # so that a test in mock mode sees the firmware that CD has started
                environment = {**(os.environ if environment is None else environment), "BOARD_UART": virtual_uart}
            failure = run_command(command, directory or self.config.directory, step.timeout_seconds, log, stop, environment,
                                  cleanup_seconds=CLEANUP_SECONDS if is_pytest else 0)  # fmt: skip
        if opens_uart:
            self._add_serial_of_tests()
        if step.profiler:
            profile = profiler_result(step.profiler, output)
            with self._mutex:
                report.profile = profile
            failure = profiler_failure(step.profiler, failure, profile)
        return failure

    def _add_serial_of_tests(self) -> None:
        """Put what the tests have read into the UART log of the run: they had the serial port meanwhile."""
        parts, added = [], {}
        for path in sorted(run_files(self._repetition, "test-*.log"), key=lambda path: path.stat().st_mtime):
            with suppress(OSError):
                _, found, serial = path.read_text(encoding="utf-8", errors="replace").partition(f"\n{SERIAL_LOG}")
                written = path.stat().st_mtime_ns
                if found and self._serial_added.get(path) != written:  # a test can run again in a later step
                    added[path] = written
                    name = path.stem.removeprefix(f"{self._repetition.name}-test-")
                    lines = itertools.takewhile(str.strip, serial.split("\n")[1:])
                    parts.append("\n".join([f"--- {name} had the serial port, seconds since its start ---", *lines]))
        if parts:
            with suppress(ToolError):
                self._actions.add_uart_log(self.config.device, "\n" + "\n".join(parts) + "\n--- end of the tests ---\n")
                self._serial_added.update(added)

    def _flash(self) -> tuple[str, str]:
        failure, text = self._actions.flash(self.config.device, self._firmware, self._flash_speed)
        return failure, f"{self._flash_reason}{text}\n{self._flash_text}"

    def _test(self, step: PipelineStep) -> tuple[str, str]:
        if step.measure:
            return self._actions.measure(step.measure, step.channels)
        if step.spi or step.i2c:
            return self._actions.transfer(step)
        return self._actions.test(self.config.device, self._firmware, step)

    def _diagnose(self) -> None:
        try:
            result = self._actions.diagnose(self.config.device)
        except ToolError:
            return
        if result:
            report = StepReport("diagnose", "crash")
            with self._mutex:
                self._report.steps.append(report)
            self._device_step(report, lambda: result)

    def _device_step(self, report: StepReport, action: Callable[[], tuple[str, str]], step: PipelineStep | None = None) -> bool:
        def run(log: Path) -> str:
            failure, text = action()
            log.write_text(text, encoding="utf-8")
            return failure

        return self._step(report, run, step.values if step else None)

    def _step(
        self, report: StepReport, action: Callable[[Path], str], limits: dict[str, dict[str, float]] | None = None
    ) -> bool:
        kind = report.stage
        if kind in ("test", "check"):
            kind = self._kinds[report.name] or kind
        elif kind == "diagnose":
            kind = "debug"
        try:
            log = self._file(f"{kind}-{report.name}.log")
            log.touch()
        except OSError as exc:
            with self._mutex:
                report.status, report.failure = "failed", f"Cannot write to {self._repetition.parent}: {exc.strerror}"
            return False
        with self._mutex:
            report.status, report.log = "running", str(log)
        self._actions.progress(self.config, f"{self._results.progress(self._repetition)}, {report.stage}.{report.name}")
        start, skipped = time.monotonic(), ""
        started, before = datetime.now().astimezone().isoformat(timespec="seconds"), self._test_files()
        try:
            with self._report_output(log):
                failure = action(log)
        except NotAvailable as exc:
            failure, skipped = "", str(exc)
        except Exception as exc:
            failure = str(exc) or repr(exc)
        if failure == STOPPED:
            failure, skipped = "", STOPPED
        with log.open("rb") as file:
            file.seek(max(0, log.stat().st_size - LOG_READ_LIMIT))
            text = file.read().decode(errors="replace")
        with log.open(encoding="utf-8", errors="replace") as file:
            issues, values = find_issues(file), {}  # of the whole log, however long it is
        tests = [path for path, changed in self._test_files().items() if before.get(path) != changed]
        if not failure and not skipped and (failed := _failed_tests(tests)):  # such as pytest in a pipe, where the exit code is lost
            failure = f"{', '.join(failed)} failed, but the command of this step has ended without an error."
        if not failure and not skipped and _all_skipped(tests):
            reasons = re.findall(r"(?m)^SKIPPED \[\d+\] [^:]+(?::\d+)?: (.+)$", _ANSI.sub("", text))
            skipped = f"Every test of this step was skipped. {' '.join(dict.fromkeys(reasons))}".strip()[:500]
        if limits and not failure and not skipped:
            values, failure = check_values(text, limits)
        with self._mutex:
            report.status = "failed" if failure else "skipped" if skipped else "passed"
            report.seconds = round(time.monotonic() - start, 1)
            report.failure, report.issues, report.values = failure or skipped, issues, values
            report.log_end = _ANSI.sub("", text)[-LOG_END:] if failure else ""
        self._save_step(report, log, started, tests)
        return not failure

    @contextmanager
    def _report_output(self, log: Path) -> Iterator[None]:
        """Tell the Main MCP every few seconds when the step has last printed something. Without a new output nothing is sent, so the time stays: the step is slow or hangs."""
        ended = threading.Event()
        try:
            seconds = load_monitor_config().output_seconds
        except ToolError:  # the Monitor MCP reports the mistake in the settings
            seconds = MonitorConfig().output_seconds

        def report() -> None:
            read = lines = 0
            while not ended.wait(seconds):
                with suppress(OSError), log.open("rb") as file:
                    file.seek(read)
                    before = read
                    for part in iter(lambda: file.read(1 << 20), b""):
                        read, lines = read + len(part), lines + part.count(b"\n")
                    if read > before:
                        self._actions.output(self.config, f"last output {datetime.fromtimestamp(log.stat().st_mtime):%H:%M:%S}, {lines} lines")

        thread = threading.Thread(target=report, daemon=True)
        thread.start()
        try:
            yield
        finally:
            ended.set()
            thread.join()

    def _test_files(self) -> dict[Path, int]:
        """Return the results of the CT_IDs and DV_IDs of this repetition, and when each was written."""
        found = {}
        for path in run_files(self._repetition, "test-*.json"):
            with suppress(OSError):  # deleted meanwhile
                found[path] = path.stat().st_mtime_ns
        return found

    def _save_step(self, report: StepReport, log: Path, started: str, tests: list[Path]) -> None:
        """Write the result of a step next to its log: run-001-test-uart.json next to run-001-test-uart.log."""
        path = log.with_suffix(".json")
        if path.exists():  # a step can have the name of its test
            path = log.with_suffix(STEP_FILE)
        data = {"run_id": self._results.path.name, "repetition": self._repetition.name, "step": f"{report.stage}.{report.name}", "started": started}
        data |= {key: value for key, value in asdict(report).items() if key not in ("stage", "name", "log", "log_end")}
        data |= {"log": log.name, "tests": [test.name.removeprefix(f"{self._repetition.name}-test-").removesuffix(".json") for test in tests]}
        with suppress(OSError):  # the report of the run has it as well
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _failed_tests(paths: Iterable[Path]) -> list[str]:
    """Return the CT_IDs and DV_IDs that have failed."""
    found = []
    for path in paths:
        with suppress(OSError, ValueError, KeyError, TypeError):
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["status"] == "FAIL":
                found.append(str(data["test_id"]))
    return sorted(found)


def _all_skipped(paths: Iterable[Path]) -> bool:
    """Return whether there are results of CT_IDs or DV_IDs, and all of these tests were skipped. The file of a step is not one of them."""
    found = []
    for path in paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if "test_id" in data:
                found.append(str(data["status"]))
        except (OSError, ValueError, KeyError, TypeError):
            return False  # not known, so the result of the step counts
    return bool(found) and set(found) == {"SKIP"}


def _answer(reports: list[StepReport]) -> dict:
    """Tell the script how its step ended."""
    lines = [f"{report.status} {report.stage}.{report.name} {report.seconds:g} s {report.failure}".rstrip() for report in reports]
    return {"ok": all(report.status != "failed" and report.failure != STOPPED for report in reports), "text": "\n".join(lines)}


def _kind(config: PipelineConfig) -> str:
    return config.kind[0].upper() + config.kind[1:]


def _kind_of_step(step: PipelineStep) -> str:
    """Return the start of the name of its log, or "" for the stage of the step."""
    if step.gdb:
        return "debug"
    if step.profile_seconds or step.profiler:
        return "profiling"
    return ""


def _devices(config: PipelineConfig) -> set[str]:
    """Return the board and the instruments of a run."""
    steps = [*config.test, *config.check]
    entry = None
    with suppress(ToolError):  # without settings there is only the name of the board
        entry = load_config().devices.get(config.device) if config.device else None
    own = [*entry.equipments, *([entry.power.supply] if entry.power else [])] if entry else []  # reserved together with the board
    return {name for name in (config.device, *own, *config.uses, *(used for step in steps for used in step.uses)) if name}


class PipelineRuns:
    """The runs of one agent connection. Without a result directory, results are deleted when it closes."""

    def __init__(self, actions: DeviceActions) -> None:
        self._actions = actions
        self._runs: dict[str, Run] = {}  # the newest repetition of each RUN_ID
        self._mutex = threading.Lock()
        self._temporary: tempfile.TemporaryDirectory | None = None

    def result_folder(self, config: PipelineConfig, results: Path | None, folder: str = "") -> ResultFolder:
        """Return the folder for one or more runs of a pipeline that belong together. folder is a BOARD_ID, if it is not that of the pipeline."""
        with self._mutex:
            if results is None:
                if self._temporary is None:
                    self._temporary = tempfile.TemporaryDirectory(
                        prefix="lnxdev-mcp-result-", ignore_cleanup_errors=True
                    )
                results = Path(self._temporary.name)
        job = ResultFolder(config.name, results, config.device, self._actions.label(config), folder or self._actions.folder(config))
        job.test_id, job.fixture_mode = (config.variables.get(name, "") for name in ("TEST_ID", "FIXTURE_MODE"))
        from pipeline_runner.run_environment import describe_environment  # it needs the devices, which need this module

        with suppress(ToolError, KeyError):  # a board that is not in the settings
            job.environment = describe_environment(config, job.board, job.hw_ids)
        return job

    def start(self, config: PipelineConfig, results: ResultFolder, same_build: bool = False) -> str:
        """Start a run and return its RUN_ID. same_build skips build, deploy, and flash, because the board already has this build."""
        if config.device and config.kind != "test":  # a test takes its board itself, see reserve
            self._actions.require_lock(config.device)
        with self._mutex:
            for run in self._runs.values():
                if run.done:
                    continue
                same_test = config.kind != "test" or run.config.variables == config.variables
                if (run.config.name, run.config.directory) == (config.name, config.directory) and same_test:
                    text = f"{_kind(config)} {config.variables.get('TEST_ID', config.name)} is still running in {config.directory}."
                    raise DeviceBusy(text) if config.kind == "test" else ToolError(text)  # a test waits for its turn
                # What an agent has locked itself, all its runs can use, but only one after another.
                if both := sorted(_devices(run.config) & _devices(config)):
                    text = f"{_kind(run.config)} {run.config.variables.get('TEST_ID') or run.config.name} is still using {', '.join(both)}."
                    raise DeviceBusy(text) if config.kind == "test" else ToolError(text)
            run = Run(config, self._actions, results, same_build)
            self._runs[results.reserve()] = run
            return results.reserve()

    def report(self, run_id: str, wait_seconds: float) -> PipelineReport:
        return self._find(run_id).report(wait_seconds)

    def stop(self, run_id: str) -> PipelineReport:
        run = self._find(run_id)
        run.stop()
        return run.report(STOP_SECONDS)

    def request_stop(self, run_id: str) -> None:
        self._find(run_id).stop()

    def close(self) -> None:
        """End all commands and delete the temporary results, before this process ends without cleaning up."""
        _kill_all()
        if self._temporary:
            self._temporary.cleanup()

    def _find(self, run_id: str) -> Run:
        with self._mutex:
            if run_id not in self._runs:
                raise ToolError(f"No pipeline run {run_id} in this connection.")
            return self._runs[run_id]
