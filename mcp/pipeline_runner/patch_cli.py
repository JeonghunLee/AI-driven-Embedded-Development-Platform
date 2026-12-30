"""Decide about the patches that AI agents propose: lnxdev-cli patch

    lnxdev-cli patch list                               # the patches that wait for you
    lnxdev-cli patch show    PT-UART-001                # the bug, its cause, and the change
    lnxdev-cli patch approve PT-UART-001                # shows the change and asks; needs a terminal
    lnxdev-cli patch reject  PT-UART-001 "Too slow"
    lnxdev-cli patch changes                            # what is changed in the source now
    lnxdev-cli patch changes CI-HELLO-001 --since 6a48ae7   # what is in the newest build, and new after an earlier one

An AI agent cannot approve its own patch, unless approval = "auto" is set in [patches] of server.toml.
"""

import argparse
import sys

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_patches_config
from main_mcp.process_name import program, show_command
from pipeline_runner.bugs import Patch, Records, open_records
from sub_mcp.patch.source_changes import as_text, source_changes

USER = "the user in a terminal"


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
    if not sys.stdin.isatty():
        raise ToolError("Only a person can approve a patch, in a terminal. An AI agent shows the patch to the user and waits.")
    print(describe(patch, *records.source_of(patch)))
    print(f"\nThe AI agent may then change the source. Approve {name}? [y/n] ", end="", flush=True)
    if sys.stdin.readline().strip().lower() not in ("y", "yes"):  # only Enter approves nothing
        raise ToolError("Not approved. The patch still waits; refuse it with: lnxdev-cli patch reject")
    if records.patch(name).diff != patch.diff:
        raise ToolError(f"{name} has changed meanwhile. Look at it again.")
    records.update_patch(name, "approved", "", "", "", USER)
    return f"{name} is approved. The AI agent can apply it now."


def main() -> int:
    show_command()
    parser = argparse.ArgumentParser(prog=program("lnxdev-patch"), description="Decide about the patches that AI agents propose.")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list", help="the patches that wait for you or for their test").add_argument("--all", action="store_true", help="also the verified and rejected ones")
    for action, text in (("show", "the bug, its cause, and the change"), ("approve", "show the change and ask; needs a terminal"), ("reject", "refuse it; it stays in the records")):
        command = actions.add_parser(action, help=text)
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
                print(f"{patch.patch_id}  {patch.state:<9} {patch.bug_id}  {patch.project + ": " if patch.project else ""}{patch.summary}")
            print(f'{len(patches) or "No"} patches. approval = "{load_patches_config().approval}" in [patches] of server.toml.')
        elif arguments.action == "show":
            patch = records.patch(arguments.patch_id)
            print(describe(patch, *records.source_of(patch)))
        elif arguments.action == "approve":
            print(approve(records, arguments.patch_id))
        else:
            records.update_patch(arguments.patch_id, "rejected", arguments.reason, "", "", USER)
            print(f"{arguments.patch_id} is rejected.")
    except ToolError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
