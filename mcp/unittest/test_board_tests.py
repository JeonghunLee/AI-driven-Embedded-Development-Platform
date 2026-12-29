"""The tests in mcp/pytest: all of them in mock mode, and what protects real hardware in hil mode."""

import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SOURCE = Path(__file__).parents[1] / "pytest"
FTDI = """
[equipment.ft2232]
usb_id = "0403:6010"
board = "ESP-Prog"
{}
[equipment.ft2232.input_only_pins]
ADBUS2 = "TDO"
"""


BOARD = '[target.BD-T]\nserial = "/dev/none"\nequipments = ["test_equipments.ft2232.toml"]\n'


def start(tmp_path, *arguments, ftdi="", devices=BOARD):
    config = tmp_path / "target_boards.toml"
    config.write_text(f'[folders]\nmcp = "{SOURCE.parent}"\n{devices}')
    (tmp_path / "test_equipments.ft2232.toml").write_text(FTDI.format(ftdi))
    clean = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST")}
    command = [sys.executable, "-m", "pytest", "-q", str(SOURCE / "test_cases"), *arguments]
    environment = {**clean, "LNXDEV_MCP_CONFIG": str(config), "RUN_PREFIX": str(tmp_path / "run-001")}
    process = subprocess.run(command, cwd=tmp_path, env=environment, capture_output=True, text=True, timeout=300)
    return process.returncode, process.stdout + process.stderr


def test_all_tests_pass_with_mock(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(SOURCE)
    from profilers.boot_chart import missing_program as missing_systemd
    from profilers.disk import missing_program as missing_fio
    from profilers.iperf import missing_program as missing_iperf
    from profilers.latency import missing_program as missing_latency
    from sub_mcp.boards.known_tests import read_tests
    from test_tools import boards, copper, fields, radio, stackup, xyce
    from test_tools.fpga_simulation import missing_program
    from test_tools.kicad import missing_program as missing_kicad
    from test_tools.pcb_tools import missing_program as missing_pcb

    no_circuits = missing_pcb()
    large_tools = {  # fixture: what is missing, how many tests, also in CI
        "035": (copper.missing_program() or no_circuits, 2, False),
        "036": (radio.missing_program() or no_circuits, 1, True),
        "037": (xyce.missing_program() or no_circuits, 1, True),
        "038": (fields.missing_program() or copper.missing_program(), 1, True),
        "039": (stackup.missing_program() or not boards.folder_of("AM62A7"), 9, True),
        "040": (missing_kicad() or no_circuits or not boards.folder_of("ESP32-S3"), 5, True),
    }
    with ThreadPoolExecutor(2) as pool:  # those of a design calculate for a long time
        runs = list(pool.map(lambda wanted: start(tmp_path, "--test-id", wanted), ("DV-*", "CT-*")))
    assert [code for code, _ in runs] == [0, 0], "\n".join(output for _, output in runs)
    results = [json.loads(path.read_text()) for path in tmp_path.glob("run-001-test-*.json")]
    count = sum(path.read_text(encoding="utf-8").count("test_id=") for path in SOURCE.glob("test_cases/test_*.py"))
    skipped = 0
    if missing_program() and "CI" not in os.environ:  # the simulation of an FPGA needs Icarus Verilog
        skipped, results = skipped + 5, [result for result in results if result["fixture_id"] != "FIXTURE-022"]
    if missing_pcb() and "CI" not in os.environ:
        skipped, results = skipped + 4, [result for result in results if result["fixture_id"] != "FIXTURE-024"]
    if (missing_kicad() or missing_pcb()) and "CI" not in os.environ:
        skipped, results = skipped + 6, [result for result in results if result["fixture_id"] != "FIXTURE-025"]
    for number, (missing, tests, everywhere) in large_tools.items():  # CI has only the small ones
        if missing and (everywhere or "CI" not in os.environ):
            skipped, results = skipped + tests, [result for result in results if result["fixture_id"] != f"FIXTURE-{number}"]
    if missing_iperf() and "CI" not in os.environ:
        skipped, results = skipped + 2, [result for result in results if result["test_id"] not in ("CT-PROFILE-IPERF3-001", "CT-PROFILE-IPERF3-002")]
    if missing_systemd() and "CI" not in os.environ:
        skipped, results = skipped + 1, [result for result in results if result["test_id"] != "CT-PROFILE-SYSTEMD-001"]
    if missing_latency():  # also in CI, where real-time programs are not allowed
        skipped, results = skipped + 1, [result for result in results if result["test_id"] != "CT-PROFILE-CYCLICTEST-001"]
    if missing_fio() and "CI" not in os.environ:
        skipped, results = skipped + 1, [result for result in results if result["test_id"] != "CT-PROFILE-FIO-001"]
    count -= skipped
    assert skipped == sum(int(found) for _, output in runs for found in re.findall(r"(\d+) skipped", output))
    assert len(results) == count >= 52 and {(result["status"], result["mode"]) for result in results} == {("PASS", "mock")}
    assert (tmp_path / "run-001-test-CT-DIGILENT-002-1.svg").read_text().startswith("<svg")
    pattern = (tmp_path / "run-001-test-CT-DIGILENT-004-1.vcd").read_text()
    assert "$var wire 1 ! DIO_0 $end" in pattern and pattern.count("\n1!") > 30
    known = {test["test_id"]: test for test in read_tests(SOURCE)}
    with_picture = {result["test_id"] for result in results if any("capture" in entry for entry in result["sub_tests"])}
    assert len(with_picture) > 30 and not [name for name in with_picture if not known[name].get("picture")]  # each is explained
    assert not [name for name, test in known.items() if name.startswith(("DV-ERC-", "DV-DRC-", "DV-SIM-")) and not (test["terms"] and test.get("why") and test.get("measured"))]
    result = json.loads((tmp_path / "run-001-test-CT-DIGILENT-004.json").read_text())
    assert result["sub_tests"] == [
        {"name": "DIO 0", "status": "PASS", "capture": "run-001-test-CT-DIGILENT-004-1.svg", "waveform": "run-001-test-CT-DIGILENT-004-1.vcd"}
    ]


def test_every_term_is_explained():
    """The reports leave out a term that is not in terms.py, so nobody would notice it."""
    known = (SOURCE / "terms.py").read_text(encoding="utf-8")
    used = {word for path in SOURCE.glob("test_cases/test_*.py") for words in re.findall(r"terms=\[(.*?)\]", path.read_text(encoding="utf-8"), re.DOTALL) for word in re.findall(r'"([^"]+)"', words)}
    assert len(used) > 30 and not [word for word in sorted(used) if f'"{word}": ' not in known]


def test_a_group_leaves_out_what_the_settings_do_not_allow(tmp_path):
    arguments = ("--test-id", "CT-FTDI-*", "--fixture-mode", "hil", "--board", "BD-T", "--collect-only")
    output = start(tmp_path, *arguments)[1]
    assert "NOT RUN CT-FTDI-012 needs allow_outputs = true" in output and "NOT RUN CT-FTDI-016 needs wires" in output
    assert output.count("::") == 11
    output = start(tmp_path, *arguments, ftdi="allow_outputs = true")[1]
    assert "CT-FTDI-012" not in output and output.count("::") == 16


def test_a_server_without_a_bench_runs_the_other_tests(tmp_path):
    output = start(tmp_path, "--test-id", "CT-BENCH-*,CT-FTDI-001", "--fixture-mode", "hil", "--board", "BD-T", "--collect-only")[1]
    assert "INTERNALERROR" not in output and "NOT RUN CT-BENCH-" in output and output.count("::") == 1, output


def test_a_test_runs_only_on_a_board_that_fits(tmp_path):
    """Without a board it is NoBoard, and no board is guessed."""
    arguments = ("--test-id", "CT-FTDI-001", "--fixture-mode", "hil", "--collect-only")
    code, output = start(tmp_path, *arguments)
    assert code == 4 and "NoBoard has none of test_equipments.ft2232.toml" in output, output
    code, output = start(tmp_path, *arguments, "--board", "BD-None")
    assert code == 4 and "BD-None is not in target_boards.toml" in output, output
    assert start(tmp_path, *arguments, "--board", "BD-T")[0] == 0


def test_several_test_ids(tmp_path):
    output = start(tmp_path, "--test-id", "CT-UART-001,CT-THERMAL-*", "--collect-only")[1]
    assert output.count("::") == 6 and "uart_timing" in output


def test_outputs_and_input_only_pins_are_protected(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(SOURCE)
    config = tmp_path / "target_boards.toml"
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))
    pytest.importorskip("usb")
    from test_equipments.ftdi.buses import GPIO
    from test_equipments.ftdi.hil import HILFTDIController
    from test_equipments.ftdi.mock.mock_ftdi import MockMPSSEChannel
    from test_equipments.ftdi.mpsse import MPSSESession

    start(tmp_path, "--collect-only")
    ftdi = HILFTDIController()
    ftdi.channels, ftdi._input_only = ("A", "B"), {"ADBUS2": "TDO", "BDBUS0": "used"}
    with pytest.raises(PermissionError, match="allow_outputs"):
        ftdi._check("FTDI GPIO", "A", 0)
    start(tmp_path, "--collect-only", ftdi="allow_outputs = true")
    ftdi._check("FTDI SPI", "A", 0x0B)
    with pytest.raises(PermissionError, match="input_only_pins"):
        ftdi._check("FTDI SPI", "B", 0x0B)
    gpio = GPIO(MPSSESession(MockMPSSEChannel()), ftdi._forbidden("A"))
    gpio.write(0, outputs=0xFFFB)
    with pytest.raises(PermissionError, match="input_only_pins"):
        gpio.write(0, outputs=0xFFFF)


def test_jtag_needs_a_channel_of_its_own(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(SOURCE)
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    pytest.importorskip("usb")
    from test_interfaces.jtag.hil.hil_chip_number import jtag_channel

    for channels in ("", '[equipment.ft2232.channels]\nA = ["jtag", "spi"]\nB = ["uart"]'):
        start(tmp_path, "--collect-only", ftdi="allow_outputs = true", devices="")
        (tmp_path / "test_equipments.ft2232.toml").write_text('[equipment.ft2232]\nusb_id = "0403:6010"\n' + channels)
        with pytest.raises(PermissionError, match="one channel for JTAG alone"):
            jtag_channel()
    (tmp_path / "test_equipments.ft2232.toml").write_text(
        '[equipment.ft2232]\nusb_id = "0403:6010"\n[equipment.ft2232.channels]\nA = ["jtag"]\nB = ["uart"]\n'
    )
    assert jtag_channel() == "A"  # without allow_outputs, which would also allow the other tests


def test_jtag_reports_which_read_has_no_answer(tmp_path):
    script = tmp_path / "check.py"
    script.write_text(f"""
import sys
sys.path.insert(0, {str(SOURCE)!r})
import pytest
from types import SimpleNamespace
from conftest import CTResultRecorder
from test_cases.test_jtag_chip_number import test_jtag_chip_number as check

def run(numbers):
    result = CTResultRecorder()
    try:
        check(SimpleNamespace(read_idcodes=lambda count: numbers), result)
    except AssertionError as exc:
        return str(exc), result.metrics
    return "", result.metrics

good, none = 0x4BA00477, 0xFFFFFFFF
assert run([good] * 10)[0] == ""
text, metrics = run([good, good, none] + [good] * 7)
assert "read [3] of 10" in text and (metrics["no_answer"], metrics["first_no_answer"]) == (1, 3), text
assert "no answer at all" in run([none] * 10)[0]
assert run([good] * 9 + [0x120034E5])[0] and run([0x4BA00476] * 10)[0]
""")
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr


def test_every_ftdi_chip_with_mpsse(monkeypatch):
    monkeypatch.syspath_prepend(SOURCE)
    from test_equipments.ftdi.mock import MockFTDIController

    for chip, channels, pins in (("FT2232H", "AB", 16), ("FT4232H", "AB", 8), ("FT232H", "A", 16)):
        ftdi = MockFTDIController(chip)
        ftdi.connect()
        assert ftdi.channels == tuple(f"{chip} {letter}" for letter in channels)
        last = ftdi.channels[-1]
        assert len(ftdi.pin_names(last)) == pins and ftdi.pin_names(last)[0] == f"{channels[-1]}DBUS0"
        assert ftdi.loopback(last, b"abc") == b"abc"
        with ftdi.gpio(last) as gpio:
            gpio.write(0x55, outputs=0xFF)
            assert gpio.read() == (0x55 if pins == 8 else 0xFF55)


def test_the_adapter_of_a_test_is_the_one_that_is_locked(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(SOURCE)
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    monkeypatch.delenv("EQUIPMENTS", raising=False)
    from main_mcp.config import load_tests
    from test_equipments.settings import instrument

    (tmp_path / "target_boards.toml").write_text(
        f'[folders]\nmcp = "{SOURCE.parent}"\n[target.BD-A]\nserial = "/dev/a"\nequipments = ["test_equipments.ft2232.toml"]\n'
        '[target.BD-B]\nserial = "/dev/b"\nequipments = ["test_equipments.ft4232.toml"]\n'
    )
    for name, number in (("ft2232", 6010), ("ft4232", 6011)):
        (tmp_path / f"test_equipments.{name}.toml").write_text(f'[equipment.{name}]\nusb_id = "0403:{number}"\n')
    (tmp_path / "test_equipments.digilent.toml").write_text('[equipment.scope]\ndigilent = "auto"\nusb_id = "0403:6014"\n')
    with pytest.raises(RuntimeError, match="not 2. With several"):
        instrument("ftdi")
    job = load_tests("CT-FTDI-001", "hil", "BD-B")
    monkeypatch.setenv("EQUIPMENTS", job.variables["EQUIPMENTS"])
    assert (job.device, job.uses, job.board) == ("BD-B", ["ft4232"], "BD-B")
    assert instrument("ftdi")[0] == "ft4232" and instrument("digilent")[0] == "scope"


def test_a_pipeline_never_tests_another_board(tmp_path, monkeypatch):
    """Two real boards: the one of the pipeline is reserved, the other one is not."""
    monkeypatch.syspath_prepend(SOURCE)
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    from test_equipments.settings import board_with

    (tmp_path / "target_boards.toml").write_text(
        f'[folders]\nmcp = "{tmp_path}"\n[devices.BD-A]\nserial = "/dev/a"\nopenocd = "BD-A.cfg"\nequipments = ["ft2232"]\n'
        '[devices.BD-B]\nserial = "/dev/b"\nesptool = "esp32s3"\n[devices.BD-Sim]\ntarget = "qemu-esp32"\n'
    )
    (tmp_path / "test_equipments.ft2232.toml").write_text('[equipment.ft2232]\nusb_id = "0403:6010"\n')
    monkeypatch.setenv("DEVICE", "BD-B")
    assert board_with("serial")[0] == "BD-B"
    with pytest.raises(PermissionError, match="BD-B has no openocd"):
        board_with("openocd")
    for device in ("", "BD-Sim"):  # a test alone, or after a virtual board: the board at the adapter
        monkeypatch.setenv("DEVICE", device)
        assert board_with("serial")[0] == board_with("openocd")[0] == "BD-A"


def test_an_analog_discovery_is_not_taken_for_an_ft232h(tmp_path, monkeypatch):
    from sub_mcp.equipment import usb

    for name, maker, number in (("1-1", "Digilent", "7"), ("1-2", "FTDI", "8")):
        (tmp_path / name).mkdir()
        for file, text in (("manufacturer", maker), ("busnum", "1"), ("devnum", number)):
            (tmp_path / name / file).write_text(text + "\n")
    monkeypatch.setattr(usb, "SYSFS", tmp_path)
    assert usb.digilent_addresses() == {(1, 7)}


def test_read_a_waveform_of_a_simulator():
    from sub_mcp.equipment.capture_vcd import read_vcd, vcd

    text = """$timescale 1ps $end
$scope module top $end $var wire 1 ! clk $end $var reg 4 " count [3:0] $end
$scope module part $end $var wire 1 ! clk_in $end $upscope $end $upscope $end
$enddefinitions $end
#0 $dumpvars x! bx " $end
#1500 1! b101 "
#2000 0!
"""
    assert read_vcd(text) == {"clk": [(0, "x"), (1.5, 1), (2, 0)], "count": [(0, "x"), (1.5, 5)]}
    assert read_vcd(vcd([("D0", [0, 1, 1])], 1e6, digital=True)) == {"D0": [(0, 0), (1000, 1)]}


def test_unknown_and_not_driven_are_not_low(tmp_path, monkeypatch):
    from sub_mcp.build import rtl_simulation

    monkeypatch.setattr(rtl_simulation, "load_result_dir", lambda: tmp_path)
    path = tmp_path / "NoBoard" / "captures" / "a.vcd"
    path.parent.mkdir(parents=True)
    header = "$timescale 1ns $end $scope module top $end $var wire 1 ! a $end $var wire 2 # bus [1:0] $end $upscope $end $enddefinitions $end\n"
    path.write_text(header + "#0 0! bz #\n#10 X! b1x #\n#20 1! b10 #\n#30 Z! bZ #\n#40 0! bz1 #\n#50\n")
    result = rtl_simulation.waveform(str(path), [], 0, None, 200)
    assert [change["value"] for change in result["signals"]["a"]] == [0, "x", 1, "z", 0]
    assert [change["value"] for change in result["signals"]["bus"]] == ["z", "x", 2, "z", "x"]
    svg = Path(result["svg"]).read_text(encoding="utf-8")
    # 50 ns are 804 points wide from 72, low is at y=74, and high at y=60
    assert 'd="M72.0 74H232.8M393.6 60H554.4M715.2 74H876.0"' in svg  # only the parts with 0 and 1
    assert svg.count("<rect") == 2 and '<rect x="232.8" y="60" width="160.8" height="14"' in svg and ">X</text>" in svg
    assert 'd="M554.4 67.0h160.8"' in svg and svg.count("stroke-dasharray") == 1 and ">Z</text>" in svg
    later = rtl_simulation.waveform(str(path), ["a"], 12, 18, 200)
    assert later["signals"]["a"] == [{"time_ns": 12, "value": "x"}] and 'stroke="#257de0"' not in Path(later["svg"]).read_text(encoding="utf-8")
