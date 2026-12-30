"""The request and response queue of a Sub MCP that is a process of its own. The Main MCP keeps both in memory.

A client submits a request and asks for its response. The Sub MCP takes the requests one after another and responds.
Nothing is saved: after a restart of the Main MCP, the clients submit again what has no response yet.
But a job that can change something is never done twice: its client gets an error instead.
"""

import os
import signal
import subprocess
import sys
import threading
import time
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

PRIORITIES = ("high", "normal", "low")
MOST_ATTEMPTS = 2  # a request that stops the Sub MCP twice is given up
OLD_LOG = "log.old.txt"
LOG_BYTES = 1024 * 1024  # a larger log.txt becomes log.old.txt, also while the Sub MCP runs
SILENT_SECONDS = 30  # a Sub MCP that has not asked for work for so long hangs
WARN_SECONDS = 5  # it asks twice a second, so the status already shows this silence


@dataclass
class Request:
    id: str
    client: str
    priority: str
    requested: int  # when the job was requested, in nanoseconds
    body: dict | None = None  # None: the place is taken, but the input is not ready
    state: str = "waiting"  # then "running" and "answered"; "cancelled" while the Sub MCP still has to stop it
    attempts: int = 0
    started: float = 0  # when the Sub MCP took it, in seconds since 1970
    response: dict | None = None


class RequestQueue:
    def __init__(self, attempts: int = MOST_ATTEMPTS) -> None:
        self._attempts = attempts
        self._changed = threading.Condition()
        self._requests: dict[str, Request] = {}
        self._by_priority = False
        self._parallel = 1
        self._starts = 0  # of the Sub MCP

    def _count(self, *states: str) -> int:
        return sum(request.state in states for request in self._requests.values())

    def waiting(self) -> dict:
        with self._changed:
            return {"ok": True, "waiting": self._count("waiting")}

    def unanswered(self) -> int:
        with self._changed:
            return self._count("waiting", "running")

    def jobs(self) -> list[dict]:
        """Return what the Sub MCP works on, and what waits: only the name of each action, never its arguments."""
        with self._changed:
            return [
                {"action": str(request.body.get("action", "")), "state": request.state, "since": request.started}
                for request in self._requests.values() if request.body and request.state in ("waiting", "running")
            ]  # fmt: skip

    def submit(self, client: str, entry: dict, again: bool = False) -> dict:
        """Add a request, or the body of one that is known. Submitting the same request again changes nothing.

        again: a Main MCP that has ended can have got it as well, and nobody knows how far it came.
        """
        with self._changed:
            request = self._requests.get(entry["id"])
            if request is None and again and self._attempts == 1:
                return {"ok": True}  # it stays unknown, so its client reports that the job was lost
            if request is None:
                waiting = self._count("waiting")
                if entry["limit"] is not None and waiting >= entry["limit"]:
                    return {"ok": False, "waiting": waiting}
                if entry["priority"] not in PRIORITIES:
                    raise ValueError("unknown priority")
                request = Request(entry["id"], client, entry["priority"], int(entry["requested"]))
                self._requests[request.id] = request
            elif request.client != client:
                raise ValueError("this id belongs to another client")
            if request.body is None:
                request.body = entry["body"]
            # The latest settings apply, so that a change of the configuration needs no restart.
            self._by_priority, self._parallel = bool(entry["by_priority"]), int(entry["parallel"])
            self._changed.notify_all()
        return {"ok": True}

    def response(self, client: str, request_id: str) -> dict:
        with self._changed:
            request = self._requests.get(request_id)
            if request is None or request.client != client:
                return {"ok": True, "state": "unknown"}
            return {"ok": True, "state": request.state, "response": request.response}

    def forget(self, client: str, request_id: str | None = None) -> dict:
        """Drop one request of a client, or all of them when the client is gone."""
        with self._changed:
            for request in list(self._requests.values()):
                if request.client != client or request_id not in (None, request.id):
                    continue
                if request.state in ("running", "cancelled"):
                    request.state = "cancelled"
                else:
                    del self._requests[request.id]
            self._changed.notify_all()
        return {"ok": True}

    def _next(self) -> Request | None:
        if self._count("running", "cancelled") >= self._parallel:
            return None
        ready = [request for request in self._requests.values() if request.state == "waiting" and request.body is not None]

        def rank(request: Request) -> tuple:
            return PRIORITIES.index(request.priority) if self._by_priority else 0, request.requested, request.id

        return min(ready, key=rank, default=None)

    def take(self, seconds: float, process: subprocess.Popen | None = None) -> dict:
        """Give the next request to the Sub MCP, and tell it which requests it has to stop."""
        with self._changed:
            start = self._starts
            self._changed.wait_for(
                lambda: self._next() or self._count("cancelled") or self._starts != start, min(seconds, 5)
            )
            if self._starts != start or (process is not None and process.poll() is not None):
                return {"ok": True, "request": None, "cancelled": []}
            cancelled = [request.id for request in self._requests.values() if request.state == "cancelled"]
            request = self._next()
            if request:
                request.state = "running"
                request.attempts += 1
                request.started = time.time()
            return {"ok": True, "request": request and {"id": request.id, "body": request.body}, "cancelled": cancelled}

    def respond(self, request_id: str, response: dict) -> dict:
        with self._changed:
            request = self._requests.get(request_id)
            if request and request.state == "cancelled":
                del self._requests[request_id]
            elif request and request.state == "running":
                request.state, request.response, request.body = "answered", response, {}
            self._changed.notify_all()
        return {"ok": True}

    def start_again(self) -> None:
        """Put back what a Sub MCP was working on when it ended."""
        with self._changed:
            self._starts += 1
            for request in list(self._requests.values()):
                if request.state == "cancelled":
                    del self._requests[request.id]
                elif request.state == "running" and request.attempts < self._attempts:
                    request.state = "waiting"
                elif request.state == "running":
                    request.state = "answered"
                    request.response = {"error": f"The Sub MCP stopped while it worked on this request (attempt {request.attempts})."}
            self._changed.notify_all()


def _descendants(pid: int) -> dict[int, str]:
    """Return the processes that a process has started, and those that they have started, each with its start time."""
    parents: dict[int, list[tuple[int, str]]] = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdecimal() and (found := _process(int(entry.name))):
            parents.setdefault(found[1], []).append((int(entry.name), found[2]))
    known, new = {}, [pid]
    while new:
        children = parents.get(new.pop(), [])
        known.update(children)
        new += [child for child, _ in children]
    return known


def _process(pid: int) -> tuple[str, int, str] | None:
    """Return the name, the parent, and the start time of a process."""
    try:
        text = Path(f"/proc/{pid}/stat").read_text(errors="replace")
    except OSError:
        return None
    fields = text[text.rindex(")") + 2 :].split()
    return text[text.index("(") + 1 : text.rindex(")")], int(fields[1]), fields[19]


def _end_all(processes: dict[int, str]) -> None:
    """End what a Sub MCP has left. The start time shows that a number was not given to another process meanwhile."""
    for pid, started in processes.items():
        found = _process(pid)
        # OpenOCD and esptool end by themselves, but first they finish what they write: half a firmware stops a board.
        if found and found[2] == started and not found[0].startswith(("openocd", "esptool")):
            with suppress(ProcessLookupError, PermissionError):
                os.kill(pid, signal.SIGKILL)


def follow_log() -> None:
    """In a Sub MCP: go on in a new log.txt after limit_log() has renamed the old one."""
    with suppress(OSError):
        path = Path(os.readlink("/proc/self/fd/2").removesuffix(" (deleted)"))
        if path.name != OLD_LOG:
            return
        log = os.open(path.with_name("log.txt"), os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        os.dup2(log, 2)
        os.close(log)


class SubMcpProcess:
    """Starts a Sub MCP with its first request, and starts it again when it ends or hangs."""

    def __init__(self, module: str, arguments: list[str], queue: RequestQueue, folder: Path) -> None:
        self._command = [sys.executable, "-m", module, *arguments]
        self._queue = queue
        self._folder = folder
        self._mutex = threading.Lock()
        self._process: subprocess.Popen | None = None
        self._environment: dict[str, str] | None = None
        self._last_sign = 0.0
        self._since = 0.0  # when the current process was started, in seconds since 1970
        self._restarts = 0
        self._closed = False

    def _log(self) -> int | None:
        """Open log.txt in the folder of the Sub MCP. Without it, messages go to the log of the Main MCP."""
        path = self._folder / "log.txt"
        try:
            self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self._folder.lstat().st_uid != os.getuid():  # someone else could have created it in /tmp
                raise PermissionError(f"{self._folder} belongs to another account.")
            return os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        except OSError as exc:
            print(f"Cannot write {path}: {exc}", file=sys.stderr, flush=True)
            return None

    def limit_log(self) -> None:
        """Give a long log another name. No line is lost: the Sub MCP writes into the renamed file until follow_log() opens the new one."""
        path = self._folder / "log.txt"
        try:
            if path.lstat().st_size <= LOG_BYTES or path.is_symlink():
                return
            path.replace(path.with_name(OLD_LOG))
        except OSError:
            pass  # there is no log yet, or the disk is full; the Sub MCP is more important

    def _start(self) -> None:
        self.limit_log()
        log = self._log()
        try:
            if log is not None:
                os.write(log, f"{datetime.now():%Y-%m-%d %H:%M:%S} {self._command[2]} is started.\n".encode())
            # The Sub MCP ends when this pipe closes, so it never outlives the Main MCP.
            self._process = subprocess.Popen(
                self._command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log, env=self._environment
            )
        finally:
            if log is not None:
                os.close(log)
        self._last_sign, self._since = time.monotonic(), time.time()

    def start(self, environment: dict[str, str] | None = None) -> None:
        with self._mutex:
            if self._process is None and not self._closed:
                self._environment = environment
                self._start()

    def is_process(self, pid: int) -> bool:
        return self.running_process(pid) is not None

    def running_process(self, pid: int) -> subprocess.Popen | None:
        """Return the process that made the call. Its calls are also its signs of life."""
        with self._mutex:
            if self._process is None or self._process.pid != pid or self._process.poll() is not None:
                return None
            self._last_sign = time.monotonic()
            return self._process

    def state(self) -> dict:
        """Tell whether the process is alive, for the status."""
        with self._mutex:
            silent = time.monotonic() - self._last_sign
            if self._process is None:
                state = "not started"
            elif self._process.poll() is not None:
                state = "ended"
            else:
                state = "silent" if silent >= WARN_SECONDS else "running"
            return {"state": state, "since": self._since, "silent_seconds": round(silent), "restarts": self._restarts}

    def _end(self, wait_seconds: float) -> None:
        started = _descendants(self._process.pid)  # later nobody knows whose they were
        self._process.stdin.close()
        try:
            self._process.wait(wait_seconds)
        except subprocess.TimeoutExpired:
            started |= _descendants(self._process.pid)
            self._process.kill()
            self._process.wait()
        _end_all(started)

    def check(self) -> None:
        with self._mutex:
            if self._process is None:
                return
            if self._process.poll() is None:
                if time.monotonic() - self._last_sign < SILENT_SECONDS:
                    return
            elif time.monotonic() - self._last_sign < 1:
                return  # it ended right after its last sign: do not start it in a tight loop
            print(f"{self._command[2]} has ended or hangs. It is started again.", file=sys.stderr, flush=True)
            self._end(0)
            self._queue.start_again()
            self._restarts += 1
            self._start()

    def close(self) -> None:
        """End it, and give it time to release its devices."""
        with self._mutex:
            self._closed = True
            if self._process:
                self._end(3)
                self._process = None
