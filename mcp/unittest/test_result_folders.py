"""Results are kept below the board, or below the version of a design."""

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
hw_ids = ["HW-APP-001", "HW-OTHER-001"]
"""
EQUIPMENT = """
[equipment.scope]
digilent = "auto"
[equipment.psu]
digilent = "210321A00001"
"""
DESIGNS = """
[HW-APP-001]
description = "First"
board = "BD-APP"
tests = ["DV-SIM-001", "DV-SIM-002"]
[HW-APP-002]
description = "Smaller"
board = "BD-APP"
based_on = "HW-APP-001"
changes = "Four layers"
tests = ["DV-SIM-001", "DV-SIM-002"]
[HW-OTHER-001]
description = "Other"
tests = ["DV-DRC-003"]
"""


@pytest.fixture
def folders(tmp_path, monkeypatch):
    (tmp_path / "pipelines").mkdir()
    (tmp_path / "pipelines" / "hw_ids.toml").write_text(DESIGNS)
    (tmp_path / "target_boards.toml").write_text(DEVICES.format(folder=tmp_path))
    (tmp_path / "test_equipments.digilent.toml").write_text(EQUIPMENT)
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    return tmp_path


def test_a_job_is_below_its_board(folders):
    def folder(device=None, instruments=(), script="", **variables):
        return result_folders.board_of_job(config.PipelineConfig("job", folders, device, None, [], [], [], [], script=script, variables=variables), list(instruments))

    assert folder("board-a") == folder(None, ["psu", "scope"]) == "board-a"  # an instrument belongs to the board that it is connected to
    assert folder() == folder(None, ["psu"]) == "NoBoard"
    assert folder(TEST_ID="DV-SIM-002") == folder(script='tests "DV-SIM-001,DV-SIM-002"') == "BD-APP/hw/HW-APP-002"  # the newest version
    assert folder(TEST_ID="DV-*") == folder(script='tests "DV-SIM-001,DV-DRC-003"') == "NoBoard/hw/several-hw"  # not all of them in the folder of one design
    assert folder(TEST_ID="DV-DRC-003") == "NoBoard/hw/HW-OTHER-001" and folder(TEST_ID="DV-SIM-004") == "NoBoard/hw/no-hw"


def test_an_own_board_is_made_from_another_one(folders):
    """The checks of one pipeline compare both, but the result belongs to one of them."""
    (folders / "pipelines" / "hw_ids.toml").write_text(
        '[HW-PCB-A-001]\nboard = "BD-A"\ntests = ["DV-DRC-001"]\n[HW-PCB-A-CUSTOM-001]\nboard = "BD-A-Custom"\nbased_on = "HW-PCB-A-001"\ntests = ["DV-DRC-002", "DV-DRC-003"]\n'
        '[HW-RTL-B-001]\nboard = "BD-B"\ntests = ["DV-RTL-001"]\n[HW-RTL-C-001]\nboard = "BD-B"\ntests = ["DV-RTL-002"]\n'
    )

    def folder(tests):
        return result_folders.board_of_job(config.PipelineConfig("job", folders, None, None, [], [], [], [], script="", variables={"TEST_ID": tests}), [])

    assert folder("DV-DRC-001") == "BD-A/hw/HW-PCB-A-001"
    assert folder("DV-DRC-001,DV-DRC-002,DV-DRC-003") == "BD-A-Custom/hw/HW-PCB-A-CUSTOM-001"
    assert folder("DV-RTL-001,DV-RTL-002") == "BD-B/hw/several-hw" and folder("DV-*") == "NoBoard/hw/several-hw"


def test_jobs_are_found_everywhere(folders):
    results = folders / "result"
    old = results / "20250101-100000-old"
    old.mkdir(parents=True)
    (old / "report.json").write_text(json.dumps({"device": "board-a", "tests": {}}))
    jobs = [ResultFolder("job", results, folder=folder) for folder in ("board-a", "BD-APP/hw/HW-APP-001", "NoBoard", "hw/HW-APP-002")]  # the last one is from before v0.20
    for job in jobs:
        job.add_run()
        (job.path / "report.json").write_text("{}")
    names = [job.path.name for job in jobs]
    assert len(set(names)) == 4  # also when they start in the same second: other pages link to a job without its board
    assert [path.parent.name for path in result_folders.find_jobs(results, "report.json")] == [*sorted(names, reverse=True), old.name]
    assert [result_folders.board_of_result(results, name) for name in (*names, old.name)] == ["board-a", "BD-APP/hw/HW-APP-001", "NoBoard", "hw/HW-APP-002", "board-a"]
    assert result_folders.find_job(results, "../target_boards.toml") is None and [job.hw_ids for job in jobs] == [["HW-APP-001", "HW-OTHER-001"], ["HW-APP-001"], [], ["HW-APP-002"]]  # a board has several designs


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ('hw_id = "HW-APP-001"', "is a list now"),
        ('hw_ids = "HW-APP-001"', "must be a list"),
        ('hw_ids = ["HW-APP"]', "must be a list"),
        ('hw_ids = ["HW-APP-001", "HW-APP-002"]', "a design twice"),
    ],
)
def test_wrong_designs_of_a_board(folders, line, message):
    path = folders / "target_boards.toml"
    path.write_text(path.read_text().replace('hw_ids = ["HW-APP-001", "HW-OTHER-001"]', line))
    with pytest.raises(ToolError, match=message):
        config.load_config()


def test_a_bug_is_next_to_the_job_that_has_shown_it(folders):
    results, bugs = folders / "result", []
    for folder in ("board-a", "BD-APP/hw/HW-APP-002"):
        job = ResultFolder("job", results, folder=folder)
        job.add_run()
        (job.path / "report.json").write_text(json.dumps({"tests": {"DV-SIM-001": {"mode": "mock", "passed": 0, "failed": 1}}}))
        bugs.append(Records(results).report_bug("Too close", job.path.name, [], "Two tracks.", [f"{folder}:1"], "", None, "claude").bug_id)
        assert (results / folder / "bugs" / bugs[-1] / "bug.md").is_file()
    assert bugs == ["BG-SIM-001", "BG-SIM-002"] == [bug.bug_id for bug in Records(results).bugs()]


def test_drafts_are_below_a_board(folders):
    results = folders / "result"
    (results / "board-a").mkdir(parents=True)
    settings = SimpleNamespace(output_dir=f"{results}/*/drafts")
    assert check_output_file(settings, str(results / "board-a" / "drafts" / "a.md")).parent.is_dir()
    for wrong in ("board-a/report.json", "board-b/drafts/a.md", "board-a/drafts/../report.json", "drafts/a.md", "a.md", "board-a/drafts/.git/a", "board-a/drafts"):
        with pytest.raises(ToolError):
            check_output_file(settings, str(results / wrong))


def test_wrong_hw_ids(folders):
    for text, reason in (("[HW-1]\n", "must have a name"), ('[HW-A-002]\ndescription = "x"\nbased_on = "HW-A-001"\n', "which is not in this file"), ('[HW-A-001]\nsize = "x"\n', "Unknown setting"), ('[HW-A-001]\nboard = "x"\n', "must be a BOARD_ID")):
        (folders / "pipelines" / "hw_ids.toml").write_text(text)
        with pytest.raises(ToolError, match=reason):
            config.load_hw_ids()


def test_a_design_names_its_board(folders):
    (folders / "pipelines" / "hw_ids.toml").write_text('[HW-A-001]\nboard = "BD-A"\n[HW-A-002]\nbased_on = "HW-A-001"\n')
    of = result_folders.board_of_designs
    assert of("none", ["HW-A-001"]) == of("imitated (mock)", ["HW-A-001", "HW-A-002"]) == "BD-A (only its design)"
    assert of("none", ["HW-A-002"]) == "Not in a board yet" and of("none", ["Calculations"]) == "none" and of("BD-B", ["HW-A-001"]) == "BD-B"


def test_each_hw_id_has_real_tests():
    source = "".join(path.read_text(encoding="utf-8") for path in (MCP / "pytest" / "test_cases").glob("*.py"))
    for name, entry in tomllib.loads((MCP / "pipeline_runner" / "hw_ids.toml").read_text(encoding="utf-8")).items():
        assert config.HW_ID.fullmatch(name) and entry["description"] and entry["board"] and not set(entry["tests"]) - set(re.findall(r'test_id="(DV-[A-Z]+-\d+)"', source))


def test_files_of_the_repetitions(tmp_path):
    """The newest repetition first. Older results have a folder for each one."""
    for name in ("run-002-report.json", "run-1000-report.json", "run-010-report.json", "run-010-test-a.json", "run-0100-test-a.json"):
        (tmp_path / name).touch()
    (tmp_path / "run-011").mkdir()
    (tmp_path / "run-011" / "report.json").touch()
    found = [path.relative_to(tmp_path).as_posix() for path in result_folders.run_reports(tmp_path)]
    assert found == ["run-1000-report.json", "run-011/report.json", "run-010-report.json", "run-002-report.json"]
    assert [path.name for path in result_folders.run_files(tmp_path / "run-010", "test-*.json")] == ["run-010-test-a.json"]


def test_a_run_id_exists_only_once(tmp_path):
    """Many agents start in the same second, on different boards."""
    from concurrent.futures import ThreadPoolExecutor

    boards = ("board-a", "board-b", "NoBoard", "hw/HW-APP-001")
    jobs = [ResultFolder("job", tmp_path, folder=boards[number % 4]) for number in range(40)]
    with ThreadPoolExecutor(20) as pool:
        names = list(pool.map(lambda job: job.reserve(), jobs))
    assert len(set(names)) == 40 and all(result_folders.find_job(tmp_path, job.path.name) == job.path for job in jobs)
    (tmp_path / "board-c" / names[0]).mkdir(parents=True)  # a person has copied a result
    with pytest.raises(ToolError, match="exists more than once, in: .*board-c"):
        result_folders.find_job(tmp_path, names[0])
