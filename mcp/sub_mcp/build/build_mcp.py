"""The Build MCP: runs only the build steps of a pipeline, and simulates Verilog.

The Main MCP starts this process with the first request and keeps its queues. build() is the side of the client.
"""

import os
import sys
import threading
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import CD_ID, PipelineConfig, load_pipeline, load_result_dir, select_worktree
from main_mcp.locks import main_client
from main_mcp.mcp_status import BUILD, SINGLE_BUILD
from main_mcp.sub_mcp import area_job, serve_area
from pipeline_runner.result_folders import board_of
from pipeline_runner.pipeline import Issue, PipelineReport, PipelineRuns, StepReport
from pipeline_runner.results import ResultFolder
from sub_mcp.boards.devices import JOB_LOCK_SECONDS, PipelineActions, locks, run_name

from sub_mcp.build.rtl_simulation import simulate, waveform


class _BuildActions(PipelineActions):
    """Registers a build like a run of its pipeline, so that both never work in the same directory at once."""

    def __init__(self, agent: str, reserved: bool) -> None:
        super().__init__()
        self._agent, self._reserved = agent, reserved  # the agent has reserved the project itself, in its own process

    def _register(self, config: PipelineConfig, job: object) -> None:
        locks.acquire(run_name(config), self._agent, SINGLE_BUILD, JOB_LOCK_SECONDS, job, [BUILD])

    def _instruments(self, config: PipelineConfig) -> list[str]:
        return []

    def _user(self, config: PipelineConfig) -> tuple[str, str]:
        return self._agent, SINGLE_BUILD

    def _take_project(self, config: PipelineConfig, name: str) -> None:
        if not self._reserved:
            super()._take_project(config, name)


_builds: dict[int, tuple[PipelineRuns, str]] = {}  # the running build of each thread
_all_runs: list[PipelineRuns] = []  # they keep temporary results until this process ends


def build_config(pipeline: str, worktree: str | None) -> PipelineConfig:
    """Return only the build steps of a pipeline, or the job of a CI_ID, which builds, verifies, and keeps the build."""
    if CD_ID.fullmatch(pipeline.partition("@")[0]):
        raise ToolError(f"{pipeline} writes onto a board. Build its CI_ID instead, or run it with run_pipeline.")
    config = select_worktree(load_pipeline(pipeline, one_step=True), worktree)
    if config.kind == "CI":
        return config
    if config.script:
        raise ToolError(f"{pipeline} is a script, so its build cannot run alone. Use a CI_ID, such as CI-HELLO-001.")
    if not config.build:
        raise ToolError(f"Pipeline {pipeline} has no build steps.")
    return replace(config, device=None, firmware=None, deploy=[], test=[], check=[])


def build_folder(runs: PipelineRuns, pipeline: str, config: PipelineConfig) -> ResultFolder:
    """Return the result folder of a build. The name keeps builds out of the statistics of the whole pipeline."""
    if config.kind == "CI":
        return runs.result_folder(config, load_result_dir())
    device = load_pipeline(pipeline, one_step=True).device
    return runs.result_folder(replace(config, name=f"{pipeline}-build"), load_result_dir(), board_of(device) if device else "")


def _build(pipeline: str, worktree: str | None, agent: str, search_path: str, folder: str, reserved: bool = False) -> dict:
    config = build_config(pipeline, worktree)
    runs = PipelineRuns(_BuildActions(agent, reserved))
    # This process was started by a service. The toolchains are in the search path of the agent.
    if config.kind == "CI":
        own = config.variables["PATH"].removesuffix(os.environ.get("PATH", os.defpath))
        config = replace(config, variables=config.variables | {"PATH": own + search_path})
    else:
        steps = [replace(step, command=["/usr/bin/env", f"PATH={search_path}", *step.command]) for step in config.build]
        config = replace(config, build=steps)
    results = build_folder(runs, pipeline, config)
    results.path = Path(folder)  # the agent has its RUN_ID already
    run_id = runs.start(config, results)
    _all_runs.append(runs)
    _builds[threading.get_ident()] = runs, run_id
    try:
        while not (report := runs.report(run_id, 60)).finished:
            pass
    finally:
        del _builds[threading.get_ident()]
    return asdict(report)


def _stop(thread: int) -> None:
    """The agent of a build is gone."""
    if build := _builds.get(thread):
        runs, run_id = build
        runs.request_stop(run_id)


def _end() -> None:
    for runs in _all_runs:
        runs.close()


ACTIONS = {"build": _build, "simulate": simulate, "waveform": waveform}


def build(pipeline: str, worktree: str | None, agent: str, folder: Path, reserved: bool = False) -> PipelineReport:
    search_path = os.environ.get("PATH", os.defpath)
    report = area_job("build", ACTIONS, "build", pipeline=pipeline, worktree=worktree, agent=agent, search_path=search_path, folder=str(folder), reserved=reserved)
    steps = [StepReport(**step | {"issues": [Issue(**issue) for issue in step["issues"]]}) for step in report["steps"]]
    return PipelineReport(**report | {"steps": steps})


def build_job(action: str, **arguments: object) -> dict:
    return area_job("build", ACTIONS, action, **arguments)


if __name__ == "__main__":
    sys.exit(serve_area(Path(sys.argv[1]), ACTIONS, _stop, _end))
