"""lnxdev-cli: one command for people, which finds out from the ID what it has to start."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from main_mcp import process_name
from main_mcp.locks import DeviceBusy, when_free
from sub_mcp.cli import cli, install_tools, service
from sub_mcp.cli.cli_mcp import describe_busy


@pytest.fixture
def started(monkeypatch):
    found = []
    monkeypatch.setattr(cli, "_start", lambda module, name, arguments: found.append((module, name, arguments)) or 0)
    monkeypatch.setattr("main_mcp.config.load_test_groups", lambda: {"night": ["CT-UART-*"]})

    def run(*arguments):
        found.clear()
        monkeypatch.setattr(sys, "argv", ["/x/bin/lnxdev-cli", *arguments])
        return cli.main(), list(found)

    return run


@pytest.mark.parametrize(
    ("name", "module"),
    [("PL-Sim_1-CI-CD-CT-MULTI-Hello-001", cli.PIPELINES), ("CI-HELLO-001", cli.PIPELINES), ("CD-ESP32-001@6a48ae7", cli.PIPELINES),
     ("CT-UART-*", cli.TESTS), ("DV-ERC-001", cli.TESTS), ("HW-PCB-FILTER-001", cli.TESTS), ("night", cli.TESTS)],
)  # fmt: skip
def test_the_id_says_what_runs(started, name, module):
    assert started("run", name, "--repeat", "3") == (0, [(module, "lnxdev-cli", ["run", name, "--repeat", "3"])])


def test_other_actions(started, capsys):
    assert started("status")[1] == [(cli.MAIN_MCP, "lnxdev-cli", ["status"])]
    assert started("use", "BD-A", "make")[1] == [(cli.MAIN_MCP, "lnxdev-cli", ["use", "BD-A", "make"])]
    assert started("patch", "approve", "PT-A-001")[1] == [("pipeline_runner.patch_cli", "lnxdev-cli patch", ["approve", "PT-A-001"])]
    assert [module for module, *_ in started("list")[1]] == [cli.PIPELINES, cli.TESTS]
    assert started("run", "--repeat", "3") == (2, []) and "First the ID" in capsys.readouterr().err
    assert started("serve") == (2, []) and "Unknown: serve" in capsys.readouterr().err  # only systemd does this


def test_every_action_exists(monkeypatch, capsys):
    for action in cli.OTHERS:
        monkeypatch.setattr(sys, "argv", ["lnxdev-cli", action, "--help"])
        with pytest.raises(SystemExit) as ended:
            cli.main()
        assert not ended.value.code and f"usage: lnxdev-cli {action}" in capsys.readouterr().out


def test_an_old_command_names_the_new_one(monkeypatch, capsys):
    monkeypatch.setattr(process_name, "setproctitle", lambda _: None)
    monkeypatch.setattr(sys, "argv", ["/x/bin/lnxdev-patch", "list"])
    process_name.show_command()
    assert "lnxdev-patch is now lnxdev-cli patch" in capsys.readouterr().err


def test_busy_is_clear():
    text = describe_busy(DeviceBusy("BD-A is locked", "BD-A", "codex", "debug", "2026-01-15 10:00:00"))
    assert text.splitlines() == [
        "IN USE BY ANOTHER JOB: nothing more was started",
        "  In use   BD-A", "  Used by  codex", "  For      debug", "  Since    2026-01-15 10:00:00",
        "  To wait  add --wait 600, in seconds", "  See all  lnxdev-cli status",
    ]  # fmt: skip
    waited = describe_busy(DeviceBusy("the reason"), 600)
    assert "after 600 s" in waited and "Reason   the reason" in waited and "To wait" not in waited


def test_a_new_reason_is_told(monkeypatch):
    monkeypatch.setattr("main_mcp.locks.TELL_SECONDS", 0)
    monkeypatch.setattr("main_mcp.locks.time.sleep", lambda _: None)
    monkeypatch.setattr("main_mcp.locks.main_client", lambda: type("Main", (), {"leave": lambda *_: None})())
    reasons, told = iter(["used by a", "used by a", "used by b"]), []

    def action():
        if reason := next(reasons, None):
            raise DeviceBusy(reason)
        return "done"

    assert when_free(action, 60, told.append) == "done" and told == ["Waiting: used by a", "Waiting: used by b"]


def test_install_tools(monkeypatch, tmp_path, capsys):
    ran = []
    (tmp_path / "mcp/tools").mkdir(parents=True)
    monkeypatch.setattr(install_tools, "load_tools_dir", lambda: tmp_path / "mcp/tools")
    monkeypatch.setattr(install_tools.subprocess, "run", lambda command, env: ran.append((command, env["WORKSPACE"])) or SimpleNamespace(returncode=0))

    def install(*names):
        monkeypatch.setattr(sys, "argv", ["lnxdev-cli", "install", *names])
        return cli.main()

    assert install() == 0 and "esp-idf" in capsys.readouterr().out and not ran
    assert install("boards", "esp-idf", "wifi-sniffer", "linux-board", "copper") == 0
    assert [[Path(part).name for part in command[1:]] for command, _ in ran] == [["setup_esp_idf.sh", tmp_path.name], ["setup_wifi_sniffer.sh"], ["setup_linux_board.py", tmp_path.name], ["setup_pcb_tools.sh", "copper", "boards"]]
    assert {workspace for _, workspace in ran} == {str(tmp_path)} and all(Path(command[1]).is_file() for command, _ in ran)
    with pytest.raises(SystemExit):
        install("other")
    script = (install_tools.scripts() / install_tools.PCB).read_text()
    assert all(f"\n{name}() {{" in script for name, (file, _) in install_tools.TOOLS.items() if file == install_tools.PCB)


def test_a_restart_interrupts_nobody(monkeypatch, capsys):
    ran, claims = [], [SimpleNamespace(resource="BD-A", agent="codex", purpose="debug")]
    monkeypatch.setattr(service, "main_client", lambda: SimpleNamespace(status=lambda: claims))
    monkeypatch.setattr(service.subprocess, "run", lambda command, **_: ran.append(command) or SimpleNamespace(returncode=0))

    def server(*arguments):
        monkeypatch.setattr(sys, "argv", ["lnxdev-cli", "server", *arguments])
        return cli.main()

    assert server("restart") == 2 and not ran and "BD-A: codex for 'debug'" in capsys.readouterr().err
    claims.clear()
    assert server("restart") == 0 and ran[0][-2:] == ("restart", "lnxdev-main_mcp")
    assert server("log", "-n", "7") == 0 and "7" in ran[-1] and server("state") == 0 and "status" in ran[-1]
