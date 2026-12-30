"""lnxdev-cli publish: stored results reach the DB Branch later, as if they had been published at once."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from test_db_branch import branches, configure, files, git, job, remote, show  # noqa: F401

from main_mcp.config import load_pipeline
from pipeline_runner import db_branch, publish_cli


@pytest.fixture
def server(remote, tmp_path, monkeypatch):  # noqa: F811
    configure(tmp_path, monkeypatch, 'server = "server-a"\npublish_details = true\nsite = "https://owner.github.io/name"')
    config = tmp_path / "target_boards.toml"
    config.write_text(f'result_dir = "{tmp_path / "result"}"\n' + config.read_text())
    built = []
    monkeypatch.setattr(db_branch, "build_site", lambda repository: built.append(repository) or "")
    return remote, built


def stored(tmp_path, name, **options):
    """Make a finished job with a name of its own and the environment that every real job has."""
    results, reports = job(tmp_path, **options)
    results.environment = {"Server": "server-a", "Source of the board": "abc1234", "Fixture Mode": "mock"}
    results.interval, results.issue = 2.5, 7
    results.finish_run(results.path / "run-001", reports[0])
    results.path.rename(results.path.with_name(name))


def call(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli publish", *arguments])
    return publish_cli.main()


def test_a_stored_result_is_the_same_as_one_that_was_published_at_once(server, tmp_path):
    remote, _ = server  # noqa: F811
    results, reports = job(tmp_path, failure="broken", image=True)
    results.environment = {"Server": "server-a", "Source of the board": "abc1234", "Fixture Mode": "mock"}
    log = Path(f"{results.path}/run-001-test-unit.log")
    log.write_text("one line\n")
    log.with_suffix(".json").write_text(json.dumps({"started": "2026-01-15T10:00:00+09:00", "tests": []}))
    reports[0].steps[0].log = str(log)
    results.finish_run(results.path / "run-001", reports[0])
    data = json.loads((results.path / "report.json").read_text())
    assert data["test_id"] == "" and data["fixture_mode"] == ""

    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports, build=False)
    names = files(remote, "db_result_00")

    def content():
        """Without the minute in which the server was described."""
        return {name: re.sub(r'"updated": "[^"]*"', "", show(remote, f"db_result_00:{name}")) for name in files(remote, "db_result_00")}

    before = content()
    assert any(name.endswith("run-001-test-unit.log") for name in names) and any(name.endswith(".svg") for name in names)
    git("update-ref", "-d", "refs/heads/db_result_00", folder=remote)

    config, folder, again = publish_cli.load_job(results.path, results.results)
    live = db_branch.public_data(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports, "server-a")
    later = db_branch.public_data(config, folder, again, "server-a")
    assert json.dumps(live) == json.dumps(later)
    db_branch.publish(config, folder, again, build=False)
    assert content() == before


def test_show_then_send(server, tmp_path, monkeypatch, capsys):
    remote, built = server  # noqa: F811
    for number in (1, 2, 3):
        stored(tmp_path, f"2026010{number}-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001")
    old = tmp_path / "result" / "20251201-100000-hello"
    old.mkdir()
    (old / "report.json").write_text('{"pipeline": "hello", "tests": {}}')

    assert call(monkeypatch) == 0
    text = capsys.readouterr().out
    assert "3 results are only on this server" in text and text.index("20260103") < text.index("20260101") and "20251201" not in text
    assert branches(remote) == [] and built == []  # it only shows

    assert call(monkeypatch, "--latest", "2") == 0
    text = capsys.readouterr().out
    assert "2 of 2 results sent" in text and built == ["owner/name"]  # the site is built once
    assert "https://owner.github.io/name/tests/server-a/20260103-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001.html" in text
    page = json.loads(show(remote, "db_result_00:docs/tests/server-a/20260103-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001.json"))
    assert page["issue"] == 7 and page["sec_run_interval"] == 2.5

    assert call(monkeypatch, "20260103-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "20260101-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001") == 0
    text = capsys.readouterr().out
    assert "20260103-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001: it is on GitHub already" in text and "1 of 1 results sent" in text
    assert call(monkeypatch, "--again", "20260103-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001") == 0
    assert "sent      20260103-100000" in capsys.readouterr().out
    assert call(monkeypatch) == 0 and "All results are on GitHub" in capsys.readouterr().out

    before = git("rev-parse", "db_result_00", folder=remote)
    assert call(monkeypatch, "20251201-100000-hello") == 1 and "older than v0.17.0" in capsys.readouterr().err
    assert call(monkeypatch, "20260109-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001") == 1 and "Nothing was sent" in capsys.readouterr().err
    assert git("rev-parse", "db_result_00", folder=remote) == before


def test_the_test_of_an_older_job():
    tests = lambda *names: {"tests": {name: {} for name in names}}  # noqa: E731
    assert publish_cli._asked_test(tests("CT-UART-001") | {"test_id": "CT-UART-*"}) == "CT-UART-*"
    assert publish_cli._asked_test(tests("CT-UART-001", "uart.echo")) == "CT-UART-001"
    assert publish_cli._asked_test(tests("CT-UART-001", "CT-UART-002")) == "CT-UART-*"
    assert publish_cli._asked_test(tests("CT-UART-001", "CT-JTAG-002")) == "CT-*"


def test_a_damaged_report(tmp_path):
    (tmp_path / "report.json").write_text("")
    with pytest.raises(ToolError, match="cannot be read"):
        publish_cli.load_job(tmp_path, tmp_path.parent)


def terminal(monkeypatch, *answers):
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    answers = list(answers)
    monkeypatch.setattr("builtins.input", lambda _: answers.pop(0))


def test_choose_by_number(server, tmp_path, monkeypatch, capsys):
    remote, _ = server  # noqa: F811
    for number in (1, 2):
        stored(tmp_path, f"2026010{number}-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001")
    terminal(monkeypatch, "", "9", "2")
    assert call(monkeypatch, "--choose") == 0 and branches(remote) == []  # Enter sends nothing
    assert call(monkeypatch, "--choose") == 0
    text = capsys.readouterr().out
    assert "Only numbers from 1 to 2" in text and "sent      20260101-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001" in text and "   1  passed  20260102" in text
    assert "sent      20260102" not in text


@pytest.mark.parametrize(("answer", "expected"), [("y", True), ("", False), ("n", False)])
def test_ask_only_a_person(server, monkeypatch, answer, expected):
    assert publish_cli.ask("20260101-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001") is False  # no terminal
    terminal(monkeypatch, answer)
    assert publish_cli.ask("20260101-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001") is expected


def test_tests_that_a_person_starts_get_a_result_folder(server, tmp_path):
    """As from the flask symbol of VS Code: no pipeline, and nobody can answer."""
    source = Path(__file__).parents[1]
    config = tmp_path / "server.toml"
    if not config.exists():
        config = tmp_path / "target_boards.toml"
    if "[folders]" not in config.read_text():
        config.write_text(config.read_text() + f'\n[folders]\nmcp = "{source}"\n')
    clean = {key: value for key, value in os.environ.items() if not key.startswith(("PYTEST", "RUN_"))}
    command = [sys.executable, "-m", "pytest", str(source / "pytest/test_cases"), "--test-id", "CT-UART-001,CT-USB-001"]
    done = subprocess.run(command, cwd=tmp_path, env=clean, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and "Results: Publish" in done.stdout, done.stdout + done.stderr
    (report,) = (tmp_path / "result").glob("*/*-CT-*/report.json")
    data = json.loads(report.read_text())
    assert data["test_id"] == "CT-UART-001,CT-USB-001" and set(data["tests"]) == {"CT-UART-001", "CT-USB-001"} and data["fixture_mode"] == "mock"
    assert (report.parent / "run-001-test-CT-USB-001.log").is_file() and data["total_seconds"] > 0
    assert publish_cli.load_job(report.parent, tmp_path / "result")[0].kind == "test"
