import os
import signal
import sys
import threading

import pytest
from mcp import Client, StdioServerParameters
from mcp.types import Implementation

from main_mcp.main_mcp import MainMcp

DEVICES = """
[devices.board-a]
description = "Board"

[devices.board-b]

[devices.sim-1]
target = "qemu-mps2-an385"
"""


# lnxdev-cli run on a computer without the instruments of the test: otherwise it is refused before its start
RUN_WITH_ALL_CHANNELS = [
    sys.executable, "-c",
    "import runpy; from main_mcp import job_errors; job_errors.errors_of = lambda *_: []; runpy.run_module('pipeline_runner.pipeline_cli', run_name='__main__', alter_sys=True)",
]  # fmt: skip

signal.signal(signal.SIGINT, signal.default_int_handler)  # also when a script has started the tests with &
os.environ.setdefault("RUN_DIR", "")  # as in a pipeline: mcp/pytest must not save its results in the workspace of this computer


@pytest.fixture(autouse=True)
def main_mcp(tmp_path):
    """Run the Main MCP for the lock_dir of the test."""
    server = MainMcp(tmp_path)
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def connect(tmp_path, monkeypatch):
    """Connect an agent to its own server process. All of them share one device configuration."""
    config = tmp_path / "target_boards.toml"
    config.write_text(f'lock_dir = "{tmp_path}"\n{DEVICES}')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))  # the Main MCP of the test runs in this process: never read the settings of this computer

    def _connect(agent):
        server = StdioServerParameters(
            command=sys.executable, args=["-m", "main_mcp"],
            env={"LNXDEV_MCP_CONFIG": str(config)} | {key: os.environ[key] for key in ("PYTHONPATH",) if key in os.environ},  # else an installed copy could be tested
        )
        return Client(server, client_info=Implementation(name=agent, version="1"), read_timeout_seconds=20)

    return _connect
