"""Run the steps of a CI_ID in a container. Its Dockerfile is target_dockers/Dockerfile.<host or target>.<name>.<version>; the boards stay with the server."""

import fcntl
import hashlib
import os
import re
import shlex
import signal
import subprocess
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager, suppress
from datetime import datetime
from pathlib import Path
from typing import IO

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DOCKERFILE, target_projects_dir

LABEL = "lnxdev.dockerfile"  # the checksum of the Dockerfile that an image was made from
IMAGE = re.compile(r"^# *image: *([a-z0-9][\w./-]*:[\w.-]+) *$", re.MULTILINE)
PROJECTS = re.compile(rb"^# *projects:.*\n", re.MULTILINE)
PLACES = max(1, (os.cpu_count() or 1) // 4)  # so many builds run in containers at the same time: each one needs some processors
SECONDS = 3600  # an image can have several gigabytes
ANSWER_SECONDS = 20
LOG = "log-docker.log"  # of a run: every container that it has used
RUN = "lnxdev.run"  # the RUN_ID that a container belongs to
MISSING = "Docker is missing, or does not run for this account. See lnxdev-cli docker, or install it: lnxdev-cli install docker"


@contextmanager
def turn(dockerfile: Path, stop: threading.Event | None = None, waits: Callable[[], None] | None = None, places: int = 0) -> Iterator[bool]:
    """Wait for one of the places for builds in a container, or without places until nobody else makes an image. False: stopped.

    waits is called once if it has to wait, so that the status shows it."""
    names = [f".lock-{number}" for number in range(1, places + 1)] or [".lock"]
    with ExitStack() as files:  # free when this process ends, however it ends
        opened, alone = [files.enter_context((dockerfile.parent / name).open("a")) for name in names], False
        while not alone and not (stop and stop.is_set()):
            if not (alone := any(map(_take, opened))):  # any() ends at the first free one
                if waits:
                    waits()
                    waits = None
                time.sleep(0.2)
        yield alone


def _take(file: IO[str]) -> bool:
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def ask(*arguments: str) -> subprocess.CompletedProcess:
    """Run a command of docker that answers at once."""
    return _docker(*arguments, seconds=ANSWER_SECONDS)


def runs() -> bool:
    """Does Docker answer? It can be installed, but stopped."""
    try:
        return not ask("version", "--format", "{{.Server.Version}}").returncode
    except ToolError:
        return False


def image_of(dockerfile: Path) -> str:
    """Return the name of the image, which the Dockerfile has in its first line. Its version is also the one of the file."""
    try:
        found = IMAGE.search(dockerfile.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise ToolError(f"{dockerfile} cannot be read: {exc}") from None
    version = DOCKERFILE.fullmatch(dockerfile.name)[1]
    if not found or found[1].rpartition(":")[2] != version:
        raise ToolError(f"{dockerfile} needs this line, with the version of its name: # image: <account>/<name>-build:{version}")
    return found[1]


def checksum_of(dockerfile: Path) -> str:
    """Return what an image is made from. One more project changes nothing in the image."""
    return hashlib.sha256(PROJECTS.sub(b"", dockerfile.read_bytes().replace(b"\r\n", b"\n"))).hexdigest()


def prepare(dockerfile: Path, stop: threading.Event | None = None) -> str:
    """Return the image that was made from exactly this Dockerfile: the one here, the one of Docker Hub, or else a new one."""
    image, wanted = image_of(dockerfile), checksum_of(dockerfile)
    if not runs():
        raise ToolError(MISSING)
    if _made_from(image) == wanted:
        return image
    with turn(dockerfile, stop) as alone:
        if not alone:
            raise ToolError("Stopped while it was waiting for another build.")
        if _made_from(image) != wanted:  # another build may have made it meanwhile
            _docker("pull", "--quiet", image, stop=stop)  # it may not be there yet
        if _made_from(image) != wanted:
            done = _docker("build", "--label", f"{LABEL}={wanted}", "--tag", image, "--file", str(dockerfile), str(dockerfile.parent), stop=stop)
            if done.returncode:
                raise ToolError(f"The image {image} cannot be made: {done.stdout[-2000:].strip()}")
    return image


def command(dockerfile: Path, directory: Path, variables: dict[str, str], step: list[str], run_id: str = "") -> tuple[list[str], str]:
    """Return the command that runs a step in a new container, and the name of this container. It sees only the project."""
    name, project = f"lnxdev-{uuid.uuid4().hex[:12]}", _project(dockerfile, directory)
    account = [] if _rootless() else ["--user", f"{os.getuid()}:{os.getgid()}", "--env", "HOME=/tmp"]  # else the files would belong to root
    given = [part for key, value in variables.items() for part in ("--env", f"{key}={value}")]
    return ["docker", "run", "--rm", "--init", "--name", name, "--label", f"{RUN}={run_id}", "--volume", f"{project}:{project}", "--workdir", str(directory),
            *account, *given, image_of(dockerfile), *step], name  # fmt: skip


def record(log: Path, dockerfile: Path, container: str, step: list[str], started: datetime, result: str) -> None:
    """Add a container to the Docker log of the run: when, which image, what it ran, how long, and how it ended. Its output is in the log of the step."""
    seconds = (datetime.now().astimezone() - started).total_seconds()
    with suppress(ToolError, OSError):  # the result of the step is more important
        done = ask("image", "inspect", "--format", "{{.Id}}", image := image_of(dockerfile))
        made = done.stdout.strip().removeprefix("sha256:")[:12] if not done.returncode else "not here"
        with log.open("a", encoding="utf-8") as file:
            file.write(f"{started:%Y-%m-%d %H:%M:%S}  {container}  {image} ({made})  {shlex.join(step)[:500]}  {result}, {seconds:.1f} s\n")


def remove(name: str) -> None:
    """Stop a container whose step was stopped: it does not end with its command."""
    with suppress(ToolError):  # the result of the step is more important
        _docker("rm", "--force", name, seconds=60)


def _project(dockerfile: Path, directory: Path) -> Path:
    """Return the folder of the whole project, because the build can be in a folder of it."""
    if (projects := target_projects_dir()) and directory.is_relative_to(projects) and directory != projects:
        return projects / directory.relative_to(projects).parts[0]
    workspace = dockerfile.parent.parent  # a folder that is no project of target_projects
    return workspace.joinpath(*directory.relative_to(workspace).parts[:2]) if directory.is_relative_to(workspace) else directory


def _rootless() -> bool:
    return "name=rootless" in _docker("info", "--format", "{{.SecurityOptions}}").stdout


def _made_from(image: str) -> str:
    done = _docker("image", "inspect", "--format", f'{{{{index .Config.Labels "{LABEL}"}}}}', image)
    return done.stdout.strip() if not done.returncode else ""


def _docker(*arguments: str, stop: threading.Event | None = None, seconds: float = SECONDS) -> subprocess.CompletedProcess:
    """Run docker. Setting stop ends a long pull or build, so that the project and the board do not stay reserved."""
    try:
        process = subprocess.Popen(["docker", *arguments], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, errors="replace", start_new_session=True)  # fmt: skip
    except FileNotFoundError:
        raise ToolError(MISSING) from None
    deadline = time.monotonic() + seconds
    with process:
        while True:
            try:
                output, _ = process.communicate(timeout=0.2 if stop else seconds)
                return subprocess.CompletedProcess(process.args, process.returncode, output)
            except subprocess.TimeoutExpired:
                stopped = stop and stop.is_set()
                if stopped or time.monotonic() >= deadline:
                    _end(process)
                    raise ToolError(f"Stopped during docker {arguments[0]}." if stopped else f"docker {arguments[0]} took longer than {seconds:g} seconds.") from None


def _end(process: subprocess.Popen) -> None:
    """End docker with its plugins: buildx is a process of its own, and would go on with the build."""
    for number in (signal.SIGTERM, signal.SIGKILL):
        with suppress(ProcessLookupError):
            os.killpg(process.pid, number)
        with suppress(subprocess.TimeoutExpired):
            process.wait(5)
