"""The lists in the forms "CT Request" and "PL Request" have exactly the pipelines and tests that exist."""

import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
PIPELINES = ROOT / ".github" / "ISSUE_TEMPLATE" / "pl_request.yml"
FORM = ROOT / ".github" / "ISSUE_TEMPLATE" / "ct_request.yml"

pytestmark = pytest.mark.skipif(not FORM.exists(), reason="only in the repository")


def test_lists_have_exactly_what_exists():
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "list_tests.py"), "--check"], capture_output=True, text=True)
    assert result.returncode == 0, f"{result.stdout}{result.stderr}Run: python scripts/list_tests.py"
    form = FORM.read_text(encoding="utf-8")
    for option in ("- CT-UART-001", "- CT-FTDI-*", "- CT-FTDI-016", "- CT-DIGILENT-028"):
        assert f"        {option}\n" in form
    other = PIPELINES.read_text(encoding="utf-8")
    assert "        - PL-Sim_1-CI-CD-CT-MULTI-Hello-001\n" in other and "| PL-ESP32-CI-CD-CT-MULTI-Debug-001 | Builds the test firmware" in other
    assert "| CI-ESP32-001, CD-ESP32-001, CT-UART-002, CT-UART-003, CT-JTAG-*, CT-ESP32-001" in other
    assert "DV-" not in form and "        - PL-Filter-DV-MULTI-Design-001\n" in other and "        - PL-FPGA-DV-RTL-Logic-001\n" in other  # a design has a form of its own
    assert "PIPELINE_ID" not in form and "label: CT_ID" not in other  # nobody can choose both


def title_of(title, server="Any server", runs="10", pause="0", **choices):
    answers = {"Server": server, "Number of runs": runs, "Pause between runs (seconds)": pause}
    answers |= {} if choices.keys() & {"ci", "cd", "pipeline", "hw", "record"} else {"CT_ID": "CT-UART-001", "Fixture Mode": "mock", "BOARD_ID": "NoBoard"}
    answers |= {{"test_id": "CT_ID", "mode": "Fixture Mode", "pipeline": "PIPELINE_ID", "ci": "CI_ID", "cd": "CD_ID", "commit": "Commit", "hw": "BOARD_ID and HW_ID", "record": "PATCH_ID or BUG_ID", "old_id": "TEST_ID", "board": "BOARD_ID"}[name]: value for name, value in choices.items()}
    body = "\r\n\r\n".join(f"### {question}\r\n\r\n{answer}" for question, answer in answers.items() if answer)
    environment = {**os.environ, "TITLE": title, "BODY": body}
    command = [sys.executable, str(ROOT / "scripts" / "issue_title.py")]
    return subprocess.run(command, env=environment, capture_output=True, text=True, check=True).stdout.strip().split("\n")


def test_title_and_labels_show_the_choices_of_a_test():
    title, labels = "[CT-REQUEST] CT-UART-001", "CT_ID:CT-UART-001,mode:mock,BOARD_ID:NoBoard,repeat:10"
    assert title_of("[CT-REQUEST] ") == [title, labels]
    assert title_of("[CT-REQUEST] ", pause="5") == [title, labels + ",interval:5"]
    assert title_of("[CT-REQUEST] fails  sometimes") == [f"{title}: fails sometimes", labels]
    assert title_of("[CT-REQUEST] ", server="Server-JH") == [title, labels + ",server:Server-JH"]
    assert title_of("[CT-REQUEST] ", server="unknown") == [""]
    assert title_of("[CT-REQUEST]", test_id="CT-FTDI-*", mode="hil", board="BD-ESP32", runs="1") == ["[CT-REQUEST] CT-FTDI-*", "CT_ID:CT-FTDI-*,mode:hil,BOARD_ID:BD-ESP32,repeat:1"]
    assert title_of("[CT-REQUEST] ", board="") == [title, labels]  # an issue from before the form had BOARD_ID
    assert title_of("[CT-REQUEST] ", board="BD-Unknown") == [""]
    assert title_of("[CT-REQUEST]", test_id="All tests") == ["[CT-REQUEST] all tests", "CT_ID:CT-*,mode:mock,BOARD_ID:NoBoard,repeat:10"]
    assert title_of("[CT-REQUEST]", mode="mock,test:start") == [""]
    assert title_of("[CT-REQUEST]", test_id="", old_id="CT-UART-001") == [title, labels]  # an issue from before the form had CT_ID


def test_title_and_labels_show_the_choices_of_a_pipeline():
    title, labels = "[PL-REQUEST] PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "PIPELINE_ID:PL-Sim_1-CI-CD-CT-MULTI-Hello-001,repeat:10"
    assert title_of("[PL-REQUEST] ", pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001") == [title, labels]
    assert title_of("[PL-REQUEST] ", pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001", board="Board of the pipeline") == [title, labels]
    assert title_of("[PL-REQUEST] ", pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001", board="BD-Sim_1") == [title, "PIPELINE_ID:PL-Sim_1-CI-CD-CT-MULTI-Hello-001,BOARD_ID:BD-Sim_1,repeat:10"]
    assert title_of("[PL-REQUEST] new compiler", pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001", server="Server-JH") == [f"{title}: new compiler", labels + ",server:Server-JH"]
    assert title_of("[PL-REQUEST] PL-Sim_1-CI-CD-CT-MULTI-Hello-001: new compiler", pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001") == [f"{title}: new compiler", labels]  # not twice
    assert title_of("[PL-REQUEST] PL-Sim_1-CI-CD-CT-MULTI-Hello-001", pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001") == [title, labels]
    assert title_of("[PL-REQUEST]", pipeline="$(touch x)") == [""]  # not a choice of the form
    assert title_of("[PL-REQUEST]", pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001", test_id="CT-UART-001") == [title, labels]  # a CT_ID is not looked at


def test_title_and_labels_of_a_ci_id_and_a_cd_id():
    form = "[CI-CD-REQUEST]"
    assert title_of(f"{form} new compiler", ci="CI-HELLO-001", cd="No CD", runs="1") == [f"{form} CI-HELLO-001: new compiler", "CI_ID:CI-HELLO-001,repeat:1"]
    assert title_of(form, ci="CI-HELLO-001", cd="CD-HELLO-001") == [f"{form} CI-HELLO-001, CD-HELLO-001", "CI_ID:CI-HELLO-001,CD_ID:CD-HELLO-001,repeat:10"]
    title, labels = f"{form} CD-ESP32-001", "CD_ID:CD-ESP32-001"
    assert title_of(form, ci="No CI", cd="CD-ESP32-001", commit="_No response_") == [title, labels + ",repeat:10"]
    assert title_of(form, ci="No CI", cd="CD-ESP32-001", commit="6a48ae7") == [title, labels + ",commit:6a48ae7,repeat:10"]
    assert title_of(form, ci="No CI", cd="CD-ESP32-001", commit="6a48ae7,test:start") == [""]
    assert title_of(form, ci="CI-ESP32-001", cd="CD-ESP32-001", commit="6a48ae7") == [""]  # it is built now
    assert title_of(form, ci="No CI", cd="No CD") == [""]
    assert title_of(form, ci="No CI", cd="CI-HELLO-001") == [""]


def test_title_and_labels_of_a_design_and_a_patch():
    assert title_of("[HW-REQUEST] new layout", hw="BD-Filter, HW-PCB-FILTER-001", runs="1") == ["[HW-REQUEST] BD-Filter, HW-PCB-FILTER-001: new layout", "BOARD_ID:BD-Filter,HW_ID:HW-PCB-FILTER-001,repeat:1"]
    assert title_of("[HW-REQUEST]", hw="BD-Filter, HW-RTL-PWM-001", runs="1") == title_of("[HW-REQUEST]", hw="BD-Filter, HW-PCB-FILTER-001", runs="50") == [""]
    form = "[PT-REQUEST]"
    assert title_of(form, record="PT-UART-001", runs="As often as before", server="Server-JH") == [f"{form} PT-UART-001", "PATCH_ID:PT-UART-001,server:Server-JH"]
    assert title_of(f"{form} again", record="BG-UART-001", runs="50") == [f"{form} BG-UART-001: again", "BUG_ID:BG-UART-001,repeat:50"]
    for wrong in ("PT-UART-001,test:start", "UART", "_No response_", ""):
        assert title_of(form, record=wrong) == [""]


def test_all_forms_have_the_same_servers():
    servers = [re.search(r"label: Server\n.*?options:\n((?: +- [^\n]+\n)+)", form.read_text(encoding="utf-8"), re.DOTALL)[1] for form in sorted(FORM.parent.glob("*_request.yml")) if form.name != "feature_request.yml"]
    assert len(servers) == 5 and len(set(servers)) == 1 and "- Any server\n" in servers[0]


@pytest.mark.skipif(sys.platform == "win32", reason="the workflow runs with bash on Linux")
@pytest.mark.parametrize(("author", "starts"), [("OWNER", True), ("COLLABORATOR", False), ("NONE", False), ("", False)])
def test_only_a_request_of_the_owner_starts_by_itself(tmp_path, author, starts):
    """Anyone can write an issue in a public repository, and test:start starts programs on the server."""
    text = (ROOT / ".github" / "workflows" / "issue_title.yml").read_text(encoding="utf-8")
    assert "AUTHOR: ${{ github.event.issue.author_association }}" in text
    script = "".join(line[10:] for line in text.split("        run: |\n")[1].splitlines(keepends=True))
    (tmp_path / "gh").write_text('#!/bin/sh\necho "$@" >> "$CALLS"\n[ "$2" != comment ] || cat >> "$CALLS.text"\n')
    (tmp_path / "gh").chmod(0o755)
    body = "### Server\n\nServer-JH\n\n### PIPELINE_ID\n\nPL-Sim_1-CI-CD-CT-MULTI-Hello-001\n\n### Number of runs\n\n1\n\n### Pause between runs (seconds)\n\n0\n\n### Purpose\n\nOWNER test:start\n"
    environment = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "CALLS": str(tmp_path / "calls"), "TITLE": "[PL-REQUEST] ", "BODY": body, "NUMBER": "7", "AUTHOR": author}
    subprocess.run(["bash", "-e", "-c", script], cwd=ROOT, env=environment, check=True)
    calls = (tmp_path / "calls").read_text().splitlines()
    assert calls[-1].startswith("issue edit 7 ") and "PIPELINE_ID:PL-Sim_1-CI-CD-CT-MULTI-Hello-001,repeat:1,server:Server-JH" in calls[-1]
    assert calls[-1].endswith(",test:start") == starts and not any("test:start" in call for call in calls[:-1])
    assert calls[-2].startswith("issue comment 7 ")  # everybody gets an answer at once
    text = (tmp_path / "calls.text").read_text()
    assert ("starts by itself" in text) == starts and ("waiting for a maintainer" in text) != starts

    subprocess.run(["bash", "-e", "-c", script], cwd=ROOT, env=environment | {"BODY": "no form", "CALLS": str(tmp_path / "wrong")}, check=True)
    assert (tmp_path / "wrong").read_text().startswith("issue comment 7 ") and "# Error: the form is not complete" in (tmp_path / "wrong.text").read_text()


def test_a_server_that_is_off_gets_an_answer_from_github(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from issue_messages import MARK, REPEAT, RUNNING, message

    def at(minute):
        return f"2026-01-15T10:{minute:02}:00Z"

    def says(minute, *comments, state=REPEAT, label=REPEAT):
        events = [{"event": "labeled", "label": {"name": label}, "created_at": at(5)}, {"event": "closed", "created_at": at(6)}]
        now = datetime(2026, 1, 15, 10, tzinfo=timezone.utc) + timedelta(minutes=minute)
        return message(state, events, [{"body": body, "updated_at": at(when)} for when, body in comments], now)

    assert not says(29) and "no server has answered" in says(31) and "2026-01-15 10:05" in says(31)
    assert says(31, (4, "Received"))  # the first answer comes from GitHub, not from the server
    assert not says(50, (30, "Waiting: the server is busy"))  # the server is there
    assert says(59, (30, "Waiting: the server is busy"))  # it was there
    assert not says(59, (31, f"text {MARK}"))  # only once for each wait
    assert says(31, (4, f"an earlier wait {MARK}"))
    assert not says(60, state=RUNNING, label=RUNNING) and "Still running" in says(66, state=RUNNING, label=RUNNING)
    assert not says(59, state=RUNNING, label=REPEAT)
