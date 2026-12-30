"""Read kernel data through fakes without hardware or network access."""

from types import SimpleNamespace

import pytest

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.locks import DeviceBusy
from sub_mcp.cli import kernel


@pytest.fixture
def cli(monkeypatch):
    calls = []
    fake = SimpleNamespace(calls=calls, data=[], lock_error=None, read_error=None)

    def lock(*args):
        calls.append(("lock", *args))
        if fake.lock_error:
            raise fake.lock_error

    def read(*args):
        calls.append(args)
        if fake.read_error:
            raise fake.read_error
        return fake.data

    def run(*args):
        monkeypatch.setattr(kernel.sys, "argv", ["kernel", *args])
        return kernel.main()

    monkeypatch.setattr(kernel, "lock_for", lock)
    monkeypatch.setattr(kernel, "locks", SimpleNamespace(release=lambda board: calls.append(("release", board))))
    monkeypatch.setattr(kernel, "profiling_job", read)
    monkeypatch.setattr(kernel, "board_job", read)
    fake.run = run
    return fake


def test_server_shows_newest_warnings_and_counts_older_messages(cli, capsys):
    cli.data = [
        {"seconds": 1.0, "level": "err", "text": "old error"},
        {"seconds": 2.0, "level": "warn", "text": "new warning"},
        {"seconds": 3.0, "level": "info", "text": "routine message"},
    ]
    assert cli.run("-n", "1") == 0
    assert cli.calls == [("kernel_log",)]
    assert capsys.readouterr().out.splitlines() == [
        "2.000000  warn  new warning",
        "Older messages not shown: 1",
    ]


def test_board_messages_use_the_requested_level_and_release_the_board(cli, capsys):
    cli.data = [{"seconds": 5.0, "level": "info", "text": "driver loaded"}]
    assert cli.run("BD-A", "--level", "info") == 0
    assert cli.calls == [
        ("lock", "BD-A", "lnxdev-cli", "read the kernel log", 120),
        ("BD-A", "kernel_log"),
        ("release", "BD-A"),
    ]
    assert capsys.readouterr().out == "5.000000  info  driver loaded\n"


def test_state_shows_values_with_units_and_usb(cli, capsys):
    cli.data = (
        "==> /proc/uptime\n120.0 0\n"
        "==> /proc/loadavg\n0.25 0 0\n"
        "==> /proc/meminfo\nMemTotal: 100 kB\nMemAvailable: 4 kB\n"
        "==> /sys/class/thermal/thermal_zone0/temp\n45000\n"
        "==> /sys/bus/usb/devices/1-1/product\nUSB probe\n"
    )
    assert cli.run("--state") == 0
    assert cli.calls == [("kernel_state",)]
    text = capsys.readouterr().out
    assert "Uptime: 120 s" in text and "Load (1 min): 0.25" in text
    assert "Memory available: 4%" in text and "Temperature (thermal_zone0): 45 °C" in text
    assert "USB: USB probe" in text and "Warning: Only 4% of the memory is free" in text


def test_empty_messages_and_state_are_reported(cli, capsys):
    assert cli.run() == 0
    assert capsys.readouterr().out == "No kernel messages found.\n"
    cli.data = ""
    assert cli.run("--state") == 0
    assert capsys.readouterr().out == "No kernel state found.\n"


def test_busy_error_names_the_holder_without_releasing(cli, capsys):
    cli.lock_error = DeviceBusy("BD-A is held by analyst for checking UART.")
    assert cli.run("BD-A") == 1
    assert cli.calls == [("lock", "BD-A", "lnxdev-cli", "read the kernel log", 120)]
    assert capsys.readouterr().err == f"{cli.lock_error}\n"


def test_read_error_still_releases_the_board(cli, capsys):
    cli.read_error = ToolError("Cannot read /proc.")
    assert cli.run("BD-A", "--state") == 1
    assert cli.calls[-2:] == [("BD-A", "kernel_state"), ("release", "BD-A")]
    assert capsys.readouterr().err == "Cannot read /proc.\n"


def test_a_bad_limit_does_not_read_the_kernel(cli, capsys):
    assert cli.run("--limit", "0") == 1
    assert "--limit" in capsys.readouterr().err
    assert cli.calls == []
