"""Exclusive use of devices, registered with the Main MCP.

Each agent connection runs its own server process. The Main MCP gives a device to one process at a time and
releases it when that process ends. Within this process, LockManager knows which agent or job holds it.
"""

import contextlib
import functools
import json
import os
import socket
import sys
import threading
import time
import uuid
from collections.abc import Callable, Iterable, Iterator
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_config
from main_mcp.main_mcp import SOCKET, STOPS, Claim

CONNECT_SECONDS = 10  # a restart by the watchdog takes less
ANSWER_SECONDS = 10
CHECK_SECONDS = 0.5
STOP_SECONDS = 45  # so long an agent or an issue waits until a command has stopped; it ends writing the flash first
TELL_SECONDS = 30  # a new reason for waiting is not told more often
TURN_SECONDS = 600  # a repeated test lets others go first between two runs, and waits this long for its next turn


def _readable(resource: str) -> str:
    """Return the name of a project instead of its whole path, and that of a tool, a CI_ID, or a CD_ID without its kind."""
    if resource.startswith("project/"):
        project, _, folder = resource.partition("#")
        return f"the project {Path(project).name}" + (f", build folder {folder}" if folder else "")
    return resource.removeprefix("tool/").removeprefix("id/")


def _first(resource: str) -> str:
    """The same at the start of a sentence."""
    return _readable(resource).replace("the project ", "The project ", 1)


def _how_long(claim: Claim) -> str:
    """An agent has a lock for a time. A job has it until its end, so the time limit of its lock says nothing."""
    since, until = (datetime.fromisoformat(text) for text in (claim.since, claim.expires_at))
    return f"since {since.astimezone():%H:%M:%S}, until it ends" if until - since >= timedelta(hours=23) else f"until {claim.expires_at}"


def _clock(since: str) -> str:
    return f"{datetime.fromisoformat(since).astimezone():%Y-%m-%d %H:%M:%S}"


class DeviceBusy(ToolError):
    """Someone else is using the device. The text is for agents; the fields are for the table of a command."""

    def __init__(self, text: str, device: str = "", user: str = "", purpose: str = "", since: str = "") -> None:
        super().__init__(text)
        self.device, self.user, self.purpose, self.since = device, user, purpose, since


_command = ""  # of this process


def this_is_a_command(kind: str) -> None:
    """Put this process behind all agents and issues. STOPS: it also stops for them, see sub_mcp/cli."""
    global _command
    _command = kind


_place: ContextVar[dict | None] = ContextVar("place", default=None)  # in the waiting line, of the job in this thread


def when_free[T](
    action: Callable[[], T],
    wait_seconds: float,
    tell: Callable[[str], None] = lambda text: print(text, file=sys.stderr, flush=True),
    stopped: Callable[[], bool] = lambda: False,
    needs: Iterable[str] = (),
    run_id: str = "",
) -> T:
    """Do an action that needs devices. While one of them is in use, wait in the line of the Main MCP and try again.

    It tells why it waits at the start, and again when the reason has changed. With needs, the Main MCP knows everything
    that the job is going to use, and gives nothing before all of it is free.
    """
    if wait_seconds <= 0:
        return action()
    place, deadline = {"place": uuid.uuid4().hex, "since": time.time(), "needs": sorted(needs), "run_id": run_id}, time.monotonic() + wait_seconds
    waiting, told = "", 0.0
    token = _place.set(place)
    try:
        while True:
            try:
                return action()
            except DeviceBusy as exc:
                if time.monotonic() >= deadline or stopped():
                    raise
                if not waiting or (str(exc) != waiting and time.monotonic() - told >= TELL_SECONDS):
                    tell(f"Waiting: {exc}")
                    waiting, told = str(exc), time.monotonic()
            time.sleep(0.5)
    finally:
        _place.reset(token)
        if waiting:
            with contextlib.suppress(ToolError):  # the action has its result; the Main MCP forgets the place after a few seconds
                main_client().leave(place["place"])


@dataclass
class Holder:
    agent: str
    purpose: str
    since: str
    expires_at: str


@dataclass
class Waiting:
    """A job in the waiting line."""

    agent: str
    purpose: str
    since: float
    resources: list[str]
    command: bool = False
    run_id: str = ""
    hardware: list[str] = field(default_factory=list)  # everything that it needs, also what is free now: its channels, too

    def describe(self) -> str:
        since = datetime.fromtimestamp(self.since).strftime("%H:%M:%S")
        run = f", RUN_ID {self.run_id}" if self.run_id else ""
        return f"{self.agent}: {self.purpose}{run}, for {', '.join(map(_readable, self.resources))}, since {since}"


@dataclass
class _Held:
    holder: Holder
    timer: threading.Timer
    job: object | None  # set if a background job took the lock for itself
    below: "_Held | None" = None  # the job that still uses the device while an agent has its lock


# The Main MCP sends nothing else to this process: it can be newer than an agent that is still connected.
KNOWS = sorted({*Claim.__dataclass_fields__, *Waiting.__dataclass_fields__})


class MainClient:
    """The connection of this process to the Main MCP. It connects again after a restart of the Main MCP."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._id = uuid.uuid4().hex
        self._mutex = threading.Lock()
        self._socket: socket.socket | None = None
        self._claims: dict[str, dict] = {}
        self._managers: dict[str, tuple["LockManager", Holder]] = {}  # local locks, even if the Main MCP loses a claim
        self._watching = False

    def _connect(self) -> None:
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.settimeout(ANSWER_SECONDS)
        try:
            connection.connect(str(self._path))
            self._socket, self._file = connection, connection.makefile("rb")
            answer = self._send({"action": "hello", "client": self._id, "claims": list(self._claims.values()), "knows": KNOWS})
            if "error" in answer:
                raise ConnectionError(answer["error"])
            for resource in answer["lost"]:  # only if the Main MCP has lost its state
                self._claims.pop(resource, None)
        except BaseException:
            self._socket = None
            connection.close()
            raise

    def _send(self, message: dict) -> dict:
        self._write(message)
        return self._read()

    def _write(self, message: dict) -> None:
        self._socket.sendall(json.dumps(message).encode() + b"\n")

    def _read(self) -> dict:
        line = self._file.readline()
        if not line.endswith(b"\n"):
            raise ConnectionError("the connection was closed")
        return json.loads(line)

    def _close(self) -> None:
        if self._socket:
            self._file.close()
            self._socket.close()
            self._socket = None

    def _ask(self, message: dict, wait_seconds: float = CONNECT_SECONDS) -> dict:
        """Send a message, and send it again after a restart. The Main MCP has to know if it can have got it before."""
        deadline = time.monotonic() + wait_seconds
        while True:
            sent = False
            try:
                if self._socket is None:
                    self._connect()
                self._write(message)  # fails if the Main MCP has already ended
                sent = True
                answer = self._read()
                break
            except (OSError, ValueError) as exc:
                self._close()
                if sent:
                    message = {**message, "again": True}
                if time.monotonic() >= deadline:
                    raise ToolError(
                        f"The Main MCP does not answer at {self._path}: {exc}. "
                        "Start it with: systemctl --user start lnxdev-main_mcp (or: lnxdev-main_mcp serve)"
                    ) from None
            time.sleep(0.1)
        if "error" in answer:
            raise ToolError(f"The Main MCP reports: {answer['error']}")
        return answer

    def claim(
        self,
        resource: str,
        holder: Holder,
        mcps: Iterable[str] = (),
        job: str = "",
        beside: str = "",
        *,
        manager: "LockManager | None" = None,
    ) -> Claim | None:
        """Register the use of a resource. Return who uses it if it is not free, or who is next in the waiting line."""
        entry = self._entry(resource, holder, mcps) | {"job": job, "beside": beside}
        with self._mutex:
            place = _place.get()
            if manager is not None and (held := self._managers.get(resource)) and held[0] is not manager:
                current = held[1]
                if place:
                    self._ask({"action": "wait", "claim": entry, "place": place})
                raise DeviceBusy(f"{_first(resource)} is locked by {current.agent} for {current.purpose!r}.",
                                 _readable(resource), current.agent, current.purpose, _clock(current.since))
            answer = self._ask({"action": "claim", "claim": entry, "place": place})
            if answer.get("in_line"):
                first = answer["holder"]
                raise DeviceBusy(f"{_first(resource)} is kept for {first['agent']}, {first['purpose']!r}, which is next in the waiting line.",
                                 _readable(resource), first["agent"], f"{first['purpose']}, next in the waiting line")
            if not answer["ok"]:
                return Claim(**answer["holder"])
            self._claims[resource] = entry
            if manager is not None:
                self._managers[resource] = manager, holder
            if not self._watching:
                self._watching = True
                threading.Thread(target=self._watch, daemon=True).start()
        return None

    @staticmethod
    def _entry(resource: str, holder: Holder, mcps: Iterable[str]) -> dict:
        return {"resource": resource, **asdict(holder), "mcps": list(mcps), "equipments": hardware_of(resource), "command": _command}

    def wait(self, resource: str, holder: Holder) -> None:
        """Take a place in the line for something that another job of this process uses."""
        if place := _place.get():
            self.request("wait", claim=self._entry(resource, holder, ()), place=place)

    def leave(self, place: str) -> None:
        with self._mutex:
            self._ask({"action": "leave", "place": place}, 0)

    def waiting(self) -> list[Waiting]:
        """Return the waiting line, the next job first."""
        return [Waiting(**entry) for entry in self.request("status").get("waiting", [])]

    def has(self, resource: str) -> bool:
        return resource in self._claims

    def release(self, resource: str) -> None:
        with self._mutex:
            self._claims.pop(resource, None)
            self._managers.pop(resource, None)
            try:
                self._ask({"action": "release", "resource": resource}, 0)
            except ToolError:
                pass  # the next connection tells the Main MCP what is still in use

    def tag(self, resources: list[str], run_id: str) -> None:
        """Tell which run uses these resources, for the status and for everybody who waits."""
        for resource in resources:
            if entry := self._claims.get(resource):
                entry["run_id"] = run_id  # also after a restart of the Main MCP
        self.request("tag", resources=resources, run_id=run_id)

    def progress(self, resource: str, text: str) -> None:
        with self._mutex:
            try:
                self._ask({"action": "progress", "resource": resource, "text": text}, 0)
            except ToolError:
                pass  # only for information

    def output(self, resource: str, text: str) -> None:
        with self._mutex:
            try:
                self._ask({"action": "output", "resource": resource, "text": text}, 0)
            except ToolError:
                pass  # only for information

    def status(self) -> list[Claim]:
        with self._mutex:
            return [Claim(**claim) for claim in self._ask({"action": "status"})["claims"]]

    def same_account(self) -> bool:
        """Only then the Main MCP starts Sub MCPs for this process."""
        try:
            return self._path.stat().st_uid == os.getuid()
        except OSError:
            self.status()  # says why the Main MCP cannot be used
            raise

    def request(self, action: str, **fields: object) -> dict:
        """Use the request and response queues of the Main MCP."""
        with self._mutex:
            return self._ask({"action": action, **fields})

    def _watch(self) -> None:
        """Register again soon after a restart of the Main MCP."""
        while True:
            time.sleep(CHECK_SECONDS)
            with self._mutex:
                try:
                    self._ask({"action": "status"}, 0)
                except ToolError:
                    pass


_clients: dict[Path, MainClient] = {}
_clients_mutex = threading.Lock()


def main_client() -> MainClient:
    path = load_config().lock_dir / SOCKET
    with _clients_mutex:
        if path not in _clients:
            _clients[path] = MainClient(path)
        return _clients[path]


def hardware_of(name: str) -> list[str]:
    """Return everything that is used together with a device: the instruments in its settings, where it is on the USB, and its channels.

    So the Main MCP also knows two names as the same hardware when the settings do not say it.
    """
    from main_mcp.channels import all_channels  # only for a device
    from sub_mcp.equipment import port_users

    if name.startswith("project/") and "#" not in name:
        return _build_folders(name)
    if not (device := load_config().devices.get(name)):
        return []
    known, devices = all_channels(load_config().devices), load_config().devices
    channels = [one.id for one in known if one.device == name]
    if device.usb_id:  # a debug probe: its channels are those of the board behind it, also while the cable is gone
        behind = [one for one in known if one.device in devices and name in devices[one.device].equipments]
        channels += [one.id for one in behind if one.usb_id.startswith(device.usb_id) or not channels]
    return [*device.equipments, *port_users.usb_places(device), *channels]


def _build_folders(project: str) -> list[str]:
    """Return the build folders of a project. Who reserves it also gets these: one CI_ID uses only its own."""
    from main_mcp.config import load_ids
    from sub_mcp.boards.devices import source_name_of  # it needs this module

    names = [source_name_of(ci) for ci in load_ids()[0].values() if ci.build_folder]
    return sorted({name for name in names if name.partition("#")[0] == project})


def unregistered_user(name: str) -> str:
    """Return the program that uses a device without the Main MCP, or "". A command in a terminal can do this."""
    from sub_mcp.equipment import port_users  # only for a device

    devices = load_config().devices
    if name not in devices:
        return ""
    names = {name, *devices[name].equipments, *(other for other, entry in devices.items() if name in entry.equipments)}
    if (known := main_client().request("status").get("pids")) is None:
        return ""  # a Main MCP that has not been restarted since the update
    registered = {os.getpid(), *known}
    return port_users.unregistered_user([devices[other] for other in names if other in devices], registered)


def _job_id(job: object | None) -> str:
    """Tell apart the jobs of this process for the Main MCP. The object lives as long as its lock, so its number is unique."""
    return f"{id(job):x}" if job else ""


class LockManager:
    """What this process has reserved."""

    def __init__(self, on_release: Callable[[str], None]) -> None:
        self._on_release = on_release  # called while the device is still reserved
        self._mutexes: dict[str, threading.Lock] = {}  # one per device, so that devices do not wait for each other
        self._held: dict[str, _Held] = {}
        self._clients: dict[str, MainClient] = {}

    def _mutex(self, name: str) -> threading.Lock:
        return self._mutexes.setdefault(name, threading.Lock())

    def acquire(
        self,
        name: str,
        agent: str,
        purpose: str,
        timeout_seconds: int,
        job: object | None = None,
        mcps: Iterable[str] = (),
        beside: str | None = None,
    ) -> Holder:
        """Lock a device, or extend the lock if this process already holds it.

        A background job passes itself as job. An agent that locks the device meanwhile takes over the lock.
        A pipeline run passes the Sub MCPs that it uses as mcps, and its own board as beside.
        """
        with self._mutex(name):
            current = self._held.get(name)
            now = datetime.now(UTC)
            holder = Holder(
                agent=agent,
                purpose=purpose,
                since=current.holder.since if current else now.isoformat(timespec="seconds"),
                expires_at=(now + timedelta(seconds=timeout_seconds)).isoformat(timespec="seconds"),
            )
            if job and current:
                main_client().wait(name, holder)
                raise DeviceBusy(f"{_first(name)} is locked by {current.holder.agent} for {current.holder.purpose!r}.",
                                 _readable(name), current.holder.agent, current.holder.purpose, _clock(current.holder.since))
            client = self._clients.setdefault(name, main_client()) if current else main_client()
            user = job or (current and (current.job or current.below and current.below.job))  # a job below an agent still uses it
            claim = functools.partial(client.claim, name, holder, mcps, _job_id(user), beside or "", manager=self)
            other = claim()
            if other and other.command == STOPS and not _command:
                other = self._after_command(client, claim)
            if other:
                text = f"{_first(name)} is" if other.resource == name else f"{_first(name)} uses the same {'source' if name.startswith('project/') else 'hardware'} as {_readable(other.resource)}, which is"
                raise DeviceBusy(f"{text} locked by {other.agent} for {other.purpose!r}{f', RUN_ID {other.run_id},' if other.run_id else ''} {_how_long(other)}.",
                                 _readable(name) if other.resource == name else f"{_readable(name)}, the same {'source' if name.startswith('project/') else 'hardware'} as {_readable(other.resource)}",
                                 other.agent, ", ".join(filter(None, (other.purpose, other.run_id and f"RUN_ID {other.run_id}", other.progress))), _clock(other.since))
            if not current:
                try:
                    if program := unregistered_user(name):
                        raise DeviceBusy(f"{name} is used by {program}, which the Main MCP does not know. End it, or start it with: lnxdev-cli use {name} <command>",
                                         name, program, "a program that was started without the Main MCP")
                except BaseException:
                    client.release(name)
                    raise
            self._clients[name] = client

            timer = threading.Timer(timeout_seconds, self._expire, args=(name,))
            timer.daemon = True
            if current:
                current.timer.cancel()
            below = (current if current.job else current.below) if current else None  # the job goes on, and gets the lock back
            self._held[name] = _Held(holder, timer, job, below)
            timer.start()
            return holder

    @staticmethod
    def _after_command(client: MainClient, claim: Callable[[], Claim | None]) -> Claim | None:
        """Wait until a command in a terminal has stopped. The Main MCP has told it to."""
        mine = _place.set({"place": uuid.uuid4().hex, "since": time.time()}) if not _place.get() else None
        deadline = time.monotonic() + STOP_SECONDS
        try:
            while (other := claim()) and other.command == STOPS and time.monotonic() < deadline:
                time.sleep(0.2)
            return other
        finally:
            if mine:
                place = _place.get()
                _place.reset(mine)
                with contextlib.suppress(ToolError):
                    client.leave(place["place"])

    def release(self, name: str, job_too: bool = False) -> None:
        """End the lock of an agent. With job_too, also that of a job that could not begin."""
        with self._mutex(name):
            held = self._held.get(name)
            if not held:
                raise ToolError(f"{name} is not locked by this connection. The lock may have expired.")
            if held.job and not job_too:
                raise ToolError(f"{name} is used by a job of this connection: {held.holder.purpose}. It releases the device itself.")
            if not self._give_back(name):
                self._release(name)

    def release_job(self, name: str, job: object) -> None:
        """Release the lock of a background job, unless it has ended or an agent has taken it over."""
        with self._mutex(name):
            held = self._held.get(name)
            if held and held.job is job:
                self._release(name)
            elif held and held.below and held.below.job is job:
                held.below = None  # the agent keeps the device until its own lock ends

    def progress(self, name: str, text: str) -> None:
        if name in self._held and (client := self._clients.get(name)):
            client.progress(name, text)

    def output(self, name: str, text: str) -> None:
        if name in self._held and (client := self._clients.get(name)):
            client.output(name, text)

    def held(self, name: str) -> bool:
        """Return whether this process holds the lock, for an agent or for a background job."""
        return name in self._held

    def held_by_agent(self, name: str) -> bool:
        held = self._held.get(name)
        return held is not None and held.job is None and held.below is None  # else it still belongs to a job

    @contextlib.contextmanager
    def holding(self, name: str) -> Iterator[None]:
        """Require the lock and keep it from expiring during a short operation."""
        with self._mutex(name):
            if name not in self._held:
                raise ToolError(f"{name} is not locked by this connection. Call lock_device first.")
            if not self._clients[name].has(name):
                raise ToolError(f"The Main MCP has lost the lock of {name} and gave it to someone else.")
            yield

    def _expire(self, name: str) -> None:
        with self._mutex(name):
            held = self._held.get(name)
            # The lock may have been released or extended while this timer was firing.
            if held and held.timer is threading.current_thread() and not self._give_back(name):
                self._release(name)

    def _give_back(self, name: str) -> bool:
        """The lock of an agent ends. Give it back to the job of this process that still uses the device, and return whether there is one."""
        held = self._held[name]
        if not (below := held.below):
            return False
        held.timer.cancel()
        seconds = (datetime.fromisoformat(below.holder.expires_at) - datetime.now(UTC)).total_seconds()
        if seconds <= 0:
            return False
        with contextlib.suppress(ToolError):  # no answer: the Main MCP starts again, and the next action asks it
            if self._clients[name].claim(name, below.holder, (), _job_id(below.job), manager=self):
                return False  # somebody else has it since the connection was lost
        timer = threading.Timer(seconds, self._expire, args=(name,))
        timer.daemon = True
        self._held[name] = _Held(below.holder, timer, below.job)
        timer.start()
        return True

    def _release(self, name: str) -> None:
        held = self._held.pop(name)
        held.timer.cancel()
        try:
            self._on_release(name)
        finally:
            self._clients.pop(name).release(name)
