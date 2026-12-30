"""A proposal keeps a Git diff and can put aside just the files it names."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from pipeline_runner import patch_cli
from pipeline_runner.patch_apply import git

BUG = "BG-UART-001"
PATCH = "PT-UART-001"


@pytest.fixture
def project(tmp_path, monkeypatch):
    folder = tmp_path / "hello"  # the locks of the tests are beside it
    folder.mkdir()
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    git(folder, "init", "-q", "-b", "main")
    (folder / "uart.c").write_bytes(b"old\n")
    git(folder, "add", "--", "uart.c")
    git(folder, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "first")
    git(folder, "config", "user.name", "Test")
    git(folder, "config", "user.email", "test@example.com")
    return folder


@pytest.fixture
def terminal(project, monkeypatch):
    saved, reserved = [], []
    bug = SimpleNamespace(bug_id=BUG, project=project.name, state="open", test_ids=["CT-UART-001"], title="Lost byte", patches=[], issue=42)

    def store(*arguments):
        assert reserved == [project]
        saved.append(arguments)
        return SimpleNamespace(patch_id=PATCH, state="proposed")

    @contextmanager
    def reserve(folder):
        reserved.append(folder)
        try:
            yield
        finally:
            reserved.remove(folder)

    records = SimpleNamespace(bug=lambda _: bug, bugs=lambda: [bug], patches=lambda: [], _name=lambda _: bug.project, project_of=lambda _: project, propose_patch=store)
    monkeypatch.setattr(patch_cli, "open_records", lambda: records)
    monkeypatch.setattr(patch_cli, "reserve_proposal", reserve)
    monkeypatch.setattr(patch_cli, "automatic", lambda issue: issue != 42)

    def run(*arguments, answers=(), tty=True):
        typed = iter(answers)
        monkeypatch.setattr(patch_cli.sys, "stdin", SimpleNamespace(isatty=lambda: tty, readline=lambda: next(typed)))
        monkeypatch.setattr(patch_cli.sys, "argv", ["patch", "propose", *arguments])
        code = patch_cli.main()
        assert not reserved
        return code

    return records, saved, run


def test_diff_applies_to_head_and_stash_pop_restores_the_files(project, terminal, capsys):
    _, saved, run = terminal
    source, new, other = (project / name for name in ("uart.c", "new file", "notes"))
    source.write_bytes(b"staged\n")
    git(project, "add", "--", "uart.c")
    source.write_bytes(b"fixed \r\n")
    new.write_bytes(b"new with trailing spaces  \n")
    other.write_bytes(b"keep\n")
    before = git(project, "status", "--porcelain")
    assert run(BUG, "-m", "Fix the count", answers=["y", "n", "y", "y"]) == 0
    [(bug, summary, diff, agent, automatic)] = saved
    assert (bug, summary, agent, automatic) == (BUG, "Fix the count", "user", False)
    assert source.read_bytes() == b"old\n" and not new.exists() and other.read_bytes() == b"keep\n"
    git(project, "apply", "--check", "-", text=diff, raw=True)
    assert PATCH in git(project, "stash", "list", "-1")
    git(project, "stash", "pop", "--index")
    assert git(project, "status", "--porcelain") == before
    assert git(project, "show", ":uart.c") == "staged"
    assert source.read_bytes() == b"fixed \r\n" and new.read_bytes() == b"new with trailing spaces  \n"
    text = capsys.readouterr().out
    assert "git stash pop --index" in text and f"lnxdev-cli patch approve {PATCH}" in text


def test_declining_stash_leaves_the_index_and_new_file_as_they_were(project, terminal):
    _, saved, run = terminal
    (project / "new").write_text("new\n")
    assert run("-m", "Add a file", answers=["1", "y", "y", "n"]) == 0
    assert len(saved) == 1
    assert git(project, "status", "--porcelain") == "?? new"
    assert not git(project, "stash", "list")


def test_failed_stash_keeps_the_patch_and_explains_recovery(project, terminal, monkeypatch, capsys):
    _, saved, run = terminal
    (project / "uart.c").write_text("fixed\n")

    def fail_stash(folder, *arguments, **options):
        if arguments[:2] == ("stash", "push"):
            raise ToolError("stash failed")
        return git(folder, *arguments, **options)

    monkeypatch.setattr(patch_cli, "git", fail_stash)
    assert run(BUG, "-m", "Fix it", answers=["y", "y"]) == 1
    assert len(saved) == 1 and (project / "uart.c").read_text() == "fixed\n"
    error = capsys.readouterr().err
    assert f"{PATCH} is stored" in error and "git stash list" in error


def test_waiting_patch_excludes_its_bug(terminal, capsys):
    records, saved, run = terminal
    records.patches = lambda: [SimpleNamespace(bug_id=BUG, patch_id=PATCH, state="approved")]
    assert run() == 1
    assert run(BUG) == 1
    assert f"{PATCH} for {BUG} is still waiting" in capsys.readouterr().err
    assert not saved


def test_no_change_needs_no_summary(terminal, capsys):
    _, saved, run = terminal
    assert run(BUG) == 0
    assert "Nothing is changed in hello." in capsys.readouterr().out
    assert not saved


def test_propose_without_a_terminal_names_the_missing_bug(terminal, capsys):
    _, saved, run = terminal
    assert run(tty=False) == 1
    assert "BUG_ID is missing" in capsys.readouterr().err
    assert not saved
