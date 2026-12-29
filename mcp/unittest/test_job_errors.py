"""A job names what it uses, so the server tells before its start what is missing."""

import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import job_errors
from main_mcp.config import load_pipelines
from main_mcp.job_errors import Known, errors_of, require_everything
from main_mcp.main_mcp import Claim
from pipeline_runner.pipeline_cli import describe_pipeline

EXTRA = """
[devices.BD-GONE]
serial = "/dev/lnxdev-no-such-port"

[devices.BD-HERE]
serial = "/dev/null"

[pipelines.gone]
directory = "DIR"
device = "BD-GONE"
build = { make = { command = ["true"] } }
test = { all = { command = ["true"] } }

[pipelines.here]
directory = "DIR"
device = "BD-HERE"
build = { make = { command = ["true"] } }
test = { all = { command = ["true"] } }
"""


@pytest.fixture
def pipelines(tmp_path, connect, monkeypatch):
    path = tmp_path / "target_boards.toml"
    with path.open("a") as file:
        file.write(EXTRA.replace("DIR", str(tmp_path)))
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(path))
    monkeypatch.setattr(job_errors, "USB_SECONDS", 0)
    return load_pipelines()[0]


def test_a_missing_cable_is_known_before_the_start(pipelines):
    assert errors_of(pipelines["here"]) == []
    require_everything(pipelines["here"])
    [error] = errors_of(pipelines["gone"])
    assert error == "IF-TA-UART-GONE missing: /dev/lnxdev-no-such-port does not exist. Is the cable connected?"
    with pytest.raises(ToolError, match="^error: gone cannot start. Reason: IF-TA-UART-GONE missing: "):
        require_everything(pipelines["gone"])
    assert f"\n  error: {error}\n" in describe_pipeline(pipelines["gone"], Known())
    assert "  error: " not in describe_pipeline(pipelines["here"], Known())


def test_a_board_that_comes_back_in_time_is_no_error(pipelines, monkeypatch):
    """A reset takes a board away from the USB for a moment."""
    answers = [["IF-TA-UART-GONE missing: x"], []]
    monkeypatch.setattr(job_errors, "USB_SECONDS", 5)
    monkeypatch.setattr(job_errors, "errors_of", lambda config: answers.pop(0))
    require_everything(pipelines["gone"])
    assert not answers


def test_a_job_waits_until_a_new_channel_can_be_used(pipelines, monkeypatch):
    answers = [["IF-TA-UART-HERE"], []]
    monkeypatch.setattr(job_errors, "USB_SECONDS", 5)
    monkeypatch.setattr(job_errors, "new_channels", lambda config: answers.pop(0))
    require_everything(pipelines["here"])
    assert not answers


def test_who_has_the_channels_of_a_job_now(pipelines):
    claims = [Claim("BD-A", "c", 1, None, "claude", "PL-A", "", "", equipments=["IF-TA-JTAG-A"], run_id="20260115-100000-PL-A"), Claim("scope", "c", 1, None, "codex", "look", "", "", equipments=["IF-EQ-USB-scope"])]
    now = Known(claims=claims)
    assert now.in_use(["IF-TA-JTAG-A", "IF-TA-UART-B"]) == ["IF-TA-JTAG-A, used by RUN_ID 20260115-100000-PL-A"]
    assert now.in_use(["IF-EQ-USB-scope"]) == ["IF-EQ-USB-scope, used by codex: look"] and now.in_use([]) == []


def test_agents_see_the_error_and_are_refused_at_once(pipelines, connect):
    async def ask():
        async with connect("one") as client:
            listed = {entry["name"]: entry["error"] for entry in (await client.call_tool("get_pipelines", {})).structured_content["result"]}
            assert listed["here"] == "" and listed["gone"].startswith("IF-TA-UART-GONE missing: ")
            refused = await client.call_tool("run_pipeline", {"pipeline": "gone"})
            assert refused.is_error and "error: gone cannot start. Reason: IF-TA-UART-GONE missing" in refused.content[0].text

    asyncio.run(ask())
