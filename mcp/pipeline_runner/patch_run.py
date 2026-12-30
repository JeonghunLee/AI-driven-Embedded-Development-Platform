"""Do what follows the approval of a patch, without an AI agent: apply it, run the job that has found the bug again, and record the result.

    approved -> branch of the bug -> fix/pt-uart-001: apply, commit, push -> the same pipeline on the same board -> verified

It is always CI (build), CD (onto the board), and CT (test) of the new source. A pipeline does all three. When a single test
has found the bug, the CI_ID and CD_ID of the project come before it: otherwise the board would still have the old firmware.

The terminal (patch_cli.py) and the issue runner (patch_approval.py) start it. The settings [patches] say whether it commits
and pushes. If a test fails again, the patch stays approved and its history says so: then an analysis is needed.
"""

import json
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import NO_BOARD, TEST_JOB, PipelineConfig, board_of_today, has_db_branch, load_ci_cd, load_chosen_tests, load_config, load_id, load_ids, load_patches_config, load_pipeline, load_pipelines, load_result_dir, pipeline_of_today, select_board
from main_mcp.job_errors import require_everything
from main_mcp.locks import DeviceBusy, main_client, when_free
from main_mcp.main_mcp import STOPS
from pipeline_runner import db_branch
from pipeline_runner.bugs import Bug, Patch, Records, _contains, source_of_run
from pipeline_runner.patch_apply import Applied, bring_in, git, push
from pipeline_runner.pipeline import PipelineReport
from pipeline_runner.result_folders import board_of_result, find_job
from pipeline_runner.results import ResultFolder
from sub_mcp.boards.devices import check_project, lock_for, locks, pipeline_runs, project_name, reserve_project, resources_of
from sub_mcp.local_llm.work import describe_problems

AGENT = "patch-runner"
LOCK_SECONDS = 86400
LOOK_SECONDS = 5


@dataclass
class Followed:
    passed: bool
    text: str  # one sentence for the user
    run_id: str = ""


def job_of_bug(bug: Bug) -> tuple[str, str | None]:
    """Return the pipeline that has found a bug, or TEST_JOB, and its board. It is the same board again, and never another one."""
    try:
        name = json.loads((find_job(load_result_dir(), bug.run_id) / "report.json").read_text(encoding="utf-8"))["pipeline"]
    except (ToolError, OSError, ValueError, KeyError, TypeError):
        name = TEST_JOB  # somebody has deleted the old job
    boards = load_config().devices
    board = board_of_today(board_of_result(load_result_dir(), bug.run_id).partition("/")[0], boards)
    if bug.mode == "hil" and board not in boards and board != NO_BOARD:
        raise ToolError(f"The bug was found on {board}, which is no longer in target_boards.toml.")
    return name, board if board in boards else None


def test_of(bug: Bug) -> PipelineConfig:
    """Return the job that runs after the approval."""
    name, board = job_of_bug(bug)
    if name == TEST_JOB:
        return load_chosen_tests(bug.test_ids, bug.mode, board)
    config = load_pipeline(pipeline_of_today(name, load_pipelines()[0]))
    return select_board(config, board) if board and board != config.device else config


def builds_of(config: PipelineConfig, project: Path) -> list[PipelineConfig]:
    """Return the CI and CD that have to come before a test, so that it sees the changed source. A pipeline that builds needs none."""
    if config.build or " --ci" in config.script:
        return []
    ci_ids, cd_ids, _ = load_ids()
    own = [name for name, ci in ci_ids.items() if ci.directory.resolve().is_relative_to(project.resolve())]
    if config.device:
        if flash := [cd for cd in cd_ids.values() if cd.board == config.device and cd.ci_id in own]:
            return [load_ci_cd(flash[0].ci_id, flash[0].cd_id)]
        entry = load_config().devices.get(config.device)
        own = [name for name in own if entry and name in entry.ci_ids]
    return [load_id(name) for name in own]


def full_pipeline(config: PipelineConfig, project: Path) -> PipelineConfig | None:
    """Return the whole pipeline of the board, PL-<board>-CI-CD-CT-<kind>-Full-<NNN>, if it builds this project and has not found the bug itself."""
    good, bad = load_pipelines()
    for name in sorted({*good, *bad}):
        if name.startswith(f"PL-{config.board.removeprefix('BD-')}-CI-CD-CT-") and "-Full-" in name:
            full = load_pipeline(name)  # it raises an error for broken settings, so that nothing is merged without this test
            words = [word.strip("\"'") for word in full.script.split()]
            sources = [ci.directory for ci_id, ci in load_ids()[0].items() if ci_id in words] or [full.directory]
            if any(source.resolve().is_relative_to(project.resolve()) for source in sources):
                return full if name != config.name else None
    return None


def steps_of(config: PipelineConfig, bug: Bug, project: Path) -> str:
    """Return what runs, in its order, for the question."""
    return ", then ".join([*(build.name for build in builds_of(config, project)), ", ".join(bug.test_ids) if config.kind == "test" else config.name])


def repeats_of(bug: Bug) -> int:
    """The tests have to pass as often as they ran before."""
    return max([*bug.runs_of.values(), *([] if bug.runs_of else [bug.runs]), 1])


def describe(records: Records, patch: Patch) -> str:
    """Return what the server does after a yes, for the question."""
    try:
        bug = records.bug(patch.bug_id)
        config, repeat = test_of(bug), repeats_of(bug)
        jobs = steps_of(config, bug, records.project_of(patch))
    except ToolError as exc:
        return f"The server applies it. It cannot test it by itself: {exc}"
    settings = load_patches_config()
    steps = ["applies it", *["commits it"] * settings.commit, *["pushes the branch"] * settings.push]
    board = f" on {config.board_id}" if config.board_id not in ("", NO_BOARD) else ""
    real = " This changes the real board." if bug.mode == "hil" else ""
    return f"The server then {', '.join(steps)}, and runs {jobs}{board}{f' {repeat} times' if repeat > 1 else ''}.{real}"


def require_free(project: Path) -> None:
    """Refuse to change a source while something builds it."""
    name = project_name(project)
    if busy := [claim for claim in main_client().status() if claim.command != STOPS and (claim.resource.startswith(f"{name}#") or not claim.resource.startswith("project/") and str(project) in claim.resource)]:
        raise DeviceBusy(f"{busy[0].resource} is still running, and would see the change in the middle of its work. Wait for its end.")
    check_project(project)


def follow(records: Records, patch_id: str, config: PipelineConfig | None = None, wait_seconds: float = 0, tell: Callable[[str], None] = print, publish: bool = True) -> Followed:
    """Apply an approved patch and test it. DeviceBusy means that nothing was tested, so it can start again later."""
    patch = records.patch(patch_id)
    if patch.state != "approved":
        raise ToolError(f"{patch_id} is {patch.state}. Only an approved patch may be applied.")
    settings, bug, project = load_patches_config(), records.bug(patch.bug_id), records.project_of(patch)
    if settings.apply == "yocto":
        raise ToolError(f'With apply = "yocto", an AI agent has to name the recipe for {patch_id}, with apply_patch.')
    if not project.is_dir():
        raise ToolError(f"There is no project {project}. Set project in [folders] of server.toml.")
    config = config or test_of(bug)
    require_everything(config)
    name = project_name(project)

    def reserve() -> None:
        require_free(project)
        reserve_project(name, AGENT, f"apply and test {patch_id}", LOCK_SECONDS)

    when_free(reserve, wait_seconds, tell)
    before = ""
    try:
        patch = records.patch(patch_id)
        if patch.state != "approved":  # somebody has rejected it while this one waited for the project
            raise ToolError(f"{patch_id} is {patch.state} now. Nothing was changed.")
        before = git(project, "branch", "--show-current")
        done = _apply(records, patch, project, tell)
        jobs = check(config, project, repeats_of(bug), f"test {patch_id}", wait_seconds, tell)
        _, reports, job = jobs[-1]
        records.tested(patch_id, run_ids(jobs), "tested")
        _push_again(project, done, tell)
        result = _record(records, patch_id, done, reports, job, flashed_in(jobs))
    finally:
        with suppress(ToolError):  # the next patch begins there again. Without a commit, the change stays where it is
            if settings.commit and before and not git(project, "status", "--porcelain", "--untracked-files=no"):
                git(project, "switch", "--quiet", before)
        locks.release(name)
    if publish:
        _publish(jobs, patch, tell)
    return result


def _push_again(project: Path, done: Applied, tell: Callable[[str], None]) -> None:
    """Try the push once more if it has not worked: a verified patch is never looked at again."""
    if not load_patches_config().push or not done.commit or done.pushed:
        return
    try:
        push(project, done.branch)
        done.pushed = True
        tell(f"Pushed: {done.branch}")
    except ToolError as exc:
        done.warnings.append(str(exc))
        tell(f"Warning: {done.branch} is only on this server: {exc}")


def _apply(records: Records, patch: Patch, project: Path, tell: Callable[[str], None]) -> Applied:
    settings, branch = load_patches_config(), f"fix/{patch.patch_id.lower()}"
    if settings.branch and settings.commit and _has(project, branch) and _contains(project, branch, patch):  # an earlier start was interrupted after this step
        git(project, "switch", "--quiet", branch)
        return Applied(patch.patch_id, str(project), branch, [], git(project, "rev-parse", "--short", "HEAD"))
    start = source_of_run(load_result_dir(), patch.failed_run)[1] if settings.branch and settings.commit else ""
    if start and start != branch and (_has(project, start) or _has(project, f"origin/{start}", "remotes")):
        if changed := git(project, "status", "--porcelain", "--untracked-files=no"):
            raise ToolError(f"The project has changes that are not committed:\n{changed[:1000]}")
        git(project, "switch", "--quiet", start)  # the bug, and so the lines of the patch, are in this branch
    elif start and start != branch:
        tell(f"Warning: the branch {start} of the failed run does not exist any more. The patch begins at {git(project, 'branch', '--show-current')}")
    done = bring_in(project, patch, settings)
    records.applied(patch.patch_id, f"applied to the source on the branch {done.branch} by {AGENT}", done.commit)
    tell(f"Applied on the branch {done.branch}{f', commit {done.commit}' if done.commit else ', not committed: commit = false in [patches]'}{', pushed' if done.pushed else ''}")
    for warning in done.warnings:
        tell(f"Warning: {warning}")
    if settings.commit and not done.commit:
        raise ToolError(f"{patch.patch_id} is applied, but not committed, so it was not tested.")
    return done


def _has(project: Path, branch: str, kind: str = "heads") -> bool:
    try:
        git(project, "rev-parse", "--verify", "--quiet", f"refs/{kind}/{branch}")
    except ToolError:
        return False
    return True


Job = tuple[PipelineConfig, list[PipelineReport], ResultFolder]


def check(config: PipelineConfig, project: Path, repeat: int, purpose: str, wait_seconds: float, tell: Callable[[str], None]) -> list[Job]:
    """Build the source, bring it onto the board, and test it. It ends with the first job that fails; the last one is the result.

    The board stays reserved in between, so that nobody else can flash it before the test.
    """
    jobs: list[Job] = []
    try:
        for build in builds_of(config, project):
            jobs.append((build, *_test(build, 1, purpose, wait_seconds, tell, keep=True)))
            if not all(report.passed for report in jobs[-1][1]):
                return jobs
        return [*jobs, (config, *_test(config, repeat, purpose, wait_seconds, tell))]
    finally:
        _release(config)


def flashed_in(jobs: list[Job]) -> str:
    """Return the job that has brought the build onto the board just before the test, or ""."""
    return next((job.path.name for config, _, job in reversed(jobs[:-1]) if config.device and job.path), "")


def _release(config: PipelineConfig) -> None:
    if config.device and locks.held(config.device):
        with suppress(ToolError):  # expired
            locks.release(config.device)


def run_ids(jobs: list[Job]) -> list[str]:
    return [job.path.name for _, _, job in jobs if job.path]


def _test(config: PipelineConfig, repeat: int, purpose: str, wait_seconds: float, tell: Callable[[str], None], keep: bool = False) -> tuple[list[PipelineReport], ResultFolder]:
    time.sleep(1.1)  # a job counts only if its RUN_ID, in whole seconds, is later than the approval
    job, reports = pipeline_runs.result_folder(config, load_result_dir()), []
    job.planned = repeat
    needs = resources_of(config)
    try:
        for index in range(repeat):
            if config.device:
                when_free(lambda: lock_for(config.device, AGENT, purpose, LOCK_SECONDS), wait_seconds, tell, needs=needs)
            run_id = when_free(lambda: pipeline_runs.start(config, job), wait_seconds, tell, needs=() if config.device else needs)
            if not index:
                tell(f"Test: {config.name}, RUN_ID {run_id}")
            while not (report := pipeline_runs.report(run_id, LOOK_SECONDS)).finished:
                pass
            reports.append(report)
            tell(f"Run {index + 1} of {repeat}: {'passed' if report.passed else 'failed'}")
            if not report.passed:
                break  # the bug is still there, so more runs say nothing new
    finally:
        if not keep:
            _release(config)
        job.discard()
    return reports, job


def _record(records: Records, patch_id: str, done: Applied, reports: list[PipelineReport], job: ResultFolder, flashed: str) -> Followed:
    run_id = job.path.name if job.path else ""
    try:
        if failed := [report for report in reports if not report.passed]:
            raise ToolError(describe_problems(failed)[:1000] or "a step has failed")
        records.update_patch(patch_id, "verified", "", run_id, done.commit, AGENT, flashed=flashed)
    except ToolError as exc:
        records.followed(patch_id, f"not verified in {run_id}: {' '.join(str(exc).split())[:300]}")
        return Followed(False, f"{patch_id} is applied on {done.branch}, but not verified in {run_id}: {exc}", run_id)
    missing = ", which is only on this server, because the push has failed" if load_patches_config().push and not done.pushed else ""
    return Followed(True, f"{patch_id} is verified: all tests have passed in {run_id}. The change is on the branch {done.branch}{missing}.", run_id)


def _publish(jobs: list[Job], patch: Patch, tell: Callable[[str], None]) -> None:
    if not has_db_branch():
        return
    try:
        for config, reports, job in jobs:
            db_branch.publish(config, job, reports, issue=patch.issue)
        db_branch.publish_server()  # the pages of the patches
        tell("The result is on its way to the site.")
    except Exception as exc:  # the result itself is on the server
        tell(f"Not on the site yet: {exc}")
