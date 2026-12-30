"""The issue runner and lnxdev-github-mcp, with a fake GitHub MCP server."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.locks import LockManager, main_client
from pipeline_runner import github, issues

TESTS = Path(__file__).parents[1] / "pytest"
FAKE = """#!{python}
import json, os, pathlib, sys
from mcp.server import MCPServer

folder = pathlib.Path("{folder}")
mcp = MCPServer("github")


def log(tool, **values):
    values |= {{"arguments": sys.argv[1:], "token": os.environ.get("GITHUB_PERSONAL_ACCESS_TOKEN")}}
    with (folder / "github.log").open("a") as file:
        file.write(json.dumps({{"tool": tool, **values}}) + "\\n")


def labels():
    return json.loads((folder / "labels.json").read_text())


@mcp.tool()
def list_issues(owner: str, repo: str, state: str, fields: list[str], perPage: int, labels: list[str] | None = None) -> str:
    log("list_issues", repo=f"{{owner}}/{{repo}}", state=state, fields=fields)
    issue = {{"number": 7, "labels": json.loads((folder / "labels.json").read_text())}}
    if not labels and (folder / "issue.json").exists():
        issue |= {{key: value for key, value in json.loads((folder / "issue.json").read_text()).items() if key in fields}}
    return json.dumps({{"issues": [issue]}})


@mcp.tool()
def issue_read(owner: str, repo: str, method: str, issue_number: int) -> str:
    if method == "get":
        log("read the text")
        return json.dumps({{"issue": json.loads((folder / "issue.json").read_text())}})
    return json.dumps({{"labels": [{{"name": name}} for name in labels()], "totalCount": len(labels())}})


@mcp.tool()
def issue_write(owner: str, repo: str, method: str, issue_number: int, labels: list[str], title: str = "") -> str:
    log("issue_write", labels=labels, number=issue_number)
    (folder / "labels.json").write_text(json.dumps(labels))
    return "{{}}"


@mcp.tool()
def add_issue_comment(owner: str, repo: str, issue_number: int, body: str) -> str:
    if (folder / "offline").exists():
        raise RuntimeError("no internet")
    log("add_issue_comment", body=body)
    return json.dumps({{"id": "991", "url": "https://github.com/owner/name/issues/7#issuecomment-991"}})


@mcp.tool()
def update_issue_comment(owner: str, repo: str, comment_id: int, body: str) -> str:
    log("update_issue_comment", body=body, number=comment_id)
    return "{{}}"


mcp.run("stdio")
"""


@pytest.fixture
def run(tmp_path):
    def _run(labels, settings="", state="test:start"):
        (tmp_path / "github.log").write_text("")
        (tmp_path / "labels.json").write_text(json.dumps([*([state] if state else []), *labels]))
        server = tmp_path / "tools" / "github-mcp-server"
        server.parent.mkdir(exist_ok=True)
        server.write_text(FAKE.format(python=sys.executable, folder=tmp_path))
        server.chmod(0o755)
        # Every third run fails, naming the home directory and an address.
        flaky = "echo x >> runs; [ $(( $(wc -l < runs) % 3 )) -ne 0 ] || { echo ERROR 10.1.2.3 in $HOME/a; exit 1; }"
        config = tmp_path / "target_boards.toml"
        designs = f'pipelines_dir = "{tmp_path}/pipeline_runner"' if (tmp_path / "pipeline_runner").exists() else ""
        config.write_text(f"""
lock_dir = "{tmp_path}"
result_dir = "{tmp_path}/result"
{designs}
[devices.board-a]
[pipelines.flaky]
directory = "{tmp_path}"
test = {{ unit = {{ command = ["sh", "-c", {json.dumps(flaky)}] }}, end = {{ command = ["true"] }} }}
[pipelines.good]
directory = "{tmp_path}"
device = "board-a"
test = {{ unit = {{ command = ["true"] }}, end = {{ command = ["true"] }} }}
[pipelines.secret]
directory = "{tmp_path}"
build = {{ unit = {{ command = ["touch", "secret-ran"] }} }}
[pipelines.single]
directory = "{tmp_path}"
test = {{ unit = {{ command = ["touch", "secret-ran"] }} }}
[folders]
mcp = "{tmp_path}"
[issues]
repository = "owner/name"
pipelines = ["flaky", "good", "single"]
repeat = 6
{settings}
""")
        environment = {
            **os.environ,
            "LNXDEV_MCP_CONFIG": str(config),
            "GITHUB_PERSONAL_ACCESS_TOKEN": "secret",
        }
        result = subprocess.run(
            [sys.executable, "-m", "pipeline_runner.issues"], env=environment, capture_output=True, text=True, timeout=60
        )
        assert result.returncode == 0, result.stderr
        calls = [json.loads(line) for line in (tmp_path / "github.log").read_text().splitlines()]
        assert all(call["arguments"] == ["stdio", "--toolsets", "issues"] and call["token"] == "secret" for call in calls)
        asked = [call for call in calls if call["tool"] == "list_issues"]
        assert len(asked) == 2 and all(call["repo"] == "owner/name" and "body" not in call["fields"] for call in asked)  # not the text of everybody
        edits = [call["labels"] for call in calls if call["tool"] == "issue_write"]
        comments = [call["body"] for call in calls if call["tool"] == "add_issue_comment"]
        return result.stdout, edits, comments

    return _run


def updates(folder):
    calls = [json.loads(line) for line in (folder / "github.log").read_text().splitlines()]
    return [call for call in calls if call["tool"] == "update_issue_comment"]


def test_failures_are_counted(run, tmp_path):
    output, edits, [comment] = run(["PIPELINE_ID:flaky"])
    assert output == "#7: test:failed\n"
    assert edits == [["PIPELINE_ID:flaky", "test:running"], ["PIPELINE_ID:flaky", "test:failed"]]
    assert "2 of 6 runs failed: 33.3% (95% confidence: 9.7% to 70%)" in comment
    assert "| `test.unit` | 4 | 2 | 0 |" in comment
    assert "10.1.2.3" not in comment and "ERROR" not in comment  # details stay on the server
    [report] = (tmp_path / "result").glob("*/reports/*-issue-7.md")
    assert "2x test.unit: Exit code 1. | ERROR 10.1.2.3" in report.read_text()
    assert "No [local_llm] table" in report.read_text()


def test_an_issue_that_runs_again_loses_its_earlier_result(run):
    _, edits, _ = run(["PIPELINE_ID:flaky", "test:passed"])
    assert edits == [["PIPELINE_ID:flaky", "test:running"], ["PIPELINE_ID:flaky", "test:failed"]]
    _, edits, _ = run(["PIPELINE_ID:good", "test:failed", "test:error"])
    assert edits[-1] == ["PIPELINE_ID:good", "test:passed"]


def without_labels(folder, user="owner", minutes=10, title="[PL-REQUEST] ", name="good", server="Any server"):
    answers = {"Server": server, "PIPELINE_ID": name, "Number of runs": "1", "Pause between runs (seconds)": "0"}
    created = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
    body = "\n\n".join(f"### {question}\n\n{answer}" for question, answer in answers.items())
    (folder / "issue.json").write_text(json.dumps({"title": title, "body": body, "user": {"login": user}, "created_at": created}))
    (folder / "github.log").write_text("")


def test_a_request_of_the_owner_runs_without_any_label(run, tmp_path):
    """GitHub Actions can be off or fail. The server then reads the form itself, and makes the labels."""
    without_labels(tmp_path)
    output, edits, [comment] = run([], state="")
    assert "#7: test:passed" in output and edits[0] == ["PIPELINE_ID:good", "repeat:1", "test:start"]
    assert edits[-1] == ["PIPELINE_ID:good", "repeat:1", "test:passed"] and comment.startswith("# Pipeline Result")

    (tmp_path / "result/x/reports").mkdir(parents=True)
    (tmp_path / "result/x/reports/20260101-100000-issue-7.md").touch()
    assert run([], state="") == ("", [], [])  # it has its answer, and somebody has removed the labels


@pytest.mark.parametrize(
    "issue",
    [{"user": "somebody"}, {"minutes": 1}, {"minutes": 8 * 24 * 60}, {"title": "a question"}, {"server": "Other"}],
    ids=["not the owner", "GitHub Actions still works on it", "old", "no request", "another server"],
)
def test_without_labels_nothing_else_starts(run, tmp_path, issue):
    without_labels(tmp_path, **issue)
    assert run([], state="") == ("", [], [])
    assert ("read the text" in (tmp_path / "github.log").read_text()) == ("server" in issue)  # the text of others is not even read


def test_a_wrong_form_without_labels_gets_an_answer(run, tmp_path):
    without_labels(tmp_path, name="good; x")
    _, edits, [comment] = run([], state="")
    assert edits == [["test:error"]] and comment.startswith("# Error: the request was not started")
    without_labels(tmp_path, name="secret")  # a good form, but not allowed on this server
    _, edits, [comment] = run([], state="")
    assert edits[-1] == ["PIPELINE_ID:secret", "repeat:1", "test:error"] and "not enabled" in comment and not (tmp_path / "secret-ran").exists()


def test_number_of_runs_in_a_label(run):
    _, _, [comment] = run(["PIPELINE_ID:good", "repeat:3"])
    assert "Pipeline Result: 3 of 3 runs passed" in comment


DB_BRANCH = '[db_branch]\nrepository = "owner/name"\nserver = "Server-A"\n'


@pytest.mark.parametrize("labels, settings", [(["server:Server-B"], DB_BRANCH), (["server:Server-A"], "")])
def test_an_issue_for_another_server_is_left_alone(run, labels, settings):
    assert run(["PIPELINE_ID:good", *labels], settings) == ("", [], [])


def test_issue_for_this_server(run, tmp_path, monkeypatch):
    _, _, [comment] = run(["PIPELINE_ID:good", "server:Server-A", "server:Server-B"], DB_BRANCH)
    assert "only one label server:<name>" in comment
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    assert issues.is_for_this_server({"test:start"})
    assert issues.is_for_this_server({"test:start", "server:server-a"})  # GitHub ignores the case of a label
    assert not issues.is_for_this_server({"test:start", "server:Server-B"})


def test_only_a_test_needs_no_pipeline(run, tmp_path):
    (tmp_path / "pytest").symlink_to(TESTS)
    output, edits, [comment] = run(["CT_ID:CT-UART-001", "mode:mock", "repeat:2", "interval:1"])
    assert "| Pause between runs | 1 s |" in comment
    assert output == "#7: test:passed\n", comment
    assert "2 of 2 runs passed" in comment and "| CT_ID | CT-UART-001 |" in comment and "| **BOARD_ID** | NoBoard |" in comment
    assert "| PIPELINE_ID |" not in comment and "| Step |" not in comment
    order = ["## Environment", "| Server OS |", "| Source of the board |", "## Request Latency", "## CT Summary", "| **Total time** |", "## CT Results (All)\n"]
    assert (places := [comment.index(part) for part in order]) == sorted(places), comment


def test_the_board_of_an_issue(run, tmp_path):
    """BOARD_ID is a label. A test runs on it, a pipeline only on its own boards, and a wrong one starts nothing."""
    (tmp_path / "pytest").symlink_to(TESTS)
    comment = run(["CT_ID:CT-UART-001", "mode:mock", "repeat:1", "BOARD_ID:board-a"])[2][0]
    assert "| **BOARD_ID** | board-a (mock) |" in comment, comment
    for labels, reason in ((["CT_ID:CT-UART-001", "BOARD_ID:BD-None"], "no board"), (["CT_ID:CT-UART-001", "BOARD_ID:a", "BOARD_ID:b"], "only one label"),
                           (["PIPELINE_ID:good", "BOARD_ID:BD-None"], "is not meant for")):  # fmt: skip
        output, _, [comment] = run(labels)
        assert "test:error" in output or "not started" in output, output
        assert reason in comment, comment


def test_all_checks_of_a_design(run, tmp_path):
    (tmp_path / "pytest").symlink_to(TESTS)
    (tmp_path / "pipeline_runner").mkdir()
    (tmp_path / "pipeline_runner" / "hw_ids.toml").write_text("""
[HW-RTL-PWM-001]
description = "Old"
tests = ["DV-RTL-001"]
[HW-RTL-PWM-002]
description = "New, with the same file"
based_on = "HW-RTL-PWM-001"
tests = ["DV-RTL-001", "DV-RTL-002"]
""")
    output, edits, [comment] = run(["HW_ID:HW-RTL-PWM-002", "repeat:1"])
    assert "## Hardware Summary" in comment, comment
    assert "| **HW_ID** | HW-RTL-PWM-002 |" in comment and "of 2 |" in comment and "| DV_ID | DV-RTL-001, DV-RTL-002 |" in comment
    assert list((tmp_path / "result" / "NoBoard" / "hw").glob("HW-RTL-PWM-002/*-HW-RTL-PWM-002/report.json"))
    _, _, [comment] = run(["HW_ID:HW-RTL-PWM-001"])
    environment = {**os.environ, "LNXDEV_MCP_CONFIG": str(tmp_path / "target_boards.toml")}  # a command takes the HW_ID, too
    for wrong, text in ((["HW-RTL-PWM-003"], "no HW_ID with this name"), (["HW-RTL-PWM-002", "--fixture-mode", "hil"], "read only files")):
        done = subprocess.run([sys.executable, "-m", "sub_mcp.boards.board_test", "run", *wrong], env=environment, capture_output=True, text=True, timeout=30)
        assert done.returncode and text in done.stderr, done.stdout + done.stderr
    assert comment.startswith("# Error: the request was not started") and "| **Reason** | " in comment


def test_a_patch_request_runs_what_has_found_the_bug(run, tmp_path):
    """It only tests: the state of the bug and of the patch stays as it is."""
    from pipeline_runner.bugs import Records

    (tmp_path / "pytest").symlink_to(TESTS)
    records = Records(tmp_path / "result")
    bugs = []
    for number, (pipeline, runs) in enumerate({"board-test": 3, "good": 2, "secret": 1}.items()):
        folder = tmp_path / "result" / "NoBoard" / f"2026010{number + 1}-100000-{pipeline}"
        folder.mkdir(parents=True)
        (folder / "report.json").write_text(json.dumps({"pipeline": pipeline, "tests": {"CT-UART-001": {"mode": "mock", "passed": runs - 1, "failed": 1}}}))
        bugs.append(records.report_bug("Internal text", folder.name, [], "Internal cause", [f"src/uart.c:{number + 1}"], "", None, "claude"))
    patch = records.propose_patch(bugs[0].bug_id, "Internal fix", "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n", "claude")

    output, _, [comment] = run([f"PATCH_ID:{patch.patch_id}"])
    assert output == "#7: test:passed\n", comment
    assert "3 of 3 runs passed" in comment and f"| **PATCH_ID** | {patch.patch_id}, proposed |" in comment  # as often as before
    assert "| When it was found | 1 of 3 runs failed |" in comment and "| CT-UART-001 now | 0 of 3 runs failed |" in comment
    assert "**The bug did not appear**" in comment and "Internal" not in comment
    assert records.patch(patch.patch_id).state == "proposed" and records.bug(bugs[0].bug_id).state == "open"
    records.update_patch(patch.patch_id, "approved", "", "", "", "user")
    _, _, [comment] = run([f"PATCH_ID:{patch.patch_id}", "repeat:1"])
    assert "An AI agent can now verify the patch" in comment and "1 of 1 runs passed" in comment
    records.update_patch(patch.patch_id, "rejected", "wrong", "", "", "user")
    assert "was rejected" in run([f"PATCH_ID:{patch.patch_id}"])[2][0]

    _, _, [comment] = run([f"BUG_ID:{bugs[1].bug_id}"])  # the pipeline runs again, but without this test
    assert "| PIPELINE_ID | `good` |" in comment and "a test of this bug has not run" in comment
    assert "is tested there again, and not on board-a" in run([f"BUG_ID:{bugs[0].bug_id}", "BOARD_ID:board-a"])[2][0]
    assert "not enabled for issues" in run([f"BUG_ID:{bugs[2].bug_id}"])[2][0] and not (tmp_path / "secret-ran").exists()


def test_published_details_are_redacted(run):
    _, _, [comment] = run(["PIPELINE_ID:flaky"], "publish_details = true")
    assert "ERROR <address> in ~/a" in comment and "10.1.2.3" not in comment


def test_success_and_busy_device(run, tmp_path, monkeypatch):
    output, edits, [comment] = run(["PIPELINE_ID:good"])
    assert output == "#7: test:passed\n" and edits[-1] == ["PIPELINE_ID:good", "test:passed"]
    assert "0 of 6 runs failed: 0%" in comment

    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    locks = LockManager(lambda _: None)
    locks.acquire("board-a", "codex", "debug", 60)
    locks.acquire(f"pipeline/good in {tmp_path}", "codex", "board-a", 60)
    output, edits, comments = run(["PIPELINE_ID:good"])
    assert "waiting" in output and not edits
    [comment] = comments  # so nobody takes a busy server for one that does nothing
    assert "# Waiting: the server is busy" in comment and "| Waiting for | `board-a` |" in comment
    assert "| Place in the queue | 1 |" in comment and "| **Starts** | at any moment: the job before takes longer than usual |" in comment
    assert comment.count("| Waiting for |") == 1 and "| Used by | a test, just started |" in comment and "codex" not in comment and "debug" not in comment

    output, _, comments = run(["PIPELINE_ID:good"])
    [changed] = updates(tmp_path)  # the same comment, not another one
    assert "waiting" in output and not comments and changed["number"] == 991 and "# Waiting" in changed["body"]
    locks.release("board-a")
    locks.release(f"pipeline/good in {tmp_path}")

    output, edits, [comment] = run(["PIPELINE_ID:good"])
    [changed] = updates(tmp_path)
    assert output == "#7: test:passed\n" and "runs passed" in comment
    assert changed["number"] == 991 and "# Started after a wait of" in changed["body"]
    run(["PIPELINE_ID:good"])
    assert not updates(tmp_path)


def test_an_issue_waits_for_the_project(run, tmp_path, monkeypatch):
    run([])  # writes the settings
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    monkeypatch.setattr(issues, "WAIT_SECONDS", 1)
    command = "touch in-use; until [ -e go ]; do sleep 0.05; done"
    user = subprocess.Popen([sys.executable, "-m", "main_mcp.main_mcp", "use", tmp_path.name, "sh", "-c", command], cwd=tmp_path)
    while not (tmp_path / "in-use").exists():
        time.sleep(0.05)
    config, told = issues.load_issues_config(), []
    monkeypatch.setattr(issues.github, "call", lambda tool, repository, **values: told.append((tool, values)) or {"id": "5", "labels": []})
    built = issues.load_pipelines()[0]["secret"]
    monkeypatch.setattr(issues, "select_pipeline", lambda *_: built)
    answer = issues.handle(config, 7, {"PIPELINE_ID:secret"})
    (tmp_path / "go").touch()
    assert user.wait(20) == 0
    assert "waiting" in answer and "locked by terminal" in answer and not (tmp_path / "secret-ran").exists()
    [comment] = [values["body"] for tool, values in told if tool == "add_issue_comment"]
    assert f"| Waiting for | the source folder `{tmp_path.name}` |" in comment and "| Used by | a command on the server |" in comment


def test_a_run_that_waits_in_the_middle_tells_the_issue(run, tmp_path, monkeypatch):
    run([])
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    locks = LockManager(lambda _: None)
    looks = iter([set(), {"board-a"}, {"board-a"}, set()])
    told, reports = [], iter([SimpleNamespace(finished=False)] * 4 + [SimpleNamespace(finished=True)])
    monkeypatch.setattr(issues.os, "getpid", lambda: 0)  # the board belongs to another process
    locks.acquire("board-a", "codex", "debug", 60)
    monkeypatch.setattr(issues, "waits_for", lambda _: next(looks))
    monkeypatch.setattr(issues, "locks", SimpleNamespace(progress=lambda *_: None))
    monkeypatch.setattr(issues, "pipeline_runs", SimpleNamespace(result_folder=lambda *_: SimpleNamespace(), start=lambda *_: "RUN", report=lambda *_: next(reports)))
    monkeypatch.setattr(issues.github, "call", lambda tool, repository, **values: told.append((tool, values["body"])) or {"id": "5"})
    issues.repeat_pipeline(issues.load_issues_config(), issues.load_pipelines()[0]["flaky"], 1, 7)
    [(first, waiting), (second, started)] = told  # one comment, changed when the run goes on
    assert first == "add_issue_comment" and "| Waiting for | `board-a` |" in waiting and "| Used by | an AI agent |" in waiting
    assert "The run has begun" in waiting and "It goes on by itself" in waiting
    assert second == "update_issue_comment" and "# Started after a wait of" in started


def test_issues_behind_another_one_are_told(run, tmp_path, monkeypatch):
    run([])
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    locks = LockManager(lambda _: None)
    for name in ("runner/issue-runner", "issue/3"):
        locks.acquire(name, "issue-runner", "issue #3", 60)
    output, edits, [comment] = run(["PIPELINE_ID:good"])
    assert not output and not edits and "| Waiting for | earlier requests: #3 runs now |" in comment


def test_main_mcp_keeps_what_github_has_to_get(run, tmp_path, monkeypatch):
    """GitHub only makes the request: the answer is not lost, and an issue never says "running" when nothing runs."""
    run(["PIPELINE_ID:good", "repeat:2"])
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    main = main_client()
    [job] = main.request("results")["jobs"]
    [report] = (tmp_path / "result").glob(f"*/{job['run_id']}/report.json")
    assert job["issue"] == json.loads(report.read_text())["issue"] == 7
    assert "| GitHub Issue | #7 |" in report.with_suffix(".md").read_text()
    assert main.request("issues")["issues"] == []

    (tmp_path / "offline").touch()  # GitHub cannot be reached when the runs are finished
    output, edits, comments = run(["PIPELINE_ID:good", "repeat:2"])
    assert "the next start answers" in output and not comments and edits == [["PIPELINE_ID:good", "repeat:2", "test:running"]]
    [kept] = main.request("issues")["issues"]
    assert kept["number"] == 7 and kept["label"] == "test:passed" and "2 of 2 runs passed" in kept["answer"]
    (tmp_path / "offline").unlink()
    output, edits, [comment] = run(["PIPELINE_ID:good"], state="test:running")
    assert output == "#7: test:passed, answered later\n" and comment == kept["answer"]
    assert edits == [["PIPELINE_ID:good", "test:passed"]] and main.request("issues")["issues"] == []

    issues.register(7, "test:failed", issues.INTERRUPTED)  # the runner was killed during the runs
    output, edits, [comment] = run(["PIPELINE_ID:good"], state="test:running")
    assert comment == issues.INTERRUPTED and edits == [["PIPELINE_ID:good", "test:failed"]]

    issues.register(7, "test:failed", issues.INTERRUPTED)  # killed before the first run: it simply runs now
    output, _, [comment] = run(["PIPELINE_ID:good", "repeat:2"])
    assert output == "#7: test:passed\n" and "2 of 2 runs passed" in comment


def test_runs_that_have_ended_are_not_called_interrupted(run, tmp_path, monkeypatch):
    run([])
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    monkeypatch.setattr(issues, "change_labels", lambda *_: None)

    def stopped(pipeline, job, reports, number):
        raise SystemExit(job.path.name)

    monkeypatch.setattr(issues, "publish_result", stopped)
    with pytest.raises(SystemExit) as end:
        issues.start(issues.load_issues_config(), 7, {"PIPELINE_ID:good", "repeat:1"})
    _, edits, [comment] = run(["PIPELINE_ID:good"], state="test:running")
    assert edits == [["PIPELINE_ID:good", "test:passed"]] and "1 of 1 runs passed" in comment and end.value.code in comment


def test_an_issue_that_an_agent_works_on_waits(run, tmp_path, monkeypatch):
    from sub_mcp.boards.devices import lock_name

    run([])  # writes the settings
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    assert lock_name("issue-7") == "issue/7" and lock_name("issue-x") == "issue-x"
    locks = LockManager(lambda _: None)
    locks.acquire(lock_name("issue-7"), "claude", "analyze", 60)
    output, edits, comments = run(["PIPELINE_ID:good"])
    locks.release("issue/7")
    assert "waiting" in output and "claude" in output and not edits
    assert "an AI agent, which works on this issue now" in comments[0] and "analyze" not in comments[0]


@pytest.mark.parametrize("labels", [["PIPELINE_ID:secret"], ["PIPELINE_ID:../x"], ["PIPELINE_ID:single"], ["CT_ID:CT-A-001; x"], ["CT_ID:DV-ERC-001"], ["PIPELINE_ID:PL-Filter-DV-MULTI-Design-001"], ["CT_ID:CT-UART-001", "mode:hil"], [], ["PIPELINE_ID:good", "PIPELINE_ID:flaky"],
    ["PIPELINE_ID:good", "mode:hil"], ["PIPELINE_ID:good", "mode:x"], ["PIPELINE_ID:good", "repeat:101"], ["PIPELINE_ID:good", "interval:61"], ["PIPELINE_ID:good", "interval:x"], ["PIPELINE_ID:good", "CT_ID:CT-A-001", "CT_ID:CT-A-002"],
    ["HW_ID:HW-NONE-001"], ["HW_ID:HW-A-001", "PIPELINE_ID:good"], ["PATCH_ID:PT-UART-001"], ["BUG_ID:x`y"], ["BUG_ID:BG-UART-001", "mode:mock"], ["PATCH_ID:PT-UART-001", "BUG_ID:BG-UART-001"],
    ["PIPELINE_ID:good", "CT_ID:CT-A-001"]])  # a pipeline or a test, not both
def test_only_enabled_pipelines_start(run, tmp_path, labels):
    output, edits, [comment] = run(labels)
    assert "not started" in output and comment.startswith("# Error: the request was not started") and "| **Reason** | " in comment
    assert edits == [sorted([*labels, "test:error"])]
    assert not (tmp_path / "secret-ran").exists() and not (tmp_path / "runs").exists()


@pytest.fixture
def tools(tmp_path, monkeypatch):
    """A server that prints how it was started."""
    config = tmp_path / "target_boards.toml"
    config.write_text(f'[folders]\nmcp = "{tmp_path}"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("GITHUB_PERSONAL_ACCESS_TOKEN", raising=False)
    (tmp_path / "home/.config/lnxdev-mcp").mkdir(parents=True)

    def start(*arguments):
        command = [sys.executable, "-m", "pipeline_runner.github", *arguments]
        process = subprocess.run(command, capture_output=True, text=True, timeout=30)
        return process.returncode, process.stdout + process.stderr

    return config, start


def archive(name="github-mcp-server", program=b'#!/bin/sh\necho "$@ token=$GITHUB_PERSONAL_ACCESS_TOKEN"\n'):
    file = io.BytesIO()
    with tarfile.open(fileobj=file, mode="w:gz") as tar:
        entry = tarfile.TarInfo(name)
        entry.size = len(program)
        tar.addfile(entry, io.BytesIO(program))
    return file.getvalue()


def test_start_for_an_agent(tools, tmp_path):
    config, start = tools
    code, output = start()
    assert code == 1 and "lnxdev-github-mcp install" in output

    data = archive()
    with pytest.raises(ToolError, match="not installed"):
        github.unpack(data, "0" * 64, tmp_path / "tools")
    github.unpack(data, hashlib.sha256(data).hexdigest(), tmp_path / "tools")
    assert start() == (0, "stdio --toolsets issues token=\n")  # without a token, it lets the user log in

    text = config.read_text()
    config.write_text(text + '[github]\ntoolsets = ["issues", "pull_requests"]\n')
    token = tmp_path / "home/.config/lnxdev-mcp/github-token-host"
    token.write_text("abc\n")
    token.chmod(0o644)
    code, output = start()
    assert code == 1 and "chmod 600" in output and "abc" not in output
    token.chmod(0o600)
    assert start() == (0, "stdio --toolsets issues,pull_requests token=abc\n")

    config.write_text(text + '[github]\ntoolsets = ["all"]\n')
    code, output = start()
    assert code == 1 and "issues, pull_requests, not all" in output


def test_runner_without_a_token(tools, tmp_path):
    data = archive()
    github.unpack(data, hashlib.sha256(data).hexdigest(), tmp_path / "tools")
    with pytest.raises(ToolError, match="needs a GitHub token"):
        github.call("list_issues", "owner/name")


def test_report_names_the_target_board(tmp_path, monkeypatch):
    from main_mcp.config import PipelineConfig
    from sub_mcp.boards.devices import board_label, tested_hardware

    config = tmp_path / "target_boards.toml"
    config.write_text(f"""
[devices.board-a]
serial = "/dev/ttyUSB0"
equipments = ["ft2232"]
[devices.sim-1]
target = "qemu-mps2-an385"
[devices.board-s3]
equipments = ["sniffer"]
""")
    (tmp_path / "test_equipments.ftdi.toml").write_text('[equipment.ft2232]\nusb_id = "0403:6010"\n[equipment.sniffer]\nusb_id = "303a:4001"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))

    def hardware(device, uses, mode):
        return tested_hardware(PipelineConfig("a", tmp_path, device, None, [], [], [], [], uses=uses, variables={"FIXTURE_MODE": mode}))

    assert hardware(None, ["ft2232"], "hil") == ("board-a, connected to ft2232", "ft2232")
    assert hardware(None, ["ft2232", "sniffer"], "hil") == ("board-a, connected to ft2232", "ft2232, sniffer")  # board-s3 measures: it is not the target
    assert hardware("board-a", ["ft2232"], "hil") == ("board-a", "ft2232")
    assert hardware("sim-1", [], "mock") == ("sim-1 (virtual)", "imitated (mock)")
    assert hardware(None, [], "mock") == ("NoBoard", "imitated (mock)")

    def label(uses, **variables):
        return board_label(PipelineConfig("a", tmp_path, None, None, [], [], [], [], uses=uses, variables=variables))

    assert label(["ft2232"]) == "HIL ft2232"  # a pipeline whose tests open the board themselves
    assert label([]) == "NoBoard"

    from pipeline_runner.pipeline_cli import describe_pipeline

    other = PipelineConfig("a", tmp_path, None, None, [], [], [], [], uses=["ft2232", "psu-9"])
    assert describe_pipeline(other).startswith("a: cannot run here, because psu-9 is not in the settings")  # listing it is no error
    assert label([], FIXTURE_MODE="mock") == "MOCK"


def test_the_next_issue_runs_while_an_answer_waits_for_its_page(run, monkeypatch, tmp_path):
    run([])  # writes the settings
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    second_has_run, order = threading.Event(), []

    def publish(pipeline, job, reports, number):
        order.append(f"run {number}")
        if number == 8:
            second_has_run.set()

        def wait():
            assert number == 8 or second_has_run.wait(20), "issue 8 did not run while issue 7 waited"
            order.append(f"page {number}")
            return issues.Links()

        return wait

    good = issues.load_pipelines()[0]["good"]
    monkeypatch.setattr(issues, "select_pipeline", lambda *_: good)
    monkeypatch.setattr(issues, "publish_result", publish)
    monkeypatch.setattr(issues, "deliver_open", lambda _: None)
    monkeypatch.setattr(issues, "open_issues", lambda _: [(7, set(), None), (8, set(), None)])
    monkeypatch.setattr(issues.github, "call", lambda tool, repository, **values: {"id": "5", "labels": []})
    monkeypatch.setattr(sys, "argv", ["lnxdev-mcp-issues"])
    assert issues.main() == 0
    assert order[:2] == ["run 7", "run 8"] and sorted(order[2:]) == ["page 7", "page 8"]
    assert not [claim for claim in issues.main_client().status() if claim.resource.startswith("issue/")]
