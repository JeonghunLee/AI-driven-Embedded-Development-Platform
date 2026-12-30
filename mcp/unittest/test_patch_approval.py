"""A patch of a GitHub issue is approved there, by the owner; every other one in a terminal."""

import io
import json
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_patches_config
from pipeline_runner import patch_approval as approval
from pipeline_runner.bugs import Records
from pipeline_runner.patch_cli import approve

DIFF = "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n"
CONFIG = SimpleNamespace(repository="Owner/name")


def no_test(patch_id):
    raise ToolError("Internal reason")  # what follows an approval is in test_patch_run.py


@pytest.fixture
def github(tmp_path, monkeypatch):
    """GitHub with one issue: its labels, comments, and events."""
    settings = tmp_path / "target_boards.toml"
    settings.write_text(f'result_dir = "{tmp_path}/result"\n[issues]\nrepository = "Owner/name"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    records = Records(tmp_path / "result")
    monkeypatch.setattr(approval, "open_records", lambda: records)
    state = SimpleNamespace(labels={"test:failed"}, comments=[], events=[], records=records, settings=settings)

    def call(tool, repository, **values):
        if tool == "issue_read":
            return {"labels": [{"name": name} for name in state.labels]}
        if tool == "issue_write":
            state.labels = set(values["labels"])
        if tool == "add_issue_comment":
            state.comments.append(values["body"])
        return {}

    def label(name, who="owner", when="2100-01-01T00:00:00Z"):
        state.labels.add(name)
        state.events.append({"event": "labeled", "label": {"name": name}, "actor": {"login": who}, "created_at": when})

    def patch(number, issue):
        job = tmp_path / "result" / "NoBoard" / f"2026010{number}-100000-board-test"
        job.mkdir(parents=True)
        (job / "report.json").write_text(json.dumps({"pipeline": "board-test", "tests": {"CT-UART-001": {"mode": "mock", "passed": 0, "failed": 1}}}))
        bug = records.report_bug("Internal text", job.name, [], "Internal cause", [f"src/uart.c:{number}"], "", issue, "claude")
        return records.propose_patch(bug.bug_id, "Internal fix", DIFF, "claude").patch_id

    monkeypatch.setattr(approval.github, "call", call)
    monkeypatch.setattr(approval, "label_events", lambda repository, number: state.events)
    state.label, state.patch = label, patch
    return state


def test_the_owner_approves_in_the_issue(github):
    mine, local = github.patch(1, 7), github.patch(2, None)
    github.labels.add("patch:approved")  # of an earlier patch: it must not approve this one
    approval.decide(CONFIG, no_test)
    assert github.labels == {"test:failed", "patch:proposed"} and len(github.comments) == 1
    assert mine in github.comments[0] and local not in github.comments[0] and "Internal" not in github.comments[0]
    approval.decide(CONFIG, no_test)
    assert len(github.comments) == 1 and github.records.patch(mine).state == "proposed"  # asked only once
    github.label("patch:approved")
    approval.decide(CONFIG, no_test)
    done = github.records.patch(mine)
    assert (done.state, done.approved_in) == ("approved", "issue") and "in GitHub issue #7" in done.history[-2]
    assert github.labels == {"test:failed", "patch:approved"} and "# Approved: " + mine in github.comments[1]
    assert github.records.patch(local).state == "proposed"  # only in a terminal
    assert "Not tested" in github.comments[2] and "Internal" not in github.comments[2] and "Internal reason" in done.history[-1]
    approval.decide(CONFIG, no_test)
    assert len(github.comments) == 3  # it does not try again by itself


@pytest.mark.parametrize(
    ("who", "when", "reason"),
    [("somebody", "2100-01-01T00:00:00Z", "Only the owner"), ("owner", "2020-01-01T00:00:00Z", "older than the question")],
)
def test_a_label_that_does_not_count(github, who, when, reason):
    name = github.patch(1, 7)
    approval.decide(CONFIG, no_test)
    github.label("patch:approved", who, when)
    approval.decide(CONFIG, no_test)
    assert github.records.patch(name).state == "proposed" and reason in github.comments[-1] and github.labels == {"test:failed", "patch:proposed"}


def test_both_labels_and_a_refusal(github):
    name = github.patch(1, 7)
    approval.decide(CONFIG, no_test)
    github.label("patch:approved")
    github.label("patch:rejected")
    approval.decide(CONFIG, no_test)
    assert github.records.patch(name).state == "proposed" and "both labels" in github.comments[-1]
    github.label("patch:rejected")
    approval.decide(CONFIG, no_test)
    assert github.records.patch(name).state == "rejected" and github.labels == {"test:failed", "patch:rejected"}


def test_without_an_event_nothing_is_approved(github):
    name = github.patch(1, 7)
    approval.decide(CONFIG, no_test)
    github.labels.add("patch:approved")
    approval.decide(CONFIG, no_test)  # GitHub can be slow: the next start looks again
    assert github.records.patch(name).state == "proposed" and "patch:approved" in github.labels and len(github.comments) == 1


def test_a_terminal_sends_a_patch_of_an_issue_to_the_issue(github):
    with pytest.raises(ToolError, match="GitHub issue #7, so you approve it there"):
        approve(github.records, github.patch(1, 7))
    with pytest.raises(ToolError, match="Only a person"):
        approve(github.records, github.patch(2, None))


def test_each_kind_has_its_own_setting(github):
    text = github.settings.read_text()
    assert (approval.place_of(7), approval.place_of(None)) == ("issue", "terminal")
    github.settings.write_text(text + '[patches]\napproval_issue = "auto"\n')
    assert (approval.place_of(7), approval.place_of(None)) == ("auto", "terminal")
    github.settings.write_text(text + '[patches]\napproval = "auto"\napproval_issue = "ask"\n')  # the setting until v0.28 is for both
    assert (approval.place_of(7), approval.place_of(None)) == ("issue", "auto") and load_patches_config().commit
    github.settings.write_text(text.partition("[issues]")[0])
    assert approval.place_of(7) == "terminal"  # nobody would read the label


def test_all_events_of_a_long_issue_are_read(monkeypatch):
    pages = {1: [{"event": "x"}] * 100, 2: [{"event": "labeled"}]}
    monkeypatch.setattr(approval.github, "read_token", lambda: "")
    monkeypatch.setattr(approval.urllib.request, "urlopen", lambda request, timeout: io.BytesIO(json.dumps(pages[int(request.full_url.rpartition("=")[2])]).encode()))
    assert len(approval.label_events("owner/name", 7)) == 101 and approval.label_events("owner/name", 7)[-1]["event"] == "labeled"
