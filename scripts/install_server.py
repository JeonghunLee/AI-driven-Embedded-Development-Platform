"""Install the MCP server and the workspace on a Linux server, from this repository. Run it again to update.

    python scripts/install_server.py my-server       # through SSH: a host from ~/.ssh/config, or user@server
    python scripts/install_server.py --local         # this Linux computer

It sends the last commit, runs scripts/setup_workspace.sh on the server, and leaves no source there.
"""

import argparse
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ("pyproject.toml", "LICENSE", "mcp", "examples/firmware", "scripts/setup_workspace.sh", "scripts/setup_esp_idf.sh", "scripts/setup_pcb_tools.sh", "scripts/setup_github_ssh.sh", "scripts/server_tasks.json", "requirements-pcb.txt", "scripts/rename_ids.py", "scripts/lnxdev-main_mcp.service")
NO_CONNECTION = "Give the name of the server in ~/.ssh/config, such as dev-server, also for WSL on this PC. The address of this PC itself does not work."
HOST = re.compile(r"[A-Za-z0-9_][\w.@-]*")  # ssh would read "-o..." as an option
UNPACK = "set -e; d=$(mktemp -d); trap 'rm -rf $d' EXIT; tar -xz -C $d; bash $d/scripts/setup_workspace.sh"


def git(*arguments: str) -> bytes:
    return subprocess.run(["git", *arguments], cwd=ROOT, check=True, stdout=subprocess.PIPE).stdout


def main() -> int:
    parser = argparse.ArgumentParser(description="Install the MCP server and the workspace on a Linux server.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("host", nargs="?", help="a host from ~/.ssh/config, or user@server")
    target.add_argument("--local", action="store_true", help="this Linux computer")
    parser.add_argument("--no-service", action="store_true", help="do not start the Main MCP")
    arguments = parser.parse_args()
    if arguments.host and not HOST.fullmatch(arguments.host):
        parser.error(f"invalid name {arguments.host!r}")

    commit = git("rev-parse", "--short", "HEAD").decode().strip()
    if git("status", "--porcelain", "--", *CONTENT):
        print("Changes that are not committed are not installed.", flush=True)
    version = git("describe", "--tags", "--match", "v*", "--always", "HEAD").decode().strip()  # for example v0.7.0-46-g25c2b85
    if not re.fullmatch(r"[\w.-]+", version):
        version = commit  # it becomes a part of a command
    script = f"{UNPACK} --commit {commit} --version {version}{' --no-service' if arguments.no_service else ''}"
    if arguments.local:
        command, name = ["bash", "-c", script], "this computer"
    else:
        command, name = ["ssh", arguments.host, f"bash -c {shlex.quote(script)}"], arguments.host
    print(f"Installing {version} on {name}", flush=True)
    code = subprocess.run(command, input=git("archive", "--format=tar.gz", "HEAD", "--", *CONTENT, ":!mcp/unittest")).returncode
    if code == 255 and not arguments.local:  # of ssh itself
        print(f"\nNo connection to {name}, so nothing was installed. {NO_CONNECTION}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
