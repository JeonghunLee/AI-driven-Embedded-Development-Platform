"""The commit of the source of a board, as the reports show it."""

from pathlib import Path
from types import SimpleNamespace

from main_mcp import config as settings
from pipeline_runner import run_environment


def test_board_source_uses_board_ci_ids_and_cd_ids(monkeypatch):
    board_dir, cd_dir, pipeline_dir, project_dir = (Path(name) for name in ("board", "cd", "pipeline", "project"))
    config = SimpleNamespace(board="BD-ESP32", kind="test", directory=pipeline_dir)
    ci_ids = {
        "CI-BOARD": SimpleNamespace(directory=board_dir),
        "CI-CD": SimpleNamespace(directory=cd_dir),
    }
    cd_ids = {"CD-BOARD": SimpleNamespace(ci_id="CI-CD", board="BD-ESP32")}
    monkeypatch.setattr(settings, "load_ids", lambda: (ci_ids, cd_ids, {}))
    monkeypatch.setattr(settings, "load_config", lambda: SimpleNamespace(devices={"BD-ESP32": SimpleNamespace(ci_ids=("CI-BOARD",))}))
    monkeypatch.setattr(run_environment, "load_projects", lambda: SimpleNamespace(default=project_dir))
    monkeypatch.setattr(run_environment, "git_commit", lambda path: "commit" if path in (board_dir, cd_dir) else "")

    assert run_environment.board_source(config) == "commit"


def test_pipeline_source_prefers_board_ci_project(monkeypatch):
    ci_dir, pipeline_dir, project_dir = (Path(name) for name in ("ci", "hello", "project"))
    config = SimpleNamespace(board="BD-ESP32", kind="pipeline", directory=pipeline_dir)
    monkeypatch.setattr(settings, "load_ids", lambda: ({"CI-ESP32-002": SimpleNamespace(directory=ci_dir)}, {}, {}))
    monkeypatch.setattr(settings, "load_config", lambda: SimpleNamespace(devices={"BD-ESP32": SimpleNamespace(ci_ids=("CI-ESP32-002",))}))
    monkeypatch.setattr(run_environment, "load_projects", lambda: SimpleNamespace(default=project_dir))
    monkeypatch.setattr(run_environment, "git_commit", lambda path: {ci_dir: "ci-commit", pipeline_dir: "pipeline-commit"}.get(path, ""))

    assert run_environment.board_source(config) == "ci-commit"


def test_no_board_keeps_existing_source_order(monkeypatch):
    pipeline_dir, project_dir = Path("hello"), Path("project")
    config = SimpleNamespace(board="NoBoard", kind="pipeline", directory=pipeline_dir)

    def unexpected_load_ids():
        raise AssertionError("CI_ID settings should not be loaded without a board")

    monkeypatch.setattr(settings, "load_ids", unexpected_load_ids)
    monkeypatch.setattr(run_environment, "load_projects", lambda: SimpleNamespace(default=project_dir))
    monkeypatch.setattr(run_environment, "git_commit", lambda path: "pipeline-commit" if path == pipeline_dir else "")

    assert run_environment.board_source(config) == "pipeline-commit"
