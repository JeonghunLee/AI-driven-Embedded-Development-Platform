"""An agent without a shell reads every line that a job has stored."""

import asyncio
import os

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from pipeline_runner.job_logs import MOST_CHARACTERS, read_log


@pytest.fixture
def job(tmp_path):
    folder = tmp_path / "result" / "board-a" / "20260115-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001"
    folder.mkdir(parents=True)
    (folder / "run-001-log-uart.log").write_text("".join(f"tick {number}\n" for number in range(1, 5001)) + "Error: i2c\n")
    (folder / "run-001-test-a.vcd").write_bytes(b"\0")
    (tmp_path / "secret.log").write_text("secret")
    os.symlink(tmp_path / "secret.log", folder / "link.log")
    return folder


def test_every_line_can_be_read(job):
    assert [entry.name for entry in read_log(job).files] == ["run-001-log-uart.log", "run-001-test-a.vcd"]
    lines, start = [], 1
    while start:
        part = read_log(job, "run-001-log-uart.log", start_line=start, most_lines=1000)
        lines, start = lines + part.lines, part.next_line
    assert len(lines) == part.total_lines == 5001 and lines[0] == "1: tick 1" and lines[-1] == "5001: Error: i2c"


def test_search(job):
    part = read_log(job, "run-001-log-uart.log", search="error|tick 4999$")
    assert part.lines == ["4999: tick 4999", "5001: Error: i2c"] and part.found == 2 and part.next_line is None
    part = read_log(job, "run-001-log-uart.log", search="tick", most_lines=2, start_line=10)
    assert part.lines == ["10: tick 10", "11: tick 11"] and part.next_line == 12 and part.found == 5000


def test_long_lines_do_not_stop_it(job):
    (job / "long.log").write_text(("x" * 100_000 + "\n") * 20)
    lines, start = 0, 1
    while start:
        part = read_log(job, "long.log", start_line=start)
        assert part.lines and "more characters" in part.lines[0] and sum(map(len, part.lines)) <= MOST_CHARACTERS + 5000
        lines, start = lines + len(part.lines), part.next_line
    assert lines == 20


def test_only_files_of_the_job(job):
    for name in ("../../../secret.log", "link.log", "/etc/passwd", "none.log"):
        with pytest.raises(ToolError, match="has no file"):
            read_log(job, name)
    with pytest.raises(ToolError, match="no text"):
        read_log(job, "run-001-test-a.vcd")
    with pytest.raises(ToolError, match="regular expression"):
        read_log(job, "run-001-log-uart.log", search="(")


def test_the_agent_reads_a_log(connect, job, tmp_path):
    config = tmp_path / "target_boards.toml"
    config.write_text(f'result_dir = "{tmp_path}/result"\n{config.read_text()}')
    async def scenario():
        async with connect("claude") as client:
            answer = await client.call_tool("get_job_log", {"run_id": job.name, "file": "run-001-log-uart.log", "search": "error"})
            assert not answer.is_error, answer.content
            assert answer.structured_content["lines"] == ["5001: Error: i2c"]
            assert (await client.call_tool("get_job_log", {"run_id": "20260115-100000-none"})).is_error

    asyncio.run(scenario())
