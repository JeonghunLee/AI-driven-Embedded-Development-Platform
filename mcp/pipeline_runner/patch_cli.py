"""Decide about the patches that AI agents propose: lnxdev-cli patch

    lnxdev-cli patch approve                            # choose the project, then y or n for each patch that waits
    lnxdev-cli patch approve BD-ESP32                   # the same for the project of this board, or for the name of a project
    lnxdev-cli patch merge                              # choose the project, then y or n for each verified patch; the server tests it again, and merges it
    lnxdev-cli patch list                               # the patches that wait for you
    lnxdev-cli patch list --all                         # every patch of every project
    lnxdev-cli patch list --target                      # choose the project, then all of its patches; or: patch list BD-ESP32
    lnxdev-cli patch show    PT-UART-001                # the bug, its cause, and the change
    lnxdev-cli patch approve PT-UART-001                # shows the change and asks; then the server applies and tests it
    lnxdev-cli patch approve PT-UART-001 PT-UART-002    # asks about all of them first
    lnxdev-cli patch apply   PT-UART-001                # apply and test an approved patch again, such as after an interruption
    lnxdev-cli patch reject  PT-UART-001 "Too slow"
    lnxdev-cli patch changes                            # what is changed in the source now
    lnxdev-cli patch changes CI-HELLO-001 --since 6a48ae7   # what is in the newest build, and new after an earlier one

Each patch can also be approved in its GitHub issue, with the label patch:approved. The first answer counts.
An AI agent never merges a patch, and cannot approve its own one, unless [patches] of server.toml has "auto" for this kind.
"""

import argparse
import re
import signal
import sys
from collections.abc import Callable
from contextlib import suppress

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import is_board, load_config, load_patches_config, sources_of_board
from main_mcp.process_name import program, show_command
from pipeline_runner.bugs import Patch, Records, open_records
from pipeline_runner.patch_merge import can_merge, describe_merge, merge, merged_by_hand, needs_test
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


def boards_of(project: str) -> list[str]:
    """The boards that the source of a project is built for."""
    return [name for name, entry in load_config().devices.items() if is_board(entry) and project in [folder.name for folder in sources_of_board(name)]]


def patches_of(records: Records, name: str) -> list[Patch]:
    """The patches of a PATCH_ID, a project, or the projects of a board, in every state."""
    if re.fullmatch(r"PT-[A-Z0-9_]+-\d{3}", name):
        return [records.patch(name)]
    patches, devices = records.patches(), load_config().devices
    projects = [folder.name for folder in sources_of_board(name)] if name in devices else [name]
    if name not in devices and name not in [patch.project for patch in patches]:
        raise ToolError(f"{name} is no PATCH_ID, no project with patches, and no board. Projects: {', '.join(sorted({patch.project for patch in patches if patch.project})) or 'none'}.")
    return [patch for patch in patches if patch.project in projects]


def mergeable(patches: list[Patch]) -> str:
    verb = "can be merged or tested" if any(needs_test(patch) for patch in patches) else "can be merged"
    return f"{len(patches) or 'no'} patch{'es' if len(patches) > 1 else ''} {verb}"


def waits(patches: list[Patch]) -> str:
    count = sum(patch.state == "proposed" for patch in patches)
    return f"{count or 'no'} patch{'es' if count > 1 else ''} wait{'' if count > 1 else 's'} for you"


def by_project(patches: list[Patch]) -> dict[str, list[Patch]]:
    groups: dict[str, list[Patch]] = {}
    for patch in patches:
        groups.setdefault(patch.project, []).append(patch)
    return groups


def choose(patches: list[Patch], count: Callable[[list[Patch]], str] = waits) -> list[Patch]:
    """Let the user choose a project by its number, and return its patches. Nobody has to know a PATCH_ID."""
    groups = list(by_project(patches).items())
    if len(groups) < 2:
        return patches
    if not sys.stdin.isatty():
        raise ToolError("Give the project or the board: lnxdev-cli patch list shows them.")
    print("Which target project?\n")
    for number, (project, own) in enumerate(groups, 1):
        print(f"  {number}  {project or 'without a project':<24} {', '.join(boards_of(project)) or 'NoBoard':<40} {count(own)}")
    print("\nNumber: ", end="", flush=True)
    answer = sys.stdin.readline().strip()
    if answer not in [str(number) for number in range(1, len(groups) + 1)]:
        raise ToolError("Nothing is chosen, so nothing is done.")
    return groups[int(answer) - 1][1]


def show_list(patches: list[Patch]) -> None:
    """Print the patches below their project and its boards."""
    for project, own in by_project(patches).items():
        print(f"{project or 'without a project'} ({', '.join(boards_of(project)) or 'NoBoard'}): {waits(own)}")
        for patch in own:
            print(f"  {patch.patch_id}  {'merged' if patch.merged_into else patch.state:<9} {patch.bug_id}  {f'issue #{patch.issue}' if patch.issue else 'local':<11} {patch.summary}")
        print()


def approve(records: Records, name: str) -> str:
    patch = records.patch(name)
    if patch.state != "proposed":
        raise ToolError(f"{name} is {patch.state}, so there is nothing to approve.")
    if not sys.stdin.isatty():
        raise ToolError("Only a person can approve a patch, in a terminal. An AI agent shows the patch to the user and waits.")
    print(describe(patch, *records.source_of(patch)))
    print(f"\n{describe_steps(records, patch)}\nApprove {name}? [y/n] ", end="", flush=True)
    if sys.stdin.readline().strip().lower() not in ("y", "yes"):  # only Enter approves nothing
        raise ToolError("Not approved. The patch still waits; refuse it with: lnxdev-cli patch reject")
    now = records.patch(name)
    if now.state != "proposed":
        raise ToolError(f"{name} is {now.state} already: somebody else has answered first.")
    if now.diff != patch.diff:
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


def ask_merge(records: Records, names: list[str]) -> list[tuple[str, bool]]:
    """Ask about each patch, and return the confirmed names and their test-only choices."""
    yes = []
    for name in dict.fromkeys(names):
        try:
            patch = records.patch(name)
            test_only = needs_test(patch)
            question = "Test" if test_only else "Merge"
            print(f"\n{describe_merge(records, patch)}\n{question} {name}? [y/n] ", end="", flush=True)
            if sys.stdin.readline().strip().lower() in ("y", "yes"):
                yes.append((name, test_only))
        except ToolError as exc:
            print(exc, file=sys.stderr)
    return yes


def merge_all(records: Records, confirmed: list[tuple[str, bool]], publish: bool) -> int:
    """Process one confirmed patch after another, even when the terminal is closed."""
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    failed = 0
    for name, test_only in confirmed:
        _tell(f"\n== {name}")
        try:
            done = merge(records, name, USER, "terminal", WAIT_SECONDS, _tell, publish, test_only=test_only)
            failed += not done.passed
            _tell(done.text)
        except (ToolError, OSError) as exc:
            failed += 1
            outcome = "was not tested" if test_only else "was not merged, and stays verified"
            _tell(f"{name} {outcome}: {exc}")
    return 1 if failed else 0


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
    command = actions.add_parser("list", help="the patches that wait for you or for their test")
    command.add_argument("names", metavar="NAME", nargs="*", help="only those of this project or BOARD_ID, in every state (default: all projects)")
    command.add_argument("--all", action="store_true", help="every patch of every project, also the verified and rejected ones")
    command.add_argument("--target", action="store_true", help="choose a project by its number, and show all of its patches")
    for action, text in (("show", "the bug, its cause, and the change"), ("approve", "show the change and ask, then apply and test it; needs a terminal"), ("merge", "ask, then test a verified patch again together with the branch of its bug, and merge it; needs a terminal"), ("apply", "apply and test an approved patch again"), ("reject", "refuse it; it stays in the records")):
        command = actions.add_parser(action, help=text)
        if action in ("approve", "merge", "apply"):
            if action != "apply":
                command.add_argument("patch_ids", metavar="NAME", nargs="*", help="PATCH_ID, or a project or BOARD_ID for all of its patches (default: choose the project)")
            else:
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
        for name in merged_by_hand(records) if arguments.action in ("list", "merge") else ():
            print(f"{name} was merged with Git.")
        if arguments.action == "list":
            patches = [patch for name in arguments.names for patch in patches_of(records, name)] if arguments.names else records.patches()
            if arguments.target:
                patches = choose(patches)
            elif not arguments.all and not arguments.names:
                patches = [patch for patch in patches if patch.state in ("proposed", "approved")]
            show_list(patches)
            config = load_patches_config()
            print(f'{len(patches) or "No"} patches. In [patches] of server.toml: approval_issue = "{config.approval_issue}", approval_local = "{config.approval_local}".')
        elif arguments.action == "show":
            patch = records.patch(arguments.patch_id)
            print(describe(patch, *records.source_of(patch)))
        elif arguments.action == "approve":
            if not sys.stdin.isatty():
                raise ToolError("Only a person can approve a patch, in a terminal. An AI agent shows the patch to the user and waits.")
            chosen = [name for name in arguments.patch_ids if name.startswith("PT-")]  # named one by one: each must be approved
            groups = [patches_of(records, name) for name in arguments.patch_ids if name not in chosen]
            if not arguments.patch_ids:
                groups = [choose([patch for patch in records.patches() if patch.state == "proposed"])]
            names = [patch.patch_id for group in groups for patch in group if patch.state == "proposed"]
            for project, own in by_project([patch for group in groups for patch in group]).items():
                print(f"{project or 'without a project'}: {waits(own)}. y approves one, n lets it wait.\n")
            if not chosen and not names:
                print("No patch waits for you.")
                return 0
            approved = approve_all(records, [*chosen, *names])
            missing = not {*chosen} <= {*approved}
            return start_command(lambda: apply_all(records, approved, arguments.publish)) or int(missing)
        elif arguments.action == "merge":
            if not sys.stdin.isatty():
                raise ToolError("Only a person can merge a patch, in a terminal. An AI agent shows the patch to the user and waits.")
            chosen = [name for name in arguments.patch_ids if name.startswith("PT-")]
            found = [patch for name in arguments.patch_ids if name not in chosen for patch in patches_of(records, name)] if arguments.patch_ids else records.patches()
            found = [patch for patch in found if can_merge(records, patch) or needs_test(patch)]
            if not arguments.patch_ids:
                found = choose(found, mergeable)
            for project, own in by_project(found).items():
                print(f"{project or 'without a project'}: {mergeable(own)}. y merges one, n leaves it as it is.")
            if not chosen and not found:
                print("No patch can be merged or tested.")
                return 0
            confirmed = ask_merge(records, [*chosen, *(patch.patch_id for patch in found)])
            return start_command(lambda: merge_all(records, confirmed, arguments.publish)) or int(not set(chosen) <= {name for name, _ in confirmed})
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
