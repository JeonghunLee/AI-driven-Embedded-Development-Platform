"""Where results are kept: <results>/<BOARD_ID>/<JOB_ID>/, and next to the jobs what they share.

A BOARD_ID is a name of devices.toml. builds/, bugs/, patches/, captures/, reports/, reviews/, and drafts/ belong to
the board as well. Work without a board is in no-board/. A PCB that is still a design is in pcb/<PCB_ID>/ instead.
"""

import json
import re
from fnmatch import fnmatchcase
from pathlib import Path

from main_mcp.config import PipelineConfig, is_board, load_config, load_ids, load_pcb_ids

NO_BOARD, PCB = "no-board", "pcb"
NO_PCB = "no-pcb"  # a calculation without a design
PCB_TEST = re.compile(r"CT-PCB-(?:\d{3}|\*)")
JOB = "[0-9]*-*"  # the names start with the time


def board_of(device: str) -> str:
    """Return the board itself, or the one that an instrument is connected to."""
    entries = load_config().devices
    if device in entries and is_board(entries[device]):
        return device
    return next((name for name, entry in entries.items() if device in entry.equipments), NO_BOARD)


def board_of_build(ci_id: str) -> str:
    """Return the board that gets the builds of a CI_ID, from the first CD_ID that uses it."""
    return next((cd.board for cd in load_ids()[1].values() if cd.ci_id == ci_id), NO_BOARD)


def board_of_job(config: PipelineConfig, instruments: list[str]) -> str:
    """Return the folder for a job. instruments are the other devices that it uses."""
    if config.device:
        return board_of(config.device)
    if config.kind == "CI":
        return board_of_build(config.name)
    if tests := set(PCB_TEST.findall(f"{config.script} {config.variables.get('TEST_ID', '')}")):
        return f"{PCB}/{pcb_of_tests(tests)}"
    boards = [board_of(name) for name in instruments]
    return next((board for board in boards if board != NO_BOARD), NO_BOARD)


def pcb_of_tests(tests: set[str]) -> str:
    """Return the PCB_ID that most of these tests check. Of several versions, it is the newest."""
    found = {name: sum(any(fnmatchcase(test, wanted) for wanted in tests) for test in entry.get("tests", [])) for name, entry in load_pcb_ids().items()}
    best = max(found, key=lambda name: (found[name], name), default=NO_PCB)
    return best if found.get(best) else NO_PCB


def find(results: Path, pattern: str) -> list[Path]:
    """Return what matches in the folders of all boards and of all PCBs."""
    return [*results.glob(f"*/{pattern}"), *results.glob(f"{PCB}/*/{pattern}")]


def find_jobs(results: Path, file: str) -> list[Path]:
    """Return this file of all jobs, the newest first. Until version 0.13 the jobs were not below a board."""
    return sorted([*find(results, f"{JOB}/{file}"), *results.glob(f"{JOB}/{file}")], key=lambda path: path.parent.name, reverse=True)


def find_job(results: Path, job_id: str) -> Path | None:
    if not re.fullmatch(r"\d[\w.-]*", job_id):
        return None
    return next((path for path in (*find(results, job_id), results / job_id) if path.is_dir()), None)


def board_of_result(results: Path, job_id: str) -> str:
    """Return the board of a job that has finished."""
    folder = find_job(results, job_id)
    if folder and folder.parent != results:
        return folder.parent.relative_to(results).as_posix()
    try:
        return json.loads((folder / "report.json").read_text(encoding="utf-8")).get("device") or NO_BOARD
    except (OSError, ValueError, TypeError):
        return NO_BOARD
