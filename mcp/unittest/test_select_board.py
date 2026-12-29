"""One pipeline can run on several boards, but only on those in its settings."""

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import config


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    path = tmp_path / "target_boards.toml"
    path.write_text(f'pipelines_dir = "{tmp_path}/pipelines"\n[devices.a]\nserial = "/dev/a"\n[devices.b]\nserial = "/dev/b"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(path))

    def _pipeline(settings):
        folder = tmp_path / "pipelines" / "job"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "job.toml").write_text(f'directory = "{tmp_path}"\n{settings}')
        (folder / "job.sh").write_text("step build true\nstep test true\n")
        return config.load_pipeline("job")

    return _pipeline


def test_another_board(pipeline):
    job = pipeline('device = "a"\nboards = ["b"]')
    other = config.select_board(job, "b")
    assert (other.device, other.variables["DEVICE"]) == ("b", "b")
    assert (job.device, job.variables["DEVICE"]) == ("a", "a")  # the next run without --board
    assert config.select_board(job, None) == config.select_board(job, "a") == job


def test_only_boards_of_the_settings(pipeline):
    with pytest.raises(ToolError, match="not meant for 'b'. Its boards: a"):
        config.select_board(pipeline('device = "a"'), "b")
    with pytest.raises(ToolError, match="Its boards: NoBoard"):
        config.select_board(pipeline(""), "a")


def test_boards_need_a_device(pipeline):
    with pytest.raises(ToolError, match="without --board"):
        pipeline('boards = ["b"]')
