"""BUG_ID and PATCH_ID: records in <results>/bugs and <results>/patches, as JSON and as a page for people.

A bug needs a job in which its TEST_ID has failed, and a patch counts only after a job in which this test has passed.
So both are checked with the results, and not only claimed.
"""

import fcntl
import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import TEST_ID

BUG_ID, PATCH_ID = re.compile(r"BUG-[A-Z0-9]+-\d{3}"), re.compile(r"PATCH-[A-Z0-9]+-\d{3}")
JOB_ID = re.compile(r"(\d{8}-\d{6})-[\w.-]+")
REFERENCE = re.compile(r"(?!/|~)[^\s:|`]+:[1-9]\d*(-[1-9]\d*)?")  # src/uart.c:42, or src/uart.c:42-51
COMMIT = re.compile(r"[0-9a-f]{7,40}")
BugState = Literal["open", "closed"]
PatchState = Literal["proposed", "approved", "verified", "rejected"]
NEXT = {"proposed": ("approved", "rejected"), "approved": ("verified", "rejected"), "verified": (), "rejected": ()}


@dataclass
class Bug:
    bug_id: str
    state: BugState
    title: str
    test_ids: list[str]
    mode: str  # of the failed test, "mock" or "hil"; the patch has to pass in the same one
    job_id: str  # the job in which it has failed
    failed: int
    runs: int
    root_cause: str
    references: list[str]  # file and line in the source, such as src/uart.c:42
    commit: str  # of the source with the bug, "" if it is not known
    issue: int | None  # ISSUE_ID
    found_by: str
    found: str
    patches: list[str] = field(default_factory=list)


@dataclass
class Patch:
    patch_id: str
    bug_id: str
    state: PatchState
    summary: str
    diff: str
    proposed_by: str
    history: list[str]  # when each state has started, and why
    approved: str = ""  # time, as at the start of a job_id
    verified_job: str = ""
    commit: str = ""  # of the change


class Records:
    def __init__(self, results: Path | None) -> None:
        if results is None:
            raise ToolError("Bugs and patches need result_dir in the configuration.")
        self._results = results
        self._bugs, self._patches = results / "bugs", results / "patches"

    def report_bug(
        self, title: str, job_id: str, test_ids: list[str], root_cause: str, references: list[str],
        commit: str, issue: int | None, agent: str,
    ) -> Bug:  # fmt: skip
        tests = self._tests(job_id)
        failed = [name for name, test in tests.items() if test["failed"] and TEST_ID.fullmatch(name)]
        if not failed:
            raise ToolError(f"No TEST_ID has failed in {job_id}, so there is no bug to record.")
        chosen = list(dict.fromkeys(test_ids)) or failed
        if wrong := [name for name in chosen if name not in failed]:
            raise ToolError(f"{wrong[0]} has not failed in {job_id}. Failed: {', '.join(failed)}.")
        if len({tests[name]["mode"] for name in chosen}) > 1:
            raise ToolError("Record a bug for tests of the same mode.")
        title, root_cause = _line(title, "title"), _text(root_cause, "root_cause")
        if not references or any(not REFERENCE.fullmatch(entry) or ".." in Path(entry).parts for entry in references):
            raise ToolError("references needs the places in the source, such as src/uart.c:42.")
        if commit and not COMMIT.fullmatch(commit):
            raise ToolError("commit must have 7 to 40 characters, such as 6a48ae7.")
        with self._locked():
            for bug in self.bugs():
                if bug.state == "open" and {*bug.test_ids} & {*chosen} and {*bug.references} & {*references}:
                    raise ToolError(f"This is already {bug.bug_id}: the same test and the same place in the source.")
            worst = max((tests[name] for name in chosen), key=lambda test: test["failed"])
            bug = Bug(
                self._new(self._bugs, "BUG", chosen[0].split("-")[1]), "open", title, chosen, worst["mode"], job_id, worst["failed"],
                worst["failed"] + worst["passed"], root_cause, references, commit, issue, agent, _now(),
            )  # fmt: skip
            self._save(bug)
        return bug

    def propose_patch(self, bug_id: str, summary: str, diff: str, agent: str) -> Patch:
        summary = _line(summary, "summary")
        if not re.search(r"^@@ .*@@", diff, re.MULTILINE) or not re.search(r"^\+\+\+ ", diff, re.MULTILINE):
            raise ToolError("diff must be a unified diff, as git diff prints it.")
        with self._locked():
            bug = self.bug(bug_id)
            if bug.state == "closed":
                raise ToolError(f"{bug_id} is closed. If its test fails again, record a new bug.")
            for name in bug.patches:
                if self.patch(name).state in ("proposed", "approved"):
                    raise ToolError(f"{name} for {bug_id} is not finished yet. Verify or reject it first.")
            patch = Patch(self._new(self._patches, "PATCH", bug_id.split("-")[1]), bug_id, "proposed", summary, diff, agent, [f"{_now()} proposed by {agent}"])
            bug.patches.append(patch.patch_id)
            self._save(patch)
            self._save(bug)
        return patch

    def update_patch(self, patch_id: str, state: PatchState, reason: str, job_id: str, commit: str, agent: str) -> Patch:
        if commit and not COMMIT.fullmatch(commit):
            raise ToolError("commit must have 7 to 40 characters, such as 6a48ae7.")
        with self._locked():
            patch = self.patch(patch_id)
            if state not in NEXT[patch.state]:
                raise ToolError(f"{patch_id} is {patch.state}. Possible now: {' or '.join(NEXT[patch.state]) or 'nothing, propose another patch'}.")
            bug = self.bug(patch.bug_id)
            if state == "rejected" and not reason.strip():
                raise ToolError("Write the reason, so that nobody tries this patch again.")
            if state == "verified":
                self._check(bug, patch, job_id)
                patch.verified_job, bug.state = job_id, "closed"
            if state == "approved":
                patch.approved = f"{datetime.now():%Y%m%d-%H%M%S}"
            patch.state, patch.commit = state, commit or patch.commit
            why = " ".join(reason.split())[:500] or (f"passed in {job_id}" if state == "verified" else "")
            patch.history.append(f"{_now()} {state}, written by {agent}" + (f": {why}" if why else ""))
            self._save(patch)
            self._save(bug)
        return patch

    def _check(self, bug: Bug, patch: Patch, job_id: str) -> None:
        """The tests that have shown the bug must pass, in the same mode, and at least as often as they ran before."""
        tests = self._tests(job_id)
        if JOB_ID.fullmatch(job_id)[1] < patch.approved:
            raise ToolError(f"{job_id} ran before the patch was approved. Test the changed source.")
        for name in bug.test_ids:
            test = tests.get(name)
            if not test or test["mode"] != bug.mode:
                raise ToolError(f"{job_id} has not run {name} in the mode {bug.mode}, in which {bug.bug_id} was found.")
            if test["failed"]:
                raise ToolError(f"{name} has failed in {test['failed']} runs of {job_id}, so {bug.bug_id} is not fixed. Reject the patch and propose another one.")
            if test["passed"] < bug.runs:
                raise ToolError(f"{name} has passed only {test['passed']} times in {job_id}. {bug.bug_id} was found in {bug.runs} runs, so repeat it as often.")

    def bugs(self) -> list[Bug]:
        return [Bug(**data) for data in _read_all(self._bugs, BUG_ID, "bug.json")]

    def bug(self, bug_id: str) -> Bug:
        return Bug(**self._read(self._bugs, BUG_ID, bug_id, "bug.json"))

    def patch(self, patch_id: str) -> Patch:
        return Patch(**self._read(self._patches, PATCH_ID, patch_id, "patch.json"))

    def known(self, tests: dict[str, dict]) -> list[Bug]:
        """Return the open bugs of the tests that have failed."""
        failed = {name for name, test in tests.items() if test["failed"]}
        return [bug for bug in self.bugs() if bug.state == "open" and failed & {*bug.test_ids}]

    @staticmethod
    def _read(folder: Path, pattern: re.Pattern, name: str, file: str) -> dict:
        if not pattern.fullmatch(name):
            raise ToolError(f"{name!r} must look like {'BUG' if pattern is BUG_ID else 'PATCH'}-UART-001.")
        try:
            return json.loads((folder / name / file).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ToolError(f"There is no {name}.") from exc

    def _tests(self, job_id: str) -> dict[str, dict]:
        if not JOB_ID.fullmatch(job_id):
            raise ToolError(f"{job_id!r} is not the job_id of a result, such as 20260115-100000-board-test.")
        try:
            return json.loads((self._results / job_id / "report.json").read_text(encoding="utf-8"))["tests"]
        except (OSError, ValueError, KeyError) as exc:
            raise ToolError(f"There is no result {job_id}.") from exc

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Agents share the records. Only one of them writes at a time."""
        try:
            for folder in (self._bugs, self._patches):
                folder.mkdir(parents=True, exist_ok=True)
            with (self._bugs / ".lock").open("w") as file:
                fcntl.flock(file, fcntl.LOCK_EX)
                yield
        except OSError as exc:
            raise ToolError(f"Cannot write to {self._results}: {exc.strerror}") from exc

    @staticmethod
    def _new(folder: Path, kind: str, group: str) -> str:
        numbers = [int(path.name[-3:]) for path in folder.glob(f"{kind}-{group}-[0-9][0-9][0-9]")]
        if (number := max(numbers, default=0) + 1) > 999:
            raise ToolError(f"{kind}-{group} has no free number.")
        return f"{kind}-{group}-{number:03}"

    def _save(self, record: Bug | Patch) -> None:
        folder, name = (self._bugs / record.bug_id, "bug") if isinstance(record, Bug) else (self._patches / record.patch_id, "patch")
        folder.mkdir(exist_ok=True)
        if isinstance(record, Patch):
            _replace(folder / "patch.diff", record.diff.rstrip("\n") + "\n")
        _replace(folder / f"{name}.md", bug_page(record) if isinstance(record, Bug) else patch_page(record))
        _replace(folder / f"{name}.json", json.dumps(asdict(record), indent=2) + "\n")


def bug_page(bug: Bug) -> str:
    rows = [
        ("State", f"**{bug.state}**"), ("TEST_ID", ", ".join(bug.test_ids)), ("Fixture Mode", bug.mode),
        ("Failed", f"{bug.failed} of {bug.runs} runs, in {bug.job_id}"), ("ISSUE_ID", f"#{bug.issue}" if bug.issue else ""),
        ("Commit with the bug", bug.commit), ("PATCH_ID", ", ".join(bug.patches)), ("Found", f"{bug.found}, by {bug.found_by}"),
    ]  # fmt: skip
    places = "".join(f"- `{place}`\n" for place in bug.references)
    return f"# {bug.bug_id}: {bug.title}\n\n{_table(rows)}\n## Source Code References\n\n{places}\n## Root Cause Analysis\n\n{bug.root_cause}\n"


def patch_page(patch: Patch) -> str:
    rows = [("State", f"**{patch.state}**"), ("BUG_ID", patch.bug_id), ("Commit", patch.commit), ("Verified in", patch.verified_job)]
    history = "".join(f"- {line}\n" for line in patch.history)
    fence = "`" * max(3, *(len(run) + 1 for run in re.findall(r"`+", patch.diff) or [""]))
    return f"# {patch.patch_id}: {patch.summary}\n\n{_table(rows)}\n## Recommended Fix\n\n{fence}diff\n{patch.diff.rstrip()}\n{fence}\n\n## History\n\n{history}"


def _table(rows: list[tuple[str, str]]) -> str:
    return "| Item | Value |\n|---|---|\n" + "".join(f"| {name} | {value} |\n" for name, value in rows if value)


def _read_all(folder: Path, pattern: re.Pattern, file: str) -> list[dict]:
    found = []
    for path in sorted(folder.glob(f"*/{file}")):
        if pattern.fullmatch(path.parent.name):
            try:
                found.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass  # damaged; the others still count
    return found


def _line(text: str, name: str) -> str:
    text = " ".join(text.split()).replace("|", "/")
    if not 1 <= len(text) <= 200:
        raise ToolError(f"{name} needs one line of up to 200 characters.")
    return text


def _text(text: str, name: str) -> str:
    if not text.strip():
        raise ToolError(f"{name} is missing. A bug is recorded after its analysis.")
    return text.strip()


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _replace(path: Path, text: str) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)
