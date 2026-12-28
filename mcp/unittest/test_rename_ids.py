"""The names of pipelines and boards on a server from before v0.17."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]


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

    assert "The pipeline hello is now PL-hello." in run()
    assert (configs / "devices.toml").read_text() == settings.replace("[devices.sim-1]", "[devices.BD-Sim-1]").replace("[devices.Board-ESP32", "[devices.BD-ESP32").replace('"Board-ESP32', '"BD-ESP32')
    assert (configs / "devices.toml.before-v0.17").read_text() == settings and (configs / "devices.toml").stat().st_mode & 0o777 == 0o600
    assert (configs / "server.toml").read_text() == 'name = "hello"\n[issues]\npipelines = ["PL-server-check", "PL-hello",\n    "PL-ESP32", "CI-ESP32-001", "my-own"]\n'
    assert sorted(path.name for path in runner.iterdir()) == ["PL-ESP32", "PL-hello", "PL-server-check", "my-own"] and (runner / "PL-ESP32/PL-ESP32.toml").read_text() == "# mine\n"
    assert (runner / "my-own/my-own.toml").read_text() == 'device = "BD-ESP32"\ndirectory = "{mcp}/pipeline_runner/PL-ESP32/firmware"\n'
    assert (runner / "PL-hello/PL-hello.toml").read_text() == '# mine\ndevice = "BD-Sim-1"\n' and (runner / "PL-server-check/PL-server-check.toml").read_text() == 'device = "sim-1"\n'
    assert not list((runner / "PL-ESP32/firmware").iterdir()) and (configs / "BD-ESP32.cfg").is_file()
    assert sorted(path.name for path in (workspace / "result").iterdir()) == ["BD-AM62A7-Custom", "BD-ESP32", "BD-Sim-1", "no-board"]
    assert (workspace / "result/BD-AM62A7-Custom/hw/HW-PCB-AM62A7-CUSTOM-001/20260101-100000-x").is_dir() and (workspace / "result/no-board/hw/several-hw").is_dir()
    assert run() == ""  # the second time, there is nothing to do


def test_a_name_in_use_is_not_replaced(tmp_path):
    for name in ("Board-X", "BD-X"):
        (tmp_path / "result" / name).mkdir(parents=True)
    (tmp_path / "mcp/configs").mkdir(parents=True)
    (tmp_path / "mcp/configs/devices.toml").write_text("[devices.Board-X]\n")
    result = subprocess.run([sys.executable, ROOT / "scripts/rename_ids.py", tmp_path, tmp_path / "installed"], check=True, capture_output=True, text=True)
    assert "is kept, because BD-X is already there" in result.stdout and (tmp_path / "result/Board-X").is_dir()
