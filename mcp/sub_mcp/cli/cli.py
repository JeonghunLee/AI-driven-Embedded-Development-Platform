"""lnxdev-cli: the one command of this server for people. AI agents use the MCP tools instead.

  list                     pipelines, CI_IDs, CD_IDs, and tests
  run ID [options]         run a PL-, CI-, CD-, CT-, DV-, or HW-ID; the first two letters say what it is
  status                   what is in use, by whom, and the latest results
  use DEVICE COMMAND       reserve a board, an instrument, or a project while a command runs
  debug BOARD [ELF]        connect GDB with a board; Run and Debug in VS Code starts it
  config [options]         settings of connected devices, and the checklist
  install [NAME ...]       programs that Ubuntu does not have, such as ESP-IDF, the PCB tools, and the reference boards
  docker [ACTION]          images that build the projects: status, build, use, new, or clean
  server ACTION            state, restart, or log of the Main MCP
  project ACTION           put the source of the target board into Git: state, init, or clone
  issues                   look for new GitHub issues now, instead of waiting for cron
  bug [ACTION]             show the bugs of the target source, or record one after a failed test
  patch ACTION             show, propose, approve, merge, or reject patches
  report FORMAT [RUN_ID]   a report as HTML or Word
  publish [RUN_ID ...]     send stored results to GitHub; without RUN_ID, show which are missing there
  log [RUN_ID] [FILE]      stored files of a job: build, flash, test, UART, and kernel
  kernel [BOARD]           kernel messages, or the state of /proc and /sys, of this server or of a board with Linux
  measure [NAME] [WHAT]    voltage, current, waveform, or digital signals of an instrument
  outputs [NAME]           allow an instrument to drive its pins, or switch that off again
  thermal IMAGE            temperatures of a thermal image
  model [--check, --fix, --try]  does the GPU calculate the local LLM, and which model fits this server
  ai-log [ID]              what the local LLM and Codex were asked, and what they answered
  pr [options]             pull request, written by the local LLM
  pcb-order ACTION         price and shopping cart of a PCB manufacturer

lnxdev-cli <name> --help shows the options, for example lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001 --help.
Commands come after all AI agents and GitHub issues.
"""

import sys
from collections.abc import Callable
from importlib import import_module

NAME = "lnxdev-cli"
WRONG = 2
OTHERS = {  # each has its own options
    "config": "main_mcp.make_config",
    "debug": "sub_mcp.debug.server",
    "install": "sub_mcp.cli.install_tools",
    "docker": "sub_mcp.docker.docker_cli",
    "server": "sub_mcp.cli.service",
    "project": "sub_mcp.cli.project",
    "issues": "pipeline_runner.issues",
    "bug": "pipeline_runner.bug_cli",
    "patch": "pipeline_runner.patch_cli",
    "report": "pipeline_runner.documents",
    "publish": "pipeline_runner.publish_cli",
    "log": "sub_mcp.cli.job_log",
    "kernel": "sub_mcp.cli.kernel",
    "measure": "sub_mcp.equipment.measure",
    "outputs": "sub_mcp.equipment.outputs",
    "thermal": "sub_mcp.equipment.thermal",
    "model": "sub_mcp.local_llm.models",
    "ai-log": "sub_mcp.local_llm.ai_log",
    "pr": "sub_mcp.local_llm.pull_request",
    "pcb-order": "pipeline_runner.pcb_order",
}
PIPELINES, TESTS, MAIN_MCP = "pipeline_runner.pipeline_cli", "sub_mcp.boards.board_test", "main_mcp.main_mcp"


def _start(module: str, name: str, arguments: list[str]) -> int:
    """Run the main function of a module, which reads its arguments and its name from sys.argv."""
    work: Callable[[], int] = import_module(module).main
    sys.argv = [name, *arguments]
    return work()


def _is_test(name: str) -> bool:
    if name.startswith(("CT-", "DV-", "HW-")):
        return True
    from mcp.server.mcpserver.exceptions import ToolError

    from main_mcp.config import load_test_groups

    try:
        return name in load_test_groups()
    except ToolError:
        return False  # the run itself tells what is wrong in the settings


def main() -> int:
    action, *rest = sys.argv[1:] or ["--help"]
    if action in ("-h", "--help"):
        print(__doc__)
        return 0
    if action in OTHERS:
        return _start(OTHERS[action], f"{NAME} {action}", rest)
    if action in ("status", "use"):
        return _start(MAIN_MCP, NAME, [action, *rest])
    if action == "list":
        return max(_start(PIPELINES, NAME, ["list", *rest]), _start(TESTS, NAME, ["list", *rest]))
    if action == "run":
        if not rest or rest[0].startswith("-"):
            print(f"First the ID, then its options: {NAME} run PL-Sim_1-CI-CD-CT-MULTI-Hello-001 --repeat 10. {NAME} list shows every ID.", file=sys.stderr)
            return 0 if rest[:1] in (["-h"], ["--help"]) else WRONG
        return _start(TESTS if _is_test(rest[0]) else PIPELINES, NAME, ["run", *rest])
    print(f"Unknown: {action}\n\n{__doc__}", file=sys.stderr)
    return WRONG


if __name__ == "__main__":
    sys.exit(main())
