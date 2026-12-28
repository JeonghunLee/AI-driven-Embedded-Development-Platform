"""Which source is in a build: its commit, the patches in it, and every change that is not committed.

A CI_ID records it before each build: with the run, also if the build fails, and with the build that is kept. The names
of the files and the diff stay on the server: they are in no log, because logs can be published.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import find_ci, load_projects, load_result_dir
from pipeline_runner.bugs import Patch, open_records
from pipeline_runner.builds import FILE, Builds
from sub_mcp.build.build_state import SOURCE, source_name

JSON, DIFF = "source.json", "source.diff"
MOST_BYTES = 1_000_000  # of a diff
MOST_COMMITS = 100
SECONDS = 60
KINDS = {"A": "new", "D": "deleted", "M": "modified", "T": "modified"}
COMMITTED, NOT_COMMITTED, CHANGED_SINCE = "committed", "not committed", "changed since"


@dataclass
class ChangedFile:
    path: str
    kind: str  # "new", "modified", or "deleted"
    added: int | None  # lines; None for a binary file
    removed: int | None


@dataclass
class SourceChanges:
    source: str  # the name of the build, such as 6a48ae7+3f2c; "" if the source is not in Git
    commit: str = ""
    branch: str = ""  # "" without one
    patches: dict[str, str] = field(default_factory=dict)  # PATCH_ID: "committed", "not committed", or "changed since"
    not_committed: list[ChangedFile] = field(default_factory=list)
    diff_cut: bool = False  # only the first part of the diff is kept
    ci_id: str = ""  # of a kept build; "" for the source as it is now
    built: str = ""
    run_id: str = ""
    since: str = ""  # the earlier build or commit that was asked for
    commits: list[str] = field(default_factory=list)  # after it, the newest first
    files: list[ChangedFile] = field(default_factory=list)  # changed by these commits
    diff: str = ""  # of what is not committed, only if it was asked for


class _Git:
    def __init__(self, folder: Path, own: Path | None = None) -> None:
        """own is a folder for the index and new objects, so that nothing is written into the project."""
        self._command = ["git", "-C", str(folder), "-c", "core.quotePath=false"]
        self._environment = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
        if own:
            objects = (folder / self.read("rev-parse", "--git-path", "objects").decode().rstrip("\n")).resolve()
            (own / "objects").mkdir()
            self._environment |= {"GIT_INDEX_FILE": f"{own}/index", "GIT_OBJECT_DIRECTORY": f"{own}/objects", "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(objects)}

    def ok(self, *arguments: str, text: bytes = b"") -> bool:
        return self._run(arguments, text).returncode == 0

    def read(self, *arguments: str) -> bytes:
        process = self._run(arguments, b"")
        process.check_returncode()
        return process.stdout

    def _run(self, arguments: tuple[str, ...], text: bytes) -> subprocess.CompletedProcess:
        return subprocess.run([*self._command, *arguments], input=text, env=self._environment, capture_output=True, timeout=SECONDS)


def _files(git: _Git, *what: str) -> list[ChangedFile]:
    """Return the files of a diff, without looking for renamed ones."""
    options = ("-z", "--no-renames", "--no-ext-diff", *what, "--", *SOURCE)
    names = git.read("diff", "--name-status", *options).decode(errors="replace").split("\0")
    kinds = dict(zip(names[1::2], names[::2]))
    found = []
    for line in git.read("diff", "--numstat", *options).decode(errors="replace").split("\0")[:-1]:
        added, removed, path = line.split("\t", 2)
        found.append(ChangedFile(path, KINDS.get(kinds.get(path, "M")[:1], "modified"), *(int(number) if number.isdigit() else None for number in (added, removed))))
    return found


def _patches(git: _Git, records: list[Patch]) -> dict[str, str]:
    """Return which patches are in the files. The project stays as it is: Git only checks whether the change could be taken back."""
    found = {}
    for patch in records:
        diff = patch.diff.rstrip("\n").encode() + b"\n"
        if git.ok("apply", "--reverse", "--check", "--cached", "-", text=diff) or git.read("ls-files", "--", f"*/files/{patch.patch_id}.patch").strip():
            found[patch.patch_id] = COMMITTED
        elif git.ok("apply", "--reverse", "--check", "-", text=diff) or git.read("ls-files", "--others", "--", f"*/files/{patch.patch_id}.patch").strip():
            found[patch.patch_id] = NOT_COMMITTED
        elif patch.commit and git.ok("merge-base", "--is-ancestor", patch.commit, "HEAD"):
            found[patch.patch_id] = CHANGED_SINCE
    return found


def _records() -> list[tuple[Path, Patch]]:
    """Return each patch with its project. A project that is gone has none."""
    found = []
    with suppress(ToolError):
        records = open_records()
        for patch in records.patches():
            with suppress(ToolError):
                found.append((records.project_of(patch), patch))
    return found


def _top(folder: Path) -> str:
    """Return the root of the repository of a folder, or "" if there is none."""
    return git.read("rev-parse", "--show-toplevel").decode().rstrip("\n") if folder.is_dir() and (git := _Git(folder)).ok("rev-parse") else ""


def read_changes(directory: Path) -> SourceChanges:
    """Return what is in the source of a directory now, with the diff of what is not committed."""
    if not (name := source_name(directory)):
        return SourceChanges("")
    try:
        top = Path(_Git(directory).read("rev-parse", "--show-toplevel").decode().rstrip("\n"))
        with tempfile.TemporaryDirectory(prefix="source-") as folder:
            git = _Git(top, Path(folder))
            git.read("read-tree", "HEAD")
            records = _records()
            same = {project for project, _ in records if _top(project) == str(top)}
            patches = _patches(git, [patch for project, patch in records if project in same])
            git.read("add", "--intent-to-add", "--", *SOURCE)  # new files are in the diff then
            diff = git.read("diff", "--no-ext-diff", "--no-renames", "--submodule=diff", "HEAD", "--", *SOURCE)
            return SourceChanges(
                name, git.read("rev-parse", "HEAD").decode().strip(), git.read("branch", "--show-current").decode().strip(), patches,
                _files(git, "HEAD"), len(diff) > MOST_BYTES, diff=diff[:MOST_BYTES].decode(errors="replace"),
            )  # fmt: skip
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ToolError(f"Git cannot read the source in {directory}: {exc}") from exc


def save(changes: SourceChanges, start: Path) -> None:
    """Write <start>.json, and <start>.diff if something was not committed."""
    data = asdict(changes)
    diff = data.pop("diff")
    start.with_name(f"{start.name}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if diff:
        start.with_name(f"{start.name}.diff").write_text(diff, encoding="utf-8")


def keep(start: Path, build: Path) -> None:
    """Copy the record of a run to the build that it has made."""
    for ending, name in ((".json", JSON), (".diff", DIFF)):
        if (file := start.with_name(f"{start.name}{ending}")).is_file():
            shutil.copyfile(file, build / name)


def _number(files: list[ChangedFile]) -> str:
    return f"{len(files)} file" + ("" if len(files) == 1 else "s")


def in_words(changes: SourceChanges) -> str:
    """Return one line for a log, which can be published: no names of files."""
    if not changes.source:
        return "The source is not in Git, so its changes are not known.\n"
    patches = ", ".join(changes.patches) or "none"
    return f"Source {changes.source}: {_number(changes.not_committed)} not committed, patches: {patches}\n"


def _of_build(ci_id: str, build: str | None) -> SourceChanges:
    if not (results := load_result_dir()):
        raise ToolError("result_dir is not set, so no builds are kept.")
    folder = Builds(results).find(ci_id, build)
    about = json.loads((folder / FILE).read_text(encoding="utf-8"))
    try:
        data = json.loads((folder / JSON).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ToolError(f"{ci_id}@{folder.name} has no record of its source: it was built before the server made them.") from None
    data["not_committed"], data["files"] = ([ChangedFile(**entry) for entry in data[name]] for name in ("not_committed", "files"))
    changes = SourceChanges(**data)
    changes.ci_id, changes.built, changes.run_id = ci_id, about["built"], about["run_id"]
    changes.source = changes.source or folder.name
    if (folder / DIFF).is_file():
        changes.diff = (folder / DIFF).read_text(encoding="utf-8")
    return changes


def source_changes(ci_id: str = "", build: str | None = None, since: str = "", diff: bool = False, project: str = "") -> SourceChanges:
    """Return the changes in a kept build, the newest one without build, or in a project now without ci_id."""
    if ci_id:
        if project:
            raise ToolError("Give ci_id or project: a CI_ID names its own source.")
        directory, changes = find_ci(ci_id).directory, _of_build(ci_id, build)
    else:
        if build:
            raise ToolError("build needs the ci_id that has made it.")
        directory = load_projects().find(project)
        changes = read_changes(directory)
    if since:
        _compare(changes, directory, since)
    if not diff:
        changes.diff = ""
    return changes


def _compare(changes: SourceChanges, directory: Path, since: str) -> None:
    """Add the commits after an earlier build, and the files that they have changed."""
    first = since.partition("+")[0]
    if not re.fullmatch(r"[0-9a-f]{7,40}", first) or not changes.commit:
        raise ToolError(f"Only two builds of a Git commit can be compared, such as 6a48ae7, not {since!r}.")
    git = _Git(directory)
    try:
        if not git.ok("cat-file", "-e", f"{first}^{{commit}}") or not git.ok("cat-file", "-e", f"{changes.commit}^{{commit}}"):
            raise ToolError(f"{first} or {changes.commit[:7]} is not in the repository of {directory} any more.")
        text = git.read("log", "--format=%h %s", f"--max-count={MOST_COMMITS}", f"{first}..{changes.commit}")
        changes.since, changes.commits = since, text.decode(errors="replace").splitlines()
        changes.files = _files(git, first, changes.commit)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ToolError(f"Git cannot compare {first} and {changes.commit[:7]}: {exc}") from exc


def _list(files: list[ChangedFile]) -> list[str]:
    width = max((len(file.path) for file in files), default=0)
    lines = []
    for file in files:
        numbers = ["binary"] if file.added is None else [f"{sign}{number}" for sign, number in (("+", file.added), ("-", file.removed)) if number]
        lines.append(f"    {file.kind:<9} {file.path:<{width}}  {' '.join(numbers)}".rstrip())
    return lines


def as_text(changes: SourceChanges) -> str:
    """Return the changes for a person in a terminal."""
    title = f"{changes.ci_id}@{changes.source}, built {changes.built[:19].replace('T', ' ')}" if changes.ci_id else f"The source now: {changes.source or 'not in Git'}"
    if not changes.commit:
        return f"{title}\n  The source is not in Git, so its changes are not known."
    patches = ", ".join(f"{name} ({state})" for name, state in changes.patches.items())
    lines = [title, f"  Commit         {changes.commit[:7]}" + (f" on {changes.branch}" if changes.branch else ""), f"  Patches        {patches or 'none'}"]
    lines += [f"  Not committed  {_number(changes.not_committed)}" if changes.not_committed else "  Not committed  nothing", *_list(changes.not_committed)]
    if changes.since:
        lines += [f"  Since {changes.since}: {len(changes.commits)} commits", *(f"    {commit}" for commit in changes.commits), f"  Files changed by them: {len(changes.files)}", *_list(changes.files)]
    if changes.diff:
        lines += ["", changes.diff.rstrip()]
        lines += [f"... only the first {MOST_BYTES} bytes are kept"] if changes.diff_cut else []
    return "\n".join(lines)
