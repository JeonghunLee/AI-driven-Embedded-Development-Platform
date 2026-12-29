"""The environment of a CI_ID: another compiler builds another firmware, so it is checked before the build and kept with it."""

import os
import re
import shutil
import subprocess
import threading
from contextlib import suppress
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import CiId
from pipeline_runner import docker_build

SECONDS = 60  # idf.py needs some seconds to start
NO_DOCKER = "Docker does not run, so this build used the programs that are installed on the server"
START = "--- version ---"  # an image can print something of its own before the program


def choose(ci: CiId) -> CiId:
    """Docker first, then what is installed on the server. A mistake in a Dockerfile is not hidden: it still stops the build."""
    if not ci.environment.docker or docker_build.runs():
        return ci
    return replace(ci, environment=replace(ci.environment, docker=None, tools=ci.environment.installed, note=NO_DOCKER))


def variables_of(ci: CiId, environment: dict[str, str]) -> dict[str, str]:
    """Return the environment variables for the steps: those of the run, with the own ones and the own tools first."""
    path = os.pathsep.join([*map(str, ci.environment.tools), environment.get("PATH", os.defpath)])
    return environment | ci.environment.variables | {"PATH": path}


def check(ci: CiId, environment: dict[str, str], stop: threading.Event | None = None, run_id: str = "", log: Path | None = None) -> tuple[str, dict[str, str]]:
    """Return why the build must not start, or "", and the version of each program. log is the Docker log of the run."""
    versions, wrong = {}, []
    if ci.environment.docker:
        try:
            docker_build.prepare(ci.environment.docker, stop)
        except ToolError as exc:
            return str(exc), {}
    for name, wanted in ci.environment.programs.items():
        versions[name] = found = _version(name, ci, environment, run_id, log)
        if not found:
            wrong.append(f"{name} is missing or does not start")
        elif wanted and not re.search(rf"(?<![\d.]){re.escape(wanted)}(?!\d)", found):
            wrong.append(f"{name} is {found!r}, not {wanted}")
    hint = f" {docker_build.MISSING}" if ci.environment.note else ""
    return f"Wrong environment: {'; '.join(wrong)}.{hint}" if wrong else "", versions


def describe(ci: CiId, versions: dict[str, str]) -> dict:
    """Return what is kept in build.json."""
    kept = {"toolchain": ci.environment.toolchain, "programs": versions, "variables": ci.environment.variables}
    if ci.environment.note:
        kept["note"] = ci.environment.note
    if ci.environment.docker:
        with suppress(ToolError):  # then the check has already failed
            kept["image"] = docker_build.image_of(ci.environment.docker)
    return kept


def as_text(environment: dict) -> str:
    lines = [f"Toolchain: {environment['toolchain']}"] if environment.get("toolchain") else []
    lines += [f"Docker image: {environment['image']}"] if environment.get("image") else []
    lines += [f"Note: {environment['note']}"] if environment.get("note") else []
    lines += [f"Program: {name}: {version or 'missing'}" for name, version in environment.get("programs", {}).items()]
    lines += [f"Variable: {name}={value}" for name, value in environment.get("variables", {}).items()]
    return "".join(f"{line}\n" for line in lines)


def find_program(name: str, tools: list[Path]) -> str | None:
    """Return a program of the server, first in these folders."""
    return shutil.which(name, path=os.pathsep.join([*map(str, tools), os.environ.get("PATH", os.defpath)]))


def _version(name: str, ci: CiId, environment: dict[str, str], run_id: str, log: Path | None) -> str:
    """Return the first line that has a number, or ""."""
    command, container = [shutil.which(name, path=environment["PATH"]) or "", "--version"], ""
    if ci.environment.docker:
        command, container = docker_build.command(ci.environment.docker, ci.directory, ci.environment.variables, ["sh", "-c", f'echo {START}; exec "$0" --version', name], run_id)
    if not command[0]:
        return ""
    started, result = datetime.now().astimezone(), "failed"
    try:
        done = subprocess.run(command, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace", timeout=SECONDS)  # fmt: skip
        result = "failed" if done.returncode else "passed"
    except (OSError, subprocess.TimeoutExpired):
        if container:
            docker_build.remove(container)
        return ""
    finally:
        if container and log:
            docker_build.record(log, ci.environment.docker, container, [name, "--version"], started, result)
    lines = [" ".join(line.split()) for line in done.stdout.rpartition(f"{START}\n")[2].splitlines() if re.search(r"\d", line)]
    return lines[0][:200] if done.returncode == 0 and lines else ""
