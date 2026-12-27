"""The environment of a CI_ID: another compiler builds another firmware, so it is checked before the build and kept with it."""

import os
import re
import shutil
import subprocess

from main_mcp.config import CiId

SECONDS = 60  # idf.py needs some seconds to start


def variables_of(ci: CiId, environment: dict[str, str]) -> dict[str, str]:
    """Return the environment variables for the steps: those of the run, with the own ones and the own tools first."""
    path = os.pathsep.join([*map(str, ci.environment.tools), environment.get("PATH", os.defpath)])
    return environment | ci.environment.variables | {"PATH": path}


def check(ci: CiId, environment: dict[str, str]) -> tuple[str, dict[str, str]]:
    """Return why the build must not start, or "", and the version of each program."""
    versions, wrong = {}, []
    for name, wanted in ci.environment.programs.items():
        versions[name] = found = _version(name, environment)
        if not found:
            wrong.append(f"{name} is missing or does not start")
        elif wanted and not re.search(rf"(?<![\d.]){re.escape(wanted)}(?!\d)", found):
            wrong.append(f"{name} is {found!r}, not {wanted}")
    return f"Wrong environment: {'; '.join(wrong)}." if wrong else "", versions


def describe(ci: CiId, versions: dict[str, str]) -> dict:
    """Return what is kept in build.json."""
    return {"toolchain": ci.environment.toolchain, "programs": versions, "variables": ci.environment.variables}


def as_text(environment: dict) -> str:
    lines = [f"Toolchain: {environment['toolchain']}"] if environment.get("toolchain") else []
    lines += [f"Program: {name}: {version or 'missing'}" for name, version in environment.get("programs", {}).items()]
    lines += [f"Variable: {name}={value}" for name, value in environment.get("variables", {}).items()]
    return "".join(f"{line}\n" for line in lines)


def _version(name: str, environment: dict[str, str]) -> str:
    """Return the first line that has a number, or ""."""
    if not (program := shutil.which(name, path=environment["PATH"])):
        return ""
    try:
        done = subprocess.run([program, "--version"], env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace", timeout=SECONDS)  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return ""
    lines = [" ".join(line.split()) for line in done.stdout.splitlines() if re.search(r"\d", line)]
    return lines[0][:200] if done.returncode == 0 and lines else ""
