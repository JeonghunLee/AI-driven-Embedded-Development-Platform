"""The names of pipelines and boards on a server from before v0.17."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]


@pytest.fixture(autouse=True)
def own_home(monkeypatch, tmp_path):
    """The script also looks at ~/.config/lnxdev-mcp/target_boards.toml."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def test_a_server_gets_the_new_names(tmp_path):
    workspace, installed = tmp_path / "workspace", tmp_path / "installed"
    configs, runner = workspace / "mcp/configs", workspace / "mcp/pipeline_runner"
    for folder in (configs, runner / "Board-ESP32/firmware/build-board", runner / "hello", runner / "my-own", workspace / "result/Board-ESP32", workspace / "result/sim-1", installed / "files/configs"):
        folder.mkdir(parents=True)
    for name in ("Board-ESP32", "hello", "my-own"):
        (runner / name / f"{name}.toml").write_text("# mine\n")
        (runner / name / f"{name}.sh").write_text("step build true\n")
    (configs / "Board-ESP32.cfg").write_text("adapter")
    (runner / "my-own/my-own.toml").write_text('device = "Board-ESP32"\ndirectory = "{mcp}/pipeline_runner/Board-ESP32/firmware"\n')
    (runner / "hello/hello.toml").write_text('# mine\ndevice = "sim-1"\n')
    for folder in ("server-check", "../../../installed/files/pipeline_runner/server-check"):  # nobody has changed it, so the installation brings the new one
        (runner / folder).mkdir(parents=True)
        (runner / folder / "server-check.toml").write_text('device = "sim-1"\n')
        (runner / folder / "server-check.sh").write_text("step build true\n")
    settings = '[devices.sim-1]\ntarget = "qemu-esp32"\n[devices.Board-ESP32]  # Board-ESP32 is mine\nopenocd = "Board-ESP32.cfg"\n[devices.Board-ESP32.limits]\nx = 1\n[devices.ft2232]\nboard = "Board-ESP32"\n'
    (configs / "devices.toml").write_text(settings)
    (configs / "devices.toml").chmod(0o600)
    (configs / "server.toml").write_text('name = "hello"\n[issues]\npipelines = ["server-check", "hello",\n    "Board-ESP32", "CI-ESP32-001", "my-own"]\n')

    (workspace / "result/hw/HW-AM62A7-002/20260101-100000-x").mkdir(parents=True)
    (workspace / "result/hw/several-hw").mkdir()

    def run():
        return subprocess.run([sys.executable, ROOT / "scripts/rename_ids.py", workspace, installed], check=True, capture_output=True, text=True).stdout

    assert "The pipeline hello is now PL-Sim_1-CI-CD-CT-MULTI-Hello-001." in run()
    assert (configs / "devices.toml").read_text() == settings.replace("[devices.sim-1]", "[devices.BD-Sim_1]").replace("[devices.Board-ESP32", "[devices.BD-ESP32").replace('"Board-ESP32', '"BD-ESP32')
    assert (configs / "devices.toml.before-v0.17").read_text() == settings and (configs / "devices.toml").stat().st_mode & 0o777 == 0o600
    assert (configs / "server.toml").read_text() == 'name = "hello"\n[issues]\npipelines = ["PL-Server-Check-001", "PL-Sim_1-CI-CD-CT-MULTI-Hello-001",\n    "PL-ESP32-CI-CD-CT-MULTI-Debug-001", "CI-ESP32-001", "my-own"]\n'
    assert sorted(path.name for path in runner.iterdir()) == ["PL-ESP32-CI-CD-CT-MULTI-Debug-001", "PL-Server-Check-001", "PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "my-own"] and (runner / "PL-ESP32-CI-CD-CT-MULTI-Debug-001/PL-ESP32-CI-CD-CT-MULTI-Debug-001.toml").read_text() == "# mine\n"
    assert (runner / "my-own/my-own.toml").read_text() == 'device = "BD-ESP32"\ndirectory = "{mcp}/pipeline_runner/PL-ESP32-CI-CD-CT-MULTI-Debug-001/firmware"\n'
    assert (runner / "PL-Sim_1-CI-CD-CT-MULTI-Hello-001/PL-Sim_1-CI-CD-CT-MULTI-Hello-001.toml").read_text() == '# mine\ndevice = "BD-Sim_1"\n' and (runner / "PL-Server-Check-001/PL-Server-Check-001.toml").read_text() == 'device = "sim-1"\n'
    assert not list((runner / "PL-ESP32-CI-CD-CT-MULTI-Debug-001/firmware").iterdir()) and (configs / "BD-ESP32.cfg").is_file()
    assert sorted(path.name for path in (workspace / "result").iterdir()) == ["BD-AM62A7_Custom", "BD-ESP32", "BD-Sim_1", "NoBoard"]
    assert (workspace / "result/BD-AM62A7_Custom/hw/HW-PCB-AM62A7-CUSTOM-001/20260101-100000-x").is_dir() and (workspace / "result/NoBoard/hw/several-hw").is_dir()
    assert run() == ""  # the second time, there is nothing to do


def test_a_name_in_use_is_not_replaced(tmp_path):
    for name in ("Board-X", "BD-X"):
        (tmp_path / "result" / name).mkdir(parents=True)
        (tmp_path / "result" / name / "notes.md").write_text(name)
    (tmp_path / "mcp/configs").mkdir(parents=True)
    (tmp_path / "mcp/configs/devices.toml").write_text("[devices.Board-X]\n")
    result = subprocess.run([sys.executable, ROOT / "scripts/rename_ids.py", tmp_path, tmp_path / "installed"], check=True, capture_output=True, text=True)
    assert "is kept, because notes.md is already there" in result.stdout and [(tmp_path / "result" / name / "notes.md").read_text() for name in ("Board-X", "BD-X")] == ["Board-X", "BD-X"]


def test_an_update_from_v0_26_renames_the_pipelines(tmp_path):
    """The own changes in a pipeline stay, its folder and the list for the issues get the new name, and the own pipelines keep theirs."""
    workspace, installed = tmp_path / "workspace", tmp_path / "installed"
    configs, runner = workspace / "mcp/configs", workspace / "mcp/pipeline_runner"
    configs.mkdir(parents=True)
    for name in ("PL-ESP32", "PL-ESP32-S3", "PL-mine"):
        (runner / name).mkdir(parents=True)
        (runner / name / f"{name}.toml").write_text("# changed here\n")
        (runner / name / f"{name}.sh").write_text("step build true\n")
    (configs / "server.toml").write_text('[issues]\npipelines = ["PL-hello", "PL-ESP32-S3", "PL-mine"]\n')
    (configs / "server.toml.before-v0.17").write_text("older")
    subprocess.run([sys.executable, ROOT / "scripts/rename_ids.py", workspace, installed], check=True)
    assert sorted(path.name for path in runner.iterdir()) == ["PL-ESP32-CI-CD-CT-MULTI-Debug-001", "PL-ESP32_S3-CI-CD-CT-MULTI-Full-001", "PL-mine"]
    assert (runner / "PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/PL-ESP32_S3-CI-CD-CT-MULTI-Full-001.toml").read_text() == "# changed here\n"
    assert (configs / "server.toml").read_text() == '[issues]\npipelines = ["PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "PL-ESP32_S3-CI-CD-CT-MULTI-Full-001", "PL-mine"]\n'
    assert (configs / "server.toml.before-v0.17").read_text() == "older" and "PL-hello" in (configs / "server.toml.before-v0.17-2").read_text()


def test_every_former_name_leads_to_a_pipeline():
    """The names fit into a label of GitHub, and an old one still starts its pipeline."""
    from main_mcp.config import name_of_today
    from main_mcp.former_names import PIPELINES

    folders = {path.name for path in (ROOT / "mcp/pipeline_runner").glob("PL-*")}
    assert set(PIPELINES.values()) == folders and all(len(f"PIPELINE_ID:{name}") <= 50 for name in folders)
    rule = re.compile(r"PL-[A-Z]\w*-(CI(-CD)?(-CT)?|CD(-CT)?|CT|DV)(-[A-Z0-9]+)?-[A-Z][a-z]+-\d{3}")  # docs/id-structure.md
    assert all(rule.fullmatch(name) for name in folders - {"PL-Server-Check-001"})
    for name in folders:  # who reads the name must know whether it writes a board
        assert ("-CD-" in name) == ("step flash" in (ROOT / f"mcp/pipeline_runner/{name}/{name}.sh").read_text(encoding="utf-8")), name
    assert name_of_today("hello") == name_of_today("PL-hello") == "PL-Sim_1-CI-CD-CT-MULTI-Hello-001"
    assert name_of_today("Board-ESP32") == "PL-ESP32-CI-CD-CT-MULTI-Debug-001" and name_of_today("PL-mine") == "PL-mine"


def test_an_update_from_v0_26_renames_the_boards(tmp_path):
    """The board has one name in its settings, its .cfg file, its instruments, an own pipeline, and its results."""
    workspace, installed = tmp_path / "workspace", tmp_path / "installed"
    configs, mine = workspace / "mcp/configs", workspace / "mcp/pipeline_runner/PL-mine"
    for folder in (configs, mine, workspace / "result/BD-ESP32-S3/x", workspace / "result/BD-AM62A7-Custom/hw", workspace / "result/BD-My-Board"):
        folder.mkdir(parents=True)
    (configs / "examples/BD-ESP32-S3").mkdir(parents=True)
    (configs / "target_boards.toml").write_text('# [target.BD-Sim-1]\n# channels = ["IF-MO-UART-Sim-1"], not BD-Sim-10\n[target.BD-ESP32-S3]\nopenocd = "BD-ESP32-S3.cfg"\nchannels = ["IF-TA-JTAG-ESP32-S3", "IF-TA-UART-ESP32-S3-10c4:ea60"]\n[limits.BD-ESP32-S3.vdd]\nmin = 1\n[target.BD-Sim-1]\n[target.BD-My-Board]\n')
    (configs / "BD-ESP32-S3.cfg").write_text("adapter")
    (configs / "test_equipments.cp210x.toml").write_text('[equipment.cp210x]\nboard = "BD-ESP32-S3"\n')
    (mine / "PL-mine.toml").write_text('device = "BD-Sim-1"\n')
    run = lambda: subprocess.run([sys.executable, ROOT / "scripts/rename_ids.py", workspace, installed], check=True, capture_output=True, text=True).stdout  # noqa: E731
    run()
    assert [path.name for path in (configs / "examples").iterdir()] == ["BD-ESP32_S3"]
    text = '# [target.BD-Sim_1]\n# channels = ["IF-MO-UART-Sim_1"], not BD-Sim-10\n[target.BD-ESP32_S3]\nopenocd = "BD-ESP32_S3.cfg"\nchannels = ["IF-TA-JTAG-ESP32_S3", "IF-TA-UART-ESP32_S3-10c4:ea60"]\n[limits.BD-ESP32_S3.vdd]\nmin = 1\n[target.BD-Sim_1]\n[target.BD-My-Board]\n'
    assert (configs / "target_boards.toml").read_text() == text and (configs / "BD-ESP32_S3.cfg").is_file()
    assert (configs / "test_equipments.cp210x.toml").read_text() == '[equipment.cp210x]\nboard = "BD-ESP32_S3"\n' and (mine / "PL-mine.toml").read_text() == 'device = "BD-Sim_1"\n'
    assert sorted(path.name for path in (workspace / "result").iterdir()) == ["BD-AM62A7_Custom", "BD-ESP32_S3", "BD-My-Board"]
    assert run() == ""


def test_an_older_board_name_is_understood():
    from main_mcp.config import board_of_today

    assert board_of_today("BD-ESP32-S3", ["BD-ESP32_S3"]) == "BD-ESP32_S3" and board_of_today("BD-Sim-1", ["BD-Sim-1"]) == "BD-Sim-1"
    assert board_of_today("BD-My-Board", []) == "BD-My-Board"


def test_an_interrupted_update_goes_on(tmp_path):
    """The folder and the table of the board already have the new names, but not the files, the own CD_ID, and a part of the results."""
    workspace, installed = tmp_path / "workspace", tmp_path / "installed"
    configs, runner, results = workspace / "mcp/configs", workspace / "mcp/pipeline_runner", workspace / "result"
    new = "PL-ESP32_S3-CI-CD-CT-MULTI-Full-001"
    for folder in (configs, runner / new, results / "BD-Sim-1/bugs/BG-UART-001", results / "BD-Sim_1/bugs/BG-UART-002"):
        folder.mkdir(parents=True)
    (runner / new / "PL-ESP32-S3.toml").write_text("# mine\n")
    (runner / "ci_cd_ids.toml").write_text("[CD-MINE-001]\nboard = 'BD-Sim-1'\n")
    (configs / "target_boards.toml").write_text("[target.'BD-Sim_1']\nopenocd = '{mcp}/configs/BD-Sim-1.cfg'\n")
    (configs / "server.toml").write_text('[issues]\npipelines = ["PL-ESP32-S3"]\n')
    subprocess.run([sys.executable, ROOT / "scripts/rename_ids.py", workspace, installed], check=True)
    assert (runner / new / f"{new}.toml").read_text() == "# mine\n" and (configs / "server.toml").read_text() == f'[issues]\npipelines = ["{new}"]\n'
    assert (runner / "ci_cd_ids.toml").read_text() == "[CD-MINE-001]\nboard = 'BD-Sim_1'\n" and "configs/BD-Sim_1.cfg'" in (configs / "target_boards.toml").read_text()
    assert [path.name for path in results.iterdir()] == ["BD-Sim_1"] and len(list((results / "BD-Sim_1/bugs").iterdir())) == 2


def test_two_boards_or_pipelines_are_never_mixed_up(tmp_path):
    """Both names are used, so each keeps its own. An issue may still start only what was allowed before."""
    workspace, installed = tmp_path / "workspace", tmp_path / "installed"
    configs, runner = workspace / "mcp/configs", workspace / "mcp/pipeline_runner"
    configs.mkdir(parents=True)
    for name in ("PL-hello", "PL-Sim_1-CI-CD-CT-MULTI-Hello-001"):
        (runner / name).mkdir(parents=True)
        (runner / name / f"{name}.toml").write_text("")
    settings = {"target_boards.toml": '[target.BD-ESP32-S3]\nopenocd = "BD-ESP32-S3.cfg"\n[target.BD-ESP32_S3]\n', "server.toml": '[issues]\npipelines = ["PL-hello"]\n', "BD-ESP32-S3.cfg": "adapter"}
    for name, text in settings.items():
        (configs / name).write_text(text)
    subprocess.run([sys.executable, ROOT / "scripts/rename_ids.py", workspace, installed], check=True)
    assert {path.name: path.read_text() for path in configs.iterdir()} == settings
