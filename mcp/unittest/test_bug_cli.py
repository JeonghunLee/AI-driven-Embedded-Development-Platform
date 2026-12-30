"""A person can find a failed job and record its bug from the terminal."""

import json
from types import SimpleNamespace

import pytest

from main_mcp.config import Projects
from pipeline_runner import bug_cli
from pipeline_runner.bugs import Records

TEST = "CT-UART-001"
RUN = "20260115-100000-CT-UART-001"


@pytest.fixture
def terminal(tmp_path, monkeypatch):
    project = tmp_path / "hello"
    project.mkdir()
    (project / "uart.c").touch()
    job = tmp_path / "result" / "NoBoard" / RUN
    job.mkdir(parents=True)
    (job / "report.json").write_text(json.dumps({"tests": {TEST: {"failed": 1, "passed": 0, "mode": "mock", "error": "Timeout\nDetails"}}}))
    records = Records(job.parents[1], Projects(None, project))
    monkeypatch.setattr(bug_cli, "open_records", lambda: records)
    monkeypatch.setattr(bug_cli, "load_result_dir", lambda: job.parents[1])

    def run(*arguments, answers=(), tty=True):
        typed = iter(answers)
        monkeypatch.setattr(bug_cli.sys, "stdin", SimpleNamespace(isatty=lambda: tty, readline=lambda: next(typed)))
        monkeypatch.setattr(bug_cli.sys, "argv", ["bug", *arguments])
        return bug_cli.main()

    return records, run


def test_add_chooses_a_failed_job_and_tries_a_wrong_place_once(terminal, capsys):
    records, run = terminal
    assert run("add", "-t", "Lost byte", "-r", "Wrong count", "-p", "missing.c:1", answers=["1", "uart.c:1", "y"]) == 0
    [bug] = records.bugs()
    assert (bug.run_id, bug.test_ids, bug.references, bug.found_by) == (RUN, [TEST], ["uart.c:1"], "user")
    output = capsys.readouterr()
    assert f"{TEST}: Timeout" in output.out and "Details" not in output.out
    assert f"lnxdev-cli patch propose {bug.bug_id}" in output.out
    assert "missing.c" in output.err


def test_lists_open_bugs_and_shows_the_whole_record(terminal, capsys):
    records, run = terminal
    bug = records.report_bug("Lost byte", RUN, [], "Wrong count", ["uart.c:1"], "", None, "user")
    assert run(tty=False) == 0
    assert f"hello  {TEST}  Lost byte" in capsys.readouterr().out
    bug.state = "closed"
    records._save(bug)
    assert run("list", tty=False) == 0
    assert "No bug is open" in capsys.readouterr().out
    assert run("list", "--all", tty=False) == 0
    assert bug.bug_id in capsys.readouterr().out
    assert run("show", bug.bug_id, tty=False) == 0
    text = capsys.readouterr().out
    assert "Root cause: Wrong count" in text and "Runs of: CT-UART-001 = 1" in text


def test_add_shows_a_known_bug_before_the_confirmation(terminal, capsys):
    records, run = terminal
    bug = records.report_bug("Lost byte", RUN, [], "Wrong count", ["uart.c:1"], "", None, "user")
    assert run("add", RUN, "-t", "Lost byte", "-r", "Wrong count", "-p", "uart.c:1", answers=["n"]) == 0
    text = capsys.readouterr().out
    assert text.index(bug.bug_id) < text.index("Record this bug?")
    assert len(records.bugs()) == 1


def test_add_without_a_terminal_names_the_missing_run(terminal, capsys):
    records, run = terminal
    assert run("add", tty=False) == 1
    assert "RUN_ID is missing" in capsys.readouterr().err
    assert not records.bugs()


def test_a_wrong_number_records_nothing(terminal, capsys):
    records, run = terminal
    assert run("add", answers=["2"]) == 1
    output = capsys.readouterr()
    assert "Number: " in output.out
    assert "Nothing is chosen" in output.err
    assert not records.bugs()
