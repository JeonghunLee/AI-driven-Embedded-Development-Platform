"""Ask the owner of the repository on GitHub about the patches of its issues, and read the answer.

A patch for a bug that a GitHub issue has found is approved in this issue, with a label. All others are approved in a
terminal of the server, see patch_cli.py. The issue runner calls decide() at each start.

GitHub says who has added a label, and when. It only counts from the owner, and only after the question.
"""

import json
import sys
import urllib.request
from collections.abc import Callable
from datetime import datetime, timezone

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import IssuesConfig, PipelineConfig, has_db_branch, load_db_branch_config, load_issues_config, load_patches_config, load_result_dir
from pipeline_runner import db_branch, github
from main_mcp.locks import DeviceBusy
from pipeline_runner.bugs import Patch, Records, open_records
from pipeline_runner.patch_run import describe, follow

PROPOSED, APPROVED, REJECTED = "patch:proposed", "patch:approved", "patch:rejected"
OWNER = "the owner of the repository on GitHub"
WAIT_SECONDS = 600  # for the board; after it, the next start of the issue runner goes on
MOST_PAGES = 10  # of the events of an issue, 100 each


def place_of(issue: int | None) -> str:
    """Return where a patch is approved: "auto", "issue", or "terminal". Without [issues], nobody would read the label."""
    config = load_patches_config()
    if issue:
        if config.approval_issue == "auto":
            return "auto"
        try:
            load_issues_config()
            return "issue"
        except ToolError:
            return "terminal"
    return "auto" if config.approval_local == "auto" else "terminal"


def decide(config: IssuesConfig, test_of: Callable[[str], PipelineConfig]) -> None:
    """Ask about each new patch in its issue, take over the answers of the owner, and apply and test what is approved. test_of returns the job that an issue may start for a patch."""
    if load_result_dir() is None or load_patches_config().approval_issue != "ask":
        return
    records, issues = open_records(), {}
    for patch in records.patches():
        if patch.state == "proposed" and patch.issue:
            issues.setdefault(patch.issue, []).append(patch)
    if any(not patch.asked for patches in issues.values() for patch in patches):
        _publish()  # the question has links to the bug, the analysis, and the change
    for number, patches in sorted(issues.items()):
        try:
            print(f"#{number}: {_ask(config, records, number, patches) if any(not patch.asked for patch in patches) else _answer(config, records, number, patches)}", flush=True)
        except (ToolError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:  # also an unknown answer of GitHub: the other issues go on, and this one again at the next start
            print(f"#{number}: the approval waits: {exc}", file=sys.stderr, flush=True)
    for patch in records.patches():  # also those of an earlier start that found the board in use
        if patch.state == "approved" and patch.approved_in == "issue" and not patch.followed:
            _follow(config, records, patch, test_of)


def _follow(config: IssuesConfig, records: Records, patch: Patch, test_of: Callable[[str], PipelineConfig]) -> None:
    """Apply and test an approved patch, and answer in its issue."""
    number, name = patch.issue, patch.patch_id
    try:
        done = follow(records, name, test_of(name), WAIT_SECONDS, lambda text: print(f"#{number}: {text}", flush=True))
        title, text = ("Verified" if done.passed else "Not verified"), done.text if done.passed else f"The tests of {patch.bug_id} have not all passed in `{done.run_id}`. An analysis is needed."
    except DeviceBusy as exc:
        print(f"#{number}: {name} waits: {exc}", flush=True)
        return
    except (ToolError, OSError) as exc:  # the reason can be internal, so it stays on the server
        records.followed(name, f"not applied and tested: {' '.join(str(exc).split())[:300]}")
        print(f"#{number}: {name}: {exc}", file=sys.stderr, flush=True)
        title, text = "Not tested", f"The server could not do it by itself. The reason is in `lnxdev-cli patch show {name}` on the server."
    try:
        github.call("add_issue_comment", config.repository, issue_number=number, body=f"# {title}: {name}\n\n{text}\n")
    except ToolError as exc:
        print(f"#{number}: GitHub was not reached: {exc}", file=sys.stderr, flush=True)


def _publish() -> None:
    if not has_db_branch():
        return
    try:
        db_branch.publish_server()
    except Exception as exc:  # the patch can also be read on the server
        print(f"The patches are not on GitHub yet: {exc}", file=sys.stderr)


def _ask(config: IssuesConfig, records: Records, number: int, patches: list[Patch]) -> str:
    """Remove an earlier answer first: it was for another patch."""
    _labels(config, number, PROPOSED)
    github.call("add_issue_comment", config.repository, issue_number=number, body=question(patches, [describe(records, patch) for patch in patches]))
    records.asked([patch.patch_id for patch in patches], datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return f"asked about {_names(patches)}"


def question(patches: list[Patch], steps: list[str]) -> str:
    """Return the comment. The texts of a bug can be internal, so it only has the IDs, and links to what is published."""
    site, server = "", ""
    if has_db_branch():
        settings = load_db_branch_config()
        site, server = settings.site, settings.server
    lines = [f"# Your approval is needed: {_names(patches)}", "", "| PATCH_ID | BUG_ID | Read it |", "|---|---|---|"]
    for patch in patches:
        page = f"{site}/tests/{server}/patches/{patch.patch_id}"
        read = f"[Bug, analysis, and change]({page}.html), after some minutes" if site else f"On the server: `lnxdev-cli patch show {patch.patch_id}`"
        lines.append(f"| **{patch.patch_id}** | {patch.bug_id} | {read} |")
    lines += ["", "**After a yes:**", "", *(f"- {patch.patch_id}: {step}" for patch, step in zip(patches, steps))]
    lines += [
        "", "| Your answer | Label |", "|---|---|", f"| **Yes**, the server may change the source | `{APPROVED}` |", f"| **No** | `{REJECTED}` |", "",
        "Only the label of the owner of this repository counts, and only after this comment. The server reads it at its next look at the issues. **An AI agent never adds it.**",
    ]  # fmt: skip
    return "\n".join(lines) + "\n"


def _answer(config: IssuesConfig, records: Records, number: int, patches: list[Patch]) -> str:
    labels = {label["name"] for label in github.call("issue_read", config.repository, method="get_labels", issue_number=number)["labels"]} & {APPROVED, REJECTED}
    if not labels:
        return f"waits for the approval of {_names(patches)}"
    problem = f"The issue has both labels, `{APPROVED}` and `{REJECTED}`." if len(labels) > 1 else ""
    if not problem:
        problem = _wrong_label(config, number, *labels, max(patch.asked for patch in patches))
    if problem:
        _labels(config, number, PROPOSED)
        github.call("add_issue_comment", config.repository, issue_number=number, body=f"# Not approved: {_names(patches)}\n\n{problem} The patch still waits.\n")
        return f"not approved: {problem}"
    [label] = labels
    state = "approved" if label == APPROVED else "rejected"
    for patch in patches:
        records.update_patch(patch.patch_id, state, f"with the label {label} in GitHub issue #{number}", "", "", OWNER, "issue")
    _labels(config, number, label)
    then = "The server applies it now, and runs the test of the bug again. The result follows here." if state == "approved" else "The source stays as it is."
    github.call("add_issue_comment", config.repository, issue_number=number, body=f"# {state.capitalize()}: {_names(patches)}\n\n{then}\n")
    return f"{_names(patches)} {state}"


def _wrong_label(config: IssuesConfig, number: int, label: str, asked: str) -> str:
    """Return why a label does not count, or ""."""
    events = [event for event in label_events(config.repository, number) if event.get("event") == "labeled" and (event.get("label") or {}).get("name") == label]
    if not events:
        raise ToolError(f"GitHub does not say yet who has added {label}.")
    last = events[-1]
    if str((last.get("actor") or {}).get("login", "")).casefold() != config.repository.partition("/")[0].casefold():
        return f"Only the owner of this repository can add the label `{label}`."
    if datetime.fromisoformat(last["created_at"]) < datetime.fromisoformat(asked):
        return f"The label `{label}` is older than the question."
    return ""


def label_events(repository: str, number: int) -> list[dict]:
    """Return what has happened to an issue, the newest last. The GitHub MCP has no tool for it."""
    token, events = github.read_token(), []
    headers = {"Accept": "application/vnd.github+json"} | ({"Authorization": f"Bearer {token}"} if token else {})
    for page in range(1, MOST_PAGES + 1):
        address = f"https://api.github.com/repos/{repository}/issues/{number}/events?per_page=100&page={page}"
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers=headers), timeout=30) as response:
                found = json.loads(response.read())
        except (OSError, ValueError) as exc:
            raise ToolError(f"GitHub does not say who has added the label: {exc}") from exc
        events += found
        if len(found) < 100:
            return events
    raise ToolError(f"Issue #{number} has too many events.")  # the newest ones are missing, so nothing is certain


def _labels(config: IssuesConfig, number: int, wanted: str) -> None:
    """Give the issue one label about its patch, and keep all others."""
    old = {label["name"] for label in github.call("issue_read", config.repository, method="get_labels", issue_number=number)["labels"]}
    if (new := old - {PROPOSED, APPROVED, REJECTED} | {wanted}) != old:
        github.call("issue_write", config.repository, method="update", issue_number=number, labels=sorted(new))


def _names(patches: list[Patch]) -> str:
    return ", ".join(patch.patch_id for patch in patches)
