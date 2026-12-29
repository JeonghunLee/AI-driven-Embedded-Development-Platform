"""When does each waiting job start? The Main MCP knows the channels of every job, who uses them, and how long that usually takes."""

import os
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import TYPE_CHECKING

from main_mcp.config import is_board, load_config, load_pipelines, load_result_dir
from main_mcp.main_mcp import Claim
from pipeline_runner.results import estimate_end

if TYPE_CHECKING:
    from main_mcp.locks import Waiting
    from main_mcp.mcp_status import RunTime

RUN_KINDS = ("pipeline", "test", "CI", "CD")


@dataclass
class QueuedJob:
    """A job in the waiting line. Its latency is the time from its request to its start."""

    place: int  # 1 is the next one
    job: str
    run_id: str
    ids: list[str]  # what it runs, and where: PIPELINE_ID, CI_ID, CD_ID, or CT_ID, and the BOARD_ID
    channels: list[str]  # everything that it needs: its IF-, and each CI_ID and CD_ID
    waits_for: list[str]  # those that are in use, each with the RUN_ID that has it
    waited_seconds: int
    starts_in_seconds: int | None = None  # None: too few earlier runs for an estimate
    latency_seconds: int | None = None
    usual_seconds: int | None = None  # how long it runs then itself
    behind: list[str] = field(default_factory=list)  # jobs before it in the line that need one of its channels


def _occupied(claim: Claim) -> set[str]:
    """Return what is in use with a claim. A run also uses its board, with the instruments of the board."""
    devices = load_config().devices
    return claim.hardware() | ({claim.purpose, *devices[claim.purpose].equipments} if claim.purpose in devices else set())


def _usual_seconds(waiter: "Waiting") -> int | None:
    """How long does a waiting job take? A job that repeats its run counts once, because the line does not know how often."""
    devices = load_config().devices
    board = next((name for name in sorted(waiter.hardware) if name in devices and is_board(devices[name])), None)
    for name in waiter.hardware:
        kind, _, rest = name.partition("/")
        run, found, directory = rest.partition(" in ")
        if found and kind in RUN_KINDS:
            directory = directory.rpartition(", ")[0] if kind == "test" else directory
            estimate = estimate_end(load_result_dir(), run, directory, board, datetime.now().astimezone().isoformat())
            return round(estimate.usual_seconds) if estimate else None
    return None


def _ids(waiter: "Waiting") -> list[str]:
    """Return what a waiting job runs, then what a pipeline has inside, and its boards."""
    from sub_mcp.boards.devices import channels_of  # it needs the status

    devices, found = load_config().devices, []
    for name in waiter.hardware:
        kind, _, rest = name.partition("/")
        run, inside, directory = rest.partition(" in ")
        if inside and kind in RUN_KINDS:
            found.append(directory.rpartition(", ")[2].split()[0] if kind == "test" else run)
            if config := load_pipelines()[0].get(run):
                found += [one for one in channels_of(config) if one.startswith(("CI-", "CD-"))]
    return list(dict.fromkeys(found + sorted(name for name in waiter.hardware if name in devices and is_board(devices[name]))))


def plan_queue(line: "list[Waiting]", claims: list[Claim], times: "dict[str, RunTime]") -> list[QueuedJob]:
    """Go through the line in its order: a job starts when everything that it needs is free, and then uses it itself."""
    free: dict[str, float | None] = {}  # in how many seconds; None: nobody knows
    users: dict[str, str] = {}
    for claim in claims:
        same = [other for other in claims if other.client == claim.client and (other is claim or claim.run_id and other.run_id == claim.run_id)]
        known = [times[other.resource] for other in same if times[other.resource].estimate]
        project = claim.resource.startswith("project/")  # it is free before the tests, if CI keeps the build; everything else is kept for all repetitions
        left = max((time.left_seconds if project else time.all_left_seconds for time in known), default=None)
        for name in _occupied(claim):
            free[name] = left if free.get(name) is None else free[name] if left is None else max(left, free[name])
            users[name] = f"RUN_ID {claim.run_id}" if claim.run_id else users.get(name, f"{claim.agent}: {claim.purpose}")
    planned, before = [], []
    for number, waiter in enumerate(line, 1):
        wanted = {*waiter.hardware, *waiter.resources}
        used = sorted(name for name in wanted if name in free)
        starts = None if any(free[name] is None for name in used) else max((free[name] for name in used), default=0)
        usual, waited = _usual_seconds(waiter), max(0, round(datetime.now().timestamp() - waiter.since))
        shown = [name for name in used if name.startswith("IF-")] or [name for name in used if "/" not in name] or used
        job = QueuedJob(number, f"{waiter.agent}: {waiter.purpose}", waiter.run_id, ids := _ids(waiter),
                        [name for name in ids if name.startswith(("CI-", "CD-"))] + sorted(name for name in wanted if name.startswith("IF-")),
                        [f"{name}, used by {users[name]}" for name in shown if name in users], waited, usual_seconds=usual)  # fmt: skip
        job.behind = [f"{other.place}. {other.job}" for other, theirs in before if theirs & wanted]
        planned.append(job if starts is None else replace(job, starts_in_seconds=round(starts), latency_seconds=waited + round(starts)))
        before.append((job, wanted))
        for name in wanted:
            free[name] = None if starts is None or usual is None else starts + usual
    return planned


def plan_job(agent: str, purpose: str, needs: Iterable[str], since: float | None = None, command: bool = False) -> QueuedJob:
    """Ask the Main MCP why a job cannot start now, and when it can: for a GitHub issue, which looks again later, and for a command that does not wait."""
    from main_mcp.locks import Waiting, main_client  # they need the status
    from main_mcp.mcp_status import run_time

    client = main_client()
    claims = [claim for claim in client.status() if claim.pid != os.getpid()]
    line = [waiter for waiter in client.waiting() if (waiter.agent, waiter.purpose) != (agent, purpose)]
    before = [waiter for waiter in line if command or not waiter.command]  # commands are behind all others
    job = Waiting(agent, purpose, since or datetime.now().timestamp(), [], command, hardware=sorted(needs))
    return plan_queue([*before, job], claims, {claim.resource: run_time(claim) for claim in claims})[-1]


def describe_start(job: QueuedJob) -> str:
    from main_mcp.mcp_status import describe_seconds

    if job.starts_in_seconds is None:
        return "not known: too few earlier runs"
    if not job.starts_in_seconds and job.waits_for:
        return "at any moment: the job before takes longer than usual"
    return f"in about {describe_seconds(job.starts_in_seconds)}, latency {describe_seconds(job.latency_seconds)}"
