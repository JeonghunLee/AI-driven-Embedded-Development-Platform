"""List, show, and record bugs of the target source: lnxdev-cli bug

    lnxdev-cli bug                      # the open ones; --all also the closed ones
    lnxdev-cli bug show BG-UART-001     # everything about one
    lnxdev-cli bug add                  # choose a failed job, then answer: title, root cause, and place in the source

A person records here what an AI agent records with the tool report_bug. The tasks "Target Bug: List" and "Target Bug: Record" of VS Code start it.
"""

import argparse
import json
import re
import sys
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import asdict
from itertools import islice
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_result_dir
from main_mcp.process_name import program, show_command
from pipeline_runner.bugs import REFERENCE, RUN_ID, Bug, Records, open_records
from pipeline_runner.result_folders import find_job, find_jobs

ERROR_LINE = re.compile(r"^\s*(?:E\s+|(?:ERROR|FAIL(?:ED)?|AssertionError)\b)", re.IGNORECASE)


def read_answer(question: str) -> str:
    """Read one line after a terminal question."""
    print(question, end="", flush=True)
    return sys.stdin.readline().strip()


def choose_number(question: str, rows: list[str]) -> int:
    """Print the choices and return the index of the chosen row."""
    if not rows:
        raise ToolError("There is nothing to choose.")
    print(f"{question}\n")
    for number, row in enumerate(rows, 1):
        print(f"  {number}  {row}")
    answer = read_answer("\nNumber: ")
    for index in range(len(rows)):
        if answer == str(index + 1):
            return index
    raise ToolError("Nothing is chosen, so nothing is done.")


def confirm(question: str) -> bool:
    """Read a yes or no answer."""
    answer = read_answer(f"{question} [y/n] ").lower()
    if answer not in ("y", "yes", "n", "no"):
        raise ToolError("Answer y or n.")
    return answer in ("y", "yes")


def detail(value: str | None, label: str, option: str) -> str:
    """Use the option or ask for one line."""
    answer = read_answer(f"{label}: ") if value is None else value.strip()
    if not answer:
        raise ToolError(f"{label} is missing. Give {option}.")
    return answer


def bug_line(records: Records, bug: Bug) -> str:
    """Return the bug and its patches on one line."""
    return f"{bug.bug_id}  {bug.state:<6}  {records._name(bug) or '-'}  {', '.join(bug.test_ids)}  {bug.title}  {', '.join(bug.patches) or '-'}"


def show_bug(records: Records, bug: Bug) -> None:
    """Print every field of the bug."""
    print(f"{bug.bug_id}: {bug.title}")
    for name, value in asdict(bug).items():
        if name in ("bug_id", "title"):
            continue
        if name == "project":
            value = records._name(bug)
        elif isinstance(value, list):
            value = ", ".join(value)
        elif isinstance(value, dict):
            value = ", ".join(f"{key} = {count}" for key, count in value.items())
        lines = str(value or "-").splitlines()
        print(f"  {name.replace('_', ' ').capitalize()}: {lines[0]}")
        for line in lines[1:]:
            print(f"    {line}")


def failed_jobs(records: Records, results: Path) -> Iterator[tuple[str, dict[str, dict]]]:
    """Yield jobs with a failed test, the newest first."""
    seen = set()
    for path in find_jobs(results, "report.json"):
        run_id = path.parent.name
        if run_id in seen or not RUN_ID.fullmatch(run_id):
            continue
        seen.add(run_id)
        with suppress(ToolError, KeyError, TypeError):
            if tests := records.failed_tests(run_id):
                yield run_id, tests


def error_line(test: dict) -> str:
    """Return the first line of an error kept in a report."""
    for key in ("first_error", "error", "errors", "message", "reason"):
        error = test.get(key)
        if isinstance(error, (list, dict)):
            error = next(iter(error), "")
        if isinstance(error, str) and error.strip():
            return error.strip().splitlines()[0]
    return ""


def first_error(job: Path, test_id: str, test: dict) -> str:
    """Find the first error in the reports or the test log."""
    if line := error_line(test):
        return line
    paths = sorted([*job.glob(f"run-*-test-{test_id}.*"), *job.glob(f"run-*/test-{test_id}.*")])
    for path in paths:
        with suppress(OSError, ValueError, AttributeError):
            if path.suffix == ".json":
                if line := error_line(json.loads(path.read_text(encoding="utf-8"))):
                    return line
            elif path.suffix == ".log":
                with path.open(encoding="utf-8", errors="replace") as log:
                    if line := next((entry.strip() for entry in log if ERROR_LINE.match(entry)), ""):
                        return line
    return "No error line was recorded."


def source_places(project: Path, value: str | None) -> list[str]:
    """Read the places in the source and give one more try if a place is wrong."""
    for attempt in range(2):
        answer = read_answer("Place (such as src/uart.c:42, several with commas): ") if attempt or value is None else value
        places = [place.strip() for place in answer.split(",")]
        for place in places:
            name, _, _ = place.rpartition(":")
            path = project / name
            if not REFERENCE.fullmatch(place) or ".." in Path(name).parts:
                error = ToolError(f"Give --place as a file and line, such as src/uart.c:42. Got {place!r}.")
                break
            if not path.is_file() or not path.resolve().is_relative_to(project.resolve()):
                error = ToolError(f"There is no file {name!r} in {project.name}.")
                break
        else:
            return places
        if attempt:
            raise error
        print(error, file=sys.stderr)
    return []


def add(records: Records, results: Path, arguments: argparse.Namespace) -> None:
    """Show the failed tests and ask before recording a bug."""
    run_id = arguments.run_id
    if run_id:
        tests = records.failed_tests(run_id)
    else:
        jobs = list(islice(failed_jobs(records, results), 20))
        if not jobs:
            raise ToolError("No job has a failed test.")
        index = choose_number("Which job?", [f"{name}  {', '.join(failed)}" for name, failed in jobs])
        run_id, tests = jobs[index]
    job = find_job(results, run_id)
    if job is None or not tests:
        raise ToolError(f"No CT_ID or DV_ID has failed in {run_id}.")
    print(run_id)
    for name, test in tests.items():
        print(f"  {name}: {first_error(job, name, test)}")
    print("\nOpen bugs with these tests:")
    for bug in records.known(tests):
        print(f"  {bug_line(records, bug)}")
    project = records.project_of_run(run_id)
    title = detail(arguments.title, "Title", "--title")
    cause = detail(arguments.cause, "Root cause", "--cause")
    places = source_places(project, arguments.place)
    print(f"\n{title}\n  Project: {project.name}\n  Tests: {', '.join(tests)}\n  Root cause: {cause}\n  Source: {', '.join(places)}")
    if confirm("Record this bug?"):
        bug = records.report_bug(title, run_id, list(tests), cause, places, "", None, "user")
        print(f"{bug.bug_id} is recorded. Change the source, then run lnxdev-cli patch propose {bug.bug_id}.")


def main() -> int:
    show_command()
    parser = argparse.ArgumentParser(prog=program("lnxdev-bug"), description="List, show, and record bugs (default: list).")
    actions = parser.add_subparsers(dest="action")
    command = actions.add_parser("list", help="list the bugs (default: this action)")
    command.add_argument("-a", "--all", action="store_true", help="also list closed bugs (default: only open bugs)")
    command = actions.add_parser("show", help="show one bug (default: list the bugs)")
    command.add_argument("bug_id", metavar="BUG_ID", help="the bug to show (default: required)")
    command = actions.add_parser("add", help="record a bug in a terminal (default: ask for the details)")
    command.add_argument("run_id", nargs="?", metavar="RUN_ID", help="the failed job (default: choose a job)")
    command.add_argument("-t", "--title", help="one line about the bug (default: ask)")
    command.add_argument("-r", "--cause", help="why the test failed (default: ask)")
    command.add_argument("-p", "--place", help="file and line, several with commas (default: ask)")
    arguments = sys.argv[1:]
    if not arguments or arguments[0] in ("-a", "--all"):
        arguments = ["list", *arguments]
    options = parser.parse_args(arguments)
    try:
        if options.action == "add" and not sys.stdin.isatty():
            if not options.run_id:
                raise ToolError("RUN_ID is missing. Give it in a terminal to record a bug.")
            raise ToolError("Recording a bug needs a terminal.")
        records = open_records()
        if options.action == "add":
            if (results := load_result_dir()) is None:
                raise ToolError("Bugs need result_dir in the configuration.")
            add(records, results, options)
        elif options.action == "show":
            show_bug(records, records.bug(options.bug_id))
        else:
            bugs = [bug for bug in records.bugs() if options.all or bug.state == "open"]
            for bug in bugs:
                print(bug_line(records, bug))
            if not bugs:
                print("No bug is recorded." if options.all else "No bug is open. lnxdev-cli bug --all also shows the closed ones.")
    except (ToolError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
