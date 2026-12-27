"""The Profiling MCP: CPU and memory use of the processes on the server.

The Main MCP starts this process with the first request and keeps its queues. profiling_job() is the side of the client.
"""

import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from main_mcp.sub_mcp import area_job, serve_area
from sub_mcp.profiling import kernel_state
from sub_mcp.profiling.kernel_log import read_server
from sub_mcp.profiling.profiler import largest_processes, profile_process


def _cpu(pid: int, seconds: int) -> list[dict]:
    return [asdict(entry) for entry in profile_process(pid, seconds)]


def _memory(limit: int) -> list[dict]:
    return [asdict(entry) for entry in largest_processes(limit)]


def _kernel_log() -> list[dict]:
    return [asdict(message) for message in read_server()]


ACTIONS = {"cpu": _cpu, "memory": _memory, "kernel_log": _kernel_log, "kernel_state": kernel_state.read_server}


def profiling_job(action: str, **arguments: object) -> Any:
    return area_job("profiling", ACTIONS, action, **arguments)


if __name__ == "__main__":
    sys.exit(serve_area(Path(sys.argv[1]), ACTIONS))
