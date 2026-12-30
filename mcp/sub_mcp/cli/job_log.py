"""Read the stored files of a job: lnxdev-cli log [RUN_ID] [FILE].

    lnxdev-cli log                            # choose a job and a file by number
    lnxdev-cli log --latest report.md          # read the newest job's report

The VS Code task "Results: Show Log" starts this command.
"""

import argparse
import json
import shlex
import sys
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_result_dir
from pipeline_runner.job_logs import LogPart, read_log
from pipeline_runner.result_folders import JOB, find, find_job


def choose(question: str, rows: list[str]) -> int:
    """Ask for a number and return the index of the chosen row."""
    print(f"{question}\n")
    for number, row in enumerate(rows, 1):
        print(f"  {number}  {row}")
    print("\nNumber: ", end="", flush=True)
    answer = sys.stdin.readline().strip()
    for index, _ in enumerate(rows):
        if answer == str(index + 1):
            return index
    raise ToolError("No valid number was chosen.")


def job_row(job: Path) -> str:
    """Show the RUN_ID and its result if the report gives one."""
    try:
        report = json.loads((job / "report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return job.name
    if isinstance(report, dict):
        if report.get("passed") is True or report.get("status") == "passed":
            return f"{job.name}  passed"
        if report.get("passed") is False or report.get("status") == "failed":
            return f"{job.name}  failed"
    return job.name


def select_job(results: Path, run_id: str | None, latest: bool) -> Path:
    """Find the requested job or pick one from the newest jobs."""
    if run_id and (job := find_job(results, run_id)):
        return job
    jobs = sorted(
        {path for path in (*find(results, JOB), *results.glob(JOB)) if path.is_dir()},
        key=lambda path: (path.name, path.as_posix()),
        reverse=True,
    )
    if run_id:
        matches = [job for job in jobs if run_id in job.name]
        if not matches:
            raise ToolError(f"No job matches RUN_ID {run_id!r}.")
        if len(matches) > 1:
            names = ", ".join(job.name for job in matches[:5])
            more = f" and {len(matches) - 5} more" if len(matches) > 5 else ""
            raise ToolError(f"Several jobs match RUN_ID {run_id!r}: {names}{more}.")
        return matches[0]
    if not jobs:
        raise ToolError("There are no stored jobs.")
    if latest:
        return jobs[0]
    jobs = jobs[:20]
    return jobs[choose("Which job?", [job_row(job) for job in jobs])]


def select_file(job: Path) -> str:
    """Ask which of the job's files to read."""
    files = read_log(job).files
    if not files:
        raise ToolError(f"{job.name} has no stored files.")
    rows = [f"{entry.name}  {entry.bytes} bytes" for entry in files]
    return files[choose("Which file?", rows)].name


def show(part: LogPart, search: str, most_lines: int) -> None:
    """Show the lines, their range, and the command to continue."""
    for line in part.lines:
        print(line)
    if part.lines:
        first = part.lines[0].partition(":")[0]
        last = part.lines[-1].partition(":")[0]
        print(f"\nShowing {len(part.lines)} lines from {first} to {last} of {part.total_lines}.")
    else:
        print(f"No lines shown out of {part.total_lines}.")
    if part.next_line is not None:
        options = ["--start", str(part.next_line), "--lines", str(most_lines)]
        if search.startswith("-"):
            options.append(f"--search={search}")
        elif search:
            options.extend(("--search", search))
        names = [part.run_id, part.file]
        if part.file.startswith("-"):
            arguments = [*options, "--", *names]
        else:
            arguments = [*names, *options]
        print(f"More lines: {shlex.join(['lnxdev-cli', 'log', *arguments])}")


def main() -> int:
    """Read a selected job file."""
    parser = argparse.ArgumentParser(prog="lnxdev-cli log", description="Read a stored job file.")
    parser.add_argument("run_id", metavar="RUN_ID", nargs="?", help="the RUN_ID or a unique part of it (default: choose from the newest 20 jobs)")
    parser.add_argument("file", metavar="FILE", nargs="?", help="the job file (default: choose it by its number)")
    parser.add_argument("-s", "--search", metavar="REGEX", default="", help="show lines matching this regular expression (default: no filter)")
    parser.add_argument("-n", "--lines", metavar="N", type=int, default=200, help="show at most this many lines, from 1 to 1000 (default: 200)")
    parser.add_argument("--start", metavar="N", type=int, default=1, help="start at this line number (default: 1)")
    parser.add_argument("--latest", action="store_true", help="use the newest job without asking and take FILE as the only positional argument (default: off)")
    arguments = parser.parse_args()
    try:
        if not 1 <= arguments.lines <= 1000:
            raise ToolError("--lines must be between 1 and 1000.")
        if arguments.start < 1:
            raise ToolError("--start must be at least 1.")
        if arguments.latest and arguments.file is not None:
            raise ToolError("--latest takes only a FILE argument.")
        run_id = None if arguments.latest else arguments.run_id
        file = arguments.run_id if arguments.latest else arguments.file
        if not sys.stdin.isatty():
            if not run_id and not arguments.latest:
                raise ToolError("RUN_ID is missing. Give a RUN_ID or use --latest.")
            if not file:
                raise ToolError("FILE is missing. Give the name of a job file.")
        results = load_result_dir()
        if results is None:
            raise ToolError("result_dir is not set in server.toml, so no jobs are kept.")
        job = select_job(results, run_id, arguments.latest)
        file = file or select_file(job)
        show(read_log(job, file, arguments.search, arguments.start, arguments.lines), arguments.search, arguments.lines)
    except (ToolError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
