"""Decide about the patches that AI agents propose: lnxdev-cli patch

    lnxdev-cli patch list                               # the patches that wait for you
    lnxdev-cli patch show    PT-UART-001                # the bug, its cause, and the change
    lnxdev-cli patch approve PT-UART-001                # shows the change and asks; then the server applies and tests it
    lnxdev-cli patch approve PT-UART-001 PT-UART-002    # asks about all of them first
    lnxdev-cli patch apply   PT-UART-001                # apply and test an approved patch again, such as after an interruption
    lnxdev-cli patch reject  PT-UART-001 "Too slow"
    lnxdev-cli patch changes                            # what is changed in the source now
    lnxdev-cli patch changes CI-HELLO-001 --since 6a48ae7   # what is in the newest build, and new after an earlier one

A patch of a GitHub issue is approved in this issue, with the label patch:approved.
An AI agent cannot approve its own patch, unless [patches] of server.toml has "auto" for this kind.
"""

import argparse
import signal
import sys
from contextlib import suppress

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_patches_config
from main_mcp.process_name import program, show_command
from pipeline_runner.bugs import Patch, Records, open_records
from pipeline_runner.patch_approval import APPROVED, place_of
from pipeline_runner.patch_run import describe as describe_steps, follow
from pipeline_runner.pipeline_cli import start_command
from sub_mcp.patch.source_changes import as_text, source_changes

USER = "the user in a terminal"
WAIT_SECONDS = 4 * 3600  # for a board or project in use


def describe(patch: Patch, commit: str = "", branch: str = "") -> str:
    """Return what a person needs to decide. commit and branch are those with the bug."""
    tests = ", ".join(f"{test['test_id']} {test['before']}" for test in patch.tests)
    return "\n".join([
        f"{patch.patch_id} for {patch.bug_id}: {patch.state}",
        f"  Project:    {patch.project or '-'}",
        *([f"  Branch:     {branch}"] if branch else []),
        *([f"  Commit:     {commit[:12]}"] if commit else []),
        f"  Bug:        {patch.bug}",
        f"  Test:       {tests}",
        f"  Root cause: {patch.root_cause}",
        f"  Source:     {', '.join(patch.references)}",
        f"  Fix:        {patch.summary}",
        f"  By:         {patch.proposed_by}",
        "",
        patch.diff.rstrip(),
    ])  # fmt: skip


def approve(records: Records, name: str) -> str:
    patch = records.patch(name)
    if patch.state != "proposed":
        raise ToolError(f"{name} is {patch.state}, so there is nothing to approve.")
    if place_of(patch.issue) == "issue":
        raise ToolError(f"{name} belongs to GitHub issue #{patch.issue}, so you approve it there: add the label {APPROVED}. In a terminal, only patches without an issue are approved.")
    if not sys.stdin.isatty():
        raise ToolError("Only a person can approve a patch, in a terminal. An AI agent shows the patch to the user and waits.")
    print(describe(patch, *records.source_of(patch)))
    print(f"\n{describe_steps(records, patch)}\nApprove {name}? [y/n] ", end="", flush=True)
    if sys.stdin.readline().strip().lower() not in ("y", "yes"):  # only Enter approves nothing
        raise ToolError("Not approved. The patch still waits; refuse it with: lnxdev-cli patch reject")
    if records.patch(name).diff != patch.diff:
        raise ToolError(f"{name} has changed meanwhile. Look at it again.")
    records.update_patch(name, "approved", "", "", "", USER, "terminal")
    return f"{name} is approved."


def approve_all(records: Records, names: list[str]) -> list[str]:
    """Ask about every patch, and return those that were approved."""
    approved = []
    for name in dict.fromkeys(names):
        try:
            print(approve(records, name))
            approved.append(name)
        except ToolError as exc:
            print(exc, file=sys.stderr)
    return approved


def _tell(text: str) -> None:
    with suppress(OSError):  # somebody has closed the terminal
        print(text, flush=True)


def apply_all(records: Records, names: list[str], publish: bool) -> int:
    """Apply and test one patch after another. It goes on when the terminal is closed."""
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    failed = 0
    for name in names:
        _tell(f"\n== {name}")
        try:
            done = follow(records, name, None, WAIT_SECONDS, _tell, publish)
            failed += not done.passed
            _tell(done.text)
        except (ToolError, OSError) as exc:
            failed += 1
            _tell(f"{name} was not tested, and stays approved: {exc}\nTo try it again: lnxdev-cli patch apply {name}")
    return 1 if failed else 0


def main() -> int:
    show_command()
    parser = argparse.ArgumentParser(prog=program("lnxdev-patch"), description="Decide about the patches that AI agents propose.")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list", help="the patches that wait for you or for their test").add_argument("--all", action="store_true", help="also the verified and rejected ones")
    for action, text in (("show", "the bug, its cause, and the change"), ("approve", "show the change and ask, then apply and test it; needs a terminal"), ("apply", "apply and test an approved patch again"), ("reject", "refuse it; it stays in the records")):
        command = actions.add_parser(action, help=text)
        if action in ("approve", "apply"):
            command.add_argument("patch_ids", metavar="PATCH_ID", nargs="+")
            command.add_argument("--publish", action=argparse.BooleanOptionalAction, default=True, help="send the result to the DB Branch, which can be public (default: send it)")
        else:
            command.add_argument("patch_id", metavar="PATCH_ID")
        if action == "reject":
            command.add_argument("reason", help="why, so that nobody proposes it again")
    command = actions.add_parser("changes", help="which commit, patches, and other changes are in a build, or in the source now")
    command.add_argument("build", nargs="?", default="", metavar="CI_ID[@BUILD]", help="a kept build; without @BUILD the newest one (default: the source as it is now)")
    command.add_argument("-s", "--since", default="", metavar="BUILD", help="also the commits and files after this earlier build or commit (default: not listed)")
    command.add_argument("-p", "--project", default="", metavar="NAME", help="the source of this folder in target_projects, without a build (default: project in server.toml)")
    command.add_argument("-d", "--diff", action="store_true", help="also print the change that is not committed (default: only the files)")
    arguments = parser.parse_args()
    try:
        if arguments.action == "changes":
            ci_id, _, build = arguments.build.partition("@")
            print(as_text(source_changes(ci_id, build or None, arguments.since, arguments.diff, arguments.project)))
            return 0
        records = open_records()
        if arguments.action == "list":
            patches = [patch for patch in records.patches() if arguments.all or patch.state in ("proposed", "approved")]
            for patch in patches:
                print(f"{patch.patch_id}  {patch.state:<9} {patch.bug_id}  {f"issue #{patch.issue}" if patch.issue else "local":<11} {patch.project + ": " if patch.project else ""}{patch.summary}")
            config = load_patches_config()
            print(f'{len(patches) or "No"} patches. In [patches] of server.toml: approval_issue = "{config.approval_issue}", approval_local = "{config.approval_local}".')
        elif arguments.action == "show":
            patch = records.patch(arguments.patch_id)
            print(describe(patch, *records.source_of(patch)))
        elif arguments.action == "approve":
            approved = approve_all(records, arguments.patch_ids)
            missing = len({*arguments.patch_ids}) > len(approved)
            return start_command(lambda: apply_all(records, approved, arguments.publish)) or int(missing)
        elif arguments.action == "apply":
            return start_command(lambda: apply_all(records, arguments.patch_ids, arguments.publish))
        else:
            records.update_patch(arguments.patch_id, "rejected", arguments.reason, "", "", USER)
            print(f"{arguments.patch_id} is rejected.")
    except ToolError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
