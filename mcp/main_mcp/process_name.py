"""The name of our processes in ps, top, and htop: lnxdev-main_mcp instead of the path of a Python program."""

import sys
from pathlib import Path

from setproctitle import setproctitle

CLI = "lnxdev-cli"
OLD_COMMANDS = {  # a later release removes them
    "lnxdev-pipeline": CLI, "lnxdev-board-test": CLI, "lnxdev-config": f"{CLI} config", "lnxdev-patch": f"{CLI} patch",
    "lnxdev-report": f"{CLI} report", "lnxdev-thermal": f"{CLI} thermal", "lnxdev-pcb-order": f"{CLI} pcb-order",
    "lnxdev-mcp-pr": f"{CLI} pr",
}  # fmt: skip


def program(name: str) -> str:
    """Return the name for the help and the errors of a command: that of lnxdev-cli if it was started with it."""
    return sys.argv[0] if sys.argv[0].startswith(CLI) else name


def tell_new_name(old: str, new: str) -> None:
    print(f"{old} is now {new}. A later release removes the old name.", file=sys.stderr, flush=True)


def show_command() -> None:
    """Show a command without the paths: lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001."""
    name = Path(sys.argv[0]).name
    setproctitle(" ".join([name, *sys.argv[1:]]))
    if name in OLD_COMMANDS:
        tell_new_name(name, OLD_COMMANDS[name])


def run_pytest() -> int:
    """The command lnxdev-pytest: the Pytest of the installed server."""
    import pytest

    show_command()
    return pytest.console_main()


def show_mcp(name: str) -> None:
    """Show main_mcp, or agent_mcp for the connection of one AI agent."""
    setproctitle(f"lnxdev-{name}")


def show_sub_mcp() -> None:
    """Show a Sub MCP with the name of its folder, and with its device if it has one: lnxdev-sub_mcp_boards BD-Sim_1."""
    folder = Path(sys.argv[0]).parent.name
    setproctitle(" ".join([f"lnxdev-sub_mcp_{folder}", *sys.argv[2:]]))  # the first argument is the socket
