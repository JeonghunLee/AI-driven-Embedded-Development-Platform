"""Ask the owner of the repository on GitHub about the patches of its issues, and read the answer.

Each patch has an issue: the one that has found its bug, or one that the server opens for it. The owner approves it there
with a label, or in a terminal of the server, see patch_cli.py: the first answer counts. The issue runner calls decide()
at each start.

GitHub says who has added a label, and when. It only counts from the owner, and only after the question.
"""

import json
import sys
import urllib.request
from collections.abc import Callable, Sequence
from datetime import datetime, timezone

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import IssuesConfig, PipelineConfig, has_db_branch, load_db_branch_config, load_patches_config, load_result_dir
from pipeline_runner import db_branch, github
from main_mcp.locks import DeviceBusy
from pipeline_runner.bugs import Patch, Records, open_records
from pipeline_runner.patch_merge import can_merge, describe_merge, merge, merged_by_hand
from pipeline_runner.patch_run import describe, follow

PROPOSED, APPROVED, REJECTED, VERIFIED = "patch:proposed", "patch:approved", "patch:rejected", "patch:verified"
MERGE, MERGED = "patch:merge", "patch:merged"  # the owner asks for it, the server has done it
FAILED, PASSED = "test:failed", "test:passed"
LABELS = {"proposed": PROPOSED, "approved": APPROVED, "verified": VERIFIED, "rejected": REJECTED, "merged": MERGED}  # of an issue with several patches: the first one that fits
IN_TERMINAL = {
    "approved": "It was approved in a terminal of the server. That answer came first, so a label here changes nothing. The result follows.",
    "verified": "It was approved in a terminal of the server. The server has applied it, and all its tests have passed.",
    "merged": "It was merged in a terminal of the server, after its test has passed again.",
    "merged_git": "It was merged with Git, for example in VS Code or with a pull request. The joined source is not tested by the server yet: lnxdev-cli patch merge does it.",
    "not verified": "It was approved in a terminal of the server, but its tests have not all passed. An analysis is needed.",
    "rejected": "It was refused in a terminal of the server. That answer came first, so a label here changes nothing.",
}  # fmt: skip
UNREACHED = (ToolError, OSError, ValueError, KeyError, TypeError, AttributeError)
OWNER = "the owner of the repository on GitHub"
WAIT_SECONDS = 600  # for the board; after it, the next start of the issue runner goes on
MOST_PAGES = 10  # of the events of an issue, 100 each


def automatic(issue: int | None) -> bool:
    """Tell whether a patch is approved without asking. issue is the one that has found its bug."""
    config = load_patches_config()
    return (config.approval_issue if issue else config.approval_local) == "auto"


def decide(config: IssuesConfig, test_of: Callable[[str], PipelineConfig]) -> None:
    """Ask about each new patch in its issue, take over the answers of the owner, and apply and test what is approved. test_of returns the job that an issue may start for a patch."""
    if load_result_dir() is None:
        return
    records, issues = open_records(), {}
    waiting = [patch for patch in records.patches() if patch.state == "proposed" and not automatic(patch.issue)]
    if any(not patch.asked for patch in waiting):
        _publish()  # the question has links to the bug, the analysis, and the change
    for patch in waiting:
        try:
            issues.setdefault(issue_of(patch) or _open(config, records, patch), []).append(patch)
        except UNREACHED as exc:
            print(f"{patch.patch_id} has no issue yet: {exc}", file=sys.stderr, flush=True)
    for number, patches in sorted(issues.items()):
        try:
            print(f"#{number}: {_ask(config, records, number, patches) if any(not patch.asked for patch in patches) else _answer(config, records, number, patches)}", flush=True)
        except UNREACHED as exc:  # also an unknown answer of GitHub: the other issues go on, and this one again at the next start
            print(f"#{number}: the approval waits: {exc}", file=sys.stderr, flush=True)
    _show(config, records)
    for patch in records.patches():  # also those of an earlier start that found the board in use
        if patch.state == "approved" and patch.approved_in == "issue" and not patch.followed:
            _follow(config, records, patch, test_of)
    merged_by_hand(records)
    _show(config, records)
    _merge(config, records)


def issue_of(patch: Patch) -> int | None:
    return patch.issue or patch.shown_in


def _open(config: IssuesConfig, records: Records, patch: Patch) -> int:
    """Open an issue for a patch that has none. Its title is no request, so it starts nothing."""
    title = f"[PATCH] {patch.patch_id}" + (f" on {load_db_branch_config().server}" if has_db_branch() else "")  # each server counts its patches itself
    if not (number := _opened(config, title)):
        body = f"A test on the server has found the bug {patch.bug_id}, and an AI agent proposes the patch {patch.patch_id}. The question follows as a comment.\n"
        github.call("issue_write", config.repository, method="create", title=title, body=body)
        if not (number := _opened(config, title)):
            raise ToolError("GitHub does not show the new issue yet.")
    records.shown_in(patch.patch_id, number)
    return number


def _opened(config: IssuesConfig, title: str) -> int | None:
    """Return the issue with this title, also one of an earlier start that was interrupted: a patch never gets two."""
    owner = config.repository.partition("/")[0].casefold()
    answer = github.call("list_issues", config.repository, fields=["number", "title", "user"], perPage=100)  # also a closed one
    return next((int(issue["number"]) for issue in answer["issues"] if issue.get("title") == title and str((issue.get("user") or {}).get("login", "")).casefold() == owner), None)


def _progress(patch: Patch) -> str:
    if patch.merged_into:
        return "merged"
    return "not verified" if patch.state == "approved" and patch.followed else patch.state


def _show(config: IssuesConfig, records: Records) -> None:
    """Bring the label of each issue to the state of its patches, and tell there what was decided in a terminal."""
    issues = {}
    for patch in records.patches():
        if issue_of(patch) and patch.asked:
            issues.setdefault(issue_of(patch), []).append(patch)
    for number, patches in sorted(issues.items()):
        news = [patch for patch in patches if patch.state != "proposed" and patch.told != _progress(patch)]
        if not news:
            continue
        try:
            _labels(config, number, _label_of(patches))
            for patch in news:  # after the labels, and kept one by one: no comment comes twice
                if patch.merged_in == "git" or (patch.merged_in or patch.approved_in) == "terminal" or (patch.state == "rejected" and not patch.approved_in):
                    question = _ask_merge(records, patch)
                    comment = IN_TERMINAL["merged_git"] if patch.merged_in == "git" else IN_TERMINAL[_progress(patch)]
                    github.call("add_issue_comment", config.repository, issue_number=number, body=f"# {_progress(patch).capitalize()}: {patch.patch_id}\n\n{comment}\n{question}")
                    if question:
                        records.merge_asked(patch.patch_id, _now())
                records.told({patch.patch_id: _progress(patch)})
        except UNREACHED as exc:
            print(f"#{number}: GitHub was not reached: {exc}", file=sys.stderr, flush=True)


def _follow(config: IssuesConfig, records: Records, patch: Patch, test_of: Callable[[str], PipelineConfig]) -> None:
    """Apply and test an approved patch, and answer in its issue."""
    number, name = issue_of(patch), patch.patch_id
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
        question = _ask_merge(records, records.patch(name))
        github.call("add_issue_comment", config.repository, issue_number=number, body=f"# {title}: {name}\n\n{text}\n{question}")
        if question:
            records.merge_asked(name, _now())
    except ToolError as exc:
        print(f"#{number}: GitHub was not reached: {exc}", file=sys.stderr, flush=True)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _label_of(patches: list[Patch]) -> str:
    """Return the label of an issue: that of the first step which one of its patches still has to do."""
    states = {"merged" if patch.merged_into else patch.state for patch in patches}
    return next(label for state, label in LABELS.items() if state in states)


def _ask_merge(records: Records, patch: Patch) -> str:
    """Return the question about the merge of a verified patch, or "" when the server cannot merge it."""
    if not can_merge(records, patch):
        return ""
    try:
        text = describe_merge(records, patch)
    except ToolError as exc:  # such as a pipeline that does not exist any more
        print(f"{patch.patch_id} cannot be merged by the server: {exc}", file=sys.stderr, flush=True)
        return ""
    return (
        f"\n## Merge it?\n\n{text}\n\n**To merge it, add the label `{MERGE}`.** Only the label of the owner of this repository counts, and only after this comment. "
        f"**An AI agent never adds it.** Or in a terminal of the server: `lnxdev-cli patch merge`.\n"
    )


def _merge(config: IssuesConfig, records: Records) -> None:
    """Merge the patches of each issue in which the owner has asked for it with a label."""
    issues: dict[int, list[Patch]] = {}
    for patch in records.patches():
        if patch.merge_asked and issue_of(patch) and can_merge(records, patch):
            issues.setdefault(issue_of(patch), []).append(patch)
    if not issues:
        return
    try:
        answer = github.call("list_issues", config.repository, state="OPEN", labels=[MERGE], fields=["number"], perPage=100)
        wanted = {int(issue["number"]) for issue in answer["issues"]} & {*issues}
    except UNREACHED as exc:
        print(f"The merges wait, GitHub was not reached: {exc}", file=sys.stderr, flush=True)
        return
    for number in sorted(wanted):
        try:
            _merge_in(config, records, number, issues[number])
        except UNREACHED as exc:
            print(f"#{number}: the merge waits: {exc}", file=sys.stderr, flush=True)


def _merge_in(config: IssuesConfig, records: Records, number: int, patches: list[Patch]) -> None:
    """Merge the patches of one issue, and answer there. The reason of a failure can be internal, so it stays on the server."""
    def answer(text: str) -> None:
        github.call("add_issue_comment", config.repository, issue_number=number, body=text)

    if problem := _wrong_label(config, number, MERGE, max(patch.merge_asked for patch in patches)):
        _labels(config, number, _label_of(patches), answered=True)
        answer(f"# Not merged: {_names(patches)}\n\n{problem}\n")
        return
    for name in [patch.patch_id for patch in patches]:
        try:
            done = merge(records, name, OWNER, "issue", WAIT_SECONDS, lambda text: print(f"#{number}: {text}", flush=True))
            text = done.text if done.passed else f"Its test has failed in `{done.run_id}` together with the present source. An analysis is needed."
        except DeviceBusy as exc:  # the label stays, so the next start goes on
            print(f"#{number}: {name} waits: {exc}", flush=True)
            return
        except (ToolError, OSError) as exc:
            done, text = None, f"The server could not do it by itself. The reason is in `lnxdev-cli patch show {name}` on the server."
            records.not_merged(name, " ".join(str(exc).split())[:300])
            print(f"#{number}: {name}: {exc}", file=sys.stderr, flush=True)
        if done and done.passed:
            records.told({name: "merged"})
            answer(f"# Merged: {name}\n\n{text}\n")
        else:
            answer(f"# Not merged: {name}\n\n{text} The branch is as it was, and the patch stays verified. Add the label `{MERGE}` again to try it once more.\n")
            records.merge_asked(name, _now())
    _labels(config, number, _label_of([patch for patch in records.patches() if issue_of(patch) == number]), answered=True)


def _publish() -> None:
    if not has_db_branch():
        return
    try:
        db_branch.publish_server()
    except Exception as exc:  # the patch can also be read on the server
        print(f"The patches are not on GitHub yet: {exc}", file=sys.stderr)


def _ask(config: IssuesConfig, records: Records, number: int, patches: list[Patch]) -> str:
    """Remove an earlier answer first: it was for another patch."""
    _labels(config, number, PROPOSED, patches)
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
        "Only the label of the owner of this repository counts, and only after this comment. The server reads it at its next look at the issues. **An AI agent never adds it.**", "",
        f"**Or in a terminal of the server:** `lnxdev-cli patch approve {' '.join(patch.patch_id for patch in patches)}`. The first answer counts.",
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
    records.told({patch.patch_id: state for patch in patches})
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


def _labels(config: IssuesConfig, number: int, wanted: str, patches: Sequence[Patch] = (), answered: bool = False) -> None:
    """Give the issue one label about the state of its patch, and keep all others. The list of the issues shows the names of the patches.

    They are not PATCH_ID:<PATCH_ID>: that asks for a test, and an issue asks for one thing.
    """
    old = {label["name"] for label in github.call("issue_read", config.repository, method="get_labels", issue_number=number)["labels"]}
    new = old - {PROPOSED, APPROVED, REJECTED, VERIFIED, MERGED, *([MERGE] if answered else [])} | {wanted, *(f"patch:{patch.patch_id}" for patch in patches)}
    if wanted in (VERIFIED, MERGED) and FAILED in new:
        new = new - {FAILED} | {PASSED}
    if new != old:
        github.call("issue_write", config.repository, method="update", issue_number=number, labels=sorted(new))


def _names(patches: list[Patch]) -> str:
    return ", ".join(patch.patch_id for patch in patches)
