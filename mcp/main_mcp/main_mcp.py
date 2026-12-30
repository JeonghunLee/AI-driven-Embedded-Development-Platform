"""lnxdev-main_mcp: the part of the Main MCP that always runs. It knows who uses which board, instrument, and pipeline.

Every MCP server and every pipeline keeps one connection to it. What a process has registered belongs to it until it
releases it or ends. Jobs that wait for a device stand in line: first come, first served. If the Main MCP restarts, the processes that are still alive keep what they had.
It also keeps the request and response queues of the Sub MCPs that are processes of their own, and starts and ends
these processes: the local LLM, building, profiling, and one for each board that an agent has reserved.
The Monitor MCP always runs beside it and checks all of them.
"""

import argparse
import contextlib
import fcntl
import json
import math
import os
import shutil
import signal
import socket
import socketserver
import struct
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from weakref import WeakValueDictionary

from main_mcp.config import DEVICE_NAME, new_names
from main_mcp.process_name import program, show_command, show_mcp, tell_new_name
from main_mcp.request_queue import RequestQueue, SubMcpProcess

# Each MCP has a folder of its own in lock_dir
SOCKET = "main_mcp/main.sock"
STATE = "main_mcp/state.json"
RESULTS = "main_mcp/results.json"
ISSUES = "main_mcp/issues.json"
NOTICES = "main_mcp/notices.json"
MOST_RESULTS = 50
MOST_EVENTS = 100  # of the Monitor MCP; its log.txt has all of them
AREAS = ("build", "profiling")  # Sub MCPs that need no board
WAITER_SECONDS = 5  # a job in the waiting line asks twice a second; after this time it has given up
STOPS, ENDS = "stops", "ends"  # a command in a terminal is last: it stops when an agent or an issue needs its devices, or they wait for its end
MESSAGE_LIMIT = 16 * 1024 * 1024  # a request to the local LLM contains its input


@dataclass
class Claim:
    resource: str  # a device, or for example pipeline/PL-Sim_1-CI-CD-CT-MULTI-Hello-001 in /home/me/project
    client: str  # the process that uses it; stays the same when it connects again
    pid: int
    process_start: str | None
    agent: str
    purpose: str
    since: str
    expires_at: str
    progress: str = ""
    mcps: list[str] = field(default_factory=list)  # the Sub MCPs that a pipeline run uses
    equipments: list[str] = field(default_factory=list)  # instruments that are the same hardware as this board
    command: str = ""  # STOPS or ENDS; empty for an agent and an issue, which come first
    job: str = ""  # which job of the client uses it; empty for an agent that has locked it itself
    beside: str = ""  # the board of this job: it is locked by the one who has started the job
    run_id: str = ""  # RUN_ID of the run that uses it, the name of its result folder
    output: str = ""  # when its step has last printed something, and how many lines so far

    def hardware(self) -> set[str]:
        return {self.resource, *self.equipments}


def shared(one: set[str], other: set[str]) -> set[str]:
    """Return what two jobs have in common. A project also has all its build folders, project/<path>#<folder>, whatever the settings say now."""
    parts = {name for name in one if name.partition("#")[0] in other} | {name for name in other if name.partition("#")[0] in one}
    return one & other | {name for name in parts if name.startswith("project/")}


@dataclass
class Waiter:
    """A job in the waiting line. It keeps its place until it has everything that it needs, or gives up."""

    place: str
    client: str
    agent: str
    purpose: str
    since: float
    resources: list[str] = field(default_factory=list)  # what was in use when it asked
    hardware: set[str] = field(default_factory=set)
    seen: float = 0
    command: bool = False
    run_id: str = ""


EXITING = 0x4  # PF_EXITING of the kernel, in the flags of /proc/<pid>/stat


def process_start(pid: int) -> str | None:
    """Return the start time of a process, which tells apart reused PIDs."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return None
    fields = stat.rpartition(")")[2].split()
    if fields[0] in ("Z", "X") or int(fields[6]) & EXITING:  # it has ended or ends just now, and its connections are closed
        return None
    return fields[19]


class Registry:
    """What is in use. Every change is saved before it is confirmed."""

    def __init__(self, directory: Path) -> None:
        self._path = directory / STATE
        self._mutex = threading.Lock()
        self._claims: dict[str, Claim] = {}
        self._connections: dict[str, object] = {}  # the current connection of each client
        self._connection_locks: WeakValueDictionary[str, threading.Lock] = WeakValueDictionary()
        self._pids: dict[str, int] = {}  # the process of each connected client
        self._wanted: dict[str, tuple[set[str], str]] = {}  # each command that has to stop: for what, and for whom
        self._line: dict[str, Waiter] = {}  # not saved: after a restart the jobs ask again, with the time when they came
        try:
            saved = [Claim(**entry) for entry in json.loads(self._path.read_text(encoding="utf-8"))]
        except FileNotFoundError:
            saved = []
        except (ValueError, TypeError) as exc:
            print(f"{self._path} cannot be read, so it is ignored: {exc}", file=sys.stderr)
            saved = []
        self._claims = {claim.resource: claim for claim in saved}

    def _forget_dead(self) -> None:
        """Release what belongs to processes that ended while nobody was connected to them."""
        for name, claim in list(self._claims.items()):
            if claim.client not in self._connections and (claim.process_start is None or process_start(claim.pid) != claim.process_start):
                del self._claims[name]

    def _save(self) -> None:
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(json.dumps([asdict(claim) for claim in self._claims.values()], indent=2), encoding="utf-8")
        os.replace(temporary, self._path)

    def connection_lock(self, client: str) -> threading.Lock:
        with self._mutex:
            return self._connection_locks.setdefault(client, threading.Lock())

    def hello(self, connection: object, client: str, pid: int, claims: list[dict]) -> dict:
        """Connect a client. Its list replaces what is known, because it may have released something meanwhile."""
        with self.connection_lock(client), self._mutex:
            # The status shows the names of the clients to every account, so a name alone proves nothing.
            known = {claim.pid for claim in self._claims.values() if claim.client == client and process_start(claim.pid) == claim.process_start}
            if known - {pid} or self._pids.get(client, pid) != pid:
                return {"ok": False, "error": "this client belongs to another process"}
            self._pids[client] = pid
            self._connections[client] = connection
            self._forget_dead()
            self._claims = {name: claim for name, claim in self._claims.items() if claim.client != client}
            lost = []
            for entry in claims:
                claim = Claim(**entry | {"client": client, "pid": pid, "process_start": process_start(pid)})
                if self._other_user(claim):
                    lost.append(claim.resource)
                else:
                    self._claims[claim.resource] = claim
            self._save()
        return {"ok": True, "lost": lost}

    def goodbye(self, connection: object, client: str) -> None:
        with self._mutex:
            if self._connections.get(client) is not connection:
                return  # it has already connected again
            del self._connections[client]
            self._pids.pop(client, None)
            self._wanted.pop(client, None)
            self._line = {place: waiter for place, waiter in self._line.items() if waiter.client != client}
            self._forget_dead()  # a live process keeps its claims
            self._save()

    def claim(self, client: str, pid: int, entry: dict, place: dict | None = None) -> dict:
        """Give a resource to a client. With a place, the job waits in line if it is in use: first come, first served."""
        with self._mutex:
            self._forget_dead()
            claim = Claim(**entry | {"client": client, "pid": pid, "process_start": process_start(pid)})
            if other := self._other_user(claim) or self._other_job(claim) or self._missing(claim, place):
                if other.command == STOPS and not claim.command:
                    self._wanted[other.client] = claim.hardware() | set((place or {}).get("needs", ())), f"{claim.agent}: {claim.purpose}"
                self._wait(client, entry, claim, place)
                return {"ok": False, "holder": asdict(other)}
            extended = claim.resource in self._claims and self._claims[claim.resource].client == client
            if not extended and (first := self._first_in_line(claim, place)):
                self._wait(client, entry, claim, place)
                return {"ok": False, "holder": asdict(claim) | {"agent": first.agent, "purpose": first.purpose}, "in_line": True}
            of_job = (other for other in self._claims.values() if other.client == client and (other.resource == claim.resource or claim.job and other.job == claim.job))
            claim.run_id = claim.run_id or next((other.run_id for other in of_job if other.run_id), "")
            self._claims[claim.resource] = claim
            self._save()
        return {"ok": True}

    def tag(self, client: str, resources: list[str], run_id: str) -> dict:
        """Write down which run uses these resources. An empty RUN_ID: the run has ended, and the agent keeps the device."""
        with self._mutex:
            for claim in self._claims.values():
                if claim.client == client and claim.resource in resources:
                    claim.run_id = run_id
            self._save()
        return {"ok": True}

    def wait(self, client: str, entry: dict, place: dict) -> dict:
        """Put a job into the line for something that another job of the same process uses."""
        with self._mutex:
            self._wait(client, entry, Claim(**entry, client=client, pid=0, process_start=None), place)
        return {"ok": True}

    def _wait(self, client: str, entry: dict, claim: Claim, place: dict | None) -> None:
        if not place:
            return
        name = str(place["place"])
        waiter = self._line.setdefault(name, Waiter(name, client, entry["agent"], entry["purpose"], float(place["since"]), run_id=str(place.get("run_id", ""))))
        if claim.resource not in waiter.resources:
            waiter.resources.append(claim.resource)
        waiter.hardware |= claim.hardware() | set(place.get("needs", ()))
        waiter.seen = time.monotonic()
        waiter.command = bool(claim.command)

    def _waiting(self) -> list[Waiter]:
        self._line = {place: waiter for place, waiter in self._line.items() if time.monotonic() - waiter.seen < WAITER_SECONDS}
        return sorted(self._line.values(), key=lambda waiter: (waiter.command, waiter.since))

    def _first_in_line(self, claim: Claim, place: dict | None) -> Waiter | None:
        """Return the job that comes before this one.

        A job that cannot start yet, because something else that it needs is in use, holds nobody up. So jobs
        never wait for each other in a circle.
        """
        used = {name for other in self._claims.values() for name in other.hardware()}
        for waiter in self._waiting():
            if place and waiter.place == place["place"]:
                return None
            if waiter.command and not claim.command:
                return None  # commands are at the end of the line
            if shared(waiter.hardware, claim.hardware()) and not shared(waiter.hardware, used):
                return waiter
        return None

    def leave(self, client: str, place: str) -> dict:
        with self._mutex:
            if place in self._line and self._line[place].client == client:
                del self._line[place]
        return {"ok": True}

    def _other_user(self, claim: Claim) -> Claim | None:
        """Return the claim of another client on the same hardware, which can have another name."""
        others = (other for other in self._claims.values() if other.client != claim.client)
        return next((other for other in others if shared(other.hardware(), claim.hardware())), None)

    def _other_job(self, claim: Claim) -> Claim | None:
        """Return the claim of another job of the same client on the same hardware. An agent has one connection for all its jobs.

        What an agent has locked itself, its own jobs can use. The same name is an extension, or the agent takes over for a while.
        """
        if claim.resource in self._claims:
            return None
        return next((other for other in self._claims.values() if shared(other.hardware(), claim.hardware()) and self._is_other_job(other, claim)), None)

    @staticmethod
    def _is_other_job(other: Claim, claim: Claim) -> bool:
        same = other.job == claim.job or other.resource == claim.beside or other.beside == claim.resource
        return other.client == claim.client and bool(other.job) and not same

    def _missing(self, claim: Claim, place: dict | None) -> Claim | None:
        """Return who uses something else that this job needs. It gets everything at once, and never keeps a board while it waits."""
        needs = set(place.get("needs", ())) if place else set()
        others = (other for other in self._claims.values() if shared(other.hardware(), needs) and other.resource != claim.resource)
        return next((other for other in others if other.client != claim.client or self._is_other_job(other, claim)), None)

    def wanted(self, client: str) -> dict:
        """Tell a command whether an agent or an issue needs what it uses."""
        with self._mutex:
            return {"ok": True, "who": self._wanted.get(client, (set(), ""))[1]}

    def release(self, client: str, resource: str) -> dict:
        with self._mutex:
            if resource in self._claims and self._claims[resource].client == client:
                del self._claims[resource]
                needed = self._wanted.get(client, (set(), ""))[0]
                if not any(claim.client == client and claim.hardware() & needed for claim in self._claims.values()):
                    self._wanted.pop(client, None)  # it has made room
                self._save()
        return {"ok": True}

    def progress(self, client: str, resource: str, text: str) -> dict:
        with self._mutex:
            claim = self._claims.get(resource)
            if claim and claim.client == client:
                claim.progress, claim.output = text, ""  # not saved: the next step reports again
        return {"ok": True}

    def output(self, client: str, resource: str, text: str) -> dict:
        with self._mutex:
            claim = self._claims.get(resource)
            if claim and claim.client == client:
                claim.output = text
        return {"ok": True}

    def owner(self, resource: str) -> str | None:
        with self._mutex:
            claim = self._claims.get(resource)
            return claim and claim.client

    def is_current(self, connection: object, client: str) -> bool:
        with self._mutex:
            return self._connections.get(client) is connection

    def status(self) -> dict:
        with self._mutex:
            self._forget_dead()
            line = [{key: getattr(waiter, key) for key in ("agent", "purpose", "since", "resources", "command", "run_id")} | {"hardware": sorted(waiter.hardware)} for waiter in self._waiting()]
            return {"ok": True, "claims": [asdict(claim) for claim in self._claims.values()], "waiting": line, "pids": [os.getpid(), *self._pids.values()]}


class Results:
    """The latest finished jobs, for all agents. The details are in their result folders."""

    def __init__(self, directory: Path) -> None:
        self._path = directory / RESULTS
        self._mutex = threading.Lock()
        try:
            self._jobs = [new_names(job) for job in json.loads(self._path.read_text(encoding="utf-8"))][-MOST_RESULTS:]
        except (OSError, ValueError, TypeError, AttributeError):
            self._jobs = []

    def add(self, job: dict) -> dict:
        """Add a job, or update it after its next run."""
        statistics = job["statistics"]
        entry = {key: str(job[key] or "")[:500] for key in ("run_id", "pipeline", "board", "directory", "folder")}
        entry |= {"runs": int(statistics["runs"]), "failed_runs": int(statistics["failed_runs"])}
        entry["issue"] = int(job["issue"]) if job.get("issue") else None  # ISSUE_ID of the request
        entry["ended"] = datetime.now().astimezone().isoformat(timespec="seconds")
        with self._mutex:
            self._jobs = [other for other in self._jobs if other["folder"] != entry["folder"]] + [entry]
            self._jobs = self._jobs[-MOST_RESULTS:]
            temporary = self._path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self._jobs, indent=2), encoding="utf-8")
            os.replace(temporary, self._path)
        return {"ok": True}

    def latest(self) -> dict:
        with self._mutex:
            return {"ok": True, "jobs": self._jobs[::-1]}


class Issues:
    """The GitHub issues that ask this server for work, until GitHub has the answer.

    GitHub only makes the request. What happens with it is decided and kept here, and the labels on GitHub follow. So an
    answer is not lost if the issue runner, the server, or the internet stops in between.
    """

    def __init__(self, directory: Path) -> None:
        self._path = directory / ISSUES
        self._mutex = threading.Lock()
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            self._open = {int(number): {"label": str(entry["label"]), "answer": str(entry["answer"])} for number, entry in saved.items()}
        except FileNotFoundError:
            self._open = {}
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            print(f"{self._path} cannot be read, so it is ignored: {exc}", file=sys.stderr)
            self._open = {}
        self._notices_path = directory / NOTICES
        try:
            notices = json.loads(self._notices_path.read_text(encoding="utf-8"))
            self._notices = {int(number): {"comment": int(entry["comment"]), "since": str(entry["since"])} for number, entry in notices.items()}
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self._notices = {}  # then an issue gets a new comment

    def notice(self, number: int, comment: int, since: str) -> dict:
        """Remember the comment that tells why an issue waits, so that it is changed and not written again. 0: it waits no longer."""
        with self._mutex:
            self._notices.pop(number, None)
            if comment:
                self._notices[number] = {"comment": comment, "since": since}
            temporary = self._notices_path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self._notices, indent=2), encoding="utf-8")
            os.replace(temporary, self._notices_path)
        return {"ok": True}

    def set(self, number: int, label: str, answer: str) -> dict:
        """Keep the label and the comment that GitHub has to get. Without a label, GitHub has everything."""
        with self._mutex:
            changed = {other: entry for other, entry in self._open.items() if other != number}
            if label:
                changed[number] = {"label": label, "answer": answer}
            temporary = self._path.with_suffix(".tmp")
            temporary.write_text(json.dumps(changed, indent=2), encoding="utf-8")
            os.replace(temporary, self._path)
            self._open = changed
        return {"ok": True}

    def all(self) -> dict:
        with self._mutex:
            return {"ok": True, "issues": [{"number": number, **entry} for number, entry in sorted(self._open.items())],
                    "notices": [{"number": number, **entry} for number, entry in self._notices.items()]}  # fmt: skip


class SubMcp:
    def __init__(self, module: str, arguments: list[str], folder: Path, client: str = "", **settings: int) -> None:
        self.client = client  # that has reserved the board
        self.queue = RequestQueue(**settings)
        self.process = SubMcpProcess(module, arguments, self.queue, folder)


class SubMcps:
    """The Sub MCPs that are processes of their own."""

    def __init__(self, directory: Path, registry: Registry) -> None:
        self._directory = directory
        self._socket = str(directory / SOCKET)
        self._registry = registry
        self._mutex = threading.Lock()
        self.local_llm = SubMcp("sub_mcp.local_llm.llm_mcp", [self._socket], directory / "sub_mcp" / "local-llm")
        self.monitor: SubMcp | None = None
        self.docker: SubMcp | None = None
        self._docker: dict = {}  # the last report of the Docker MCP
        self._found: dict = {"problems": {}, "stalled": {}, "events": []}  # by the Monitor MCP
        self.boards: dict[str, SubMcp] = {}
        self._ending: list[SubMcp] = []  # no longer in boards, but the process still asks for work
        self.areas: dict[tuple[str, str], SubMcp] = {}  # by area and configuration file

    def all(self) -> list[SubMcp]:
        with self._mutex:
            return [self.local_llm, *self.areas.values(), *self.boards.values(), *(sub_mcp for sub_mcp in (self.monitor, self.docker) if sub_mcp)]

    def start_monitor(self) -> None:
        monitor = SubMcp("sub_mcp.monitor.monitor_mcp", [self._socket], self._directory / "sub_mcp" / "monitor")
        monitor.process.start()
        with self._mutex:
            self.monitor = monitor

    def start_docker(self) -> None:
        docker = SubMcp("sub_mcp.docker.docker_mcp", [self._socket], self._directory / "sub_mcp" / "docker")
        docker.process.start()
        with self._mutex:
            self.docker = docker

    def docker_reports(self, pid: int, message: dict) -> dict:
        if not self.docker or not self.docker.process.is_process(pid):
            return {"ok": False, "error": "only the Docker MCP may do this"}
        with self._mutex:
            self._docker = {"status": dict(message["status"]), "time": float(message["time"])}
        return {"ok": True}

    def monitored(self, pid: int, message: dict) -> dict:
        """Take the report of the Monitor MCP. What it calls dead is started again only if that is right."""
        if not self.monitor or not self.monitor.process.is_process(pid):
            return {"ok": False, "error": "only the Monitor MCP may do this"}
        with self._mutex:
            events = [*self._found["events"], *message["events"]][-MOST_EVENTS:]
            self._found = {"problems": dict(message["problems"]), "stalled": dict(message["stalled"]), "events": events, "channels": list(message.get("channels", []))}
            known = self._known()
        dead = [tuple(entry) for entry in message["dead"]]
        for kind, name, sub_mcp in known:
            if (kind, name) in dead:
                sub_mcp.process.check()
        return {"ok": True}

    def _known(self) -> list[tuple[str, str, SubMcp]]:
        return [("local_llm", "", self.local_llm), *(("area", area, sub_mcp) for (area, _), sub_mcp in self.areas.items()),
                *(("device", name, sub_mcp) for name, sub_mcp in self.boards.items())]  # fmt: skip

    def queue(self, message: dict) -> RequestQueue:
        with self._mutex:
            if "board" in message:
                sub_mcp = self.boards.get(message["board"])
            elif "area" in message:
                sub_mcp = self.areas.get((message["area"], message["config"]))
            else:
                sub_mcp = self.local_llm
        return sub_mcp.queue if sub_mcp else RequestQueue()  # an ended one knows no request

    def jobs(self) -> dict:
        """Return the number of unfinished jobs of each area, and for each Sub MCP its process and its jobs."""
        with self._mutex:
            areas = [(area, sub_mcp.queue.unanswered()) for (area, _), sub_mcp in self.areas.items()]
            known, found = self._known(), self._found
            monitor = self.monitor and {**self.monitor.process.state(), "jobs": [], **found}
            docker = self.docker and {**self.docker.process.state(), "jobs": [], **self._docker}
        states = [{"kind": kind, "name": name, **sub_mcp.process.state(), "jobs": sub_mcp.queue.jobs()} for kind, name, sub_mcp in known]
        return {"ok": True, "areas": {name: sum(count for area, count in areas if area == name) for name in AREAS}, "sub_mcps": states, "monitor": monitor, "docker": docker}

    def of_process(self, pid: int) -> tuple[RequestQueue, subprocess.Popen] | None:
        for sub_mcp in self.all():
            if process := sub_mcp.process.running_process(pid):
                return sub_mcp.queue, process
        with self._mutex:
            ending = list(self._ending)
        for sub_mcp in ending:
            if process := sub_mcp.process.running_process(pid):
                return RequestQueue(), process  # it gets no more work
        return None

    def submit(self, client: str, uid: int, message: dict) -> dict:
        board, area, environment = message.get("board"), message.get("area"), None
        if board is None and area is None:
            sub_mcp = self.local_llm
        else:
            if uid != os.getuid():  # the process has the rights of this account, for example its SSH keys
                return {"ok": False, "error": "this Sub MCP is only for the account of the Main MCP"}
            environment = {**os.environ, "LNXDEV_MCP_CONFIG": str(message["config"])}
        if area is not None:
            if area not in AREAS:
                return {"ok": False, "error": f"unknown area {area!r}"}
            with self._mutex:
                key = area, message["config"]
                if key not in self.areas:
                    module = f"sub_mcp.{area}.{area}_mcp"
                    self.areas[key] = SubMcp(module, [self._socket], self._directory / "sub_mcp" / area, attempts=1)
                sub_mcp = self.areas[key]
        elif board is not None:
            if not isinstance(board, str) or not DEVICE_NAME.fullmatch(board):  # it becomes the name of a folder
                return {"ok": False, "error": f"invalid name of a board: {board!r}"}
            with self._mutex:
                if self._registry.owner(board) != client:
                    return {"ok": False, "error": f"{board} is not locked by this connection"}
                if board not in self.boards:
                    # A job that was cut off is never repeated: it may have changed the board.
                    arguments = [self._socket, board]
                    kind, name = ("equipment", "equipment") if message.get("equipment") else ("boards", "board")
                    folder = self._directory / "sub_mcp" / kind / board
                    self.boards[board] = SubMcp(f"sub_mcp.{kind}.{name}_mcp", arguments, folder, client, attempts=1)
                sub_mcp = self.boards[board]
        answer = sub_mcp.queue.submit(client, message["request"], message.get("again", False))
        sub_mcp.process.start(environment)
        return answer

    def end_boards(self, client: str, board: str | None = None) -> None:
        """End the processes of a client before its boards are released, so that the next one finds them free."""
        with self._mutex:
            names = [name for name, sub_mcp in self.boards.items() if sub_mcp.client == client and board in (None, name)]
            ended = [self.boards.pop(name) for name in names]
            self._ending += ended
        for sub_mcp in ended:
            sub_mcp.process.close()
            with self._mutex:
                self._ending.remove(sub_mcp)

    def check(self) -> None:
        with self._mutex:
            lost = [(sub.client, name) for name, sub in self.boards.items() if self._registry.owner(name) != sub.client]
        for client, name in lost:
            self.end_boards(client, name)
        for sub_mcp in self.all():
            sub_mcp.process.limit_log()
        if self.docker:
            self.docker.process.check()
        if self.monitor:
            self.monitor.process.check()
            if self.monitor.process.state()["state"] == "running":
                return  # it checks the others
        for sub_mcp in self.all():
            sub_mcp.process.check()

    def client_is_gone(self, client: str) -> None:
        with self._mutex:
            shared = [self.local_llm, *self.areas.values()]
        for sub_mcp in shared:
            sub_mcp.queue.forget(client)
        self.end_boards(client)

    def close(self) -> None:
        for sub_mcp in self.all():
            sub_mcp.process.close()


NEW_FIELDS = {"job", "beside", "run_id"}  # since 0.24.3


def for_client(answer: dict, knows: set[str] | None) -> dict:
    """Leave out what an agent does not know that has connected before an update. It would fail with it."""
    unknown = NEW_FIELDS - knows if knows is not None else NEW_FIELDS

    def known(entry: dict) -> dict:
        return {key: value for key, value in entry.items() if key not in unknown}

    if not unknown:
        return answer
    lists = {key: [known(entry) for entry in answer[key]] for key in ("claims", "waiting") if isinstance(answer.get(key), list)}
    return answer | lists | ({"holder": known(answer["holder"])} if "holder" in answer else {})


class _Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        registry: Registry = self.server.registry
        sub_mcps: SubMcps = self.server.sub_mcps
        credentials = self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
        pid, uid, _ = struct.unpack("3i", credentials)
        client, knows = "", None
        try:
            while line := self.rfile.readline(MESSAGE_LIMIT):
                try:
                    message = json.loads(line)
                    action = message["action"]
                    if action == "hello":
                        answer = registry.hello(self, str(message["client"]), pid, message["claims"])
                        knows = set(message["knows"]) if "knows" in message else None
                        client = str(message["client"]) if answer["ok"] else ""
                    elif action == "status":
                        answer = for_client(registry.status(), knows)
                    elif action == "results":
                        answer = self.server.results.latest()
                    elif not client:
                        answer = {"ok": False, "error": "hello must come first"}
                    elif action == "claim":
                        answer = for_client(registry.claim(client, pid, message["claim"], message.get("place")), knows)
                    elif action == "wait":
                        answer = registry.wait(client, message["claim"], message["place"])
                    elif action == "tag":
                        answer = registry.tag(client, message["resources"], str(message["run_id"])[:200])
                    elif action == "leave":
                        answer = registry.leave(client, message["place"])
                    elif action == "wanted":
                        answer = registry.wanted(client)
                    elif action == "release":
                        sub_mcps.end_boards(client, message["resource"])
                        answer = registry.release(client, message["resource"])
                    elif action == "progress":
                        answer = registry.progress(client, message["resource"], str(message["text"])[:500])
                    elif action == "output":
                        answer = registry.output(client, message["resource"], str(message["text"])[:100])
                    elif action == "report":
                        answer = self.server.results.add(message["job"])
                    elif action in ("issue", "issues", "notice") and uid != os.getuid():  # the answers go to GitHub in the name of this account
                        answer = {"ok": False, "error": "only for the account of the Main MCP"}
                    elif action == "issue":
                        answer = self.server.issues.set(int(message["issue"]), str(message["label"]), str(message["answer"]))
                    elif action == "notice":
                        answer = self.server.issues.notice(int(message["issue"]), int(message["comment"]), str(message["since"]))
                    elif action == "issues":
                        answer = self.server.issues.all()
                    elif action == "submit":
                        answer = sub_mcps.submit(client, uid, message)
                    elif action == "response":
                        answer = sub_mcps.queue(message).response(client, message["id"])
                    elif action == "forget":
                        answer = sub_mcps.queue(message).forget(client, message["id"])
                    elif action == "jobs":
                        answer = sub_mcps.jobs()
                    elif action == "monitor":
                        answer = sub_mcps.monitored(pid, message)
                    elif action == "docker":
                        answer = sub_mcps.docker_reports(pid, message)
                    elif action == "waiting":
                        answer = sub_mcps.local_llm.queue.waiting()
                    elif action in ("take", "respond") and not (worker := sub_mcps.of_process(pid)):
                        answer = {"ok": False, "error": "only a Sub MCP may do this"}
                    elif action == "take":
                        queue, process = worker
                        answer = queue.take(float(message["seconds"]), process)
                    elif action == "respond":
                        queue, _ = worker
                        answer = queue.respond(message["id"], message["response"])
                    else:
                        answer = {"ok": False, "error": f"unknown action {action!r}"}
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    answer = {"ok": False, "error": f"bad message: {exc!r}"}
                except OSError as exc:  # nothing is confirmed that could not be saved
                    answer = {"ok": False, "error": f"cannot save the state: {exc}"}
                self.wfile.write(json.dumps(answer).encode() + b"\n")
        except OSError:
            pass  # the client is gone
        finally:
            if client:
                with registry.connection_lock(client):
                    if registry.is_current(self, client):
                        sub_mcps.client_is_gone(client)
                    with contextlib.suppress(OSError):
                        registry.goodbye(self, client)


class MainMcp(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    block_on_close = False
    request_queue_size = 64

    def __init__(self, directory: Path) -> None:
        (directory / SOCKET).parent.mkdir(parents=True, exist_ok=True)
        # Kept open, so that a second Main MCP cannot start. It is not a device lock.
        self._single = (directory / "main_mcp" / "main.pid").open("a")
        try:
            fcntl.flock(self._single, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self._single.close()
            raise SystemExit(f"A Main MCP is already running in {directory}.") from None
        self.registry = Registry(directory)
        self.results = Results(directory)
        self.issues = Issues(directory)
        path = directory / SOCKET
        path.unlink(missing_ok=True)
        self.sub_mcps = SubMcps(directory, self.registry)
        super().__init__(str(path), _Handler)
        os.chmod(path, 0o666)  # other accounts share the boards; they can only register, not control

    def service_actions(self) -> None:
        """Called by the main loop. The mutex shows that the registry does not hang."""
        self.sub_mcps.check()
        now = time.monotonic()
        if now >= getattr(self, "_next_sign", 0):
            self.registry.status()
            _notify("WATCHDOG=1")
            self._next_sign = now + 2

    def server_close(self) -> None:
        super().server_close()
        self.sub_mcps.close()
        self._single.close()


def _notify(text: str) -> None:
    """Tell systemd that the service is ready or alive."""
    if address := os.environ.get("NOTIFY_SOCKET"):
        address = "\0" + address[1:] if address.startswith("@") else address
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock, contextlib.suppress(OSError):
            sock.sendto(text.encode(), address)


def _serve(directory: Path) -> int:
    with MainMcp(directory) as server:
        def stop(*_: object) -> None:
            threading.Thread(target=server.shutdown, daemon=True).start()

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        print(f"The Main MCP is running in {directory}.", flush=True)
        _notify("READY=1")
        server.sub_mcps.start_monitor()
        if shutil.which("docker"):
            server.sub_mcps.start_docker()
        server.serve_forever(poll_interval=0.5)
    return 0


def describe_result(job: dict) -> str:
    result = "failed" if job["failed_runs"] else "passed"
    return f"{result}  {job['pipeline']}, {job['board']}: {job['failed_runs']} of {job['runs']} runs failed, {job['folder']}" + (f", issue #{job['issue']}" if job.get("issue") else "")


def _print_status() -> int:
    from main_mcp.locks import main_client
    from main_mcp.mcp_status import NOT_STARTED, describe_seconds, items_of, read_mcp_status, run_time

    from main_mcp.queue_plan import describe_start

    claims = main_client().status()
    print("The Main MCP is running." + ("" if claims else " Nothing is in use."))
    for claim in claims:
        text = f"{claim.resource}: {claim.agent}, {claim.purpose}, since {claim.since}"
        if claim.run_id:
            text += f", RUN_ID {claim.run_id}"
        if claim.progress:
            text += f", {claim.progress}"
        if claim.output:
            text += f", {claim.output}"
        print(f"{text}, {run_time(claim).describe()}")
    if jobs := main_client().request("results")["jobs"][:5]:
        print("\nLatest results:")
    for job in jobs:
        print(f"  {describe_result(job)}")
    main, *entries = read_mcp_status()
    print(f"\nMain MCP: {main.status}" + (f", reason: {main.error}" if main.error else "") + f"\nChannels: {main.capacity}")
    if main.queue:
        print("\nQueue, the next job first:")
    for job in main.queue:
        print(f"  {job.place}. {job.job}" + (f", RUN_ID {job.run_id}" if job.run_id else ""))
        print(f"     IDs        {', '.join(job.ids) or 'none: only a device'}")
        print(f"     channels   {', '.join(job.channels) or 'none'}")
        for name in job.waits_for:
            print(f"     - waits for  {name}")
        print(f"     starts     {describe_start(job)}; waiting for {describe_seconds(job.waited_seconds)}")
    print("\nSub MCPs:")
    width = max((len(one.id) for entry in entries for one in entry.channels), default=0)
    for entry in entries:
        same = f" (same hardware as {', '.join(entry.same_hardware)})" if entry.same_hardware else ""
        print(f"  {entry.status:<9} {entry.name}{same}")
        if entry.error:  # also while it is in use: an error always has its reason
            print(f"            {'reason':<9} {entry.error}")
        for user in entry.used_by:
            for label, text in items_of(user):
                print(f"            {label:<9} {text}")
        for text in entry.work:  # such as "CI-ESP32-001 for BD-ESP32"
            print(f"            {text[:2]:<9} {text}")
        if entry.capacity:
            print(f"            {'capacity':<9} {entry.capacity}")
        for one in entry.channels:  # each one in a line of its own: is it used, and where is it
            place = one.place or (f"was at {one.last_place}" if one.last_place else "its cable is missing")
            print(f"            - {f'{one.phase}:':<8} {one.id:<{width}}  {f'{one.mode:<4}  ' if one.mode else ''}{place}")
        for place in () if entry.channels else entry.usb:
            print(f"            {'usb':<9} {place}")
        if entry.containers:
            print(f"            {'in Docker':<9} {entry.containers}")
        for job in entry.jobs:
            print(f"            {'does':<9} {job}")
        if entry.process != NOT_STARTED:
            print(f"            {'process':<9} {entry.process}")
        for event in entry.events:
            print(f"            {'event':<9} {event}")
        for number, waiter in enumerate(entry.waiting, start=1):
            print(f"            {'waiting':<9} {number}. {waiter}")
    return 0


def waiting_time(text: str) -> float:
    """Read --wait. "nan" would be a time that is never over."""
    if not 0 <= (seconds := float(text)) < math.inf:
        raise ValueError
    return seconds


def reserve(device: str, command: list[str], purpose: str, wait: float = 0) -> int:
    """Run a command while a device or a project is reserved for it. The command has the terminal, or the pipe, of this one."""
    from main_mcp.config import load_config
    from main_mcp.locks import DeviceBusy, LockManager, hardware_of, this_is_a_command, when_free
    from sub_mcp.boards.devices import lock_name
    from sub_mcp.cli.cli_mcp import describe_busy

    this_is_a_command(ENDS)  # nobody knows whether it can be stopped: it can be writing the flash
    name = lock_name(device)
    if name not in load_config().devices and not name.startswith("project/"):
        raise SystemExit(f"Unknown device or project {device!r}.")
    if not shutil.which(command[0]):
        raise SystemExit(f"{command[0]} was not found.")
    locks = LockManager(lambda _: None)
    try:
        when_free(lambda: locks.acquire(name, "terminal", purpose[:200], 30 * 86400), wait)  # it ends with the command, also with a long test
    except DeviceBusy as exc:
        print(describe_busy(exc, wait, {name, *hardware_of(name)}), file=sys.stderr)
        return 2
    try:
        process = subprocess.Popen(command)
    except OSError as exc:  # for example a script without its first line #!
        locks.release(name)
        raise SystemExit(f"{command[0]} cannot be started: {exc.strerror}") from exc
    # The command gets Ctrl+C itself. The device must stay registered until it has ended.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, lambda *_: process.terminate())
    code = process.wait()
    locks.release(name)
    return code if code >= 0 else 128 - code


def main() -> int:
    parser = argparse.ArgumentParser(prog=program("lnxdev-main_mcp"), description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    serve = commands.add_parser("serve", help="run the Main MCP; systemd does this")
    serve.add_argument("--dir", type=Path, help="instead of lock_dir in server.toml")
    commands.add_parser("status", help="show what is in use")
    use = commands.add_parser("use", help="run a command in the terminal while a device is reserved for it")
    use.add_argument("--wait", type=waiting_time, default=0, metavar="SECONDS", help="wait for a device that is in use")
    use.add_argument("device")
    use.add_argument("command", nargs=argparse.REMAINDER, help="the command and its arguments")
    arguments = parser.parse_args()
    show_command()
    from mcp.server.mcpserver.exceptions import ToolError

    try:
        if arguments.action == "serve":
            from main_mcp.config import load_config

            show_mcp("main_mcp")
            return _serve(arguments.dir or load_config().lock_dir)
        if Path(sys.argv[0]).name == "lnxdev-main_mcp":
            tell_new_name(f"lnxdev-main_mcp {arguments.action}", f"lnxdev-cli {arguments.action}")
        if arguments.action == "status":
            return _print_status()
        if arguments.command[:1] == ["--"]:
            del arguments.command[0]
        if not arguments.command:
            parser.error("use needs a command")
        return reserve(arguments.device, arguments.command, " ".join(arguments.command), arguments.wait)
    except ToolError as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
