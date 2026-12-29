"""The waiting line knows the channels of each job, so it can tell when each one starts."""

from datetime import datetime, timedelta

import pytest

from main_mcp import queue_plan
from main_mcp.locks import DeviceBusy, Waiting
from main_mcp.main_mcp import Claim
from main_mcp.mcp_status import run_time
from pipeline_runner.results import TimeEstimate
from sub_mcp.cli.cli_mcp import describe_busy

UART, JTAG, SCOPE = "IF-TA-UART-A-0403:6010-B", "IF-TA-JTAG-A-0403:6010-A", "IF-EQ-USB-scope-0403:6014"


@pytest.fixture
def times(connect, monkeypatch):
    """Each run takes 100 s, and has begun 40 s ago."""
    usual = lambda *_: TimeEstimate(5, 100, 150, "", "")  # noqa: E731
    monkeypatch.setattr("main_mcp.mcp_status.run_estimate", lambda claim: usual() if " in " in claim.resource else None)
    monkeypatch.setattr(queue_plan, "estimate_end", lambda _, name, *rest: None if name == "PL-New" else usual())
    return lambda claims: {claim.resource: run_time(claim) for claim in claims}


def test_each_job_in_the_line_has_its_channels_and_its_start(times):
    now = datetime.now().astimezone()
    since = (now - timedelta(seconds=40)).isoformat()
    claims = [
        Claim("pipeline/PL-A in /p", "1", 1, None, "pipeline", "BD-A", since, "", run_id="20260115-100000-PL-A"),
        Claim("BD-A", "1", 1, None, "claude", "PL-A", since, "", run_id="20260115-100000-PL-A", equipments=[UART, JTAG]),
    ]

    def waits(name, *channels):
        return Waiting("codex", name, now.timestamp() - 5, ["BD-A"] if UART in channels else ["scope"], hardware=[f"pipeline/{name} in /p", *channels])

    line = [waits("PL-B", UART, JTAG), waits("PL-C", UART, JTAG), waits("PL-D", SCOPE), waits("PL-New", UART), waits("PL-E", UART)]
    second, third, other, new, last = queue_plan.plan_queue(line, claims, times(claims))
    assert second.ids == ["PL-B"] and second.channels == [JTAG, UART] and f"{UART}, used by RUN_ID 20260115-100000-PL-A" in second.waits_for
    assert (second.starts_in_seconds, second.latency_seconds, second.usual_seconds) == (60, 65, 100)
    assert (third.starts_in_seconds, third.latency_seconds, third.behind) == (160, 165, ["1. codex: PL-B"])
    assert (other.starts_in_seconds, other.waits_for, other.behind) == (0, [], [])  # no channel in common, so nobody holds it up
    assert new.starts_in_seconds == 260 and new.usual_seconds is None
    assert last.starts_in_seconds is None and last.latency_seconds is None  # nobody knows how long PL-New takes: no guess


def test_a_command_and_an_issue_get_the_reason(times, monkeypatch):
    since = (datetime.now().astimezone() - timedelta(seconds=40)).isoformat()
    claims = [
        Claim("pipeline/PL-A in /p", "1", 1, None, "pipeline", "BD-A", since, "", run_id="20260115-100000-PL-A"),
        Claim("BD-A", "1", 1, None, "claude", "PL-A", since, "", run_id="20260115-100000-PL-A", equipments=[UART]),
    ]
    command = Waiting("terminal", "PL-B", datetime.now().timestamp(), ["BD-A"], command=True, hardware=["pipeline/PL-B in /p", UART])
    client = type("Client", (), {"status": lambda self: claims, "waiting": lambda self: [command]})()
    monkeypatch.setattr("main_mcp.locks.main_client", lambda: client)
    issue = queue_plan.plan_job("github-issue", "issue #7", [UART])
    assert issue.waits_for == [f"{UART}, used by RUN_ID 20260115-100000-PL-A"]
    assert issue.behind == [] and queue_plan.describe_start(issue) == "in about 1 min, latency 1 min"  # it goes before the command
    assert queue_plan.plan_job("terminal", "another", [UART], command=True).starts_in_seconds == 160
    text = describe_busy(DeviceBusy("used", "BD-A", "claude", "PL-A", since), needs=[UART])
    assert f"  Channel  {UART}, used by RUN_ID 20260115-100000-PL-A" in text and "  Free     in about" in text
