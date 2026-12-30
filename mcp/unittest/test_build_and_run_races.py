from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from mcp.server.mcpserver.exceptions import ToolError

from pipeline_runner import builds, pipeline


def test_interrupted_rebuild_keeps_previous_build(tmp_path, monkeypatch):
    monkeypatch.setattr(builds, "board_of_build", lambda _: "NoBoard")
    directory = tmp_path / "source"
    directory.mkdir()
    firmware = directory / "firmware.bin"
    firmware.write_bytes(b"previous")
    ci = SimpleNamespace(ci_id="CI-test", directory=directory, firmware=firmware.name, keep=[])
    saved = builds.Builds(tmp_path / "results")
    source = "1234567"
    kept = saved.keep(ci, source, "first")
    firmware.write_bytes(b"replacement")
    rename = builds.os.rename

    def interrupt(*args):
        raise KeyboardInterrupt

    def rename_until_install(first, second):
        if second == kept:
            interrupt()
        rename(first, second)

    with monkeypatch.context() as patch:
        patch.setattr(builds, "_exchange", interrupt, raising=False)
        patch.setattr(builds.os, "rename", rename_until_install)
        with pytest.raises(KeyboardInterrupt):
            saved.keep(ci, source, "second")

    assert saved.find(ci.ci_id, source) == kept
    assert (kept / firmware.name).read_bytes() == b"previous"
    assert saved.keep(ci, source, "second") == kept
    assert (kept / firmware.name).read_bytes() == b"replacement"


def test_failed_thread_start_releases_reservation(tmp_path, monkeypatch):
    actions, results = Mock(), Mock()
    results.add_run.return_value = tmp_path / "run-001"
    results.reserve.return_value = "job"
    config = SimpleNamespace(
        name="test", directory=tmp_path, device="", firmware="", script="", build=[], deploy=[], test=[], check=[]
    )

    def cannot_start(thread):
        raise RuntimeError("can't start new thread")

    monkeypatch.setattr(pipeline.threading.Thread, "start", cannot_start)
    with pytest.raises(RuntimeError, match="can't start new thread"):
        pipeline.PipelineRuns(actions).start(config, results)

    actions.reserve.return_value.assert_called_once_with()


def test_failed_uart_append_is_retried(tmp_path, monkeypatch):
    log = tmp_path / "run-001-test-uart.log"
    log.write_text(f"test output\n{pipeline.SERIAL_LOG}\nconsole output\n\n", encoding="utf-8")
    monkeypatch.setattr(pipeline, "run_files", lambda *_: [log])
    run = pipeline.Run.__new__(pipeline.Run)
    run._repetition = tmp_path / "run-001"
    run._serial_added = {}
    run.config = SimpleNamespace(device="board")
    run._actions = Mock()
    append = run._actions.add_uart_log
    append.side_effect = [ToolError("UART busy"), None]

    run._add_serial_of_tests()
    run._add_serial_of_tests()
    run._add_serial_of_tests()

    assert append.call_count == 2
    assert append.call_args_list[0] == append.call_args_list[1]
    assert "console output" in append.call_args.args[1]
