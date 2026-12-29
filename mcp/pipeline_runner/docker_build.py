"""Run the steps of a CI_ID in a container. Its Dockerfile is in target_dockers/<name>; the boards stay with the server."""

import hashlib
import os
import re
import subprocess
import uuid
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

LABEL = "lnxdev.dockerfile"  # the checksum of the Dockerfile that an image was made from
IMAGE = re.compile(r"^# *image: *([a-z0-9][\w./-]*:[\w.-]+) *$", re.MULTILINE)
SECONDS = 3600  # an image can have several gigabytes
MISSING = "Docker is missing, or does not run for this account. Install it: lnxdev-cli install docker"


def image_of(folder: Path) -> str:
    """Return the name of the image, which the first line of the Dockerfile has."""
    try:
        found = IMAGE.search((folder / "Dockerfile").read_text(encoding="utf-8"))
    except OSError:
        raise ToolError(f"There is no {folder / 'Dockerfile'}.") from None
    if not found:
        raise ToolError(f"{folder / 'Dockerfile'} needs a line such as: # image: <account>/lnxdev-{folder.name}:1.0")
    return found[1]


def prepare(folder: Path) -> str:
    """Return the image that was made from exactly this Dockerfile: the one here, the one of Docker Hub, or else a new one."""
    image = image_of(folder)
    wanted = hashlib.sha256((folder / "Dockerfile").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if _docker("version", "--format", "{{.Server.Version}}").returncode:
        raise ToolError(MISSING)
    if _made_from(image) == wanted:
        return image
    _docker("pull", "--quiet", image)  # it may not be there yet
    if _made_from(image) != wanted:
        done = _docker("build", "--label", f"{LABEL}={wanted}", "--tag", image, str(folder))
        if done.returncode:
            raise ToolError(f"The image {image} cannot be made: {done.stdout[-2000:].strip()}")
    return image


def command(folder: Path, directory: Path, variables: dict[str, str], step: list[str]) -> tuple[list[str], str]:
    """Return the command that runs a step in a new container, and the name of this container. It sees only the project."""
    name, project = f"lnxdev-{uuid.uuid4().hex[:12]}", _project(folder, directory)
    account = [] if _rootless() else ["--user", f"{os.getuid()}:{os.getgid()}", "--env", "HOME=/tmp"]  # else the files would belong to root
    given = [part for key, value in variables.items() for part in ("--env", f"{key}={value}")]
    return ["docker", "run", "--rm", "--init", "--name", name, "--volume", f"{project}:{project}", "--workdir", str(directory),
            *account, *given, image_of(folder), *step], name  # fmt: skip


def remove(name: str) -> None:
    """Stop a container whose step was stopped: it does not end with its command."""
    _docker("rm", "--force", name)


def _project(folder: Path, directory: Path) -> Path:
    """Return the folder of the whole project, because the build can be in a folder of it."""
    projects = folder.parent.with_name("target_projects")
    return projects / directory.relative_to(projects).parts[0] if directory != projects and directory.is_relative_to(projects) else directory


def _rootless() -> bool:
    return "name=rootless" in _docker("info", "--format", "{{.SecurityOptions}}").stdout


def _made_from(image: str) -> str:
    done = _docker("image", "inspect", "--format", f'{{{{index .Config.Labels "{LABEL}"}}}}', image)
    return done.stdout.strip() if not done.returncode else ""


def _docker(*arguments: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["docker", *arguments], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace", timeout=SECONDS)  # fmt: skip
    except FileNotFoundError:
        raise ToolError(MISSING) from None
    except subprocess.TimeoutExpired:
        raise ToolError(f"docker {arguments[0]} took longer than {SECONDS} seconds.") from None
