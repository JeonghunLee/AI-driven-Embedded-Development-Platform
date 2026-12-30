"""BUG_ID and PATCH_ID: the server checks them with the results of the tests."""

import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from pipeline_runner import issues
from main_mcp.config import Projects
from pipeline_runner.bugs import Records

BOARD = "board-a"
DIFF = "--- a/src/uart.c\n+++ b/src/uart.c\n@@ -1 +1 @@\n-old\n+new\n"


@pytest.fixture
def records(tmp_path):
    (tmp_path / "project").mkdir()
    return Records(tmp_path, Projects(None, tmp_path / "project"))


def job(folder, name, minutes=0, mode="mock", **tests):
    """Write the report of a job, minutes from now. A test is written as CT_UART_001=(passed, failed)."""
    run_id = f"{datetime.now() + timedelta(minutes=minutes):%Y%m%d-%H%M%S}-{name}"
    (folder / BOARD / run_id).mkdir(parents=True)
    data = {key.replace("_", "-"): {"mode": mode, "passed": passed, "failed": failed} for key, (passed, failed) in tests.items()}
    (folder / BOARD / run_id / "report.json").write_text(json.dumps({"tests": data}))
    return run_id


def report(records, run_id, tests=(), title="UART loses a byte", cause="It does not wait.", places=("src/uart.c:42",), commit="6a48ae7"):
    return records.report_bug(title, run_id, list(tests), cause, list(places), commit, 12, "claude")


def ran(folder, run_id, **builds):
    (folder / BOARD / run_id / "run-001-report.json").write_text(json.dumps({"builds": {key.replace("_", "-"): value for key, value in builds.items()}}))
    return run_id


def test_the_tested_build_must_have_the_patch(records, tmp_path):
    project = tmp_path / "project"

    def git(*arguments):
        return subprocess.run(["git", "-C", project, "-c", "user.name=a", "-c", "user.email=a@example.com", *arguments], check=True, capture_output=True, text=True).stdout.strip()

    def commit(text):
        (project / "src" / "uart.c").write_text(text)
        git("add", "src")
        git("commit", "-qm", text)
        return git("rev-parse", "--short=7", "HEAD")

    (project / "src").mkdir()
    git("init", "-q")
    old, other, new = commit("old\n"), commit("other\n"), commit("new\n")
    failed = ran(tmp_path, job(tmp_path, "first", -5, mode="hil", CT_UART_001=(0, 1)), CD_HELLO_001=f"CI-HELLO-001@{old}")
    patch = records.propose_patch(report(records, failed, commit=old).bug_id, "Wait", DIFF, "claude")
    records.update_patch(patch.patch_id, "approved", "", "", "", "claude")
    flashed = ran(tmp_path, job(tmp_path, "flash", 5), CD_HELLO_001=f"CI-HELLO-001@{new}")
    alone = job(tmp_path, "alone", 6, mode="hil", CT_UART_001=(1, 0))  # the server has flashed the board just before this test
    assert records._check_build(records.bug(patch.bug_id), records.patch(patch.patch_id), alone, new, flashed) == f"CI-HELLO-001@{new}"
    for minutes, build, change, reason in ((1, old, "", "is the build with BG-UART-001"), (2, other, "", "is not in the commit"), (3, new, other, "not the commit"), (4, None, "", "does not tell which build")):
        tested = job(tmp_path, "again", minutes, mode="hil", CT_UART_001=(1, 0))
        if build:
            ran(tmp_path, tested, CD_HELLO_001=f"CI-HELLO-001@{build}")
        with pytest.raises(ToolError, match=reason):
            records.update_patch(patch.patch_id, "verified", "", tested, change, "claude")
    good = ran(tmp_path, job(tmp_path, "good", 5, mode="hil", CT_UART_001=(1, 0)), CD_HELLO_001=f"CI-HELLO-001@{new}")
    assert records.update_patch(patch.patch_id, "verified", "", good, new, "claude").tested == f"CI-HELLO-001@{new}"
    assert git("status", "--porcelain", "--", "src") == ""


def test_a_job_of_the_same_second_is_not_after_the_approval(records, tmp_path):
    patch = records.propose_patch(report(records, job(tmp_path, "first", -5, CT_UART_001=(0, 1))).bug_id, "Wait", DIFF, "claude")
    approved = records.update_patch(patch.patch_id, "approved", "", "", "", "claude").approved
    (tmp_path / BOARD / job(tmp_path, "x", 1, CT_UART_001=(1, 0))).rename(tmp_path / BOARD / f"{approved}-same")
    with pytest.raises(ToolError, match="did not start after"):
        records.update_patch(patch.patch_id, "verified", "", f"{approved}-same", "", "claude")


def test_from_a_failure_to_a_verified_patch(records, tmp_path):
    failed = job(tmp_path, "first", -5, CT_UART_001=(7, 3), CT_UART_002=(10, 0))
    bug = report(records, failed)
    assert (bug.bug_id, bug.state, bug.test_ids, bug.failed, bug.runs) == ("BG-UART-001", "open", ["CT-UART-001"], 3, 10)
    patch = records.propose_patch(bug.bug_id, "Wait for the end", DIFF, "claude")
    assert (patch.patch_id, patch.state) == ("PT-UART-001", "proposed")
    with pytest.raises(ToolError, match="is not finished yet"):
        records.propose_patch(bug.bug_id, "Another one", DIFF, "codex")
    with pytest.raises(ToolError, match="Possible now: approved or rejected"):
        records.update_patch(patch.patch_id, "verified", "", failed, "", "claude")
    records.update_patch(patch.patch_id, "approved", "", "", "", "claude")

    for minutes, mode, result, reason in (
        (-1, "mock", (10, 0), "did not start after the patch was approved"),
        (1, "hil", (10, 0), "in the mode mock"),
        (2, "mock", (9, 1), "is not fixed"),
        (3, "mock", (1, 0), "repeat it as often"),
    ):
        with pytest.raises(ToolError, match=reason):
            records.update_patch(patch.patch_id, "verified", "", job(tmp_path, "again", minutes, mode, CT_UART_001=result), "", "claude")
    good = job(tmp_path, "good", 4, CT_UART_001=(10, 0))
    records.update_patch(patch.patch_id, "verified", "", good, "abcdef1", "claude")
    assert records.bug(bug.bug_id).state == "closed" and records.patch(patch.patch_id).commit == "abcdef1"

    page = (tmp_path / BOARD / "bugs" / "BG-UART-001" / "bug.md").read_text()
    assert "src/uart.c:42" in page and "It does not wait." in page and "#12" in page and "PT-UART-001" in page
    folder = tmp_path / "project" / "patches"
    page = (folder / "PT-UART-001.md").read_text()
    for text in ("BG-UART-001: UART loses a byte", "It does not wait.", "`src/uart.c:42`", "| failed in 3 of 10 runs | passed in 10 of 10 runs |"):
        assert text in page
    assert "| [PT-UART-001](PT-UART-001.md) | **verified** | BG-UART-001" in (folder / "PATCHES.md").read_text()
    assert "+new" in page and f"passed in {good}" in page
    assert (folder / "PT-UART-001.diff").read_text() == DIFF
    assert sorted(path.name for path in folder.iterdir()) == ["PATCHES.md", "PT-UART-001.diff", "PT-UART-001.md"]  # no folders
    assert report(records, failed).bug_id == "BG-UART-002"  # it has come back
    with pytest.raises(ToolError, match="is closed"):
        records.propose_patch("BG-UART-001", "x", DIFF, "claude")


def test_each_test_of_a_bug_has_its_own_number_of_runs(records, tmp_path):
    failed = job(tmp_path, "first", -5, CT_UART_001=(0, 1), CT_UART_002=(9, 1))
    bug = report(records, failed)
    assert bug.runs_of == {"CT-UART-001": 1, "CT-UART-002": 10}
    patch = records.propose_patch(bug.bug_id, "Wait", DIFF, "claude")
    records.update_patch(patch.patch_id, "approved", "", "", "", "claude")
    with pytest.raises(ToolError, match="CT-UART-002 has passed only 1 times .* found in 10 runs"):
        records.update_patch(patch.patch_id, "verified", "", job(tmp_path, "short", 1, CT_UART_001=(1, 0), CT_UART_002=(1, 0)), "", "claude")
    records.update_patch(patch.patch_id, "verified", "", job(tmp_path, "good", 2, CT_UART_001=(1, 0), CT_UART_002=(10, 0)), "", "claude")


def test_the_page_tells_what_the_test_checks(records, tmp_path, monkeypatch):
    monkeypatch.setattr("pipeline_runner.bugs.tests_folder", lambda: Path(__file__).parents[1] / "pytest")
    bug = report(records, job(tmp_path, "first", CT_UART_003=(0, 1)), cause="First line | with a bar\nSecond line")
    records.propose_patch(bug.bug_id, "Fix", DIFF, "claude")
    folder = tmp_path / "project" / "patches"
    page = (folder / "PT-UART-001.md").read_text()
    assert "First line \\| with a bar<br/>Second line" in page and "| Not verified yet |" in page
    assert re.search(r"\| CT-UART-003 \| \w.+ \| failed in 1 of 1 runs", page)
    shutil.rmtree(folder)  # as on a branch without it
    records.update_patch("PT-UART-001", "rejected", "Too slow", "", "", "claude")
    assert "Too slow" in (folder / "PT-UART-001.md").read_text()
    with pytest.raises(ToolError, match="There is no project"):
        Records(tmp_path, Projects(None, tmp_path / "none")).propose_patch(bug.bug_id, "Fix", DIFF, "claude")


def test_a_number_of_the_project_is_not_used_again(records, tmp_path):
    """The results of the server can be deleted, but the project still has the patch."""
    folder = tmp_path / "project" / "patches"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "PT-UART-004.md").write_text("x")
    bug = report(records, job(tmp_path, "first", CT_UART_001=(0, 1)))
    assert records.propose_patch(bug.bug_id, "Fix", DIFF, "claude").patch_id == "PT-UART-005"


def test_a_rejected_patch_stays(records, tmp_path):
    bug = report(records, job(tmp_path, "first", CT_USB_001=(0, 1)))
    first = records.propose_patch(bug.bug_id, "One", DIFF, "claude").patch_id
    with pytest.raises(ToolError, match="Write the reason"):
        records.update_patch(first, "rejected", " ", "", "", "claude")
    records.update_patch(first, "rejected", "Too slow", "", "", "claude")
    second = records.propose_patch(bug.bug_id, "Two", DIFF, "claude").patch_id
    assert records.bug(bug.bug_id).patches == [first, second] == ["PT-USB-001", "PT-USB-002"]
    assert "Too slow" in records.patch(first).history[-1] and records.bug(bug.bug_id).state == "open"


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"tests": ["CT-UART-002"]}, "has not failed"),
        ({"cause": " "}, "after its analysis"),
        ({"places": []}, "places in the source"),
        ({"places": ["/etc/passwd:1"]}, "places in the source"),
        ({"places": ["../a.c:1"]}, "places in the source"),
        ({"places": ["src/uart.c"]}, "places in the source"),
        ({"title": ""}, "one line"),
        ({"commit": "main"}, "7 to 40"),
    ],
)
def test_wrong_bugs(records, tmp_path, change, reason):
    failed = job(tmp_path, "first", CT_UART_001=(0, 1), CT_UART_002=(1, 0))
    with pytest.raises(ToolError, match=reason):
        report(records, failed, **change)
    assert records.bugs() == []


def test_only_real_jobs_and_names(records, tmp_path):
    with pytest.raises(ToolError, match="No CT_ID or DV_ID has failed"):
        report(records, job(tmp_path, "good", CT_UART_001=(1, 0)))
    for name in ("../x", "20260101-000000-none"):
        with pytest.raises(ToolError, match=re.escape(name)):
            report(records, name)
    with pytest.raises(ToolError, match="must look like BG-UART-001"):
        records.bug("../../x")
    with pytest.raises(ToolError, match="There is no BG-UART-009"):
        records.propose_patch("BG-UART-009", "x", DIFF, "claude")
    with pytest.raises(ToolError, match="needs? result_dir"):
        Records(None)
    bug = report(records, job(tmp_path, "first", CT_UART_001=(0, 1)))
    with pytest.raises(ToolError, match=f"already {bug.bug_id}"):
        report(records, job(tmp_path, "second", 1, CT_UART_001=(0, 1)))
    with pytest.raises(ToolError, match="unified diff"):
        records.propose_patch(bug.bug_id, "x", "change it", "claude")
    with pytest.raises(ToolError, match="git cannot read this diff: .*corrupt patch"):  # the numbers in @@ promise more lines
        records.propose_patch(bug.bug_id, "x", DIFF.replace("-1 +1", "-1,7 +1,7"), "claude")
    assert not records.patches()


def test_the_answer_to_an_issue_names_only_the_id(records, tmp_path, monkeypatch):
    report(records, job(tmp_path, "first", CT_UART_001=(0, 1)))
    monkeypatch.setattr(issues, "load_result_dir", lambda: tmp_path)

    class Job:
        tests = {"CT-UART-001": {"failed": 1}}

    assert issues._known_bugs(Job) == ["`BG-UART-001`"]
    Job.tests = {"CT-UART-001": {"failed": 0}}
    assert issues._known_bugs(Job) == []
    monkeypatch.setattr(issues, "load_result_dir", lambda: None)
    assert issues._known_bugs(Job) == []


def test_only_the_user_approves_unless_the_settings_say_auto(records, tmp_path, monkeypatch):
    """The tools as an agent uses them, and the command of the user in a real terminal."""
    import os
    import pty
    import sys
    from types import SimpleNamespace

    from main_mcp import server

    settings = tmp_path / "target_boards.toml"
    text = f'result_dir = "{tmp_path}"\n[folders]\nproject = "{tmp_path}/project"\n'
    settings.write_text(text)
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    agent = SimpleNamespace(session=SimpleNamespace(client_params=None))
    command = [sys.executable, "-m", "pipeline_runner.patch_cli"]

    def terminal(answer, *arguments):
        """Run the command with a terminal as its input."""
        ours, theirs = pty.openpty()
        os.write(ours, f"{answer}\n".encode())
        try:
            return subprocess.run([*command, *arguments], stdin=theirs, capture_output=True, text=True, timeout=30)
        finally:
            os.close(ours)
            os.close(theirs)

    bug = report(records, job(tmp_path, "first", -5, CT_UART_001=(0, 1)))
    patch = server.propose_patch(bug.bug_id, "Wait", DIFF, agent)
    assert patch.state == "proposed" and not patch.approved
    with pytest.raises(ToolError, match="Only the user can approve"):
        server.update_patch(patch.patch_id, "approved", agent)
    refused = subprocess.run([*command, "approve", patch.patch_id], input="yes\n", capture_output=True, text=True, timeout=30)
    assert refused.returncode == 1 and "Only a person" in refused.stderr
    for answer in ("n", "", "no", "ya"):  # only Enter approves nothing
        assert terminal(answer, "approve", patch.patch_id).returncode == 1 and records.patch(patch.patch_id).state == "proposed"
    listed = subprocess.run([*command, "list"], capture_output=True, text=True, timeout=30).stdout
    assert f"{patch.patch_id}  proposed" in listed and 'approval_issue = "ask", approval_local = "ask"' in listed and " issue #12 " in listed
    assert "  Branch:" not in subprocess.run([*command, "show", patch.patch_id], capture_output=True, text=True, timeout=30).stdout  # its job has no source in Git
    done = terminal("y", "approve", patch.patch_id)
    assert "+new" in done.stdout and "is approved" in done.stdout, done.stderr
    assert done.returncode == 1 and "stays approved" in done.stdout  # here is no project that could be tested, see test_patch_run.py
    assert "approved, written by the user in a terminal" in records.patch(patch.patch_id).history[-1] and records.patch(patch.patch_id).approved_in == "terminal"
    assert terminal("yes", "approve", patch.patch_id).returncode == 1  # already done
    assert terminal("", "reject", patch.patch_id, "Too slow").returncode == 0

    settings.write_text(text + '[patches]\napproval = "auto"\n')
    patch = server.propose_patch(bug.bug_id, "Wait longer", DIFF, agent)
    assert patch.state == "approved" and patch.approved and "nobody was asked" in patch.history[-1]
    settings.write_text(text + '[patches]\napproval = "yes"\n')
    with pytest.raises(ToolError, match="must be"):
        server.update_patch(patch.patch_id, "approved", agent)


def test_the_state_is_never_written_into_the_project(records, tmp_path, monkeypatch):
    """Here the project is below the results, so its folder patches/ looks like that of a board. The order in which folders are found must not matter."""
    found = Path.glob
    monkeypatch.setattr(Path, "glob", lambda self, pattern: sorted(found(self, pattern), reverse=True))  # "project" before "board-a"
    bug = report(records, job(tmp_path, "first", CT_USB_001=(0, 1)))
    patch = records.propose_patch(bug.bug_id, "One", DIFF, "claude").patch_id
    records.update_patch(patch, "approved", "", "", "", "claude")
    assert records.patch(patch).state == "approved" and not list((tmp_path / "project").rglob("*.json"))


def test_older_records_can_still_be_read(records, tmp_path):
    """They call the RUN_ID job_id."""
    run_id = job(tmp_path, "first", CT_UART_001=(0, 1))
    bug = report(records, run_id)
    [file] = tmp_path.glob("*/bugs/*/bug.json")
    file.write_text(file.read_text().replace('"run_id"', '"job_id"'))
    assert records.bug(bug.bug_id) == bug and records.bugs() == [bug] and bug.run_id == run_id


def test_the_patches_of_all_projects_are_in_one_place(tmp_path):
    folder = tmp_path / "target_projects"
    for name in ("hello", "my-esp32"):
        (folder / name).mkdir(parents=True)
    records = Records(tmp_path, Projects(folder, folder / "hello"))
    failed = job(tmp_path, "first", -5, CT_UART_001=(0, 1))
    path = tmp_path / BOARD / failed / "report.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | {"directory": str(folder / "my-esp32" / "app")}))
    bug = report(records, failed)
    other = report(records, job(tmp_path, "second", -4, CT_UART_001=(0, 1)))
    assert (bug.project, other.project) == ("my-esp32", "hello") and bug.bug_id != other.bug_id  # the same test, but another source
    first, second = (records.propose_patch(found.bug_id, "Wait", DIFF, "claude") for found in (bug, other))
    assert first.project == "my-esp32" and records.project_of(first) == folder / "my-esp32"
    assert (folder / "patch" / "my-esp32" / f"{first.patch_id}.diff").read_text() == DIFF
    text = (folder / "patch" / "PATCHES.md").read_text()
    assert f"| my-esp32 | [{first.patch_id}](my-esp32/{first.patch_id}.md)" in text and f"| hello | [{second.patch_id}](hello/{second.patch_id}.md)" in text
    assert sorted(path.name for path in folder.iterdir()) == ["hello", "my-esp32", "patch"] and not any((folder / "hello").iterdir())
    with pytest.raises(ToolError, match="no project missing"):
        records.report_bug("x", failed, [], "y", ["a.c:1"], "", None, "claude", "missing")
