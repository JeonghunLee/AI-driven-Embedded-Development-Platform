"""Read and choose stored job files without a running server."""

import shlex
from types import SimpleNamespace

import pytest

from sub_mcp.cli import job_log


@pytest.fixture
def cli(tmp_path, monkeypatch):
    monkeypatch.setattr(job_log, "load_result_dir", lambda: tmp_path)

    def run(*args, answers=(), tty=False):
        typed = iter(answers)
        monkeypatch.setattr(job_log.sys, "argv", ["log", *args])
        monkeypatch.setattr(job_log.sys, "stdin", SimpleNamespace(isatty=lambda: tty, readline=lambda: next(typed)))
        return job_log.main()

    def job(name, report=None):
        folder = tmp_path / "NoBoard" / name
        folder.mkdir(parents=True)
        if report is not None:
            (folder / "report.json").write_text(report, encoding="utf-8")
        return folder

    return SimpleNamespace(run=run, job=job)


def test_choices_show_status_and_file_size(cli, capsys):
    cli.job("20260101-100000-CT-001", '{"statistics": {"runs": 3, "failed_runs": 1}}')
    newest = cli.job("20260102-100000-CT-001", '{"statistics": {"runs": 1, "failed_runs": 0}}')
    (newest / "uart.log").write_text("ok\n", encoding="utf-8")
    assert cli.run(answers=("1\n", "2\n"), tty=True) == 0
    text = capsys.readouterr().out
    assert "1  20260102-100000-CT-001  passed" in text
    assert "2  20260101-100000-CT-001  failed in 1 of 3 runs" in text
    assert "2  uart.log  3 bytes" in text and "1: ok" in text
    assert text.count("Number: ") == 2


def test_latest_takes_a_file_and_quotes_the_next_command(cli, capsys):
    cli.job("20260101-100000-CT-001", '{"statistics": {"runs": 3, "failed_runs": 1}}')
    job = cli.job("20260102-100000-CT-001")
    (job / "board log.txt").write_text("skip\nA' one\nskip\nA' two\n", encoding="utf-8")
    assert cli.run("--latest", "board log.txt", "-s", "a' ", "-n", "1") == 0
    text = capsys.readouterr().out
    assert "2: A' one" in text and "from 2 to 2 of 4" in text
    command = shlex.split(text.split("More lines: ", 1)[1])
    assert command[:4] == ["lnxdev-cli", "log", job.name, "board log.txt"]
    assert cli.run(*command[2:]) == 0
    text = capsys.readouterr().out
    assert "4: A' two" in text and "More lines:" not in text


def test_exact_run_id_wins_and_a_unique_partial_id_works(cli, capsys):
    job = cli.job("20260101-100000-CT-001")
    cli.job(f"{job.name}-copy")
    (job / "report.txt").write_text("original\n", encoding="utf-8")
    assert cli.run(job.name, "report.txt") == 0
    assert "1: original" in capsys.readouterr().out
    assert cli.run("001-copy", "missing.txt") == 1
    assert f"{job.name}-copy has no file" in capsys.readouterr().err


def test_missing_and_ambiguous_matches_are_distinct(cli, capsys):
    for day in range(1, 7):
        cli.job(f"202601{day:02d}-100000-CT-001")
    assert cli.run("unknown", "uart.log") == 1
    assert "No job matches" in capsys.readouterr().err
    assert cli.run("CT-001", "uart.log") == 1
    text = capsys.readouterr().err
    assert "Several jobs match" in text and text.count("-100000-CT-001") == 5
    assert "and 1 more" in text


def test_without_a_terminal_say_which_argument_is_missing(cli, capsys):
    for args, name in (((), "RUN_ID"), (("--latest",), "FILE"), (("CT-001",), "FILE")):
        assert cli.run(*args) == 1
        captured = capsys.readouterr()
        assert f"{name} is missing" in captured.err and not captured.out


def test_bad_choice_and_end_of_input_are_errors(cli, capsys):
    job = cli.job("20260101-100000-CT-001")
    (job / "uart.log").touch()
    assert cli.run(tty=True, answers=("9\n",)) == 1
    assert cli.run(job.name, tty=True, answers=("",)) == 1
    assert capsys.readouterr().err.count("No valid number was chosen.") == 2


def test_bad_line_options_are_errors(cli, capsys):
    for args in (("--lines", "1001"), ("--start", "0")):
        assert cli.run(*args) == 1
        assert args[0] in capsys.readouterr().err
