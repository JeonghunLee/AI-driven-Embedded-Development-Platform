"""Publish the report of a pipeline on GitHub, on a branch that stores only test results: db_result_00, db_result_01, ...

Each server has its own branch, so any browser shows the results of all servers without a connection to them. The
repository can be public: numbers and names of steps are published, but text from logs only with publish_details.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from collections import deque
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import TEST_ID, DbBranchConfig, PipelineConfig, id_name, load_db_branch_config, load_projects, load_result_dir, new_names, short_name, tests_folder
from main_mcp.saved_settings import FILE, own_pipelines, public_files
from pipeline_runner.bugs import Records, is_pushed, merge_of, public_branches, public_patches, public_repository, source_of_run
from pipeline_runner.github import git_login, read_token
from pipeline_runner.pipeline import PipelineReport
from pipeline_runner.result_folders import board_of_designs, hw_of_test, run_files, step_file, test_file
from pipeline_runner.results import ResultFolder, ci_cd_results, ci_cd_table, environment_table, failed_steps, file_links, measure, redact, result_table, which_run
from pipeline_runner.run_environment import describe_environment
from pipeline_runner.server_info import describe_server
from pipeline_runner.test_results import _cell, files_of, summary_table
from sub_mcp.boards.devices import tested_hardware
from sub_mcp.boards.known_tests import read_tests
from sub_mcp.local_llm import ai_log
from sub_mcp.local_llm.work import describe_problems

PLACE = "db-branch"  # in "report" of a pipeline
COMMAND = "lnxdev-cli publish"  # sends stored results later
API = "https://api.github.com"
FOLDER = "docs/tests"  # as in AI-driven-CI-CT
SERVER_FILE = "server.json"  # in the folder of each server: what its page below All Servers shows
PATCH_FILE = "patches.json"  # next to it: the page Patch Results shows it
PATCH_FOLDER = "patches"  # next to it: <PATCH_ID>.diff, only of projects that are public on GitHub
SETTINGS = "settings"  # next to it: the settings files, without private values
HISTORY = "settings-history"  # the versions before, each in a folder with the time when it was replaced
MOST_REPORTS = 1000  # on one branch; then the server takes the next free number, so that no branch grows without end
MOST_ROWS = 100  # in the overview of a branch
MOST_IMAGES, IMAGE_BYTES = 60, 1_000_000  # also the size of a recording
MOST_AI_LOGS = 500  # the newest requests to an AI that are looked at for each result; those of before are on the branch already
VIEWER = "https://app.surfer-project.org/?load_url="  # Surfer shows a recording in the browser, and reads it from the public site
REPORT_DEPTH = 3  # docs/tests/<server>/<RUN_ID>.json; the files of the steps are one folder below
MOST_TESTS = 300  # with a log and a JSON file of their own
MOST_LOGS, LOG_LINES, LINE_CHARACTERS = 40, 1000, 300  # the end of each log; the server keeps all of it
MORE_LINES = 2000  # read before the end: a secret of several lines, such as a key, is only found with its first line
ATTEMPTS = 6  # other servers may take the same free number at the same time
GIT_SECONDS = 120
PAGE_SECONDS = 420  # until GitHub has built the site again; it usually needs one or two minutes


@dataclass
class Published:
    address: str  # of the report on the branch
    page: str = ""  # of the MkDocs site, which shows it a little later; empty without a site
    problem: str = ""  # why the site is not built again
    steps: list[dict] = field(default_factory=list)  # of the last run, with the names of the log and the JSON file
    captures: list[tuple[str, str]] = field(default_factory=list)  # "<CT_ID>: <name>", and the address of the picture
    tests: dict[str, dict[str, str]] = field(default_factory=dict)  # the names of the log and the JSON file of each test


def publish(config: PipelineConfig, results: ResultFolder, reports: list[PipelineReport], summary: str = "", issue: int | None = None, build: bool = True) -> Published:
    """Push the report, and let GitHub build the site again, unless more reports follow. issue is the number of the GitHub issue that asked for it."""
    if results.path is None or not (reports := [report for report in reports if not report.stopped]):
        raise ToolError("There is no finished run.")
    settings = load_db_branch_config()
    data = public_data(config, results, reports, settings.server)
    if issue:
        data["issue"] = issue
    logs = public_logs(results, reports) if settings.publish_details else {}
    steps = public_steps(data, reports[-1], logs, settings.publish_details)
    own = public_tests(data, results.path / reports[-1].repetition, settings.publish_details)
    images = [(title, path) for title, path in results.captures if path.stat().st_size <= IMAGE_BYTES][:MOST_IMAGES]
    files = {f"{data['run_id']}/{_image_name(path, results.path)}": path for _, path in images}
    captures = [(_title(title), name) for (title, _), name in zip(images, files)]
    recordings = {f"{data['run_id']}/{_image_name(path, results.path)}": path for path in (path.with_suffix(".vcd") for _, path in images) if path.is_file() and path.stat().st_size <= IMAGE_BYTES}
    files |= recordings
    more = ""
    if settings.publish_details:
        if problems := describe_problems(reports, warnings=True):
            more += f"\n## Errors and Warnings\n\n{_block(redact(problems))}"
        if summary:
            more += f"\n## Summary by the Local LLM (unverified)\n\n{_block(redact(summary))}"
    page = public_page(data, captures, more, other_logs(data, logs), recordings, f"{settings.site}/tests/{settings.server}" if settings.site else "")
    try:
        server, saved = _describe(settings), _saved_files(settings)
    except Exception as exc:  # the result is more important
        print(f"The server is not described: {exc}", file=sys.stderr)
        server = None
    for attempt in range(1, ATTEMPTS + 1):
        with tempfile.TemporaryDirectory(prefix="db-branch-") as folder:
            branch = _open(Path(folder), settings)
            _add(Path(folder), data, page, files, {f"{data['run_id']}/{name}": text for name, text in ({name: text for name, (_, text) in logs.items()} | steps | own).items()})
            if server:
                _add_server(Path(folder), server, saved, settings.settings_versions)
            _add_patches(Path(folder), settings)
            _add_ai_logs(Path(folder), settings)
            if _push(Path(folder), settings, branch, f"result: {settings.server} {data['run_id']}", attempt == ATTEMPTS):
                published = Published(
                    f"https://github.com/{settings.repository}/blob/{branch}/{FOLDER}/{settings.server}/{data['run_id']}.md"
                )
                raw = f"https://raw.githubusercontent.com/{settings.repository}/{branch}/{FOLDER}/{settings.server}"
                published.steps = data["last_run"]
                published.tests = {name: {key: test[key] for key in ("log", "json") if key in test} for name, test in data["tests"].items()}
                published.captures = [(title, f"{raw}/{name}") for title, name in captures]
                if settings.site:
                    published.page = f"{settings.site}/tests/{settings.server}/{data['run_id']}.html"
                    published.problem = build_site(settings.repository) if build else ""
                return published
    raise AssertionError  # the last attempt returns or raises


def publish_server() -> str:
    """Push only the description of this server. Return why the site is not built again, or ""."""
    settings = load_db_branch_config()
    server, saved = _describe(settings), _saved_files(settings)
    for attempt in range(1, ATTEMPTS + 1):
        with tempfile.TemporaryDirectory(prefix="db-branch-") as folder:
            branch = _open(Path(folder), settings)
            _add_server(Path(folder), server, saved, settings.settings_versions)
            _add_patches(Path(folder), settings)
            _add_ai_logs(Path(folder), settings)
            if _push(Path(folder), settings, branch, f"server: {settings.server}", attempt == ATTEMPTS):
                return build_site(settings.repository) if settings.site else ""
    raise AssertionError  # the last attempt returns or raises


def _describe(settings: DbBranchConfig) -> dict:
    """Describe the server, with the repository of each project if everybody can open it. The name of a private one stays here."""
    server = describe_server(settings.server, settings.former_names)
    if settings.publish_details:
        projects = load_projects()
        server["repositories"] = {name: public_repository(projects.find(name)) or "No public repository" for name in projects.names}
    return server


def _saved_files(settings: DbBranchConfig) -> dict[str, str]:
    """Return the settings files. Scripts of pipelines are texts, so they are published only like logs, with publish_details."""
    return public_files() | (own_pipelines()[0] if settings.publish_details else {})


def read_saved_settings(repository: str, server: str, version: int = 1) -> tuple[dict[str, str], list[str]]:
    """Return the settings files that a server has saved, and until when each version before was used. A public repository needs no token.

    Version 1 is the newest, with its own pipelines. An earlier one has only the files of mcp/configs, because pipelines follow the target.
    """
    url = remote_url(repository)
    with tempfile.TemporaryDirectory(prefix="db-branch-") as folder:
        place = Path(folder)
        heads = _run(place, "ls-remote", "--heads", url, "refs/heads/db_result_*")
        _run(place, "init", "--quiet")
        for number in sorted(re.findall(r"refs/heads/db_result_(\d{2,})$", heads, re.MULTILINE), key=int, reverse=True):
            _run(place, "fetch", "--quiet", "--depth=1", url, f"refs/heads/db_result_{number}")
            every = _run(place, "ls-tree", "-r", "--name-only", "FETCH_HEAD", f"{FOLDER}/{server}/").splitlines()
            start = f"{FOLDER}/{server}/{HISTORY}/"
            before = sorted({name.removeprefix(start).split("/")[0] for name in every if name.startswith(start)}, reverse=True)
            if not any(name.startswith(f"{FOLDER}/{server}/{SETTINGS}/") for name in every):
                continue  # the branch of another server
            if version > 1:
                if version > len(before) + 1:
                    raise ToolError(f"{server} has {len(before) + 1} saved versions, so --version {version} does not exist.")
                start += f"{before[version - 2]}/"
            else:
                start = f"{FOLDER}/{server}/{SETTINGS}/"
            names = [name for name in every if name.startswith(start) and FILE.fullmatch(name.removeprefix(start))]
            if names:
                return {name.removeprefix(start): _run(place, "show", f"FETCH_HEAD:{name}") for name in names}, before
    raise ToolError(f"{repository} has no saved settings of {server}.")


def _keep_settings(target: Path, saved: dict[str, str], versions: int) -> None:
    """Keep the files of mcp/configs that are on the branch before others replace them. Pipelines have only their newest version."""
    old = {path.name: path.read_text(encoding="utf-8") for path in (target / SETTINGS).glob("*") if path.is_file()}
    if old and old != {name: text for name, text in saved.items() if "/" not in name}:
        place = target / HISTORY / datetime.now().strftime("%Y%m%d-%H%M%S")
        place.mkdir(parents=True, exist_ok=True)
        for name, text in old.items():
            (place / name).write_text(text, encoding="utf-8")
    for place in sorted((target / HISTORY).glob("*"), reverse=True)[versions - 1 :]:
        shutil.rmtree(place)


def _add_server(folder: Path, server: dict, saved: dict[str, str], versions: int) -> None:
    target = folder / FOLDER / server["server"]
    target.mkdir(parents=True, exist_ok=True)
    (target / SERVER_FILE).write_text(json.dumps(server, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _keep_settings(target, saved, versions)
    shutil.rmtree(target / SETTINGS, ignore_errors=True)  # a file that the server no longer has
    for name, text in saved.items():
        (target / SETTINGS / name).parent.mkdir(parents=True, exist_ok=True)
        (target / SETTINGS / name).write_text(text, encoding="utf-8")
    (folder / "README.md").write_text(_overview(folder, server["server"]), encoding="utf-8")


def _add_patches(folder: Path, settings: DbBranchConfig) -> None:
    results = load_result_dir()
    if results is None or not (patches := Records(results).patches()):
        return
    target = folder / FOLDER / settings.server
    target.mkdir(parents=True, exist_ok=True)
    public, addresses, branches = public_patches(patches, settings.publish_details), {}, {}
    pushed: dict[tuple[str, str], bool] = {}
    merged: dict[tuple[str, str], dict] = {}
    for patch, entry in zip(patches, public, strict=True):
        for name, run_id in (("failed", patch.failed_run), ("verified", patch.verified_run)):
            entry[f"{name}_commit"], branch = source_of_run(results, run_id)
            if settings.publish_details:
                entry[f"{name}_branch"] = redact(branch)
        if settings.publish_details and patch.project:
            if patch.project not in addresses:
                with suppress(ToolError):  # the project can be gone
                    place = load_projects().find(patch.project)
                    if address := public_repository(place):
                        addresses[patch.project], branches[patch.project] = address, public_branches(place)
            entry |= {"project": redact(patch.project), "repository": addresses.get(patch.project, "")}
            entry["public_branches"] = sorted({entry["failed_branch"], entry["verified_branch"]} & branches.get(patch.project, set()))  # only these get a link
            if address := entry["repository"]:
                entry["not_pushed"] = []
                for commit in {entry[key].rstrip("+") for key in ("failed_commit", "commit", "verified_commit")} - {""}:
                    if (address, commit) not in pushed:
                        pushed[address, commit] = is_pushed(load_projects().find(patch.project), address, commit)
                    if not pushed[address, commit]:
                        entry["not_pushed"].append(commit)
                if fixed := (entry["commit"] or entry["verified_commit"]).rstrip("+"):
                    if (address, fixed) not in merged:
                        token = ""
                        with suppress(ToolError):
                            token = read_token(address)
                        merged[address, fixed] = merge_of(load_projects().find(patch.project), address, fixed, token) if pushed[address, fixed] else {"merge": "", "pull_request": None}
                    entry |= merged[address, fixed]
                    if patch.merged_into:  # this server has done it, maybe into another branch than the default one
                        entry["merge"] = patch.merged_into
            if entry["repository"] and redact(patch.diff).replace("@\u200b", "@") == patch.diff:  # its source is public, and the change names nothing of this server
                entry["file"] = f"{PATCH_FOLDER}/{patch.patch_id}.diff"
    shutil.rmtree(target / PATCH_FOLDER, ignore_errors=True)  # a project that is private now has no files any more
    for patch, entry in zip(patches, public, strict=True):
        if "file" in entry:
            (target / PATCH_FOLDER).mkdir(exist_ok=True)
            (target / entry["file"]).write_text(patch.diff.rstrip("\n") + "\n", encoding="utf-8")
    data = {"server": settings.server, "patches": public}
    (target / PATCH_FILE).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _add_ai_logs(folder: Path, settings: DbBranchConfig) -> None:
    """Add what the local LLM was asked about the logs of a job, and its answers. An entry never changes, so only new ones are written.

    An analysis and work on the source are not added. One that somebody has removed from the log of the server is removed here too, and each one of an AI agent. Those of the local LLM that are older than the log stay.
    """
    target = folder / FOLDER / settings.server / ai_log.FOLDER
    try:
        entries = ai_log.entries(MOST_AI_LOGS)
        oldest, entries = min((entry["id"] for entry in entries), default=""), [entry for entry in entries if ai_log.result_of(entry)]
        known = {entry["id"] for entry in entries}
        for saved in target.glob("*.json"):
            if f"-{ai_log.LOCAL_LLM}-" not in saved.stem or oldest and saved.stem >= oldest and saved.stem not in known:
                saved.with_suffix(".log").unlink(missing_ok=True)
                saved.unlink()
        for entry in entries:
            if not ai_log.ENTRY_ID.fullmatch(entry["id"]) or (target / f"{entry['id']}.json").exists():
                continue
            data, text = ai_log.public_entry(entry, settings.publish_details)
            target.mkdir(parents=True, exist_ok=True)
            if text:
                (target / f"{entry['id']}.log").write_text(text, encoding="utf-8")
            (target / f"{entry['id']}.json").write_text(json.dumps(data | {"server": settings.server, "log": f"{entry['id']}.log" if text else ""}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (ToolError, OSError, KeyError, TypeError, AttributeError) as exc:  # the result is more important
        print(f"The AI logs are not on the DB Branch: {exc}", file=sys.stderr)


def build_site(repository: str) -> str:
    """Start the workflow github_pages.yaml, which adds the results of all db branches. Return why it did not start."""
    request = urllib.request.Request(
        f"{API}/repos/{repository}/dispatches",
        data=json.dumps({"event_type": "db-result"}).encode(),
        headers={"Authorization": f"Bearer {read_token()}", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30):
            return ""
    except (OSError, ToolError) as exc:
        return f"The site is not built again: {exc}"


def wait_for_page(published: Published, seconds: float = PAGE_SECONDS) -> bool:
    """Wait until the site shows the report, so that nobody gets a link to a missing page."""
    if not published.page or published.problem:
        return False
    end, attempt = time.monotonic() + seconds, 0
    while True:
        attempt += 1
        try:  # another address each time, because a missing page is cached
            with urllib.request.urlopen(f"{published.page}?attempt={attempt}", timeout=10):
                return True
        except OSError:
            if time.monotonic() >= end:
                return False
        time.sleep(min(10, seconds))


def public_logs(results: ResultFolder, reports: list[PipelineReport]) -> dict[str, tuple[str, str]]:
    """Return the name, title, and end of each log of the last run, and of the first failed run, without internal details."""
    failed = next((report for report in reports if not report.passed), reports[-1])
    logs = {}
    steps = {Path(step.log).name for report in reports for step in report.steps if step.log}
    for repetition in dict.fromkeys((failed.repetition, reports[-1].repetition)):
        of_tests = {test_file(results.path / repetition, name, ".log") for name in results.tests if TEST_ID.fullmatch(name)}
        for path in run_files(results.path / repetition, "*.log"):
            if path in of_tests and path.name not in steps:
                continue  # see public_tests
            lines, before = _lines(path)
            if len(logs) == MOST_LOGS:
                break
            if not any(line.strip() for line in lines):
                if path.name not in steps:
                    continue
                lines = ["This step has printed nothing."]
            title = _file_name(path.relative_to(results.path).as_posix())
            logs[title.replace("/", "-")] = (title, _public_text(lines, before))
    return logs


def _lines(log: Path) -> tuple[list[str], int]:
    """Return the end of a log, and how many lines are before it. A log of a night can be too large for the memory."""
    with log.open(encoding="utf-8", errors="replace") as file:
        end, number = deque(maxlen=LOG_LINES + MORE_LINES), 0
        for line in file:
            end.append(line)
            number += 1
    lines = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", "".join(end)).splitlines()
    return lines, number - len(end)


def _public_text(lines: list[str], before: int = 0) -> str:
    """Return the end of a log without internal details."""
    lines = [re.sub(r"\bb(['\"])(?:(?!\1).)*\\x.*?\1", "<bytes>", line) for line in lines]  # can be addresses of other devices
    text = [re.sub(r"[^\t\x20-\x7e\xa0-\uffff]", "?", line)[:LINE_CHARACTERS] for line in redact("\n".join(lines)).split("\n")]
    if len(text) > LOG_LINES:
        text = [f"... the first {before + len(text) - LOG_LINES} lines are only on the server", *text[-LOG_LINES:]]
    return "\n".join(text) + "\n"


def public_tests(data: dict, run: Path, details: bool) -> dict[str, str]:
    """Return the log and the JSON file of each CT_ID and DV_ID of the last run, and write the names of both files into the data. Texts are published only with details."""
    files = {}
    for name in [name for name in data["tests"] if TEST_ID.fullmatch(name)][:MOST_TESTS]:
        if not (path := test_file(run, name, ".json")):
            continue  # not in the last run
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            public = {"run_id": data["run_id"], "server": data["server"], **{key: saved[key] for key in ("test_id", "status", "mode", "seconds")}}
        except (OSError, ValueError, KeyError, TypeError):
            continue
        public |= {key: saved[key] for key in ("category", "fixture_id", "ended", "interfaces", "equipments", "tools", "metrics", "statistics") if key in saved}
        if details:
            public["sub_tests"] = [{key: redact(str(value)) for key, value in entry.items()} for entry in saved.get("sub_tests", [])]
        entry = data["tests"][name]
        if details and (log := test_file(run, name, ".log")):
            entry["log"] = log.name
            files[log.name] = _public_text(*_lines(log))
        entry["json"] = path.name
        files[path.name] = json.dumps(public | {"log": entry.get("log", "")}, indent=2) + "\n"
    return files


def public_steps(data: dict, report: PipelineReport, logs: dict[str, tuple[str, str]], details: bool) -> dict[str, str]:
    """Return the JSON file of each step of the last run, and write the names of both files into the data. Texts of errors are published only like logs."""
    files = {}
    for step, entry in zip(report.steps, data["last_run"]):
        if not step.log or not (path := step_file(Path(step.log))):
            continue  # it did not run
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            tests = [redact(str(name)) for name in saved["tests"]]
            public = {"run_id": data["run_id"], "server": data["server"], "started": str(saved["started"]), **entry, "tests": {name: data["tests"][name] for name in tests if name in data["tests"]}}
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if details:
            public |= {"failure": redact(step.failure), "issues": [{key: redact(value) if isinstance(value, str) else value for key, value in asdict(issue).items()} for issue in step.issues]}
        log, name = _file_name(Path(step.log).name), _file_name(path.name)
        entry |= {"started": str(saved["started"]), "log": log if log in logs else "", "json": name, "tests": tests}
        files[name] = json.dumps(public | {"log": entry["log"]}, indent=2) + "\n"
    return files


def other_logs(data: dict, logs: dict[str, tuple[str, str]]) -> str:
    """Return a table of the logs that belong to no step of the last run, such as the UART, or a step of the first failed run."""
    rows = []
    for name in logs.keys() - {step.get("log") for step in data["last_run"]}:
        repetition, what = re.fullmatch(r"(?:(run-\d+)-)?(?:log-)?(.+)\.log", name).groups()
        rows.append(f"| {what} | {repetition or '-'} | [Log]({data['run_id']}/{name}) |\n")
    return "\n### Run Logs\n\n| Of | Run | Log |\n|---|---|---|\n" + "".join(sorted(rows)) if rows else ""


def _file_name(name: str) -> str:
    return re.sub(r"[^\w./-]", "_", redact(name))


def public_data(config: PipelineConfig, results: ResultFolder, reports: list[PipelineReport], server: str) -> dict:
    """Return what may be public: no paths, no addresses, and no text from logs."""
    failed, known = [name for report in reports for name in failed_steps(report)], describe_tests(results.tests)
    target_board, equipment = tested_hardware(config)
    target_board = board_of_designs(target_board, results.hw_ids)
    hw_ids = lambda name: list(filter(None, [hw_of_test(name)])) if name.startswith("DV-") else results.hw_ids  # noqa: E731
    environment = (results.environment or describe_environment(config, results.board, results.hw_ids)) | {"Server": server}
    return {
        "run_id": results.path.name,
        "server": server,
        "kind": {"test": "test", "CI": "ci-cd", "CD": "ci-cd"}.get(config.kind, "pipeline"),  # which page shows it
        "pipeline": config.name if config.kind != "test" else config.variables["TEST_ID"],
        "test_id": config.variables.get("TEST_ID", ""),
        "fixture_mode": config.variables.get("FIXTURE_MODE", ""),
        "board": results.board,
        "target_board": target_board,
        "equipment": equipment,
        "hw_ids": results.hw_ids,
        "source": environment["Source of the board"],
        "environment": environment,
        "sec_run_interval": results.interval,
        "builds": reports[-1].builds,
        "ci_cd": ci_cd_results(reports),
        **{key: (results.summary or {}).get(key) for key in ("started", "ended", "total_seconds")},  # of all runs, with the pauses
        "last_run_seconds": reports[-1].total_seconds,
        "statistics": asdict(measure(reports)),
        "failed_steps": sorted(set(failed)),
        "last_run": [
            {"step": f"{step.stage}.{step.name}", "status": step.status, "seconds": step.seconds, "values": step.values}
            for step in reports[-1].steps
        ],
        "tests": {redact(name): test | known[name] | {"hw_ids": hw_ids(name)} for name, test in results.tests.items()},
    }


# scripts/add_results.py makes a box of each of these for MkDocs
TERMS, WHY = "**Terms:**", "**Why this test:**"
MEASURED, PICTURE = "**What the values mean:**", "**What the picture shows:**"


def public_page(data: dict, captures: list[tuple[str, str]], more: str = "", logs: str = "", recordings: Iterable[str] = (), site: str = "") -> str:
    """Return the result page: the environment, the summary with the steps and the other logs, all tables with a link to each log and JSON file, then more, and at last the values and pictures of each test."""
    def picture(title: str, link: str) -> list[str]:
        """A picture shows the important part; its recording has all samples."""
        name = f"{link.removesuffix('.svg')}.vcd"
        if name not in recordings:
            return [f"![{title}]({link})"]
        viewer = f"[open in the browser]({VIEWER}{urllib.parse.quote(f'{site}/{name}', safe='')}), or " if site else ""
        return [f"![{title}]({link})", "", f"All samples: {viewer}[download for GTKWave]({name})"]

    day, tests = data["run_id"], data["tests"]
    steps = data["last_run"] if any("json" in step for step in data["last_run"]) else []
    kind = data.get("kind", "test")
    word = short_name(tests or [data["test_id"]])
    title, summary = {"pipeline": ("Pipeline Result", "PIPELINE Summary"), "ci-cd": ("CI/CD Result", "CI/CD Summary")}.get(kind, (f"{word} Result", f"{word} Summary"))
    ids = [("PIPELINE_ID", data["pipeline"])] if data["pipeline"] != data["test_id"] and kind != "ci-cd" else []
    ids += [(id_name([data["test_id"]]), data["test_id"])] if data["test_id"] else []
    lines = [
        f"# {data['pipeline'] if kind == 'pipeline' else data['test_id'] or data['pipeline']} {title}",
        "",
        *environment_table(data.get("environment", {}), data.get("builds", {})),
        "",
        *result_table(summary, data, day, ids, data["failed_steps"]),
        f"| Report | [JSON]({day}.json) |",
    ]
    if steps or data["pipeline"] != data["test_id"]:  # a test of before each step had its files
        lines += ["", "### Run Steps", "", *which_run(data["statistics"]["runs"]), "| Step | Result | Started | Seconds | Values | Log, JSON |", "|---|---|---|---|---|---|"]
    for step in steps or (data["last_run"] if data["pipeline"] != data["test_id"] else []):
        values = ", ".join(f"{name} = {value:g}" for name, value in step["values"].items())
        lines.append(f"| {step['step']} | {step['status']} | {_moment(step.get('started')) or '-'} | {step['seconds']:g} | {values or '-'} | {file_links([step], data['run_id'] + '/')} |")
    if (steps or data["pipeline"] != data["test_id"]) and data.get("last_run_seconds") is not None:
        lines.append(f"| **Total** | | | **{data['last_run_seconds']:g}** | | |")
    lines += logs.rstrip("\n").split("\n") if logs else []
    if data.get("ci_cd"):
        lines += ["", "## CI / CD", "", *ci_cd_table(data["ci_cd"])]  # the table of the steps has their files
    if tests:
        lines += ["", f"## {short_name(tests)}", "", *summary_table(tests, "", steps, f"{data['run_id']}/")]
    lines += more.rstrip("\n").split("\n") if more else []
    lines += ["", f"## {word} Details"] if tests else []
    for name, test in tests.items():
        own = [(title.removeprefix(f"{name}: "), link) for title, link in captures if title.startswith(f"{name}: ")]
        texts = (("Description", "description"), ("Category", "category"), ("Fixture ID", "fixture_id"))
        facts = [(title, _cell(test[key] or "")) for title, key in texts]
        facts += [("Sources", test.get("sources"))]  # links to designs and data of others
        facts += [("Fixture mode", test["mode"]), ("Result", "FAIL" if test["failed"] else "PASS" if test["passed"] else "SKIP")]
        if steps or test.get("json"):
            facts += [("Log, JSON", file_links(files_of(name, test, steps), f"{data['run_id']}/"))]
        lines += ["", f"### {_title(name)}", "", "| Item | Value |", "|---|---|"]
        lines += [f"| {title} | {value} |" for title, value in facts if value]
        if test["values"]:
            lines += ["", "| Measurement | Last run | Lowest | Highest |", "|---|---:|---:|---:|"]
            lines += [f"| {_title(key)} | {last:g} | {low:g} | {high:g} |" for key, (low, high, last) in test["values"].items()]
        if test.get("terms"):  # the tables come first, and the explanations below them
            lines += ["", TERMS, "", *(f"- **{word}**: {meaning}" for word, meaning in test["terms"].items())]
        if test.get("why"):
            lines += ["", f"{WHY} {test['why']}"]
        if test["values"] and test.get("measured"):
            lines += ["", f"{MEASURED} {test['measured']}"]
        if own and test.get("picture"):
            lines += ["", f"{PICTURE} {test['picture']}"]
        for title, link in own:
            lines += ["", f"**{title}**", "", *picture(title, link)]
    others = [(title, link) for title, link in captures if not any(title.startswith(f"{name}: ") for name in tests)]
    if others:
        lines += ["", "## Captures"]
    for title, link in others:
        lines += ["", f"### {title}", "", *picture(title, link)]
    return "\n".join(lines) + "\n"


def _moment(text: str | None) -> str:
    """Return for example "2026-01-15 10:00:42" from a time in a report."""
    return text[:19].replace("T", " ") if text else ""


def _title(text: str) -> str:
    return re.sub(r"[\[\]\n|`<>*]", " ", redact(text))


def _image_name(path: Path, job: Path) -> str:
    return re.sub(r"[^\w.-]", "_", "-".join(path.relative_to(job).parts))


def describe_tests(names: Iterable[str]) -> dict[str, dict]:
    """Return what the tests check, from their markers in mcp/pytest. Other tests get empty texts."""
    keys = ("description", "category", "fixture_id", "picture", "sources", "why", "measured")
    try:
        known = {test["test_id"]: test for test in read_tests(tests_folder())}
    except (ToolError, OSError, ValueError, LookupError, SyntaxError):
        known = {}
    return {name: {key: str(known.get(name, {}).get(key, "")) for key in keys} | {"terms": known.get(name, {}).get("terms", {})} for name in names}


def _block(text: str) -> str:
    return "```text\n" + text.replace("```", "'''")[:20_000] + "\n```\n"


def remote_url(repository: str) -> str:
    return f"https://github.com/{repository}.git"


def _git(folder: Path, *arguments: str) -> subprocess.CompletedProcess:
    """Run Git without the settings of the user. The token is in the environment, where other accounts cannot see it."""
    environment = {
        "PATH": os.environ.get("PATH", os.defpath), "HOME": str(folder), "LC_ALL": "C",
        "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
    }  # fmt: skip
    environment |= git_login()
    command = ["git", "-c", "user.name=lnxdev-mcp", "-c", "user.email=lnxdev-mcp@localhost", *arguments]
    try:
        return subprocess.run(command, cwd=folder, env=environment, capture_output=True, text=True, timeout=GIT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ToolError(f"git {arguments[0]} failed: {exc}") from exc


def _run(folder: Path, *arguments: str) -> str:
    process = _git(folder, *arguments)
    if process.returncode:
        raise ToolError(f"git {arguments[0]} failed: {_reason(process.stderr)}")
    return process.stdout


def _reason(errors: str) -> str:
    lines = [line for line in errors.splitlines() if line.startswith(("fatal:", "error:", "remote:", " !"))]
    text = " ".join(lines or errors.splitlines())[:400]
    if any(sign in text for sign in ("403", "Authentication failed", "could not read Username", "Permission")):
        text += " The GitHub token needs the permission Contents: Read and write for this repository."
    return text


def published_jobs(settings: DbBranchConfig) -> set[str]:
    """Return the RUN_IDs of all reports of this server, on all its branches."""
    found, url = set(), remote_url(settings.repository)
    with tempfile.TemporaryDirectory(prefix="db-branch-") as place:
        folder = Path(place)
        _run(folder, "init", "--quiet")
        for branch in re.findall(r"refs/heads/(db_result_\d{2,})$", _run(folder, "ls-remote", "--heads", url, "refs/heads/db_result_*"), re.MULTILINE):
            _run(folder, "fetch", "--quiet", "--depth=1", "--filter=blob:none", url, f"refs/heads/{branch}")  # only the names
            for name in _run(folder, "ls-tree", "-r", "--name-only", "FETCH_HEAD", f"{FOLDER}/").splitlines():
                server, _, file = name.removeprefix(f"{FOLDER}/").partition("/")
                if server in (settings.server, *settings.former_names) and "/" not in file and file.endswith(".md"):
                    found.add(file.removesuffix(".md"))
    return found


def _open(folder: Path, settings: DbBranchConfig) -> str:
    """Check out the newest db branch of this server without its history, or begin the next free number. Return its name.

    A branch belongs to the server whose folder is the only one on it, also under a former name. Nothing has to be set.
    """
    url = remote_url(settings.repository)
    heads = _run(folder, "ls-remote", "--heads", url, "refs/heads/db_result_*")
    numbers = [int(number) for number in re.findall(r"refs/heads/db_result_(\d{2,})$", heads, re.MULTILINE)]
    _run(folder, "init", "--quiet")
    _run(folder, "remote", "add", "origin", url)
    for number in sorted(numbers, reverse=True):
        branch = f"db_result_{number:02}"
        _run(folder, "fetch", "--quiet", "--depth=1", "origin", f"refs/heads/{branch}")
        names = _run(folder, "ls-tree", "-r", "--name-only", "FETCH_HEAD", f"{FOLDER}/").splitlines()
        servers = {name.removeprefix(f"{FOLDER}/").split("/")[0] for name in names}
        if not servers or not servers <= {settings.server, *settings.former_names}:
            continue  # of another server
        if sum(name.count("/") == REPORT_DEPTH and name.endswith(".json") and not name.endswith((f"/{SERVER_FILE}", f"/{PATCH_FILE}")) for name in names) >= MOST_REPORTS:
            break
        _run(folder, "checkout", "--quiet", "--detach", "FETCH_HEAD")
        return branch
    return f"db_result_{max(numbers, default=-1) + 1:02}"


def _add(folder: Path, data: dict, page: str, images: dict[str, Path], logs: dict[str, str]) -> None:
    target = folder / FOLDER / data["server"]
    (target / data["run_id"] if images or logs else target).mkdir(parents=True, exist_ok=True)
    for name, image in images.items():
        (target / name).write_bytes(image.read_bytes())
    for name, text in logs.items():
        (target / name).write_text(text, encoding="utf-8")
    (target / f"{data['run_id']}.md").write_text(page, encoding="utf-8")
    (target / f"{data['run_id']}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (folder / "README.md").write_text(_overview(folder, data["server"]), encoding="utf-8")


def _settings_list(folder: Path, server: str) -> list[str]:
    """Return a table with a link to each saved settings file of the server."""
    place = folder / FOLDER / server / "settings"
    files = sorted(path.relative_to(place).as_posix() for path in place.rglob("*") if path.is_file())
    if not files:
        return []
    kinds = {"target_boards.toml": "Boards", "server.toml": "The server itself: folders, local LLM, issues, DB Branch"}
    lines = ["## Server Settings", "", f"The settings of {server}, without private values. After a new installation, `lnxdev-cli config --restore {server}` brings them back.", ""]
    lines += ["| File | What |", "|---|---|"]
    for name in files:
        what = kinds.get(name) or ("Instruments" if name.startswith(("test_equipments.", "pytest.")) else "OpenOCD, for a board" if name.endswith(".cfg") else "Own pipeline")
        lines.append(f"| [{name}]({FOLDER}/{server}/settings/{name}) | {what} |")
    if before := sorted((path.name for path in (folder / FOLDER / server / HISTORY).glob("*")), reverse=True):
        lines += ["", "The versions before. Only the files of `mcp/configs` are kept, because the pipelines follow the target:", "", "| Version | Used until | Take it |", "|---|---|---|"]
        for number, name in enumerate(before, 2):
            lines.append(f"| {number} | [{name}]({FOLDER}/{server}/{HISTORY}/{name}) | `lnxdev-cli config --restore {server} --version {number} --write` |")
    return [*lines, ""]


def _overview(folder: Path, server: str) -> str:
    """Return the first page of the branch, written again from all reports."""
    reports = []
    for path in (folder / FOLDER).glob("*/*.json"):
        try:
            data = new_names(json.loads(path.read_text(encoding="utf-8")))
            passed = "failed" if data["statistics"]["failed_runs"] else "passed"
            test_id = data.get("test_id") or "-"
            pipeline = data["pipeline"] if data["pipeline"] != test_id else "-"  # a single test has no pipeline
            row = f"| [{data['run_id']}]({FOLDER}/{data['server']}/{data['run_id']}.md) | {data['server']} | {test_id} | {pipeline} "
            row += f"| {data['board']} | **{passed}**<br/>{data['statistics']['runs'] - data['statistics']['failed_runs']} / {data['statistics']['runs']} |"
            reports.append((data["run_id"], row))
        except (OSError, ValueError, KeyError, TypeError):
            continue  # a file that somebody has changed
    reports.sort(reverse=True)
    lines = [f"# Test Results of {server}", "", f"This branch belongs to {server}: only this server writes here. Do not merge, edit, or delete this branch.", ""]
    lines += [*_settings_list(folder, server), "## Results", ""]
    lines += ["| Job | Server | CT_ID or DV_ID | Test Pipeline | Board | Result |", "|---|---|---|---|---|---|"]
    lines += [row for _, row in reports[:MOST_ROWS]]
    if len(reports) > MOST_ROWS:
        lines += ["", f"The latest {MOST_ROWS} of {len(reports)} reports. All are in `{FOLDER}`."]
    return "\n".join(lines) + "\n"


def _push(folder: Path, settings: DbBranchConfig, branch: str, message: str, last: bool) -> bool:
    """Return False if another server has taken this branch, or another job of this server was faster."""
    _run(folder, "add", "--all")
    if not _run(folder, "status", "--porcelain"):
        return True  # this report is already there
    _run(folder, "commit", "--quiet", "--message", message)
    process = _git(folder, "push", "--quiet", "origin", f"HEAD:refs/heads/{branch}")  # never with force
    if process.returncode == 0:
        return True
    faster = any(sign in process.stderr for sign in ("fetch first", "non-fast-forward", "cannot lock ref", "already exists"))
    if faster and not last:
        return False
    raise ToolError(f"git push failed: {_reason(process.stderr)}")
