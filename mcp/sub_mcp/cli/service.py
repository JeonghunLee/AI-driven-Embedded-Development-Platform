"""Show, restart, or read the log of the Main MCP, which runs as a service of systemd.

  lnxdev-cli server state      does it run, and does it start again by itself?
  lnxdev-cli server restart    for example after a change of lock_dir; refused while a job uses something
  lnxdev-cli server log        its last lines; -n 200 for more
"""

import argparse
import subprocess
import sys

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.locks import main_client
from main_mcp.process_name import program, show_command

UNIT = "lnxdev-main_mcp"
IN_USE = 2


def _systemd(*command: str) -> int:
    try:
        return subprocess.run(command, stdin=subprocess.DEVNULL).returncode
    except FileNotFoundError:
        print(f"{command[0]} is missing: this server has no systemd. Start the Main MCP yourself: {UNIT} serve", file=sys.stderr)
        return 1


def in_use() -> list[str]:
    """Return what a restart would interrupt. A Main MCP that does not answer interrupts nothing."""
    try:
        return [f"{claim.resource}: {claim.agent} for {claim.purpose!r}" for claim in main_client().status()]
    except (ToolError, OSError):
        return []


def main() -> int:
    parser = argparse.ArgumentParser(prog=program("lnxdev-cli server"), description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("state", "restart", "log"))
    parser.add_argument("-n", "--lines", type=int, default=50, help="of the log (default: %(default)s)")
    arguments = parser.parse_args()
    show_command()
    if arguments.action == "log":
        return _systemd("journalctl", "--user", "-u", UNIT, "-n", str(max(1, arguments.lines)), "--no-pager")
    if arguments.action == "restart":
        if used := in_use():
            print("\n".join(["IN USE BY ANOTHER JOB: not restarted", *(f"  {line}" for line in used), "Try it again when these have ended."]), file=sys.stderr)
            return IN_USE
        if code := _systemd("systemctl", "--user", "restart", UNIT):
            return code
    return _systemd("systemctl", "--user", "--no-pager", "--lines=0", "status", UNIT)


if __name__ == "__main__":
    sys.exit(main())
