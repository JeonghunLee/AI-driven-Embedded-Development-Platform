"""The Monitor MCP: checks the other Sub MCPs, the tools, the cables, and the runs all the time.

The Main MCP starts this process together with itself. It finds what is wrong and reports it; it changes nothing itself.
A Sub MCP that is dead is started again by the Main MCP, which looks itself whether this is right. When a run makes no progress,
the Local LLM MCP gets the end of its log, through the Main MCP, and tells why. The Monitor MCP never
opens a UART or an instrument and never ends a run, because that would disturb the work of others.
"""

import os
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import MonitorConfig, load_config, load_local_llm_config, load_monitor_config, load_result_dir
from main_mcp.channels import NEW, all_channels
from main_mcp.locks import MainClient
from main_mcp.main_mcp import Claim
from main_mcp.mcp_status import LOCAL_LLM, describe_seconds, local_llm_missing, missing_parts, run_estimate
from main_mcp.process_name import show_sub_mcp
from main_mcp.request_queue import SILENT_SECONDS, follow_log
from pipeline_runner.result_folders import job_folders
from sub_mcp.local_llm.local_llm import run_task
from sub_mcp.local_llm.work_queue import ticket

LOOK_SECONDS = 1  # at the processes
NEW_SECONDS = 2  # Linux gives a port its rights a moment after it has appeared; until then no job may use it
STUCK_SECONDS = 120  # without a finished check this process is no use: it ends, and the Main MCP starts it again
SETTINGS = "Settings"
LOG_END = 6000  # characters of the log for the local LLM
STALL_TASK = (
    "This is the end of the log of a test or build that makes no progress now. Tell in at most 2 short sentences what it did last, "
    "and what it probably waits for. Copy names exactly. If the log does not show it, say so."
)


@dataclass
class Monitor:
    """What was found, and what has changed since the last look."""

    times: MonitorConfig = field(default_factory=MonitorConfig)
    problems: dict[str, str] = field(default_factory=dict)  # by the name of the MCP
    stalled: dict[str, str] = field(default_factory=dict)  # by the resource, such as "pipeline/PL-Sim_1-CI-CD-CT-MULTI-Hello-001 in /home/me/project"
    _events: list[dict] = field(default_factory=list)
    _restarts: dict[tuple[str, str], int] | None = None
    _progress: dict[tuple[str, str], tuple[str, float]] = field(default_factory=dict)
    _places: dict[str, str] = field(default_factory=dict)  # of each interface at the last look
    _ids: dict[str, str] = field(default_factory=dict)  # with the USB ID that each one had
    _dead: dict[str, str] = field(default_factory=dict)  # channels that have died, and where they were
    _new: dict[str, float] = field(default_factory=dict)  # until when a channel is new
    _looked: bool = False  # what is there at the first look is not new
    _mutex: threading.Lock = field(default_factory=threading.Lock)

    def _event(self, name: str, text: str) -> None:
        event = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "name": name, "text": text}
        self._events.append(event)
        print(f"{event['time']} {name}: {text}", file=sys.stderr, flush=True)

    def take_events(self) -> list[dict]:
        with self._mutex:
            events, self._events = self._events, []
            return events

    def give_back(self, events: list[dict]) -> None:
        """Keep events that could not be sent."""
        with self._mutex:
            self._events = events + self._events

    def look_at_processes(self, sub_mcps: list[dict]) -> list[list[str]]:
        """Return the Sub MCPs that are dead: ended, or without a sign of life for too long."""
        with self._mutex:
            restarts = {(state["kind"], state["name"]): state["restarts"] for state in sub_mcps}
            for key, number in restarts.items():
                if self._restarts is not None and number > self._restarts.get(key, 0):
                    self._event(" ".join(filter(None, key)), "it was dead and has been started again")
            self._restarts = restarts
        dead = [state for state in sub_mcps if state["state"] == "ended" or state["state"] == "silent" and state["silent_seconds"] >= SILENT_SECONDS]
        return [[state["kind"], state["name"]] for state in dead]

    def look_at_parts(self, problems: dict[str, str]) -> None:
        with self._mutex:
            for name, text in problems.items():
                if self.problems.get(name) != text:
                    self._event(name, text)
            for name in self.problems.keys() - problems.keys():
                self._event(name, "works again")
            self.problems = problems

    def look_at_channels(self) -> list[dict]:
        """Return every UART, JTAG, and USB channel, real and virtual ones, and note which one has died or is back. It opens none of them."""
        try:
            now = {one.name(): one for one in all_channels(load_config().devices)}
        except (ToolError, OSError):  # a mistake in the settings is a problem of its own
            return []
        with self._mutex:
            for name, one in now.items():
                before = self._places.get(name)
                self._ids[name] = one.id if one.usb_id or name not in self._ids else self._ids[name]
                one.id = self._ids[name]
                if not one.place and before:
                    self._event(f"device {one.device}", f"{one.id} has died: {before} is gone")
                    self._dead[name] = before
                elif one.place and name in self._dead:
                    self._event(f"device {one.device}", f"{one.id} is back: {one.place}")
                    del self._dead[name]
                    self._new[name] = time.monotonic() + NEW_SECONDS
                elif one.place and before and one.place != before:  # gone and back between two looks: its port can have another number
                    self._event(f"device {one.device}", f"{one.id} is back: {one.place}, before {before}")
                    self._new[name] = time.monotonic() + NEW_SECONDS
                elif one.place and not before and self._looked:
                    self._event(f"device {one.device}", f"{one.id} is new: {one.place}")
                    self._new[name] = time.monotonic() + NEW_SECONDS
                if one.place and time.monotonic() < self._new.get(name, 0):
                    one.phase = NEW
                one.last_place = self._dead.get(name, "")
            for name in self._places.keys() - now.keys():  # without an entry in the settings, nothing remembers it
                self._event(SETTINGS, f"{self._ids[name]} has died: {self._places[name]} is gone")
            self._places, self._looked = {name: one.place for name, one in now.items()}, True
        return [asdict(one) for one in now.values()]

    def note(self, name: str, text: str) -> None:
        with self._mutex:
            self._event(name, text)

    def look_at_runs(self, claims: list[Claim], now: float) -> list[Claim]:
        """Find runs that stay in the same step for longer than the whole run usually takes. Return those that were not among them before."""
        with self._mutex:
            runs = [claim for claim in claims if claim.resource.startswith(("pipeline/", "test/", "CI/", "CD/"))]
            progress, stalled = {}, {}
            for run in runs:
                key = run.resource, run.client
                text, since = self._progress.get(key, ("", now))
                progress[key] = (run.progress, since if text == run.progress else now)
                quiet = now - progress[key][1]
                if quiet < self.times.shortest_stalled_seconds:
                    continue
                estimate = run_estimate(run)
                if quiet >= (max(self.times.shortest_stalled_seconds, estimate.slow_seconds) if estimate else self.times.stalled_seconds):
                    stalled[run.resource] = f"no progress for {describe_seconds(quiet)}" + (f", {run.output}" if run.output else "")
            new = stalled.keys() - self.stalled.keys()
            for name in new:
                self._event(name, f"stalled: {stalled[name]}")
            self._progress, self.stalled = progress, stalled
        return [run for run in runs if run.resource in new]


def explain(monitor: Monitor, run: Claim) -> None:
    """Let the local LLM read the end of the log of a run without progress. Its answer is an event, so the AI agent sees it with the state of the server."""
    try:
        results = load_result_dir()
        folders = job_folders(results, run.run_id) if results and run.run_id else []
        logs = [log for folder in folders for log in folder.glob("run-*.log")]
        if not logs:
            return
        log = max(logs, key=lambda path: path.stat().st_mtime)
        with log.open("rb") as file:
            file.seek(max(0, log.stat().st_size - LOG_END))
            text = file.read().decode(errors="replace")
        config = load_local_llm_config()
        with ticket(config, "Monitor MCP", f"Why does {run.run_id} make no progress?", "low", run.run_id) as job:
            state = f"Step: {run.progress}. {run.output}\n\n{text}"
            answers = run_task(job, config, config.model, STALL_TASK, [(log.name, state)], private=True).answers
            answer = " ".join(" ".join(answer.answer for answer in answers).split())[:400]
            job.add("Answer", answer)
        monitor.note(run.resource, f"the local LLM about {log.name}: {answer}")
    except (ToolError, OSError) as exc:  # without a local LLM, the run is only shown as stalled
        print(f"No answer of the local LLM about {run.run_id}: {exc}", file=sys.stderr, flush=True)


def check_all(monitor: Monitor, client: MainClient, llm: Callable[[], str]) -> None:
    try:
        monitor.times = load_monitor_config()  # a change needs no restart; with a mistake in it, the times from before go on
        problems = {name: text for name, text in missing_parts().items() if text}
        if text := llm():
            problems[LOCAL_LLM] = text
    except ToolError as exc:  # for example a mistake in target_boards.toml
        problems = {SETTINGS: str(exc)}
    monitor.look_at_parts(problems)
    try:
        for run in monitor.look_at_runs(client.status(), time.monotonic()):
            threading.Thread(target=explain, args=(monitor, run), daemon=True).start()  # the checks go on meanwhile
    except ToolError as exc:
        print(exc, file=sys.stderr, flush=True)


def main() -> int:
    path = Path(sys.argv[1])
    monitor, client, checks = Monitor(), MainClient(path), MainClient(path)
    finished = [time.monotonic()]
    answers: dict[str, float | str] = {"next": 0.0, "text": ""}

    def llm() -> str:
        if time.monotonic() >= answers["next"]:
            answers["text"], answers["next"] = local_llm_missing(), time.monotonic() + monitor.times.llm_seconds
        return answers["text"]

    def check() -> None:
        while True:
            check_all(monitor, checks, llm)
            finished[0] = time.monotonic()
            time.sleep(monitor.times.check_seconds)

    def wait_for_the_end() -> None:
        sys.stdin.buffer.read()
        os._exit(0)

    show_sub_mcp()
    threading.Thread(target=wait_for_the_end, daemon=True).start()
    thread = threading.Thread(target=check, daemon=True)
    thread.start()
    while thread.is_alive() and time.monotonic() - finished[0] < STUCK_SECONDS:
        events = monitor.take_events()
        try:
            dead = monitor.look_at_processes(client.request("jobs")["sub_mcps"])
            client.request("monitor", dead=dead, problems=monitor.problems, stalled=monitor.stalled, events=events, channels=monitor.look_at_channels())
        except ToolError as exc:
            monitor.give_back(events)
            print(exc, file=sys.stderr, flush=True)
        time.sleep(LOOK_SECONDS)
        follow_log()
    print("The checks do not go on, so this process ends.", file=sys.stderr, flush=True)
    os._exit(1)


if __name__ == "__main__":
    sys.exit(main())
