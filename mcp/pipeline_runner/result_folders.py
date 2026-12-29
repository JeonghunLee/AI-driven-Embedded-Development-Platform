"""Where results are kept: <results>/<BOARD_ID>/<RUN_ID>/, and next to the jobs what they share.

A BOARD_ID is a name of target_boards.toml. builds/, bugs/, patches/, captures/, reports/, reviews/, and drafts/ belong to
the board as well. Work without a board is in NoBoard/. The checks of a design are below the board that it belongs to,
in <BOARD_ID>/hw/<HW_ID>/<RUN_ID>/, also if this board does not exist yet.
"""

import json
import re
from fnmatch import fnmatchcase
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.board_channels import NO_BOARD
from main_mcp.config import PipelineConfig, is_board, load_config, load_hw_ids, load_ids

HW = "hw"
NO_HW = "no-hw"  # a calculation without a design
ONLY_DESIGN = "(only its design)"  # no board was used; scripts/add_results.py knows it
NOT_BUILT = "Not in a board yet"  # a design that nobody has built
STEP_FILE = ".step.json"  # of a step whose name is also the name of a test; otherwise .json
SEVERAL_HW = "several-hw"  # one job with the tests of different designs, such as DV-*
DESIGN_TEST = re.compile(r"\bDV-(?:\*-[A-Z][A-Z0-9]*-\*|\*|[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?-(?:\d{3}|\*))")
JOB = "[0-9]*-*"  # the names start with the time


def board_of(device: str) -> str:
    """Return the board itself, or the one that an instrument is connected to."""
    entries = load_config().devices
    if device in entries and is_board(entries[device]):
        return device
    return next((name for name, entry in entries.items() if device in entry.equipments), NO_BOARD)


def board_of_build(ci_id: str) -> str:
    """Return the board that gets the builds of a CI_ID: the first with it in ci_ids, or else that of the first CD_ID that uses it."""
    if found := [name for name, entry in load_config().devices.items() if ci_id in entry.ci_ids]:
        return found[0]
    return next((cd.board for cd in load_ids()[1].values() if cd.ci_id == ci_id), NO_BOARD)


def board_of_job(config: PipelineConfig, instruments: list[str]) -> str:
    """Return the folder for a job. instruments are the other devices that it uses."""
    if config.board_id:  # a test always names its board, or NoBoard
        return config.board_id
    if config.device:
        return board_of(config.device)
    if config.kind == "CI":
        return board_of_build(config.name)
    if tests := set(DESIGN_TEST.findall(f"{config.script} {config.variables.get('TEST_ID', '')}")):
        name, designs = hw_of_tests(tests), load_hw_ids()
        boards = {entry.get("board", NO_BOARD) for key, entry in designs.items() if key == name or name == SEVERAL_HW and _checked(entry, tests)}
        return f"{boards.pop() if len(boards) == 1 else NO_BOARD}/{HW}/{name}"
    boards = [board_of(name) for name in instruments]
    return next((board for board in boards if board != NO_BOARD), NO_BOARD)


def _checked(entry: dict, tests: set[str]) -> int:
    return sum(any(fnmatchcase(test, wanted) for wanted in tests) for test in entry.get("tests", []))


def _family(name: str, designs: dict[str, dict]) -> str:
    """Return what all versions of a design have in common, also with the design that it was made from."""
    seen = {name}
    while (before := designs[name].get("based_on")) and before not in seen:
        seen.add(name := before)
    return name.rpartition("-")[0]


def hw_of_tests(tests: set[str]) -> str:
    """Return the HW_ID that these tests check. Of several versions, it is the one with the most of them, and then the newest."""
    designs = load_hw_ids()
    found = {name: _checked(entry, tests) for name, entry in designs.items()}
    best = max(found, key=lambda name: (found[name], name), default=NO_HW)
    if len({_family(name, designs) for name, count in found.items() if count}) > 1:
        return SEVERAL_HW
    return best if found.get(best) else NO_HW


def board_of_designs(board: str, hw_ids: list[str]) -> str:
    """Return the tested board. If there was none, it is the board that these designs belong to, of which only the files were checked."""
    if board not in ("none", "imitated (mock)", "NoBoard"):
        return board
    designs = load_hw_ids()
    found = {designs[name]["board"] for name in hw_ids if designs.get(name, {}).get("board")}
    if found:
        return f"{', '.join(sorted(found))} {ONLY_DESIGN}"
    return NOT_BUILT if any(name in designs for name in hw_ids) else board


def hw_of_test(test_id: str) -> str:
    """Return the HW_ID that a single test checks, or "" for a calculation without a design."""
    name = hw_of_tests({test_id})
    return "" if name == NO_HW else name


def find(results: Path, pattern: str) -> list[Path]:
    """Return what matches in the folders of all boards and of all designs."""
    return [*results.glob(f"*/{pattern}"), *results.glob(f"*/{HW}/*/{pattern}"), *results.glob(f"{HW}/*/{pattern}")]  # the last one until v0.19.0


def find_jobs(results: Path, file: str) -> list[Path]:
    """Return this file of all jobs, the newest first. Until version 0.13 the jobs were not below a board."""
    return sorted([*find(results, f"{JOB}/{file}"), *results.glob(f"{JOB}/{file}")], key=lambda path: path.parent.name, reverse=True)


def run_file(run: Path, name: str) -> Path:
    """Return a file of one repetition: run is <RUN_ID>/run-001, and the files are <RUN_ID>/run-001-<name>."""
    return run.with_name(f"{run.name}-{name}")


def step_file(log: Path) -> Path | None:
    """Return the JSON file of a step, which is next to its log."""
    return next((path for path in (log.with_suffix(STEP_FILE), log.with_suffix(".json")) if path.is_file()), None)


def run_files(run: Path, pattern: str) -> list[Path]:
    return sorted(run.parent.glob(f"{run.name}-{pattern}"))


def test_file(run: Path, test_id: str, ending: str) -> Path | None:
    """Return the log or the JSON file of one CT_ID or DV_ID in a repetition: run-001-test-CT-UART-001.log."""
    path = run_file(run, f"test-{test_id}{ending}")
    return path if path.is_file() else None


test_file.__test__ = False  # pytest must not collect it


def run_reports(job: Path) -> list[Path]:
    """Return the report.json of all repetitions, the newest first. Until v0.14.1, each had its own folder."""
    found = [(path, path.name) for path in job.glob("run-*-report.json")] + [(path, path.parent.name) for path in job.glob("run-*/report.json")]
    return [path for path, name in sorted(found, key=lambda entry: int((re.match(r"run-(\d+)", entry[1]) or [0, 0])[1]), reverse=True)]


def job_folders(results: Path, run_id: str) -> list[Path]:
    """Return every folder with this RUN_ID. ResultFolder never makes a second one, but a person can copy one."""
    if not re.fullmatch(r"\d[\w.-]*", run_id):
        return []
    return [path for path in (*find(results, run_id), results / run_id) if path.is_dir()]


def find_job(results: Path, run_id: str) -> Path | None:
    found = job_folders(results, run_id)
    if len(found) > 1:
        places = ", ".join(path.parent.relative_to(results).as_posix() for path in found)
        raise ToolError(f"{run_id} exists more than once, in: {places}. Delete or rename the copy.")
    return found[0] if found else None


def board_of_result(results: Path, run_id: str) -> str:
    """Return the board of a job that has finished."""
    folder = find_job(results, run_id)
    if folder and folder.parent != results:
        return folder.parent.relative_to(results).as_posix()
    try:
        return json.loads((folder / "report.json").read_text(encoding="utf-8")).get("device") or NO_BOARD
    except (OSError, ValueError, TypeError):
        return NO_BOARD
