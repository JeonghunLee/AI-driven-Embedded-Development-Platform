"""Run pipelines without MCP, from a shell, cron, or GitHub Actions: lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001."""

import argparse
import json
import shlex
import signal
import sys
import time
from collections.abc import Callable
from dataclasses import asdict

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import (
    FIXTURE_MODES,
    PipelineConfig,
    PipelineStep,
    load_config,
    load_ids,
    load_pipeline,
    load_pipelines,
    load_result_dir,
    select_board,
    select_test,
    select_worktree,
)
from main_mcp.channels import look_once
from main_mcp.job_errors import Known, error_of_device, errors_of, require_everything
from main_mcp.locks import TURN_SECONDS, DeviceBusy, when_free
from main_mcp.main_mcp import waiting_time
from main_mcp.process_name import program, show_command
from pipeline_runner import publish_cli
from pipeline_runner.db_branch import PLACE
from pipeline_runner.pipeline import PipelineReport, StepReport
from pipeline_runner.result_folders import board_of_build
from pipeline_runner.reports import send_reports
from pipeline_runner.results import ResultFolder, build_rows, describe_statistics, describe_time, describe_total, measure
from sub_mcp.boards.devices import board_label, channels_of, channels_of_board, pipeline_runs, resources_of, uses_hardware
from sub_mcp.cli.cli_mcp import CommandJob, MadeRoom, describe_busy
from sub_mcp.build.build_state import SameBuild

AGENT = "lnxdev-cli"
PASSED, FAILED, NOT_RUN, INTERRUPTED = 0, 1, 2, 130
MOST_RUNS = 100_000
MOST_INTERVAL = 3600  # seconds


def describe_step(step: PipelineStep) -> str:
    if step.command:
        text = shlex.join(step.command) + (f", with {step.profiler}" if step.profiler else "")
    elif step.uart_command:
        text = f"on the UART: {shlex.join(step.uart_command)}"
    elif step.ssh_command:
        text = f"through SSH: {shlex.join(step.ssh_command)}"
    elif step.power:
        text = f"power {step.power}"
    elif step.gdb:
        text = f"GDB: {'; '.join(step.gdb)}"
    elif step.measure:
        text = f"measure with {step.measure}" + (f", {' '.join(step.channels)}" if step.channels else "")
    elif step.instrument:
        text = f"{'SPI' if step.spi else 'I2C ' + step.address} with {step.instrument} on {' '.join(step.channels)}"
        text += (f", send {step.send}" if step.send else "") + (f", read {step.read} bytes" if step.read else "")
    elif step.profile_seconds:
        text = f"profile for {step.profile_seconds:g} s"
    else:
        text = f"send {step.send!r} to the UART" if step.send else "read the UART"
    if step.expect:
        text += f", expect {step.expect!r}"
    for name, limit in step.values.items():
        text += f", {name} " + " and ".join(f"{key} {value:g}" for key, value in limit.items())
    return text


def describe_pipeline(config: PipelineConfig, known_now: Known | None = None) -> str:
    stages = {"build": config.build, "deploy": config.deploy, "test": config.test, "check": config.check}
    known = load_config().devices  # a mistake in target_boards.toml still ends the command
    if missing := [name for name in (config.device, *config.uses) if name and name not in known]:  # every server has other devices
        board = f"cannot run here, because {' and '.join(missing)} is not in the settings"
    else:
        board = board_label(config)
    lines = [f"{config.name}: {board}, in {config.directory}"]
    if not missing:
        lines.append(f"  channels: {', '.join(channels_of(config)) or 'none'}")
        lines += describe_use(channels_of(config), known_now or Known())
        lines += [describe_error(text).lstrip("\n") for text in errors_of(config, known_now)]
    lines += [f"  | {line}" for line in config.script.splitlines() if line.strip()]
    if config.boards:
        lines.append(f"  also for: {', '.join(config.boards)}, with --board")
    if config.report:
        lines.append(f"  also reports to: {', '.join(config.report)}")
    for stage, steps in stages.items():
        if stage == "test" and config.firmware and not config.script:
            lines.append(f"  deploy.flash: {config.firmware}")
        lines += [f"  {stage}.{step.name}: {describe_step(step)}" for step in steps]
    return "\n".join(lines)


def describe_use(channels: list[str], known: Known) -> list[str]:
    """Return one line for each channel that is in use now: the job would wait for it."""
    return [f"  busy: {text}" for text in known.in_use(channels)]


def describe_error(text: str) -> str:
    return f"\n  error: {text}" if text else ""


def approve(config: PipelineConfig, amount: str, approved: bool) -> None:
    """A real board or instrument needs the approval of the user before anything starts."""
    if approved or not (uses_hardware(config) or config.variables.get("FIXTURE_MODE") == "hil"):
        return
    if not sys.stdin.isatty():
        raise ToolError(f"{config.name} uses real hardware. Ask the user for approval, then run it with --approved.")
    print(describe_pipeline(config))
    print(f"This changes real hardware, {amount}. Type yes to start: ", end="", flush=True)
    if sys.stdin.readline().strip().lower() != "yes":
        raise ToolError("Not approved, so nothing was started.")


def run_once(job: CommandJob, config: PipelineConfig, results: ResultFolder, progress: bool, same_build: bool, wait_seconds: float = 0) -> PipelineReport:
    printed, who = 0, ""
    try:
        run_id = when_free(lambda: pipeline_runs.start(config, results, same_build), wait_seconds, stopped=lambda: bool(job.wanted_by()))
    except DeviceBusy:
        if who := job.wanted_by():  # it has the board and waits for an instrument
            raise MadeRoom(who) from None
        raise
    while True:
        report = pipeline_runs.report(run_id, 0.2)
        if not who and not report.finished and (who := job.wanted_by()):
            print(f"{who} needs a device or project of this command, and comes first. It stops now; a flash is finished before.", file=sys.stderr, flush=True)
            pipeline_runs.request_stop(run_id)
        for step in report.steps[printed:]:
            if step.status in ("waiting", "running"):
                break
            printed += 1
            if progress:
                print_step(step)
        if report.finished:
            if who and report.stopped:
                raise MadeRoom(who)
            if progress and not report.stopped:
                print(f"  total    {describe_time(report.total_seconds)}", flush=True)
            return report


def print_step(step: StepReport) -> None:
    line = f"  {step.status:7}  {step.stage}.{step.name}  {step.seconds:g} s"
    if step.sec_pause_in_run:
        line += f", after a pause of {step.sec_pause_in_run:g} s"
    for name, value in step.values.items():
        line += f"  {name}={value:g}"
    print(line + (f"  {step.failure}" if step.failure else ""), flush=True)
    for text in step.profile:
        print(f"           {text}", flush=True)
    if step.status == "failed" or step.stage == "diagnose":
        for issue in step.issues[:5]:
            print(f"           {issue.level}, line {issue.line}: {issue.text}")
        if step.log_end and not step.issues:
            print("".join(f"           {line}\n" for line in step.log_end.splitlines()[-5:]), end="")
        print(f"           log: {step.log}", flush=True)


def run(arguments: argparse.Namespace) -> int:
    config = select_board(select_worktree(load_pipeline(arguments.pipeline), arguments.worktree), arguments.board)
    return run_config(select_test(config, arguments.test_id, arguments.fixture_mode), arguments)


def run_config(config: PipelineConfig, arguments: argparse.Namespace) -> int:
    """Run a pipeline, or a test job, as often as the arguments say."""
    planned = arguments.repeat or (None if arguments.minutes else 1)  # None: only the time limits the runs
    amount = f"{planned} time(s)" if planned else f"for {arguments.minutes:g} minutes"
    require_everything(config)  # before the question to the user
    approve(config, amount, arguments.approved)
    if arguments.publish and PLACE not in config.report:
        config.report = [*config.report, PLACE]
    saved = load_result_dir()
    results = pipeline_runs.result_folder(config, saved)
    job = CommandJob(config, AGENT, arguments.wait)
    job.reserve()
    end = time.monotonic() + arguments.minutes * 60 if arguments.minutes else float("inf")
    reports, stopped, busy, text = [], "", None, not arguments.json

    def new_build() -> SameBuild | None:
        return SameBuild(config.directory, config.variables.get("PATH")) if getattr(arguments, "continuous", False) else None

    build = new_build()
    interval = config.sec_run_interval if arguments.interval is None else arguments.interval
    results.planned, results.interval = planned, interval
    try:
        number = 0
        while number < (planned or MOST_RUNS):
            number += 1
            if text:
                of = f" of {planned}" if planned else ""
                print(f"{config.name}, run {number}{of}, {board_label(config)}", flush=True)
            job.reserve()
            same_build = build is not None and build.check(bool(reports) and reports[-1].passed)
            try:
                reports.append(run_once(job, config, results, text, same_build, max(arguments.wait, TURN_SECONDS) if reports else arguments.wait))
            except ToolError as exc:
                stopped, busy = str(exc), exc if isinstance(exc, DeviceBusy) else None
                break
            except MadeRoom as exc:
                if stopped := job.make_room(str(exc)):
                    break
                number -= 1  # the same run again, from its first step
                build = new_build()
                continue
            if arguments.stop_on_failure and not reports[-1].passed:
                break
            if number == planned or time.monotonic() + interval >= end:
                break
            if who := job.pause(interval):
                if stopped := job.make_room(who):
                    break
                build = new_build()  # the board can have other firmware now
    except KeyboardInterrupt:
        stopped = "Interrupted. A run that was not finished is not counted."
        return INTERRUPTED
    finally:
        summarize(config, reports, stopped, str(results.path) if saved and results.path else None, text, results.summary)
        job.release()
        if busy:
            print(describe_busy(busy, arguments.wait, resources_of(config)), file=sys.stderr, flush=True)
    if text and saved and results.summary and arguments.publish is None and PLACE not in config.report and publish_cli.ask(results.path.name):
        config.report = [*config.report, PLACE]
    for line in send_reports(config, results, reports, AGENT):  # the board is free again
        print(line, file=sys.stdout if text else sys.stderr, flush=True)
    if stopped:
        return NOT_RUN
    return PASSED if all(report.passed for report in reports) else FAILED


def summarize(config: PipelineConfig, reports: list[PipelineReport], stopped: str, folder: str | None, text: bool, times: dict | None = None) -> None:
    if not text:
        result = {
            "pipeline": config.name,
            "board": board_label(config),
            "statistics": asdict(measure(reports)) if reports else None,
            **{key: (times or {}).get(key) for key in ("started", "ended", "total_seconds")},
            "stopped": stopped,
            "folder": folder,
            "runs": [asdict(report) for report in reports],
        }
        print(json.dumps(result, indent=2), flush=True)
        return
    if stopped:
        print(f"Stopped: {stopped}")
    if reports:
        print(f"{board_label(config)}: {describe_statistics(measure(reports))}", flush=True)
        if times:
            print(f"Total time: {describe_total(times)}", flush=True)
        for row in build_rows(reports[-1].builds):
            print(row.replace(" |", ":", 1), flush=True)
    if folder:
        print(f"Results: {folder}", flush=True)


def _positive(text: str) -> int:
    number = int(text)
    if not 1 <= number <= MOST_RUNS:
        raise ValueError
    return number


def _minutes(text: str) -> float:
    number = float(text)
    if not 0 < number <= 7 * 24 * 60:
        raise ValueError
    return number


def _interval(text: str) -> float:
    number = float(text)
    if not 0 <= number <= MOST_INTERVAL:
        raise ValueError
    return number


def add_run_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("-n", "--repeat", type=_positive, metavar="N", help="number of runs (default: 1; with -t, as many as fit)")
    command.add_argument("-t", "--minutes", type=_minutes, metavar="M", help="start no further run after this time (default: no limit)")
    command.add_argument("-i", "--interval", type=_interval, metavar="SECONDS", help="pause between two runs; 0 is as fast as possible (default: sec_run_interval of the pipeline, else 0)")
    command.add_argument("-x", "--stop-on-failure", action="store_true", help="end at the first run that fails (default: do all runs)")
    command.add_argument("-w", "--wait", type=waiting_time, default=0, metavar="SECONDS", help="wait for a board or an instrument that is in use (default: 0, end at once)")
    command.add_argument("--approved", action="store_true", help="the user has approved this run on real hardware")
    command.add_argument("--publish", action=argparse.BooleanOptionalAction, help="send the result to the DB Branch, which can be public, so that the site shows it (default: ask in a terminal, else do not send)")
    command.add_argument("--json", action="store_true", help="print one JSON report at the end (default: text)")


def start_command(work: Callable[[], int], waited: float = 0) -> int:
    """Do the work of a command. Errors are printed, and the board is released also when it is ended."""
    show_command()

    def interrupt(*_: object) -> None:
        raise KeyboardInterrupt

    if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:  # a script has started it with &: its commands would not clean up when they are stopped
        signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, interrupt)  # release the board and stop the commands, as with Ctrl+C
    try:
        return work()
    except DeviceBusy as exc:
        print(describe_busy(exc, waited), file=sys.stderr)
        return NOT_RUN
    except ToolError as exc:
        print(exc, file=sys.stderr)
        return NOT_RUN
    except KeyboardInterrupt:
        return INTERRUPTED


def main() -> int:
    parser = argparse.ArgumentParser(prog=program("lnxdev-pipeline"), description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list", help="show the configured pipelines and their steps, and every CI_ID and CD_ID")
    command = commands.add_parser("run", help="run a pipeline, one step after another")
    command.add_argument("pipeline", help="a PIPELINE_ID, a CI_ID, or a CD_ID, also with a commit such as CD-ESP32-001@6a48ae7")
    command.add_argument("-b", "--board", metavar="BOARD", help="another board from boards of the pipeline (default: its device)")
    command.add_argument("--worktree", help="directory name, only if the pipeline directory has {worktree}")
    command.add_argument("--test-id", metavar="ID", help="only this test of the boards, or a group such as CT-UART-*")
    command.add_argument("-m", "--fixture-mode", choices=FIXTURE_MODES, help="hil uses real hardware (default: what the pipeline sets)")
    add_run_arguments(command)
    command.add_argument(
        "-c", "--continuous", action="store_true", help="after a passed run, only test again while the source stays the same (default: do all steps)"
    )
    arguments = parser.parse_args()

    def work() -> int:
        if arguments.action == "run":
            return run(arguments)
        with look_once():
            return show()

    def show() -> int:
        (good, bad), now = load_pipelines(), Known()
        for config in good.values():
            print(describe_pipeline(config, now))
        ci_ids, cd_ids, wrong = load_ids()
        for ci in ci_ids.values():
            print(f"{ci.ci_id}: {ci.description}, in {ci.directory}\n  for: {board_of_build(ci.ci_id)}" + (f"; builds in {ci.build_folder}" if ci.build_folder else "; needs its whole source") + describe_error(now.error_of_build(ci.ci_id)))
        for cd in cd_ids.values():
            print(f"{cd.cd_id}: {cd.description}, {cd.ci_id} onto {cd.board}\n  channels: {', '.join(channels_of_board(cd.board)) or 'none'}" + "".join(f"\n{line}" for line in describe_use(channels_of_board(cd.board), now)) + describe_error(error_of_device(cd.board, now)))
        for reason in (bad | wrong).values():
            print(f"Not usable: {reason}", file=sys.stderr)
        return PASSED

    return start_command(work, getattr(arguments, "wait", 0))


if __name__ == "__main__":
    sys.exit(main())
