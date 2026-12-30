"""BUG_ID and PATCH_ID: records in <results>/<BOARD_ID>/bugs and patches as JSON, which all branches of the project share.

The page of a bug is next to its record. The pages of the patches of all projects are in target_projects/patch, one folder for each project.

A bug needs a job in which its CT_ID or DV_ID has failed, and a patch counts only after a job in which this test has passed.
So both are checked with the results, and not only claimed.
"""

import fcntl
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from mcp.server.mcpserver.exceptions import ToolError

from pipeline_runner.result_folders import board_of_result, find, find_job, run_reports

from main_mcp.config import TEST_ID, Projects, find_ci, id_name, load_projects, load_result_dir, new_names, tests_folder
from pipeline_runner.results import redact
from pipeline_runner.test_results import _values
from sub_mcp.boards.known_tests import read_tests

BUG_ID, PATCH_ID = re.compile(r"BG-[A-Z0-9]+-\d{3}"), re.compile(r"PT-[A-Z0-9]+-\d{3}")
RUN_ID = re.compile(r"(\d{8}-\d{6})-[\w.-]+")
REFERENCE = re.compile(r"(?!/|~)[^\s:|`]+:[1-9]\d*(-[1-9]\d*)?")  # src/uart.c:42, or src/uart.c:42-51
COMMIT = re.compile(r"[0-9a-f]{7,40}")
GITHUB = re.compile(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([\w-]+/[\w.-]+?)(?:\.git)?/?")
BugState = Literal["open", "closed"]
PatchState = Literal["proposed", "approved", "verified", "rejected"]
AUTOMATIC = "automatically: the settings of the server have auto, nobody was asked"
NEXT = {"proposed": ("approved", "rejected"), "approved": ("verified", "rejected"), "verified": (), "rejected": ()}


@dataclass
class Bug:
    bug_id: str
    state: BugState
    title: str
    test_ids: list[str]
    mode: str  # of the failed test, "mock" or "hil"; the patch has to pass in the same one
    run_id: str  # the job in which it has failed
    failed: int
    runs: int
    root_cause: str
    references: list[str]  # file and line in the source, such as src/uart.c:42
    commit: str  # of the source with the bug, "" if it is not known
    issue: int | None  # ISSUE_ID
    found_by: str
    found: str
    patches: list[str] = field(default_factory=list)
    runs_of: dict[str, int] = field(default_factory=dict)  # how often each test ran in this job; empty in older records
    project: str = ""  # folder in target_projects; "" in older records: the default one


@dataclass
class Patch:
    patch_id: str
    bug_id: str
    state: PatchState
    summary: str
    diff: str
    proposed_by: str
    history: list[str]  # when each state has started, and why
    approved: str = ""  # time, as at the start of a run_id
    approved_in: str = ""  # "issue", "terminal", or "auto"; empty in older records
    asked: str = ""  # when the owner was asked in the GitHub issue
    shown_in: int | None = None  # the issue that the server has opened for it, because its bug has none
    told: str = ""  # the state that this issue shows
    followed: str = ""  # when the server has applied and tested it by itself, without success; empty: not yet, or verified
    verified_run: str = ""
    merged_into: str = ""  # the branch, after the merge
    merge_commit: str = ""  # empty: it was in the branch already
    merged_in: str = ""  # where the user has said yes: "issue" or "terminal"
    merge_asked: str = ""  # when the owner was asked in the GitHub issue about the merge
    jobs: dict[str, str] = field(default_factory=dict)  # each RUN_ID in which the server has built or tested it, and why: "tested", or "merged"
    commit: str = ""  # of the change
    tested: str = ""  # the build that has passed, such as CI-HELLO-001@6a48ae7
    # A copy of what the bug says, because the project is also read where result/ does not exist
    bug: str = ""  # its title
    mode: str = ""
    tests: list[dict[str, str]] = field(default_factory=list)  # test_id, description, before, after
    root_cause: str = ""
    references: list[str] = field(default_factory=list)
    issue: int | None = None
    failed_run: str = ""
    project: str = ""


class Records:
    def __init__(self, results: Path | None, projects: Projects | None = None) -> None:
        """Without a project, the page of a patch is next to its record."""
        if results is None:
            raise ToolError("Bugs and patches need result_dir in the configuration.")
        self._results = results
        self._projects = projects or Projects(None, None)
        self._pages = self._projects.patches

    def source_of(self, patch: Patch) -> tuple[str, str]:
        """Return the commit with the bug, and its branch."""
        return source_of_run(self._results, patch.failed_run)

    def report_bug(
        self, title: str, run_id: str, test_ids: list[str], root_cause: str, references: list[str],
        commit: str, issue: int | None, agent: str, project: str = "",
    ) -> Bug:  # fmt: skip
        tests = self.failed_tests(run_id)
        failed = list(tests)
        if not failed:
            raise ToolError(f"No CT_ID or DV_ID has failed in {run_id}, so there is no bug to record.")
        chosen = list(dict.fromkeys(test_ids)) or failed
        if wrong := [name for name in chosen if name not in failed]:
            raise ToolError(f"{wrong[0]} has not failed in {run_id}. Failed: {', '.join(failed)}.")
        if len({tests[name]["mode"] for name in chosen}) > 1:
            raise ToolError("Record a bug for tests of the same mode.")
        title, root_cause = _line(title, "title"), _text(root_cause, "root_cause")
        if not references or any(not REFERENCE.fullmatch(entry) or ".." in Path(entry).parts for entry in references):
            raise ToolError("references needs the places in the source, such as src/uart.c:42.")
        if commit and not COMMIT.fullmatch(commit):
            raise ToolError("commit must have 7 to 40 characters, such as 6a48ae7.")
        several = self._projects.folder is not None
        project = self._projects.find(project or self._project_of_job(run_id)).name if several else ""
        with self._locked():
            for bug in self.bugs():
                if bug.state == "open" and (not several or self._name(bug) == project) and {*bug.test_ids} & {*chosen} and {*bug.references} & {*references}:
                    raise ToolError(f"This is already {bug.bug_id}: the same test and the same place in the source.")
            worst = max((tests[name] for name in chosen), key=lambda test: test["failed"])
            bug = Bug(
                self._new("BG", chosen[0].split("-")[1]), "open", title, chosen, worst["mode"], run_id, worst["failed"],
                worst["failed"] + worst["passed"], root_cause, references, commit, issue, agent, _now(),
                runs_of={name: tests[name]["failed"] + tests[name]["passed"] for name in chosen}, project=project,
            )  # fmt: skip
            self._save(bug)
        return bug

    def propose_patch(self, bug_id: str, summary: str, diff: str, agent: str, automatic: bool = False) -> Patch:
        """With automatic, the settings of the server approve the patch at once."""
        summary = _line(summary, "summary")
        if not re.search(r"^diff --git ", diff, re.MULTILINE) and not (
            re.search(r"^@@ .*@@", diff, re.MULTILINE) and re.search(r"^\+\+\+ ", diff, re.MULTILINE)
        ):
            raise ToolError("diff must be a unified diff, as git diff prints it.")
        _check_diff(diff)
        with self._locked():
            bug = self.bug(bug_id)
            if self._pages and not (folder := self.project_of(bug)).is_dir():
                raise ToolError(f"There is no project {folder}. Set project in [folders] of server.toml.")
            if bug.state == "closed":
                raise ToolError(f"{bug_id} is closed. If its test fails again, record a new bug.")
            for patch in self.patches():
                if patch.bug_id == bug_id and patch.state in ("proposed", "approved"):
                    raise ToolError(f"{patch.patch_id} for {bug_id} is not finished yet. Verify or reject it first.")
            patch = Patch(
                self._new("PT", bug_id.split("-")[1]), bug_id, "proposed", summary, diff, agent,
                [f"{_now()} proposed by {agent}"], bug=bug.title, mode=bug.mode, tests=self._contents(bug),
                root_cause=bug.root_cause, references=bug.references, issue=bug.issue, failed_run=bug.run_id, project=bug.project,
            )  # fmt: skip
            if automatic:
                patch.state, patch.approved, patch.approved_in = "approved", f"{datetime.now():%Y%m%d-%H%M%S}", "auto"
                patch.history.append(f"{_now()} approved, {AUTOMATIC}")
            bug.patches.append(patch.patch_id)
            self._save(patch)
            self._save(bug)
        return patch

    def update_patch(self, patch_id: str, state: PatchState, reason: str, run_id: str, commit: str, agent: str, place: str = "", flashed: str = "") -> Patch:
        """place is where a patch was approved, and flashed the job in which the server has flashed the board for this test, without releasing it."""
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
                self._check(bug, patch, run_id)
                patch.tested = self._check_build(bug, patch, run_id, commit, flashed)
                patch.verified_run, bug.state = run_id, "closed"
                results = self._tests(run_id)
                for test in patch.tests:
                    test["after"] = _result(results[test["test_id"]])
            if state == "approved":
                patch.approved, patch.approved_in = f"{datetime.now():%Y%m%d-%H%M%S}", place
            patch.state, patch.commit = state, commit or patch.commit
            why = " ".join(reason.split())[:500] or (f"passed in {run_id} with {patch.tested or 'a source that the job does not name'}" if state == "verified" else "")
            patch.history.append(f"{_now()} {state}, written by {agent}" + (f": {why}" if why else ""))
            self._save(patch)
            self._save(bug)
        return patch

    def asked(self, patch_ids: list[str], when: str) -> None:
        """Keep when the owner was asked on GitHub about these patches."""
        with self._locked():
            for name in patch_ids:
                patch = self.patch(name)
                patch.asked = when
                patch.history.append(f"{_now()} asked in GitHub issue #{patch.issue or patch.shown_in}")
                self._save(patch)

    def shown_in(self, patch_id: str, number: int) -> None:
        """Keep the issue that the server has opened for a patch."""
        with self._locked():
            patch = self.patch(patch_id)
            patch.shown_in = number
            self._save(patch)

    def told(self, states: dict[str, str]) -> None:
        """Keep what GitHub shows about these patches."""
        with self._locked():
            for name, state in states.items():
                patch = self.patch(name)
                patch.told = state
                self._save(patch)

    def applied(self, patch_id: str, text: str, commit: str) -> None:
        """Keep where the patch was applied."""
        with self._locked():
            patch = self.patch(patch_id)
            patch.commit = commit or patch.commit
            patch.history.append(f"{_now()} {text}")
            self._save(patch)

    def followed(self, patch_id: str, text: str) -> None:
        """Keep why the server could not verify an approved patch by itself. It does not try again without a new request."""
        with self._locked():
            patch = self.patch(patch_id)
            patch.followed = _now()
            patch.history.append(f"{_now()} {text}")
            self._save(patch)

    def merged(self, patch_id: str, branch: str, commit: str, by: str, place: str) -> None:
        """Keep into which branch a verified patch was merged."""
        with self._locked():
            patch = self.patch(patch_id)
            patch.merged_into, patch.merge_commit, patch.merged_in = branch, commit, place
            patch.history.append(f"{_now()} merged into {branch}{f', commit {commit}' if commit else ', it was there already'}, by {by}")
            self._save(patch)

    def taken_back(self, patch_id: str) -> None:
        """Forget a merge that the user has undone with Git. The patch is verified, and can be merged again."""
        with self._locked():
            patch = self.patch(patch_id)
            patch.history.append(f"{_now()} not in {patch.merged_into} any more: the merge was taken back")
            patch.merged_into = patch.merge_commit = patch.merged_in = ""
            patch.jobs = {run_id: "merge tested" if why == "merged" else why for run_id, why in patch.jobs.items()}
            self._save(patch)

    def not_merged(self, patch_id: str, why: str) -> None:
        """Keep why a merge has not worked. The patch stays verified."""
        with self._locked():
            patch = self.patch(patch_id)
            patch.history.append(f"{_now()} not merged: {why}")
            self._save(patch)

    def tested(self, patch_id: str, run_ids: list[str], why: str) -> None:
        """Keep the jobs of a patch, so that the results of CI, CD, and CT can name it."""
        with self._locked():
            patch = self.patch(patch_id)
            patch.jobs |= dict.fromkeys(run_ids, why)
            self._save(patch)

    def merge_asked(self, patch_id: str, when: str) -> None:
        """Keep when the owner was asked on GitHub about the merge: only a later label counts."""
        with self._locked():
            patch = self.patch(patch_id)
            patch.merge_asked = when
            self._save(patch)

    def _contents(self, bug: Bug) -> list[dict[str, str]]:
        """Return what each test of a bug checks, and how it has failed."""
        try:
            known = {test["test_id"]: str(test["description"]) for test in read_tests(tests_folder())}
        except (ToolError, OSError, ValueError, KeyError, SyntaxError):
            known = {}
        try:
            results = self._tests(bug.run_id)
        except ToolError:
            results = {}  # somebody has deleted the old job
        return [
            {
                "test_id": name,
                "description": known.get(name, ""),
                "before": _result(results[name]) if name in results else f"failed in {bug.failed} of {bug.runs} runs",
                "after": "",
            }
            for name in bug.test_ids
        ]

    def patches(self) -> list[Patch]:
        return [Patch(**data) for data in _read_all(self._results, PATCH_ID, "patches", "patch.json")]

    def _check(self, bug: Bug, patch: Patch, run_id: str) -> None:
        """The tests that have shown the bug must pass, in the same mode, and at least as often as they ran before."""
        tests = self._tests(run_id)
        if RUN_ID.fullmatch(run_id)[1] <= patch.approved:  # both in whole seconds, so the same second proves nothing
            raise ToolError(f"{run_id} did not start after the patch was approved. Test the changed source.")
        for name in bug.test_ids:
            test = tests.get(name)
            if not test or test["mode"] != bug.mode:
                raise ToolError(f"{run_id} has not run {name} in the mode {bug.mode}, in which {bug.bug_id} was found.")
            if test["failed"]:
                raise ToolError(f"{name} has failed in {test['failed']} runs of {run_id}, so {bug.bug_id} is not fixed. Reject the patch and propose another one.")
            if test["passed"] < (runs := bug.runs_of.get(name, bug.runs)):
                raise ToolError(f"{name} has passed only {test['passed']} times in {run_id}. {bug.bug_id} was found in {runs} runs, so repeat it as often.")

    def _builds(self, run_id: str) -> set[str]:
        """Return which builds the runs of a job have used, such as CI-HELLO-001@6a48ae7."""
        found = set()
        with suppress(ToolError):
            for path in run_reports(find_job(self._results, run_id)):
                with suppress(OSError, ValueError, AttributeError):
                    for name, build in json.loads(path.read_text(encoding="utf-8")).get("builds", {}).items():
                        found.add(build if "@" in build else f"{name}@{build}")
        return found

    def _check_build(self, bug: Bug, patch: Patch, run_id: str, commit: str, flashed: str = "") -> str:
        """The tested build must not be the one with the bug, and if its commit is known, the patch must be in it."""
        builds = self._builds(run_id) or (self._builds(flashed) if flashed else set())
        if not builds:
            if bug.mode == "hil":
                raise ToolError(f"{run_id} does not tell which build was on the board. Run the CI_ID, the CD_ID, and the test in one pipeline.")
            return ""
        old = self._builds(bug.run_id)
        for build in sorted(builds):
            ci_id, _, source = build.partition("@")
            if len([other for other in builds if other.startswith(f"{ci_id}@")]) > 1:
                raise ToolError(f"The runs of {run_id} have used several builds of {ci_id}. Test one build as often as needed.")
            if build in old or bug.commit and _same(source, bug.commit):
                raise ToolError(f"{run_id} has tested {build}, which is the build with {bug.bug_id}. Build the changed source first.")
            if commit and COMMIT.fullmatch(source) and not _same(source, commit):
                raise ToolError(f"{run_id} has tested {build}, not the commit {commit}.")
            try:
                patched = not COMMIT.fullmatch(source) or not self._pages or _contains(self.project_of(patch), source, patch)
            except subprocess.TimeoutExpired as exc:
                raise ToolError(f"Git did not answer in {exc.timeout:g} s, so it is not known whether {source} has {patch.patch_id}. Try again.") from exc
            if not patched:
                raise ToolError(f"{patch.patch_id} is not in the commit {source} that {run_id} has tested. If the change became another one, propose it.")
        return ", ".join(sorted(builds))

    def bugs(self) -> list[Bug]:
        return [Bug(**data) for data in _read_all(self._results, BUG_ID, "bugs", "bug.json")]

    def bug(self, bug_id: str) -> Bug:
        return Bug(**self._read(BUG_ID, bug_id, "bugs", "bug.json"))

    def patch(self, patch_id: str) -> Patch:
        return Patch(**self._read(PATCH_ID, patch_id, "patches", "patch.json"))

    def known(self, tests: dict[str, dict]) -> list[Bug]:
        """Return the open bugs of the tests that have failed."""
        failed = {name for name, test in tests.items() if test["failed"]}
        return [bug for bug in self.bugs() if bug.state == "open" and failed & {*bug.test_ids}]

    def _read(self, pattern: re.Pattern, name: str, folder: str, file: str) -> dict:
        if not pattern.fullmatch(name):
            raise ToolError(f"{name!r} must look like {'BG' if pattern is BUG_ID else 'PT'}-UART-001.")
        try:
            [path] = find(self._results, f"{folder}/{name}/{file}")
            return new_names(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            raise ToolError(f"There is no {name}.") from exc

    def _tests(self, run_id: str) -> dict[str, dict]:
        if not RUN_ID.fullmatch(run_id):
            raise ToolError(f"{run_id!r} is not the RUN_ID of a result, such as 20260115-100000-CT-UART-001.")
        try:
            return json.loads((find_job(self._results, run_id) / "report.json").read_text(encoding="utf-8"))["tests"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ToolError(f"There is no result {run_id}.") from exc

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Agents share the records. Only one of them writes at a time."""
        try:
            with (self._results / ".records.lock").open("w") as file:
                fcntl.flock(file, fcntl.LOCK_EX)
                yield
        except OSError as exc:
            raise ToolError(f"Cannot write to {self._results}: {exc.strerror}") from exc

    def _new(self, kind: str, group: str) -> str:
        """The numbers count for all boards, because the patches of all of them have one list."""
        name = f"{kind}-{group}-[0-9][0-9][0-9]"
        found = [*find(self._results, f"{'bugs' if kind == 'BG' else 'patches'}/{name}"), *(self._pages.glob(f"**/{name}.md") if self._pages else ())]
        numbers = [int(path.stem[-3:]) for path in found]
        if (number := max(numbers, default=0) + 1) > 999:
            raise ToolError(f"{kind}-{group} has no free number.")
        return f"{kind}-{group}-{number:03}"

    def _save(self, record: Bug | Patch) -> None:
        board = self._results / board_of_result(self._results, record.run_id if isinstance(record, Bug) else record.failed_run)
        folder, name = (board / "bugs" / record.bug_id, "bug") if isinstance(record, Bug) else (board / "patches" / record.patch_id, "patch")
        if known := next(iter(find(self._results, f"{folder.parent.name}/{folder.name}/{name}.json")), None):
            folder = known.parent  # its job can be deleted meanwhile
        folder.mkdir(parents=True, exist_ok=True)
        _replace(folder / f"{name}.json", json.dumps(asdict(record), indent=2) + "\n")
        if isinstance(record, Bug):
            _replace(folder / "bug.md", bug_page(record))
            return
        if not self._pages:
            _replace(folder / "patch.md", patch_page(record))
            return
        patches = self.patches()
        for patch in patches:
            page = self._pages / (self._name(patch) if self._projects.folder else "") / f"{patch.patch_id}.md"
            if patch.patch_id == record.patch_id or not page.exists():  # another branch may not have it
                page.parent.mkdir(parents=True, exist_ok=True)
                _replace(page.with_suffix(".diff"), patch.diff.rstrip("\n") + "\n")
                _replace(page, patch_page(patch))
        _replace(self._pages / "PATCHES.md", patch_list(patches, self._name if self._projects.folder else None))

    def project_of(self, record: Bug | Patch) -> Path:
        """Return the folder of the project that a bug or patch is about."""
        return self._projects.find(record.project)

    def _name(self, record: Bug | Patch) -> str:
        """Return the name of its project, also if the folder is gone."""
        return record.project or (self._projects.default.name if self._projects.default else "")

    def failed_tests(self, run_id: str) -> dict[str, dict]:
        """Return the CT_IDs and DV_IDs that failed in this job."""
        return {name: test for name, test in self._tests(run_id).items() if TEST_ID.fullmatch(name) and test["failed"]}

    def project_of_run(self, run_id: str) -> Path:
        """Return the project that the job used, or the default one."""
        return self._projects.find(self._project_of_job(run_id) if self._projects.folder else "")

    def _project_of_job(self, run_id: str) -> str:
        """Return the project that a job has built or used, or "" for the default one."""
        folders = []
        with suppress(ToolError, OSError, ValueError, KeyError, TypeError):
            folders.append(Path(json.loads((find_job(self._results, run_id) / "report.json").read_text(encoding="utf-8"))["directory"]))
        for build in sorted(self._builds(run_id)):
            with suppress(ToolError):
                folders.append(find_ci(build.partition("@")[0]).directory)
        return next(filter(None, map(self._projects.name_of, folders)), "")


def open_records() -> Records:
    """Return the records of this server."""
    return Records(load_result_dir(), load_projects())


def bug_page(bug: Bug) -> str:
    rows = [
        ("State", f"**{bug.state}**"), (id_name(bug.test_ids), ", ".join(bug.test_ids)), ("Fixture Mode", bug.mode),
        ("Failed", f"{bug.failed} of {bug.runs} runs, in {bug.run_id}"), ("GitHub Issue", f"#{bug.issue}" if bug.issue else ""),
        ("Project", bug.project), ("Commit with the bug", bug.commit), ("PATCH_ID", ", ".join(bug.patches)), ("Found", f"{bug.found}, by {bug.found_by}"),
    ]  # fmt: skip
    places = "".join(f"- `{place}`\n" for place in bug.references)
    return f"# {bug.bug_id}: {bug.title}\n\n{_table(rows)}\n## Source Code References\n\n{places}\n## Root Cause Analysis\n\n{bug.root_cause}\n"


def patch_page(patch: Patch) -> str:
    rows = [
        ("PATCH_ID", patch.patch_id), ("State", f"**{patch.state}**"), ("BUG_ID", f"{patch.bug_id}: {patch.bug}" if patch.bug else patch.bug_id),
        ("Project", patch.project), ("GitHub Issue", f"#{patch.issue}" if patch.issue else ""), (id_name(test["test_id"] for test in patch.tests), ", ".join(test["test_id"] for test in patch.tests)),
        ("Fixture Mode", patch.mode), ("Analysis", _cell(patch.root_cause)), ("Source", ", ".join(f"`{place}`" for place in patch.references)),
        ("Fix", patch.summary), ("Commit", patch.commit), ("Failed in", patch.failed_run), ("Verified in", patch.verified_run), ("Tested build", patch.tested),
    ]  # fmt: skip
    tests = f"| {id_name(test['test_id'] for test in patch.tests)} | What it tests | Before the patch | After the patch |\n|---|---|---|---|\n" + "".join(
        f"| {test['test_id']} | {_cell(test['description']) or '-'} | {test['before']} | {test['after'] or 'Not verified yet'} |\n" for test in patch.tests
    )
    history = "".join(f"- {line}\n" for line in patch.history)
    fence = "`" * max(3, *(len(run) + 1 for run in re.findall(r"`+", patch.diff) or [""]))
    return f"# {patch.patch_id}: {patch.summary}\n\n{_table(rows)}\n## Tests\n\n{tests}\n## Recommended Fix\n\n{fence}diff\n{patch.diff.rstrip()}\n{fence}\n\n## History\n\n{history}"


def patch_list(patches: list[Patch], project: Callable[[Patch], str] | None = None) -> str:
    """Return one table with all patches, the newest first. project tells the name of the project, if there can be several."""
    column = (lambda patch: f"| {project(patch)} ") if project else lambda patch: ""  # noqa: E731
    folder = (lambda patch: f"{project(patch)}/") if project else lambda patch: ""  # noqa: E731
    rows = "".join(
        f"{column(patch)}| [{patch.patch_id}]({folder(patch)}{patch.patch_id}.md) | **{patch.state}** | {patch.bug_id}: {patch.bug} "
        f"| {'<br/>'.join(test['test_id'] + ': ' + (_cell(test['description']) or '-') for test in patch.tests)} "
        f"| {'<br/>'.join(test['before'] + ', then ' + (test['after'] or 'not verified yet') for test in patch.tests)} "
        f"| {_cell(patch.root_cause)} | {patch.summary} | {patch.commit or '-'} |\n"
        for patch in sorted(patches, key=lambda patch: patch.history[0], reverse=True)
    )
    return (
        "# Patches\n\nThe MCP server writes this page. Do not change it by hand.\n\n"
        + ("| Project " if project else "") + "| PATCH_ID | State | BUG_ID | Test, and what it checks | Result before and after | Analysis | Fix | Commit |\n"
        + ("|---" if project else "") + "|---|---|---|---|---|---|---|---|\n" + rows
    )


def public_patches(patches: list[Patch], details: bool) -> list[dict]:
    """Return what the site shows: never the diff, and the texts about the source only with details."""
    keys = ["patch_id", "state", "bug_id", "issue", "mode", "commit", "failed_run", "verified_run", "approved_in", "shown_in", "jobs"]
    texts = ["bug", "root_cause", "references", "summary"] if details else []
    return [
        {key: getattr(patch, key) for key in keys}
        | {"date": patch.history[-1][:16].replace("T", " "), "tests": [{key: redact(text) for key, text in test.items()} for test in patch.tests]}
        | {key: [redact(text) for text in value] if isinstance(value := getattr(patch, key), list) else redact(value) for key in texts}
        for patch in patches
    ]


def _check_diff(diff: str) -> None:
    """Refuse a diff that git cannot read, before anybody approves it. Whether it fits the source is only known when it is applied: another branch can be there now."""
    git = ["git", "apply", "--numstat", "-"]
    try:
        done = subprocess.run(git, input=diff.rstrip("\n").encode() + b"\n", cwd=tempfile.gettempdir(), capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ToolError(f"The diff cannot be checked: {exc}") from exc
    if done.returncode:
        reason = done.stderr.decode(errors="replace").strip().splitlines()
        raise ToolError(f"git cannot read this diff: {reason[0] if reason else 'unknown reason'}. The two numbers in each line @@ must be the lines that follow. Give at least 3 lines of context before and after the change, as git diff prints them.")


def source_of_run(results: Path, run_id: str) -> tuple[str, str]:
    """Return the commit that a job has built, and its branch. A "+" behind the commit means changes that were not committed. "" without a build of its own."""
    folder = find_job(results, run_id) if run_id else None
    for path in sorted(folder.glob("run-*-source-*.json")) if folder else ():
        with suppress(OSError, ValueError, KeyError, TypeError):
            data = json.loads(path.read_text(encoding="utf-8"))
            if COMMIT.fullmatch(data["commit"]):
                return data["commit"] + ("+" if data["not_committed"] else ""), str(data.get("branch", ""))
    return "", ""


def public_repository(project: Path) -> str:
    """Return the address of a project on GitHub, only if everybody can open it: the name of a private repository stays on the server."""
    command = ["git", "-C", str(project), "remote", "get-url", "origin"]
    try:
        url = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10).stdout.strip()
        if not (found := GITHUB.fullmatch(url)):
            return ""
        address = f"https://github.com/{found[1]}"
        with urllib.request.urlopen(urllib.request.Request(address, method="HEAD"), timeout=10):  # without a token, as everybody
            return address
    except (OSError, subprocess.SubprocessError):
        return ""


def public_branches(project: Path) -> set[str]:
    """Return the branches that the public repository of a project really has now."""
    command = ["git", "-C", str(project), "ls-remote", "--heads", "origin"]
    try:
        done = subprocess.run(command, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.partition("refs/heads/")[2] for line in done.stdout.splitlines() if "refs/heads/" in line}


def is_pushed(project: Path, address: str, commit: str) -> bool:
    """Tell whether the public repository of a project has a commit. Only an answer of GitHub that it is not there counts as no."""
    command = ["git", "-C", str(project), "branch", "--remotes", "--contains", commit]
    with suppress(OSError, subprocess.SubprocessError):
        if subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30).stdout.strip():
            return True
    try:  # somebody else can have pushed it
        with urllib.request.urlopen(urllib.request.Request(f"{address}/commit/{commit}", method="HEAD"), timeout=10):
            return True
    except urllib.error.HTTPError as exc:
        return exc.code != 404
    except OSError:
        return True


def merge_of(project: Path, address: str, commit: str, token: str = "") -> dict:
    """Return into which branch a commit was merged ("" if into none), and its pull request (None without one). {} if GitHub does not tell it."""
    command = ["git", "-C", str(project), "ls-remote", "--symref", "origin", "HEAD"]
    headers = {"Accept": "application/vnd.github+json"} | ({"Authorization": f"Bearer {token}"} if token else {})

    def ask(path: str) -> Any:
        url = f"{address.replace('https://github.com/', 'https://api.github.com/repos/')}/{path}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as response:
            return json.loads(response.read())

    try:
        text = subprocess.run(command, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30).stdout
        if not (main := re.search(r"^ref: refs/heads/(\S+)\s+HEAD$", text, re.MULTILINE)):
            return {}
        pulls = sorted(ask(f"commits/{commit}/pulls"), key=lambda pull: bool(pull["merged_at"]))
        pull = {"number": int(pulls[-1]["number"]), "state": "merged" if pulls[-1]["merged_at"] else str(pulls[-1]["state"])} if pulls else None
        if pull and pull["state"] == "merged":
            return {"merge": str(pulls[-1]["base"]["ref"]), "pull_request": pull}
        is_in = ask(f"compare/{urllib.parse.quote(main[1])}...{commit}")["status"] in ("behind", "identical")
        return {"merge": main[1] if is_in else "", "pull_request": pull}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return {}


def _same(source: str, commit: str) -> bool:
    """A commit can be written with more or fewer digits."""
    return bool(COMMIT.fullmatch(source)) and (source.startswith(commit) or commit.startswith(source))


def _contains(project: Path, commit: str, patch: Patch, *, require_tree: bool = False) -> bool:
    """Tell whether a commit has the change of a patch, or its file in a recipe of Yocto."""
    git = ["git", "-C", str(project)]
    with tempfile.TemporaryDirectory(prefix="patch-") as folder:
        environment = {**os.environ, "GIT_INDEX_FILE": f"{folder}/index"}  # so the project itself stays as it is
        if subprocess.run([*git, "read-tree", commit], env=environment, stdin=subprocess.DEVNULL, capture_output=True, timeout=60).returncode:
            if require_tree:
                raise ToolError(f"Cannot read the tree of {commit} to check for {patch.patch_id}.")
            return True  # a commit of another repository says nothing against it
        names = subprocess.run([*git, "ls-files", "--", f"*/files/{patch.patch_id}.patch"], env=environment, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        if names.stdout.strip():
            return True
        apply = [*git, "apply", "--cached", "--reverse", "--check", "-"]
        return not subprocess.run(apply, env=environment, input=patch.diff.rstrip("\n").encode() + b"\n", capture_output=True, timeout=60).returncode


def _result(test: dict) -> str:
    """Return for example "failed in 3 of 10 runs (jitter = 0.02 to 0.03)"."""
    runs = test["passed"] + test["failed"]
    text = f"failed in {test['failed']} of {runs} runs" if test["failed"] else f"passed in {test['passed']} of {runs} runs"
    values = _values(test.get("values", {}))
    return f"{text} ({values})" if values else text


def _cell(text: str) -> str:
    """Return text of several lines for one cell of a table."""
    return "<br/>".join(line.strip() for line in text.replace("|", "\\|").replace("<", "&lt;").splitlines() if line.strip())


def _table(rows: list[tuple[str, str]]) -> str:
    return "| Item | Value |\n|---|---|\n" + "".join(f"| {name} | {value} |\n" for name, value in rows if value)


def _read_all(results: Path, pattern: re.Pattern, folder: str, file: str) -> list[dict]:
    found = []
    for path in sorted(find(results, f"{folder}/*/{file}"), key=lambda path: path.parent.name):
        if pattern.fullmatch(path.parent.name):
            try:
                found.append(new_names(json.loads(path.read_text(encoding="utf-8"))))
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
