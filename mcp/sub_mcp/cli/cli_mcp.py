"""The CLI MCP: commands that a person or cron starts in a terminal, such as lnxdev-cli run.

They come after all AI agents and GitHub issues. If one of these needs a device or project that a command uses, the Main
MCP tells it here, and the command stops: at once in a build or test, but only after the end of a flash. It has no process
of its own: the command itself does the work, so that its output and Ctrl+C stay in the terminal.
"""

import contextlib
import sys
import time
from collections.abc import Iterable

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import PipelineConfig, load_config
from main_mcp.locks import DeviceBusy, hardware_of, main_client, this_is_a_command, when_free
from main_mcp.main_mcp import STOPS
from main_mcp.queue_plan import describe_start, plan_job
from sub_mcp.boards.devices import JOB_LOCK_SECONDS, lock_for, locks, resources_of


def describe_busy(exc: DeviceBusy, waited: float = 0, needs: Iterable[str] = ()) -> str:
    """Return what a person in a terminal has to see: that something is in use, by whom, for what, and what to do."""
    title = "IN USE BY ANOTHER JOB" + (f", also after {waited:g} s" if waited else "") + ": nothing more was started"
    if sys.stderr.isatty():
        title = f"\033[1;31m{title}\033[0m"
    rows = [("In use", exc.device), ("Used by", exc.user), ("For", exc.purpose), ("Since", exc.since)]
    rows = [row for row in rows if row[1]] if exc.device else [("Reason", str(exc))]
    with contextlib.suppress(ToolError):  # the reason is more important than the time
        if needs := set(needs) or ({exc.device, *hardware_of(exc.device)} if exc.device in load_config().devices else set()):
            job = plan_job("terminal", "command", needs, command=True)
            rows += [("Channel", text) for text in job.waits_for if text.startswith("IF-")]
            rows += [("Before", text) for text in job.behind] + [("Free", describe_start(job).partition(", latency")[0])]
    rows += [("To wait", "add --wait 600, in seconds")] if not waited else []
    return "\n".join([title, *(f"  {name:<8} {value}" for name, value in [*rows, ("See all", "lnxdev-cli status")])])


class MadeRoom(Exception):
    """This command has stopped, because an AI agent or a GitHub issue needs what it uses."""


class CommandJob:
    """One command that uses the board, the instruments, and the project of a pipeline."""

    def __init__(self, config: PipelineConfig, agent: str, wait_seconds: float) -> None:
        this_is_a_command(STOPS)
        self._config, self._agent, self._wait = config, agent, wait_seconds

    def reserve(self) -> None:
        """Take the board, or extend its lock before the next run. With --wait, stand in line for it."""
        if device := self._config.device:
            when_free(lambda: lock_for(device, self._agent, f"pipeline {self._config.name}"[:200], JOB_LOCK_SECONDS), self._wait, needs=resources_of(self._config))

    def release(self) -> None:
        if self._config.device and locks.held(self._config.device):
            locks.release(self._config.device)

    @staticmethod
    def wanted_by() -> str:
        """Return the agent or issue that needs something of this command, or ""."""
        return main_client().request("wanted")["who"]

    def pause(self, seconds: float) -> str:
        """Wait between two runs. Return who needs the board meanwhile, or ""."""
        end = time.monotonic() + seconds
        while not (who := self.wanted_by()) and (left := end - time.monotonic()) > 0:
            time.sleep(min(left, 0.5))
        return who

    def make_room(self, who: str) -> str:
        """Give everything to an agent or issue. With --wait, get it back afterwards and return "", else why the command ends."""
        self.release()
        if not self._wait:
            return f"{who} needed a device or project of this command, and comes first. With --wait, it goes on afterwards."
        try:
            self.reserve()
        except ToolError as exc:
            return str(exc)
        return ""
