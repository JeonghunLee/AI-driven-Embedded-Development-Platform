"""CI_ID and CD_ID: CI keeps a passed build, and CD brings exactly this build onto the board."""

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import config
from pipeline_runner import build_environment, docker_build, issues
from pipeline_runner.builds import Builds
from sub_mcp.build.build_state import source_name
from sub_mcp.debug.esp32 import name_of_firmware
from test_pipeline import FIRMWARE, needs_board

IDS = """
[CI-APP-001]
description = "An app"
steps = ["build sh -c 'cat source > app'", "size --max bytes=5 sh -c 'echo bytes $(wc -c < app)'"]
keep = ["app"]

[CD-APP-001]
description = "The app onto the board"
build = "CI-APP-001"
board = "sim-1"
steps = ["copy cp app ../../../../board"]
"""


@pytest.fixture
def server(tmp_path, connect, monkeypatch):
    """A server with a project in Git. Return a function that runs lnxdev-cli run."""
    settings = tmp_path / "target_boards.toml"
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    settings.write_text(
        f'pipelines_dir = "{tmp_path}/pipelines"\nresult_dir = "{tmp_path}/result"\n{settings.read_text()}'
        f'\n[folders]\nproject = "{tmp_path}/project"\nmcp = "{tmp_path}"\n'
    )
    (tmp_path / "pipelines" / "job").mkdir(parents=True)
    (tmp_path / "pipelines" / "pipeline_runner.toml").write_text('directory = "{project}"\n')
    (tmp_path / "pipelines" / "ci_cd_ids.toml").write_text(IDS)
    (tmp_path / "project").mkdir()
    (tmp_path / "project" / ".gitignore").write_text("app\n*.o\n*.elf\n")
    commit(tmp_path, "one")

    def _run(name, code=0, *arguments):
        command = [sys.executable, "-m", "pipeline_runner.pipeline_cli", "run", name, "--json", *arguments]
        process = subprocess.run(command, capture_output=True, text=True, timeout=110)
        assert process.returncode == code, process.stdout + process.stderr
        return json.loads(process.stdout)["runs"] if process.stdout else process.stderr

    return _run


def commit(folder, text):
    git = ["git", "-C", str(folder / "project"), "-c", "user.name=a", "-c", "user.email=a@example.com"]
    subprocess.run([*git, "init", "-q"], check=True)
    (folder / "project" / "source").write_text(text)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", text], check=True)
    return source_name(folder / "project")


def write_job(folder, script, settings='device = "sim-1"'):
    (folder / "pipelines" / "job" / "job.toml").write_text(settings)
    (folder / "pipelines" / "job" / "job.sh").write_text(script)


def steps(report):
    return [(f"{step['stage']}.{step['name']}", step["status"]) for step in report["steps"]]


def test_ci_keeps_builds_and_cd_goes_back(server, tmp_path):
    assert "has no passed build yet" in server("CD-APP-001", 2)
    first = source_name(tmp_path / "project")
    [report] = server("CI-APP-001")
    assert steps(report) == [("build.CI-APP-001.build", "passed"), ("build.CI-APP-001.size", "passed"), ("build.CI-APP-001.keep", "passed")]
    assert report["builds"] == {"CI-APP-001": first}
    second = commit(tmp_path, "two")
    server("CI-APP-001")
    builds = tmp_path / "result" / "sim-1" / "builds" / "CI-APP-001"
    assert sorted(path.name for path in builds.iterdir()) == sorted([".lock", ".replace", first, second])

    commit(tmp_path, "too long")
    [report] = server("CI-APP-001", 1)  # the check fails, so nothing is kept
    assert steps(report)[-1] == ("build.CI-APP-001.size", "failed") and report["builds"] == {}

    [report] = server("CD-APP-001")
    assert steps(report) == [("deploy.CD-APP-001.build", "passed"), ("deploy.CD-APP-001.copy", "passed")]
    assert (tmp_path / "result" / "board").read_text() == "two" and report["builds"] == {"CD-APP-001": f"CI-APP-001@{second}"}
    server(f"CD-APP-001@{first}")
    assert (tmp_path / "result" / "board").read_text() == "one"
    assert f"on the board: CI-APP-001@{first}" in max((tmp_path / "result").glob("sim-1/*-CD-APP-001*/report.md")).read_text()
    assert "no passed build of 0000000" in server("CD-APP-001@0000000", 2)
    assert "is not a build" in server("CD-APP-001@../../x", 2)


def test_a_stopped_run_does_not_build_next_to_another_one(server, tmp_path):
    builds, stop = Builds(tmp_path), threading.Event()
    with builds.building("CI-APP-001", stop) as first:
        stop.set()
        with builds.building("CI-APP-001", stop) as second:
            assert first and not second


def test_names_of_builds(server, tmp_path):
    project, name = tmp_path / "project", source_name(tmp_path / "project")
    assert len(name) == 7
    (project / "source").write_text("2")
    changed = source_name(project)
    assert changed.startswith(f"{name}+") and config.BUILD.fullmatch(changed)
    (project / "source").write_text("3")
    assert source_name(project) != changed
    assert source_name(tmp_path) is None
    ci, builds = config.find_ci("CI-APP-001"), Builds(tmp_path / "result")
    with pytest.raises(ToolError, match="should keep app"):
        builds.keep(ci, None, "job")
    (project / "app").write_text("x")
    folder = builds.keep(ci, None, "job")  # without Git
    assert config.BUILD.fullmatch(folder.name) and folder == builds.keep(ci, None, "job") == builds.find("CI-APP-001")


@needs_board
def test_pipeline_with_all_ids(server, tmp_path):
    """The board runs the kept build, also when tests are repeated, and GDB has its symbols."""
    for name in ("Makefile", "hello.s"):
        shutil.copy(FIRMWARE / name, tmp_path / "project")
    name = commit(tmp_path, "firmware")
    (tmp_path / "pipelines" / "ci_cd_ids.toml").write_text(
        '[CI-HELLO-001]\nsteps = ["build make"]\nfirmware = "hello.elf"\n'
        '[CD-HELLO-001]\nbuild = "CI-HELLO-001"\nboard = "sim-1"\nsteps = ["boot --expect tick"]\n'
    )
    write_job(tmp_path, 'step build --ci CI-HELLO-001\nstep flash --cd CD-HELLO-001\nrm -f hello.elf\nstep print --gdb "break print" --gdb continue --gdb bt --expect print\n')
    first, second = server("job", 0, "--repeat", "2", "--continuous")
    assert steps(first) == [
        ("build.CI-HELLO-001.build", "passed"), ("build.CI-HELLO-001.keep", "passed"),
        ("deploy.CD-HELLO-001.flash", "passed"), ("deploy.CD-HELLO-001.boot", "passed"), ("test.print", "passed"),
    ]  # fmt: skip
    assert first["builds"] == second["builds"] == {"CI-HELLO-001": name, "CD-HELLO-001": f"CI-HELLO-001@{name}"}


def test_steps_with_ids(server, tmp_path):
    write_job(tmp_path, "step build --ci CI-APP-001\nstep flash --cd CD-APP-001\n", "")
    [report] = server("job")  # without device: the board of its CD_ID
    assert steps(report)[-1] == ("deploy.CD-APP-001.copy", "passed")
    write_job(tmp_path, "step build --ci CI-APP-001\nstep flash --cd CD-APP-001\n", 'device = "NoBoard"')
    [report] = server("job", 1)
    assert "is for sim-1" in str(report["steps"][-1])
    write_job(tmp_path, "step build --ci CI-NONE-001\nstep two true\n", "")
    assert "Unknown CI_ID" in str(server("job", 1))
    write_job(tmp_path, 'step one true\nstep tests --test "CT-X;-1"\n', "")
    assert "is not a CT_ID or DV_ID" in str(server("job", 1))
    write_job(tmp_path, "step one true\nstep tests --test CT-X-001 --mode hil\n", "")
    assert "always uses --mode hil" in str(server("job", 1, "--fixture-mode", "mock"))
    folder = tmp_path / "pytest" / "test_cases"
    folder.mkdir(parents=True)
    (folder.parent / "conftest.py").write_text("def pytest_addoption(parser):\n    parser.addoption('--test-id')\n    parser.addoption('--fixture-mode')\n")
    (folder / "test_x.py").write_text("def test_x(request):\n    assert request.config.getoption('--test-id') == 'CT-X-001,CT-Y-*'\n")
    write_job(tmp_path, 'step one true\nstep tests --test "CT-X-001, CT-Y-*"\n', "")
    [report] = server("job")
    assert steps(report)[-1] == ("test.tests", "passed")


@pytest.mark.parametrize(
    "text, reason",
    [
        ('[CI-A-1]\nsteps = ["a true"]\nkeep = ["a"]', "must have a name such as"),
        ('[CI-A-001]\nsteps = ["a true"]', "firmware or keep"),
        ('[CI-A-001]\nsteps = ["a true"]\nkeep = ["../a"]', "inside the directory"),
        ('[CI-A-001]\nsteps = ["a true"]\nkeep = ["."]\nbuild_folder = "out"', "inside the directory"),
        ('[CI-A-001]\nsteps = ["a --expect b"]\nkeep = ["a"]', "CI has no board"),
        ('[CI-A-001]\nsteps = ["a true", "a true"]\nkeep = ["a"]', "different names"),
        ('[CD-A-001]\nbuild = "CI-A-001"\nboard = "sim-1"', "is a CI_ID of this file"),
        ("[CD-A-001]\ncolour = 1", "Unknown setting"),
        ('[CI-A-001]\nsteps = ["keep true"]\nkeep = ["a"]', "cannot have a step keep"),
        ('[CI-A-001]\nsteps = ["a true"]\nkeep = ["a"]\nenvironment = { colour = "x" }', "Unknown setting"),
        ('[CI-A-001]\nsteps = ["a true"]\nkeep = ["a"]\nenvironment = { programs = { "../make" = "" } }', "programs in environment"),
        ('[CI-A-001]\nsteps = ["a true"]\nkeep = ["a"]\nenvironment = { variables = { PATH = "x" } }', "use tools"),
        ('[CI-A-001]\nsteps = ["a true"]\nkeep = ["a"]\nenvironment = { variables = { API_TOKEN = "x" } }', "looks like a secret"),
        ('[CI-A-001]\nsteps = ["a true"]\nkeep = ["a"]\nenvironment = { tools = ["/none"] }', "there is no folder /none"),
        ('[CD-A-001]\nbuild = "CI-A-001"\nboard = "b"\nflash = { method = "usb" }', "must be openocd, esptool, qemu, copy"),
        ('[CD-A-001]\nbuild = "CI-A-001"\nboard = "b"\nflash = { method = "qemu", speed_khz = 9 }', 'need method = "openocd"'),
        ('[CD-A-001]\nbuild = "CI-A-001"\nboard = "b"\nflash = { method = "openocd", speed_khz = true }', "whole number"),
    ],
)
def test_wrong_definitions(server, tmp_path, text, reason):
    (tmp_path / "pipelines" / "ci_cd_ids.toml").write_text(text)
    [found] = config.load_ids()[2].values()
    assert reason in found


def test_the_board_names_its_cd_ids(server, tmp_path, monkeypatch):
    """cd_ids of a board says which one a CD_ID is for. A second name for it, or none, is an error and never a guess."""
    settings, ids = tmp_path / "target_boards.toml", tmp_path / "pipelines" / "ci_cd_ids.toml"
    text = settings.read_text()

    def load(cd_board, *boards):
        ids.write_text(IDS.replace('board = "sim-1"\n', cd_board))
        settings.write_text(text + "".join(f'\n[target.{name}]\ntarget = "qemu-esp32"\ncd_ids = ["CD-APP-001"]\n' for name in boards))
        _, cds, wrong = config.load_ids()
        return cds["CD-APP-001"].board if "CD-APP-001" in cds else wrong["CD-APP-001"]

    assert load("", "BD-Sim_X") == "BD-Sim_X" and load('board = "sim-1"\n') == "sim-1"
    assert "has no board" in load("") and "belongs to one board" in load("", "BD-Sim_X", "BD-Sim_Y")
    assert "but ci_cd_ids.toml has sim-1" in load('board = "sim-1"\n', "BD-Sim_X")


def test_environment_of_a_ci_id(server, tmp_path):
    """A wrong compiler stops the build before it begins, and a kept build knows what it was built with."""
    tools = tmp_path / "own"
    tools.mkdir()
    (tools / "my-cc").write_text("#!/bin/sh\necho; echo my-cc 1.20 $MODE\n")
    (tools / "my-cc").chmod(0o755)
    ids = tmp_path / "pipelines" / "ci_cd_ids.toml"

    def write(version, more=""):
        ids.write_text(
            '[CI-APP-001]\nsteps = ["build sh -c \'my-cc > app\'"]\nkeep = ["app"]\n[CI-APP-001.environment]\ntoolchain = "Mine"\n'
            f'tools = ["{{mcp}}/own"]\nvariables = {{ MODE = "small" }}\nprograms = {{ my-cc = "{version}"{more} }}\n'
        )

    write("1.20")
    [report] = server("CI-APP-001")
    assert steps(report)[0] == ("build.CI-APP-001.environment", "passed")
    folder = Builds(tmp_path / "result").find("CI-APP-001")
    assert (folder / "app").read_text().strip() == "my-cc 1.20 small"
    assert json.loads((folder / "build.json").read_text())["environment"] == {
        "toolchain": "Mine", "programs": {"my-cc": "my-cc 1.20 small"}, "variables": {"MODE": "small"},
    }  # fmt: skip
    for version, more, reason in (("1.2", "", "not 1.2"), ("20", "", "not 20")):
        write(version, more)
        [report] = server("CI-APP-001", 1)
        assert steps(report) == [("build.CI-APP-001.environment", "failed")] and reason in report["steps"][0]["failure"], report
    write("", ', none = ""')
    assert "error: CI-APP-001 cannot start. Reason: CI-APP-001: none not installed." in server("CI-APP-001", 2)  # known before anything runs


DOCKER = """#!/bin/sh
echo "$@" >> "$0.log"
case "$1" in
    info) echo '[name=seccomp name=rootless]' ;;
    image) cat "$0.label" 2>/dev/null ;;
    pull) exit 1 ;;
    build) echo "$3" | cut -d= -f2 > "$0.label" ;;
    run)
        while [ "$1" != "me/app:1.0" ]; do [ "$1" = --workdir ] && cd "$2"; [ "$1" = --env ] && export "$2"; shift; done
        shift; echo "image 3.0 starts" >&2; exec "$@" ;;
esac
"""


def test_a_ci_id_builds_in_docker(server, tmp_path, monkeypatch):
    """The image is made once for each Dockerfile, sees only the project, and is kept with the build."""
    programs = tmp_path / "programs"
    programs.mkdir()
    (programs / "docker").write_text(DOCKER)
    (programs / "docker").chmod(0o755)
    monkeypatch.setenv("PATH", f"{programs}:{os.environ['PATH']}")
    project = tmp_path / "target_projects" / "app"
    (project / "src").mkdir(parents=True)
    text = (tmp_path / "target_boards.toml").read_text()
    (tmp_path / "target_boards.toml").write_text(text.replace("[folders]\n", f'[folders]\ntarget_projects = "{tmp_path}/target_projects"\n', 1))
    (tmp_path / "pipelines" / "ci_cd_ids.toml").write_text(
        f'[CI-APP-001]\ndirectory = "{project}/src"\nsteps = ["build sh -c \'echo $MODE > app\'"]\nkeep = ["app"]\n'
        '[CI-APP-001.environment]\nvariables = { MODE = "small" }\nprograms = { bash = "" }\n'
    )
    server("CI-APP-001")  # without a Dockerfile, the server builds it itself
    assert not (programs / "docker.log").exists()
    folder = tmp_path / "target_dockers"
    folder.mkdir()
    (folder / "Dockerfile.target.arm.1.0").write_text("# projects: other\nFROM scratch\n")
    server("CI-APP-001")  # it is for another project
    assert not (programs / "docker.log").exists()
    (folder / "Dockerfile.app").write_text("# image: me/app:1.0\n# projects: app\nFROM scratch\n")
    server("CI-APP-001")  # a file without a version is not used
    assert not (programs / "docker.log").exists()
    (folder / "Dockerfile.app").unlink()
    (folder / "Dockerfile.target.app.1.0").write_text("# image: me/app:1.1\n# projects: app\nFROM scratch\n")
    [report] = server("CI-APP-001", 1)
    assert "with the version of its name: # image: <account>/<name>-build:1.0" in report["steps"][0]["failure"]
    (folder / "Dockerfile.target.app.1.0").unlink()
    (folder / "Dockerfile.target.arm.1.0").write_text("# image: me/app:1.0\n# projects: other, app\nFROM scratch\n")
    for _ in range(2):
        server("CI-APP-001")
    kept = Builds(tmp_path / "result").find("CI-APP-001")
    assert (kept / "app").read_text() == "small\n" and json.loads((kept / "build.json").read_text())["environment"]["image"] == "me/app:1.0"
    assert "bash" in json.loads((kept / "build.json").read_text())["environment"]["programs"]["bash"]  # not what the image says
    log = (programs / "docker.log").read_text()
    assert log.count("\nbuild ") == 1 and f"--volume {project}:{project} --workdir {project}/src" in log and "--user" not in log
    (folder / "Dockerfile.target.arm.1.0").write_text("# image: me/app:1.0\n# projects: app\nFROM scratch\n")
    server("CI-APP-001")
    assert (programs / "docker.log").read_text().count("\nbuild ") == 1  # the projects are not in the image
    (folder / "Dockerfile.target.arm.1.0").write_text("# image: me/app:1.0\n# projects: app\nFROM scratch\n# changed\n")
    server("CI-APP-001")
    assert (programs / "docker.log").read_text().count("\nbuild ") == 2
    (folder / "Dockerfile.target.esp32.1.0").write_text("# image: me/app:1.0\n# projects: app\nFROM scratch\n")
    assert "app is in Dockerfile.target.arm.1.0 and Dockerfile.target.esp32.1.0" in str(config.load_ids()[2])
    (folder / "Dockerfile.target.esp32.1.0").write_bytes(b"\xff")
    assert "Dockerfile.target.esp32.1.0 cannot be read" in str(config.load_ids()[2])  # only the IDs of projects are refused
    (folder / "Dockerfile.target.esp32.1.0").unlink()
    (programs / "docker").write_text("#!/bin/sh\nexit 1\n")  # installed, but stopped
    (project / "src" / "app").unlink()
    server("CI-APP-001")
    built_with = json.loads((Builds(tmp_path / "result").find("CI-APP-001") / "build.json").read_text())["environment"]
    assert "Docker does not run" in built_with["note"] and "image" not in built_with and built_with["programs"]["bash"]
    ids = tmp_path / "pipelines" / "ci_cd_ids.toml"
    ids.write_text(ids.read_text().replace('bash = ""', 'none = ""'))
    error = server("CI-APP-001", 2)
    assert "none not installed" in error and "lnxdev-cli install docker" in error


def test_only_one_image_is_made_at_a_time(tmp_path, monkeypatch):
    """The next one waits. A stopped one does not wait any longer."""
    order, stop = [], threading.Event()

    def second():
        with docker_build.turn(tmp_path / "Dockerfile.target.b.1.0"):
            order.append("second")

    with docker_build.turn(tmp_path / "Dockerfile.target.a.1.0"):
        thread = threading.Thread(target=second)
        thread.start()
        thread.join(0.5)
        assert not order
        stop.set()
        with docker_build.turn(tmp_path / "Dockerfile.target.c.1.0", stop) as alone:
            assert not alone
            order.append("stopped")
        (tmp_path / "Dockerfile.target.d.1.0").write_text("# image: me/app:1.0\n")
        monkeypatch.setattr(docker_build, "_docker", lambda *_, **options: subprocess.CompletedProcess(_, 0, ""))
        with pytest.raises(ToolError, match="Stopped while"):
            docker_build.prepare(tmp_path / "Dockerfile.target.d.1.0", stop)
    thread.join(5)
    assert order == ["stopped", "second"]


def test_builds_in_containers_have_places(tmp_path):
    stop, file = threading.Event(), tmp_path / "Dockerfile.target.a.1.0"
    with docker_build.turn(file, places=2) as first, docker_build.turn(file, places=2) as second:
        assert first and second
        with docker_build.turn(file, stop, stop.set, 2) as third:  # it stops as soon as it has to wait
            assert not third
    with docker_build.turn(file, places=2) as again:
        assert again


def test_a_stop_ends_a_long_download(tmp_path, monkeypatch):
    """Else the project and the board stay reserved until Docker is ready."""
    (tmp_path / "docker").write_text("#!/bin/sh\n[ $1 = pull ] && exec sleep 30\n[ $1 = version ]\n")
    (tmp_path / "docker").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    (tmp_path / "Dockerfile.target.a.1.0").write_text("# image: me/app:1.0\n")
    stop, begin = threading.Event(), time.monotonic()
    threading.Timer(0.5, stop.set).start()
    with pytest.raises(ToolError, match="Stopped during docker pull"):
        docker_build.prepare(tmp_path / "Dockerfile.target.a.1.0", stop)
    assert time.monotonic() - begin < 10


def test_a_container_sees_the_whole_project(tmp_path, monkeypatch):
    """Also with another name for target_projects, and nothing of the other projects."""
    monkeypatch.setattr(docker_build, "_rootless", lambda: True)
    settings = tmp_path / "target_boards.toml"
    settings.write_text(f'[folders]\ntarget_projects = "{tmp_path}/projects"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))  # never the settings of this computer: there may be none
    dockerfile = tmp_path / "target_dockers" / "Dockerfile.target.a.1.0"
    dockerfile.parent.mkdir()
    dockerfile.write_text("# image: me/app:1.0\n")
    for directory in ("projects/app/src", "projects/app"):
        command, _ = docker_build.command(dockerfile, tmp_path / directory, {}, ["make"])
        assert command[command.index("--volume") + 1] == f"{tmp_path}/projects/app:{tmp_path}/projects/app"


def test_the_docker_log_names_each_container(tmp_path, monkeypatch):
    """Image, command, result, and time of each one. Without Docker it stays silent, because the result of the step is more important."""
    (tmp_path / "docker").write_text('#!/bin/sh\n[ "$1" = image ] && echo sha256:0123456789abcdef && exit\n[ "$1" = run ] && echo "--- version ---" && echo "GNU Make 4.3"\nexit 0\n')
    (tmp_path / "target_boards.toml").write_text(f'lock_dir = "{tmp_path}"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))  # never the settings of this computer: there may be none
    (tmp_path / "docker").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    monkeypatch.setattr(docker_build, "_rootless", lambda: True)
    monkeypatch.setattr(docker_build, "prepare", lambda dockerfile, stop: "me/app:1.0")
    dockerfile, log = tmp_path / "Dockerfile.target.a.1.0", tmp_path / "run-001-log-docker.log"
    dockerfile.write_text("# image: me/app:1.0\n")
    ci = SimpleNamespace(directory=tmp_path, environment=SimpleNamespace(docker=dockerfile, programs={"make": "4.3"}, variables={}, note=""))
    assert build_environment.check(ci, {"PATH": os.environ["PATH"]}, None, "run", log) == ("", {"make": "GNU Make 4.3"})
    docker_build.record(log, dockerfile, "lnxdev-1", ["make", "all targets"], datetime.now().astimezone(), "failed")
    first, second = log.read_text().splitlines()
    assert "me/app:1.0 (0123456789ab)  make --version  passed" in first and "lnxdev-1  " in second and "make 'all targets'  failed" in second
    docker_build.record(tmp_path / "nowhere" / "x.log", dockerfile, "lnxdev-1", ["make"], datetime.now().astimezone(), "passed")


def test_flash_settings_must_fit_the_board(server, tmp_path):
    server("CI-APP-001")
    ids = tmp_path / "pipelines" / "ci_cd_ids.toml"
    for flash, reason in (
        ('method = "openocd"', "writes with openocd, but sim-1 has qemu"),
        ('method = "qemu"\nchip = "esp32"', "is for the chip esp32, but sim-1 is qemu-mps2-an385"),
        ('method = "openocd"\nconfig = "a.cfg"', "writes with openocd"),
    ):
        ids.write_text(f"{IDS}\n[CD-APP-001.flash]\n{flash}\n")
        assert reason in server("CD-APP-001", 2)
    assert not (tmp_path / "result" / "board").exists()
    ids.write_text(f'{IDS}\n[CD-APP-001.flash]\nmethod = "qemu"\n')
    server("CD-APP-001")


def test_build_for_another_chip_is_refused(tmp_path):
    firmware = tmp_path / "a.elf"
    assert name_of_firmware(firmware, "esp32") == ""  # not of ESP-IDF
    (tmp_path / "flasher_args.json").write_text(json.dumps({
        "extra_esptool_args": {"chip": "esp32"}, "flash_settings": {"flash_size": "4MB", "flash_mode": "dio", "flash_freq": "40m"},
        "flash_files": {"0x10000": "app.bin", "0x1000": "boot.bin"},
    }))  # fmt: skip
    assert name_of_firmware(firmware, "esp32").splitlines()[1:] == ["Flash: 4MB, mode dio, 40m", "Address 0x1000: boot.bin", "Address 0x10000: app.bin"]
    with pytest.raises(ToolError, match="for the chip esp32, not for esp32s3"):
        name_of_firmware(firmware, "esp32s3")


def test_ids_of_this_repository_are_right(monkeypatch, tmp_path):
    settings = tmp_path / "target_boards.toml"
    settings.write_text(f'pipelines_dir = "{FIRMWARE.parents[1]}/mcp/pipeline_runner"\n[folders]\nworkspace = "{tmp_path}"\nproject = "{tmp_path}"\nmcp = "{tmp_path}"\nprograms = "{tmp_path}"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    ci_ids, cd_ids, bad = config.load_ids()
    assert not bad and "CI-ESP32-001" in ci_ids and cd_ids["CD-ESP32-001"].board == "BD-ESP32"


def test_issue_selects_an_id(server, tmp_path):
    allowed = config.IssuesConfig("a/b", ["CI-APP-001", "CD-APP-001", "job"], 1, 10, "", False, False)
    assert issues.select_pipeline(allowed, {"CI_ID:CI-APP-001"}).kind == "CI"
    with pytest.raises(ToolError, match="no passed build"):
        issues.select_pipeline(allowed, {"CD_ID:CD-APP-001"})
    both = issues.select_pipeline(allowed, {"CI_ID:CI-APP-001", "CD_ID:CD-APP-001"})  # needs no build from before
    reports, results = issues.repeat_pipeline(allowed, both, 1, 7)
    assert reports[0].passed and [f"{step.stage}.{step.name}" for step in reports[0].steps][-1].startswith("deploy.CD-APP-001"), reports[0]
    assert (tmp_path / "result" / "board").exists() and results.path.name.endswith("CI-APP-001-CD-APP-001")
    name = source_name(tmp_path / "project")
    assert f"CD-APP-001@{name}" in issues.select_pipeline(allowed, {"CD_ID:CD-APP-001", f"commit:{name}"}).script
    for labels, reason in (
        ({"CD_ID:CD-APP-001", "commit:1234567"}, "no passed build of"),
        ({"CD_ID:CD-APP-001", "commit:x; rm"}, "is not a build"),
        ({"CI_ID:CI-APP-001", "commit:1234567"}, "only for a CD_ID"),
        ({"CI_ID:CI-APP-001", "CD_ID:CD-APP-001", "commit:1234567"}, "without a CI_ID"),
        ({"CI_ID:CI-APP-001", "CI_ID:CI-APP-002"}, "needs one label"),
        ({"CI_ID:CI-APP-002", "CD_ID:CD-APP-001"}, "not enabled"),
        ({"CI_ID:CI-APP-001", "CT_ID:CT-UART-001"}, "either a CI_ID"),
        ({"CI_ID:CI-APP-002"}, "not enabled"),
        ({"CI_ID:CD-APP-001"}, "not enabled"),
        ({"commit:1234567"}, "needs one label"),
    ):
        with pytest.raises(ToolError, match=reason):
            issues.select_pipeline(allowed, labels)
    text = (tmp_path / "target_boards.toml").read_text().replace("[devices.board-b]", '[devices.board-b]\nserial = "/dev/none"')
    (tmp_path / "target_boards.toml").write_text(text)
    (tmp_path / "pipelines" / "ci_cd_ids.toml").write_text(IDS.replace("sim-1", "board-b"))
    with pytest.raises(ToolError, match="Real boards are not enabled"):
        issues.select_pipeline(allowed, {"CD_ID:CD-APP-001"})


def test_issue_with_ci_and_cd(server, tmp_path):
    ids = tmp_path / "pipelines" / "ci_cd_ids.toml"
    ids.write_text(IDS + '\n[CI-APP-002]\ndescription = "Another app"\nsteps = ["build false"]\nkeep = ["app"]\n')
    allowed = config.IssuesConfig("a/b", ["CI-APP-001", "CI-APP-002", "CD-APP-001"], 1, 10, "", False, False)
    with pytest.raises(ToolError, match="uses the build of CI-APP-001, not of CI-APP-002"):
        issues.select_pipeline(allowed, {"CI_ID:CI-APP-002", "CD_ID:CD-APP-001"})
    ids.write_text(IDS.replace("bytes=5", "bytes=0"))  # the build is too large
    reports, _ = issues.repeat_pipeline(allowed, issues.select_pipeline(allowed, {"CI_ID:CI-APP-001", "CD_ID:CD-APP-001"}), 1, 7)
    assert not reports[0].passed and not (tmp_path / "result" / "board").exists()  # the board stays as it is


def test_a_patch_record_is_no_source(tmp_path):
    (tmp_path / "project").mkdir()
    first = commit(tmp_path, "one")
    folder = tmp_path / "project" / "patches"
    folder.mkdir()
    (folder / "PT-UART-001.md").write_text("x")
    (folder / "PT-UART-001.diff").write_text("x")
    (folder / "PATCHES.md").write_text("x")
    assert source_name(tmp_path / "project") == first
    (folder / "0001-from-somebody.patch").write_text("x")
    assert source_name(tmp_path / "project") != first
