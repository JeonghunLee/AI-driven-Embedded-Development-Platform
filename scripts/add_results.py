"""Add the test results of all db branches (db_result_00, db_result_01, ...) to docs/tests, before MkDocs builds the site.

    python scripts/add_results.py            # GitHub Actions does this; mkdocs serve uses scripts/show_results.py instead
    python scripts/add_results.py --index docs/tests/index.md

The servers write these branches with mcp/pipeline_runner/db_branch.py. It uses only the standard library, because the
site can be built from an older release that does not have this file.
"""

import argparse
import io
import json
import re
import runpy
import subprocess
import tarfile
import textwrap
import tomllib
import urllib.parse
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path

RESULTS = "docs/tests"
PARTS = ("issue-continuous-table", "issue-table", "db-list", "server-list", "continuous-table", "recent-table")  # markers; the pages Pipeline, CI/CD, CT, Patch, and Hardware Results have the same ones
ALL_ROWS = 200  # of the GitHub issues
FEW = 5  # in each tab on the page of a server
RECENT = 30
MOST_TESTS = 2  # of a pipeline in one row; the result page has all
PAGES = {"test": ("ct-results.md", "CT Results"), "pipeline": ("pipeline-results.md", "Pipeline Results")}
SERVER_FILE, SERVER_PAGE = "server.json", "all-servers.md"
PATCH_FILE, PATCH_PAGE, PATCH_FOLDER = "patches.json", "patch-results.md", "patches"
PATCH_ID = re.compile(r"PT-[A-Z0-9]+-\d{3}")
AI_FOLDER = "ai-logs"  # one JSON file and one log for each request to an AI; its result has it in Run Logs
RESULT_PATH = re.compile(r"/result/(?:[\w.-]+/)+?(\d{8}-\d{6}-[\w.-]+)/")  # the RUN_ID in the path of a file
READ_FILE = re.compile(r"/(run-\d+)-(?:log-)?([\w.-]+?)\.\w+(?:,|$)")  # the file of a result that an AI has read
AI_NAMES = {"local-llm": "Local LLM"}  # only its requests are shown; an analysis by an AI agent stays on its server
CI_CD, CI_CD_PAGE, CI_CD_TITLE = "ci-cd", "ci-cd-results.md", "CI/CD Results"  # CI_ID and CD_ID
HW_PAGE = "hardware-results.md"  # each version of a design
ONLY_DESIGN, NOT_BUILT = "(only its design)", "Not in a board yet"  # as in result_folders.py
HW_ID = re.compile(r"HW-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}")
CI_CD_ID = re.compile(r"(?:CI|CD)-[A-Z0-9]+-\d{3}")
EARLIER_ISSUES = {  # before results had the number of their issue
    "20261226-085004-board-test": 9, "20261226-085144-board-test": 10, "20261226-130508-board-test": 11,
    "20261226-131434-board-test": 12, "20261226-133004-board-test": 13, "20261226-141330-board-test": 14,
}  # fmt: skip
SAME = 10  # results of the same test on a result page
JOB = re.compile(r"[\w.-]+")
# All lists have the same order, and the newest row is the first one: Date with the issue, BOARD_ID, the other IDs, Mode, Result, how many runs, Server with DB Branch, Log with JSON.
ISSUE_DATE = "Date, Total Time, GitHub Issue"  # the first column of all results that an issue has asked for


def git(*arguments: str) -> str:
    return subprocess.run(["git", *arguments], check=True, stdout=subprocess.PIPE, encoding="utf-8", timeout=600).stdout  # a build that waits forever says nothing


def fetch() -> list[str]:
    """Return the db branches, the newest first."""
    heads = git("ls-remote", "--heads", "origin", "refs/heads/db_result_*")
    numbers = sorted(re.findall(r"refs/heads/db_result_(\d{2,})$", heads, re.MULTILINE), key=int, reverse=True)
    for number in numbers:
        git("fetch", "--quiet", "--depth=1", "origin", f"+refs/heads/db_result_{number}:refs/remotes/origin/db_result_{number}")
    return [f"db_result_{number}" for number in numbers]


def date_of(data: dict) -> str:
    day = data["run_id"]
    return f"{day[:4]}-{day[4:6]}-{day[6:8]} {day[9:11]}:{day[11:13]}"


def run_time(data: dict) -> str:
    """Return how long all runs of a job took. Older results have only the time of each step, which is enough for a single run."""
    seconds, about = data.get("total_seconds"), ""
    if type(seconds) not in (int, float):
        if data.get("statistics", {}).get("runs") != 1 or not data.get("last_run"):
            return ""
        seconds, about = round(sum(step["seconds"] for step in data["last_run"]), 1), "about "
    if seconds < 60:
        return f"{about}{seconds:g} s"
    minutes, rest = divmod(round(seconds), 60)
    return about + (f"{minutes} min {rest} s" if minutes < 60 else f"{minutes // 60} h {minutes % 60} min")


def when(data: dict, address: str = "") -> str:
    """Return the first cell of a row: the date, as a link to the result, how long the job took, and the GitHub issue, if one has asked for it."""
    date = f"[{date_of(data)}]({address or data['server'] + '/' + data['run_id'] + '.md'})"
    return "<br/>".join(filter(None, (date, run_time(data), issue_link(data))))


def test_of(data: dict) -> tuple[str, str]:
    """Results with the same test and the same board can be compared."""
    return data.get("test_id") or data["pipeline"], data["board"]


def kind_of(data: dict) -> str:
    return data.get("kind") or ("test" if data.get("test_id") else "pipeline")  # older results have no kind


def known_servers(servers: dict[str, dict]) -> dict[str, str]:
    """Return the current name for each name of a server that has a page, also for the names that it had before."""
    known = {}
    for name, data in servers.items():
        former = data.get("former_names", "")
        known |= {old: name for old in (former.split(", ") if isinstance(former, str) else ()) if JOB.fullmatch(old)}
    return known | {name: name for name in servers}


def server_link(name: str, known: dict[str, str], folder: str = "") -> str:
    """Link the name of a server to its page. The results stay in the folder with the old name, so links to them still work."""
    return f"[{known[name]}]({folder}{known[name]}/server.md)" if name in known else name


def repository(config: Path = Path("mkdocs.yml")) -> str:
    """Return the address of the project on GitHub, or ""."""
    address = re.search(r"^repo_url: (https://\S+?)/?$", config.read_text(encoding="utf-8"), re.MULTILINE) if config.is_file() else None
    return address[1] if address else ""


def design_link(hw_id: str, folder: str = "") -> str:
    """Name the board that is built from a design, such as an evaluation board. "" if nobody has built it yet."""
    file = Path("mcp/pipeline_runner/hw_ids.toml")
    board = tomllib.loads(file.read_text(encoding="utf-8")).get(hw_id, {}).get("board") if file.is_file() else None
    return f"[{board}]({folder}../hardware/overview.md#hw_id-versions-of-a-design) {ONLY_DESIGN}" if board else ""


def board_link(data: dict, known: dict[str, str], folder: str = "") -> str:
    """Link a board to its connections and settings, on the page of its server. Several boards are below each other."""
    board, server = data.get("target_board", data["board"]), known.get(data["server"])
    if board in ("none", "imitated (mock)", "NoBoard", NOT_BUILT) or board.endswith(ONLY_DESIGN):  # a design was checked: name the board that it belongs to
        names = [test["hw_ids"] for name, test in data.get("tests", {}).items() if name.startswith("DV-") and test.get("hw_ids")]
        if links := {design_link(hw_id, folder) for hw_ids in names for hw_id in hw_ids} - {""}:
            return "<br/>".join(sorted(links))
        if any(HW_ID.fullmatch(hw_id) for hw_ids in names for hw_id in hw_ids):
            return NOT_BUILT
    if not server or board in ("none", "-", "", "imitated (mock)", "NoBoard", NOT_BUILT) or "[" in board:
        return board
    return "<br/>".join(f"[{name}]({folder}{server}/server.md#{board_anchor(name)})" for name in board.split(", "))


def board_anchor(board: str) -> str:
    """Return the address of a board on the page of its server: that of its heading. The name can have "(virtual)" behind it."""
    return re.sub(r"[^\w-]", "", board.partition(" ")[0]).lower()


def pipeline_link(name: str) -> str:
    """Link a pipeline to its folder on GitHub, with its settings, its steps, and its README. A server can also have pipelines of its own."""
    known = JOB.fullmatch(name) and Path("mcp/pipeline_runner", name, f"{name}.toml").is_file()
    return f"[{name}]({url}/tree/main/mcp/pipeline_runner/{name})" if known and (url := repository()) else name


CI_CD_PAGES = {"CI": "pipeline/ci-cd-ct.md#continuous-integration-ci", "CD": "pipeline/ci-cd-ct.md#continuous-deployment-cd"}  # in docs
ANY_ID = re.compile(r"(?<![\w.#/-])(?:(?:PL|CI|CD|CT|DV|HW)-[A-Za-z0-9](?:[\w-]*\w)?|BD-[A-Za-z0-9](?:[\w.-]*\w)?)(?![\w.*/-])", re.ASCII)
A_FILE = re.compile(r"\.(cfg|toml|json|md|log|svg|csv|mat|vcd|txt)$")  # the name of a board can have a dot too
LINKED = re.compile(r"(\[[^\]]*\]\([^)]*\)|`[^`]*`)")  # what has a link already, or is code


def link_ids(line: str, folder: str, boards: str | set[str] = "", tests: dict[str, str] | None = None) -> str:
    """Link every ID in the row of a table that has no link yet. An ID inside a longer name, such as a RUN_ID or a step, stays as it is.

    folder leads to docs/tests, boards to the page with the boards of this server (or it is their names, on that page itself), and tests gives the address of each CT_ID and DV_ID.
    """

    def link(match: re.Match) -> str:
        name, kind = match[0], match[0][:2]
        if A_FILE.search(name):
            return name
        if kind == "PL":
            return pipeline_link(name)
        address = {
            "CI": f"{folder}../{CI_CD_PAGES['CI']}", "CD": f"{folder}../{CI_CD_PAGES['CD']}", "HW": f"{folder}{HW_PAGE}", "BD": f"{boards}#{board_anchor(name)}" if boards and isinstance(boards, str) else f"#{board_anchor(name)}" if name in boards else "",
        }.get(kind) or (tests or {}).get(name)  # fmt: skip
        return f"[{name}]({address})" if address else name

    if not line.startswith("|"):
        return line
    return "".join(part if number % 2 else ANY_ID.sub(link, part) for number, part in enumerate(LINKED.split(line)))


def link_tables(lines: list[str], folder: str, boards: str | set[str], tests: dict[str, str]) -> list[str]:
    """Link the IDs in all tables of a page. A text in a code block stays as it is, also when it looks like a table."""
    result, fence = [], ""
    for line in lines:
        mark = re.match(r" *(`{3,})", line)
        if mark and not fence:
            fence = mark[1]
        elif mark and mark[1].startswith(fence) and not line.strip(" `"):
            fence = ""
        elif not fence:
            line = link_ids(line, folder, boards, tests)
        result.append(line)
    return result


def issue_of(data: dict) -> int | None:
    """Return the number of the GitHub issue that asked for a result, or None if it was started on the server."""
    number = data.get("issue", EARLIER_ISSUES.get(data["run_id"]))
    return number if type(number) is int else None


def issue_link(data: dict) -> str:
    number = issue_of(data)
    return "" if number is None else f"[#{number}]({url}/issues/{number})" if (url := repository()) else f"#{number}"


def newest_first[T](rows: Iterable[T], job: Callable[[T], dict]) -> list[T]:
    """Sort the rows of a table by the date of their jobs. Rows of the same job stay in their order."""
    return sorted(rows, key=lambda row: job(row)["run_id"], reverse=True)


def branch_link(data: dict, folder: str = "") -> str:
    """Return the cell "DB Branch". Each server has its own branch, and the page All Servers says which one."""
    branch = data.get("db_branch", "-")
    return branch if branch == "-" else f"[{branch}]({folder}{SERVER_PAGE}#manage-servers)"


def _table(columns: str, rows: list[str]) -> str:
    return "\n".join([columns, "|" + "---|" * (columns.count("|") - 1), *rows])


def mode_of(data: dict) -> str:
    """A pipeline has no choice of the mode, but its board is real or imitated."""
    word = data["board"].split(" ")[0].lower()
    return data.get("fixture_mode") or (word if word in ("mock", "hil") else "-")


def title_of_tests(names: Iterable[str]) -> str:
    """Return the title of the table of tests in a result page: CT, DV, or both."""
    kinds = {"DV" if name.startswith("DV-") else "CT" for name in names}
    return " and ".join(sorted(kinds)) or "CT"


def test_links(data: dict, only: Iterable[str] | None = None) -> str:
    """Link the tests inside a job, or only some of them. A pipeline can have one CT_ID or DV_ID, many, or none."""
    page, names = f"{data['server']}/{data['run_id']}.md", sorted(data.get("tests", {}) if only is None else only)
    links = "<br/>".join(f"[{re.sub(r'[^\w*.-]', ' ', name)}]({page}#{name.lower()})" for name in names[:MOST_TESTS])
    return f"{links}<br/>and [{len(names) - MOST_TESTS} more]({page}#{title_of_tests(names).lower().replace(' ', '-')})" if len(names) > MOST_TESTS else links or "-"


def build_links(data: dict) -> str:
    """Name each CI_ID and CD_ID of a pipeline, with a link to the job. A pipeline that builds or flashes without them has none."""
    names = [name for name in dict.fromkeys([*(data.get("ci_cd") or {}), *data.get("builds", {})]) if CI_CD_ID.fullmatch(name)]
    return "<br/>".join(f"[{name}]({data['server']}/{data['run_id']}.md)" for name in names) or "-"


def ct_only(data: dict) -> dict | None:
    """Return a job with only its tests of a board, or None without one. A DV_ID checks the files of a design, so it is only in Hardware Results."""
    asked, tests = [name for name in (data.get("test_id") or "").split(",") if name], data.get("tests") or {}
    if not any(name.startswith("DV-") for name in [*asked, *tests]):
        return data
    left, names = {name: test for name, test in tests.items() if not name.startswith("DV-")}, [name for name in asked if not name.startswith("DV-")]
    if not (left or names and not tests):
        return None
    statistics = data["statistics"] | ({"failed_runs": max(test["failed"] for test in left.values())} if left else {})
    return data | {"tests": left, "statistics": statistics} | ({"test_id": ",".join(names)} if asked else {})


def jobs_of(results: list[dict], kind: str) -> list[dict]:
    """Return the jobs for the page CT Results or Pipeline Results, the newest first. CT Results also have the tests that ran inside a pipeline."""
    if kind == "test":
        results = [job for data in results if (kind_of(data) == kind or data.get("tests")) and (job := ct_only(data))]
    else:
        results = [data for data in results if kind_of(data) == kind]
    return sorted(results, key=lambda data: data["run_id"], reverse=True)


def result_rows(results: list[dict], kind: str, known: dict[str, str]) -> list[str]:
    rows = []
    for data in results:
        failed, runs, page = data["statistics"]["failed_runs"], data["statistics"]["runs"], f"{data['server']}/{data['run_id']}.md"
        inside = kind_of(data) == "pipeline"
        if kind == "pipeline":
            names = f"[{data['pipeline']}]({page}) | {build_links(data)} | {test_links(data)}"
        elif inside:  # only its tests count here, not for example a build that failed
            failed = max(test["failed"] for test in data["tests"].values())
            names = f"{test_links(data)} | [{data['pipeline']}]({page})"
        elif "," in (data.get("test_id") or "") and data.get("tests"):  # several tests of one job
            names = f"{test_links(data)} | -"
        else:
            names = f"[{data.get('test_id') or data['pipeline']}]({page}) | -"
        rows.append(
            f"| {when(data)} | {board_link(data, known)} | {names} | {mode_of(data)} | {result_count(runs - failed, runs)} "
            f"| {branch_link(data)} | {job_cells(data, data.get('tests') if kind == 'test' else None)} |"
        )
    return rows


def files_of(data: dict, name: str) -> dict[str, str]:
    """Return the names of the log and the JSON file of a test: its own, or in older results those of the step that has run it."""
    test = data.get("tests", {}).get(name, {})
    if test.get("json"):
        return test
    return next((step for step in reversed(data.get("last_run", [])) if name in step.get("tests", ()) and step.get("json")), {})


def files_cell(log: str, saved: str) -> str:
    """Return the cell "Log, JSON", which has both links to save a column. Links with other names, such as those of the steps of a CI_ID, get a title."""
    cells = [(title, cell) for title, cell in (("Log", log), ("JSON", saved)) if cell.strip(" -")]
    named = any(title not in cell.partition("]")[0] for title, cell in cells)
    return "<br/>".join(f"{title}: {cell}" for title, cell in cells) if named else ", ".join(cell for _, cell in cells) or "-"


def file_cells(data: dict, name: str, folder: str) -> str:
    """Return the cell "Log, JSON" of a test. Until each step had its files, the JSON was only that of the whole job."""
    files, job = files_of(data, name), f"{folder}{data['run_id']}"
    log = f"[Log]({job}/{files['log']})" if files.get("log") else "-"
    return files_cell(log, f"[JSON]({job}/{files['json']})" if files else f"[JSON]({job}.json)")


def job_cells(data: dict, only: Iterable[str] | None = None, folder: str = "") -> str:
    """Return the cell "Log, JSON" for a list. Its rows have two lines anyway, so each link gets one."""
    return _job_files(data, only, folder).replace("), [", ")<br/>[")


def _job_files(data: dict, only: Iterable[str] | None, folder: str) -> str:
    """Return the links of a job, or of some of its tests. Several logs lead to the table of the result page that has each of them."""
    job, names = f"{folder}{data['server']}/{data['run_id']}", sorted(only or ())
    if len(names) == 1:
        return file_cells(data, names[0], f"{folder}{data['server']}/")
    files = {file["log"]: file for file in ([files_of(data, name) for name in names] if names else data.get("last_run", [])) if file.get("log")}
    if len(files) == 1 and (file := next(iter(files.values()))).get("json"):
        return f"[Log]({job}/{file['log']}), [JSON]({job}/{file['json']})"
    place = title_of_tests(names).lower().replace(" ", "-") if names else "run-steps"
    return files_cell(f"[{len(files)} Logs]({job}.md#{place})" if files else "-", f"[JSON]({job}.json)")


def result_count(passed: int, runs: int) -> str:
    """Return the column Result of one job: passed or failed, and the passed runs of all runs. One run that has failed is enough for "failed"."""
    return f"**{'passed' if passed == runs else 'failed'}**<br/>{passed} / {runs}"


def result_and_count(passed: int, runs: int, latest: str) -> str:
    """Return the column Result of statistics: the result of the newest job, and below it the passed runs of all runs."""
    return f"**{latest}**<br/>{passed} / {runs} passed"


def statistics_table(columns: str, count: str, rows: list[tuple[dict, str, str, str, int, int, str]]) -> str:
    """Return a table Statistics: how often each ID has run, and its latest result. Jobs of GitHub issues and local ones have their own tables. The board, the ID, and the DB Branch are links.

    A row has its newest job, the BOARD_ID, the ID with its link, the mode, how many runs have passed, how many there were, and the latest result.
    """
    if not rows:
        return "There are no results yet."
    lines = [
        f"| {date_of(data)} | {board} | **{name}** | {mode} | {result_and_count(good, runs, latest)} | {branch_link(data)} |"
        for data, board, name, mode, good, runs, latest in newest_first(rows, lambda row: row[0])
    ]
    return _table(f"| Date | BOARD_ID | {columns} | Mode | Result<br/>({count}) | DB Branch |", lines)


def continuous_table(results: list[dict], kind: str, known: dict[str, str]) -> str:
    """Return the statistics of each test, or pipeline, on each board, mode, and server. Results are sorted, the newest first."""
    found: dict[tuple[str, ...], list] = {}  # the newest result, whether it passed, its address, the passed runs, and all runs
    for data in results:
        page = f"{data['server']}/{data['run_id']}.md"
        if kind == "pipeline":
            runs, failed = data["statistics"]["runs"], data["statistics"]["failed_runs"]
            entries = [(board_link(data, known), data["pipeline"], mode_of(data), runs, failed, page)]
        else:  # only this test decides about the board: a job can have tests of several designs
            entries = [
                (board_link(data | {"tests": {name: test}}, known), name, test["mode"], test["passed"] + test["failed"], test["failed"], f"{page}#{name.lower()}")
                for name, test in data.get("tests", {}).items()
            ]
        for board, name, mode, runs, failed, address in entries:
            if runs:  # a test that was only skipped has no result
                entry = found.setdefault((name, mode, board, known.get(data["server"], data["server"])), [data, not failed, address, 0, 0])
                entry[3] += runs - failed
                entry[4] += runs
    rows = [
        (data, board, f"[{re.sub(r'[|<>`]', ' ', name)}]({address})", mode, good, runs, "passed" if passed else "failed")
        for (name, mode, board, _), (data, passed, address, good, runs) in sorted(found.items(), key=lambda entry: entry[0])
    ]
    return statistics_table(*(("CT_ID", "Test Count") if kind == "test" else ("PIPELINE_ID", "Pipeline Count")), rows)


def result_parts(results: list[dict], kind: str, known: dict[str, str], servers: dict[str, dict]) -> dict[str, str]:
    """Return the tables of the page CT Results or Pipeline Results, by the names of their markers."""
    own = jobs_of(results, kind)
    issues, local = [data for data in own if issue_of(data) is not None], [data for data in own if issue_of(data) is None]
    name, columns = "CT_ID | PIPELINE_ID" if kind == "test" else "PIPELINE_ID | CI_ID, CD_ID | CT_ID or DV_ID", "Mode | Result | DB Branch | Log, JSON |"
    rows = result_rows(issues, kind, known)
    return {
        "issue-continuous-table": continuous_table(issues, kind, known),
        "issue-table": issue_table(f"| {ISSUE_DATE} | BOARD_ID | {name} | {columns}", rows),
        **place_parts(local, known, servers),
        "continuous-table": continuous_table(local, kind, known),
        "recent-table": recent_table(f"| Date, Total Time | BOARD_ID | {name} | {columns}", result_rows(local, kind, known)),
    }


def issue_table(columns: str, rows: list[str]) -> str:
    """Return the results that GitHub issues have asked for, and how many of them have passed."""
    failed = sum("| **failed**<br/>" in line for line in rows)
    count = f"**Jobs of GitHub issues: {len(rows)}**, {len(rows) - failed} passed, {failed} failed.\n\n"
    return count + _table(columns, rows[:ALL_ROWS]) if rows else "There are no results of GitHub issues yet."


def recent_table(columns: str, rows: list[str]) -> str:
    count = f"Latest {RECENT} of {len(rows)}.\n\n" if len(rows) > RECENT else ""
    return count + _table(columns, rows[:RECENT]) if rows else "There are no results yet."


def place_parts(local: list[dict], known: dict[str, str], servers: dict[str, dict], word: str = "Jobs") -> dict[str, str]:
    """Return the DB Branches and the servers of the results that were started without an issue. Each server stores its results in its own branch."""
    if not local:
        return dict.fromkeys(("db-list", "server-list"), "There are no results yet.")
    branches: dict[str, list[dict]] = {}
    for data in local:
        branches.setdefault(data.get("db_branch", "-"), []).append(data)
    url = repository()
    names = sorted({known.get(data["server"], data["server"]) for data in local})
    return {
        "db-list": _table(
            f"| DB Branch | {word} | Latest | Servers |",
            [f"| {f'**[{branch}]({url}/tree/{branch})**' if url else branch} | {len(jobs)} | {jobs[0].get('date') or date_of(jobs[0])} | {', '.join(sorted({known.get(job['server'], job['server']) for job in jobs}))} |" for branch, jobs in branches.items()],
        ),
        "server-list": _table(
            "| Server | OS | BOARD_ID | Equipment |",
            [_row([f"**{server_link(server, known)}**", *((servers[server]["system"][0][1], _boards(server, servers[server]), _names(servers[server]["equipment"], 0)) if server in servers else ("-", "-", "-"))]) for server in names],
        ),
    }


CI_CD_COLUMNS = "BOARD_ID | CI_ID | CD_ID | PIPELINE_ID, Patch | Mode | Result | DB Branch | Log, JSON |"


def ci_cd_counts(data: dict) -> dict[str, tuple[int, int]]:
    """Return each CI_ID and CD_ID that a job has run, also inside a pipeline, with its passed runs and all runs."""
    if kind_of(data) == CI_CD:
        runs = data["statistics"]["runs"]
        return dict.fromkeys(CI_CD_ID.findall(data["pipeline"]), (runs - data["statistics"]["failed_runs"], runs))
    counts = {name: (entry["passed"], entry["passed"] + entry["failed"]) for name, entry in (data.get("ci_cd") or {}).items() if CI_CD_ID.fullmatch(name)}
    return {name: count for name, count in counts.items() if count[1]}  # one that was only skipped has no result


def link_patches(results: list[dict], patches: list[tuple[str, dict]]) -> None:
    """Tell each job which bug it has found, and which patch it has tested."""
    runs = {data["run_id"]: data for data in results}
    for server, patch in patches:
        if not PATCH_ID.fullmatch(patch["patch_id"]):
            continue
        page = f"{server}/{PATCH_FOLDER}/{patch['patch_id']}"
        jobs = {patch["verified_run"]: "tested"} | (patch.get("jobs") or {})
        for run_id, link in [(patch["failed_run"], f"[{_text(patch['bug_id'])}]({page}.md) found"), *((run_id, f"[{patch['patch_id']}]({page}.md) {_text(why)}") for run_id, why in jobs.items())]:
            if (data := runs.get(run_id)) and not any(other.partition("]")[0] == link.partition("]")[0] for other in data.setdefault("patch_links", [])):  # two patches can be for one bug
                data["patch_links"].append(link)


def ci_cd_jobs(results: list[dict]) -> list[dict]:
    """Return the jobs for the page CI/CD Results, the newest first: also pipelines, with only their steps of a CI_ID or CD_ID."""
    jobs = []
    for data in results:
        if names := ci_cd_counts(data):
            steps = data.get("last_run", [])
            jobs.append(data if kind_of(data) == CI_CD else data | {"last_run": [step for step in steps if any(f".{name}." in f"{step['step']}." for name in names)]})
    return sorted(jobs, key=lambda data: data["run_id"], reverse=True)


def ci_cd_rows(results: list[dict], known: dict[str, str]) -> list[str]:
    """Return one row for each job with a CI_ID, a CD_ID, or both. Only a CD_ID has a board. The PIPELINE_ID leads to the result of the pipeline that has run them."""
    rows = []
    for data in results:
        counts, page = ci_cd_counts(data), f"{data['server']}/{data['run_id']}.md"
        links = ["<br/>".join(f"[{name}]({page})" for name in counts if name.startswith(kind)) or "-" for kind in ("CI", "CD")]
        links.append("<br/>".join(["-" if kind_of(data) == CI_CD else f"[{data['pipeline']}]({page})", *data.get("patch_links", [])]))
        board, mode = (board_link(data, known), mode_of(data)) if links[1] != "-" else ("-", "-")
        good, runs = min(counts.values(), key=lambda count: count[0] - count[1])  # the one that has failed most often
        rows.append(
            f"| {when(data)} | {board} | {' | '.join(links)} | {mode} | {result_count(good, runs)} "
            f"| {branch_link(data)} | {job_cells(data)} |"
        )
    return rows


def ci_cd_state(results: list[dict], known: dict[str, str]) -> str:
    """Return the statistics of each CI_ID and CD_ID on each board, mode, and server. Results are sorted, the newest first."""
    state: dict[tuple[bool, str, str, str, str], list] = {}  # CI comes before CD
    for data in results:
        for name, (good, runs) in ci_cd_counts(data).items():
            place = (board_link(data, known), mode_of(data)) if name.startswith("CD") else ("-", "-")  # CI only builds
            entry = state.setdefault((name.startswith("CD"), name, *place, known.get(data["server"], data["server"])), [data, "passed" if good == runs else "failed", 0, 0])
            entry[2] += good
            entry[3] += runs
    rows = [
        (data, board, f"[{name}]({data['server']}/{data['run_id']}.md)", mode, good, runs, latest)
        for (_, name, board, mode, _), (data, latest, good, runs) in sorted(state.items(), key=lambda entry: entry[0])
    ]
    return statistics_table("CI_ID or CD_ID", "CI/CD Count", rows)


def ci_cd_parts(results: list[dict], known: dict[str, str], servers: dict[str, dict]) -> dict[str, str]:
    """Return the tables of the page CI/CD Results, with the same markers as Pipeline Results."""
    own = ci_cd_jobs(results)
    issues, local = [data for data in own if issue_of(data) is not None], [data for data in own if issue_of(data) is None]
    return {
        "issue-continuous-table": ci_cd_state(issues, known),
        "issue-table": issue_table(f"| {ISSUE_DATE} | {CI_CD_COLUMNS}", ci_cd_rows(issues, known)),
        **place_parts(local, known, servers),
        "continuous-table": ci_cd_state(local, known),
        "recent-table": recent_table(f"| Date, Total Time | {CI_CD_COLUMNS}", ci_cd_rows(local, known)),
    }


HW_KINDS = {"ERC": "ERC", "DRC": "DRC", "SIM": "Simulation", "RTL": "RTL", "HIL": "Real Board (HIL)"}  # columns of the page Hardware Results


def hw_tests(data: dict) -> list[tuple[str, str, str, bool]]:
    """Return HW_ID, kind, DV_ID or CT_ID, and whether it has passed, for each test of a design, and of a real board for each design in it.

    A DV_ID without a design has "" as its HW_ID: it is on no other page.
    """
    found, asked = [], data.get("test_id") or ""
    ended_before = {asked: {"passed": 0, "failed": 1}} if re.fullmatch(r"DV-[A-Z]+-\d{3}", asked) and data["statistics"]["failed_runs"] else {}
    for name, test in (data.get("tests") or ended_before).items():
        kind = name.split("-")[1] if name.startswith("DV-") else "HIL" if test.get("mode") == "hil" else ""
        if kind in HW_KINDS and (test["passed"] or test["failed"]):
            names = test.get("hw_ids", [test.get("hw_id", "")])  # until version 0.14 a board had only one
            designs = [hw_id for hw_id in names if HW_ID.fullmatch(hw_id)] or ([""] if name.startswith("DV-") else [])
            found += [(hw_id, kind, name, not test["failed"]) for hw_id in designs]
    return found


HW_COLUMNS = "BOARD_ID | HW_ID | DV_ID or CT_ID | Result | DB Branch | Log, JSON |"


def hw_link(hw_id: str, data: dict) -> str:
    """Link a design to the job that has checked it."""
    return f"**[{hw_id or 'No design'}]({data['server']}/{data['run_id']}.md)**"


def boards_of_designs(servers: dict[str, dict]) -> dict[tuple[str, str], str]:
    """Return the BOARD_IDs that have a design, for each server and HW_ID. Every server has published the hw_ids of its boards."""
    found: dict[tuple[str, str], list[str]] = {}
    for server, data in servers.items():
        for part, setting, value, _ in data.get("settings", []):  # older versions have not published them
            if setting == "hw_ids" and part.startswith("Board: "):
                for hw_id in value.split(", "):
                    found.setdefault((server, hw_id), []).append(part.removeprefix("Board: "))
    return {key: ", ".join(names) for key, names in found.items()}


def board_of_design(data: dict, hw_id: str, known: dict[str, str], boards: dict[tuple[str, str], str]) -> str:
    """Return the board with this design, or that it is only a design until now. A test with real hardware names its board itself."""
    if not hw_id:
        return "-"
    real = data["board"].partition(" ")
    board = boards.get((known.get(data["server"], data["server"]), hw_id)) or (real[2] if real[0] == "HIL" else "")
    return board_link(data | {"target_board": board}, known) if board else design_link(hw_id) or NOT_BUILT


def hw_rows(data: dict, known: dict[str, str], boards: dict[tuple[str, str], str]) -> list[str]:
    """Return one row for each design that a job has checked."""
    jobs: dict[str, dict[str, bool]] = {}
    for hw_id, _, name, passed in hw_tests(data):
        jobs.setdefault(hw_id, {})[name] = passed
    return [
        f"| {when(data)} | {board_of_design(data, hw_id, known, boards)} | {hw_link(hw_id, data)} | {test_links(data, passes)} | {result_count(sum(passes.values()), len(passes))} "
        f"| {branch_link(data)} | {job_cells(data, passes)} |"
        for hw_id, passes in sorted(jobs.items())
    ]


def hw_state(results: list[dict], known: dict[str, str], boards: dict[tuple[str, str], str]) -> str:
    """Return one row for each design and server: the newest result of each test, and how many runs of all of them have passed. Results are sorted, the newest first."""
    state: dict[tuple[str, str], dict[str, dict[str, bool]]] = {}  # HW_ID and server: kind: DV_ID: passed
    newest, counts, passes, places = {}, Counter(), Counter(), {}
    for data in results:
        for hw_id, kind, name, passed in hw_tests(data):
            key = (hw_id, known.get(data["server"], data["server"]))
            if places.get(key, "Not ").startswith("Not "):  # an older job can be the one with the real board
                places[key] = board_of_design(data, hw_id, known, boards)
            newest.setdefault(key, data)
            test = data.get("tests", {}).get(name)
            runs, failed = (test["passed"] + test["failed"], test["failed"]) if test else (data["statistics"]["runs"], data["statistics"]["failed_runs"])  # without a test, the job has ended before it
            counts[key] += runs
            passes[key] += runs - failed
            state.setdefault(key, {}).setdefault(kind, {}).setdefault(name, passed)

    def cell(tests: dict[str, bool]) -> str:
        good = sum(tests.values())
        return f"{'passed' if good == len(tests) else '**failed**'}<br/>{good} / {len(tests)}" if tests else "-"

    if not state:
        return "There are no results yet."
    rows = [
        f"| {date_of(newest[key])} | {places[key]} | {hw_link(key[0], newest[key])} | {' | '.join(cell(kinds.get(kind, {})) for kind in HW_KINDS)} "
        f"| {result_and_count(passes[key], counts[key], 'passed' if all(all(tests.values()) for tests in kinds.values()) else 'failed')} | {branch_link(newest[key])} |"
        for key, kinds in newest_first(sorted(state.items(), key=lambda entry: entry[0]), lambda entry: newest[entry[0]])
    ]
    return _table(f"| Date | BOARD_ID | HW_ID | {' | '.join(HW_KINDS.values())} | Result<br/>(Check Count) | DB Branch |", rows)


def hw_parts(results: list[dict], known: dict[str, str], servers: dict[str, dict]) -> dict[str, str]:
    """Return the tables of the page Hardware Results. A board has several designs, so BOARD_ID comes first."""
    boards = boards_of_designs(servers)
    own = sorted(filter(hw_tests, results), key=lambda data: data["run_id"], reverse=True)
    issues, local = [data for data in own if issue_of(data) is not None], [data for data in own if issue_of(data) is None]
    return {
        "issue-continuous-table": hw_state(issues, known, boards),
        "issue-table": issue_table(f"| {ISSUE_DATE} | {HW_COLUMNS}", [row for data in issues for row in hw_rows(data, known, boards)]),
        **place_parts(local, known, servers),
        "continuous-table": hw_state(local, known, boards),
        "recent-table": recent_table(f"| Date, Total Time | {HW_COLUMNS}", [row for data in local for row in hw_rows(data, known, boards)]),
    }


def fill(text: str, tables: dict[str, str]) -> str:
    """Put the tables of a page in the place of their markers."""
    for part in PARTS:
        if part in tables:  # inside a box, every line of the table has to be indented
            text = re.sub(rf"^( *)<!-- {part} -->", lambda found: re.sub(r"^(?=.)", found[1], tables[part], flags=re.MULTILINE), text, flags=re.MULTILINE)
    return text


def names_of(data: dict) -> tuple[str, str]:
    """Return the CT_ID or DV_ID and the pipeline, for two columns. A single test has no pipeline. A pipeline can have several tests, or none."""
    test_id, pipeline = data.get("test_id") or "", data["pipeline"]
    if kind_of(data) == "pipeline" and not test_id and (names := sorted(data.get("tests", {}))):
        test_id = ", ".join(names[:MOST_TESTS]) + (f", and {len(names) - MOST_TESTS} more" if len(names) > MOST_TESTS else "")
    return test_id or "-", pipeline if pipeline != test_id else "-"


def row(data: dict, known: dict[str, str]) -> str:
    statistics = data["statistics"]
    if not JOB.fullmatch(data["run_id"]) or not JOB.fullmatch(data["server"]):
        raise ValueError("not a name")
    address = f"{data['server']}/{data['run_id']}.md"
    test_id, pipeline = (name if name == "-" else f"[{name}]({address})" for name in names_of(data))
    return (
        f"| {when(data, address)} | {board_link(data, known)} | {test_id} | {pipeline} | {data.get('fixture_mode') or '-'} | {result_count(statistics['runs'] - statistics['failed_runs'], statistics['runs'])} "
        f"| {branch_link(data)} | {job_cells(data, data.get('tests') if kind_of(data) == 'test' else None)} |"
    )


LOG = re.compile(r"- \[[\w./-]+\]\(([\w.-]+/(?:(run-\d+)-)?(?:log-)?([\w.-]+)\.log)\)")  # a line of the section Log of older pages


def in_order_of_today(lines: list[str], data: dict) -> list[str]:
    """Bring an older page into the order of today: all tables first, with links to the logs and the JSON, and the details of each test at the end."""
    lines = [re.sub(r"^(#+) Other Logs$", r"\1 Run Logs", line) for line in lines]  # its name until v0.27.1
    if (place := next((number for number, line in enumerate(lines) if re.fullmatch(r"#+ Steps of the Last Run", line)), None)) is not None:  # also until v0.27.1
        lines[place] = lines[place].replace("Steps of the Last Run", "Run Steps")
        if (runs := data.get("statistics", {}).get("runs", 1)) > 1:
            lines[place + 1 : place + 1] = ["", f"Of run {runs} of {runs}, the last one."]
    if "## Log" in lines:
        start = lines.index("## Log")
        end = next((number for number in range(start + 1, len(lines)) if lines[number] and not LOG.fullmatch(lines[number])), len(lines))
        found, text = [LOG.fullmatch(line) for line in lines[start + 1 : end] if line], "\n".join(lines[:start] + lines[end:])
        rows = sorted(f"| {match[3]} | {match[2] or '-'} | [Log]({match[1]}) |" for match in found if f"]({match[1]})" not in text)
        lines[start:end] = ["## Run Logs", "", "| Of | Run | Log |", "|---|---|---|", *rows, ""] if rows else []
    title = title_of_tests(data.get("tests") or [data.get("test_id") or ""])
    if f"## {title}" in lines and f"## {title} Details" not in lines:
        table = lines.index(f"## {title}")
        end = next((number for number in range(table + 1, len(lines)) if lines[number].startswith("## ")), len(lines))
        start = next((number for number in range(table, end) if lines[number].startswith("### ")), end)
        details = lines[start:end]
        lines = [*lines[:start], *lines[end:], "", f"## {title} Details", "", *details] if details else lines
    place = next((number for number, line in enumerate(lines) if line.startswith("| Execution ID |")), None)  # today it is RUN_ID, and the pages have all rows
    if place is not None and not lines[place + 1].startswith("| Report |"):
        lines.insert(place + 1, f"| Report | [JSON]({data['run_id']}.json) |")
        if time := run_time(data):
            lines.insert(place, f"| **Total time** | {time} |")
    return lines


def titles_of_today(lines: list[str], data: dict, page: Path) -> list[str]:
    """Give older pages the titles of today, and link the log of each step. The files on the db branches stay as they are."""
    kind, tests, name = kind_of(data), title_of_tests(data.get("tests") or [data.get("test_id") or ""]), "pipeline"
    title, summary = {"pipeline": ("Pipeline Result", "PIPELINE Summary"), CI_CD: ("CI/CD Result", "CI/CD Summary")}.get(kind, (f"{tests} Result", f"{tests} Summary"))
    new = {"## Test Summary": f"## {summary}", "## Tests": f"## {tests}"}
    if lines[0].endswith(" Test Result"):
        lines[0] = f"# {data[name] if kind == name else data.get('test_id') or data[name]} {title}"
    lines = [new.get(line, line) for line in lines]
    if (head := "| CI_ID / CD_ID | Description | Result | Passed runs | Build | Time (s) |") in lines:
        start = lines.index(head)
        lines[start : start + 2] = [f"{head} Log |", "|---|---|---|---|---|---:|---|"]
        for number in range(start + 2, len(lines)):
            if not lines[number].startswith("|"):
                break
            job = lines[number].split("|")[1].strip()
            logs = {path.name.removesuffix(".log").rpartition(".")[2]: path.name for path in sorted((page.parent / data["run_id"]).glob(f"run-*-{job}.*.log"))}
            links = [f"[{step}]({data['run_id']}/{file})" for step, file in logs.items()]
            lines[number] += f" {', '.join(links) or '-'} |"
    if (head := "| Step | Result | Seconds | Values |") in lines:
        start = lines.index(head)
        end = next((number for number in range(start, len(lines)) if not lines[number].startswith("|")), len(lines))
        lines[start : start + 2] = [f"{head} Log, JSON |", "|---|---|---|---|---|"]
        for number in range(start + 2, end):
            step = lines[number].split("|")[1].strip().partition(".")[2]
            log = next((path for path in sorted((page.parent / data["run_id"]).glob("run-*.log"), reverse=True) if step and re.fullmatch(rf"run-\d+-[a-z]+-{re.escape(step)}\.log", path.name)), None)
            link = f"[Log]({data['run_id']}/{log.name})" if log else "-"
            lines[number] += f" {link} |"
    return lines


def with_files(lines: list[str], data: dict) -> list[str]:
    """Link the log and the JSON file in the details of each test. Pages of today have both already."""
    names = {f"### {name}": name for name in data.get("tests", {})}
    found, name = [], ""
    for number, line in enumerate(lines):
        found.append(line)
        if line.startswith("#"):
            name = names.get(line, "")
        elif name and line.startswith("| Result |") and not "".join(lines[number + 1 : number + 2]).startswith(("| Log", "| JSON |")):
            found.append(f"| Log, JSON | {file_cells(data, name, '')} |")
    return found


def one_column(lines: list[str]) -> list[str]:
    """Put Log and JSON of older pages into one column, or one row in the details of a test."""
    found, place = [], None
    for line in lines:
        if not line.startswith("|"):
            place = None
        elif "| Log | JSON |" in line:
            place = line[: line.index("| Log | JSON |")].count("|") + 1
        if line.startswith("| JSON | ") and found[-1].startswith("| Log | "):
            found[-1] = f"| Log, JSON | {files_cell(found[-1][8:-2], line[9:-2])} |"
            continue
        if place:
            cells = re.split(r"(?<!\\)\|", line)
            log, saved = (cell.strip() for cell in cells[place : place + 2])
            both = "Log, JSON" if log == "Log" else log if set(log) <= set("-:") and len(log) > 1 else files_cell(log, saved) if log or saved else ""
            line = "|".join([*cells[:place], "---" if both == "---" else f" {both} " if both else " ", *cells[place + 2 :]])
        found.append(line)
    return found


EXPLANATION = re.compile(r"\*\*(Terms|Why this test|What the values mean):\*\*")


def tables_first(lines: list[str]) -> list[str]:
    """Put the explanations of each test below its tables. Pages of today have this order already."""
    found, texts, end, inside = [], [], 0, False  # end: the line after the last table of this test

    def place() -> None:
        while texts and not texts[-1]:
            texts.pop()
        if texts:
            found[end:end] = ["", *texts]
        texts.clear()

    test = terms = False
    for line in lines:
        if line.startswith("#"):
            place()
            test, inside = bool(A_TEST.fullmatch(line)), False
        elif test and (match := EXPLANATION.match(line)):
            inside, terms = True, match[1] == "Terms"
        elif inside and line and not (terms and line.startswith("- ")):
            inside = False
        if inside:
            texts.append(line)
            continue
        found.append(line)
        if line.startswith("|"):
            end = len(found)
    place()
    return found


LISTS = {"## CI / CD": ((CI_CD_TITLE, CI_CD_PAGE),), "## CT": ((PAGES["test"][1], PAGES["test"][0]),), "## DV": (("Hardware Results", HW_PAGE),)}
A_TEST = re.compile(r"### (CT|DV)-[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?-\d{3}")  # the details of one test
LISTS["## CT and DV"] = LISTS["## CT"] + LISTS["## DV"]
LISTS |= {"## PIPELINE Summary": (PAGES["pipeline"][::-1],), "## CI/CD Summary": LISTS["## CI / CD"]} | {f"{part} Summary": LISTS[part] for part in ("## CT", "## DV", "## CT and DV")}


ALL = {"## CI / CD": "## CI/CD Results (All)"} | {f"## {kind}": f"## {kind} Results (All)" for kind in ("CT", "DV", "CT and DV")}


def titles_of_parts(lines: list[str]) -> list[str]:
    """Say in the title of each part that all results of its kind are in it. The short address of before, such as #ct, still leads to it."""
    found = []
    for line in lines:
        found += [f'<a id="{re.sub("[^a-z]+", "-", line[3:].lower())}"></a>', "", ALL[line]] if line in ALL else [line]
    return found


def with_lists(lines: list[str]) -> list[str]:
    """Lead from the summary, from each part of a result, and from each test back to the list of its kind."""
    found = []
    for line in lines:
        found.append(line)
        test = A_TEST.fullmatch(line)
        if links := [f"[{title}](../{page})" for title, page in LISTS.get(f"## {test[1]}" if test else line, ())]:
            found += ["", f"Go Back to all {' or '.join(links)}"]
    return found


PARTS_OF_SUMMARY = ("Run Steps", "Run Logs", "Compare Results of the Same Test")


def below_summary(lines: list[str]) -> list[str]:
    """Move these parts below the table of the summary, with a smaller title. In older pages they are at the end."""
    summary = next((number for number, line in enumerate(lines) if line.startswith("## ") and line.endswith(" Summary")), None)
    if summary is None:
        return lines
    parts, rest, part = {}, [], None
    for line in lines:
        if line.startswith("#"):
            part = title if (title := line.lstrip("# ")) in PARTS_OF_SUMMARY else None
            if part:
                parts[part] = [f"### {part}"]
                continue
        (parts[part] if part else rest).append(line)
    end = next((number for number in range(summary + 1, len(rest)) if rest[number].startswith("#")), len(rest))
    moved = [line for title in PARTS_OF_SUMMARY if title in parts for line in ("", *"\n".join(parts[title]).strip().split("\n"))]
    return ["\n".join(rest[:end]).rstrip(), *moved, "", *rest[end:]]


def linked_ids(line: str) -> str:
    """Link the ID at the start of a row to the page that defines it: a CI_ID, a CD_ID, or the HW_IDs of the job."""
    if line.startswith("| HW_ID | "):
        return re.sub(HW_ID, rf"[\g<0>](../{HW_PAGE})", line)
    return re.sub(r"^\| (?:(CI|CD)_ID )?((CI|CD)-[A-Z0-9]+-\d{3}) \|", lambda match: f"| {match[1] + '_ID ' if match[1] else ''}[{match[2]}](../../{CI_CD_PAGES[match[3]]}) |", line)


def files_only_once(lines: list[str]) -> list[str]:
    """Remove the column "Log, JSON" from the table CI / CD: the same links are in the table of the steps. Pages of today do not have it."""
    found, inside = [], False
    for line in lines:
        if line.startswith("#"):
            inside = line == "## CI / CD"
        elif inside and line.startswith("| CI_ID / CD_ID |") and not line.endswith("| Log, JSON |"):
            inside = False
        found.append(line.rstrip()[:-1].rpartition("|")[0] + "|" if inside and line.startswith("|") else line)
    return found


def add_ways_back(results: list[dict], root: Path, known: dict[str, str]) -> None:
    """Every result page links to the list of all results, and has the other runs of the same test on the same board.

    The files on the db branches stay as they are, so this also works for older results.
    """
    results.sort(key=lambda data: data["run_id"], reverse=True)
    for data in results:
        file, title = (PAGES | {CI_CD: (CI_CD_PAGE, CI_CD_TITLE)})[kind_of(data)]
        if kind_of(data) == "test" and title_of_tests(data.get("tests") or [data.get("test_id") or ""]) == "DV":
            file, title = HW_PAGE, "Hardware Results"
        back = f"Go Back to all [{title}](../{file}) or to the [Execution Results Index](../index.md)"
        page = root / RESULTS / data["server"] / f"{data['run_id']}.md"
        lines = page.read_text(encoding="utf-8").rstrip().split("\n")
        lines = tables_first(files_only_once(one_column(with_files(in_order_of_today(titles_of_today(lines, data, page), data), data))))
        same = [other for other in results if test_of(other) == test_of(data)]
        lines = [f"| Server | {server_link(data['server'], known, '../')} |" if line == f"| Server | {data['server']} |" else line for line in lines]
        lines = [f"| PIPELINE_ID | {pipeline_link(data['pipeline'])} |" if line == f"| PIPELINE_ID | {data['pipeline']} |" else line for line in lines]
        board = f"| **BOARD_ID** | {data.get('target_board', data['board'])} |"
        lines = [f"| **BOARD_ID** | {board_link(data, known, '../')} |" if line == board else linked_ids(line) for line in lines]
        if issue := issue_link(data):
            place = next((number for number, line in enumerate(lines) if line.startswith(("| **Execution date** |", "| Execution ID |", "| RUN_ID |"))), None)
            if place is not None:
                lines.insert(place, f"| GitHub Issue | {issue} |")
        server = known.get(data["server"])
        lines = link_tables(lines, "../", f"../{server}/server.md" if server else "", {name: f"#{name.lower()}" for name in data.get("tests", {})})
        lines = with_lists(lines)
        lines[1:1] = ["", f"{back} · See the [results of the same test](#compare-results-of-the-same-test)"]
        lines = with_requests(lines, data.get("requests", []))
        lines += ["", "### Compare Results of the Same Test", "", f"Each run of {test_of(data)[0]} on {data['board']}, newest first, at most {SAME}:", ""]
        lines += ["| Date, Total Time | Result | DB Branch | Log, JSON |", "|---|---|---|---|"]
        for other in same[:SAME]:
            statistics, date = other["statistics"], date_of(other)
            link = "<br/>".join(filter(None, (f"**{date}, this page**" if other is data else f"[{date}](../{other['server']}/{other['run_id']}.md)", run_time(other), issue_link(other))))
            lines.append(f"| {link} | {result_count(statistics['runs'] - statistics['failed_runs'], statistics['runs'])} | {branch_link(other, '../')} | {job_cells(other, other.get('tests') if kind_of(other) == 'test' else None, '../')} |")
        text = make_boxes("\n".join(titles_of_parts(below_summary(lines))).rstrip())
        page.write_text(f"{text}\n\n{back}\n", encoding="utf-8")


BOXES = {  # GitHub does not know boxes: the title in the text, the kind of the box, and its title there
    "Why this test": ("question", "Test: why it is important"),
    "What the values mean": ("note", "Values: what they mean"),
    "What the picture shows": ("info", "Picture: what it shows"),
}


def make_boxes(text: str) -> str:
    """Make a box of each explanation in a result page. It is closed: a click on its title opens it."""
    text = re.sub(r"^\*\*Terms:\*\*\n\n((?:- .+(?:\n|$))+)", lambda found: '??? abstract "Terms: the words on this page"\n' + re.sub(r"^(?=.)", "    ", found[1], flags=re.MULTILINE), text, flags=re.MULTILINE)
    for title, (kind, shown) in BOXES.items():
        text = re.sub(rf"^\*\*{title}:\*\* (.+)$", lambda found: f'??? {kind} "{shown}"\n    {found[1]}', text, flags=re.MULTILINE)
    return text


BOARD_USB = "303a:"  # Espressif: the USB port of the processor itself, so this instrument is a board with our firmware

SERVER_TABLES = [  # title, key in server.json, columns
    ("Operating System", "system", ("Item", "Value")),
    ("Settings", "software", ()),  # this software and its settings
    ("Setup Target Board", "boards", ("Setting", "Value", "Meaning")),  # from the settings
    ("Setup Equipment", "equipment", ("Name", "Equipment", "Connected board", "USB ID", "Can do", "State")),  # with their settings
    ("Supported CT_IDs and DV_IDs", "tests", ("CT_ID or DV_ID", "What it checks", "mock", "hil")),
    ("Supported Pipelines", "pipelines", ("PIPELINE_ID", "BOARD_ID", "Can run", "From GitHub issues")),
    ("Installed Programs", "programs", ("Used for", "Program", "Version", "State")),
]


PROGRAM_KINDS = [  # title, what they are for, and the use of each program
    ("Server", "Needed by everything else.", {"python3": "Runs this server and the tests"}),
    ("Source Control", "Keep the versions of the source.", {"git": "Versions of the projects"}),
    ("GitHub", "Ask GitHub from the server.", {"gh": "Pull requests, and the state of the CI"}),
    ("Build", "Make firmware and programs from the source.", {
        "gcc": "Programs of the server", "make": "Runs the build of a project", "cmake": "Prepares the build of a project",
        "arm-none-eabi-as": "Assembler for Cortex-M boards", "arm-none-eabi-gcc": "C compiler for Cortex-M boards", "idf.py": "ESP-IDF, for ESP32 boards"}),
    ("Virtual Board", "Run firmware without hardware.", {"qemu-system-arm": "Imitates a Cortex-M3 board", "qemu-system-xtensa": "Imitates an ESP32", "qemu-system-aarch64": "Imitates an ARM64 board with Linux"}),
    ("Debug", "Flash a board, stop it, and look inside.", {
        "openocd": "Flash and debug through JTAG or SWD", "openocd-esp32": "The same, for an ESP32", "gdb": "Programs of the server", "gdb-multiarch": "Firmware of a board"}),
    ("Test Tools", "Find out why a program fails.", {
        "strace": "Calls of the kernel", "ltrace": "Calls of libraries", "valgrind": "Wrong use of memory and threads", "trace-cmd": "What happens inside the kernel", "iverilog": "Simulates the logic of an FPGA"}),
    ("PCB Tools", "Check a circuit board while it is still a file.", {"ngspice": "Simulates an analog circuit", "gerbv": "Shows the files for the factory", "kicad-cli": "Checks a design, and makes the files for the factory",
        "fasthenry": "Resistance and inductance of tracks", "fastcap": "Capacitance between tracks", "gnuradio-python": "GNU Radio: frequencies of a signal", "openems-python": "openEMS: fields of fast signals", "Xyce": "Simulates very large circuits"}),
    ("Profilers", "Find out where time and memory are spent.", {"perf": "Functions that need the processor", "time": "Time and memory of one program", "vmstat": "Load of the whole server", "iperf3": "Speed of the network", "gprof": "Time and calls of each function", "uftrace": "Exact time of each call of a function", "systemd-analyze": "What was slow when the server started",
        "pidstat": "Which process loads the processor and the disk", "fio": "Speed of the disk", "cyclictest": "How late Linux reacts", "lttng": "Events that programs send", "nsys": "NVIDIA Nsight Systems: when the CPU and the GPU work", "ncu": "NVIDIA Nsight Compute: why one CUDA kernel is slow"}),
    ("Network", "Reach other computers, and look at the packets.", {
        "ssh": "Connection to other computers and boards", "ethtool": "State of a network connection", "tcpdump": "Records packets", "tshark": "Shows what is in the packets"}),
    ("Signals", "Measure signals, and look at them.", {
        "WaveForms SDK": "Measures with a Digilent device", "sigrok-cli": "Measures with many logic analyzers", "gtkwave": "Shows recorded signals"}),
    ("Local LLM", "Easy work of the AI agents.", {"ollama": "Runs the model on this server"}),
]  # fmt: skip


TEST_KINDS = [  # title, what they check, and the groups: the middle of the CT_ID or DV_ID, and what it is about
    ("Communication", "The connections to the Target Board.", {
        "UART": "Serial connection", "JTAG": "Debug connection to the processor", "USB": "USB connection", "NETWORK": "Network connection",
        "SPI": "Chips on the SPI bus", "I2C": "Chips on the I2C bus", "MDIO": "Ethernet PHY", "GPIO": "Single pins", "FIFO": "Parallel connection to an FPGA"}),
    ("Target Board", "The board itself and its firmware.", {"ESP32": "ESP32 with our test firmware", "BENCH": "Voltage, current, and signals of a board"}),
    ("Test Equipment", "The instruments, so that you can trust what they measure.", {
        "FTDI": "FTDI adapter", "DIGILENT": "Digilent Analog Discovery 2", "SALEAE": "Saleae logic analyzer", "SNIFFER": "Wi-Fi sniffer that hears the board", "FPGA": "Loading an FPGA"}),
    ("Hardware Verification", "A design that is still a file, and the heat of the finished board.", {
        "ERC": "Circuit diagram", "DRC": "Layout, and the files for the factory", "SIM": "Circuit simulation", "RTL": "Logic of an FPGA",
        "THERMAL": "Thermal camera"}),
    ("Test Tools and Profilers", "Linux tools that watch a test while it runs.", {"TOOL": "Test tools, such as strace and gdb", "PROFILE": "Profilers: where the time is spent"}),
    ("Several Parts Together", "Data goes through more than one connection.", {
        "BRIDGE": "From USB to UART", "GATEWAY": "From USB to the network", "SOFTCORE": "Processor inside an FPGA", "SYSTEM": "Everything at once"}),
]  # fmt: skip


def shown_group(test_id: str) -> str:
    """Return the group that a page shows: UART of CT-UART-001, and PROFILE of CT-PROFILE-PERF-001 and CT-JTAG-PROFILE-001."""
    words = test_id.split("-")[1:-1]
    return "PROFILE" if "PROFILE" in words else words[0]


def test_tables(rows: list[list[str]]) -> list[str]:
    """Return one table with the kinds of tests, and for each kind a tab with its tests. A tab is not in the table of contents."""
    if not rows:
        return ["", "None."]
    groups: dict[str, list[list[str]]] = {}
    for row in rows:
        groups.setdefault(shown_group(row[0]), []).append(row)
    known = {name for _, _, names in TEST_KINDS for name in names}
    others = {name: "" for name in groups if name not in known}
    overview, tabs = ["", "| Kind | What it checks | Tests | Can run with `mock` | Can run with `hil` |", "|---|---|---|---|---|"], []
    for title, about, names in [*TEST_KINDS, ("Other", "", others)]:
        tests = [row for name in names for row in groups.get(name, [])]
        if not tests:
            continue
        mock, hil = (sum(row[column] == "Yes" for row in tests) for column in (2, 3))
        overview.append(f"| **{title}** | {about or '-'} | {len(tests)} | {mock} | {f'**{hil}**' if hil else 0} |")
        tabs += ["", f'=== "{title}"', "", "    | Group | CT_ID or DV_ID | What it checks | mock | hil |", "    |---|---|---|---|---|"]
        tabs += [f"    {_row([names[name] or name, *row])}" for name in names for row in groups.get(name, [])]
    return [*overview, "", "Each test, with the reason if it cannot run here:", *tabs]


BOARD, EQUIPMENT, LOCAL_LLM = "Board: ", "Equipment: ", "Local LLM"  # how a server names these parts of its settings
PACKAGE = "Python package"  # how a server names the packages of its Python
SHOWN_BEFORE = {  # what lnxdev-cli model --check tells, although the page has it in another section: no value is there twice
    "Model", "Context", "Graphics card", "NVIDIA driver", "CUDA of the driver",
}  # fmt: skip


def setting_tables(rows: list[list[str]], local_llm: list[list[str]] = ()) -> list[str]:
    """Return one tab for each part of the settings of this software, and one section for the local LLM, with how it works now below its settings.

    The server sends only the settings that everyone may see. Boards and equipment have their own sections.
    """
    own = [row for row in rows if not row[0].startswith((BOARD, EQUIPMENT))]
    software, model = [row for row in own if row[0] != LOCAL_LLM], [row for row in own if row[0] == LOCAL_LLM]
    lines = []
    for part in dict.fromkeys(row[0] for row in software):
        lines += ["", f'=== "{_row([part])[2:-2]}"', "", "    | Setting | Value | Meaning |", "    |---|---|---|"]
        lines += [f"    {_row([f'**{name}**', value, meaning])}" for kind, name, value, meaning in software if kind == part]
    if model:
        lines += ["", f"### {LOCAL_LLM}", "", "| Setting | Value | Meaning |", "|---|---|---|", *(_row([f"**{name}**", value, meaning]) for _, name, value, meaning in model)]
    if model and local_llm:
        lines += ["", "**How it works now**, measured with `lnxdev-cli model --check`. The graphics card and its driver are in [Operating System](#operating-system):", ""]
        lines += ["| Item | Value |", "|---|---|", *(_row([f"**{name}**", value]) for name, value in local_llm if name not in SHOWN_BEFORE)]
    return lines or ["", "None."]


def project_folders(settings: Path, repositories: dict[str, str] | None = None) -> dict[str, str]:
    """Return the folder in target_projects of each board, with its path and its repository on GitHub. A board names its CI_ID, and the CI_ID its folder; without one, it is that of the example."""
    folders = {}

    def place(name: str) -> str:
        address = (repositories or {}).get(name, "")
        link = f"[{address.removeprefix('https://github.com/')}]({address})" if re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", address) else _text(address)
        return f"**{name}**<br/>`~/workspace/target_projects/{name}`" + (f"<br/>{link}" if link else "")

    try:
        boards = tomllib.loads((settings / "target_boards.toml").read_text(encoding="utf-8")).get("target", {})
        builds = tomllib.loads(Path("mcp/pipeline_runner/ci_cd_ids.toml").read_text(encoding="utf-8"))
        for board, data in boards.items():
            names = [builds[ci_id].get("directory", "{target_projects}/hello").removeprefix("{target_projects}/") for ci_id in data.get("ci_ids", []) if ci_id in builds]
            if names := [name for name in dict.fromkeys(names) if re.fullmatch(r"[\w.-]+", name)]:
                folders[board] = "<br/>".join(place(name) for name in names)
    except (OSError, ValueError, AttributeError, TypeError):
        pass  # an older server has not published it
    return folders


WORKSPACE_BOX = """\
??? info "Workspace: where is what on the server"
    The **workspace** is the folder `~/workspace` on this server: `~` is the home folder of the user who installed it.
    The column **Target Path, Repo Link** is the source of the firmware of a board: its folder on the server, and its repository on GitHub. A `-` means that the board has no project there.

    | Folder | Path on the server | What is in it |
    | --- | --- | --- |
    | **target_projects** | `~/workspace/target_projects/<PROJECT>` | The source of the boards, one folder for each project. Several boards can use the same one |
    | **target_tools** | `~/workspace/target_tools` | Tools that the boards need on the server, and cross compilers without Docker |
    | **target_dockers** | `~/workspace/target_dockers` | Dockerfiles for the builds |
    | **target_reference** | `~/workspace/target_reference` | Designs of other companies, only to read |
    | **mcp/configs** | `~/workspace/mcp/configs/target_boards.toml` | The settings of the boards: this table comes from there |
    | **mcp/pipeline_runner** | `~/workspace/mcp/pipeline_runner` | The pipelines, and `ci_cd_ids.toml`: there a `CI_ID` names its project folder |
    | **mcp/pytest** | `~/workspace/mcp/pytest` | The tests of the boards |
    | **mcp/tools** | `~/workspace/mcp/tools` | Programs of the server itself, such as KiCad libraries |
    | **result** | `~/workspace/result/<BOARD_ID>` | The results, and the builds that are kept: one folder for each board |"""


def board_tables(rows: list[list[str]], interfaces: list[list[str]], equipment: list[list[str]] = (), folders: dict[str, str] | None = None) -> list[str]:
    """Return a section for each board, to which the BOARD_IDs in all tables lead: what it is, and a table with its connections.

    An instrument can be a board itself, such as an ESP32-S3 that is the Wi-Fi sniffer.
    """
    instruments = [row for row in equipment if any(cell.startswith(BOARD_USB) for cell in row) and row[2] in ("no board", "NoBoard")]  # not yet registered as a board
    names = [*dict.fromkeys([row[0].removeprefix(BOARD) for row in rows if row[0].startswith(BOARD)] + [row[1] for row in interfaces])]
    if not names and not instruments:
        return ["", "None."]
    lines = []

    def section(name: str, kind: str, place: str, designs: str, connections: list[list[str]]) -> None:
        lines.extend(["", f"### {_row([name])[2:-2]}", "", "| Real or virtual | Target Path, Repo Link | HW_ID |", "|---|---|---|", f"| {kind} | {place} | {designs} |"])
        lines.extend(["", "| Interface | Through | Settings | State |", "|---|---|---|---|", *(_row(row) for row in connections)] if connections else ["", "It has no connection."])

    for name in names:
        own = [row for row in interfaces if row[1] == name]
        designs = [value for part, key, value, _ in rows if part == BOARD + name and key == "hw_ids"]
        section(name, "Virtual" if any(row[2] == "QEMU" for row in own) else "Real" if own else "-", (folders or {}).get(name, "-"), _row([", ".join(designs) or "-"])[2:-2], [[f"**{row[0]}**", *row[2:]] for row in own])
    for name, what, *_, state in instruments:
        section(what.rpartition(" on ")[2], "Real", "-", "-", [["**Used as an instrument**", f"[{name}](#setup-equipment)", "-", state]])
    return lines


OFF = "Off: it drives pins"  # how a server says that only allow_outputs is missing
OUTPUTS_BOX = """\
!!! danger "`allow_outputs = off`: change it before you measure with these tests"
    With `off`, an instrument only measures. A test that has to send a signal or a voltage is then **left out** (`NOT RUN`).

    | Step | What to do |
    | --- | --- |
    | **1. Check the wires** | Disconnect the board, or check that nothing else drives the pins: a wrong voltage can damage it |
    | **2. Switch it on** | VS Code Task **`Equipment: Allow Outputs`**, or `lnxdev-cli outputs` in a terminal: choose the instrument, then `y` |
    | **3. Run the test** | VS Code Task `CLI: Run CT` with `hil`, or for example `lnxdev-cli run CT-DIGILENT-005 -m hil` |
    | **4. Switch it off** | The same task again |

    Only FTDI and Digilent devices need it: others, such as `cp210x` and `mock`, have no such pins. Pins in `input_only_pins` are never driven. More: [Allow the Outputs](../../test-framework/test-equipment.md#allow-the-outputs)."""


def equipment_settings(rows: list[list[str]], tests: list[list[str]] = ()) -> list[str]:
    """Return one table with what protects the instruments, below how to change it. Their channels are already in the table above it."""
    found = [_row([f"**{part.removeprefix(EQUIPMENT)}**", name, value, meaning]) for part, name, value, meaning in rows if part.startswith(EQUIPMENT) and name != "channels"]
    if not found:
        return []
    closed = any(part.startswith(EQUIPMENT) and (name, value) == ("allow_outputs", "off") for part, name, value, _ in rows)
    waiting: dict[str, list[str]] = {}
    for row in tests:
        if row[-1].startswith(OFF):
            waiting.setdefault(shown_group(row[0]), []).append(row[0])
    left_out = ["    **Left out now:**", "", "    | Instrument | CT_ID |", "    | --- | --- |", *(f"    {_row([group, ', '.join(names)])}" for group, names in waiting.items()), ""] if waiting else []
    box = [*OUTPUTS_BOX.splitlines(), "", *left_out] if closed else []
    return ["", "### Allow the Outputs", "", *box, "| Name | Setting | Value | Meaning |", "|---|---|---|---|", *found]


def program_tables(rows: list[list[str]]) -> list[str]:
    """Return one tab for each kind of program. A program that is not in PROGRAM_KINDS keeps the kind that its server sent."""
    known = {name for _, _, uses in PROGRAM_KINDS for name in uses}
    kinds = [(title, about, uses, sorted((row for row in rows if row[1] in uses), key=lambda row: list(uses).index(row[1]))) for title, about, uses in PROGRAM_KINDS]
    others = [row for row in rows if row[1] not in known]
    kinds += [(kind, "", {}, [row for row in others if row[0] == kind]) for kind in dict.fromkeys(row[0] for row in others)]
    if not rows:
        return ["", "None."]
    missing = [_row([name])[2:-2] for _, name, _, state in rows if state != "Installed"]
    lines = ["", f"{len(rows) - len(missing)} of {len(rows)} installed." + (f" Missing, or without function: {', '.join(missing)}." if missing else "")]
    for title, about, uses, found in kinds:
        if found:
            lines += ["", f'=== "{_row([title])[2:-2]}"', "", *([f"    {about}", ""] if about else []), "    | Program | Used for | Version, or what is wrong |", "    |---|---|---|"]
            for _, name, number, state in found:
                shown = f"**{state}**" if state != "Installed" else number if number != "-" else state
                lines.append(f"    {_row([f'**{name}**', uses.get(name, '-'), shown])}")
    return lines


def _row(cells: list[str]) -> str:
    return "| " + " | ".join(re.sub(r"[|\n<>`]", " ", str(cell)) for cell in cells) + " |"


def _names(rows: list[list[str]], column: int) -> str:
    return ", ".join(dict.fromkeys(row[column] for row in rows)) or "none"


def _boards(server: str, data: dict) -> str:
    """Return the boards of a server for a list, each with a link to its settings."""
    return link_ids(f"|{_names(data['interfaces'], 1)}", "", f"{server}/server.md")[1:]


def version_links(text: str, config: Path = Path("mkdocs.yml")) -> str:
    """Link a version such as "v0.7.0 + 44 commits (506ebdc)" to its release, its changes, and its commit on GitHub."""
    found = re.fullmatch(r"(v\d+(?:\.\d+)+)(?: \+ (\d+) commits \(([0-9a-f]{7,40})\))?", text)
    if not found or not (url := repository(config)):
        return text
    tag, count, commit = found.groups()
    release = f"[{tag}]({url}/releases/tag/{tag})"
    return f"{release} + [{count} commits]({url}/compare/{tag}...{commit}) ([{commit}]({url}/commit/{commit}))" if commit else release


def brief(table: str, jobs: list[dict] | None = None) -> list[str]:
    """Return how many jobs have passed, and the first rows of a table Statistics. Its last column, the DB Branch, is the same for a whole server."""
    lines = [line.rpartition("|")[0].rpartition("|")[0] + "|" for line in table.split("\n") if line.startswith("|")]
    head, rows = lines[:2], lines[2:]
    if not rows:
        return []
    count = []
    if jobs is not None:
        failed = sum(bool(data["statistics"]["failed_runs"]) for data in jobs)
        count = [f"**{len(jobs)} jobs**: {len(jobs) - failed} passed, {failed} failed."]
    if len(rows) > FEW:
        count.append(f"The latest {FEW} of {len(rows)}:")
    return [*([" ".join(count), ""] if count else []), *head, *rows[:FEW]]


def server_results(server: str, results: list[dict], known: dict[str, str], patches: list[tuple[str, dict]], boards: dict[tuple[str, str], str]) -> list[str]:
    """Return one tab for each kind of result, in the order of the menu: only an overview of this server. The page of each kind has all jobs."""
    own = sorted((data for data in results if known.get(data["server"], data["server"]) == server), key=lambda data: data["run_id"], reverse=True)
    pipelines, tests = jobs_of(own, "pipeline"), jobs_of(own, "test")
    built, hardware = ci_cd_jobs(own), [data for data in own if hw_tests(data)]
    mine = [(name, patch) for name, patch in patches if known.get(name, name) == server]
    tabs = [
        ("Pipeline Results", "pipeline-results.md", brief(continuous_table(pipelines, "pipeline", known), pipelines)),
        (CI_CD_TITLE, CI_CD_PAGE, brief(ci_cd_state(built, known), built)),
        ("CT Results", "ct-results.md", brief(continuous_table(tests, "test", known), tests)),
        ("Patch Results", PATCH_PAGE, brief(patch_parts([(name, patch | {"issue": None}) for name, patch in mine], own, known, {})["continuous-table"]) if mine else []),  # those of issues too
        ("Hardware Results", HW_PAGE, brief(hw_state(hardware, known, boards), hardware)),
    ]
    lines = []
    for title, page, text in tabs:
        lines += [f'=== "{title}"', ""]
        text = [*(text or ["There are no results yet."]), "", f"All jobs, with their logs: [{title}]({page})"]
        lines += [f"    {re.sub(r'\]\((?!https?:|#)', '](../', line)}" if line else "" for line in text]
        lines.append("")
    return lines


def server_page(data: dict, results: list[dict], known: dict[str, str], patches: list[tuple[str, dict]] = (), servers: list[str] = (), branch: str = "", folders: dict[str, str] | None = None) -> str:
    """Return the page of one server: its results, then what it is."""
    lines = [f"# {data['server']}", "", "Go Back to [All Servers](../all-servers.md)", "", f"Software version **{version_links(data['version'])}**, described on {data['updated']}."]
    if former := [old for old, name in known.items() if name == data["server"] != old]:
        lines += ["", f"Its name was {', '.join(former)} before. Older results are in the folder with this name."]
    if len(servers) > 1:
        lines += ["", "**Change the server:** " + " · ".join(f"**{name}**" if name == data["server"] else f"[{name}](../{name}/server.md)" for name in servers)]
    lines += ["", "## Results", "", "Select a kind of result:", "", *server_results(data["server"], results, known, patches, boards_of_designs({data["server"]: data}))]
    local_llm = data.get("local_llm", [])  # from version 0.23.0; its section has Ollama, so the programs do not repeat it
    for title, key, columns in SERVER_TABLES:
        settings = data.get("settings", [])  # from version 0.9.0
        if key == "boards":
            lines += ["", f"## {title}", "", *WORKSPACE_BOX.splitlines(), *board_tables(settings, data["interfaces"], data["equipment"], folders)]
            continue
        rows = data[key]
        if key == "software":
            files = f"{repository()}/tree/{branch}/{RESULTS}/{data['server']}/settings" if branch and repository() else ""
            saved = ["", f"**The settings files:** [target_boards.toml, server.toml, and the others]({files}) on the DB Branch, without private values. To take them, see [Saved Settings](../all-servers.md#saved-settings)."] if files else []
            lines += ["", f"## {title}", *saved, *setting_tables(settings, local_llm)]
            continue
        if key == "programs":
            packages = [[PACKAGE, name.removeprefix(PACKAGE).strip(), number, "Installed" if number != "Not installed" else number] for name, number in data["software"] if name.startswith(PACKAGE)]
            rows = [row for row in rows if not (local_llm and row[1] == "ollama")] + packages
        if key in ("programs", "tests"):
            lines += ["", f"## {title}", *(program_tables(rows) if key == "programs" else test_tables([[*row[:-1], f"[{row[-1]}](#allow-the-outputs)"] if row[-1].startswith(OFF) else row for row in rows]))]
            continue
        rows = [f"| {pipeline_link(row[0])} {_row(row[1:])}" if key == "pipelines" else _row(row) for row in rows]
        if key == "equipment" and data[key] and len(data[key][0]) == 5:  # from version 0.8.0, without the board
            columns = ("Name", "Equipment", "USB ID", "Can do", "State")
        table = [_row(list(columns)), "|" + "---|" * len(columns), *rows] if rows else ["None."]
        lines += ["", f"## {title}", "", *table, *(equipment_settings(settings, data["tests"]) if key == "equipment" else [])]
    tests: dict[str, str] = {}  # the newest result of each one on this server
    for result in sorted((result for result in results if known.get(result["server"], result["server"]) == data["server"]), key=lambda result: result["run_id"], reverse=True):
        for name in result.get("tests", {}):
            tests.setdefault(name, f"../{result['server']}/{result['run_id']}.md#{name.lower()}")
    lines = link_tables(lines, "../", {row[1] for row in data["interfaces"]}, tests)
    return "\n".join(lines) + "\n"


def server_table(servers: dict[str, dict], results: list[dict], root: Path, known: dict[str, str], patches: list[tuple[str, dict]] = ()) -> dict[str, str]:
    """Write the page of each server, and return the tables of the page All Servers: the servers, and their DB Branches. Results are sorted, the newest first.

    What a server is, such as its boards and programs, is only on its own page.
    """
    url, rows, stored = repository(), [], []
    for name in sorted({*servers, *(known.get(data["server"], data["server"]) for data in results)}):
        own = [data for data in results if known.get(data["server"], data["server"]) == name]
        branches = sorted({data["db_branch"] for data in (*own, servers.get(name, {})) if data.get("db_branch")})
        cells = [str(len(own)), date_of(own[0]) if own else "-"]
        stored.append(f"| **{name}** | {'<br/>'.join(f'[{branch}]({url}/tree/{branch})' if url else branch for branch in branches) or '-'} |")
        try:
            page = server_page(servers[name], results, known, patches, sorted(servers), servers[name].get("db_branch", ""), project_folders(root / RESULTS / name / "settings", servers[name].get("repositories") or {patch["project"]: patch["repository"] for server, patch in patches if known.get(server, server) == name and patch.get("repository")}))
        except (KeyError, IndexError, TypeError):  # only results, from before servers described themselves
            rows.append(_row([name, *cells]))
        else:
            (root / RESULTS / name / "server.md").write_text(page, encoding="utf-8")
            rows.append(_row([f"**[{name}]({name}/server.md)**", *cells]))
    if not rows:
        return dict.fromkeys(("server-list", "db-list"), "No server has described itself yet.")
    return {"server-list": _table("| Server | Jobs | Latest result |", rows), "db-list": _table("| Server | DB Branch |", stored)}


def _text(text: object) -> str:
    """Return a text of a patch for one cell of a table."""
    return "<br/>".join(line.strip() for line in str(text).replace("&", "&amp;").replace("<", "&lt;").replace("|", "\\|").splitlines() if line.strip())


def _line(cells: list[str]) -> str:
    """Return a row of a table. Its cells are already made safe with _text, and can have links and several lines."""
    return "| " + " | ".join(cells) + " |"


def commit_link(commit: str, repository: str, branch: str = "", public: bool = False, not_pushed: list[str] | tuple = ()) -> str:
    """Return the short form of a commit and its branch, with a link if everybody can open the repository. A "+" means changes that were not committed."""
    if not re.fullmatch(r"[0-9a-f]{7,40}\+?", commit):
        return "-"
    number, more = commit.rstrip("+"), " with changes" if commit.endswith("+") else ""
    if repository and number in not_pushed:  # its link would lead nowhere
        repository, more = "", f"{more} (not pushed yet)"
    return (f"[`{number[:7]}`]({repository}/commit/{number})" if repository else f"`{number[:7]}`") + more + (f" in {branch_of(branch, repository if public else '')}" if branch else "")


def branch_of(branch: str, repository: str) -> str:
    """Return a branch of the source, with a link if the repository has it, and everybody can open it."""
    return f"[{branch}]({repository}/tree/{branch})" if repository and re.fullmatch(r"[\w./-]+", branch) else _text(branch)


def patch_steps(patch: dict) -> tuple[str, str]:
    """Return the steps of a patch until now with the place of the approval, and the next one with the address to look at."""
    number = patch.get("issue") or patch.get("shown_in")
    place = {"issue": f"issue #{number}" if number else "issue", "terminal": "local", "auto": "automatic"}.get(patch.get("approved_in", ""))
    approved, into = f"approved ({place})" if place else "approved", patch.get("merge")
    done, following = {
        "proposed": ([], f"approve or reject (you{f', issue #{number}' if number else ''})"),
        "approved": ([approved], "apply and test (server)" if "approved_in" in patch else "apply and test (AI agent)"),
        "verified": ([approved, "verified", "merged" if into else "(merge or pull request)"], "none" if into else _to_merge(patch)),
        "rejected": (["rejected"], "none"),
    }[patch["state"]]
    return " -> ".join(["proposed", *done]), following


def merge_link(patch: dict) -> tuple[str, str]:
    """Return what to do with a verified patch, or its pull request after the merge, and the page on GitHub: it shows the change, and opens a pull request into the branch with the bug."""
    number, branch, base, address = patch.get("commit", "").rstrip("+"), patch.get("verified_branch", ""), patch.get("failed_branch", ""), patch.get("repository", "")
    if patch["state"] != "verified" or not re.fullmatch(r"https://github\.com/[\w-]+/[\w.-]+", address):
        return "", ""
    if pull := patch.get("pull_request"):
        return f"pull request #{pull['number']}", f"{address}/pull/{pull['number']}"
    if patch.get("merge") or not number or number in patch.get("not_pushed", [number]) or not re.fullmatch(r"[\w./-]+", branch):
        return "", ""
    return "merge or pull request", f"{address}/compare/{f'{base}...' if re.fullmatch(r'[a-zA-Z0-9_./-]+', base) and base != branch else ''}{branch}?expand=1"


def _to_merge(patch: dict) -> str:
    """Return how a verified patch comes into the branch with its bug."""
    text, address = merge_link(patch)
    if address:
        return f"{text} (you): {address}"
    return "merge or pull request (you)" if patch.get("commit") else "commit, then merge or pull request (you)"


def approved_in(patch: dict) -> str:
    """Return where a patch was approved. A server until v0.28 does not say it."""
    place = {"issue": "Issue", "terminal": "Local", "auto": "automatic"}.get(patch.get("approved_in", ""))
    return f" ({place})" if place and patch["state"] in ("approved", "verified") else ""


def how_to_apply(server: str, patch: dict, address: str) -> list[str]:
    """Return the part with the commands for one patch: on the server, and in an own copy of a public project."""
    name, state, title = patch["patch_id"], patch["state"], "## How to Apply It"
    if state == "rejected":
        return [title, "", "**Do not apply it:** it was rejected. Look for a newer patch with the same `BUG_ID`.", ""]
    found = re.fullmatch(r"\d{8}-\d{6}-((?:PL|CI|CD)-[\w-]+)", patch["failed_run"])
    again = f"run `{found[1]}` again" if found else "run the test of the bug again"
    steps = [f"lnxdev-cli patch show {name}       # bug, analysis, and change"]
    both = "shown_in" in patch  # since v0.34, in an issue or in a terminal; until v0.28, all in a terminal
    in_issue = "approved_in" in patch and bool(patch["issue"]) or both and bool(patch["shown_in"])
    steps += [f"lnxdev-cli patch approve {name}    # only you; an AI agent never does it"] if state == "proposed" and (both or not in_issue) else []
    ask = f"Then ask the AI agent: *\"Apply {name}\"*. It uses `apply_patch`, makes a commit, and has to {again}. Only when it passes, the patch is **verified**."
    if "approved_in" in patch:  # the server goes on by itself after the approval
        ask = f"After your approval the server applies it by itself, makes a commit, and has to {again}. Only when it passes, the patch is **verified**." if state == "proposed" else f"The server applies an approved patch by itself, and has to {again}. If it was interrupted: `lnxdev-cli patch apply {name}`"
    lines = [title, "", "### On the Server", "", "```bash", *steps, "```", "", *([f"**You approve it in GitHub issue #{patch['issue'] or patch['shown_in']}**, with the label `patch:approved`{', or with this command: the first answer counts' if both else ''}; an AI agent never does it.", ""] if state == "proposed" and in_issue else []), ask if state in ("proposed", "approved") else "It is in the source already, and its test has passed.", ""]
    commit, bug, file, site = patch["commit"].rstrip("+"), patch.get("failed_commit", "").rstrip("+"), patch.get("file", ""), repository()
    raw = f"{site.replace('https://github.com/', 'https://raw.githubusercontent.com/')}/{patch.get('db_branch', '')}/{RESULTS}/{server}/{file}"
    if not address or not re.fullmatch(r"[0-9a-f]{7,40}", bug) or file != f"{PATCH_FOLDER}/{name}.diff" or not re.fullmatch(r"https://[\w./-]+", raw):
        return lines
    own = [f"git clone {address}.git", f"cd {address.rsplit('/', 1)[1]}", f"git switch --detach {bug[:12]}    # the source with the bug", f"curl -LO {raw}", f"git apply --check {name}.diff      # says nothing if it fits", f"git apply {name}.diff"]
    lines += ["### In Your Own Copy", "", "```bash", *own, "```", ""]
    if re.fullmatch(r"[0-9a-f]{7,40}", commit):
        lines += [f"Or take the commit, which has the same change: `git cherry-pick {commit[:12]}`", ""]
    return lines


def patch_logs(patch: dict, runs: dict[str, dict]) -> dict[str, str]:
    """Return the texts of a patch in the order of the work: the bug, its analysis, the fix, and where it is in Git. Without a text there is no log."""
    def lines_of(facts: list[tuple[str, object]]) -> list[str]:
        return [f"{name + ':':<14}{text}" for name, text in facts if text]

    def tests(key: str) -> list[str]:
        return [line for test in patch["tests"] for line in (f"{test['test_id']}  {test['description']}".rstrip(), f"    {test[key] or 'Not verified yet'}")]

    def in_git(commit: str, branch: str) -> list[tuple[str, object]]:
        """Where the source of a commit is: repository, branch, commit, and whether GitHub has it."""
        number, address = commit.rstrip("+"), patch.get("repository", "")
        if not number:
            return [("Repository", address), ("Commit", "none yet")]
        pushed = "" if "not_pushed" not in patch else "no" if number in patch["not_pushed"] else "yes"
        more = "  with changes that were not committed" if commit.endswith("+") else ""
        return [("Repository", address), ("Branch", branch), ("Commit", number + more), ("Pushed", pushed), ("Link", f"{address}/commit/{number}" if address and pushed != "no" else "")]

    def merged() -> list[tuple[str, object]]:
        if "merge" not in patch:
            return []
        pull = patch.get("pull_request")
        return [("Merged", f"into {patch['merge']}" if patch["merge"] else "no"), ("Pull request", f"{patch.get('repository', '')}/pull/{pull['number']} ({pull['state']})" if pull else "none")]

    head = [("PATCH_ID", patch["patch_id"]), ("BUG_ID", patch["bug_id"])]
    logs = {"Bug": "\n".join([*lines_of([*head, ("Failed in", patch["failed_run"]), ("Mode", patch["mode"]), *in_git(patch.get("failed_commit", ""), patch.get("failed_branch", ""))]), "", patch.get("bug", ""), "", "Test before the patch:", *tests("before")])}
    if patch.get("root_cause"):
        places = ["", "Source:", *(f"    {place}" for place in patch["references"])] if patch.get("references") else []
        logs["Analysis"] = "\n".join([*lines_of(head), "", patch["root_cause"], *places])
    current, following = patch_steps(patch)
    state = [*head, ("State", patch["state"]), ("Current Step", current), ("Next Step", following)]
    logs["Fix"] = "\n".join([*lines_of([*state, ("Verified in", patch["verified_run"])]), "", patch.get("summary", ""), "", "Test after the patch:", *tests("after")])
    analysis = f"\n{'':<14}".join(textwrap.wrap(patch.get("root_cause", ""), 100, break_long_words=False, break_on_hyphens=False))  # of the BUG_ID
    with_bug = [*in_git(patch.get("failed_commit", ""), patch.get("failed_branch", "")), ("Result", test_result(patch, "failed_run", runs)), ("Analysis", analysis), ("RUN_ID", patch["failed_run"])]
    with_patch = [*in_git(patch["commit"] or patch.get("verified_commit", ""), patch.get("verified_branch", "")), *merged(), ("Result", test_result(patch, "verified_run", runs) or "not verified yet"), ("RUN_ID", patch["verified_run"])]
    logs["Git"] = "\n".join([*lines_of(state), "", "- With the bug:", *lines_of(with_bug), "", "- With the patch:", *lines_of(with_patch)])
    return {name: re.sub(r"\n{3,}", "\n\n", text).replace("\n\n- With the", "\n\n\n- With the") + "\n" for name, text in logs.items()}


def test_result(patch: dict, key: str, runs: dict[str, dict]) -> str:
    """Return FAIL or PASS for the tests of the bug in the job with the bug, or in that with the patch. Empty: not known."""
    tests = runs.get(patch[key], {}).get("tests", {})
    counts = [tests[test["test_id"]].get("failed", 0) for test in patch["tests"] if test["test_id"] in tests]
    return ("FAIL" if any(counts) else "PASS") if counts else ""


def patch_json(patch: dict, runs: dict[str, dict]) -> str:
    """Return where a patch is in Git, for programs. null: not known, or not public."""
    def place(commit: str, branch: str, key: str) -> dict:
        number = commit.rstrip("+")
        return {
            "branch": branch or None, "commit": number or None, "not_committed_changes": commit.endswith("+"), "push": number not in patch["not_pushed"] if number and "not_pushed" in patch else None,
            "result": test_result(patch, key, runs) or None, "run_id": patch[key] or None,
        }  # fmt: skip

    fix = place(patch["commit"] or patch.get("verified_commit", ""), patch.get("verified_branch", ""), "verified_run")
    current, following = patch_steps(patch)
    data = {
        "patch_id": patch["patch_id"], "bug_id": patch["bug_id"], "state": patch["state"], "current_step": current, "next_step": following, "date": patch["date"], "repository": patch.get("repository") or None,
        "with_the_bug": place(patch.get("failed_commit", ""), patch.get("failed_branch", ""), "failed_run"),
        "with_the_patch": fix | {"merge": patch.get("merge"), "pull_request": patch.get("pull_request")},
    }  # fmt: skip
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def failed_logs(server: str, patch: dict, root: Path) -> str:
    """Return what the tests of a bug have printed: for each one the log of its first repetition that has failed, if the server has published it."""
    texts = []
    for name in [patch["failed_run"], *(test["test_id"] for test in patch["tests"])]:
        if not re.fullmatch(r"[\w-]+", name):
            return ""
    for test in patch["tests"]:
        logs = [path.read_text(encoding="utf-8", errors="replace") for path in sorted((root / RESULTS / server / patch["failed_run"]).glob(f"run-*-test-{test['test_id']}.log"))]
        if log := next((log for log in logs if re.search(r": (?:FAIL|ERROR)\b", log.partition("\n")[0])), None):
            texts.append(f"\n{'=' * 20} Log of the failed test {test['test_id']} {'=' * 20}\n\n{log.rstrip()}\n")
    return "".join(texts)


def add_patch_pages(pages: dict[str, str], root: Path, patches: list[tuple[str, dict]]) -> None:
    """Write the page and the logs of each patch, with the change itself if the server has published its file."""
    for server, patch in patches:
        if (name := f"{server}/{PATCH_FOLDER}/{patch['patch_id']}-bug.log") in pages:
            pages[name] += failed_logs(server, patch, root)
    for name, text in pages.items():
        page = root / RESULTS / name
        page.parent.mkdir(parents=True, exist_ok=True)
        if (file := page.with_name(page.stem.removesuffix("-fix") + ".diff")).is_file():
            change = file.read_text(encoding="utf-8").rstrip("\n")
            text += f"\nChange:\n\n{change}\n" if name.endswith("-fix.log") else ""
            text = text.replace("\n## How to Apply It\n", f"\n## Change\n\n~~~~diff\n{change}\n~~~~\n\n## How to Apply It\n", 1)
        page.write_text(text, encoding="utf-8")


def source_rows(sources: dict[tuple[str, str], list[tuple[dict, str]]]) -> list[str]:
    """Return a row for each repository: how many of its patches are verified, how many of these are merged, and how many of its bugs are fixed by one."""
    rows = []
    for (_, repository_link), own in sources.items():
        states, (newest, name) = [patch["state"] for patch, _ in own], own[0]
        bugs = {patch["bug_id"] for patch, _ in own}
        fixed = {patch["bug_id"] for patch, _ in own if patch["state"] == "verified"}
        verified = states.count("verified")
        counts = [f"**{verified} / {len(own)}**<br/>verified", f"**{sum(bool(patch.get('merge')) for patch, _ in own)} / {verified}**<br/>merged", f"**{len(fixed)} / {len(bugs)}**<br/>fixed", *(str(states.count(state)) for state in ("proposed", "approved", "rejected"))]
        rows.append(_line([f'<span class="one-line">{_text(newest["date"])}</span>', repository_link, *counts, f"{name}<br/>{_text(newest['state'])}", branch_link(newest)]))
    return rows


def patch_statistics(sources: dict[tuple[str, str], list[tuple[dict, str]]], empty: str) -> str:
    """Return how many patches there are in each state, and a row for each repository."""
    states = [patch["state"] for own in sources.values() for patch, _ in own]
    if not states:
        return empty
    count = f"**Patches: {len(states)}**, " + ", ".join(f"{states.count(state)} {state}" for state in ("proposed", "approved", "verified", "rejected")) + f", {sum(bool(patch.get('merge')) for own in sources.values() for patch, _ in own)} merged."
    return f"{count}\n\n" + _table("| Date | Repository | Patch Count | Merged | Bugs | proposed | approved | rejected | Latest | DB Branch |", source_rows(sources))


def patch_parts(patches: list[tuple[str, dict]], results: list[dict], known: dict[str, str], servers: dict[str, dict]) -> dict[str, str]:
    """Return the tables of the page Patch Results. patches has the name of the server and what it has published of a patch."""
    return patch_tables_and_pages(patches, results, known, servers)[0]


def patch_tables_and_pages(patches: list[tuple[str, dict]], results: list[dict], known: dict[str, str], servers: dict[str, dict]) -> tuple[dict[str, str], dict[str, str]]:
    """Return the tables, and the page and the logs of each patch by their paths in docs/tests, such as Server-A/patches/PT-UART-001.md."""
    if not patches:
        return dict.fromkeys(("issue-continuous-table", "issue-table", "db-list", "server-list", "continuous-table", "recent-table"), "There are no patches yet."), {}
    runs = {data["run_id"]: data for data in results}
    of_issues, local, recent, pages = [], [], [], {}
    sources: dict[bool, dict[tuple[str, str], list[tuple[dict, str]]]] = {True: {}, False: {}}  # of issues or not: the patches of each repository, the newest first
    for server, patch in sorted(patches, key=lambda entry: (entry[1]["date"], entry[1]["patch_id"]), reverse=True):
        def job(key: str) -> str:
            name = _text(patch[key])
            return f"[{name}]({runs[name]['server']}/{name}.md)" if name in runs else name or "-"

        def built(key: str) -> str:
            """A server until v0.27.1 does not send the commit with the patch, but the result of the job has its short form."""
            builds = runs.get(patch[key], {}).get("builds", {}).values()
            return next((build for build in builds if re.fullmatch(r"[0-9a-f]{7,40}\+?", build)), "")

        issue = {"run_id": "", "issue": patch["issue"]}
        if not PATCH_ID.fullmatch(patch["patch_id"]):
            raise ValueError("not a PATCH_ID")
        page = f"{server}/{PATCH_FOLDER}/{patch['patch_id']}.md"
        tests, logs = patch["tests"], patch_logs(patch, runs)
        pages |= {f"{page.removesuffix('.md')}-{title.lower()}.log": text for title, text in logs.items()} | {f"{page.removesuffix('.md')}.json": patch_json(patch, runs)}
        text, address = merge_link(patch)
        merge = ", ".join(part for part in (f"merged into {_text(patch['merge'])}" if patch.get("merge") else "", f"[{text}]({address})" if address else "") if part)
        step_lines = [" → ".join(f"[{title}]({page.removesuffix('.md')}-{title.lower()}.log)" if title in logs else title for title in ("Bug", "Analysis", "Fix", "Git"))]
        if merge:
            step_lines.append(f"→ Merge: {merge}")
        step_lines[-1] += f", [JSON]({page.removesuffix('.md')}.json)"
        steps = " ".join(step_lines)
        branch = patch.get("db_branch", "-")
        name, bug, state = f"**[{patch['patch_id']}]({page})**", f"[{_text(patch['bug_id'])}]({page.removesuffix('.md')}-bug.log)", f"**{_text(patch['state'])}**{approved_in(patch)}"

        def tested(key: str) -> str:
            """The result of the tests of the bug with one of the two commits, and their files."""
            run = runs.get(patch[key], {})
            if not (names := [test["test_id"] for test in tests if test["test_id"] in run.get("tests", {})]):
                return f"[Result]({run['server']}/{run['run_id']}.md)" if run else "-"
            failed = any(run["tests"][name].get("failed") for name in names)
            log = next(iter(re.findall(r"\[(?:\d+ )?Logs?\]\([^)]*\)", _job_files(run, names, ""))), f"[Result]({run['server']}/{run['run_id']}.md)")
            return f"**{'FAIL' if failed else 'PASS'}** {log}"

        files = "<br/>".join(text for key in ("failed_run", "verified_run") if (text := tested(key)) != "-")
        tested_on = runs.get(patch["verified_run"]) or runs.get(patch["failed_run"])
        board = board_link(tested_on, known) if tested_on else "-"
        place = [board, _text(patch["mode"]), branch_link(patch)]
        found = "<br/>".join(_text(test["test_id"]) for test in tests)
        named = "<br/>".join(filter(None, (name, state, f"merged into {_text(patch['merge'])}" if patch.get("merge") else "")))
        date = "<br/>".join(filter(None, (f'<span class="one-line">{_text(patch["date"])}</span>', issue_link(issue) if type(patch["issue"]) is int and patch["issue"] else "")))
        def branch_in(key: str) -> tuple[str, bool]:
            """Without Git, or without a branch, nothing is shown."""
            name = patch.get(key, "")
            return name, name in patch.get("public_branches", [])

        project_address = patch.get("repository", "")
        project_address = project_address if re.fullmatch(r"https://github\.com/[\w-]+/[\w.-]+", project_address) else ""
        with_bug = commit_link(patch.get("failed_commit") or built("failed_run"), project_address, *branch_in("failed_branch"), patch.get("not_pushed", []))
        with_patch = commit_link(patch["commit"] or patch.get("verified_commit") or built("verified_run"), project_address, *branch_in("verified_branch"), patch.get("not_pushed", []))
        project = _text(patch.get("project", "")) or "-"
        patch_file = f"[{_text(patch['patch_id'])}.diff]({server}/{patch['file']})" if patch.get("file") == f"{PATCH_FOLDER}/{patch['patch_id']}.diff" else ""
        address = f"[{project_address.removeprefix('https://github.com/')}]({project_address})" if project_address else "-"
        sources[type(patch["issue"]) is int and bool(patch["issue"])].setdefault((server, address if project_address else "Only on the server" if project == "-" else project), []).append((patch, name))
        source = "<br/>".join(f'<span class="one-line">{title}: {" ".join(reversed(text.split(" in ", 1)))}</span>' for title, text in (("Bug", with_bug), ("Patch", with_patch)) if text != "-") or "-"
        table_steps = "<br/>".join(f'<span class="one-line">{line}</span>' for line in step_lines)
        if type(patch["issue"]) is int and patch["issue"]:
            of_issues.append(_line([date, named, bug, found, table_steps, source, *place]))
        else:
            recent.append(_line([date, named, bug, found, table_steps, source, *place]))
            local.append({"server": server, "date": _text(patch["date"]), "db_branch": branch})
        facts = [
            ("State", state), ("Merge or Pull Request", merge), ("BUG_ID", bug), ("GitHub Issue", issue_link(issue)), ("Patch Information", steps),
            ("BOARD_ID", board.strip("-")), ("Project", project.strip("-")), ("Repository", address.strip("-")), ("Commit with the bug", with_bug.strip("-")), ("Commit with the patch", with_patch.strip("-")), ("Patch file", patch_file), ("Failed in", job("failed_run")), ("Verified in", job("verified_run")), ("Test logs", files),
        ]  # fmt: skip
        lines = ["## Patch Summary", "", "| Item | Content |", "|---|---|", *(_line([name, text]) for name, text in facts if text), ""]
        lines += [f"## {title_of_tests([test['test_id'] for test in tests])} Results", "", "| CT_ID or DV_ID | What it tests | Mode | Before the patch | After the patch |", "|---|---|---|---|---|"]
        lines += [
            _line([_text(test["test_id"]), _text(test["description"]) or "-", _text(patch["mode"]), _text(test["before"]), _text(test["after"]) or "Not verified yet"])
            for test in tests
        ]
        text = re.sub(r"\]\((?!https?:|#)", "](../../", "\n".join(lines))  # the page is two folders below the tables
        back = f"Go Back to all [Patch Results](../../{PATCH_PAGE})"
        pages[page] = "\n".join([f"# {patch['patch_id']} Patch Result", "", back, "", text, "", *how_to_apply(server, patch, project_address)]) + "\n"
    columns = "Date | PATCH_ID, State | BUG_ID | CT_ID or DV_ID | Patch Information | Target Branch / Commit | BOARD_ID | Mode | DB Branch |"
    return {
        "issue-continuous-table": patch_statistics(sources[True], "There are no patches of GitHub issues yet."),
        "issue-table": _table(f"| {columns}".replace("Date", "Date, GitHub Issue", 1), of_issues) if of_issues else "There are no patches of GitHub issues yet.",
        **place_parts(local, known, servers, "Patches"),
        "continuous-table": patch_statistics(sources[False], "There are no results yet."),
        "recent-table": recent_table(f"| {columns}", recent),
    }, pages


def _plain(text: object) -> str:
    """Return the text of a request for one cell: its Markdown is shown, and makes no link or picture."""
    return re.sub(r"([\\`*_\[\]!~#])", r"\\\1", " ".join(str(text).split())).replace("&", "&amp;").replace("<", "&lt;").replace("|", "\\|")


def ai_rows(entries: list[dict]) -> list[str]:
    """Return a row of the table Run Logs for each request to an AI: the file that it has read, and the log with the whole prompt and answer."""
    rows = []
    for entry in sorted(entries, key=lambda entry: entry["started"]):
        files, source = f"../{entry['server']}/{AI_FOLDER}/{entry['id']}", entry.get("source") or ""
        repetition, what = READ_FILE.search(source).groups() if READ_FILE.search(source) else ("-", "")
        name = AI_NAMES[entry["agent"]] + (f", {_plain(what)}" if what else "")
        rows.append(_line([name, repetition, f"[Log]({files}.log)" if entry.get("log") else f"[JSON]({files}.json)"]))
    return rows


def with_requests(lines: list[str], entries: list[dict]) -> list[str]:
    """Add the requests to an AI about a job to its Run Logs."""
    if not entries:
        return lines
    place = next((number for number, line in enumerate(lines) if re.fullmatch(r"#+ (Run|Other) Logs", line)), None)
    if place is None:
        return [*lines, "", "## Run Logs", "", "| Of | Run | Log |", "|---|---|---|", *ai_rows(entries)]
    end = next((number for number in range(place + 1, len(lines)) if lines[number].startswith("#")), len(lines))
    last = max(number for number in range(place, end) if number == place or lines[number].startswith("|"))
    return [*lines[: last + 1], *ai_rows(entries), *lines[last + 1 :]]


def add_requests(results: list[dict], requests: list[dict]) -> None:
    """Give each result the requests to an AI about it: those of its own job, and those that have read one of its files. All others are on no page."""
    runs = {data["run_id"]: data for data in results}
    for entry in requests:
        for run in dict.fromkeys([entry.get("run_id") or "", *RESULT_PATH.findall(entry.get("source") or "")]):
            if run in runs:
                runs[run].setdefault("requests", []).append(entry)


OLD_FIELD = re.compile(r'"(job_id|failed_job|verified_job)":')
NEW_FIELDS = {"job_id": '"run_id":', "failed_job": '"failed_run":', "verified_job": '"verified_run":'}


PIPELINES = "hello|server-check|(?:C|FPGA|PCB|Thermal)-Check|C-Profile|Crash-Report|Firmware-Size|Mock-Tests|Network-Speed|UART-Stress|(?:Board|Sim)-ESP32-(?:Check|Crash|Full|Profile|Radio)"
OLD_PIPELINE = re.compile(  # Board-ESP32 was a board and a pipeline, so the place decides
    rf'("pipeline": "|^# (?=[\w-]+ (?:Pipeline|Test) Result|[\w-]+$)|^\| (?:PIPELINE_ID|Pipeline ID|Pipeline) \| `?)({PIPELINES}|(?:Board|Sim)-(?:ESP32|Linux))(?=["`\s]|$)|(?<![\w./-])()({PIPELINES.removeprefix("hello|")})(?![\w./-])', re.MULTILINE)
OLD_BOARD = re.compile(r"(?<![\w./-])(?:Board-(?=(?:ESP32|ESP32-S3|Linux)(?![\w./-]))|(?=Sim-(?:ESP32|Linux)(?![\w./-]))|(sim)-(?=\d(?![\w./-])))")


OLD_HW_IDS = {  # until v0.19.0; an own board looked like the next version of the board that it was made from
    "HW-AM62A7-001": "HW-PCB-AM62A7-001", "HW-AM62A7-002": "HW-PCB-AM62A7-CUSTOM-001", "HW-ESP32S3-001": "HW-PCB-ESP32S3-001", "HW-ESP32S3-002": "HW-PCB-ESP32S3-CUSTOM-001",
    "HW-FILTER-001": "HW-PCB-FILTER-001", "HW-PWM-001": "HW-RTL-PWM-001", "HW-FIFO-001": "HW-RTL-FIFO-001", "BD-AM62A7-Own": "BD-AM62A7_Custom", "BD-ESP32-S3-Own": "BD-ESP32_S3_Custom",
}  # fmt: skip
OLD_HW_ID = re.compile(rf"(?<![\w./-])(?:{'|'.join(OLD_HW_IDS)})(?![\w-])")


HERE = Path(__file__).resolve()  # the deployment copies both files into one folder, because it then takes the source of an older tag
FORMER_NAMES = runpy.run_path(str(next(path for path in (HERE.with_name("former_names.py"), HERE.parents[1] / "mcp/main_mcp/former_names.py") if path.is_file())))
FORMER_NAMES = FORMER_NAMES["PIPELINES"] | FORMER_NAMES["BOARDS"]
OLD_NAME = re.compile(rf"(?<![\w./-])(?:{'|'.join(sorted(FORMER_NAMES, key=len, reverse=True))})(?![\w/-]|\.\w)")


def ids_of_today(text: str) -> str:
    """Give pipelines, boards, and designs in an older result the names of today. A RUN_ID and the names of files stay, because they are addresses."""
    text = OLD_HW_ID.sub(lambda match: OLD_HW_IDS[match[0]], text)
    text = OLD_PIPELINE.sub(lambda match: f"{match[1] or ''}PL-{(match[2] or match[4]).removeprefix('Board-')}", text)
    text = re.sub(r"^\| \*\*Target Board\*\* \|", "| **BOARD_ID** |", text, flags=re.MULTILINE)
    text = re.sub(r"^\| \*\*Run time\*\* \|", "| **Total time** |", text, flags=re.MULTILINE)
    text = OLD_BOARD.sub(lambda match: "BD-Sim-" if match[1] else "BD-", text)
    return OLD_NAME.sub(lambda match: FORMER_NAMES[match[0]], text)


def use_new_names(files: list[Path]) -> None:
    """Older results call the RUN_ID job_id. The site shows one name; the files on the db branches stay as they are."""
    for path in files:
        if path.suffix in (".json", ".md") and path.is_file():
            old = path.read_bytes().decode("utf-8", "surrogateescape")
            if (new := ids_of_today(OLD_FIELD.sub(lambda match: NEW_FIELDS[match[1]], old))) != old:
                path.write_bytes(new.encode("utf-8", "surrogateescape"))


VIEWER_LINK = re.compile(r"(\(https://app\.surfer-project\.org/\?load_url=[^)&]+)(\), or \[download for GTKWave\]\(([\w./-]+\.vcd)\))")
VOLTAGE_PAGE = Path(RESULTS) / "voltage.html"  # Surfer cannot draw two voltages in one graph
VIEWER_LOOK = ("toggle_side_panel", "theme_select light+")  # more room for the signals, and a white page as the site
MOST_VOLTAGES = 20  # Surfer gives the first 26 signals one letter each


def declarations(vcd: str) -> list[list[str]]:
    """Return the declarations of a recording."""
    return [part.split() for part in vcd.partition("$enddefinitions")[0].split("$end")]


def viewer_commands(vcd: str) -> str:
    """Return what Surfer does after it has loaded a recording. Without this, it draws no signal, and the page looks empty."""
    scopes, kinds, depth = [], [], 0
    for words in declarations(vcd):
        if words[:1] == ["$scope"]:
            scopes += [words[2]] if depth == 0 and re.fullmatch(r"\w+", words[2]) else []
            depth += 1
        elif words[:1] == ["$upscope"]:
            depth -= 1
        elif words[:1] == ["$var"]:
            kinds.append(words[1])
    commands = [f"scope_add_recursive {scope}" for scope in scopes]
    if set(kinds) == {"real"} and len(kinds) <= MOST_VOLTAGES:  # as a line; otherwise Surfer writes the numbers
        for index in range(len(kinds)):
            commands += [f"item_focus {chr(ord('a') + index)}", "item_set_analog interpolated", "item_set_height 12"]
        commands.append("item_unfocus")
    return ";".join([*VIEWER_LOOK, *commands, "zoom_fit"]) if commands else ""


def show_signals(pages: list[Path]) -> None:
    """Open voltages in the graph of this site, and let Surfer draw all other signals, in older results too. The files on the db branches stay as they are."""
    has_graph = VOLTAGE_PAGE.is_file()  # the pages come from the latest tag, which may not have it yet

    def link(match: re.Match, page: Path) -> str:
        recording = page.parent / match[3]
        if not recording.is_file():
            return match[0]
        vcd = recording.read_text(encoding="utf-8", errors="replace")
        if has_graph and {words[1] for words in declarations(vcd) if words[:1] == ["$var"]} == {"real"}:
            return f"(../{VOLTAGE_PAGE.name}?file={urllib.parse.quote(f'{page.parent.name}/{match[3]}')}{match[2]}"
        commands = viewer_commands(vcd)
        return f"{match[1]}&startup_commands={urllib.parse.quote(commands, safe='')}{match[2]}" if commands else match[0]

    for page in pages:
        if page.suffix == ".md" and page.is_file() and VIEWER_LINK.search(old := page.read_bytes().decode("utf-8", "surrogateescape")):
            page.write_bytes(VIEWER_LINK.sub(lambda match: link(match, page), old).encode("utf-8", "surrogateescape"))


def read_branch(branch: str, results: list[dict], root: Path, servers: dict[str, dict], patches: dict[str, list[dict]], requests: list[dict]) -> None:
    """Copy the files of a branch to root, and add their data to the results, servers, patches, and requests to an AI."""
    names = [name for name in git("ls-tree", "-r", "--name-only", f"origin/{branch}", f"{RESULTS}/").splitlines()]
    if names:
        files = subprocess.run(["git", "archive", f"origin/{branch}", RESULTS], check=True, stdout=subprocess.PIPE).stdout
        with tarfile.open(fileobj=io.BytesIO(files)) as archive:
            archive.extractall(root, filter="data")
        use_new_names([root / name for name in names])
        show_signals([root / name for name in names])
    for name in names:
        if name.endswith(".json") and name.count("/") == 4 and name.split("/")[3] == AI_FOLDER:
            try:
                data = json.loads((root / name).read_text(encoding="utf-8")) | {"db_branch": branch}
                if data["agent"] in AI_NAMES and name == f"{RESULTS}/{data['server']}/{AI_FOLDER}/{data['id']}.json":
                    ai_rows([data])  # one that makes no row is not used
                    requests.append(data)
            except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
                print(f"{name} is not a request to an AI.")
        if name.endswith(".json") and name.count("/") == 3:  # docs/tests/<server>/<RUN_ID>.json; the files of the steps are one folder below
            try:
                data = json.loads((root / name).read_text(encoding="utf-8"))
                if name.endswith(f"/{SERVER_FILE}"):
                    if JOB.fullmatch(data["server"]) and name == f"{RESULTS}/{data['server']}/{SERVER_FILE}":
                        if data["server"] not in servers:  # the newest branch comes first
                            server_page(data, [], {})  # a description that makes no page is not used
                            servers[data["server"]] = data | {"db_branch": branch}
                    continue
                if name.endswith(f"/{PATCH_FILE}"):
                    if JOB.fullmatch(data["server"]) and data["server"] not in patches:  # the newest branch comes first and has all of them
                        patch_parts([(data["server"], patch) for patch in data["patches"]], [], {}, {})  # one that makes no table is not used
                        patches[data["server"]] = [patch | {"db_branch": branch} for patch in data["patches"]]
                    continue
                row(data, {})  # a result without everything that a row needs is not used
                data["db_branch"] = branch
                if data["board"] == "no board":  # its name before v0.26.0; results with the same board are compared
                    data["board"] = "NoBoard"
                page = (root / name).with_suffix(".md")
                if page.is_file() and data.get("target_board") == "none" and kind_of(data) != "ci-cd":  # an older test or pipeline; a build still has none
                    data["target_board"] = "NoBoard"
                    page.write_text(page.read_text(encoding="utf-8").replace("| **BOARD_ID** | none |", "| **BOARD_ID** | NoBoard |"), encoding="utf-8")
                if page.is_file():  # without its page, there is nothing to link
                    results.append(data)
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                print(f"{name} is not a report.")


def server_menu(root: Path) -> dict[str, list[tuple[str, str]]]:
    """Return title and page of each server that has described itself, for the entry All Servers in the menu."""
    return {f"tests/{SERVER_PAGE}": [(page.parent.name, f"tests/{page.parent.name}/server.md") for page in sorted((root / RESULTS).glob("*/server.md"))]}


def add_to_menu(config: Path, menu: dict[str, list[tuple[str, str]]]) -> None:
    """Write the servers into mkdocs.yml, below All Servers. An older release has no such entry and stays as it is."""
    text = config.read_text(encoding="utf-8")
    for all_servers, servers in menu.items():
        entries = "".join(f"\n          - {title}: {page}" for title, page in servers if f"- {title}: {page}\n" not in f"{text}\n")
        text = re.sub(rf"^          - All Servers: {re.escape(all_servers)}$", lambda found: found[0] + entries, text, flags=re.MULTILINE)
    config.write_text(text, encoding="utf-8")


def collect(root: Path) -> dict[str, dict[str, str]]:
    """Copy the results of all db branches to docs/tests in root, and return the tables for the pages of the results."""
    results: list[dict] = []
    servers: dict[str, dict] = {}
    patches: dict[str, list[dict]] = {}
    requests: list[dict] = []
    for branch in fetch():
        read_branch(branch, results, root, servers, patches, requests)
    known = known_servers(servers)
    requests.sort(key=lambda entry: entry["started"], reverse=True)
    add_requests(results, requests)
    add_ways_back(results, root, known)
    found = [(server, patch) for server, own in patches.items() for patch in own]
    link_patches(results, found)
    tables, pages = patch_tables_and_pages(found, results, known, servers)
    add_patch_pages(pages, root, found)
    return {"index.md": {}, CI_CD_PAGE: ci_cd_parts(results, known, servers), HW_PAGE: hw_parts(results, known, servers), PATCH_PAGE: tables, SERVER_PAGE: server_table(servers, results, root, known, found)} | {
        name: result_parts(results, kind, known, servers) for kind, (name, _) in PAGES.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Add the test results of all db branches to the documentation.")
    parser.add_argument("--index", type=Path, default=Path(RESULTS) / "index.md", help="the first page of the results; the pages for CI/CD, hardware, tests, pipelines, and patches are next to it")
    index = parser.parse_args().index
    Path(RESULTS).mkdir(parents=True, exist_ok=True)
    for name, tables in collect(Path()).items():
        source = index if name == "index.md" else index.with_name(name)
        page = source.read_text(encoding="utf-8")
        (Path(RESULTS) / name).write_text(fill(page, tables), encoding="utf-8")
    if (page := Path(RESULTS) / "ai-logs.md").is_file():  # only in v0.26.0 and v0.27.0: links of these releases lead to it
        page.write_text("# AI Logs\n\nThe result page of each job has them, in **Run Logs**: see [Pipeline Results](pipeline-results.md), [CI/CD Results](ci-cd-results.md), [CT Results](ct-results.md), or [Hardware Results](hardware-results.md).\n", encoding="utf-8")
    if (config := Path("mkdocs.yml")).is_file():
        config.write_text(re.sub(r"^ *- AI Logs: tests/ai-logs\.md\n", "", config.read_text(encoding="utf-8"), flags=re.MULTILINE), encoding="utf-8")
        add_to_menu(config, server_menu(Path()))


if __name__ == "__main__":
    main()
