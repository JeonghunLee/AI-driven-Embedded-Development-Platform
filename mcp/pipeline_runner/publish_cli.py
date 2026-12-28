"""lnxdev-cli publish: send stored results to the DB Branch on GitHub, so that the site shows them. Nothing runs again.

  lnxdev-cli publish                 only show which results are not on GitHub yet
  lnxdev-cli publish RUN_ID ...      send these results
  lnxdev-cli publish --latest 5      send the newest 5 that are not there yet

The repository can be public. publish_details of [db_branch] in server.toml decides about logs and error lines.
"""

import argparse
import json
import sys
from dataclasses import fields
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import TEST_ID, TEST_JOB, PipelineConfig, load_db_branch_config, load_pipeline, load_result_dir
from main_mcp.process_name import program, show_command
from pipeline_runner import db_branch
from pipeline_runner.pipeline import Issue, PipelineReport, StepReport
from pipeline_runner.result_folders import find_job, find_jobs, run_reports
from pipeline_runner.results import ResultFolder

SHOWN = 20
WRONG = 1


def _known(kind: type, data: dict) -> dict:
    """Leave out what another version of this server has written."""
    return {name: data[name] for name in (field.name for field in fields(kind)) if name in data}


def read_report(path: Path) -> PipelineReport:
    """Return the report of one repetition. The folder of the job may have moved, so the logs are looked up next to it."""
    data = json.loads(path.read_text(encoding="utf-8"))
    steps = []
    for entry in data["steps"]:
        log = path.with_name(Path(entry["log"]).name) if entry.get("log") else None
        issues = [Issue(**_known(Issue, issue)) for issue in entry.get("issues", [])]
        steps.append(StepReport(**_known(StepReport, entry) | {"issues": issues, "log": str(log) if log and log.is_file() else ""}))
    return PipelineReport(**_known(PipelineReport, data) | {"steps": steps, "folder": str(path.parent)})


def _asked_test(data: dict) -> str:
    """Return the CT_ID or DV_ID of a test job. Until v0.19.0 only the tests that have run were stored."""
    if data.get("test_id"):
        return data["test_id"]
    names = sorted(name for name in data["tests"] if TEST_ID.fullmatch(name))
    if len(names) == 1:
        return names[0]
    families = {name.rpartition("-")[0] for name in names}
    return f"{families.pop()}-*" if len(families) == 1 else f"{names[0][:2]}-*" if names else TEST_JOB


def _config(data: dict) -> PipelineConfig:
    """Return the pipeline of today with this name, or only what the report says if there is none any more."""
    name = data["pipeline"]
    kind = "test" if name == TEST_JOB else name[:2] if name.startswith(("CI-", "CD-")) else "pipeline"
    try:
        config = None if kind == "test" else load_pipeline(name)
    except ToolError:
        config = None
    config = config or PipelineConfig(name, Path(data["directory"]), data["device"], None, [], [], [], [], kind=kind)
    mode = data.get("fixture_mode") or (data["environment"].get("Fixture Mode", "") if kind == "test" else "")
    chosen = {"TEST_ID": _asked_test(data) if kind == "test" else data.get("test_id"), "FIXTURE_MODE": mode}
    config.variables = config.variables | {key: value for key, value in chosen.items() if value}
    return config


def load_job(job: Path, results: Path) -> tuple[PipelineConfig, ResultFolder, list[PipelineReport]]:
    """Return a stored job as it was after its last run."""
    try:
        data = json.loads((job / "report.json").read_text(encoding="utf-8"))
        if not data.get("environment"):
            raise ToolError(f"{job.name} does not say where it has run, because it is older than v0.17.0. It cannot be published.")
        reports = [read_report(path) for path in reversed(run_reports(job))]
        if not (finished := [report for report in reports if not report.stopped]):
            raise ToolError(f"{job.name} has no finished run.")
        return _config(data), ResultFolder.stored(job, results, data, finished[-1].repetition), finished
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ToolError(f"The report of {job.name} cannot be read: {exc!r}") from exc


def _missing(results: Path, published: set[str]) -> list[Path]:
    """Return the jobs that could be published, the newest first."""
    jobs = []
    for path in find_jobs(results, "report.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if path.parent.name not in published and data.get("environment"):
                jobs.append(path.parent)
        except (OSError, ValueError, AttributeError):
            continue
    return jobs


def _show(jobs: list[Path]) -> None:
    if not jobs:
        print("All results are on GitHub.")
        return
    print(f"{len(jobs)} results are only on this server. The newest ones:\n")
    for job in jobs[:SHOWN]:
        data = json.loads((job / "report.json").read_text(encoding="utf-8"))
        statistics = data["statistics"]
        tests = f", {_asked_test(data)}" if data["pipeline"] == TEST_JOB else ""
        print(f"  {'failed' if statistics['failed_runs'] else 'passed'}  {job.name}{tests}, {data['board']}: {statistics['failed_runs']} of {statistics['runs']} runs failed")
    print(f"\nTo send one: {db_branch.COMMAND} <RUN_ID>. To send the newest 5: {db_branch.COMMAND} --latest 5")


def _send(jobs: list[Path], results: Path, repository: str) -> int:
    """Push one job after another. The site is built once, after the last one."""
    sent, wrong, pages = 0, 0, []
    for job in jobs:
        try:
            config, folder, reports = load_job(job, results)
            published = db_branch.publish(config, folder, reports, issue=folder.issue, build=False)
        except (ToolError, OSError) as exc:
            print(f"  not sent  {job.name}: {exc}", file=sys.stderr)
            wrong += 1
            continue
        sent += 1
        pages += [published.page] if published.page else []
        print(f"  sent      {job.name}: {published.address}")
    if pages:
        problem = db_branch.build_site(repository)
        print(problem or "The site shows them in about two minutes:")
        for page in pages if not problem else []:
            print(f"  {page}")
    print(f"{sent} of {len(jobs)} results sent.")
    return WRONG if wrong else 0


def _count(text: str) -> int:
    if not 1 <= (number := int(text)) <= 100:
        raise ValueError
    return number


def main() -> int:
    parser = argparse.ArgumentParser(prog=program("lnxdev-cli publish"), description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_ids", nargs="*", metavar="RUN_ID", help="name of a result folder (default: only show what is missing on GitHub)")
    parser.add_argument("-l", "--latest", type=_count, metavar="N", help="send the newest N results that are not there yet, from 1 to 100 (default: none)")
    arguments = parser.parse_args()
    if arguments.run_ids and arguments.latest:
        parser.error("give RUN_IDs or --latest, not both")
    show_command()
    try:
        settings, results = load_db_branch_config(), load_result_dir()
        if results is None:
            raise ToolError("result_dir is not set in server.toml, so no results are kept.")
        published = db_branch.published_jobs(settings)
        if not arguments.run_ids:
            jobs = _missing(results, published)
            if not arguments.latest:
                _show(jobs)
                return 0
            return _send(jobs[: arguments.latest], results, settings.repository)
        jobs = []
        for name in dict.fromkeys(arguments.run_ids):
            if name in published:
                print(f"  there     {name}: it is on GitHub already")
            elif job := find_job(results, name):
                jobs.append(job)
            else:
                raise ToolError(f"There is no result {name} in {results}. Nothing was sent.")
        return _send(jobs, results, settings.repository) if jobs else 0
    except (ToolError, OSError) as exc:
        print(exc, file=sys.stderr)
        return WRONG


if __name__ == "__main__":
    sys.exit(main())
