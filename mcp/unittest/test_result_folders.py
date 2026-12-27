"""Results are kept below the board, or below the version of a PCB."""

import json
import re
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import config
from pipeline_runner import result_folders
from pipeline_runner.bugs import Records
from pipeline_runner.results import ResultFolder
from sub_mcp.local_llm.local_llm import check_output_file

MCP = Path(__file__).parents[1]
DEVICES = """
pipelines_dir = "{folder}/pipelines"
[devices.board-a]
target = "qemu-mps2-an385"
equipments = ["scope"]
"""
EQUIPMENT = """
[equipment.scope]
digilent = "auto"
[equipment.psu]
digilent = "210321A00001"
"""
PCBS = """
[PCB-APP-001]
description = "First"
tests = ["CT-PCB-001", "CT-PCB-002"]
[PCB-APP-002]
description = "Smaller"
based_on = "PCB-APP-001"
changes = "Four layers"
tests = ["CT-PCB-001", "CT-PCB-002"]
[PCB-OTHER-001]
description = "Other"
tests = ["CT-PCB-003"]
"""


@pytest.fixture
def folders(tmp_path, monkeypatch):
    (tmp_path / "pipelines").mkdir()
    (tmp_path / "pipelines" / "pcb_ids.toml").write_text(PCBS)
    (tmp_path / "devices.toml").write_text(DEVICES.format(folder=tmp_path))
    (tmp_path / "pytest.test_equipments.digilent.toml").write_text(EQUIPMENT)
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "devices.toml"))
    return tmp_path


def test_a_job_is_below_its_board(folders):
    def folder(device=None, instruments=(), script="", **variables):
        return result_folders.board_of_job(config.PipelineConfig("job", folders, device, None, [], [], [], [], script=script, variables=variables), list(instruments))

    assert folder("board-a") == folder(None, ["psu", "scope"]) == "board-a"  # an instrument belongs to the board that it is connected to
    assert folder() == folder(None, ["psu"]) == "no-board"
    assert folder(TEST_ID="CT-PCB-002") == folder(script='tests "CT-PCB-001,CT-PCB-003,CT-PCB-002"') == "pcb/PCB-APP-002"  # the newest version
    assert folder(TEST_ID="CT-PCB-003") == "pcb/PCB-OTHER-001" and folder(TEST_ID="CT-PCB-009") == "pcb/no-pcb"


def test_jobs_are_found_everywhere(folders):
    results = folders / "result"
    old = results / "20250101-100000-old"
    old.mkdir(parents=True)
    (old / "report.json").write_text(json.dumps({"device": "board-a", "tests": {}}))
    jobs = [ResultFolder("job", results, folder=folder) for folder in ("board-a", "pcb/PCB-APP-001", "no-board")]
    for job in jobs:
        job.add_run()
        (job.path / "report.json").write_text("{}")
    names = [job.path.name for job in jobs]
    assert len(set(names)) == 3  # also when they start in the same second: other pages link to a job without its board
    assert [path.parent.name for path in result_folders.find_jobs(results, "report.json")] == [*sorted(names, reverse=True), old.name]
    assert [result_folders.board_of_result(results, name) for name in (*names, old.name)] == ["board-a", "pcb/PCB-APP-001", "no-board", "board-a"]
    assert result_folders.find_job(results, "../devices.toml") is None and [job.pcb_id for job in jobs] == ["", "PCB-APP-001", ""]


def test_a_bug_is_next_to_the_job_that_has_shown_it(folders):
    results, bugs = folders / "result", []
    for folder in ("board-a", "pcb/PCB-APP-002"):
        job = ResultFolder("job", results, folder=folder)
        job.add_run()
        (job.path / "report.json").write_text(json.dumps({"tests": {"CT-PCB-001": {"mode": "mock", "passed": 0, "failed": 1}}}))
        bugs.append(Records(results).report_bug("Too close", job.path.name, [], "Two tracks.", [f"{folder}:1"], "", None, "claude").bug_id)
        assert (results / folder / "bugs" / bugs[-1] / "bug.md").is_file()
    assert bugs == ["BUG-PCB-001", "BUG-PCB-002"] == [bug.bug_id for bug in Records(results).bugs()]


def test_drafts_are_below_a_board(folders):
    results = folders / "result"
    (results / "board-a").mkdir(parents=True)
    settings = SimpleNamespace(output_dir=f"{results}/*/drafts")
    assert check_output_file(settings, str(results / "board-a" / "drafts" / "a.md")).parent.is_dir()
    for wrong in ("board-a/report.json", "board-b/drafts/a.md", "board-a/drafts/../report.json", "drafts/a.md", "a.md", "board-a/drafts/.git/a", "board-a/drafts"):
        with pytest.raises(ToolError):
            check_output_file(settings, str(results / wrong))


def test_wrong_pcb_ids(folders):
    for text, reason in (("[PCB-1]\n", "must have a name"), ('[PCB-A-002]\ndescription = "x"\nbased_on = "PCB-A-001"\n', "which is not in this file"), ('[PCB-A-001]\nsize = "x"\n', "Unknown setting")):
        (folders / "pipelines" / "pcb_ids.toml").write_text(text)
        with pytest.raises(ToolError, match=reason):
            config.load_pcb_ids()


def test_each_pcb_id_has_real_tests():
    source = "".join(path.read_text(encoding="utf-8") for path in (MCP / "pytest" / "test_cases").glob("*.py"))
    for name, entry in tomllib.loads((MCP / "pipeline_runner" / "pcb_ids.toml").read_text(encoding="utf-8")).items():
        assert config.PCB_ID.fullmatch(name) and entry["description"] and not set(entry["tests"]) - set(re.findall(r'test_id="(CT-PCB-\d+)"', source))
