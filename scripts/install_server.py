"""Install the MCP server and the workspace on a Linux server, from this repository. Run it again to update.

    python scripts/install_server.py my-server       # through SSH: a host from ~/.ssh/config, or user@server
    python scripts/install_server.py --local         # this Linux computer

It sends the last commit, runs scripts/setup_workspace.sh on the server, and leaves no source there. In a terminal it then
asks which of the missing tools to install, and installs them.
"""

import argparse
import re
import shlex
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ("pyproject.toml", "LICENSE", "mcp", "target_projects", "target_tools", "target_dockers", "target_reference", "scripts/setup_workspace.sh", "scripts/setup_esp_idf.sh", "scripts/setup_docker.sh", "scripts/setup_host_tools.sh", "scripts/setup_pcb_tools.sh", "scripts/setup_wifi_sniffer.sh", "scripts/setup_linux_board.py", "scripts/setup_github_ssh.sh", "scripts/setup_github_token.sh", "scripts/server_tasks.json", "scripts/server_settings.json", "scripts/server_launch.json", "scripts/server_extensions.json", "requirements-pcb.txt", "scripts/rename_ids.py", "scripts/rename_settings.py", "scripts/lnxdev-main_mcp.service")
NO_CONNECTION = "Give user@IP of the server, or its name in ~/.ssh/config. For WSL on this PC, the IP is 127.0.0.1."
HOST = re.compile(r"[A-Za-z0-9_][\w.@-]*")  # ssh would read "-o..." as an option
TOOLS = "$HOME/.local/bin/lnxdev-cli config --check --install"  # the same as the task "Remote Setup-2: Install Missing Tools" of the server
UNPACK = "set -e; d=$(mktemp -d); trap 'rm -rf $d' EXIT; tar -xz -C $d; bash $d/scripts/setup_workspace.sh"


def git(*arguments: str) -> bytes:
    return subprocess.run(["git", *arguments], cwd=ROOT, check=True, stdout=subprocess.PIPE).stdout


def reachable(host: str) -> str:
    """Return the host, with 127.0.0.1 for an address of this Windows PC: the server is then WSL, which accepts SSH only there."""
    user, at, address = host.rpartition("@")
    if sys.platform != "win32" or not re.fullmatch(r"\d+(\.\d+){3}", address) or address.startswith("127."):
        return host
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as test:
            test.bind((address, 0))  # possible only with an address of this computer
    except OSError:
        return host
    print(f"{address} is this PC, so the server is WSL: using 127.0.0.1", flush=True)
    return f"{user}{at}127.0.0.1"


def main() -> int:
    parser = argparse.ArgumentParser(description="Install the MCP server and the workspace on a Linux server.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("host", nargs="?", help="a host from ~/.ssh/config, or user@server")
    target.add_argument("--local", action="store_true", help="this Linux computer")
    parser.add_argument("--no-tools", action="store_true", help="do not ask for the missing tools")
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
        name = reachable(arguments.host)
        command = ["ssh", name, f"bash -c {shlex.quote(script)}"]
    print(f"Installing {version} on {name}", flush=True)
    code = subprocess.run(command, input=git("archive", "--format=tar.gz", "HEAD", "--", *CONTENT, ":!mcp/unittest")).returncode
    if code == 255 and not arguments.local:  # of ssh itself
        print(f"\nNo connection to {name}, so nothing was installed. {NO_CONNECTION}", file=sys.stderr)
    if code or arguments.no_tools or not sys.stdin.isatty():
        return code
    print("\nThe server is ready. Now the tools that are missing there:\n", flush=True)
    # -t: the server can ask for the choice and for the password of sudo.
    return subprocess.run(["bash", "-c", TOOLS] if arguments.local else ["ssh", "-t", name, TOOLS]).returncode


if __name__ == "__main__":
    sys.exit(main())
