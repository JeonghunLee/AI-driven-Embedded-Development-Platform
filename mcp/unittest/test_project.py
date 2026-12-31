"""lnxdev-cli project: the source of the target board gets into Git, and no file is lost."""

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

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


@pytest.fixture
def manual_projects(tmp_path, monkeypatch):
    root = tmp_path / "target_projects"
    folder = root / "hello"
    folder.mkdir(parents=True)
    projects = Projects(root, folder)
    devices = {
        "BD-ESP32": SimpleNamespace(ci_ids=["CI-ESP32-001"], cd_ids=["CD-ESP32-001"]),
        "BD-ESP32_S3": SimpleNamespace(ci_ids=["CI-ESP32_S3-001"], cd_ids=[]),
        "BD-NoProject": SimpleNamespace(ci_ids=["CI-Other-001", "CI-ESP32-001"], cd_ids=[]),
    }
    builds = {
        "CI-ESP32-001": SimpleNamespace(directory=folder),
        "CI-ESP32_S3-001": SimpleNamespace(directory=folder),
        "CI-Other-001": SimpleNamespace(directory=tmp_path / "other"),
    }
    monkeypatch.setattr(project, "load_config", lambda: SimpleNamespace(devices=devices))
    monkeypatch.setattr(project, "load_ids", lambda: (builds, {}, {}))
    monkeypatch.setattr(project, "load_projects", lambda: projects)
    monkeypatch.setattr(project, "in_use", lambda: [])
    monkeypatch.setattr(project, "public_repository", lambda _: "https://github.com/example/hello")
    (folder / ".git").mkdir()
    return projects, folder


def test_manual_is_made_and_filled(manual_projects, monkeypatch, capsys):
    _, folder = manual_projects
    answers(monkeypatch, "1")
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli project", "manual"])
    assert project.main() == 0
    output = capsys.readouterr().out
    assert "1  BD-ESP32" in output and "2  BD-ESP32_S3" in output and "BD-NoProject" not in output
    manual = folder / "manual"
    assert str(manual) in output and "Nothing is committed." in output
    assert "Target Project: Preview Manual with hello/manual" in output and "http://127.0.0.1:8000/" in output
    assert (manual / ".vscode/tasks.json").read_bytes() == (project.scripts() / "vscode_target/tasks.json").read_bytes()
    assert "BD-ESP32" in (manual / "docs/index.md").read_text(encoding="utf-8")
    assert not (manual / "README.md").exists()
    text = "\n".join(path.read_text(encoding="utf-8") for path in manual.rglob("*") if path.suffix in (".md", ".yml"))
    for name in ("BOARD_ID", "BOARD", "PROJECT", "TARGET_NAME", "CI_ID", "CD_ID", "REPOSITORY"):
        assert "{" + name + "}" not in text
    for value in ("hello", "CI-ESP32-001", "CD-ESP32-001", "https://github.com/example/hello", "{VALUE}", "{CT_ID}"):
        assert value in text


def test_manual_keeps_the_users_text(manual_projects):
    projects, folder = manual_projects
    project.manual(projects, "BD-ESP32")
    index = folder / "manual/docs/index.md"
    text = index.read_text(encoding="utf-8") + "\nMy board notes.\n"
    index.write_text(text, encoding="utf-8")
    with pytest.raises(ToolError, match="already exists"):
        project.manual(projects, "BD-ESP32")
    assert index.read_text(encoding="utf-8") == text
    assert not (folder / "manual-ESP32").exists()


def test_manual_of_a_second_board(manual_projects):
    projects, folder = manual_projects
    project.manual(projects, "BD-ESP32")
    primary = folder / "manual/docs/index.md"
    original = primary.read_bytes()
    output = project.manual(projects, "BD-ESP32_S3")
    second = folder / "manual-ESP32_S3"
    assert str(second) in output and "already exists" in output
    assert primary.read_bytes() == original
    assert "BD-ESP32_S3" in (second / "docs/index.md").read_text(encoding="utf-8")
    assert "{CD_ID}" in "\n".join(path.read_text(encoding="utf-8") for path in second.rglob("*.md"))
    assert "manual-ESP32_S3/" in (second / "github_pages.yaml").read_text(encoding="utf-8")
    with pytest.raises(ToolError, match="already exists"):
        project.manual(projects, "BD-ESP32_S3")


def test_manual_ignores_the_example_board(manual_projects):
    projects, folder = manual_projects
    project.manual(projects, "BD-ESP32_S3")
    primary = folder / "manual/docs/index.md"
    original = primary.read_text(encoding="utf-8")
    assert "| Board ID | `BD-ESP32_S3` | `BD-ESP32` (example) |" in original
    project.manual(projects, "BD-ESP32")
    assert primary.read_text(encoding="utf-8") == original
    assert "| Board ID | `BD-ESP32` |" in (folder / "manual-ESP32/docs/index.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("name, labels", [
    ("vscode_target", {"Manual: Preview", "Manual: Build"}),
    ("vscode_server", {"Target Project: Preview Manual"}),
])
def test_manual_tasks_are_valid(name, labels):
    path = Path(__file__).resolve().parents[2] / "scripts" / name / "tasks.json"
    text = path.read_text(encoding="utf-8")
    if name == "vscode_server":
        text = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))
    config = json.loads(text)
    assert config["version"] == "2.0.0"
    assert labels <= {task["label"] for task in config["tasks"]}


@pytest.mark.parametrize("board_id, reason", [("BD-NoProject", "ci_ids in target_boards.toml"), ("BD-Unknown", "Unknown board"), ("", "Name the BOARD_ID")])
def test_manual_needs_a_board_with_a_project(manual_projects, monkeypatch, board_id, reason):
    projects, folder = manual_projects
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: False))
    with pytest.raises(ToolError, match=reason):
        project.manual(projects, board_id)
    assert not list(folder.glob("manual*"))


def test_manual_is_refused_while_a_job_runs(manual_projects, monkeypatch, capsys):
    _, folder = manual_projects
    monkeypatch.setattr(project, "in_use", lambda: ["project/hello: claude for 'build'"])
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli project", "manual", "BD-ESP32"])
    assert project.main() == 2 and "claude" in capsys.readouterr().err
    assert not (folder / "manual").exists()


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
