"""Results of tests that a person has started with pytest itself: in a terminal, or with the flask symbol of VS Code.

A pipeline and lnxdev-cli run save their results by themselves. These here get the same result folder, so that they can be published too.
"""

import os
import sys
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path

from main_mcp.config import PipelineConfig, load_chosen_tests, load_result_dir, load_tests, tests_folder
from pipeline_runner.pipeline import PipelineReport, StepReport
from pipeline_runner.result_folders import NO_BOARD, run_file
from sub_mcp.boards.devices import pipeline_runs
from sub_mcp.boards.known_tests import read_tests


def _job(names: set[str], mode: str) -> PipelineConfig:
    """Return the test job with these tests: a group such as CT-UART-* if it is complete, else each one by its name."""
    known = {test["test_id"] for test in read_tests(tests_folder())}
    first, board = min(names), None if all(name.startswith("DV-") for name in names) else os.environ.get("DEVICE") or NO_BOARD
    for group in (f"{first.rpartition('-')[0]}-*", f"{'-'.join(first.split('-')[:2])}-*", f"{first[:2]}-*"):
        if mode == "mock" and len(names) > 1 and names == {name for name in known if fnmatchcase(name, group)}:
            return load_tests(group, mode, board)
    return load_chosen_tests(sorted(names), mode, board)


def begin(results: list[dict], started: tuple[datetime, float]) -> tuple[object, Path] | None:
    """Create the result folder, and return it with the start of all its files. None: this server keeps no results."""
    if not (folder := load_result_dir()):
        return None
    mode = "hil" if any(result["mode"] == "hil" for result in results) else "mock"
    names = {result["test_id"] for result in results}
    mixed = len({name[:2] for name in names}) > 1  # tests of boards and of designs: they belong to no single design
    job = pipeline_runs.result_folder(_job(names, mode), folder, (os.environ.get("DEVICE") or NO_BOARD) if mixed else "")
    return job, job.add_run(started)


def finish(job, run: Path, results: list[dict], seconds: float) -> str:
    """Write the report as after a run of a pipeline with one step, and return the RUN_ID."""
    failed = [result["test_id"] for result in results if result["status"] == "FAIL"]
    log = run_file(run, "test-tests.log")
    log.write_text("".join(f"{result['status']} {result['test_id']} {result['mode'].upper()}\n" for result in results), encoding="utf-8")
    skipped = all(result["status"] == "SKIP" for result in results)
    step = StepReport("test", "tests", "failed" if failed else "skipped" if skipped else "passed", round(seconds, 3),
                      f"Failed: {', '.join(failed)}" if failed else "", log=str(log))  # fmt: skip
    job.finish_run(run, PipelineReport(job.path.name, "board-test", str(tests_folder()), str(job.path), True, not failed, [step], repetition=run.name))
    return job.path.name


def offer(name: str) -> None:
    """Ask whether to publish. VS Code starts pytest without a terminal, so nobody can answer there: then only say how."""
    from pipeline_runner import publish_cli

    if publish_cli.ask(name):
        publish_cli.send(name)
    elif not sys.stdin.isatty():
        print(f'\nSaved as {name}. To show it on GitHub: the task "Results: Publish", or lnxdev-cli publish {name}')
