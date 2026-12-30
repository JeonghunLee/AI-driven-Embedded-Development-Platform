"""Patches are chosen by their project or board: nobody has to know a PATCH_ID."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from pipeline_runner import patch_cli

NAMES = {"PT-UART-001": ("esp32", "verified"), "PT-UART-002": ("esp32", "proposed"), "PT-UART-003": ("esp32", "proposed"), "PT-UART-004": ("hello", "proposed")}


@pytest.fixture
def terminal(monkeypatch):
    """Run the command with typed answers, and return its exit code, the approved patches, and those that were applied."""
    patches = [SimpleNamespace(patch_id=name, project=project, state=state, bug_id="BG-UART-001", issue=None, merged_into="", summary=f"summary {name}") for name, (project, state) in NAMES.items()]
    records = SimpleNamespace(patches=lambda: patches, patch=lambda name: next(patch for patch in patches if patch.patch_id == name))
    folders = {"BD-A": [Path("/x/esp32")], "BD-B": [Path("/x/hello")], "BD-C": []}
    monkeypatch.setattr(patch_cli, "open_records", lambda: records)
    monkeypatch.setattr(patch_cli, "load_config", lambda: SimpleNamespace(devices=dict.fromkeys(folders)))
    monkeypatch.setattr(patch_cli, "is_board", lambda entry: True)
    monkeypatch.setattr(patch_cli, "sources_of_board", folders.get)
    monkeypatch.setattr(patch_cli, "load_patches_config", lambda: SimpleNamespace(approval_issue="ask", approval_local="ask"))
    monkeypatch.setattr(patch_cli, "start_command", lambda command: command())

    def run(*arguments, typed=(), tty=True):
        answers, asked, applied = iter(typed), [], []

        def approve(_, name):
            asked.append(name)
            if next(answers) != "y":
                raise ToolError("Not approved.")
            return f"{name} is approved."

        monkeypatch.setattr(patch_cli.sys, "stdin", SimpleNamespace(isatty=lambda: tty, readline=lambda: next(answers)))
        monkeypatch.setattr(patch_cli, "approve", approve)
        monkeypatch.setattr(patch_cli, "apply_all", lambda _, names, publish: applied.extend(names) or 0)
        monkeypatch.setattr(patch_cli.sys, "argv", ["patch", *arguments])
        return patch_cli.main(), asked, applied

    return run


def test_a_project_is_chosen_by_its_number(terminal, capsys):
    assert terminal("approve", typed=["1\n", "y", "n"]) == (0, ["PT-UART-002", "PT-UART-003"], ["PT-UART-002"])  # n is an answer, not a failure
    text = capsys.readouterr().out
    assert "BD-A" in text and "2 patches wait for you" in text and "1 patch waits for you" in text


@pytest.mark.parametrize("answer", ["", "\n", "0", "3", "x"])
def test_without_a_number_nothing_is_approved(terminal, answer):
    assert terminal("approve", typed=[answer]) == (1, [], [])


def test_a_board_or_project_stands_for_its_patches(terminal):
    assert terminal("approve", "BD-A", typed=["y", "y"])[2] == ["PT-UART-002", "PT-UART-003"]
    assert terminal("approve", "hello", typed=["y"])[2] == ["PT-UART-004"]
    assert terminal("approve", "BD-C") == (0, [], [])
    assert terminal("approve", "BD-Unknown") == (1, [], [])
    assert terminal("approve", "PT-UART-004", typed=["n"]) == (1, ["PT-UART-004"], [])  # named by itself: it is missing


def test_only_a_person_in_a_terminal_approves(terminal, capsys):
    for names in ([], ["BD-A"], ["PT-UART-002"]):
        assert terminal("approve", *names, tty=False) == (1, [], [])
    assert "Only a person can approve a patch" in capsys.readouterr().err


def test_the_lists_of_all_and_of_one_target(terminal, capsys, monkeypatch):
    monkeypatch.setattr(patch_cli, "merged_by_hand", lambda _: [])

    def listed(*arguments, **more):
        assert terminal("list", *arguments, **more)[0] == 0
        text = capsys.readouterr().out
        return [name for name in NAMES if name in text]

    assert listed() == ["PT-UART-002", "PT-UART-003", "PT-UART-004"]
    assert listed("--all") == list(NAMES)
    assert listed("--target", typed=["2"]) == ["PT-UART-004"]
    assert listed("BD-A") == listed("esp32") == ["PT-UART-001", "PT-UART-002", "PT-UART-003"]
