"""The Docker MCP: what is here, who builds, and whether the settings fit to the state of Docker."""

import subprocess
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import check_settings, config, mcp_status
from main_mcp.main_mcp import Claim
from pipeline_runner import docker_build
from sub_mcp.docker import docker_cli, docker_mcp, docker_status

def test_the_folder_can_have_another_name(docker, tmp_path):
    """target_dockers of [folders]; without it, the folder beside target_projects."""
    assert docker_status.folder() == tmp_path / "target_dockers"
    (tmp_path / "target_dockers").rename(tmp_path / "images")
    settings = tmp_path / "target_boards.toml"
    settings.write_text(settings.read_text() + 'target_dockers = "{workspace}/images"\n')
    assert docker_status.folder() == tmp_path / "images" and config.load_ids()[0]["CI-APP-001"].environment.docker == tmp_path / "images/Dockerfile.target.arm.1.1"
    assert docker_build._project(tmp_path / "images/Dockerfile.target.arm.1.1", tmp_path / "target_projects/app/src") == tmp_path / "target_projects/app"


FILE = "# image: me/{0}-build:{1}\n# projects: {2}\nFROM scratch\n"
BUILDS = "abc\trunning\t20260115-100000-PL-APP\t\tme/arm-build:1.1\t2 minutes ago\tlnxdev-1\n"


@pytest.fixture
def docker(tmp_path, monkeypatch):
    """A workspace with one project in an image, an older version that is kept, and a Docker that answers from a table."""
    dockers = tmp_path / "target_dockers"
    for folder in ("target_projects/app", "pipelines", "target_dockers", "own"):
        (tmp_path / folder).mkdir(parents=True)
    (dockers / "Dockerfile.target.arm.1.1").write_text(FILE.format("arm", "1.1", "app"))
    (dockers / "Dockerfile.target.arm.1.0").write_text(FILE.format("arm", "1.0", ""))
    (tmp_path / "pipelines/ci_cd_ids.toml").write_text(
        '[CI-APP-001]\ndirectory = "{target_projects}/app"\nsteps = ["build make"]\nkeep = ["app"]\n[CI-APP-001.environment]\nprograms = { my-gcc = "" }\n'
    )
    settings = tmp_path / "target_boards.toml"
    settings.write_text(f'pipelines_dir = "{tmp_path}/pipelines"\n[folders]\nworkspace = "{tmp_path}"\ntarget_projects = "{{workspace}}/target_projects"\nproject = "{{target_projects}}/app"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    monkeypatch.setattr(config.shutil, "which", lambda name, path=None: f"/usr/bin/{name}" if name == "docker" else None)
    checksum = docker_build.checksum_of(dockers / "Dockerfile.target.arm.1.1")
    answers = {
        "version": (0, "29.1.3\n"), "stats": (0, "abc\t780.5%\t1.5GiB / 16GiB\n"), "system": (0, "Images\t24GB\t3GB (12%)\n"), "info": (0, "8\t16000000000\t/data\toverlayfs\t[name=rootless]\n"),
        "container": (0, BUILDS + "def\trunning\t\t\tpostgres:17\t3 days ago\tdb\nghi\texited\t\t\tme/old:1.0\t3 days ago\told\n"),
        "ls": (0, "me/arm-build:1.1\nme/arm-build:1.0\nme/old:1.0\n<none>:<none>\n"),
        "inspect": (0, f"me/arm-build:1.1\t{checksum}\t1230000000\nme/arm-build:1.0\tx\t5\nme/old:1.0\tx\t5\n"), "rm": (0, ""),
    }  # fmt: skip
    asked = []

    def ask(*arguments):
        asked.append(arguments)
        code, text = answers[arguments[1] if arguments[0] == "image" else arguments[0]]
        return subprocess.CompletedProcess(arguments, code, text)

    monkeypatch.setattr(docker_build, "ask", ask)
    return dockers, answers, asked


def test_images_and_settings(docker, monkeypatch, capsys):
    dockers, answers, asked = docker
    status = docker_status.read_status()
    assert status.runs and status.version == "29.1.3" and status.builds == [docker_status.DockerBuild("20260115-100000-PL-APP", "me/arm-build:1.1", "2 minutes", 780.5, 1611)]
    assert status.containers == docker_status.DockerContainers(2, 1, 0, ["db, postgres:17"], 1)
    assert "Containers now: 2 running: 1 for builds, 0 for host tools, 1 others (db, postgres:17); 1 stopped" in docker_status.as_text(status)
    old, new = status.images
    assert (new.version, new.kind, new.state, new.size_mb, new.projects, new.ci_ids) == ("1.1", "target", "ready", 1230, ["app"], ["CI-APP-001"])
    assert (old.version, old.state, old.projects) == ("1.0", docker_status.OTHER, [])
    assert status.disk == "images 24GB, not in use now 3GB (12%)" and status.settings["memory"] == "16.0 GB" and status.settings["rights"] == "of this account only"
    assert status.not_needed == ["me/arm-build:1.0", "me/old:1.0"] and status.without_docker == {"CI-APP-001": "my-gcc missing"}
    assert len(status.findings) == 1 and "was made from another Dockerfile.target.arm.1.0" in status.findings[0]
    (dockers / "Dockerfile.arm").write_text(FILE.format("arm", "1.0", "app"))  # the name of an older server
    (dockers / "Dockerfile.target.arm.1.0").unlink()
    [finding] = docker_status.read_status().findings
    assert "Dockerfile.arm is not used" in finding
    monkeypatch.setattr("sys.argv", ["lnxdev-cli docker", "clean"])
    assert docker_cli.main() == 0 and [arguments[2] for arguments in asked if arguments[:2] == ("image", "rm")] == ["me/arm-build:1.0", "me/old:1.0"]
    monkeypatch.setattr("sys.argv", ["lnxdev-cli docker"])
    assert docker_cli.main() == 1 and "projects: app; CI-APP-001" in capsys.readouterr().out


def test_the_image_of_the_host_tools_is_needed(docker, monkeypatch, tmp_path):
    dockers, answers, _ = docker
    (dockers / "Dockerfile.host.tools.1.0").write_text(FILE.format("old", "1.0", ""))
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/gerbv").symlink_to("host-tool")
    monkeypatch.setattr(docker_status, "load_tools_dir", lambda: tmp_path / "tools")
    answers["container"] = (0, "abc\trunning\t\ttools\tme/old-build:1.0\t2 days ago\tlnxdev-host-tools-1.0\n")
    answers["ls"] = (0, "me/old-build:1.0\n")
    answers["inspect"] = (0, "me/old-build:1.0\tx\t5\n")
    status = docker_status.read_status()
    assert status.containers == docker_status.DockerContainers(1, 0, 1) and status.not_needed == []
    assert "programs: gerbv" in docker_status.as_text(status)


def test_a_host_tool_without_docker_is_the_installed_one(tmp_path):
    """And in Docker, it gets its arguments and folder unchanged."""
    script = (Path(__file__).parents[2] / "scripts/setup_host_tools.sh").read_text(encoding="utf-8")
    tools, bin_, work = tmp_path / "w/mcp/tools", tmp_path / "bin", tmp_path / "w/result"
    for folder in (tools, bin_, work, tmp_path / "w/target_dockers"):
        folder.mkdir(parents=True)
    for version in ("1.9", "1.10"):
        (tmp_path / f"w/target_dockers/Dockerfile.host.tools.{version}").write_text(f"# image: me/host-build:{version}\n")
    (tools / "host-tool").write_text(script.partition("<<'TOOL'\n")[2].partition("TOOL\n")[0])
    (tools / "gerbv").symlink_to("host-tool")
    (bin_ / "gerbv").write_text('#!/bin/sh\nprintf "installed:"; printf "[%s]" "$@"\n')
    (bin_ / "docker").write_text('#!/bin/sh\n[ "$1" = exec ] || { echo "$DOCKER"; [ "$DOCKER" = true ]; exit; }\nprintf "[%s]" "$@"\n')
    for file in (tools / "host-tool", bin_ / "gerbv", bin_ / "docker"):
        file.chmod(0o755)

    def start(state, folder=work):
        variables = {"PATH": f"{tools}:{bin_}:/usr/bin:/bin", "DOCKER": state, "KICAD_CONFIG_HOME": "/a b"}
        return subprocess.run([tools / "gerbv", "-x", "a b"], cwd=folder, env=variables, capture_output=True, text=True).stdout

    assert start("false") == "installed:[-x][a b]"
    assert start("true", Path("/usr")) == "installed:[-x][a b]"  # not in the container
    assert start("true") == f"[exec][--interactive][--env][KICAD_CONFIG_HOME][--workdir][{work}][lnxdev-host-tools-1.10][timeout][--kill-after][5][3600][gerbv][-x][a b]"


def test_docker_does_not_run(docker, monkeypatch, tmp_path):
    """The settings are then checked against what is installed."""
    _, answers, _ = docker
    answers["version"] = (1, "Cannot connect")
    status = docker_status.read_status()
    assert not status.runs and "does not run" in status.problem and status.findings == ["CI-APP-001 cannot be built now: my-gcc missing"]
    assert ("Docker", "docker", check_settings.ABSENT) == check_settings._docker_rows()[0][:3]
    [entry] = mcp_status.read_docker([], {}, {})  # the Main MCP tells everybody what is possible
    assert entry.status == "error" and "meanwhile: nothing. Option 1: systemctl --user restart docker. Option 2: install the programs of CI-APP-001" in entry.error
    ids = tmp_path / "pipelines/ci_cd_ids.toml"
    ids.write_text(ids.read_text().replace("my-gcc", '"idf.py"'))
    assert docker_status.read_status().options[1] == "lnxdev-cli install esp-idf-full, to build CI-APP-001 without Docker"
    monkeypatch.setattr(config.shutil, "which", lambda name, path=None: f"/usr/bin/{name}")
    status = docker_status.read_status()
    assert not status.findings and status.without_docker == {"CI-APP-001": "ready"} and "built with the installed tools" in docker_status.as_text(status)


def test_status_shows_who_builds_and_who_waits(docker, monkeypatch):
    monkeypatch.setattr(docker_build, "PLACES", 1)  # on a small server
    _, answers, _ = docker
    waits = Claim("pipeline/PL-B in /b", "c", 1, None, "pipeline", "no board", "2026-01-15T10:00:00+00:00", "", progress="run-001, build.CI-B-001.build, waiting for Docker")
    times = {waits.resource: mcp_status.RunTime(5, None, None, None)}
    [entry] = mcp_status.read_docker([waits], times, {})
    assert entry.status == "busy" and "RUN_ID 20260115-100000-PL-APP, me/arm-build:1.1" in entry.used_by[0] and "PL-B" in entry.waiting[0]
    monkeypatch.setattr(docker_build, "PLACES", 3)
    assert mcp_status.read_docker([], {}, {})[0].status == "used"  # another build can start
    answers["container"] = (0, "")
    assert mcp_status.read_docker([], {}, {})[0].status == "idle"
    answers["version"] = (1, "")
    assert mcp_status.read_docker([], {}, {})[0].status == "error"


def test_reports_to_the_main_mcp(docker):
    """A build has several containers, and is written down when it has ended."""
    _, answers, _ = docker
    watch = docker_mcp.Watch()
    assert watch.look(0).builds[0].cpu_percent == 780.5
    watch.look(5)
    answers["container"] = (0, "")
    assert watch.look(10).last_builds == [] and watch.look(15).last_builds == []
    [text] = watch.look(21).last_builds
    assert text == "20260115-100000-PL-APP, me/arm-build:1.1: about 10 s, up to 7.8 processors and 1.6 GB memory"
    report = {"docker": {"state": "running", "since": 0, "restarts": 0, "jobs": [], "time": docker_status.time.time(), "status": docker_mcp.asdict(watch.status)}}
    answers["version"] = (1, "")  # it is not asked again
    [entry] = mcp_status.read_docker([], {}, report)
    assert entry.containers == "0 running: 0 for builds, 0 for host tools, 0 others; 0 stopped"
    assert entry.status == "idle" and entry.process.startswith("running for") and docker_status.reported(report).last_builds == [text]
    report["docker"]["time"] -= 100
    assert docker_status.reported(report) is None and mcp_status.read_docker([], {}, report)[0].status == "error"


def test_versions_and_exchange(docker, monkeypatch):
    dockers, _, _ = docker
    claims = []
    monkeypatch.setattr(docker_cli, "main_client", lambda: type("C", (), {"status": lambda self: claims})())
    assert docker_cli.use("app", "target.arm.1.0") == "app is now built in me/arm-build:1.0, from Dockerfile.target.arm.1.0. Before: Dockerfile.target.arm.1.1."
    projects = {file.name: config.projects_of_dockerfile(file) for file in config.dockerfiles(dockers)}
    assert projects == {"Dockerfile.target.arm.1.0": ["app"], "Dockerfile.target.arm.1.1": []}
    assert "Before: Dockerfile.target.arm.1.0" in docker_cli.use("app", "none") and "installed tools" in docker_cli.use("app", "none")
    claims.append(Claim(f"project/{dockers.parent}/target_projects/app", "c", 1, None, "pipeline", "PL-APP", "", "", run_id="R-1"))
    with pytest.raises(ToolError, match="in use by pipeline, PL-APP, RUN_ID R-1"):
        docker_cli.use("app", "target.arm.1.1")
    for project, file, reason in (("../app", "none", "no project"), ("app", "target.arm.2.0", "There are: Dockerfile.target.arm.1.0")):
        with pytest.raises(ToolError, match=reason):
            docker_cli.use(project, file)
    new = docker_cli.make_version("target.arm", "1.2")  # of the newest one
    assert new.read_text() == "# image: me/arm-build:1.2\n# projects:\nFROM scratch\n"
    for version, reason in (("1.2", "exists already"), ("x", "is no version")):
        with pytest.raises(ToolError, match=reason):
            docker_cli.make_version("target.arm.1.1", version)
