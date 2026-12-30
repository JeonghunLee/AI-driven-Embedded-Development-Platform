"""The tests of boards in mcp/pytest: their fixtures, modes, and results."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).parents[1] / "pytest"
CASE = "test_cases/test_fixture_001_uart_timing.py"


@pytest.fixture
def run(tmp_path):
    folder = tmp_path / "pytest"
    shutil.copytree(SOURCE, folder, ignore=shutil.ignore_patterns("__pycache__"))
    for path in [*folder.glob("test_cases/test_*.py"), *folder.glob("fixtures/fixture_*.py")]:
        if "fixture_001" not in path.name:  # the other tests are in test_board_tests.py
            path.unlink()

    def _run(*arguments, **environment):
        # As in a pipeline: from another directory, here with settings of another pytest.
        (tmp_path / "project").mkdir(exist_ok=True)
        (tmp_path / "project" / "pytest.ini").write_text("[pytest]\naddopts = --does-not-exist\n")
        command = [sys.executable, "-m", "pytest", str(folder), *arguments]
        clean = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST")}
        process = subprocess.run(
            command, cwd=tmp_path / "project", env={**clean, **environment}, capture_output=True, text=True, timeout=60
        )
        return process.returncode, process.stdout + process.stderr

    return folder, _run


def change(path, old, new):
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


def test_mock_and_result(run, tmp_path):
    _, start = run
    (tmp_path / "run").mkdir()
    code, output = start("--test-id", "CT-UART-*", RUN_PREFIX=str(tmp_path / "run-001"))
    assert code == 0 and "PASS CT-UART-001 MOCK" in output, output
    result = json.loads((tmp_path / "run-001-test-CT-UART-001.json").read_text())
    assert (result["status"], result["mode"], result["equipments"]) == ("PASS", "mock", ["Saleae"])
    assert f"jitter {result['metrics']['jitter']}" in output
    log = (tmp_path / "run-001-test-CT-UART-001.log").read_text()
    assert log.startswith("CT-UART-001, mock: PASS after ") and f"jitter = {result['metrics']['jitter']}" in log and "output" not in result
    assert "What it checks: Data and bit timing of a UART" in log and "What happened, in seconds" in log and "MockUARTInterface.write(" in log


def test_the_log_has_what_a_tool_has_found(tmp_path):
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_cases", "--fixture-mode", "mock", "--test-id", "CT-TOOL-STRACE-001,CT-TOOL-MEMCHECK-001"]
    done = subprocess.run(command, cwd=Path(__file__).parents[1] / "pytest", env=os.environ | {"RUN_PREFIX": str(tmp_path / "run-001")}, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr
    log = (tmp_path / "run-001-test-CT-TOOL-STRACE-001.log").read_text()
    assert "Tools: strace\n" in log and log.count("--- What strace has found ---\n% time") == 1 and "100           write" in log
    assert json.loads((tmp_path / "run-001-test-CT-TOOL-STRACE-001.json").read_text())["tools"] == ["strace"]  # not all of the fixture
    log = (tmp_path / "run-001-test-CT-TOOL-MEMCHECK-001.log").read_text()
    assert "--- What memcheck has found ---" in log and "--- What memcheck, with the mistake leak made on purpose, has found ---\n1,000 bytes" in log


def test_failure_with_sub_test(run, tmp_path):
    folder, start = run
    change(folder / CASE, "    uart = fixture_001.uart\n", """    uart = fixture_001.uart
    with ct_result.sub_test("first", "<svg/>"):
        pass
    with ct_result.sub_test("second"):
        assert False
""")
    (tmp_path / "run").mkdir()
    code, output = start(RUN_PREFIX=str(tmp_path / "run-001"))
    assert code == 1 and "FAIL CT-UART-001 MOCK" in output, output
    result = json.loads((tmp_path / "run-001-test-CT-UART-001.json").read_text())
    assert [(entry["name"], entry["status"]) for entry in result["sub_tests"]] == [("first", "PASS"), ("second", "FAIL")]
    assert (tmp_path / result["sub_tests"][0]["capture"]).read_text() == "<svg/>"
    log = (tmp_path / "run-001-test-CT-UART-001.log").read_text()
    assert "PASS first\nFAIL second\n" in log and "--- Why it has failed ---" in log and "assert False" in log
    (tmp_path / "run-002-test-CT-UART-001.log").write_text("the output of a step with this name")
    start(RUN_PREFIX=str(tmp_path / "run-002"))
    assert (tmp_path / "run-002-test-CT-UART-001.log").read_text() == "the output of a step with this name"


def test_real_hardware_is_never_replaced_by_mock(run):
    folder, start = run
    code, output = start("--fixture-mode", "hil")
    assert code == 4 and "has no hil mode" in output
    settings = folder.parent / "target_boards.toml"
    settings.write_text(f'[folders]\nmcp = "{folder.parent}"\n[target.BD-T]\nserial = "/dev/none"\n')
    fixture = folder / "fixtures" / "fixture_001_uart_saleae.py"
    change(fixture, '"hil": {"enabled": False}', '"hil": {"enabled": True}')
    change(fixture, "    uart = MockUARTInterface()", "    assert mode == 'mock', 'selected ' + mode\n    uart = MockUARTInterface()")
    assert start("--fixture-mode", "mock")[0] == 0
    code, output = start("--fixture-mode", "hil", LNXDEV_MCP_CONFIG=str(settings))
    assert code == 4 and "NoBoard has no channel IF-TA-UART" in output, output
    code, output = start("--fixture-mode", "hil", "--board", "BD-T", LNXDEV_MCP_CONFIG=str(settings))
    assert code == 1 and "selected hil" in output, output


@pytest.mark.parametrize(
    "file, old, new, message",
    [
        (CASE, 'category="timing"', 'category=""', "needs category"),
        (CASE, 'fixture_id="FIXTURE-001"', 'fixture_id="FIXTURE-002"', "not in fixtures/"),
        (CASE, 'fixture_id="FIXTURE-001"', 'wiring=""', "either fixture_id"),
        (CASE, 'fixture_id="FIXTURE-001"', 'fixture_id="FIXTURE-001", profiler="perf"', "either fixture_id"),
        (CASE, 'fixture_id="FIXTURE-001"', 'profiler="iperf3"', "has no fixture"),
        (CASE, 'fixture_id="FIXTURE-001"', 'equipment="iperf3"', "not in single_parts.py"),
        (CASE, 'fixture_mode="mock"', 'fixture_mode="none"', "mock or hil"),
        ("fixtures/fixture_001_uart_saleae.py", '"FIXTURE-001"', '"FIXTURE-009"', "FIXTURE_META"),
        ("fixtures/fixture_001_uart_saleae.py", '"equipments": ["Saleae"]', '"equipments": []', "two or more functions"),
    ],
)
def test_mistakes_stop_before_the_first_test(run, file, old, new, message):
    folder, start = run
    change(folder / file, old, new)
    code, output = start()
    assert code == 4 and message in output, output


def test_names_and_ids(run):
    folder, start = run
    assert start("--test-id", "CT-NONE-1")[0] == 4
    shutil.copy(folder / CASE, folder / "test_cases" / "test_fixture_001_copy.py")
    code, output = start()
    assert code == 4 and "used twice" in output
    (folder / "test_cases" / "test_fixture_001_copy.py").rename(folder / "test_cases" / "test_fixture_002_copy.py")
    (folder / CASE).unlink()
    code, output = start()
    assert code == 4 and "same number" in output


def test_usb_and_jtag_interfaces(run):
    folder, start = run
    (folder / "test_cases" / "test_usb.py").write_text("""
import pytest
from fixtures.compose import connected
from test_interfaces.jtag import HILJTAGInterface, MockJTAGInterface
from test_interfaces.usb import HILUSBInterface, MockUSBInterface


def test_mock():
    usb = MockUSBInterface(endpoint=2, max_packet_size=64)
    with pytest.raises(RuntimeError, match="not connected"):
        usb.write(b"x")
    with connected(usb):
        assert usb.write(bytes(65)) == 65
        assert usb.read(60) + usb.read() == bytes(65)
    assert (usb.transfers[0].endpoint, usb.transfers[0].packet_count) == (2, 2)


def test_mock_jtag():
    with connected(jtag := MockJTAGInterface()):
        assert jtag.write(b"abc") == 3 and jtag.read(1) + jtag.read() == b"abc"


@pytest.mark.parametrize("interface", [HILUSBInterface, HILJTAGInterface])
def test_hil_uses_only_what_it_is_given(interface):
    calls = []
    usb = interface(lambda: calls.append("open"), lambda: calls.append("close"), lambda size: b"ok", len)
    with connected(usb):
        assert (usb.write(b"abc"), usb.read()) == (3, b"ok")
    assert calls == ["open", "close"]
""")
    code, output = start("-k", "test_usb")
    assert code == 0 and "4 passed" in output, output


def test_record_of_a_test(monkeypatch):
    """The log has every call and all serial data, nothing private, and never changes a result."""
    monkeypatch.syspath_prepend(SOURCE)
    import test_record

    class Port:
        def __init__(self):
            self.answers = [b"tick 1\r\nti", b"ck 2\r\n", b"\x00\xff", b""]

        def read(self, size):
            return self.answers.pop(0)

        def write(self, data):
            return 2

    class Part:
        def ask(self, serial_number):
            endless = []
            endless += [endless, endless]  # each step has twice as many: without a limit, this never ends
            return self.other() + [endless]

        def other(self):
            return ["SECRET"]

        def fail(self):
            raise ValueError("no answer")

    silent = test_record.begin()
    test_record.note_silence()
    assert "the board has printed nothing" in list(silent.actions)[-1]
    record, part = test_record.begin(), Part()
    port = test_record.LoggedPort(Port())
    with test_record.watched(part):
        assert len(part.ask(serial_number="SECRET-1")) == 2
        with pytest.raises(ValueError):
            part.fail()
        port.write(b"abc")
        assert [port.read(9) for _ in range(4)][-1] == b""
    test_record.end()
    part.ask(1)  # not watched any more
    actions, serial = "\n".join(record.actions), "\n".join(record.serial_lines())
    assert test_record.show([[[[[1]]]]]) == "[[[[...]]]]" and test_record.show({"a": [1, "b"]}) == "{a: [1, 'b']}"
    assert "SECRET-1" not in actions and "Part.other" not in actions and "ValueError: no answer" in actions and actions.count("Part.ask") == 1
    assert [line.split(" s  ", 1)[1] for line in serial.split("\n")] == ["TX  ab", "RX  tick 1", "RX  tick 2", "RX  00 ff"]
