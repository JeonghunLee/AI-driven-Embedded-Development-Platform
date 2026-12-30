"""The builds that CI has kept: <results>/<BOARD_ID>/builds/<CI_ID>/<commit>/, with build.json. CD needs nothing else."""

import ctypes
import fcntl
import hashlib
import json
import os
import re
import shutil
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import CiId
from pipeline_runner.result_folders import board_of_build

FOLDER, FILE = "builds", "build.json"
COMMIT = re.compile(r"[0-9a-f]{7,40}")


class Builds:
    def __init__(self, results: Path) -> None:
        self._results = results

    @contextmanager
    def building(self, ci_id: str, stop: threading.Event) -> Iterator[bool]:
        """Only one run at a time builds a CI_ID, because all of them use the same directory. False: stopped while it waited."""
        folder = self._create(ci_id)
        with (folder / ".lock").open("w") as file:
            locked = False
            while not locked and not stop.is_set():
                try:
                    fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                except BlockingIOError:
                    time.sleep(0.2)
            yield locked

    @contextmanager
    def _replacing(self, folder: Path, how: int) -> Iterator[None]:
        """Nobody looks for a build in the moment in which it is replaced."""
        with (folder / ".replace").open("a") as file:
            fcntl.flock(file, how)
            yield

    def keep(self, ci: CiId, source: str | None, job: str, environment: dict | None = None) -> Path:
        """Copy the files of a passed build. Without Git, its name is a checksum of these files."""
        files = self._files(ci)
        checksum = hashlib.sha256()
        for file in files:
            checksum.update(f"{file.relative_to(ci.directory).as_posix()}\n".encode() + file.read_bytes())
        name = source or f"build-{checksum.hexdigest()[:8]}"
        folder = self._create(ci.ci_id)
        with tempfile.TemporaryDirectory(prefix=".new-", dir=folder) as temporary:
            new = Path(temporary) / "new"
            for file in files:
                copy = new / file.relative_to(ci.directory)
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file, copy)
            about = {"ci_id": ci.ci_id, "source": name, "built": datetime.now().astimezone().isoformat(), "run_id": job,
                     "firmware": ci.firmware, "sha256": checksum.hexdigest(), "environment": environment or {}}  # fmt: skip
            (new / FILE).write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")
            with self._replacing(folder, fcntl.LOCK_EX):
                if (folder / name).exists():  # the same commit was built again
                    _exchange(new, folder / name)
                else:
                    os.rename(new, folder / name)
        return folder / name

    def find(self, ci_id: str, source: str | None = None) -> Path:
        """Return the newest passed build, or the one of a commit."""
        # Another board, because the CD_ID was changed, keeps its older builds
        found = []
        for board in self._results.glob(f"*/{FOLDER}/{ci_id}"):
            with self._replacing(board, fcntl.LOCK_SH):
                found += [(built, path.parent) for path in board.glob(f"*/{FILE}") if not path.parent.name.startswith(".") and (built := _built(path))]
        folders = {folder.name: folder for _, folder in sorted(found)}
        known = {folder.name: built for built, folder in sorted(found)}
        if not known:
            raise ToolError(f"{ci_id} has no passed build yet, so nothing was written. Run it first: lnxdev-cli run {ci_id}")
        if source is None:
            return folders[max(known, key=known.get)]
        names = [name for name in known if name == source]
        if not names and COMMIT.fullmatch(source):  # a commit can be written with more or fewer digits
            names = [name for name in known if COMMIT.fullmatch(name) and (name.startswith(source) or source.startswith(name))]
        if len(names) != 1:
            newest = ", ".join(sorted(known, key=known.get, reverse=True)[:5])
            raise ToolError(f"{ci_id} has no passed build of {source}, so nothing was written. The newest builds: {newest}.")
        return folders[names[0]]

    @staticmethod
    def environment(folder: Path) -> dict:
        """Return what a kept build was built with. Older builds do not know it."""
        try:
            return json.loads((folder / FILE).read_text(encoding="utf-8")).get("environment", {})
        except (OSError, ValueError):
            return {}

    def _create(self, ci_id: str) -> Path:
        folder = self._results / board_of_build(ci_id) / FOLDER / ci_id
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ToolError(f"Cannot write to {folder}: {exc.strerror}") from exc
        return folder

    @staticmethod
    def _files(ci: CiId) -> list[Path]:
        found: set[Path] = set()
        for pattern in [*([ci.firmware] if ci.firmware else []), *ci.keep]:
            files = {path for path in ci.directory.glob(pattern) if path.is_file()}
            if not files:
                raise ToolError(f"{ci.ci_id} should keep {pattern}, but the build has not made it.")
            found |= files
        return sorted(found)


def _exchange(first: Path, second: Path) -> None:
    """Swap two directories in one rename, so the published path is always present."""
    renameat2 = ctypes.CDLL(None, use_errno=True).renameat2
    renameat2.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    at_fdcwd, rename_exchange = -100, 2
    if renameat2(at_fdcwd, os.fsencode(first), at_fdcwd, os.fsencode(second), rename_exchange):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), second)


def _built(path: Path) -> datetime | None:
    try:
        return datetime.fromisoformat(json.loads(path.read_text(encoding="utf-8"))["built"])
    except (OSError, ValueError, KeyError, TypeError):
        return None  # deleted meanwhile, or damaged
