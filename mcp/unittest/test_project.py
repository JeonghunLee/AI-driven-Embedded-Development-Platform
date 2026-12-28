"""lnxdev-cli project: the source of the target board gets into Git, and no file is lost."""

import subprocess
import sys

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from sub_mcp.cli import project


@pytest.fixture
def folder(tmp_path, monkeypatch):
    path = tmp_path / "project-main"
    path.mkdir()
    (path / "hello.s").write_text("source")
    (path / "hello.o").write_text("result")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setattr(project, "load_patches_dir", lambda: path / "patches")
    monkeypatch.setattr(project, "in_use", lambda: [])
    return path


def git(folder, *arguments):
    return subprocess.run(["git", "-C", str(folder), "-c", "user.name=a", "-c", "user.email=a@example.com", *arguments], check=True, capture_output=True, text=True).stdout


def answers(monkeypatch, *lines):
    class Terminal:
        isatty = staticmethod(lambda: True)
        readline = staticmethod(lambda: lines_left.pop(0) + "\n")

    lines_left = list(lines)
    monkeypatch.setattr(sys, "stdin", Terminal)


def test_init(folder, monkeypatch):
    assert "is not in Git" in project.state(folder)
    answers(monkeypatch, "Ada", "ada@example.com")
    text = project.init(folder)
    assert "Ada <ada@example.com>" in text and "only on this server" in text and "nothing" in text
    assert git(folder, "ls-files").split() == [".gitignore", "hello.s"] and (folder / "hello.o").exists()
    with pytest.raises(ToolError, match="already"):
        project.init(folder)


def test_init_again_after_nobody_answered(folder, monkeypatch):
    answers(monkeypatch, "")
    with pytest.raises(ToolError, match="Nothing was entered"):
        project.init(folder)
    answers(monkeypatch, "Ada", "ada@example.com")
    assert "first commit" in project.init(folder)


def test_clone_moves_the_files_away(folder, tmp_path, monkeypatch, capsys):
    origin = tmp_path / "origin"
    origin.mkdir()
    (origin / "main.c").write_text("board")
    git(origin, "init", "-q")
    git(origin, "add", "-A")
    git(origin, "commit", "-qm", "one")
    (tmp_path / ".gitconfig").write_text(f'[url "{origin}"]\n\tinsteadOf = https://example.com/board.git\n')
    answers(monkeypatch, "Ada", "ada@example.com")
    assert "one" in project.clone(folder, "https://example.com/board.git")
    assert (folder / "main.c").read_text() == "board"
    [old] = tmp_path.glob("project-main-before-*")
    assert (old / "hello.s").read_text() == "source" and str(old) in capsys.readouterr().out


@pytest.mark.parametrize("address, reason", [
    ("--upload-pack=x", "must begin"), ("ext::sh -c x", "must begin"), ("/tmp/x", "must begin"),
    ("https://user:token@example.com/x.git", "password or token"), ("https://example.com/missing.git", "nothing was changed"),
])  # fmt: skip
def test_a_bad_address_changes_nothing(folder, tmp_path, address, reason):
    (tmp_path / ".gitconfig").write_text(f'[url "{tmp_path}/"]\n\tinsteadOf = https://example.com/\n')  # no network
    with pytest.raises(ToolError, match=reason):
        project.clone(folder, address)
    assert sorted(path.name for path in folder.iterdir()) == ["hello.o", "hello.s"] and not [*tmp_path.glob("project-main-*"), *tmp_path.glob(".clone-*")]


def test_nothing_while_a_job_runs(folder, monkeypatch, capsys):
    monkeypatch.setattr(project, "in_use", lambda: ["project/project-main: claude for 'build'"])
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli project", "init"])
    assert project.main() == 2 and "claude" in capsys.readouterr().err and not (folder / ".git").exists()
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli project", "state"])
    assert project.main() == 0
