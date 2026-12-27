"""Reads the stored files of a job by lines, so that an agent without a shell gets every log and not only its end."""

import re
from dataclasses import dataclass
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

MOST_CHARACTERS = 32 * 1024  # of one answer
LINE_LENGTH = 4000
TEXT = {".log", ".json", ".md", ".sh", ".txt", ".csv", ".xml"}


@dataclass
class JobFile:
    name: str
    bytes: int


@dataclass
class LogPart:
    run_id: str
    files: list[JobFile]  # everything that the job has kept; only if no file was asked for
    file: str
    lines: list[str]  # each one with its number, such as "17: text"
    total_lines: int
    found: int  # how many lines have the text of search; without search, all
    next_line: int | None  # go on with start_line here; None: nothing is left


def files_of(job: Path) -> list[JobFile]:
    """Return the files of a job. Until version 0.14.1 they were in folders below it."""
    found = [path for path in sorted(job.rglob("*")) if path.is_file() and not path.is_symlink()]
    return [JobFile(path.relative_to(job).as_posix(), path.stat().st_size) for path in found]


def read_log(job: Path, file: str = "", search: str = "", start_line: int = 1, most_lines: int = 200) -> LogPart:
    files = files_of(job)
    if not file:
        return LogPart(job.name, files, "", [], 0, 0, None)
    if file not in {entry.name for entry in files}:  # so a path can never leave the folder of the job
        raise ToolError(f"{job.name} has no file {file!r}. Without file, this tool lists all of them.")
    if Path(file).suffix not in TEXT:
        raise ToolError(f"{file} is no text. Readable are: {', '.join(sorted(TEXT))}.")
    try:
        wanted = re.compile(search, re.IGNORECASE)
    except re.error as exc:
        raise ToolError(f"search is no regular expression: {exc}") from exc
    lines, size, found, total, next_line = [], 0, 0, 0, None
    with (job / file).open(encoding="utf-8", errors="replace") as text:
        for total, line in enumerate(text, 1):
            line = line.rstrip("\n")
            if not wanted.search(line):
                continue
            found += 1
            if total < start_line or next_line:
                continue
            shown = f"{total}: {line[:LINE_LENGTH]}" + (f" [{len(line) - LINE_LENGTH} more characters]" if len(line) > LINE_LENGTH else "")
            if len(lines) == most_lines or lines and size + len(shown) > MOST_CHARACTERS:
                next_line = total
                continue
            lines.append(shown)
            size += len(shown)
    return LogPart(job.name, [], file, lines, total, found, next_line)
