"""scripts/install_server.py through a fake ssh: it installs into an empty home directory, and again as an update."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
CONTENT = ("pyproject.toml", "LICENSE", "requirements-pcb.txt", "mcp", "target_projects", "target_tools", "target_dockers", "target_reference", "scripts")


@pytest.fixture
def install(tmp_path):
    """Return a function that installs, and the home directory of the server."""
    repository, home, programs = (tmp_path / name for name in ("repository", "home", "programs"))
    for folder in (repository, home, programs):
        folder.mkdir()
    for name in CONTENT:
        if (ROOT / name).is_dir():
            shutil.copytree(ROOT / name, repository / name, ignore=shutil.ignore_patterns("*.elf", "*.o", "__pycache__", "*.egg-info"))
        else:
            shutil.copy(ROOT / name, repository)
    git = ["git", "-C", str(repository), "-c", "user.name=test", "-c", "user.email=test@example.com"]
    for command in (["init", "-q"], ["add", "."], ["commit", "-qm", "test"]):
        subprocess.run([*git, *command], check=True)
    # Like ssh, it passes one line to the shell of the server.
    (programs / "ssh").write_text(f'#!/bin/sh\n[ "$1" != -t ] || shift\n[ "$1" = me@server ] || exit 9\nshift\nHOME={home} exec sh -c "$*"\n')
    (programs / "ssh").chmod(0o755)
    cache = subprocess.run([sys.executable, "-m", "pip", "cache", "dir"], capture_output=True, text=True).stdout.strip()
    environment = {key: value for key, value in os.environ.items() if key != "LNXDEV_MCP_CONFIG"}
    environment |= {"PATH": f"{programs}:{os.environ['PATH']}", "PIP_CACHE_DIR": cache or str(tmp_path / "cache")}

    def run(*arguments, stdin=subprocess.DEVNULL):
        command = [sys.executable, str(repository / "scripts" / "install_server.py"), *arguments]
        return subprocess.run(command, env=environment, stdin=stdin, capture_output=True, text=True, timeout=180)

    return run, home


def pipelines_of(home):
    command = [home / ".local/bin/lnxdev-cli", "list"]
    return subprocess.run(command, env={**os.environ, "HOME": str(home)}, capture_output=True, text=True, check=True).stdout


def test_the_old_name_of_a_project(install):
    """Until v0.28.0, the project esp32-test-firmware was called esp32, unlike its repository."""
    run, home = install
    projects, patch = home / "workspace/target_projects", home / "workspace/result/BD-X/patches/PT-UART-001/patch.json"
    for path, text in ((projects / "esp32/main/own.c", "own"), (projects / "esp32/build-sim/CMakeCache.txt", "old path"), (projects / "patch/esp32/PT-UART-001.md", "page"),
                       (projects / "patch/PATCHES.md", "| esp32 | [PT-UART-001](esp32/PT-UART-001.md) |\n"), (home / "workspace/target_tools/esp32.toml", "own"), (patch, '{\n  "patch_id": "PT-UART-001",\n  "project": "esp32"\n}\n')):  # fmt: skip
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    token = home / ".config/lnxdev-mcp/github-token"
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text("secret")
    token.chmod(0o600)
    done = run("me@server", "--no-service")
    assert not token.exists() and token.with_name("github-token-host").read_text() == "secret" and token.with_name("github-token-host").stat().st_mode & 0o777 == 0o600
    assert "secret" not in done.stdout and done.returncode == 0 and "is now target_projects/esp32-test-firmware" in done.stdout, done.stdout + done.stderr
    new = projects / "esp32-test-firmware"
    assert (new / "main/own.c").read_text() == "own" and not (new / "build-sim").exists() and not (projects / "esp32").exists()
    assert (projects / "patch/esp32-test-firmware/PT-UART-001.md").is_file() and (home / "workspace/target_tools/esp32-test-firmware.toml").read_text() == "own"
    assert (projects / "patch/PATCHES.md").read_text() == "| esp32-test-firmware | [PT-UART-001](esp32-test-firmware/PT-UART-001.md) |\n"
    assert '"project": "esp32-test-firmware"' in patch.read_text()


def test_install_and_update(install):
    run, home = install
    first = run("me@server", "--no-service")
    assert first.returncode == 0, first.stdout + first.stderr
    workspace = home / "workspace"
    assert {path.name for path in workspace.iterdir()} == {"target_projects", "target_tools", "target_dockers", "target_reference", "mcp", "result", ".vscode"}
    assert {path.name for path in (workspace / "mcp").iterdir()} == {
        "SKILL.md", "configs", "pipeline_runner", "tools", "pytest", "main_mcp", "sub_mcp"
    }
    assert not [path for path in (workspace / "mcp").rglob("*.py") if "pytest" not in path.parts] and (workspace / "target_projects" / "hello" / "hello.s").exists()
    assert {path.name for path in (workspace / "target_tools").iterdir()} == {"SKILL.md", "hello.toml", "esp32-test-firmware.toml"}
    assert (workspace / "target_projects/esp32-test-firmware/main/main.c").is_file() and (workspace / "target_projects/esp32-test-firmware/.gitignore").is_file()
    assert {path.name for path in (workspace / "mcp" / "configs").iterdir()} == {
        "SKILL.md", "supported_list.txt", "target_boards.toml", "BD-ESP32.cfg", "BD-ESP32_S3.cfg", "server.toml", "examples",
        *(f"test_equipments.{name}.toml" for name in ("cp210x", "digilent", "ft2232", "ft232h", "ft4232", "mock", "multimeter", "power_supply", "saleae", "wifi_sniffer")),
    }
    assert all((workspace / name / "SKILL.md").is_file() for name in ("mcp", "mcp/pipeline_runner", "mcp/pytest", "target_projects", "target_dockers", "target_reference"))
    assert (workspace / "mcp/configs/examples/BD-ESP32/target_boards.toml").is_file() and (workspace / "mcp/pipeline_runner/PL-NoBoard-CI-CT-MULTI-Check-001/src/ring.c").is_file()

    def pipelines():
        return pipelines_of(home)

    assert f"PL-Sim_1-CI-CD-CT-MULTI-Hello-001: MOCK BD-Sim_1, in {workspace}/target_projects/hello" in pipelines()
    tests = subprocess.run([home / ".local/bin/lnxdev-cli", "list"], env={**os.environ, "HOME": str(home)}, capture_output=True, text=True)
    assert "CT-UART-001" in tests.stdout and "smoke" in tests.stdout, tests.stderr
    assert "step boot" in pipelines()
    setup = home / ".local/share/lnxdev-mcp/setup"
    manual_files = {
        "scripts/target_manual/.gitignore",
        "scripts/target_manual/README.md",
        "scripts/target_manual/docs/host-target-connection.md",
        "scripts/target_manual/docs/index.md",
        "scripts/target_manual/docs/source-structure.md",
        "scripts/target_manual/docs/summary.md",
        "scripts/target_manual/docs/target-environment.md",
        "scripts/target_manual/docs/target-framework.md",
        "scripts/target_manual/docs/target-information.md",
        "scripts/target_manual/docs/test-configuration.md",
        "scripts/target_manual/docs/test-execution.md",
        "scripts/target_manual/docs/test-reports.md",
        "scripts/target_manual/github_pages.yaml",
        "scripts/target_manual/mkdocs.yml",
        "scripts/target_manual/requirements.txt",
        "scripts/vscode_target/tasks.json",
    }
    assert {path.relative_to(setup).as_posix() for path in setup.rglob("*") if path.is_file()} == {
        "requirements-pcb.txt", "scripts/setup_esp_idf.sh", "scripts/setup_docker.sh", "scripts/setup_host_tools.sh", "scripts/setup_pcb_tools.sh", "scripts/setup_wifi_sniffer.sh", "scripts/setup_linux_board.py", "scripts/setup_github_ssh.sh", "scripts/setup_github_token.sh", "mcp/pytest/test_tools/boards.py"
    } | manual_files
    for path in sorted(manual_files):
        assert (setup / path).read_bytes() == (ROOT / path).read_bytes(), path
    person = {key: value for key, value in os.environ.items() if key != "RUN_DIR"} | {"HOME": str(home)}  # not in a pipeline
    pytest_command = [home / ".local/bin/lnxdev-pytest", "-q", workspace / "mcp/pytest"]
    (workspace / "target_projects/hello/hello.elf").write_bytes(b"\x7fELF\x01" + bytes(13) + b"\x28\x00")
    subprocess.run(pytest_command, cwd=workspace / "target_projects" / "hello", check=True, env=person)

    (report,) = (workspace / "result").glob("*/*-[CD][TV]-*/report.json")  # of the tests above, which no pipeline has started
    assert json.loads(report.read_text())["fixture_mode"] == "mock"
    settings = json.loads(re.sub(r"(?m)^\s*//.*$", "", (workspace / ".vscode/settings.json").read_text()))
    assert (workspace / settings["python.testing.pytestArgs"][0]).is_dir()
    assert Path(settings["python.defaultInterpreterPath"].replace("${env:HOME}", str(home))).exists()

    assert {path.name for path in (workspace / ".vscode").iterdir()} == {"tasks.json", "settings.json", "launch.json", "extensions.json"}
    tasks = workspace / ".vscode/tasks.json"
    text = tasks.read_text()
    data = json.loads(re.sub(r"(?m)^\s*//.*$", "", text))  # VS Code allows comments, JSON does not
    assert not any(task["label"].startswith(("Server: ", "This: ")) for task in data["tasks"]) and len(data["tasks"]) > 8
    assert "${workspaceFolder}" not in text  # the repository is not on the server
    assert {entry["id"] for entry in data["inputs"]} == set(re.findall(r"\$\{input:(\w+)\}", json.dumps(data["tasks"])))
    (install_manual,) = (task for task in data["tasks"] if task["label"] == "Target Project: Install Manual")
    assert install_manual["type"] == "process"
    cli = install_manual["command"].replace("${userHome}", str(home))
    subprocess.run([cli, *install_manual["args"], "BD-Sim_1"], env=person, check=True, capture_output=True, text=True)
    manual_index = Path("manual/docs/index.md")
    index = workspace / "target_projects/hello" / manual_index
    generated = index.read_text(encoding="utf-8")
    assert "BD-Sim_1" in generated
    edited = generated + "\nMy board notes.\n"
    index.write_text(edited, encoding="utf-8")
    tasks.write_text("{}\n")

    # An update keeps what belongs to the server, and a project with another name gets no second folder.
    settings, hello = workspace / "mcp/configs/server.toml", workspace / "mcp/pipeline_runner/PL-Sim_1-CI-CD-CT-MULTI-Hello-001/PL-Sim_1-CI-CD-CT-MULTI-Hello-001.toml"
    settings.write_text(settings.read_text().replace("{target_projects}/hello", "{target_projects}/my-board"))
    hello.write_text("# mine\n" + hello.read_text())
    (workspace / "target_projects" / "hello").rename(workspace / "target_projects" / "my-board")
    (workspace / "mcp/tools/README.md").unlink()
    for name in ("configs/README.md", "configs/examples/README.md"):  # of an older version; the second one was changed on the server
        (home / ".local/share/lnxdev-mcp/files" / name).write_text("# old\n")
        (workspace / "mcp" / name).write_text("# old\n" if name == "configs/README.md" else "# mine\n")
    conftest = workspace / "mcp/pytest/conftest.py"
    newest = conftest.read_text()
    for path in (conftest, home / ".local/share/lnxdev-mcp/files/pytest/conftest.py"):
        path.write_text("# an older version that nobody has changed\n")
    token = home / ".config/lnxdev-mcp/github-token-host"
    token.write_text("secret\n")
    token.chmod(0o600)
    # Until v0.21.0 the reference boards were in mcp/tools. They move also when target_reference is already there.
    (workspace / "mcp/tools/boards/AM62A7").mkdir(parents=True)
    (workspace / "mcp/tools/linux-arm64").mkdir()
    second = run("me@server", "--no-service")
    assert second.returncode == 0, second.stdout + second.stderr
    assert (workspace / "target_reference/AM62A7").is_dir() and not (workspace / "mcp/tools/boards").exists()
    assert (workspace / "target_projects/linux-arm64").is_dir() and not (workspace / "mcp/tools/linux-arm64").exists()
    assert "pytest/conftest.py is updated" in second.stdout and conftest.read_text() == newest
    assert "PL-Sim_1-CI-CD-CT-MULTI-Hello-001/PL-Sim_1-CI-CD-CT-MULTI-Hello-001.toml is kept" in second.stdout and "tools/README.md is new" in second.stdout
    assert not (workspace / "mcp/configs/README.md").exists() and (workspace / "mcp/configs/examples/README.md").read_text() == "# mine\n"
    assert (workspace / "mcp/configs/BD-ESP32.cfg").is_file()
    assert "tasks.json.before-update" in second.stdout and tasks.with_name("tasks.json.before-update").read_text() == "{}\n"
    assert tasks.read_bytes() == (ROOT / "scripts/vscode_server/tasks.json").read_bytes()
    assert hello.read_text().startswith("# mine") and not (workspace / "target_projects" / "hello").exists()
    assert (workspace / "target_projects/my-board" / manual_index).read_text(encoding="utf-8") == edited
    assert f"in {workspace}/target_projects/my-board" in pipelines()
    assert token.read_text() == "secret\n" and token.stat().st_mode & 0o777 == 0o600 and "secret" not in second.stdout


def test_install_after_the_workspace_was_deleted(install):
    """Only the link to its settings is left, and the installation makes new ones.

    The first one is in a terminal: there, one task does all, and it asks which tools to install. Without one, for example for an AI agent, nothing waits for an answer.
    """
    run, home = install
    workspace = home / "workspace"
    keyboard, terminal = os.openpty()
    try:
        os.write(keyboard, b"0\n")
        first = run("me@server", "--no-service", stdin=terminal)
    finally:
        os.close(keyboard)
        os.close(terminal)
    assert first.returncode == 0, first.stdout + first.stderr
    assert "What shall be installed?" in first.stdout and "Nothing" in first.stdout.rpartition("What shall be installed?")[2]
    shutil.rmtree(workspace)
    again = run("me@server", "--no-service")
    assert again.returncode == 0 and "What shall be installed?" not in again.stdout, again.stdout + again.stderr
    assert f"PL-Sim_1-CI-CD-CT-MULTI-Hello-001: MOCK BD-Sim_1, in {workspace}/target_projects/hello" in pipelines_of(home)
    link = home / ".config/lnxdev-mcp/target_boards.toml"
    link.unlink()
    link.symlink_to(home / "elsewhere.toml")
    other = run("me@server", "--no-service")
    assert other.returncode != 0 and f"rm {link}" in other.stdout + other.stderr


def test_wrong_target(install):
    run, _ = install
    for arguments in ([], ["-oProxyCommand=x"], ["a", "--local"], ["a;b"]):
        assert run(*arguments).returncode == 2
    assert run("other").returncode == 9


@pytest.mark.parametrize(("name", "path"), [
    ("use-mcp", "mcp/SKILL.md"), ("make-configs", "mcp/configs/SKILL.md"), ("make-pipeline", "mcp/pipeline_runner/SKILL.md"), ("make-test", "mcp/pytest/SKILL.md"),
    ("make-project", "target_projects/SKILL.md"), ("make-toolchain", "target_tools/SKILL.md"), ("make-docker", "target_dockers/SKILL.md"), ("use-reference", "target_reference/SKILL.md"), ("write-docs", "docs/SKILL.md"),
])  # fmt: skip
def test_agents_find_the_skills(name, path):
    root = Path(__file__).parents[2]
    head = (root / path).read_text(encoding="utf-8").split("---\n")[1]
    assert f"name: {name}\n" in head and "description: " in head
    for folder in (".claude", ".agents"):
        text = (root / folder / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert text.split("---\n")[1] == head and f"`{path}`" in text
    assert f"| `{name}`: " in (root / "AGENTS.md").read_text(encoding="utf-8")
