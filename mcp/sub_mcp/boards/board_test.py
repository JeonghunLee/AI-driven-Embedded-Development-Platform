"""lnxdev-cli run CT-UART-001: run one test of mcp/pytest or a group, once or repeatedly. It is a single job, not a pipeline.

Several steps one after another, such as build, flash, and test, are a pipeline: lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001.
"""

import argparse
import sys
import threading
from dataclasses import dataclass, field
from fnmatch import fnmatchcase

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import FIXTURE_MODES, PipelineConfig, boards_of_test, load_config, load_result_dir, load_test_groups, load_tests, tests_folder
from main_mcp.channels import look_once
from main_mcp.job_errors import Known
from main_mcp.locks import DeviceBusy, TURN_SECONDS, when_free
from main_mcp.process_name import program
from pipeline_runner.pipeline import PipelineReport
from pipeline_runner.pipeline_cli import PASSED, add_run_arguments, run_config, start_command
from pipeline_runner.results import ResultFolder, describe_statistics, measure
from pipeline_runner.test_results import test_table
from sub_mcp.boards.devices import board_label, channels_of_board, pipeline_runs, resources_of
from sub_mcp.boards.known_tests import read_tests
from sub_mcp.local_llm.work import describe_problems

WAIT_SECONDS = 4 * 3600  # for an instrument that another job uses; stop_test ends it


@dataclass
class TestResult:
    __test__ = False  # not for pytest

    run_id: str  # RUN_ID, the name of the result folder
    test_id: str
    board: str  # MOCK, or HIL with the instruments
    finished: bool
    planned_runs: int
    runs: int
    failed_runs: int
    statistics: str
    folder: str
    tests: list[str] = field(default_factory=list)  # one row for each test
    failures: str = ""  # what failed, how often, and the first errors
    stopped: str = ""  # why it ended early
    total_seconds: float = 0  # from the start of the first run to the end of the last one, with the pauses


class TestJobs:
    """The test jobs of one agent connection. They end with it."""

    __test__ = False

    def __init__(self) -> None:
        self._jobs: dict[str, _Job] = {}

    def start(self, config: PipelineConfig, repeat: int, interval: float = 0) -> str:
        job = _Job(config, repeat, interval)
        self._jobs[job.run_id] = job
        return job.run_id

    def result(self, run_id: str, wait_seconds: float = 0) -> TestResult:
        job = self._find(run_id)
        job.thread.join(wait_seconds)
        return job.result()

    def stop(self, run_id: str) -> TestResult:
        job = self._find(run_id)
        job.stop()
        return self.result(run_id, 10)

    def _find(self, run_id: str) -> "_Job":
        if run_id not in self._jobs:
            raise ToolError(f"No run {run_id} in this connection.")
        return self._jobs[run_id]


class _Job:
    def __init__(self, config: PipelineConfig, repeat: int, interval: float) -> None:
        self._config, self._repeat, self._interval = config, repeat, interval
        self._results: ResultFolder = pipeline_runs.result_folder(config, load_result_dir())
        self._results.planned, self._results.interval = repeat, interval
        self._reports: list[PipelineReport] = []
        self._stopped, self._end = "", threading.Event()
        self._waiting = ""
        try:
            self.run_id = pipeline_runs.start(config, self._results)  # a mistake is reported at once
        except DeviceBusy as exc:  # it gets its place in the line of the Main MCP, and its RUN_ID now
            self.run_id, self._waiting = self._results.reserve(), str(exc)
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    def _start_when_free(self) -> bool:
        def tell(text: str) -> None:
            self._waiting = text

        try:
            self.run_id = when_free(
                lambda: pipeline_runs.start(self._config, self._results), WAIT_SECONDS, tell, self._end.is_set, resources_of(self._config), self.run_id
            )
        except ToolError as exc:
            self._results.discard()  # nothing has run
            self._stopped = "Stopped before the first run." if self._end.is_set() else str(exc)
            return False
        self._waiting = ""
        if self._end.is_set():  # stop() came while the run started, and saw only that it waits
            pipeline_runs.request_stop(self.run_id)
        return True

    def _work(self) -> None:
        if self._waiting and not self._start_when_free():
            return
        while True:
            while not (report := pipeline_runs.report(self.run_id, 60)).finished:
                pass
            if not report.stopped:
                self._reports.append(report)  # it was finished before the stop, so it counts
            if report.stopped or self._end.is_set() and len(self._reports) < self._repeat:
                self._stopped = "Stopped. A run that was not finished is not counted."
                return
            if len(self._reports) == self._repeat:
                return
            if self._end.wait(self._interval):
                self._stopped = "Stopped between two runs."
                return
            try:
                self.run_id = when_free(
                    lambda: pipeline_runs.start(self._config, self._results), TURN_SECONDS, stopped=self._end.is_set
                )
            except ToolError as exc:
                self._stopped = "Stopped between two runs." if self._end.is_set() else str(exc)
                return

    def stop(self) -> None:
        if self.thread.is_alive():
            self._end.set()
            if not self._waiting:
                pipeline_runs.request_stop(self.run_id)

    def result(self) -> TestResult:
        reports = list(self._reports)
        return TestResult(
            self.run_id, self._config.variables["TEST_ID"], board_label(self._config), not self.thread.is_alive(), self._repeat,
            len(reports), sum(not report.passed for report in reports),
            describe_statistics(measure(reports)) if reports else self._waiting or "no run has ended yet", str(self._results.path or ""),
            [line for line in test_table(self._results.tests) if line] if reports else [],
            describe_problems(reports) if reports else "", self._stopped,
            (self._results.summary or {}).get("total_seconds", 0),
        )  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser(prog=program("lnxdev-board-test"), description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list", help="show all tests and your own groups")
    command = commands.add_parser("run", help="run a test, a group such as CT-FTDI-*, or a group of your own in tests.toml")
    command.add_argument("test_id", nargs="?", default="CT-*", metavar="ID", help="without it, all tests of boards; DV-* checks all designs, and an HW_ID one of them")
    command.add_argument("-m", "--fixture-mode", choices=FIXTURE_MODES, default="mock", help="hil uses real hardware (default: mock)")
    command.add_argument("-b", "--board", metavar="BOARD_ID", help="the board of the test, such as BD-ESP32; hil needs one that fits (default: NoBoard, no board)")
    add_run_arguments(command)
    arguments = parser.parse_args()

    def work() -> int:
        if arguments.action == "run":
            return run_config(load_tests(arguments.test_id, arguments.fixture_mode, arguments.board), arguments)
        with look_once():
            return show()

    def show() -> int:
        now = Known()
        for test in read_tests(tests_folder()):
            print(f"{test['test_id']:25} {'mock, hil' if test['hil'] else 'mock':10} {test['description']}")
        needs, devices, no_board = load_tests("CT-*").needs, load_config().devices, load_config().no_board  # what these tests need with hil
        for tests in dict.fromkeys(name for table in needs.values() for name in table):
            fitting = boards_of_test(tests) if "*" not in tests else list(dict.fromkeys(board for test in read_tests(tests_folder()) if test["hil"] and fnmatchcase(test["test_id"], tests) for board in boards_of_test(test["test_id"])))
            used = sorted({channel for board in fitting for name in ([board] if board in devices else no_board.equipments) for channel in channels_of_board(name)})
            print("\n".join([f"{tests:25} {'boards':10} {', '.join(fitting) or 'none on this server'}", *(f"{'':25} {'busy':10} {text}" for text in now.in_use(used))]))
        for name, tests in load_test_groups().items():
            print(f"{name:25} {'group':10} {', '.join(tests)}")
        return PASSED

    return start_command(work, getattr(arguments, "wait", 0))


if __name__ == "__main__":
    sys.exit(main())
