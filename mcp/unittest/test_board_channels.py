"""A test runs only on a board that has what it needs. Every run has a BOARD_ID, and without a board it is NoBoard."""

import subprocess
import sys
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import config
from main_mcp.board_channels import NO_BOARD

MCP = Path(__file__).parents[1]
ROOT = MCP.parent
FT2232 = '[equipment.ft2232]\nusb_id = "0403:6010"\nchannels = { A = ["jtag"], B = ["uart"] }\n'
DIGILENT = '[equipment.digilent]\ndigilent = "auto"\nusb_id = "0403:6014"\n'
SNIFFER = '[equipment.wifi-sniffer]\nusb_id = "303a:4001"\n[equipment.wifi-sniffer.board_changes]\nesptool = "esp32s3"\nonly_ct = ["CT-SNIFFER-*"]\nadd_channels = ["IF-EQ-USB-CDC-WIFI-SNIFFER-{usb}"]\n'
PSU = '[equipment.psu-1]\nscpi = "psu.example:5025"\n'
MOCK = '[equipment.mock]\nmock = true\n[equipment.mock.board_changes]\nadd_channels = ["IF-MO-SUPPLY-MOCK"]\n'
FILES = {"ft2232": FT2232, "digilent": DIGILENT, "wifi_sniffer": SNIFFER, "power_supply": PSU, "mock": MOCK}
BD_A = '[target.BD-A]\nserial = "/dev/a"\nopenocd = "BD-A.cfg"\nequipments = ["test_equipments.ft2232.toml"]\n'
BD_S = '[target.BD-S]\nserial = "/dev/s"\nopenocd = "BD-S.cfg"\nequipments = ["test_equipments.wifi_sniffer.toml"]\n'
NOBODY = '[target.NoBoard]\nequipments = ["test_equipments.digilent.toml"]\n'


@pytest.fixture
def write(tmp_path, monkeypatch):
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))

    def _write(text, **files):
        for name, content in (FILES | files).items():
            (tmp_path / f"test_equipments.{name}.toml").write_text(content)
        (tmp_path / "target_boards.toml").write_text(f'[folders]\nmcp = "{MCP}"\n{text}')
        return config.load_config()

    return _write


def test_every_test_has_a_board(write):
    write(BD_A + BD_S + NOBODY)
    assert config.load_tests("CT-UART-001").board == NO_BOARD  # mock
    assert config.load_tests("CT-UART-001", "mock", "BD-A").board == "BD-A" and config.load_tests("CT-UART-001", "mock", "BD-A").device is None
    job = config.load_tests("CT-UART-002", "hil", "BD-A")
    assert (job.device, job.board, job.variables["DEVICE"]) == ("BD-A", "BD-A", "BD-A")
    job = config.load_tests("CT-DIGILENT-001", "hil")
    assert (job.device, job.board, job.uses, job.variables["DEVICE"]) == (None, NO_BOARD, ["digilent"], "")
    for test, board, reason in (("CT-UART-002", None, "Choose the board BD-A"), ("CT-UART-002", "BD-S", "only for CT-SNIFFER-"),
                                ("CT-DIGILENT-001", "BD-A", "Choose the board NoBoard"), ("CT-UART-002", "BD-None", "no board 'BD-None'")):  # fmt: skip
        with pytest.raises(ToolError, match=reason):
            config.load_tests(test, "hil", board)
    with pytest.raises(ToolError, match="no board"):
        config.load_tests("DV-ERC-001", "mock", "BD-A")


def test_every_pipeline_has_a_board(write, tmp_path):
    folder = tmp_path / "pipelines" / "PL-A"
    folder.mkdir(parents=True)
    (folder / "PL-A.sh").write_text("step one true\nstep two true\n")
    write(f'{BD_A}{NOBODY}')
    text = (tmp_path / "target_boards.toml").read_text()
    (tmp_path / "target_boards.toml").write_text(f'pipelines_dir = "{tmp_path}/pipelines"\n{text}')
    for line, board, device in (("", NO_BOARD, None), ('device = "NoBoard"\n', NO_BOARD, None), ('device = "BD-A"\n', "BD-A", "BD-A")):
        (folder / "PL-A.toml").write_text(f'directory = "{tmp_path}"\n{line}')
        job = config.load_pipeline("PL-A")
        assert (job.board, job.device) == (board, device) and config.select_board(job, board) == job
    with pytest.raises(ToolError, match="Its boards: BD-A"):
        config.select_board(job, NO_BOARD)


def test_pipelines_of_the_source_name_their_board():
    import tomllib

    files = sorted((MCP / "pipeline_runner").glob("PL-*/PL-*.toml"))
    assert len(files) > 20 and not [path.name for path in files if "device" not in tomllib.loads(path.read_text(encoding="utf-8"))]


def test_a_second_board_is_never_guessed(write):
    write(BD_A + BD_S)
    assert config.load_tests("CT-SNIFFER-001", "hil", "BD-A").uses == ["wifi-sniffer"]
    write(BD_A + BD_S + BD_S.replace("BD-S", "BD-T"))
    with pytest.raises(ToolError, match="only one of them can be the second board"):
        config.load_tests("CT-SNIFFER-001", "hil", "BD-A")
    write(BD_A)
    assert config.load_tests("CT-SNIFFER-001", "hil", "BD-A").uses == ["wifi-sniffer"]  # without [target.NoBoard], it belongs to no board


def test_an_instrument_changes_its_board(write):
    devices = write(BD_S + '[target.BD-T]\nserial = "/dev/t"\nopenocd = "BD-T.cfg"\n').devices
    assert devices["BD-S"].names == ("IF-TA-UART-S", "IF-EQ-USB-CDC-WIFI-SNIFFER") and (devices["BD-S"].openocd, devices["BD-S"].esptool) == (None, "esp32s3")
    assert devices["BD-T"].names == ("IF-TA-JTAG-T", "IF-TA-UART-T") and devices["BD-T"].openocd


def test_a_bench_reserves_all_its_instruments(write):
    """Also with the settings from before 0.26.0, where only power named the supply."""
    bench = 'serial = "/dev/b"\nequipments = ["test_equipments.digilent.toml"]\npower = { supply = "psu-1", max_current = 0.5 }\n'
    found = write(f"[devices.BD-B]\n{bench}[devices.BD-B.limits]\nvoltage = {{ min = 3 }}\n")
    assert found.no_board.equipments == ["ft2232", "wifi-sniffer"]
    assert sorted(config.load_tests("CT-BENCH-001", "hil", "BD-B").uses) == ["digilent", "psu-1"]


@pytest.mark.parametrize(
    "text, reason",
    [
        (BD_A + '[target.NoBoard]\nequipments = ["test_equipments.ft2232.toml"]\n', "Leave it only where it is connected"),
        ('[target.BD-A]\nserial = "/dev/a"\npower = { supply = "psu-1", max_current = 0.5 }\n[target.NoBoard]\nequipments = ["test_equipments.power_supply.toml"]\n', "Leave it only where it is connected"),
        ('[target.NoBoard]\nserial = "/dev/a"\n', "it is no board"),
        ('[target.NoBoard]\nequipments = ["test_equipments.mock.toml"]\n', "no real instrument"),
        ('[target.BD-A]\nserial = "/dev/a"\nequipments = ["test_equipments.mock.toml"]\n', "only for a virtual board"),
        ('[target.BD-A]\nserial = "/dev/a"\nchannels = ["IF-TA-JTAG-A"]\n', "serial or target gives UART"),
        ('[target.BD-A]\nserial = "/dev/a"\n[limits.BD-A]\nvoltage = { min = 3, channel = "IF-EQ-SUPPLY-PSU-1" }\n', "which this board does not have"),
        ('[target.BD-A]\nserial = "/dev/a"\n[devices.BD-A]\nserial = "/dev/a"\n', "is twice in"),
        ("[limits.BD-X]\nvoltage = { min = 3 }\n", "has no board"),
    ],
)
def test_mistakes_in_the_boards(write, text, reason):
    with pytest.raises(ToolError, match=reason):
        write(text)


def test_a_server_gets_the_new_settings(tmp_path):
    """No value is lost, every old file is kept, and the second time there is nothing to do."""
    configs, home = tmp_path / "workspace/mcp/configs", tmp_path / "home"
    configs.mkdir(parents=True)
    (home / ".config/lnxdev-mcp").mkdir(parents=True)
    (home / ".config/lnxdev-mcp/devices.toml").symlink_to(configs / "devices.toml")
    old = '# mine\n[devices.BD-A]  # my board\nserial = "/dev/a"\nequipments = ["ft2232"]\n[devices.BD-A.limits]\nvoltage = { min = 3 }\n'
    (configs / "devices.toml").write_text(old)
    (configs / "devices.toml").chmod(0o600)
    (configs / "pytest.test_equipments.ftdi.toml").write_text(FT2232)

    def run():
        return subprocess.run([sys.executable, ROOT / "scripts/rename_settings.py", tmp_path / "workspace"], env={"HOME": str(home)}, capture_output=True, text=True)

    assert run().returncode == 0
    new = configs / "target_boards.toml"
    assert new.read_text() == old.replace("[devices.BD-A.limits]", "[limits.BD-A]").replace("[devices.BD-A]", "[target.BD-A]") and new.stat().st_mode & 0o777 == 0o600
    assert (configs / "devices.toml.before-v0.26").read_text() == old and (configs / "test_equipments.ft2232.toml").read_text() == FT2232
    assert (home / ".config/lnxdev-mcp/target_boards.toml").resolve() == new.resolve() and not (home / ".config/lnxdev-mcp/devices.toml").is_symlink()
    assert run().stdout == ""
    (configs / "devices.toml").write_text(old.replace("BD-A", "BD-Old"))
    stopped = run()
    assert stopped.returncode and "BD-Old" in stopped.stderr and "[target.BD-A]" in new.read_text()


def test_a_run_uses_only_what_it_has_reserved(write):
    """A pipeline names in uses what its tests need besides the board. Otherwise another job could use it at the same time."""
    write(BD_A + BD_S + NOBODY)
    problem = config.why_not("CT-DIGILENT-001", NO_BOARD, [])
    assert "has not reserved digilent" in problem and "uses of the pipeline" in problem, problem
    assert config.why_not("CT-DIGILENT-001", NO_BOARD, ["digilent"]) == config.why_not("CT-DIGILENT-001", NO_BOARD) == ""
    assert config.why_not("CT-UART-002", "BD-A", []) == ""  # its instruments are reserved with it


def test_a_pipeline_is_refused_before_it_flashes_a_board_with_another_firmware(write, tmp_path):
    """PL-ESP32_S3-CI-CD-CT-MULTI-Full-001 on a board that is the Wi-Fi sniffer: the flash would delete the sniffer, and then no test could run."""
    from dataclasses import replace

    from main_mcp.job_errors import errors_of_tests

    folder = tmp_path / "pipelines" / "PL-S"
    folder.mkdir(parents=True)
    write(BD_A + BD_S + NOBODY)
    text = (tmp_path / "target_boards.toml").read_text()
    (tmp_path / "target_boards.toml").write_text(f'pipelines_dir = "{tmp_path}/pipelines"\n{text}')
    (folder / "PL-S.toml").write_text(f'device = "BD-S"\ndirectory = "{tmp_path}"\n')
    for script in ("step uart --mode hil --test \"CT-UART-002,CT-UART-003\"\n", 'tests=(lnxdev-pytest --fixture-mode hil --test-id)\nstep uart "${tests[@]}" "CT-UART-*"\n'):
        (folder / "PL-S.sh").write_text(f"step build make\n{script}")
        job = config.load_pipeline("PL-S")
        [problem] = errors_of_tests(job, job.script)
        assert "only for CT-SNIFFER-*" in problem, problem
        assert errors_of_tests(replace(job, device="BD-A"), job.script) == []


@pytest.mark.parametrize(
    "test_id, valid",
    [("CT-UART-001", True), ("CT-JTAG-PROFILE-001", True), ("CT-JTAG-PROFILE-*", True), ("CT-PROFILE-IPERF3-002", True), ("CT-PROFILE-MULTI-001", True), ("CT-JTAG-*", True), ("CT-*-PROFILE-*", True), ("CT-*-001", False), ("CT-*-*", False), ("CT-UART-001-002", False), ("CT-A-B-C-001", False), ("CT-JTAG-PROFILE", False)],
)
def test_a_group_has_one_word_or_two(test_id, valid):
    assert bool(config.TEST_ID.fullmatch(test_id)) is valid


def test_a_group_of_all_profilers_through_an_interface(monkeypatch):
    monkeypatch.setattr(config, "tests_folder", lambda: MCP / "pytest")
    chosen = [test["test_id"] for test in config._matching(["CT-*-PROFILE-*"])]
    assert "CT-JTAG-PROFILE-001" in chosen and not any(name.startswith("CT-PROFILE-") for name in chosen)


def test_a_firmware_can_be_only_for_a_group_of_two_words():
    from main_mcp.board_channels import check_changes

    for group in ("CT-JTAG-PROFILE-*", "CT-*-PROFILE-*"):
        check_changes("x", {"board_changes": {"only_ct": [group]}})
    with pytest.raises(ToolError, match="only_ct"):
        check_changes("x", {"board_changes": {"only_ct": ["CT-*-*"]}})
