"""The measure command uses the board actions under an instrument lock."""

from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry
from main_mcp.locks import DeviceBusy
from sub_mcp.boards import devices
from sub_mcp.equipment import measure


@pytest.fixture
def command(monkeypatch):
    instruments = {
        "scope": DeviceEntry("Oscilloscope", None, None, 115200, None, digilent="auto"),
        "analyzer": DeviceEntry("Logic analyzer", None, None, 115200, None, logic2="fake"),
        "supply": DeviceEntry("Supply", None, None, 115200, None, scpi="fake"),
        "meter": DeviceEntry("Meter", None, None, 115200, None, scpi="fake", query="MEAS:VOLT:DC?"),
        "adapter": DeviceEntry("Adapter", None, None, 115200, None),
    }
    calls, answers = [], {
        "measure_voltage": {"volts": 3.3, "minimum": 3.2, "maximum": 3.4, "out_of_range": False},
        "measure_current": 0.25,
        "measure_value": 4.2,
        "capture_waveform": {
            "sample_rate": 1e6, "samples": 8000, "svg": "wave.svg", "file": "wave.csv", "vcd": "wave.vcd",
            "channels": [{"channel": 2, "mean": 1, "minimum": 0, "maximum": 2, "frequency_hz": 100, "out_of_range": False}],
        },
        "capture_logic": {
            "seconds": 0.01, "sample_rate": 1e6, "values": {"D0_edges": 2, "D0_first_edge": 0.001, "D0_hertz": 200},
            "svg": "logic.svg", "vcd": "logic.vcd",
        },
    }  # fmt: skip

    def job(name, action, **arguments):
        calls.append(("job", name, action, arguments))
        answer = answers[action]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def run(*arguments, typed=(), tty=False):
        lines = iter(typed)
        monkeypatch.setattr(measure.sys, "stdin", SimpleNamespace(isatty=lambda: tty, readline=lambda: next(lines)))
        monkeypatch.setattr(measure.sys, "argv", ["measure", *arguments])
        return measure.main()

    monkeypatch.setattr(measure, "load_config", lambda: SimpleNamespace(devices=instruments))
    monkeypatch.setattr(measure, "lock_for", lambda *args: calls.append(("lock", *args)))
    monkeypatch.setattr(measure, "locks", SimpleNamespace(release=lambda name: calls.append(("release", name))))
    monkeypatch.setattr(measure, "board_job", job)
    monkeypatch.setattr(devices, "board_job", job)
    return SimpleNamespace(run=run, calls=calls, answers=answers)


def test_choose_an_instrument_and_its_measurement(command, capsys):
    assert command.run(typed=("2\n", "1\n"), tty=True) == 0
    text = capsys.readouterr().out
    assert "adapter" not in text and text.count("Number: ") == 2
    assert text.split("What should analyzer measure?")[1].startswith("\n\n  1  logic\n")
    assert command.calls == [
        ("lock", "analyzer", "lnxdev-cli", "measure", 120),
        ("job", "analyzer", "capture_logic", {"digital": [0], "analog": [], "seconds": None}),
        ("release", "analyzer"),
    ]


def test_missing_arguments_do_not_prompt_without_a_terminal(command, capsys):
    for arguments, missing in (((), "NAME"), (("scope",), "WHAT")):
        assert command.run(*arguments) == 1
        output = capsys.readouterr()
        assert f"Missing {missing}" in output.err and not output.out
    assert not command.calls


def test_bad_choices_do_not_take_the_lock(command, capsys):
    assert command.run("analyzer", "voltage") == 1
    assert "Choose from logic" in capsys.readouterr().err
    assert command.run("scope", typed=("9\n",), tty=True) == 1
    assert "Nothing is chosen" in capsys.readouterr().err
    assert not command.calls


def test_voltage_current_and_meter_value_have_units(command, capsys):
    assert command.run("scope", "voltage", "-c", "2") == 0
    assert command.run("supply", "current") == 0
    assert command.run("meter", "value") == 0
    assert command.calls[1] == ("job", "scope", "measure_voltage", {"channel": 2})
    assert capsys.readouterr().out.splitlines() == [
        "Voltage: 3.3 V", "Minimum: 3.2 V", "Maximum: 3.4 V", "Current: 0.25 A", "Value: 4.2 V",
    ]


def test_wave_and_logic_print_paths_and_pass_recording_options(command, capsys):
    assert command.run("scope", "wave", "-c", "2", "-c", "1", "-t", "0", "--edge", "falling") == 0
    assert command.calls[1][3] == {
        "channels": [2, 1], "sample_rate": 1e6, "samples": 8000, "range_volts": 50,
        "trigger": {"channel": 2, "level": 0, "edge": "falling", "timeout_seconds": 5},
    }
    assert capsys.readouterr().out.splitlines()[-3:] == ["wave.svg", "wave.csv", "wave.vcd"]
    assert command.run("scope", "logic", "-c", "0", "-c", "3", "--seconds", "0.01") == 0
    assert command.calls[-2][3] == {"digital": [0, 3], "analog": [], "seconds": 0.01}
    assert capsys.readouterr().out.splitlines()[-5:] == [
        "D0_edges: 2 edges", "D0_first_edge: 0.001 s", "D0_hertz: 200 Hz", "logic.svg", "logic.vcd",
    ]


def test_wave_checks_stop_the_recording(command, capsys):
    assert command.run("scope", "wave", "-c", "1", "-c", "1") == 1
    assert "Name each channel once" in capsys.readouterr().err
    assert command.run("scope", "wave", "-r", "100") == 1
    assert "at most 15 seconds" in capsys.readouterr().err
    with pytest.raises(ToolError, match="trigger_channel must be one of channels"):
        devices.record_waveform("scope", [1], 1e6, 8000, 50, trigger_level=0, trigger_channel=2)
    assert all(call[0] != "job" for call in command.calls)


def test_failed_measurement_releases_the_instrument(command, capsys):
    command.answers["measure_value"] = ToolError("The meter did not answer.")
    assert command.run("meter", "value") == 1
    assert command.calls[-1] == ("release", "meter")
    assert "The meter did not answer." in capsys.readouterr().err


def test_busy_instrument_reports_the_holder(command, monkeypatch, capsys):
    def busy(*args):
        raise DeviceBusy("scope is in use by test-runner.")

    monkeypatch.setattr(measure, "lock_for", busy)
    assert command.run("scope", "voltage") == 1
    assert "test-runner" in capsys.readouterr().err
    assert not command.calls
