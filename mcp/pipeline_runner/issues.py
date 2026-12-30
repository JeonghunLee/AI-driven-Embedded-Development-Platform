"""Repeat tests or pipelines for GitHub issues that carry the label test:start.

It reads and writes the issues with the official GitHub MCP. Runs once and exits, so start it from cron or a systemd
timer. Labels, which need write access, select a test, a CI_ID, a CD_ID, a configured pipeline, the checks of an HW_ID,
or the tests of a bug or patch. Normally GitHub Actions makes them from the form. If it has not, this program does it for
the owner of the repository. The text of everybody else is never read: anyone can write an issue.

An issue is only a request to the Main MCP. The Main MCP registers it, keeps its state and its answer, and gives the
board; the labels on GitHub only show this state.
"""

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import (
    DEVICE_NAME,
    CD_ID,
    CI_ID,
    FIXTURE_MODES,
    NO_BOARD,
    TEST_JOB,
    IssuesConfig,
    PipelineConfig,
    has_db_branch,
    id_name,
    load_config,
    select_board,
    short_name,
    load_db_branch_config,
    load_issues_config,
    load_local_llm_config,
    load_pipeline,
    load_pipelines,
    pipeline_of_today,
    board_of_today,
    load_ci_cd,
    load_chosen_tests,
    load_design,
    load_result_dir,
    load_tests,
    select_test,
    select_worktree,
)
from main_mcp.job_errors import require_everything
from main_mcp.locks import DeviceBusy, main_client, unregistered_user, when_free
from main_mcp.queue_plan import describe_start, plan_job
from main_mcp.main_mcp import Claim
from main_mcp.mcp_status import RUNS, describe_seconds, run_time
from main_mcp.process_name import program, show_command
from pipeline_runner import db_branch, github, patch_approval
from pipeline_runner.bugs import BUG_ID, PATCH_ID, Bug, Patch, Records
from pipeline_runner.issue_form import PREFIXES, describe
from pipeline_runner.patch_run import job_of_bug
from pipeline_runner.pipeline import PipelineReport
from pipeline_runner.result_folders import board_of_result, find_job
from pipeline_runner.results import ResultFolder, ci_cd_results, ci_cd_table, environment_table, failed_steps, redact, result_table
from pipeline_runner.run_environment import describe_environment
from pipeline_runner.test_results import summary_table
from sub_mcp.boards.devices import lock_for, locks, pipeline_runs, resources_of, run_name, uses_hardware
from sub_mcp.boards.known_tests import DESIGN_PIPELINES
from sub_mcp.local_llm.work import describe_problems, summarize
from sub_mcp.local_llm.work_queue import ticket

AGENT = "issue-runner"
REPEAT, RUNNING, PASSED, NEEDS_AGENT, ERROR = "test:start", "test:running", "test:passed", "test:failed", "test:error"
PIPELINE_PREFIX, TEST_PREFIX, MODE_PREFIX, REPEAT_PREFIX = "PIPELINE_ID:", "CT_ID:", "mode:", "repeat:"
CI_PREFIX, CD_PREFIX, COMMIT_PREFIX = "CI_ID:", "CD_ID:", "commit:"
BOARD_PREFIX = "BOARD_ID:"  # the board of a CT_ID; without it, NoBoard. A pipeline and a design already have theirs
HW_PREFIX, PATCH_PREFIX, BUG_PREFIX = "HW_ID:", "PATCH_ID:", "BUG_ID:"
KINDS = {"a pipeline": (PIPELINE_PREFIX,), "a test": (TEST_PREFIX,), "a CI_ID or CD_ID": (CI_PREFIX, CD_PREFIX, COMMIT_PREFIX), "a design": (HW_PREFIX,), "a patch or bug": (PATCH_PREFIX, BUG_PREFIX)}
SERVER_PREFIX = "server:"  # without it, any server can take the issue
INTERVAL_PREFIX, MOST_INTERVAL = "interval:", 60  # seconds; the runner does nothing else meanwhile
LOCK_SECONDS = 3600
RESULT_OF = {"pipeline": "Pipeline Result", "CI": "CI/CD Result", "CD": "CI/CD Result"}  # the title of the answer
LOOK_SECONDS, TELL_AGAIN_SECONDS = 5, 60  # whether a run that has begun waits, and how often its comment is changed
ANSWERS_AT_ONCE = 8  # issues whose runs have ended, and which wait for their result page
START_SECONDS = 5  # for everything that a request needs; then the next request comes first, and this one waits for the next start
WAIT_SECONDS = 600  # for a device that is in use; then the issue waits for the next start
INTERRUPTED = """# Error: the runs were interrupted

| Item | Value |
|---|---|
| **State** | **Error**: started, but without a result |
| Reason | The server or the issue runner was stopped, or a run could not go on |
| On the server | The end of `~/workspace/mcp/main_mcp/issues.log` |
| To try again | Add the label `test:start` |
"""
STATE_PREFIX = "test:"  # an issue with such a label was seen by GitHub Actions or by a server
UNLABELED = timedelta(minutes=3), timedelta(days=7)  # GitHub Actions gets this time first; older issues are not started any more
MOST_LINES = 200  # of the table of tests in a comment; the result page has all


@dataclass
class Links:
    """Where the result of a job can be read. Empty without [db_branch]."""

    page: str = ""
    index: str = ""
    address: str = ""  # on the db branch
    server: str = ""
    result: str = ""  # the item "Result page": the link, or why there is none
    steps: list[dict] = field(default_factory=list)  # of the last run, with the names of the log and the JSON file
    captures: list[tuple[str, str]] = field(default_factory=list)  # titles and addresses of the pictures
    tests: dict[str, dict[str, str]] = field(default_factory=dict)  # the names of the log and the JSON file of each test


@dataclass
class Times:
    """When a request came in, and what the server did when."""

    received: datetime | None  # the last change of the issue: normally the label test:start
    started: datetime
    tested: datetime
    answered: datetime

    def table(self) -> list[str]:
        stages = [("Waiting for the server", self.received, self.started), ("Runs", self.started, self.tested),
                  ("Report and result page", self.tested, self.answered)]  # fmt: skip
        stages = [stage for stage in stages if stage[1]]
        lines = ["## Request Latency", "", "| Stage | Start | Duration |", "|---|---|---|"]
        lines += [f"| {name} | {_time(start)} | {_duration(end - start)} |" for name, start, end in stages]
        return [*lines, f"| **Total** | | **{_duration(self.answered - stages[0][1])}** |"]


def open_issues(config: IssuesConfig) -> list[tuple[int, set[str], datetime | None]]:
    """Return the issues to test, their labels, and when they were changed."""
    add_labels(config)
    answer = github.call(
        "list_issues", config.repository, state="OPEN", labels=[REPEAT], fields=["number", "labels", "updated_at"], perPage=100
    )
    issues = [(int(issue["number"]), set(issue.get("labels", [])), _moment(issue.get("updated_at"))) for issue in answer["issues"]]
    return sorted((issue for issue in issues if REPEAT in issue[1]), key=lambda issue: issue[0])


def add_labels(config: IssuesConfig) -> None:
    """Give the requests of the owner their labels, if GitHub Actions has not done it. Only their text is read.

    GitHub says who has written an issue, so nobody else can start something here.
    """
    owner = config.repository.partition("/")[0].casefold()
    answer = github.call("list_issues", config.repository, state="OPEN", fields=["number", "title", "user", "labels", "created_at"], perPage=100)
    for issue in answer["issues"]:
        number, labels, created = int(issue["number"]), set(issue.get("labels", [])), _moment(issue.get("created_at"))
        if str((issue.get("user") or {}).get("login", "")).casefold() != owner or not str(issue.get("title", "")).startswith(PREFIXES):
            continue
        if any(label.startswith(STATE_PREFIX) for label in labels) or not created or not UNLABELED[0] <= datetime.now().astimezone() - created <= UNLABELED[1]:
            continue
        if (results := load_result_dir()) and any(results.glob(f"*/reports/*-issue-{number}.md")):  # it has its answer, and somebody has removed the label
            continue
        text = github.call("issue_read", config.repository, method="get", issue_number=number)
        text = text.get("issue", text)
        title, wanted = describe(str(text.get("title", "")), str(text.get("body") or ""))
        if wanted and not is_for_this_server(set(wanted)):
            continue
        if not wanted:
            comment(config, number, not_started("An answer of the form is missing or wrong. Make a new issue with the form."))
        changes = {"title": title, "labels": sorted({*labels, *wanted, REPEAT})} if wanted else {"labels": sorted({*labels, ERROR})}
        github.call("issue_write", config.repository, method="update", issue_number=number, **changes)
        print(f"#{number}: had no labels, {'made from the form' if wanted else 'and the form is not complete'}", flush=True)


def _moment(text: object) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(text)).astimezone()
    except ValueError:
        return None
    return min(moment, datetime.now().astimezone())  # the clocks can differ


def comment(config: IssuesConfig, number: int, text: str) -> None:
    github.call("add_issue_comment", config.repository, issue_number=number, body=text)


def user_of(claims: list[Claim], claim: Claim) -> tuple[str, str]:
    """Return who uses something, and how long it still takes. An agent can write internal words into its purpose, so they are not public."""
    runs = [other for other in claims if other.client == claim.client and other.resource.partition("/")[0] in RUNS]
    if runs:
        name = runs[0].resource.partition("/")[2].partition(" in ")[0]
        left = run_time(runs[0]).all_left_seconds
        what = f"`{name}`" if re.fullmatch(r"[A-Z]{2}-[\w.-]+", name) else "a test"
        return f"{what}, {runs[0].progress.partition(',')[0] or 'just started'}", f"about {describe_seconds(left)}, from earlier runs" if left else "not known"
    if found := re.fullmatch(r"issue #\d+", claim.purpose):
        return found[0], "not known"
    return "a command on the server" if claim.agent in ("terminal", "lnxdev-cli", "lnxdev-pipeline") else "an AI agent", "not known"


def waits_for(pipeline: PipelineConfig) -> set[str]:
    """Return what a run that has begun waits for: a project that only its script knows."""
    mine = [waiter for waiter in main_client().waiting() if (waiter.agent, waiter.purpose) == (pipeline.kind, pipeline.name)]
    return {name for waiter in mine if run_name(pipeline) not in waiter.resources for name in waiter.resources}


def tell_waiting(config: IssuesConfig, number: int, wanted: set[str], reason: str = "", begun: bool = False) -> None:
    """Tell in the issue what it waits for, so that nobody takes a busy server for one that does nothing.

    There is one comment for each wait. It is changed at each start of this program, and once more when the runs begin.
    """
    try:
        claims = main_client().status()
        busy = [claim for claim in claims if claim.pid != os.getpid() and claim.hardware() & wanted]
        rows = [("Waiting for", reason)] if reason else []
        for client in dict.fromkeys(claim.client for claim in busy):  # one job can use several things
            own = [claim for claim in busy if claim.client == client]
            names = [f"`{name}`" for name in (claim.resource for claim in own) if "/" not in name]
            names += [f"the source folder `{claim.resource.partition('#')[0].rpartition('/')[2]}`" for claim in own if claim.resource.startswith("project/")]
            names += [f"the tool `{claim.resource.removeprefix('tool/')}`" for claim in own if claim.resource.startswith("tool/")]
            names += [f"`{claim.resource.removeprefix('id/')}`" for claim in own if claim.resource.startswith("id/")]
            claim, what = own[0], ", ".join(names) or "the same request, which runs already"
            who, left = user_of(claims, claim)
            rows += [("Waiting for", what), ("Used by", who), ("In use since", _time(datetime.fromisoformat(claim.since).astimezone())), ("Time left", left)]
        if not rows:
            devices = sorted(name for name in wanted if "/" not in name)
            other = any(unregistered_user(name) for name in devices)
            rows = [("Waiting for", ", ".join(f"`{name}`" for name in devices) or "the server"), ("Used by", "a program that was started without the Main MCP" if other else "another job, which is first in the waiting line")]
        old = _notice(number)
        since = old["since"] if old else datetime.now().astimezone().isoformat(timespec="seconds")
        lines = ["# Waiting: the server is busy with other work", "", "| Item | Value |", "|---|---|", *(f"| {name} | {value} |" for name, value in rows)]
        if wanted and not begun and any("/" not in name for name in wanted):
            job = plan_job(AGENT, f"issue #{number}", wanted, datetime.fromisoformat(since).timestamp())
            public = [re.sub(r"RUN_ID (?!\d{8}-\d{6}-(?:PL|CI|CD|CT|DV|HW)-)\S+", "another run", text) for text in job.waits_for if text.startswith("IF-") and "RUN_ID " in text]
            lines += [f"| Channel in use | {text} |" for text in public]
            lines += [f"| Place in the queue | {len(job.behind) + 1} |", f"| **Starts** | {describe_start(job)} |"]
        if begun:
            lines.append("| State | The run has begun, and waits before its next step |")
        lines += [f"| Waiting since | {_time(datetime.fromisoformat(since))} |", f"| Last look | {_time(datetime.now().astimezone())} |", ""]
        lines += [f"This request is not lost. It {'goes on' if begun else 'starts'} by itself as soon as everything is free, and this comment then says so.", ""]
        _write_notice(config, number, old, since, "\n".join(lines))
    except (ToolError, ValueError) as exc:  # the request itself is more important
        print(f"#{number}: No waiting message: {exc}", file=sys.stderr)


def tell_started(config: IssuesConfig, number: int) -> None:
    """Change the comment about the wait, if there is one."""
    if not (old := _notice(number)):
        return
    try:
        now, since = datetime.now().astimezone(), datetime.fromisoformat(old["since"])
        text = f"# Started after a wait of {_duration(now - since)}\n\n| Item | Value |\n|---|---|\n| Waited since | {_time(since)} |\n| Started | {_time(now)} |\n\nThe result comes in a new comment.\n"
        _write_notice(config, number, old, old["since"], text)
    except (ToolError, ValueError) as exc:
        print(f"#{number}: The waiting message is old: {exc}", file=sys.stderr)
    main_client().request("notice", issue=number, comment=0, since="")


def _notice(number: int) -> dict | None:
    notices = main_client().request("issues").get("notices", [])
    return next((entry for entry in notices if entry["number"] == number), None)


def _write_notice(config: IssuesConfig, number: int, old: dict | None, since: str, text: str) -> None:
    if old:
        try:
            github.call("update_issue_comment", config.repository, comment_id=old["comment"], body=text)
            return
        except ToolError:
            pass  # somebody has deleted it
    answer = github.call("add_issue_comment", config.repository, issue_number=number, body=text)
    found = re.search(r"(\d+)$", str(answer.get("id") or answer.get("url") or answer.get("html_url") or "")) if isinstance(answer, dict) else None
    main_client().request("notice", issue=number, comment=int(found[1]) if found else 0, since=since)


def not_answered(reports: list[PipelineReport], job: ResultFolder) -> tuple[str, str]:
    """Return the label and a short answer for runs that have ended, while the full answer is not there."""
    passed = sum(report.passed for report in reports)
    text = f"# {passed} of {len(reports)} runs passed\n\nThe full answer could not be made. The results are on the server, `RUN_ID` `{job.path.name if job.path else "none"}`.\n"
    return PASSED if passed == len(reports) else NEEDS_AGENT, text


def not_started(reason: str) -> str:
    """Return the comment for a request that is wrong or not allowed."""
    reason = " ".join(reason.split()).replace("|", "\\|")
    return f"""# Error: the request was not started

| Item | Value |
|---|---|
| **State** | **Error**: not started, and nothing was run |
| **Reason** | {reason} |
| To try again | Correct it, then add the label `test:start` |
"""


def change_labels(config: IssuesConfig, number: int, remove: str, add: str = "") -> None:
    """The GitHub MCP sets all labels at once, so read them again: someone may have changed them during the runs."""
    answer = github.call("issue_read", config.repository, method="get_labels", issue_number=number)
    old = {remove, RUNNING, PASSED, NEEDS_AGENT, ERROR} if add else {remove}  # an issue has one state: not the result of earlier runs as well
    labels = {label["name"] for label in answer["labels"]} - old | ({add} if add else set())
    github.call("issue_write", config.repository, method="update", issue_number=number, labels=sorted(labels))


def register(number: int, label: str, answer: str = "") -> None:
    """Tell the Main MCP what GitHub has to get for this issue: a label, and a comment. No label: GitHub has everything."""
    main_client().request("issue", issue=number, label=label, answer=answer)


def deliver(config: IssuesConfig, number: int, label: str, answer: str) -> None:
    """Bring GitHub to the state of the Main MCP. What has arrived is not sent again."""
    if answer:
        comment(config, number, answer)
        register(number, label)
    change_labels(config, number, RUNNING, label)
    register(number, "")


def deliver_open(config: IssuesConfig) -> None:
    """Finish what an earlier start could not: it was stopped during the runs, or GitHub was not reached."""
    for entry in main_client().request("issues")["issues"]:
        number, label, answer = entry["number"], entry["label"], entry["answer"]
        try:
            if answer == INTERRUPTED:
                labels = github.call("issue_read", config.repository, method="get_labels", issue_number=number)["labels"]
                if RUNNING not in {name["name"] for name in labels}:
                    register(number, "")  # stopped before the first run: the issue still has test:start
                    continue
            deliver(config, number, label, answer)
            print(f"#{number}: {label}, answered later", flush=True)
        except ToolError as exc:
            print(f"#{number}: GitHub has no answer yet: {exc}", file=sys.stderr)


def is_for_this_server(labels: set[str]) -> bool:
    """An issue can name its server. Every other server leaves it alone: it neither answers nor changes a label."""
    wanted = {label.removeprefix(SERVER_PREFIX).casefold() for label in labels if label.startswith(SERVER_PREFIX)}
    if not wanted:
        return True
    try:
        return load_db_branch_config().server.casefold() in wanted
    except ToolError:
        return False  # a server without a name


def select_pipeline(config: IssuesConfig, labels: set[str]) -> PipelineConfig:
    """Return what the labels ask for: a pipeline, or only a test. Tests without hardware need no entry in the settings."""
    if len([label for label in labels if label.startswith(SERVER_PREFIX)]) > 1:
        raise ToolError(f"The issue can have only one label {SERVER_PREFIX}<name>.")
    names, tests, modes = (
        [label.removeprefix(prefix) for label in labels if label.startswith(prefix)]
        for prefix in (PIPELINE_PREFIX, TEST_PREFIX, MODE_PREFIX)
    )
    if len(tests) > 1 or len(modes) > 1:
        raise ToolError(f"The issue can have only one label {TEST_PREFIX}<CT_ID> and one {MODE_PREFIX}<mock or hil>.")
    boards = [label.removeprefix(BOARD_PREFIX) for label in labels if label.startswith(BOARD_PREFIX)]
    if len(boards) > 1 or not all(DEVICE_NAME.fullmatch(name) for name in boards):
        raise ToolError(f"The issue can have only one label {BOARD_PREFIX}<BOARD_ID>, with a name such as BD-ESP32 or NoBoard.")
    board = boards[0] if boards else None  # without it: NoBoard for a CT_ID, and for all others the board that they already have
    if [name for name in tests if name.startswith("DV-")]:
        raise ToolError(f"For the checks of a hardware design, use the form HW Request, which gives the label {HW_PREFIX}<HW_ID>.")
    if modes and modes[0] not in FIXTURE_MODES:
        raise ToolError(f"The label {MODE_PREFIX}<mode> must be {' or '.join(MODE_PREFIX + mode for mode in FIXTURE_MODES)}.")
    if modes == ["hil"] and not config.hil:
        raise ToolError("Tests with real hardware are not enabled for issues on this server.")
    if names and tests:
        raise ToolError(f"Choose a pipeline or a test, not both: a pipeline has its own tests. Remove the label {PIPELINE_PREFIX}<name> or {TEST_PREFIX}<CT_ID>.")
    if special := sorted(label for label in labels if label.startswith((HW_PREFIX, PATCH_PREFIX, BUG_PREFIX))):
        asked = [kind for kind, prefixes in KINDS.items() if any(label.startswith(prefixes) for label in labels)]
        if len(special) > 1 or len(asked) > 1 or modes:
            raise ToolError(f"An issue asks for one thing: {', '.join(KINDS)}. A design, a patch, and a bug have their own tests and their own mode.")
        if special[0].startswith(HW_PREFIX):
            return load_design(special[0].removeprefix(HW_PREFIX))
        again = select_retest(config, special[0])
        if board and board_of_today(board, [again.board]) != again.board:
            raise ToolError(f"The bug was found on {again.board}, so it is tested there again, and not on {board}. Remove the label {BOARD_PREFIX}<BOARD_ID>.")
        return again
    if ids := [label for label in labels if label.startswith((CI_PREFIX, CD_PREFIX, COMMIT_PREFIX))]:
        if names or tests or modes:
            raise ToolError("An issue has either a CI_ID, a CD_ID, or both, or a CT_ID, or a PIPELINE_ID. For other combinations, use a pipeline.")
        return select_board(select_id(config, ids), board)
    if not names and tests:  # only tests: a single job, which needs no pipeline
        return load_tests(tests[0], modes[0] if modes else "mock", board)
    if len(names) != 1:
        raise ToolError(f"The issue needs one label {TEST_PREFIX}<CT_ID> for a test, or {PIPELINE_PREFIX}<name> for a pipeline.")
    pipelines, wrong = load_pipelines()
    name = pipeline_of_today(names[0], pipelines | wrong)  # an older issue
    enabled = {pipeline_of_today(entry, pipelines | wrong) for entry in config.pipelines}
    if name not in enabled | {*DESIGN_PIPELINES} or name not in pipelines:
        raise ToolError(f"The pipeline of this issue is not enabled for issues. {ENABLE}")
    pipeline = select_test(load_pipeline(name), None, modes[0] if modes else None)
    other = select_board(pipeline, board)
    if other.device != pipeline.device and uses_hardware(other) and not config.hil:  # the owner has enabled it only with its own board
        raise ToolError("Real boards are not enabled for issues on this server.")
    pipeline = other
    return select_worktree(pipeline, config.worktree or None if "{worktree}" in str(pipeline.directory) else None)


def recorded(label: str) -> tuple[Bug, Patch | None]:
    """Return the bug of a label PATCH_ID:<PATCH_ID> or BUG_ID:<BUG_ID>, and the patch."""
    records, name = Records(load_result_dir()), label.partition(":")[2]
    pattern = PATCH_ID if label.startswith(PATCH_PREFIX) else BUG_ID
    if not pattern.fullmatch(name):  # the label is not repeated in the answer
        raise ToolError(f"The issue needs a label such as {PATCH_PREFIX}PT-UART-001 or {BUG_PREFIX}BG-UART-001.")
    patch = records.patch(name) if pattern is PATCH_ID else None
    return records.bug(patch.bug_id if patch else name), patch


def select_retest(config: IssuesConfig, label: str) -> PipelineConfig:
    """Return the job that has found a bug, to run it again: the same pipeline, or only the tests. It approves and applies no patch."""
    bug, patch = recorded(label)
    if patch and patch.state == "rejected":
        raise ToolError(f"{patch.patch_id} was rejected. Ask for {BUG_PREFIX}{bug.bug_id}, or for a newer patch.")
    if bug.mode == "hil" and not config.hil:
        raise ToolError("Tests with real hardware are not enabled for issues on this server.")
    name, board = job_of_bug(bug)
    if name == TEST_JOB:
        return load_chosen_tests(bug.test_ids, bug.mode, board)
    return select_pipeline(config, {f"{PIPELINE_PREFIX}{name}", *([f"{BOARD_PREFIX}{board}"] if board else [])})  # with the build: so the answer shows which one was tested


def describe_request(labels: set[str], tests: dict[str, dict], run_id: str) -> list[str]:
    """Return the part of the answer about a design, a bug, or a patch. The texts of a bug can be internal, so only IDs and counts are public."""
    if designs := [label.removeprefix(HW_PREFIX) for label in labels if label.startswith(HW_PREFIX)]:
        passed = sum(bool(test["passed"]) and not test["failed"] for test in tests.values())
        return ["## Hardware Summary", "", "| Item | Value |", "|---|---|", f"| **HW_ID** | {designs[0]} |", f"| Checks passed | {passed} of {len(tests)} |", ""]
    for label in labels:
        if label.startswith((PATCH_PREFIX, BUG_PREFIX)):
            bug, patch = recorded(label)
            now = [tests.get(name, {"passed": 0, "failed": 0}) for name in bug.test_ids]
            if any(test["failed"] for test in now):
                result = "**The bug is still there**"
            elif any(not test["passed"] for test in now):
                result = "**Not known**: a test of this bug has not run"
            elif patch and patch.state == "approved":
                result = f"**The bug did not appear.** An AI agent can now verify the patch with the RUN_ID `{run_id}`"
            else:
                result = "**The bug did not appear**"
            runs = lambda test: f"{test['failed']} of {test['failed'] + test['passed']} runs failed"  # noqa: E731
            return [
                "## Patch Summary", "", "| Item | Value |", "|---|---|",
                *([f"| **PATCH_ID** | {patch.patch_id}, {patch.state} |"] if patch else []), f"| **BUG_ID** | {bug.bug_id}, {bug.state} |",
                f"| When it was found | {bug.failed} of {bug.runs} runs failed |",
                *(f"| {name} now | {runs(test)} |" for name, test in zip(bug.test_ids, now)), f"| Result | {result} |", "",
            ]  # fmt: skip
    return []


ENABLE = "The owner of the server can add it to `pipelines` in `[issues]` of `server.toml`."


def select_id(config: IssuesConfig, labels: list[str]) -> PipelineConfig:
    """Return the job of a CI_ID, a CD_ID, or both, one after the other. A commit only selects one of the builds that this server has made itself."""
    ci_ids, cd_ids = ([label.removeprefix(prefix) for label in labels if label.startswith(prefix)] for prefix in (CI_PREFIX, CD_PREFIX))
    commits = [label.removeprefix(COMMIT_PREFIX) for label in labels if label.startswith(COMMIT_PREFIX)]
    if not ci_ids + cd_ids or max(len(ci_ids), len(cd_ids), len(commits)) > 1:
        raise ToolError(f"The issue needs one label {CI_PREFIX}<CI_ID>, one label {CD_PREFIX}<CD_ID>, or one of each, and at most one {COMMIT_PREFIX}<commit>.")
    if not all(CI_ID.fullmatch(name) for name in ci_ids) or not all(CD_ID.fullmatch(name) for name in cd_ids) or {*ci_ids, *cd_ids} - {*config.pipelines}:
        raise ToolError(f"The CI_ID or CD_ID of this issue is not enabled for issues. {ENABLE}")
    if commits and ci_ids:
        raise ToolError("A commit is only for a CD_ID without a CI_ID: CI builds the source as it is on the server.")
    if ci_ids and cd_ids:
        job = load_ci_cd(ci_ids[0], cd_ids[0])
    else:
        [name] = ci_ids + cd_ids
        job = load_pipeline(f"{name}@{commits[0]}" if commits else name)
    if uses_hardware(job) and not config.hil:
        raise ToolError("Real boards are not enabled for issues on this server.")
    return job


def select_repeat(config: IssuesConfig, labels: set[str]) -> int:
    numbers = [label.removeprefix(REPEAT_PREFIX) for label in labels if label.startswith(REPEAT_PREFIX)]
    if not numbers:
        found = [label for label in labels if label.startswith((PATCH_PREFIX, BUG_PREFIX))]
        return min(recorded(found[0])[0].runs, config.most_repeats) if found else config.repeat  # as often as the bug was looked for
    if len(numbers) > 1 or not re.fullmatch(r"[1-9]\d{0,3}", numbers[0]) or int(numbers[0]) > config.most_repeats:
        raise ToolError(f"The issue can have one label {REPEAT_PREFIX}<number>, up to {config.most_repeats}.")
    return int(numbers[0])


def select_interval(labels: set[str], pipeline: PipelineConfig) -> float:
    """Return the pause between two runs in seconds. Without a label, it is the one of the pipeline."""
    numbers = [label.removeprefix(INTERVAL_PREFIX) for label in labels if label.startswith(INTERVAL_PREFIX)]
    if not numbers:
        return pipeline.sec_run_interval
    if len(numbers) > 1 or not re.fullmatch(r"0|[1-9]\d?", numbers[0]) or int(numbers[0]) > MOST_INTERVAL:
        raise ToolError(f"The issue can have one label {INTERVAL_PREFIX}<seconds>, up to {MOST_INTERVAL}.")
    return int(numbers[0])


def repeat_pipeline(config: IssuesConfig, pipeline: PipelineConfig, count: int, number: int, interval: float = 0) -> tuple[list[PipelineReport], ResultFolder]:
    reports, results = [], pipeline_runs.result_folder(pipeline, load_result_dir())
    results.planned, results.interval, results.issue = count, interval, number
    for index in range(count):
        if index:
            time.sleep(interval)
        if pipeline.device:
            lock_for(pipeline.device, AGENT, f"issue #{number}", LOCK_SECONDS)  # extends the lock
        run_id = when_free(lambda: pipeline_runs.start(pipeline, results), WAIT_SECONDS, lambda _: tell_waiting(config, number, resources_of(pipeline)), needs=() if pipeline.device else resources_of(pipeline))  # a board is already reserved for this issue
        tell_started(config, number)
        locks.progress(f"issue/{number}", run_id)  # get_job_status shows which RUN_ID belongs to the issue
        told = None
        while not (report := pipeline_runs.report(run_id, LOOK_SECONDS)).finished:
            wanted = waits_for(pipeline)
            if wanted and (told is None or time.monotonic() - told >= TELL_AGAIN_SECONDS):
                tell_waiting(config, number, wanted, begun=True)
                told = time.monotonic()
            elif told is not None and not wanted:
                tell_started(config, number)
                told = None
        if told is not None:
            tell_started(config, number)
        reports.append(report)
    return reports, results


def summarize_issue(number: int, failures: str, run_id: str) -> str:
    try:
        config = load_local_llm_config()
        with ticket(config, AGENT, f"Summarize the failures of issue #{number}", "low", run_id) as job:
            summary = summarize(job, config, failures)
            job.add("Summary", summary)
            return summary
    except ToolError as exc:
        return f"The local LLM gave no summary: {exc}"


def _time(moment: datetime) -> str:
    zone = f"{moment:%z}"
    return f"{moment:%Y-%m-%d %H:%M:%S} (UTC{zone[:3]}:{zone[3:]})"


def _duration(time: timedelta) -> str:
    minutes, seconds = divmod(round(max(0, time.total_seconds())), 60)
    hours, minutes = divmod(minutes, 60)
    return " ".join(f"{value} {unit}" for value, unit in ((hours, "h"), (minutes, "min"), (seconds, "s")) if value) or "0 s"


def write_comment(pipeline: PipelineConfig, job: ResultFolder, reports: list[PipelineReport], times: Times, links: Links, labels: set[str] = frozenset()) -> str:
    """Return the answer to an issue: the result, the links to its pages, and the counts of each step."""
    counts: dict[str, Counter[str]] = {}
    for report in reports:
        for step in report.steps:
            counts.setdefault(f"{step.stage}.{step.name}", Counter())[step.status] += 1
    title = RESULT_OF.get(pipeline.kind) or short_name(job.tests or [pipeline.variables.get("TEST_ID", "")]) + " Result"
    lines = [f"# {title}: {sum(report.passed for report in reports)} of {len(reports)} runs passed", ""]
    if links.index:
        lines += [f"Go Back to all {_list(links, title.replace('Result', 'Results'))} or to the [Execution Results Index]({links.index})", ""]
    environment = (job.environment or describe_environment(pipeline, job.board, job.hw_ids)) | ({"Server": links.server} if links.server else {})
    lines += [*environment_table(environment, reports[-1].builds), "", *times.table(), ""]
    files = f"{links.page.removesuffix('.html') or links.address.removesuffix('.md')}/" if links.address else ""
    lines += describe_request(labels, job.tests, job.path.name)
    name = f"[`{pipeline.name}`]({links.page or links.address})" if links.page or links.address else f"`{pipeline.name}`"
    ids = [("PIPELINE_ID", name)] if pipeline.kind == "pipeline" else []
    if test := pipeline.variables.get("TEST_ID"):
        ids.append((id_name(test.split(",")), test.replace(",", ", ")))
    if known_bugs := _known_bugs(job):
        ids.append(("Known BUG_ID", ", ".join(known_bugs)))
    if job.summary:
        failed = {step for report in reports for step in failed_steps(report)}
        summary = {"pipeline": "PIPELINE Summary", "test": f"{title.removesuffix(' Result')} Summary"}.get(pipeline.kind, "CI/CD Summary")
        lines += result_table(summary, job.summary, job.path.name, ids, failed)
        lines += [f"| Result page | {links.result} |"] if links.result else []
        lines += [f"| DB Branch | [report on GitHub]({links.address}) |"] if links.address else []
        lines.append("")
    if pipeline.kind != "test":
        lines += ["### Run Steps", "", "| Step | Passed | Failed | Skipped | Seconds in the last run |", "|---|---|---|---|---:|"]
        seconds = {f"{step.stage}.{step.name}": step.seconds for step in reports[-1].steps}
        lines += [f"| `{name}` | {count['passed']} | {count['failed']} | {count['skipped']} | {seconds.get(name, 0):g} |" for name, count in counts.items()]
        lines += [f"| **Total** | | | | **{reports[-1].total_seconds:g}** |", ""]
    if ci_cd := ci_cd_results(reports):
        lines += ["## CI / CD", "", *ci_cd_table(ci_cd, links.steps, files), ""]
    known: dict[str, dict[str, str]] = {}
    if job.tests:
        known = db_branch.describe_tests(job.tests)
        tests = {name: test | known[name] | links.tests.get(name, {}) for name, test in job.tests.items()}
        lines += [f"## {short_name(tests)}", "", *(redact(line) for line in summary_table(tests, links.page or None, links.steps, files)[:MOST_LINES]), ""]
    if links.captures:
        lines += ["## Captures", ""]
    groups: dict[str, list[tuple[str, str]]] = {}
    for title, address in links.captures:
        name, _, part = title.rpartition(": ")
        groups.setdefault(name or part, []).append((part, address))
    for name, pictures in groups.items():
        lines += [f"<details><summary>{name}</summary>", ""]
        if text := known.get(name, {}).get("why"):
            lines += [f"{db_branch.WHY} {text}", ""]
        if text := known.get(name, {}).get("picture"):
            lines += [f"{db_branch.PICTURE} {text}", ""]
        if text := known.get(name, {}).get("sources"):
            lines += [f"**Sources:** {text}", ""]
        for title, address in pictures:
            lines += [f"**{title}**", "", f"![{title}]({address})", ""]
        lines.append("</details>")
    return "\n".join(_with_ways(lines, links)) + "\n"


LISTS = {"Pipeline Results": "pipeline-results", "CI/CD Results": "ci-cd-results", "CT Results": "ct-results", "DV Results": "hardware-results", "Hardware Results": "hardware-results", "Patch Results": "patch-results"}  # pages of the site
LIST_OF = {"## CI / CD": "CI/CD Results"} | {f"## {kind} Summary": f"{kind} Results" for kind in ("CI/CD", "CT", "DV", "CT and DV", "Hardware", "Patch")}
LIST_OF |= {"## PIPELINE Summary": "Pipeline Results"} | {f"## {kind}": f"{kind} Results" for kind in ("CT", "DV", "CT and DV")}
ALL = {"## CI / CD": "## CI/CD Results (All)"} | {f"## {kind}": f"## {kind} Results (All)" for kind in ("CT", "DV", "CT and DV")}  # as on the pages of the site


def _list(links: Links, name: str) -> str:
    """Return a link to the list of all results of a kind. A job with CT_IDs and DV_IDs is in the one of the CT_IDs."""
    page = LISTS.get(name, LISTS["CT Results"])
    return f"[{'Hardware Results' if page == 'hardware-results' else name}]({links.index.removesuffix('index.html')}{page}.html)"


def _with_ways(lines: list[str], links: Links) -> list[str]:
    """Lead from the summary and from each part of an answer to the list of its kind, and give each part its full title."""
    found = []
    for line in lines:
        found.append(ALL.get(line, line))
        if links.index and line in LIST_OF:
            found += ["", f"Go Back to all {_list(links, LIST_OF[line])}"]
    return found


def _known_bugs(job: ResultFolder) -> list[str]:
    """Return the open bugs of the tests that have failed. Their texts can be internal, so only the IDs are public."""
    try:
        return [f"`{bug.bug_id}`" for bug in Records(load_result_dir()).known(job.tests)]
    except (ToolError, OSError, TypeError):
        return []


def link_result(pipeline: PipelineConfig, job: ResultFolder, reports: list[PipelineReport], number: int) -> Links:
    """Publish the report on the db branch, and wait until the site shows it."""
    return publish_result(pipeline, job, reports, number)()


def publish_result(pipeline: PipelineConfig, job: ResultFolder, reports: list[PipelineReport], number: int) -> Callable[[], Links]:
    """Publish the report on the db branch. Return what waits until the site shows it: this takes minutes."""
    if not has_db_branch():
        return Links
    try:
        settings = load_db_branch_config()
        published = db_branch.publish(pipeline, job, reports, issue=number)
    except Exception as exc:  # the result of the runs is more important
        print(f"#{number}: No report on GitHub: {exc}", file=sys.stderr)
        return lambda: Links(result="not published, see the output of the issue runner on the server")
    links = Links(address=published.address, server=settings.server, steps=published.steps, captures=published.captures, tests=published.tests)
    if settings.site:
        links.index = f"{settings.site}/tests/index.html"

    def wait() -> Links:
        if db_branch.wait_for_page(published):
            links.page = published.page
            links.result = f"[{job.path.name}]({published.page})"
        elif published.page:
            print(f"#{number}: {published.problem or 'The result page is not available yet.'}", file=sys.stderr)
            links.result = "not available yet, see the report on GitHub"
        return links

    return wait


def release(name: str | None) -> None:
    if name and locks.held(name):
        try:
            locks.release(name)
        except ToolError:
            pass  # expired


def handle(config: IssuesConfig, number: int, labels: set[str], received: datetime | None = None) -> str:
    """Do the request, and wait until it is answered."""
    return start(config, number, labels, received)()


def start(config: IssuesConfig, number: int, labels: set[str], received: datetime | None = None) -> Callable[[], str]:
    """Hand the request to the Main MCP, and run it once the Main MCP has given the issue and the board.

    Return what answers the issue. It waits for the result page, but uses no board: the next request can already run.
    The issue stays reserved until it is answered.
    """
    try:
        locks.acquire(f"issue/{number}", AGENT, f"issue #{number}", 7 * 86400)
    except DeviceBusy as exc:
        tell_waiting(config, number, {f"issue/{number}"}, "an AI agent, which works on this issue now")
        text = f"waiting: {exc}"
        return lambda: text
    try:
        answer = _run(config, number, labels, received)
    except BaseException:
        release(f"issue/{number}")
        raise

    def finish() -> str:
        try:
            return answer()
        finally:
            release(f"issue/{number}")

    return finish


def _run(config: IssuesConfig, number: int, labels: set[str], received: datetime | None) -> Callable[[], str]:
    try:
        pipeline, repeat = select_pipeline(config, labels), select_repeat(config, labels)
        interval = select_interval(labels, pipeline)
        require_everything(pipeline)  # such as a missing cable: the answer names the channel
    except ToolError as exc:
        text = str(exc)
        comment(config, number, not_started(text))
        change_labels(config, number, REPEAT, ERROR)
        return lambda: f"not started: {text}"

    if pipeline.device:
        try:
            when_free(lambda: lock_for(pipeline.device, AGENT, f"issue #{number}", LOCK_SECONDS), START_SECONDS, lambda _: None, needs=resources_of(pipeline))
        except ToolError as exc:
            if isinstance(exc, DeviceBusy):
                tell_waiting(config, number, resources_of(pipeline))
            text = f"waiting: {exc}"
            return lambda: text  # keeps the label, so the next start tries again
    try:
        register(number, NEEDS_AGENT, INTERRUPTED)  # what GitHub gets if this program is stopped now
        change_labels(config, number, REPEAT, RUNNING)
        short = NEEDS_AGENT, INTERRUPTED
        try:
            started = datetime.now().astimezone()
            reports, job = repeat_pipeline(config, pipeline, repeat, number, interval)
            short = not_answered(reports, job)
            with suppress(ToolError):  # the full answer follows
                register(number, *short)  # publishing takes minutes, and the tests are over
            release(pipeline.device)  # the board is not needed for the report
            tested = datetime.now().astimezone()
            wait = publish_result(pipeline, job, reports, number)
        except DeviceBusy as exc:
            change_labels(config, number, RUNNING, REPEAT)
            register(number, "")
            text = f"waiting: {exc}"
            return lambda: text
        except (ToolError, OSError) as exc:
            print(f"#{number}: {exc}", file=sys.stderr)
            return lambda: _deliver(config, number, *short)
    finally:
        release(pipeline.device)

    # From here on nothing may release the board: the next request can have it.
    return lambda: _answer(config, number, labels, pipeline, job, reports, wait, (received, started, tested), short)


def _answer(
    config: IssuesConfig, number: int, labels: set[str], pipeline: PipelineConfig, job: ResultFolder, reports: list[PipelineReport],
    wait: Callable[[], Links], times: tuple[datetime | None, datetime, datetime], short: tuple[str, str],
) -> str:
    try:
        links = wait()
        text = write_comment(pipeline, job, reports, Times(*times, datetime.now().astimezone()), links, labels)
        details = ""
        if failures := describe_problems(reports):
            details = f"\n## Failures\n\n```text\n{failures}\n```\n"
            summary = summarize_issue(number, failures, job.path.name if job.path else "")
            details += f"\n## Summary by the local LLM (unverified)\n\n```text\n{summary}\n```\n"
        if results := load_result_dir():
            folder = results / job.folder / "reports"
            folder.mkdir(parents=True, exist_ok=True)
            name = f"{datetime.now():%Y%m%d-%H%M%S}-issue-{number}.md"
            (folder / name).write_text(text + details, encoding="utf-8")
            text += f"\nFull report: `result/{job.folder}/reports/{name}` on the development server.\n"
        if config.publish_details:
            text += redact(details)[:50_000]
    except (ToolError, OSError) as exc:
        print(f"#{number}: {exc}", file=sys.stderr)
        return _deliver(config, number, *short)
    return _deliver(config, number, PASSED if all(report.passed for report in reports) else NEEDS_AGENT, text)


def _deliver(config: IssuesConfig, number: int, result: str, text: str) -> str:
    register(number, result, text)
    try:
        deliver(config, number, result, text)
    except ToolError as exc:
        print(f"#{number}: {exc}", file=sys.stderr)
        return f"{result}, but GitHub was not reached: the next start answers"
    return result


def tell_all_waiting(config: IssuesConfig) -> None:
    """Another start of this program is still busy with an earlier issue. Tell the issues behind it."""
    busy = sorted(int(claim.resource.partition("/")[2]) for claim in main_client().status() if claim.resource.startswith("issue/") and claim.agent == AGENT)
    for number, labels, _ in open_issues(config):
        if number not in busy and is_for_this_server(labels):
            earlier = ", ".join(f"#{other}" for other in busy)
            tell_waiting(config, number, set(), f"earlier requests: {earlier} runs now" if earlier else "earlier requests")


def main() -> int:
    show_command()
    argparse.ArgumentParser(prog=program("lnxdev-mcp-issues"), description="Run the tests and pipelines of the GitHub issues with the label test:start, once. It has no options: cron starts it every 10 minutes, and lnxdev-cli issues at once.").parse_args()
    try:
        config = load_issues_config()
        # Only one runner at a time, even if cron starts the next one early.
        try:
            locks.acquire(f"runner/{AGENT}", AGENT, "issues", 7 * 86400)
        except DeviceBusy as exc:
            print(exc, file=sys.stderr)
            tell_all_waiting(config)
            return 0
        deliver_open(config)
        try:
            patch_approval.decide(config, lambda patch_id: select_retest(config, f"{PATCH_PREFIX}{patch_id}"))
        except ToolError as exc:  # such as a wrong setting in [patches]: the requests are answered all the same
            print(f"No patch was approved: {exc}", file=sys.stderr)
        problems = []

        def answer(number: int, finish: Callable[[], str]) -> None:
            try:
                print(f"#{number}: {finish()}", flush=True)
            except Exception as exc:  # the other requests go on
                problems.append(number)
                print(f"#{number}: not answered: {exc}", file=sys.stderr, flush=True)

        # The runs come one after another. The answers wait for their pages meanwhile, and the end waits for all answers.
        with ThreadPoolExecutor(ANSWERS_AT_ONCE) as answers:
            for number, labels, received in open_issues(config):
                if is_for_this_server(labels):
                    answers.submit(answer, number, start(config, number, labels, received))
        if problems:
            return 1
    except ToolError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
