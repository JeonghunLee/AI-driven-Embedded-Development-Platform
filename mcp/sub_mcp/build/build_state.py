"""Find out whether the source of a pipeline, or a program that builds it, has changed since the last run."""

import hashlib
import os
import subprocess
from pathlib import Path

# The records of the patches are in the project, but they are no source: writing one does not change a build.
SOURCE = [":(top)", ":(top,exclude)patches/PT-*", ":(top,exclude)patches/PATCHES.md"]


def source_state(directory: Path) -> str | None:
    """Return a checksum of the commit, the uncommitted changes, and new files, or None if it is not known.

    Files that Git ignores, such as build results, do not count.
    """

    def git(*arguments: str) -> bytes:
        return subprocess.run(
            ["git", "-C", str(directory), *arguments], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=60
        ).stdout

    try:
        top = Path(git("rev-parse", "--show-toplevel").decode().rstrip("\n"))
        state = hashlib.sha256(git("rev-parse", "HEAD"))
        state.update(git("diff", "HEAD", "--binary", "--no-ext-diff", "--submodule=diff", "--", *SOURCE))
        for name in git("-C", str(top), "ls-files", "--others", "--exclude-standard", "-z", "--", *SOURCE).split(b"\0")[:-1]:
            info = (top / name.decode(errors="surrogateescape")).lstat()
            state.update(name + f" {info.st_size} {info.st_mtime_ns} {info.st_ctime_ns}\n".encode())
    except (OSError, subprocess.SubprocessError):
        return None
    return state.hexdigest()


def source_name(directory: Path) -> str | None:
    """Return the commit, such as 6a48ae7, or 6a48ae7+3f2c if there are uncommitted changes. None: not in Git."""
    command = ["git", "-C", str(directory)]
    try:
        top = subprocess.run([*command, "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
        ignored = subprocess.run([*command, "check-ignore", "-q", str(directory)], capture_output=True, timeout=60).returncode == 0
        commit = subprocess.run([*command, "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
        changes = subprocess.run(["git", "-C", top, "status", "--porcelain", "--untracked-files=all", "--", *SOURCE], capture_output=True, check=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    if ignored:
        return None  # another repository around it says nothing about this source
    if not changes:
        return commit
    state = source_state(directory)
    return f"{commit}+{state[:4]}" if state else None


def programs_state(path: str) -> list[tuple[str, int]]:
    """Return when a program was last added, updated, or removed in each folder of the search path."""
    found = []
    for folder in filter(None, path.split(os.pathsep)):
        try:
            found.append((folder, Path(folder).stat().st_mtime_ns))
        except OSError:
            pass  # a folder that does not exist has no programs
    return found


class SameBuild:
    """Decides for each run of a job whether testing again is enough."""

    def __init__(self, directory: Path, path: str | None = None) -> None:
        self._directory = directory
        self._path = os.environ.get("PATH", os.defpath) if path is None else path
        self._built: tuple | None = None

    def check(self, last_passed: bool) -> bool:
        """Call before each run. After a failure the board may be in a bad state, so it is built and flashed again."""
        source, programs = source_state(self._directory), programs_state(self._path)
        same = source is not None and (source, programs) == self._built and last_passed
        self._built = source, programs
        return same
