"""Where a job has run: the server, the board, its source, and the instruments. Every result begins with it."""

from __future__ import annotations

import subprocess
from functools import cache
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import NO_BOARD, PipelineConfig, load_config, load_db_branch_config, load_ids, load_projects
from pipeline_runner.result_folders import board_of_designs
from pipeline_runner.server_info import read_system, software_version
from sub_mcp.boards.devices import channels_of, tested_hardware

NO_GIT = "not in Git yet"


@cache
def _server() -> dict[str, str]:
    system = dict(read_system())
    return {
        "Server OS": f"{system['OS']}, kernel {system['Kernel']}",
        "Server hardware": f"{system['Processor']}, {system['Memory']}, {system['Runs in']}",
        "Server software": software_version(),
    }


def git_commit(directory: Path) -> str:
    """Return the commit of a project, with "-dirty" if files have changed since. Empty: it is not in Git."""
    try:
        process = subprocess.run(["git", "-C", str(directory), "describe", "--always", "--dirty", "--exclude=*"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return process.stdout.strip() if process.returncode == 0 else ""


def board_source(config: PipelineConfig) -> str:
    """Return the commit of the source of the target board: that of its CI_IDs, the pipeline, or the project of the server."""
    places = []
    if config.board != NO_BOARD:
        try:
            ci_ids, cd_ids, _ = load_ids()
            board = load_config().devices.get(config.board)
            names = [*(cd.ci_id for cd in cd_ids.values() if cd.board == config.board), *(board.ci_ids if board else [])]
            places = [ci_ids[name].directory for name in names if name in ci_ids]
        except ToolError:
            pass
    try:
        project = load_projects().default
    except ToolError:
        project = None
    places.extend([*([config.directory] if config.kind != "test" else []), *([project] if project else [])])
    return next(filter(None, map(git_commit, places)), NO_GIT)


def describe_environment(config: PipelineConfig, label: str, hw_ids: list[str]) -> dict[str, str]:
    """Return the same rows for every kind of result. "-": it does not apply. label is that of the board, such as "HIL BD-ESP32"."""
    try:
        server = load_db_branch_config().server
    except ToolError:
        server = ""
    board, equipment = tested_hardware(config)
    return {
        "Server": server or "-",
        **_server(),
        "**BOARD_ID**": board_of_designs(board, hw_ids),
        "HW_ID": ", ".join(hw_ids) or "-",
        "Source of the board": board_source(config),
        "Equipment": equipment,
        "Channels": ", ".join(channels_of(config)) or "none",
        "Fixture Mode": config.variables.get("FIXTURE_MODE") or (mode if (mode := label.partition(" ")[0].lower()) in ("hil", "mock") else "-"),
    }
