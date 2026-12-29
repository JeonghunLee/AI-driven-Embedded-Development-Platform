"""lnxdev-cli project: the source of the target board gets into Git, and no file is lost."""

import subprocess
import sys

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import Projects, load_projects
from sub_mcp.cli import project


@pytest.fixture
def folder(tmp_path, monkeypatch):
    path = tmp_path / "hello"
    path.mkdir()
    (path / "hello.s").write_text("source")
    (path / "hello.o").write_text("result")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setattr(project, "load_projects", lambda: Projects(None, path))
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
    [old] = tmp_path.glob("hello-before-*")
    assert (old / "hello.s").read_text() == "source" and str(old) in capsys.readouterr().out


@pytest.mark.parametrize("address, reason", [
    ("--upload-pack=x", "must begin"), ("ext::sh -c x", "must begin"), ("/tmp/x", "must begin"),
    ("https://user:token@example.com/x.git", "password or token"), ("https://example.com/missing.git", "nothing was changed"),
])  # fmt: skip
def test_a_bad_address_changes_nothing(folder, tmp_path, address, reason):
    (tmp_path / ".gitconfig").write_text(f'[url "{tmp_path}/"]\n\tinsteadOf = https://example.com/\n')  # no network
    with pytest.raises(ToolError, match=reason):
        project.clone(folder, address)
    assert sorted(path.name for path in folder.iterdir()) == ["hello.o", "hello.s"] and not [*tmp_path.glob("hello-*"), *tmp_path.glob(".clone-*")]


def test_nothing_while_a_job_runs(folder, monkeypatch, capsys):
    monkeypatch.setattr(project, "in_use", lambda: ["project/hello: claude for 'build'"])
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli project", "init"])
    assert project.main() == 2 and "claude" in capsys.readouterr().err and not (folder / ".git").exists()
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli project", "state"])
    assert project.main() == 0


def test_a_clone_gets_a_folder_next_to_the_others(folder, tmp_path, monkeypatch, capsys):
    projects = tmp_path / "target_projects"
    (projects / "hello").mkdir(parents=True)
    (projects / "patch").mkdir()
    monkeypatch.setattr(project, "load_projects", lambda: Projects(projects, projects / "hello"))
    monkeypatch.setattr(project, "clone", lambda target, address: f"cloned into {target.name}")
    monkeypatch.setattr(project, "target_tools_dir", lambda: tmp_path / "target_tools")

    def run(*arguments):
        monkeypatch.setattr(sys, "argv", ["lnxdev-cli project", *arguments])
        return project.main(), capsys.readouterr()

    for arguments, name in ((["git@github.com:me/my-esp32.git"], "my-esp32"), (["https://example.com/me/app/"], "app"), (["git@github.com:me/x.git", "other"], "other")):
        code, output = run("clone", *arguments)
        assert code == 0 and f"cloned into {name}" in output.out and f'directory = "{{target_projects}}/{name}"' in output.out
    assert "target_projects/app" in (tmp_path / "target_tools/app.toml").read_text() and "write the path into" in output.out
    (projects / "my-esp32").mkdir()
    (projects / "my-esp32" / "main.c").write_text("mine")
    for arguments, reason in ((["git@github.com:me/my-esp32.git"], "there already"), (["git@github.com:me/patch.git"], "cannot be"), (["https://example.com/x.git", "../x"], "cannot be")):
        code, output = run("clone", *arguments)
        assert code == 1 and reason in output.err
    code, output = run("state")
    assert code == 0 and "hello" in output.out and "my-esp32" in output.out and "patch is not" not in output.out
    assert run("state", "missing")[0] == 1


def test_the_settings_of_several_projects(tmp_path, monkeypatch):
    settings = tmp_path / "target_boards.toml"
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))

    def write(default):
        settings.write_text(f'[folders]\ntarget_projects = "{tmp_path}/target_projects"\nproject = "{default}"\n')

    for name in ("hello", "my-esp32", "patch", ".hidden"):
        (tmp_path / "target_projects" / name).mkdir(parents=True)
    write("{target_projects}/hello")
    projects = load_projects()
    assert projects.names == ["hello", "my-esp32"] and projects.patches == tmp_path / "target_projects" / "patch"
    assert projects.find().name == "hello" and projects.name_of(projects.folder / "my-esp32" / "src") == "my-esp32"
    assert projects.name_of(tmp_path) == projects.name_of(projects.folder) == projects.name_of(projects.patches) == ""
    for name in ("patch", "../x", ".hidden", "missing"):
        with pytest.raises(ToolError, match="no project"):
            projects.find(name)
    for wrong in ("{target_projects}/patch", str(tmp_path / "elsewhere")):
        write(wrong)
        with pytest.raises(ToolError, match="must be a folder in target_projects"):
            load_projects()
    settings.write_text(f'[folders]\nproject = "{tmp_path}/project-main"\n')  # a server from before
    assert load_projects().patches == tmp_path / "project-main" / "patches" and load_projects().names == ["project-main"]
