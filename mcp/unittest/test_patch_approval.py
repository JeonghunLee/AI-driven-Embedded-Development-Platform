"""A patch is approved in its GitHub issue by the owner, or in a terminal of the server: the first answer counts."""

import io
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_patches_config
from main_mcp.locks import DeviceBusy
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
    state = SimpleNamespace(labels={"test:failed"}, comments=[], events=[], opened=[], bodies=[], records=records, settings=settings)

    def call(tool, repository, **values):
        if tool == "issue_read":
            return {"labels": [{"name": name} for name in state.labels]}
        if values.get("method") == "create":
            state.opened.append(values["title"])
            state.bodies.append(values["body"])
            return {}
        if tool == "list_issues":
            foreign = {"number": 9, "title": "[PATCH] PT-UART-001", "user": {"login": "somebody"}}
            return {"issues": [foreign, *({"number": 201 + index, "title": title, "user": {"login": "Owner"}} for index, title in enumerate(state.opened))]}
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
    mine = github.patch(1, 7)
    github.labels.add("patch:approved")  # of an earlier patch: it must not approve this one
    approval.decide(CONFIG, no_test)
    assert github.labels == {"test:failed", "patch:proposed", f"patch:{mine}"} and len(github.comments) == 1
    assert mine in github.comments[0] and "Internal" not in github.comments[0]
    approval.decide(CONFIG, no_test)
    assert len(github.comments) == 1 and github.records.patch(mine).state == "proposed"  # asked only once
    github.label("patch:approved")
    approval.decide(CONFIG, no_test)
    done = github.records.patch(mine)
    assert (done.state, done.approved_in) == ("approved", "issue") and "in GitHub issue #7" in done.history[-2]
    assert github.labels == {"test:failed", "patch:approved", f"patch:{mine}"} and "# Approved: " + mine in github.comments[1]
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
    assert github.records.patch(name).state == "proposed" and reason in github.comments[-1] and github.labels == {"test:failed", "patch:proposed", f"patch:{name}"}


def test_both_labels_and_a_refusal(github):
    name = github.patch(1, 7)
    approval.decide(CONFIG, no_test)
    github.label("patch:approved")
    github.label("patch:rejected")
    approval.decide(CONFIG, no_test)
    assert github.records.patch(name).state == "proposed" and "both labels" in github.comments[-1]
    github.label("patch:rejected")
    approval.decide(CONFIG, no_test)
    assert github.records.patch(name).state == "rejected" and github.labels == {"test:failed", "patch:rejected", f"patch:{name}"}


def test_an_issue_has_passed_when_all_its_patches_are_verified(github, monkeypatch):
    names = [github.patch(1, 7), github.patch(2, 7)]
    ready = {names[0]}

    def follow(records, name, *_):
        if name not in ready:
            raise DeviceBusy("in use")
        patch = records.patch(name)
        monkeypatch.setattr(records, "patches", lambda: [replace(each, state="verified") if each.patch_id in ready else each for each in all_patches()])
        return SimpleNamespace(passed=True, text=f"{patch.patch_id} is verified")

    all_patches = github.records.patches
    monkeypatch.setattr(approval, "follow", follow)
    approval.decide(CONFIG, lambda name: None)
    github.label("patch:approved")
    approval.decide(CONFIG, lambda name: None)
    shown = {f"patch:{name}" for name in names}
    assert github.labels == {"test:failed", "patch:approved", *shown}  # the second one still waits
    ready.add(names[1])
    approval.decide(CONFIG, lambda name: None)
    assert github.labels == {"test:passed", "patch:verified", *shown}


def test_without_an_event_nothing_is_approved(github):
    name = github.patch(1, 7)
    approval.decide(CONFIG, no_test)
    github.labels.add("patch:approved")
    approval.decide(CONFIG, no_test)  # GitHub can be slow: the next start looks again
    assert github.records.patch(name).state == "proposed" and "patch:approved" in github.labels and len(github.comments) == 1


def test_a_patch_without_an_issue_gets_one(github, monkeypatch):
    name = github.patch(1, None)
    keep = github.records.shown_in
    monkeypatch.setattr(github.records, "shown_in", lambda *_: 1 / 0)  # the server stops after it has opened the issue
    with pytest.raises(ZeroDivisionError):
        approval.decide(CONFIG, no_test)
    monkeypatch.setattr(github.records, "shown_in", keep)
    approval.decide(CONFIG, no_test)
    patch = github.records.patch(name)
    assert github.opened == [f"[PATCH] {name}"] and (patch.issue, patch.shown_in) == (None, 201)
    assert f"patch:{name}" in github.labels and f"lnxdev-cli patch approve {name}" in github.comments[0] and "Internal" not in "".join([*github.bodies, *github.comments])
    github.label("patch:approved")
    approval.decide(CONFIG, no_test)
    assert github.records.patch(name).approved_in == "issue" and len(github.opened) == 1


@pytest.mark.parametrize("issue", [7, None])
def test_the_first_answer_counts(github, monkeypatch, issue):
    name = github.patch(1, issue)
    approval.decide(CONFIG, no_test)
    with pytest.raises(ToolError, match="Only a person"):
        approve(github.records, name)
    monkeypatch.setattr("sys.stdin", SimpleNamespace(isatty=lambda: True, readline=lambda: "y\n"))
    approve(github.records, name)
    github.label("patch:rejected")  # too late
    approval.decide(CONFIG, no_test)
    assert (github.records.patch(name).state, github.records.patch(name).approved_in) == ("approved", "terminal")
    assert github.comments[-1].startswith(f"# Approved: {name}") and "came first" in github.comments[-1] and "patch:approved" in github.labels and "patch:rejected" not in github.labels
    approval.decide(CONFIG, no_test)
    assert len(github.comments) == 2  # told once
    with pytest.raises(ToolError, match="is approved"):
        approve(github.records, name)


def test_an_answer_in_the_issue_comes_before_the_one_in_the_terminal(github, monkeypatch):
    name = github.patch(1, 7)

    def slow():  # the user reads the change while the label is taken over
        github.records.update_patch(name, "approved", "", "", "", "owner", "issue")
        return "y\n"

    monkeypatch.setattr("sys.stdin", SimpleNamespace(isatty=lambda: True, readline=slow))
    with pytest.raises(ToolError, match="answered first"):
        approve(github.records, name)


def test_a_refusal_in_a_terminal_is_told_in_the_issue(github, monkeypatch):
    name = github.patch(1, 7)
    approval.decide(CONFIG, no_test)
    github.records.update_patch(name, "rejected", "Internal reason", "", "", "user")
    call = approval.github.call
    with monkeypatch.context() as broken:
        broken.setattr(approval.github, "call", lambda tool, *args, **values: call(tool, *args, **values) if tool != "issue_write" else no_test(""))
        approval.decide(CONFIG, no_test)
    assert len(github.comments) == 1  # the label has failed, so the comment comes with the next start, and only once
    approval.decide(CONFIG, no_test)
    approval.decide(CONFIG, no_test)
    assert len(github.comments) == 2
    assert "patch:rejected" in github.labels and github.comments[-1].startswith("# Rejected") and "Internal" not in github.comments[-1]


def test_each_kind_has_its_own_setting(github):
    text = github.settings.read_text()
    assert not approval.automatic(7) and not approval.automatic(None)
    github.settings.write_text(text + '[patches]\napproval_issue = "auto"\n')
    assert approval.automatic(7) and not approval.automatic(None)
    github.settings.write_text(text + '[patches]\napproval = "auto"\napproval_issue = "ask"\n')  # the setting until v0.28 is for both
    assert not approval.automatic(7) and approval.automatic(None) and load_patches_config().commit


def test_all_events_of_a_long_issue_are_read(monkeypatch):
    pages = {1: [{"event": "x"}] * 100, 2: [{"event": "labeled"}]}
    monkeypatch.setattr(approval.github, "read_token", lambda: "")
    monkeypatch.setattr(approval.urllib.request, "urlopen", lambda request, timeout: io.BytesIO(json.dumps(pages[int(request.full_url.rpartition("=")[2])]).encode()))
    assert len(approval.label_events("owner/name", 7)) == 101 and approval.label_events("owner/name", 7)[-1]["event"] == "labeled"


@pytest.fixture
def verified(github, monkeypatch):
    """A patch that was verified after the approval in issue 7, and can be merged."""
    name = github.patch(1, 7)
    github.records.update_patch(name, "approved", "", "", "", "user", "issue")
    path = next((github.settings.parent / "result").rglob(f"{name}/patch.json"))
    path.write_text(json.dumps(json.loads(path.read_text()) | {"state": "verified", "told": "verified"}))
    github.records.merge_asked(name, "2026-01-01T00:00:00+00:00")
    monkeypatch.setattr(approval, "can_merge", lambda records, patch: patch.state == "verified" and not patch.merged_into)
    monkeypatch.setattr(approval, "describe_merge", lambda records, patch: "What happens")
    github.answers = []

    def merge(records, name, by, place, *_):
        answer = github.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if answer:
            records.merged(name, "work", "abc", by, place)
        return SimpleNamespace(passed=answer, text="It is merged.", run_id="RUN-1")

    monkeypatch.setattr(approval, "merge", merge)
    old = approval.github.call
    monkeypatch.setattr(approval.github, "call", lambda tool, repository, **values: {"issues": [{"number": 7}] if "patch:merge" in github.labels else []} if tool == "list_issues" and values.get("labels") == ["patch:merge"] else old(tool, repository, **values))
    return name


def test_the_owner_merges_with_a_label(github, verified):
    approval._merge(CONFIG, github.records)
    assert not github.comments  # nobody has asked for it
    github.answers = [DeviceBusy("in use"), False, True]
    github.label("patch:merge")
    approval._merge(CONFIG, github.records)
    assert "patch:merge" in github.labels and not github.comments  # it goes on with the next start
    approval._merge(CONFIG, github.records)
    assert "patch:merge" not in github.labels and github.comments[-1].startswith("# Not merged") and "RUN-1" in github.comments[-1]
    github.labels.add("patch:merge")
    github.records.merge_asked(verified, "2026-01-01T00:00:00+00:00")
    approval._merge(CONFIG, github.records)
    assert "patch:merged" in github.labels and "patch:merge" not in github.labels and github.comments[-1].startswith("# Merged")
    assert github.records.patch(verified).merged_in == "issue"


def test_only_the_owner_can_merge_with_a_label(github, verified):
    github.label("patch:merge", "somebody")
    approval._merge(CONFIG, github.records)
    assert not github.records.patch(verified).merged_into and "patch:merge" not in github.labels and github.comments[-1].startswith("# Not merged")


def test_the_reason_of_a_merge_that_failed_stays_on_the_server(github, verified):
    github.answers = [ToolError("Internal reason")]
    github.label("patch:merge")
    approval._merge(CONFIG, github.records)
    assert "Internal" not in github.comments[-1] and "Internal reason" in github.records.patch(verified).history[-1]
