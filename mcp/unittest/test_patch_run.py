"""After an approval the server goes on without an AI agent: it applies the patch, tests it, and records the result."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import PatchesConfig, Projects
from main_mcp.locks import DeviceBusy
from pipeline_runner import patch_apply, patch_cli, patch_run
from pipeline_runner.bugs import Records

NAME = "PL-NoBoard-CI-CT-Text-001"


class Server:
    """A project with a bug on the branch work, a pipeline that finds it, and a patch for it."""

    def __init__(self, folder: Path) -> None:
        self.project, self.results = folder / "projects" / "hello", folder / "result"
        (self.project / "src").mkdir(parents=True)
        pipelines = folder / "pipelines" / NAME
        pipelines.mkdir(parents=True)
        (pipelines / f"{NAME}.toml").write_text(f'directory = "{self.project}"\n')
        (pipelines / f"{NAME}.sh").write_text(f'step look true\nstep text {sys.executable} check.py "$RUN_PREFIX-test-CT-UART-001.json"\n')
        (self.project / "check.py").write_text(
            "import json, pathlib, sys\n"
            "good = pathlib.Path('src/uart.c').read_text() == 'new\\n'\n"
            "result = {'test_id': 'CT-UART-001', 'status': 'PASS' if good else 'FAIL', 'seconds': 1, 'mode': 'mock', 'metrics': {}, 'statistics': {}, 'sub_tests': []}\n"
            "pathlib.Path(sys.argv[1]).write_text(json.dumps(result))\n"
            "sys.exit(not good)\n"
        )
        (self.project / "src" / "uart.c").write_text("fine\n")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "a")
        self.git("config", "user.email", "a@example.com")
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        self.git("switch", "-qc", "work")
        (self.project / "src" / "uart.c").write_text("old\n")
        self.git("commit", "-qam", "bug")
        self.git("switch", "-q", "main")
        self.settings = folder / "target_boards.toml"
        self.settings.write_text(f'lock_dir = "{folder}"\nresult_dir = "{self.results}"\npipelines_dir = "{folder / "pipelines"}"\n[folders]\ntarget_projects = "{self.project.parent}"\nproject = "{self.project}"\n')
        self.records = Records(self.results, Projects(self.project.parent, self.project))
        self.told: list[str] = []

    def git(self, *arguments: str) -> str:
        return subprocess.run(["git", "-C", self.project, *arguments], check=True, capture_output=True, text=True).stdout.strip()

    def patch(self, text: str = "new", runs: int = 1) -> str:
        job = self.results / "NoBoard" / "20260101-100000-first"
        job.mkdir(parents=True)
        (job / "report.json").write_text(json.dumps({"pipeline": NAME, "tests": {"CT-UART-001": {"mode": "mock", "passed": runs - 1, "failed": 1}}}))
        (job / "run-001-source-CI-X-001.json").write_text(json.dumps({"commit": self.git("rev-parse", "work"), "not_committed": False, "branch": "work"}))
        bug = self.records.report_bug("Wrong text", job.name, [], "It is old", ["src/uart.c:1"], "", None, "claude")
        return self.records.propose_patch(bug.bug_id, "Write new", f"--- a/src/uart.c\n+++ b/src/uart.c\n@@ -1 +1 @@\n-old\n+{text}\n", "claude").patch_id

    def approve(self, name: str) -> None:
        self.records.update_patch(name, "approved", "", "", "", "user", "terminal")

    def follow(self, name: str) -> patch_run.Followed:
        return patch_run.follow(self.records, name, tell=self.told.append)


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    return Server(tmp_path)


def test_an_approved_patch_is_applied_and_verified(server):
    name = server.patch(runs=2)
    with pytest.raises(ToolError, match="is proposed. Only an approved patch"):
        server.follow(name)
    server.approve(name)
    done = server.follow(name)
    patch = server.records.patch(name)
    assert done.passed, (done, server.told)
    assert (patch.state, patch.verified_run, server.records.bug(patch.bug_id).state) == ("verified", done.run_id, "closed")
    assert server.git("log", "--format=%s", "fix/pt-uart-001").splitlines() == ["fix: Write new", "bug", "first"]  # it starts at the branch with the bug
    assert server.git("branch", "--show-current") == "main" and not server.git("status", "--porcelain", "--untracked-files=no")
    assert "Run 2 of 2: passed" in server.told  # as often as before
    assert not patch_run.main_client().status()  # everything is free again


def test_a_wrong_patch_stays_approved_and_says_why(server):
    name = server.patch("other")
    server.approve(name)
    done = server.follow(name)
    patch = server.records.patch(name)
    assert not done.passed and patch.state == "approved" and patch.followed and f"not verified in {done.run_id}" in patch.history[-1]
    assert server.git("branch", "--show-current") == "main" and server.records.bug(patch.bug_id).state == "open"
    assert not server.follow(name).passed  # a second start does not apply it twice
    assert server.git("log", "--format=%s", "fix/pt-uart-001").splitlines()[0] == "fix: Write new"


def test_it_goes_on_after_an_interruption(server, monkeypatch):
    name = server.patch()
    server.approve(name)
    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        patched.setattr(server.records, "applied", lambda *_: (_ for _ in ()).throw(KeyboardInterrupt))  # after the commit, before the record
        server.follow(name)
    assert not server.records.patch(name).commit and not patch_run.main_client().status()
    assert server.follow(name).passed and server.records.patch(name).state == "verified"


def test_a_branch_of_an_interrupted_start_is_used_again(server):
    name = server.patch()
    server.approve(name)
    server.git("branch", "fix/pt-uart-001", "work")  # interrupted before the commit
    assert server.follow(name).passed
    assert server.git("log", "--format=%s", "fix/pt-uart-001").splitlines()[0] == "fix: Write new"


def test_a_branch_with_other_commits_stays(server):
    name = server.patch()
    server.approve(name)
    server.git("switch", "-qc", "fix/pt-uart-001")
    server.git("commit", "-q", "--allow-empty", "-m", "own work")
    server.git("switch", "-q", "main")
    with pytest.raises(ToolError, match="already exists"):
        server.follow(name)
    assert server.git("log", "-1", "--format=%s", "fix/pt-uart-001") == "own work"


def test_a_patch_that_was_rejected_while_it_waited_changes_nothing(server, monkeypatch):
    name = server.patch()
    server.approve(name)
    monkeypatch.setattr(patch_run, "require_free", lambda _: server.records.update_patch(name, "rejected", "No", "", "", "user"))
    with pytest.raises(ToolError, match="is rejected now"):
        server.follow(name)
    assert server.git("branch", "--list", "fix/*") == "" and not patch_run.main_client().status()


def test_only_the_files_of_the_patch_are_committed(server):
    name = server.patch()
    server.approve(name)
    server.git("switch", "-q", "work")
    (server.project / "patches").mkdir()
    (server.project / "patches" / "own.txt").write_text("not ready\n")
    server.git("add", "patches/own.txt")
    done = patch_apply.bring_in(server.project, server.records.patch(name), PatchesConfig(commit=True))
    assert done.commit and server.git("show", "--name-only", "--format=", "HEAD") == "src/uart.c"
    assert server.git("diff", "--cached", "--name-only") == "patches/own.txt"  # it is still there


def test_a_failed_push_is_tried_again_and_told(server, tmp_path):
    server.settings.with_name("server.toml").write_text("[patches]\ncommit = true\npush = true\n")
    name = server.patch()
    server.approve(name)
    done = server.follow(name)  # there is no origin
    assert done.passed and "only on this server" in done.text


def test_nothing_changes_while_the_project_is_in_use(server, monkeypatch):
    name = server.patch()
    server.approve(name)

    def busy(project):
        raise DeviceBusy("in use")

    monkeypatch.setattr(patch_run, "require_free", busy)
    with pytest.raises(DeviceBusy):
        server.follow(name)
    assert not server.records.patch(name).followed and server.git("branch", "--list", "fix/*") == ""


def test_a_terminal_asks_first_and_then_works(server, monkeypatch, capsys):
    name, answers = server.patch(), iter(["y\n"])
    monkeypatch.setattr(patch_cli.sys, "stdin", type("Terminal", (), {"isatty": lambda self: True, "readline": lambda self: next(answers)})())
    monkeypatch.setattr(patch_cli, "open_records", lambda: server.records)
    monkeypatch.setattr(patch_cli.sys, "argv", ["patch", "approve", name])
    assert patch_cli.main() == 0
    shown = capsys.readouterr().out
    assert f"applies it, commits it, and runs {NAME}." in shown and f"{name} is verified" in shown
