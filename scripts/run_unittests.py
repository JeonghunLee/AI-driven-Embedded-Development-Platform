"""Run the unit tests of this repository on a Linux server, many at the same time. The local LLM explains what has failed.

    python scripts/run_unittests.py my-server                               # through SSH: a host from ~/.ssh/config, or user@server
    python scripts/run_unittests.py my-server mcp/unittest/test_uart.py     # only these
    python scripts/run_unittests.py --local                                 # this Linux computer

It sends the files as they are now, also without a commit. They have a folder of their own on the server, ~/.cache/lnxdev-mcp/unittest,
so neither the installed server nor the workspace changes.
"""

import argparse
import io
import shlex
import subprocess
import sys
import tarfile
from pathlib import Path

from install_server import HOST, NO_CONNECTION, ROOT, git, reachable

UNPACK = """set -e
base=$HOME/.cache/lnxdev-mcp/unittest; mkdir -p "$base"
exec 9> "$base/lock"; flock -n 9 || { echo "These tests already run for somebody else on this server." >&2; exit 3; }
rm -rf "$base/source" "$base/home"; mkdir "$base/source" "$base/home"; tar -xz -C "$base/source"; cd "$base/source"
exec bash scripts/run_unittests.sh"""


def source() -> bytes:
    """Return the files of the working tree, without those that Git ignores."""

    def mode(entry: tarfile.TarInfo) -> tarfile.TarInfo:
        entry.mode = 0o755 if (ROOT / entry.name).read_bytes()[:2] == b"#!" else 0o644  # Windows does not know what can be executed
        return entry

    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as archive:
        for name in filter(None, git("ls-files", "-z", "--cached", "--others", "--exclude-standard").decode().split("\0")):
            if (ROOT / name).is_file():  # a deleted file is still in the list
                archive.add(ROOT / name, name, filter=mode)
    return packed.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the unit tests of this repository on a Linux server.")
    parser.add_argument("--local", action="store_true", help="this Linux computer")
    parser.add_argument("host", nargs="?", help="a host from ~/.ssh/config, or user@server; not with --local")
    parser.add_argument("tests", nargs="*", help="files or tests, else all")
    arguments = parser.parse_args()
    tests = [*filter(None, [arguments.host]), *arguments.tests] if arguments.local else arguments.tests
    if not arguments.local and not HOST.fullmatch(arguments.host or ""):
        parser.error("give the server, or --local")
    script = f"{UNPACK} {shlex.join(tests)}"
    command = ["bash", "-c", script] if arguments.local else ["ssh", reachable(arguments.host), f"bash -c {shlex.quote(script)}"]
    code = subprocess.run(command, input=source()).returncode
    if code == 255 and not arguments.local:
        print(f"\nNo connection to {arguments.host}. {NO_CONNECTION}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
