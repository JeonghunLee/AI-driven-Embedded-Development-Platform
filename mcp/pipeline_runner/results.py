"""Failure rates, and the folder in which the runs of a pipeline keep their logs and reports."""

import fcntl
import getpass
import json
import math
import os
import re
import socket
import time
from collections import Counter
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from statistics import median
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import CD_ID, CI_ID, HW_ID, TEST_JOB, load_config, load_ids
from pipeline_runner.result_folders import NO_BOARD, find_job, find_jobs, job_folders, run_file, run_files, run_reports, step_file
from pipeline_runner.test_results import TestStatistics, file_links, files_cell, read_tests, test_table

if TYPE_CHECKING:
    from pipeline_runner.pipeline import PipelineReport

MIN_RUNS = 5  # with fewer runs, an estimate would be a guess
MAX_FAILURES = 50  # in the page for people; report.json names all failed runs
MAX_CAPTURES = 60  # in the page for people; all of them are in the folders of the runs
MAX_RUNS = 30  # only the latest ones, because the build time changes with the code


@dataclass
class Statistics:
    runs: int
    failed_runs: int
    failure_percent: float
    # The true rate is in this range with 95 % confidence. More runs make it narrower.
    lowest_percent: float
    highest_percent: float
    failures_by_step: dict[str, int]


def failed_steps(report: "PipelineReport") -> list[str]:
    return [f"{step.stage}.{step.name}" for step in report.steps if step.status == "failed"]


def measure(reports: "Iterable[PipelineReport]") -> Statistics:
    reports = list(reports)
    steps = Counter(name for report in reports for name in failed_steps(report))
    return estimate(len(reports), sum(not report.passed for report in reports), steps)


def estimate(runs: int, failed: int, steps: Counter[str]) -> Statistics:
    """Estimate how likely a run fails, with the Wilson score interval."""
    rate, z = failed / runs, 1.96
    center = (rate + z * z / (2 * runs)) / (1 + z * z / runs)
    margin = z * math.sqrt(rate * (1 - rate) / runs + z * z / (4 * runs * runs)) / (1 + z * z / runs)
    return Statistics(
        runs=runs,
        failed_runs=failed,
        failure_percent=round(100 * rate, 1),
        lowest_percent=round(100 * max(0, center - margin), 1),
        highest_percent=round(100 * min(1, center + margin), 1),
        failures_by_step=dict(steps.most_common()),
    )


def describe_statistics(statistics: Statistics) -> str:
    return (
        f"{statistics.failed_runs} of {statistics.runs} runs failed: {statistics.failure_percent:g}% "
        f"(95% confidence: {statistics.lowest_percent:g}% to {statistics.highest_percent:g}%)"
    )


@dataclass
class TimeEstimate:
    runs: int  # number of earlier runs behind it
    usual_seconds: float  # median
    slow_seconds: float  # 90 % of the runs are faster
    usual_end: str
    slow_end: str


def estimate_end(results: Path | None, pipeline: str, directory: str, device: str | None, since: str) -> TimeEstimate | None:
    """Estimate when a run ends, from the latest passed runs of the same steps on the same device."""
    durations = _durations(results, pipeline, directory, device) if results else []
    if len(durations) < MIN_RUNS:
        return None
    usual, slow = median(durations), sorted(durations)[math.ceil(0.9 * len(durations)) - 1]
    start = datetime.fromisoformat(since)
    ends = [(start + timedelta(seconds=seconds)).isoformat(timespec="seconds") for seconds in (usual, slow)]
    return TimeEstimate(len(durations), round(usual, 1), round(slow, 1), *ends)


def _durations(results: Path, pipeline: str, directory: str, device: str | None) -> list[float]:
    durations: list[float] = []
    steps = None  # of the latest run; older runs count only if the pipeline was the same
    for job in find_jobs(results, "report.json"):
        if not re.fullmatch(rf"\d{{8}}-\d{{6}}-{re.escape(pipeline)}(-\d+)?", job.parent.name):
            continue
        summary = _read(job)
        if [summary.get(key, "") for key in ("pipeline", "directory", "device")] != [pipeline, directory, device]:
            continue
        for path in run_reports(job.parent):
            report = _read(path)
            if not report.get("passed"):
                continue
            names = [(step["stage"], step["name"], step["status"]) for step in report["steps"]]
            steps = steps or names
            if names == steps:
                durations.append(sum(step["seconds"] + step.get("sec_pause_in_run", step.get("pause_seconds", 0)) for step in report["steps"]))
            if len(durations) == MAX_RUNS:
                return durations
    return durations


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}  # deleted meanwhile, or damaged


class ResultFolder:
    """<results>/<BOARD_ID>/<RUN_ID> with the files of all repetitions, such as run-001-report.json, and the statistics of all of them in report.json."""

    def __init__(self, pipeline: str, results: Path, device: str | None = None, board: str = "", folder: str = NO_BOARD) -> None:
        """folder is the BOARD_ID, and board how the reports call it, such as "HIL BD-ESP32"."""
        self.results, self.folder, self._folder = results, folder, results / folder
        self._pipeline, self._device, self.board = pipeline, device, board
        self._started = 0
        self._first = self._begin = (datetime.now().astimezone(), time.monotonic())  # of the job, and of the repetition that runs
        self._finished = 0
        self._failed: list[str] = []
        self._failures: list[tuple[str, PipelineReport]] = []  # the first ones, for the page
        self._steps: Counter[str] = Counter()
        self._tests: dict[str, TestStatistics] = {}
        self.captures: list[tuple[str, Path]] = []  # titles and SVG files of the last run
        self._text = ""  # of the page, without the summary
        self.planned: int | None = None  # number of runs, if it is known
        self.interval = 0.0  # seconds of pause between two runs
        self.environment: dict[str, str] = {}  # server, board, source, and instruments: the first table of the page
        self.test_id = self.fixture_mode = ""  # what was asked for, such as CT-UART-* and mock
        self._hw_ids: list[str] | None = None  # of a stored job; the board can have other designs today
        self.issue: int | None = None  # ISSUE_ID of the GitHub issue that has asked for the job
        self.path: Path | None = None  # its name is the RUN_ID; created by reserve() or the first run
        self.summary: dict | None = None  # of all finished runs, as in report.json

    @classmethod
    def stored(cls, job: Path, results: Path, data: dict, last: str) -> "ResultFolder":
        """Return the folder of a job that has ended, from its report.json. last is its last finished run, such as run-001."""
        folder = cls(data["pipeline"], results, data["device"], data["board"], job.parent.relative_to(results).as_posix())
        folder.path, folder.summary, folder.environment = job, data, data["environment"]
        folder.interval, folder.issue, folder._hw_ids = data.get("sec_run_interval", 0), data.get("issue"), data["hw_ids"]
        folder._read_tests(job / last)  # for the captures; the statistics of all runs are stored
        names = TestStatistics.__dataclass_fields__
        folder._tests = {name: TestStatistics(**{key: value for key, value in test.items() if key in names}) for name, test in data["tests"].items()}
        return folder

    def reserve(self) -> str:
        """Create the folder and return its name, the RUN_ID. All repetitions belong to it."""
        if self.path is None:
            try:
                self.path = self._create()
            except OSError as exc:
                raise ToolError(f"Cannot write to {self._folder}: {exc.strerror}") from exc
        return self.path.name

    def discard(self) -> None:
        """Delete the folder again if nothing has run."""
        if self.path and not self._started:
            with suppress(OSError):  # not empty
                self.path.rmdir()

    def add_run(self, started: tuple[datetime, float] | None = None) -> Path:
        """Return the start of all files of the next repetition: <RUN_ID>/run-001. See run_file. started: it began earlier, at this time."""
        self.reserve()
        now = time.monotonic()
        if self._started and not started:  # counted from the first run: a clock that is set meanwhile must not mix up their order
            started = self._first[0] + timedelta(seconds=now - self._first[1]), now
        self._begin = started or (datetime.now().astimezone(), now)
        if not self._started:
            self._first = self._begin
        self._started += 1
        return self.path / f"run-{self._started:03}"

    def _what_runs(self) -> str:
        """Return the second part of the RUN_ID: the PIPELINE_ID, CI_ID, or CD_ID; for tests their CT_ID or DV_ID, or the HW_ID if several checks of one design run."""
        if self._pipeline != TEST_JOB or not self.test_id:
            return self._pipeline
        tests, design = self.test_id.split(","), self.folder.rpartition("/")[2]
        if len(tests) == 1:
            return tests[0].replace("*", "all")
        if HW_ID.fullmatch(design):
            return design
        groups = {test.rpartition("-")[0] for test in tests}
        return f"{groups.pop() if len(groups) == 1 else tests[0][:2]}-several"

    def _create(self) -> Path:
        self._folder.mkdir(parents=True, exist_ok=True)
        name, number = f"{datetime.now():%Y%m%d-%H%M%S}-{self._what_runs()}", 1
        with (self.results / ".lock").open("w") as file:  # another agent may start in the same second, also on another board
            fcntl.flock(file, fcntl.LOCK_EX)
            while job_folders(self.results, job := name if number == 1 else f"{name}-{number}"):
                number += 1
            path = self._folder / job
            path.mkdir()
        return path

    def finish_run(self, run: Path, report: "PipelineReport") -> None:
        """Save the report of a run and update the statistics. A stopped run says nothing about the board."""
        report.started, report.ended, report.total_seconds = _times(self._begin)
        _write(run_file(run, "report.json"), asdict(report))
        if report.stopped:
            return
        self._finished += 1
        self._steps.update(failed_steps(report))
        if not report.passed:
            self._failed.append(run.name)
            if len(self._failures) < MAX_FAILURES:
                self._failures.append((run.name, report))
        self._read_tests(run)
        statistics = estimate(self._finished, len(self._failed), self._steps)
        started, ended, total = _times(self._first)
        self.summary = {
            "run_id": self.path.name,
            "pipeline": self._pipeline,
            "directory": report.directory,
            "device": self._device,
            "board": self.board,
            "environment": self.environment,
            "hw_ids": self.hw_ids,
            "test_id": self.test_id,
            "fixture_mode": self.fixture_mode,
            "issue": self.issue,
            "started": started,
            "ended": ended,
            "total_seconds": total,
            "statistics": asdict(statistics),
            "sec_run_interval": self.interval,
            "failed_runs": self._failed,
            "tests": self.tests,
        }
        _write(self.path / "report.json", self.summary)
        self._text = self._page(statistics, run.name, report)
        _replace(self.path / "report.md", self._text)

    @property
    def hw_ids(self) -> list[str]:
        """The design that was checked, or all designs in the board, each with its version."""
        if self._hw_ids is not None:
            return self._hw_ids
        name = self.folder.rpartition("/")[2]
        if HW_ID.fullmatch(name):
            return [name]
        try:
            entry = load_config().devices.get(name)
        except ToolError:
            return []
        return list(entry.hw_ids) if entry else []

    @property
    def tests(self) -> dict[str, dict]:
        """The results of each test in all finished runs, as in report.json."""
        return {name: asdict(test) for name, test in self._tests.items()}

    def _read_tests(self, run: Path) -> None:
        self.captures = []
        for test in read_tests(run):
            self._tests.setdefault(test.name, TestStatistics()).add(test)
            self.captures += [(f"{test.name}: {title}", path) for title, path in test.captures if path.is_file()]
        known = {path for _, path in self.captures}
        others = [path for path in run_files(run, "*.svg") if path not in known]
        self.captures += [(path.stem.removeprefix(f"{run.name}-"), path) for path in others]

    def progress(self, run: Path) -> str:
        """Return for example "run-037 of 100, 2 failed"."""
        text = run.name
        if self.planned and self.planned > 1:
            text += f" of {self.planned}"
        return text + (f", {len(self._failed)} failed" if self._failed else "")

    def add_summary(self, model: str, summary: str) -> None:
        """Keep what the local LLM wrote in the report for people, marked as unverified."""
        if self.path is None or not self._text:
            return
        quoted = "\n".join(f"> {line}".rstrip() for line in summary.splitlines())
        title = f"## Summary by {model} (local LLM, unverified)"
        _replace(self.path / "report.md", f"{self._text}\n{title}\n\n{quoted}\n")

    def _page(self, statistics: Statistics, last: str, report: "PipelineReport") -> str:
        """Return the report for people as Markdown."""
        lines = [
            f"# {self._pipeline}: {self.board}",
            "",
            *environment_table(self.environment, report.builds),
            "",
            *result_table("Summary", self.summary, self.path.name, failed=self._steps),
            *([f"| GitHub Issue | #{self.issue} |"] if self.issue else []),
            f"| Directory | {_code(report.directory)} |",
        ]
        lines += ["", "### Run Steps", "", *which_run(self.summary["statistics"]["runs"]), "| Step | Result | Pause before | Seconds | Values | Log, JSON |", "|---|---|---|---|---|---|"]
        for step in report.steps:
            values = ", ".join(f"{name} = {value:g}" for name, value in step.values.items())
            found = [("Log", step.log), ("JSON", step.log and step_file(Path(step.log)))]
            files = [f"[{title}]({_link(self.path, str(path))})" if path else "-" for title, path in found]
            lines.append(f"| {step.stage}.{step.name} | {step.status} | {step.sec_pause_in_run:g} | {step.seconds:g} | {values} | {files_cell(*files)} |")
        lines.append(f"| **Total** | | | **{report.total_seconds:g}** | | |")
        if self._failures:
            lines += ["", "## Failures", "", "| Run | Step | Reason | First error or warning | Log |", "|---|---|---|---|---|"]
            for name, failed in self._failures:
                for step in failed.steps:
                    if step.status == "failed":
                        issue = _code(step.issues[0].text) if step.issues else ""
                        log = f"[log]({_link(self.path, step.log)})" if step.log else ""
                        lines.append(f"| {name} | {step.stage}.{step.name} | {_code(step.failure)} | {issue} | {log} |")
            if len(self._failed) > len(self._failures):
                lines += ["", f"Only the first {len(self._failures)} of {len(self._failed)} failed runs are listed."]
        lines += test_table(self.tests, self.path / last)
        if self.captures:
            lines += ["", f"## Captures: {last}"]
        for title, path in self.captures[:MAX_CAPTURES]:
            title = re.sub(r"[\[\]\n|`]", " ", title)
            lines += ["", f"**{title}**", "", f"![{title}]({_link(self.path, str(path))})"]
        return "\n".join(lines) + "\n"


def ci_cd_results(reports: Iterable["PipelineReport"]) -> dict[str, dict]:
    """Return how often each CI_ID and CD_ID has passed, in the order of the steps. The time is that of the last run that did it."""
    found: dict[str, dict] = {}
    for report in reports:
        steps: dict[str, list] = {}
        for step in report.steps:
            name = step.name.partition(".")[0]  # such as CI-ESP32-001.build
            if CI_ID.fullmatch(name) or CD_ID.fullmatch(name):
                steps.setdefault(name, []).append(step)
        for name, own in steps.items():
            entry = found.setdefault(name, {"passed": 0, "failed": 0, "skipped": 0, "seconds": 0, "build": ""})
            states = {step.status for step in own}
            state = "failed" if "failed" in states else "passed" if "passed" in states else "skipped"
            entry[state] += 1
            entry["build"] = report.builds.get(name, entry["build"])
            if state != "skipped":
                entry["seconds"] = round(sum(step.seconds for step in own), 1)
    if found:
        try:
            ci_ids, cd_ids, _ = load_ids()
        except ToolError:
            ci_ids, cd_ids = {}, {}
        for name, entry in found.items():
            known = ci_ids.get(name) or cd_ids.get(name)
            entry["description"] = redact(known.description) if known else ""  # not the build: CI-A-001@6a48ae7 looks like an e-mail address
    return found


def ci_cd_table(results: dict[str, dict], steps: list[dict] = (), base: str = "") -> list[str]:
    """Return one row for each CI_ID and CD_ID: what it does, whether it has passed, which build it was, and the files of its steps."""
    more = steps and base
    lines = ["| CI_ID / CD_ID | Description | Result | Passed runs | Build | Time (s) |" + (" Log, JSON |" if more else ""), "|---|---|---|---|---|---:|" + ("---|" if more else "")]
    for name, entry in results.items():
        result = "**FAIL**" if entry["failed"] else "**PASS**" if entry["passed"] else "SKIP"
        runs = entry["passed"] + entry["failed"] + entry["skipped"]
        lines.append(f"| {name} | {_code(entry['description']).strip('`')} | {result} | {entry['passed']} of {runs} | {entry['build'] or '-'} | {entry['seconds']:g} |" + (f" {file_links([step for step in steps if step['step'].partition('.')[2].startswith(f'{name}.')], base, True)} |" if more else ""))
    return lines


def build_rows(builds: dict[str, str]) -> list[str]:
    """Return two columns for each CI_ID and CD_ID: which build CI has kept, and which one is on the board."""
    return [f"{name[:2]}_ID {name} | {'build' if name.startswith('CI') else 'on the board:'} {build}" for name, build in builds.items()]


def environment_table(environment: dict[str, str], builds: dict[str, str]) -> list[str]:
    """Return the first part of every result: where it has run, and with which builds."""
    rows = [f"| {name} | {value} |" for name, value in environment.items()]
    return ["## Environment", "", "| Item | Value |", "|---|---|", *rows, *(f"| {row} |" for row in build_rows(builds))]


def result_table(title: str, summary: dict, run_id: str, ids: Iterable[tuple[str, str]] = (), failed: Iterable[str] = ()) -> list[str]:
    """Return the second part of every result: passed or failed, how often, which IDs, when, and how long."""
    statistics = Statistics(**summary["statistics"])
    return [
        f"## {title}", "", "| Item | Value |", "|---|---|",
        f"| **Result** | **{'FAIL' if statistics.failed_runs else 'PASS'}** |",
        f"| Runs | {describe_statistics(statistics)} |",
        *([f"| Failed steps | {', '.join(names)} |"] if (names := sorted(failed)) else []),
        *(f"| {name} | {value} |" for name, value in ids),
        f"| RUN_ID | {run_id} |",
        *([f"| **Execution date** | {_clock(summary['started'])} |", f"| **Total time** | {describe_total(summary)} |"] if summary.get("total_seconds") is not None else []),
        f"| Pause between runs | {describe_interval(summary.get('sec_run_interval', summary.get('interval_seconds')) or 0)} |",
    ]  # fmt: skip


def _times(begin: tuple[datetime, float]) -> tuple[str, str, float]:
    """Return the start, the end, and the seconds between them. A clock that is set meanwhile does not change the seconds."""
    seconds = time.monotonic() - begin[1]
    return begin[0].isoformat(timespec="seconds"), (begin[0] + timedelta(seconds=seconds)).isoformat(timespec="seconds"), round(seconds, 1)


def _clock(moment: str) -> str:
    return moment[:19].replace("T", " ")


def describe_time(seconds: float) -> str:
    """Return for example "8.3 s", "4 min 57 s", or "2 h 5 min"."""
    if seconds < 60:
        return f"{seconds:g} s"
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes} min {rest} s" if minutes < 60 else f"{minutes // 60} h {minutes % 60} min"


def describe_total(summary: dict) -> str:
    """Return how long all runs of a job took together, with the pauses, and when."""
    return f"{describe_time(summary['total_seconds'])}, from {_clock(summary['started'])} to {_clock(summary['ended'])}"


def describe_interval(seconds: float) -> str:
    return f"{seconds:g} s" if seconds else "none, as fast as possible"


def which_run(runs: int) -> list[str]:
    """Return the line above the table of the steps. With several runs, it shows only the last one."""
    return [f"Of run {runs} of {runs}, the last one.", ""] if runs > 1 else []


def redact(text: str) -> str:
    """Hide what identifies this server. Issues and branches of a public repository are public."""
    text = text.replace(str(Path.home()), "~")
    for name, shown in ((getpass.getuser(), "<user>"), (socket.gethostname(), "<server>")):
        text = re.sub(rf"\b{re.escape(name)}\b", shown, text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "<address>", text)
    text = re.sub(r"\b[0-9A-Fa-f]{2}(?:([:-])[0-9A-Fa-f]{2})(?:\1[0-9A-Fa-f]{2}){4}\b", "<mac>", text)
    text = re.sub(r"(/dev/serial/by-id/)[^\s'\",;)]+", r"\1<adapter>", text)  # has the serial number
    return text.replace("```", "'''").replace("@", "@\u200b")  # do not end the code block or notify anyone


def _code(text: str) -> str:
    """Show text from a log as it is, inside a table."""
    text = " ".join(text.split())[:200].replace("`", "'").replace("|", "\\|")
    return f"`{text}`" if text else ""


def _link(folder: Path, log: str) -> str:
    return quote(os.path.relpath(log, folder))


def _write(path: Path, data: dict) -> None:
    _replace(path, json.dumps(data, indent=2) + "\n")


def _replace(path: Path, text: str) -> None:
    """Replace a file at once, so that nobody reads half of it."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)
