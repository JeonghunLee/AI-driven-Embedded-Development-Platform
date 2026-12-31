"""Reports on the branches db_result_NN, with a repository in a folder instead of GitHub."""

import getpass
import json
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from main_mcp.config import ToolError, load_pipeline
from pipeline_runner import db_branch, issues
from pipeline_runner.pipeline import PipelineReport, StepReport
from pipeline_runner.reports import send_reports
from pipeline_runner.results import ResultFolder
from sub_mcp.equipment.capture_vcd import vcd


def git(*arguments, folder):
    return subprocess.run(["git", *arguments], cwd=folder, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def remote(tmp_path, monkeypatch):
    path = tmp_path / "remote.git"
    git("init", "--quiet", "--bare", str(path), folder=tmp_path)
    monkeypatch.setattr(db_branch, "remote_url", lambda repository: str(path))
    monkeypatch.setenv("GITHUB_PERSONAL_ACCESS_TOKEN", "secret-token")
    configure(tmp_path, monkeypatch)
    return path


def configure(tmp_path, monkeypatch, settings='server = "server-a"', report='["db-branch"]'):
    config = tmp_path / "target_boards.toml"
    config.write_text(f"""
lock_dir = "{tmp_path}"
[pipelines.PL-Sim_1-CI-CD-CT-MULTI-Hello-001]
directory = "{tmp_path}"
report = {report}
test = {{ unit = {{ command = ["true"] }}, end = {{ command = ["true"] }} }}
[db_branch]
repository = "owner/name"
{settings}
""")
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))


def job(tmp_path, failure="", image=False):
    """Return the folder and the reports of one finished run."""
    results = ResultFolder("PL-Sim_1-CI-CD-CT-MULTI-Hello-001", tmp_path / "result", "BD-Sim_1", "MOCK BD-Sim_1")
    folder = results.add_run()
    step = StepReport("test", "unit", "failed" if failure else "passed", failure=failure, seconds=1.5, values={"volt": 3.3})
    report = PipelineReport(run_id=1, pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001", directory=str(tmp_path), folder=str(results.path), repetition=folder.name, steps=[step], finished=True, passed=not failure)
    if image:
        Path(f"{folder}-wave 1.svg").write_text("<svg/>")
        Path(f"{folder}-wave 1.vcd").write_text("$end")
    results.finish_run(folder, report)
    return results, [report]


def files(remote, branch):
    return git("ls-tree", "-r", "--name-only", branch, folder=remote).splitlines()


def show(remote, name):
    return git("show", name, folder=remote)


def branches(remote):
    return git("branch", "--format=%(refname:short)", folder=remote).split()


def test_report_and_overview(remote, tmp_path):
    results, reports = job(tmp_path, image=True)
    [line] = send_reports(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports, "claude")
    name = results.path.name
    assert line == f"Report on GitHub: https://github.com/owner/name/blob/db_result_00/docs/tests/server-a/{name}.md"
    folder = f"docs/tests/server-a/{name}"
    assert files(remote, "db_result_00") == ["README.md", f"{folder}.json", f"{folder}.md", f"{folder}/run-001-wave_1.svg", f"{folder}/run-001-wave_1.vcd", "docs/tests/server-a/server.json", "docs/tests/server-a/settings/target_boards.toml"]
    page = show(remote, f"db_result_00:{folder}.md")
    assert "0 of 1 runs failed" in page and "| test.unit | passed | - | 1.5 | volt = 3.3 |" in page
    assert f"({name}/run-001-wave_1.svg)\n\nAll samples: " in page and f"[download for GTKWave]({name}/run-001-wave_1.vcd)" in page
    assert f"| [{name}]({folder}.md) | server-a | - | PL-Sim_1-CI-CD-CT-MULTI-Hello-001 | MOCK BD-Sim_1 | **passed**<br/>1 / 1 |" in show(remote, "db_result_00:README.md")
    assert "secret-token" not in git("log", "--all", "-p", folder=remote)


def test_nothing_internal_is_published(remote, tmp_path, monkeypatch):
    failure = f"ERROR 10.1.2.3 in {Path.home()}/a by {getpass.getuser()}"
    results, reports = job(tmp_path, failure)
    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports, "summary")
    everything = git("log", "--all", "-p", folder=remote)
    assert "| Failed steps | test.unit |" in everything and "**failed**" in everything
    for text in ("ERROR", "summary", str(tmp_path), str(Path.home())):
        assert text not in everything

    configure(tmp_path, monkeypatch, 'server = "server-a"\npublish_details = true')
    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), *job(tmp_path, failure), "summary of 10.1.2.3")
    everything = git("log", "--all", "-p", folder=remote)
    assert "ERROR <address> in ~/a by <user>" in everything and "summary of <address>" in everything
    assert "10.1.2.3" not in everything and str(Path.home()) not in everything


def test_logs_are_files_on_the_branch(remote, tmp_path, monkeypatch):
    """Only with publish_details: the last and the first failed run, the end of each log, and nothing internal."""
    results, reports = job(tmp_path, "broken")
    for number, passed in ((2, True), (3, True)):
        folder = results.add_run()
        reports.append(PipelineReport(run_id=number, pipeline="PL-Sim_1-CI-CD-CT-MULTI-Hello-001", directory=str(tmp_path), folder=str(results.path), repetition=folder.name, steps=[], finished=True, passed=passed))
        results.finish_run(folder, reports[-1])
    for number in (1, 2, 3):
        (results.path / f"run-00{number}-log-uart.log").write_text(f"\x1b[32mrun {number}\x1b[0m at 10.1.2.3 MAC: 24:0a:c4:11:22:33 {{b'\\xaa4\\x12', b'ok'}}\n/dev/serial/by-id/usb-FTDI_FT4SECRET-if00\n```\n--8<-- x")
        (results.path / f"run-00{number}-empty.log").write_text("\n")
    (results.path / "run-003-log-long.log").write_text("".join(f"line {number}\n" for number in range(1700)))
    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)
    assert not [name for name in files(remote, "db_result_00") if name.endswith(".log")]

    configure(tmp_path, monkeypatch, 'server = "server-a"\npublish_details = true')
    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)
    folder = f"docs/tests/server-a/{results.path.name}"
    names = [name for name in files(remote, "db_result_00") if name.endswith(".log")]
    assert names == [f"{folder}/{name}" for name in ("run-001-log-uart.log", "run-003-log-long.log", "run-003-log-uart.log")]
    text = show(remote, f"db_result_00:{names[0]}")
    assert text.startswith("run 1 at <address> MAC: <mac> {<bytes>, b'ok'}\n/dev/serial/by-id/<adapter>\n") and "SECRET" not in text
    long = show(remote, f"db_result_00:{names[1]}")
    assert long.startswith("... the first 700 lines are only on the server\nline 700\n") and long.rstrip().endswith("line 1699")
    assert f"| uart | run-001 | [Log]({results.path.name}/run-001-log-uart.log) |" in show(remote, f"db_result_00:{folder}.md")

    clone = tmp_path / "clone"
    clone.mkdir()
    git("init", "--quiet", folder=clone)
    git("remote", "add", "origin", str(remote), folder=clone)
    (clone / "mkdocs.yml").write_text("repo_url: https://github.com/owner/name\nnav:\n      - Results by Server:\n          - All Servers: tests/all-servers.md\n")
    for name in ("index.md", "ci-cd-results.md", "ct-results.md", "pipeline-results.md", "patch-results.md", "hardware-results.md", "all-servers.md"):
        (tmp_path / name).write_text("<!-- recent-table -->")
    script = Path(__file__).parents[2] / "scripts" / "add_results.py"
    subprocess.run([sys.executable, str(script), "--index", str(tmp_path / "index.md")], cwd=clone, check=True)
    page = (clone / f"{folder}.md").read_text()
    rows = page.split("\n")
    wrong = [(above, line) for above, line in zip(rows, rows[1:]) if line.startswith("|--") and line.count("|") != above.count("|")]
    assert not wrong  # a line with another number of columns shows the whole table as text
    places = [page.index(f"\n{part}\n") for part in ("## PIPELINE Summary", "### Run Steps", "### Run Logs", "### Compare Results of the Same Test", "## Errors and Warnings")]
    assert places == sorted(places)
    assert f"| Report | [JSON]({results.path.name}.json) |" in page and "```" not in page.partition("## Errors and Warnings")[0]  # links instead of long boxes


def test_each_server_has_its_own_branch(remote, tmp_path, monkeypatch):
    configs = []
    for number in range(4):
        configure(tmp_path, monkeypatch, f'server = "server-{number}"')
        configs.append((load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), db_branch.load_db_branch_config(), *job(tmp_path)))
    names = iter(configs)
    monkeypatch.setattr(db_branch, "load_db_branch_config", lambda: next(names)[1])
    with ThreadPoolExecutor() as pool:  # all of them want the first free number
        links = list(pool.map(lambda item: db_branch.publish(item[0], item[2], item[3]).address, configs))
    assert len(set(links)) == 4 and branches(remote) == [f"db_result_0{number}" for number in range(4)]
    owners = {}
    for branch in branches(remote):
        [server] = {name.split("/")[2] for name in files(remote, branch) if name.startswith("docs/tests/")}
        owners[server] = branch
        assert f"This branch belongs to {server}" in show(remote, f"{branch}:README.md")
    assert sorted(owners) == [f"server-{number}" for number in range(4)]

    monkeypatch.undo()
    for name, former, owner in (("server-1", "[]", "server-1"), ("Server-New", '["server-2"]', "server-2")):
        configure(tmp_path, monkeypatch, f'server = "{name}"\nformer_names = {former}')
        monkeypatch.setattr(db_branch, "remote_url", lambda _: str(remote))
        assert f"/{owners[owner]}/" in db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), *job(tmp_path)).address
    assert len(branches(remote)) == 4


def test_next_branch(remote, tmp_path, monkeypatch):
    monkeypatch.setattr(db_branch, "MOST_REPORTS", 2)
    config = load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001")
    links = [db_branch.publish(config, *job(tmp_path)).address for _ in range(3)]
    assert [re.search(r"db_result_\d+", link)[0] for link in links] == ["db_result_00", "db_result_00", "db_result_01"]
    assert len(files(remote, "db_result_01")) == 5  # begins empty
    git("branch", "db_result_07", "db_result_00", folder=remote)  # full as well
    assert "db_result_08" in db_branch.publish(config, *job(tmp_path)).address


def test_problems_do_not_change_the_result(remote, tmp_path, monkeypatch):
    hook = remote / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho 'Permission denied' >&2\nexit 1\n")
    hook.chmod(0o755)
    config, (results, reports) = load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), job(tmp_path)
    [line] = send_reports(config, results, reports, "claude")
    assert line.startswith("No report on GitHub: git push failed") and "secret-token" not in line
    monkeypatch.setattr(db_branch, "remote_url", lambda repository: str(tmp_path / "missing"))
    [line] = send_reports(config, results, reports, "claude")
    assert line.startswith("No report on GitHub: git ls-remote failed")
    reports[0].stopped = True
    assert send_reports(config, results, reports, "claude") == []


@pytest.mark.parametrize("settings", ["", 'server = "../x"', 'server = "a"\nbranch = "main"', 'server = "a"\npublish_details = 1', 'server = "a"\nsite = "http://x"'])
def test_wrong_settings(remote, tmp_path, monkeypatch, settings):
    configure(tmp_path, monkeypatch, settings)
    with pytest.raises(ToolError, match=r"\[db_branch\]"):
        db_branch.load_db_branch_config()


def test_json_can_be_read_by_programs(remote, tmp_path):
    results, reports = job(tmp_path)
    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)
    data = json.loads(show(remote, f"db_result_00:docs/tests/server-a/{results.path.name}.json"))
    assert data["statistics"]["runs"] == 1 and data["last_run"][0]["values"] == {"volt": 3.3}


@pytest.fixture
def site(monkeypatch):
    """GitHub and its site: the page appears with the third request."""
    seen = []

    class Site(BaseHTTPRequestHandler):
        def answer(self, code):
            seen.append((self.command, self.path, self.headers.get("Authorization")))
            self.send_response(code)
            self.end_headers()

        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.answer(204)

        def do_GET(self):
            self.answer(200 if len(seen) >= 4 else 404)

        def log_message(self, *arguments):
            pass

    with HTTPServer(("127.0.0.1", 0), Site) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        monkeypatch.setattr(db_branch, "API", f"http://127.0.0.1:{server.server_port}")
        yield seen
        server.shutdown()


def test_page_on_the_site(remote, tmp_path, monkeypatch, site):
    configure(tmp_path, monkeypatch, 'server = "server-a"\nsite = "https://owner.github.io/name/"')
    results, reports = job(tmp_path)
    published = db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)
    path = f"/tests/server-a/{results.path.name}.html"
    assert published.page == f"https://owner.github.io/name{path}" and not published.problem
    assert site == [{"event_type": "db-result"}, ("POST", "/repos/owner/name/dispatches", "Bearer secret-token")]

    monkeypatch.setattr(db_branch.time, "sleep", lambda seconds: None)
    published.page = f"{db_branch.API}{path}"
    assert db_branch.wait_for_page(published)
    assert site[2:] == [("GET", f"{path}?attempt={number}", None) for number in (1, 2, 3)]  # the token stays at GitHub
    published.problem = "not started"
    assert not db_branch.wait_for_page(published)


def test_older_results_without_a_board_are_counted_with_the_new_ones(remote, tmp_path, monkeypatch):
    """Before v0.26.0, a test or a pipeline without a board had the board none. A build still has it."""
    names = {}
    for kind in ("pipeline", "CI"):
        results, reports = job(tmp_path)
        db_branch.publish(replace(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), kind=kind), results, reports)
        names[kind] = results.path.name
    clone = tmp_path / "clone"
    git("clone", "--quiet", "--branch", "db_result_00", str(remote), str(clone), folder=tmp_path)
    for path in (clone / "docs/tests/server-a").glob("*-PL-*.*"):
        path.write_text(path.read_text().replace('"target_board": "NoBoard"', '"target_board": "none"').replace("| **BOARD_ID** | NoBoard |", "| **BOARD_ID** | none |").replace('"board": "NoBoard"', '"board": "no board"'))
    git("-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "--quiet", "-am", "older results", folder=clone)
    git("update-ref", "refs/remotes/origin/db_result_00", "HEAD", folder=clone)
    monkeypatch.chdir(clone)
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import read_branch

    results = []
    read_branch("db_result_00", results, tmp_path / "site", {}, {}, [])
    assert {data["run_id"]: data["target_board"] for data in results} == {names["pipeline"]: "NoBoard", names["CI"]: "none"}
    assert not [data for data in results if data["board"] == "no board"]
    assert "| **BOARD_ID** | NoBoard |" in (tmp_path / f"site/docs/tests/server-a/{names['pipeline']}.md").read_text()
    assert "| **BOARD_ID** | none |" in (tmp_path / f"site/docs/tests/server-a/{names['CI']}.md").read_text()


def test_results_in_the_documentation(remote, tmp_path, monkeypatch):
    monkeypatch.setattr(db_branch, "MOST_REPORTS", 1)
    names = []
    for issue, failure in ((None, ""), (12, "broken")):
        results, reports = job(tmp_path, failure, image=True)
        if issue:  # a pipeline that builds and flashes with IDs
            reports[0].builds = {"CI-APP-001": "1234567", "CD-APP-001": "CI-APP-001@1234567"}
        db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports, issue=issue)
        names.append(results.path.name)
    clone = tmp_path / "clone"
    clone.mkdir()
    git("init", "--quiet", folder=clone)
    git("remote", "add", "origin", str(remote), folder=clone)
    index = tmp_path / "index.md"
    for name in ("index.md", "ci-cd-results.md", "ct-results.md", "pipeline-results.md", "patch-results.md", "hardware-results.md", "all-servers.md"):
        (tmp_path / name).write_text("# Test Results\n\n<!-- issue-continuous-table -->\n<!-- issue-table -->\n## Local\n<!-- db-list -->\n<!-- server-list -->\n### Continuous\n<!-- continuous-table -->\n### Recent\n<!-- recent-table -->\n")
    script = Path(__file__).parents[2] / "scripts" / "add_results.py"
    (clone / "mkdocs.yml").write_text("repo_url: https://github.com/owner/name\nnav:\n      - Results by Server:\n          - All Servers: tests/all-servers.md\n      - Next: a.md\n")
    subprocess.run([sys.executable, str(script), "--index", str(index)], cwd=clone, check=True)
    menu = "          - All Servers: tests/all-servers.md\n          - server-a: tests/server-a/server.md\n      - Next: a.md\n"
    assert (clone / "mkdocs.yml").read_text().endswith(menu)
    assert (clone / "docs/tests/index.md").read_text().startswith("# Test Results")  # it only leads to the other pages
    page = (clone / "docs/tests/pipeline-results.md").read_text()
    issues, local = page.split("## Local")
    assert "**Jobs of GitHub issues: 1**, 0 passed, 1 failed." in issues and f"{names[0]}.md" not in issues
    assert f"<br/>[#12](https://github.com/owner/name/issues/12) | NoBoard | [PL-Sim_1-CI-CD-CT-MULTI-Hello-001](server-a/{names[1]}.md) | [CI-APP-001](server-a/{names[1]}.md)<br/>[CD-APP-001](server-a/{names[1]}.md) | - |" in issues
    assert f"{names[1]}.md" not in local and "-table -->" not in page and "-list -->" not in page
    branches, continuous = local.split("### Continuous")
    assert "| **[db_result_00](https://github.com/owner/name/tree/db_result_00)** | 1 |" in branches
    assert "| **[server-a](server-a/server.md)** |" in branches
    continuous, recent = continuous.split("### Recent")
    assert f"| NoBoard | **[PL-Sim_1-CI-CD-CT-MULTI-Hello-001](server-a/{names[0]}.md)** | mock | **passed**<br/>1 / 1 passed | [db_result_0" in continuous and f"{names[1]}.md" not in continuous
    assert f"| NoBoard | **[PL-Sim_1-CI-CD-CT-MULTI-Hello-001](server-a/{names[1]}.md)** | mock | **failed**<br/>0 / 1 passed | [db_result_0" in issues  # each has its own statistics
    assert f"| NoBoard | [PL-Sim_1-CI-CD-CT-MULTI-Hello-001](server-a/{names[0]}.md) |" in recent
    assert "| [db_result_00](all-servers.md#manage-servers) |" in recent
    assert "| GitHub Issue | [#12](" in (clone / f"docs/tests/server-a/{names[1]}.md").read_text()
    assert "no results of GitHub issues yet" in (clone / "docs/tests/ct-results.md").read_text()
    assert "no results yet" in (clone / "docs/tests/ct-results.md").read_text()
    page = (clone / "docs/tests/all-servers.md").read_text()
    assert page.count("**[server-a](server-a/server.md)** | 2 |") == 1 and "| **server-a** | [db_result_00](https://github.com/owner/name/tree/db_result_00)<br/>[db_result_01](" in page  # one row, although both branches describe it
    page = (clone / "docs/tests/server-a/server.md").read_text()
    titles = ["Results", "Operating System", "Settings", "Setup Target Board", "Setup Equipment", "Supported CT_IDs and DV_IDs"]
    assert re.findall(r"^## (.+)$", page, re.MULTILINE)[:6] == titles
    assert "## Installed Programs" in page and "## Latest Results" not in page
    tabs = re.findall(r'^=== "(.+)"$', page.split("## Operating System")[0], re.MULTILINE)
    assert tabs == ["Pipeline Results", "CI/CD Results", "CT Results", "Patch Results", "Hardware Results"]
    first = page.split('=== "CI/CD Results"')[0]
    assert "**1 jobs**" not in first and "**2 jobs**: 1 passed, 1 failed." in first and "    All jobs, with their logs: [Pipeline Results](../pipeline-results.md)" in first
    assert f" | **[PL-Sim_1-CI-CD-CT-MULTI-Hello-001](../server-a/{names[1]}.md)** | mock | **failed**<br/>1 / 2 passed |" in first and "db_result_0" not in first  # one row for each ID, and no jobs
    for name, other in (names, names[::-1]):
        text = (clone / f"docs/tests/server-a/{name}.md").read_text()
        assert text.split("\n")[2].startswith("Go Back to all [Pipeline Results](../pipeline-results.md) or to the [Execution Results Index](../index.md)")
        assert f"](../server-a/{other}.md)<br/>" in text and "](../all-servers.md#manage-servers) |" in text and text.count("this page") == 1
        assert (clone / f"docs/tests/server-a/{name}/run-001-wave_1.svg").exists()


def test_ci_cd_results_have_their_own_page(remote, tmp_path, monkeypatch):
    """They are on their page and in a tab of their server. The pipelines do not show them."""
    names = []
    for kind, name, builds, issue in (("CI", "CI-APP-001", {"CI-APP-001": "1234567"}, None), ("CD", "CI-APP-001-CD-APP-001", {"CI-APP-001": "89abcde", "CD-APP-001": "89abcde"}, 12)):
        results, reports = job(tmp_path)
        reports[0].builds = builds
        config = replace(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), kind=kind, name=name)
        db_branch.publish(config, results, reports, issue=issue)
        names.append(results.path.name)
    clone = tmp_path / "clone"
    clone.mkdir()
    git("init", "--quiet", folder=clone)
    git("remote", "add", "origin", str(remote), folder=clone)
    (clone / "mkdocs.yml").write_text("repo_url: https://github.com/owner/name\n\n")
    for name in ("index.md", "ci-cd-results.md", "ct-results.md", "pipeline-results.md", "patch-results.md", "hardware-results.md", "all-servers.md"):
        (tmp_path / name).write_text("<!-- issue-continuous-table -->\n<!-- issue-table -->\n## Local\n<!-- db-list -->\n<!-- server-list -->\n## State\n<!-- continuous-table -->\n## Recent\n<!-- recent-table -->\n")
    script = Path(__file__).parents[2] / "scripts" / "add_results.py"
    subprocess.run([sys.executable, str(script), "--index", str(tmp_path / "index.md")], cwd=clone, check=True)
    of_issue, local, state, recent = re.split(r"^## \w+$", (clone / "docs/tests/ci-cd-results.md").read_text(), flags=re.MULTILINE)
    first, second = (f"server-a/{name}.md" for name in names)
    issue = "[#12](https://github.com/owner/name/issues/12)"
    assert "**Jobs of GitHub issues: 1**, 1 passed" in of_issue
    assert f"<br/>{issue} | none | [CI-APP-001]({second}) | [CD-APP-001]({second}) | - | mock | **passed**<br/>1 / 1 | " in of_issue
    assert "/tree/db_result_00)** | 1 |" in local and "| **[server-a](server-a/server.md)** |" in local
    assert f"| - | **[CI-APP-001]({first})** | - | **passed**<br/>1 / 1 passed | [db_result_00](all-servers.md#manage-servers) |" in state and second not in state
    assert of_issue.index(f"**[CI-APP-001]({second})** | - | **passed**<br/>1 / 1 passed |") < of_issue.index(f"| none | **[CD-APP-001]({second})** | mock |")  # each has its own statistics
    assert f"| - | [CI-APP-001]({first}) | - | - | - | **passed**<br/>1 / 1 | " in recent and second not in recent
    server = (clone / "docs/tests/server-a/server.md").read_text().split('=== "CI/CD Results"')[1].split('=== "CT')[0]
    assert f"**[CI-APP-001](../{second})** | - | **passed**<br/>2 / 2 passed |" in server and f"**[CD-APP-001](../{second})** | mock |" in server and "**2 jobs**: 2 passed, 0 failed." in server
    assert "CI-APP-001" not in (clone / "docs/tests/pipeline-results.md").read_text()
    text = (clone / f"docs/tests/server-a/{names[0]}.md").read_text()
    assert "all [CI/CD Results](../ci-cd-results.md)" in text and "| CI_ID [CI-APP-001](../../pipeline/ci-cd-ct.md#continuous-integration-ci) | build 1234567 |" in text and "PIPELINE_ID" not in text


def test_ci_cd_inside_a_pipeline(monkeypatch):
    """CI/CD Results have it with its PIPELINE_ID and only its own steps, and count its own runs: a later test that has failed does not matter."""
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import ci_cd_jobs, ci_cd_rows, ci_cd_state

    steps = [{"step": name, "seconds": 1, "log": f"{name}.log", "json": f"{name}.json"} for name in ("build.CI-A-001.build", "deploy.CD-A-001.flash", "test.uart")]
    count = {"passed": 2, "failed": 0}
    pipeline = {"run_id": "20260102-100000-PL-A", "server": "s", "board": "MOCK", "kind": "pipeline", "pipeline": "PL-A", "db_branch": "db_result_00", "statistics": {"runs": 2, "failed_runs": 2},
                "ci_cd": {"CI-A-001": count, "CD-A-001": count | {"passed": 1, "failed": 1}, "CD-B-001": {"passed": 0, "failed": 0}}, "last_run": steps}  # fmt: skip
    alone = pipeline | {"run_id": "20260101-100000-CI-A-001", "kind": "ci-cd", "pipeline": "CI-A-001", "statistics": {"runs": 1, "failed_runs": 0}}
    jobs = ci_cd_jobs([alone, pipeline, pipeline | {"ci_cd": {}}])
    page = "s/20260102-100000-PL-A"
    assert len(jobs) == 2 and [step["step"] for step in jobs[0]["last_run"]] == ["build.CI-A-001.build", "deploy.CD-A-001.flash"]
    inside, own = ci_cd_rows(jobs, {})
    assert f"| MOCK | [CI-A-001]({page}.md) | [CD-A-001]({page}.md) | [PL-A]({page}.md) | mock | **failed**<br/>1 / 2 |" in inside and "[2 Logs]" in inside
    assert "| - | [CI-A-001](s/20260101-100000-CI-A-001.md) | - | - | - | **passed**<br/>1 / 1 |" in own
    state = ci_cd_state(jobs, {})
    assert f"**[CI-A-001]({page}.md)** | - | **passed**<br/>3 / 3 passed |" in state and f"**[CD-A-001]({page}.md)** | mock | **failed**<br/>1 / 2 passed |" in state


def test_continuous_tests_count_all_runs(tmp_path, monkeypatch):
    """The newest result of each test and mode, and the runs of all jobs. A test that was only skipped is left out."""
    monkeypatch.chdir(tmp_path)  # without a mkdocs.yml, so without links to GitHub
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import continuous_table, result_rows

    def result(day, passed, failed, skipped=0):
        test = {"mode": "mock", "category": "timing", "passed": passed, "failed": failed, "skipped": skipped}
        return {"run_id": f"2026010{day}-100000-t", "server": "s", "board": "MOCK", "kind": "test", "db_branch": "db_result_00", "tests": {"CT-A-001": test, "CT-A-002": test | {"passed": 0, "failed": 0}}}

    inside = result(1, 5, 0) | {"kind": "pipeline", "pipeline": "all-of-it", "statistics": {"runs": 5, "failed_runs": 5}}
    [row] = result_rows([inside], "test", {})
    assert row.startswith("| [2026-01-01 10:00](s/20260101-100000-t.md) | MOCK | [CT-A-001](s/20260101-100000-t.md#ct-a-001)<br/>[CT-A-002](") and "| [all-of-it](s/20260101-100000-t.md) | mock | **passed**<br/>5 / 5 |" in row and row.endswith("| [db_result_00](all-servers.md#manage-servers) | [JSON](s/20260101-100000-t.json) |")
    [row] = result_rows([inside], "pipeline", {})
    assert row.startswith("| [2026-01-01 10:00](s/20260101-100000-t.md) | MOCK | [all-of-it](s/20260101-100000-t.md) | - | [CT-A-001](") and "| **failed**<br/>0 / 5 |" in row
    assert "| MOCK | **[all-of-it](s/20260101-100000-t.md)** | mock | **failed**<br/>0 / 5 passed | [db_result_00](all-servers.md#manage-servers) |" in continuous_table([inside], "pipeline", {})
    table = continuous_table([result(2, 9, 1), inside], "test", {})
    assert "| 2026-01-02 10:00 | MOCK | **[CT-A-001](s/20260102-100000-t.md#ct-a-001)** | mock | **failed**<br/>14 / 15 passed | [db_result_00](all-servers.md#manage-servers) |" in table
    other = continuous_table([result(2, 9, 1) | {"board": "BD-B"}, inside], "test", {})
    assert "| BD-B | **[CT-A-001](" in other and "| **failed**<br/>9 / 10 passed |" in other and "| **passed**<br/>5 / 5 passed |" in other  # each board has its own statistics
    assert "CT-A-002" not in table
    named = result(3, 1, 0)  # the links to the designs of others are only in the page of the result
    named["tests"]["CT-A-001"]["sources"] = "[Board](https://example.com/b) of | Example"
    assert "| **[CT-A-001](s/20260103-100000-t.md#ct-a-001)** | mock | **passed**<br/>6 / 6 passed |" in continuous_table([named, inside], "test", {})
    [row] = result_rows([named | {"statistics": {"runs": 1, "failed_runs": 0}, "test_id": "CT-A-*"}], "test", {})
    assert row.startswith("| [2026-01-03 10:00](s/20260103-100000-t.md) | MOCK | [CT-A-*](s/20260103-100000-t.md) | - |")


def test_instrument_that_is_a_board_is_in_the_table_of_boards(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import board_tables

    sniffer = ["wifi-sniffer", "Listens to Wi-Fi on ESP32-S3-DevKitC-1", "no board", "303a:4001", "-", "Connected"]
    adapter = ["ft2232", "Adapter on ESP-Prog", "board-a", "0403:6010", "-", "Connected"]
    lines = board_tables([], [["USB-UART", "board-a", "ft2232", "115200 baud", "Connected"]], [sniffer, adapter])
    connections = ["", "| Interface | Through | Settings | State |", "|---|---|---|---|"]
    head = ["", "| Real or virtual | Target Path, Repo Link | HW_ID |", "|---|---|---|", "| Real | - | - |"]
    assert lines == [
        "", "### board-a", *head, *connections, "| **USB-UART** | ft2232 | 115200 baud | Connected |",
        "", "### ESP32-S3-DevKitC-1", *head, *connections, "| **Used as an instrument** | [wifi-sniffer](#setup-equipment) | - | Connected |",
    ]  # fmt: skip
    lines = board_tables([["Board: board-s3", "hw_ids", "HW-PCB-A-001", ""]], [["Used as an instrument", "board-s3", "wifi-sniffer", "-", "Connected"]], [[*sniffer[:2], "board-s3", *sniffer[3:]]])
    assert lines == ["", "### board-s3", *head[:-1], "| Real | - | HW-PCB-A-001 |", *connections, "| **Used as an instrument** | wifi-sniffer | - | Connected |"]  # registered as a board, so it is there only once


def test_a_box_says_how_to_allow_the_outputs(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import equipment_settings

    row = ["Equipment: digilent", "allow_outputs", "off", "Whether tests may drive its pins"]
    text = "\n".join(equipment_settings([row], [["CT-DIGILENT-005", "Sine", "Yes", "Off: it drives pins, and allow_outputs is false"], ["CT-DIGILENT-001", "Look", "Yes", "Yes"]]))
    assert text.index('!!! danger "`allow_outputs = off`') < text.index("| DIGILENT | CT-DIGILENT-005 |") < text.index("| **digilent** | allow_outputs | off |")
    assert "!!!" not in "\n".join(equipment_settings([[*row[:2], "on", row[3]]])) and equipment_settings([]) == []


def test_the_project_folder_of_a_board(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    monkeypatch.chdir(Path(__file__).parents[2])
    from add_results import board_tables, project_folders

    assert project_folders(tmp_path) == {}  # an older server has not published its settings
    (tmp_path / "target_boards.toml").write_text('[target.BD-A]\nci_ids = ["CI-ESP32-001", "CI-ESP32-002"]\n[target.BD-B]\nci_ids = ["CI-HELLO-001"]\n[target.BD-C]\nci_ids = []\n')
    folders = project_folders(tmp_path)
    assert folders == {"BD-A": "**esp32-test-firmware**<br/>`~/workspace/target_projects/esp32-test-firmware`", "BD-B": "**hello**<br/>`~/workspace/target_projects/hello`"}
    linked = project_folders(tmp_path, {"esp32-test-firmware": "https://github.com/owner/esp32-test-firmware", "hello": "No public repository"})
    assert linked["BD-A"] == folders["BD-A"] + "<br/>[owner/esp32-test-firmware](https://github.com/owner/esp32-test-firmware)" and linked["BD-B"] == folders["BD-B"] + "<br/>No public repository"
    lines = board_tables([], [["GDB", "BD-A", "QEMU", "-", "-"]], (), folders)
    assert "### BD-A" in lines and f"| Virtual | {folders['BD-A']} | - |" in lines and "| **GDB** | QEMU | - | - |" in lines


def test_a_board_that_only_measures():
    from main_mcp.config import DeviceEntry, is_board
    from pipeline_runner.server_info import interface_rows

    board = DeviceEntry("", None, None, 115200, None, equipments=["wifi-sniffer"])
    assert is_board(board) and interface_rows("board-s3", board, {"wifi-sniffer": "Connected"}) == [["Used as an instrument", "board-s3", "wifi-sniffer", "-", "Connected"]]
    assert not is_board(DeviceEntry("", None, None, 115200, None, usb_id="303a:4001"))


@pytest.mark.parametrize(
    "data, names",
    [
        ({"test_id": "CT-A-001", "pipeline": "CT-A-001"}, ("CT-A-001", "-")),  # a single test
        ({"test_id": "", "pipeline": "PL-Sim_1-CI-CD-CT-MULTI-Hello-001"}, ("-", "PL-Sim_1-CI-CD-CT-MULTI-Hello-001")),
        ({"kind": "pipeline", "test_id": "", "pipeline": "PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "tests": {"CT-B-001": {}, "CT-A-001": {}}}, ("CT-A-001, CT-B-001", "PL-Sim_1-CI-CD-CT-MULTI-Hello-001")),
        ({"test_id": "CT-A-001", "pipeline": "PL-Sim_1-CI-CD-CT-MULTI-Hello-001"}, ("CT-A-001", "PL-Sim_1-CI-CD-CT-MULTI-Hello-001")),  # a pipeline with a CT_ID
    ],
)
def test_test_id_and_pipeline_have_their_own_columns(data, names, monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import names_of

    assert names_of(data) == names


def test_answer_to_an_issue_links_to_the_page(remote, tmp_path, monkeypatch, site, capsys):
    from datetime import datetime

    configure(tmp_path, monkeypatch, 'server = "server-a"\nsite = "https://owner.github.io/name"', "[]")
    monkeypatch.setattr(db_branch, "wait_for_page", lambda published: not published.problem)
    pipeline, (results, reports) = load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), job(tmp_path)

    def answer():
        links = issues.link_result(pipeline, results, reports, 7)
        now = datetime.now().astimezone()
        return issues.write_comment(pipeline, results, reports, issues.Times(None, now, now, now), links)

    text, name = answer(), results.path.name
    page = f"https://owner.github.io/name/tests/server-a/{name}.html"
    assert text.startswith(f"# Pipeline Result: 1 of 1 runs passed\n\nGo Back to all [Pipeline Results](https://owner.github.io/name/tests/pipeline-results.html) or to the [Execution Results Index](https://owner.github.io/name/tests/index.html)")
    assert f"| Result page | [{name}]({page}) |" in text and "| Server | server-a |" in text
    assert f"/blob/db_result_00/docs/tests/server-a/{name}.md) |" in text and "| **BOARD_ID** | NoBoard |" in text

    monkeypatch.setattr(db_branch, "API", "nothing://site")  # the report is there, but not the page
    text = answer()
    assert "| Result page | not available yet, see the report on GitHub |" in text and page not in text
    monkeypatch.setattr(db_branch, "remote_url", lambda repository: str(tmp_path / "missing"))
    assert "| Result page | not published" in answer()
    assert "git ls-remote failed" in capsys.readouterr().err


def test_answer_and_page_show_ci_and_cd_before_the_tests(remote, tmp_path, monkeypatch):
    from datetime import datetime

    from pipeline_runner.results import ci_cd_results

    def run(boot):
        steps = [StepReport("build", "CI-ESP32-001.build", "passed", seconds=9.5), StepReport("build", "CI-ESP32-001.keep", "passed", seconds=0.5)]
        steps += [StepReport("deploy", "CD-ESP32-001.flash", "passed", seconds=4), StepReport("deploy", "CD-ESP32-001.boot", boot, seconds=1), StepReport("test", "uart", "passed")]
        return replace(reports[0], steps=steps, passed=boot == "passed", builds={"CI-ESP32-001": "6a48ae7", "CD-ESP32-001": "CI-ESP32-001@6a48ae7"})

    pipeline, (results, reports) = load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), job(tmp_path)
    assert not ci_cd_results(reports)  # a pipeline without these IDs has no such table
    reports = [run("failed"), run("passed")]
    now = datetime.now().astimezone()
    text = issues.write_comment(pipeline, results, reports, issues.Times(None, now, now, now), issues.Links())
    page = db_branch.public_page(db_branch.public_data(pipeline, results, reports, "server-a"), [])
    for shown, title in ((text, "## CI/CD Results (All)"), (page, "## CI / CD")):  # the site gives the page its full titles
        assert "| **PASS** | 2 of 2 | 6a48ae7 | 10 |" in shown and "| **FAIL** | 1 of 2 | CI-ESP32-001@6a48ae7 | 5 |" in shown
        parts = ["## Environment", "| **BOARD_ID** |", "## PIPELINE Summary", "| **Result** | **", "| **Total time** |", "### Run Steps", title, "| CI-ESP32-001 |", "| CD-ESP32-001 |"]
        assert (places := [shown.index(part, shown.index("## Environment")) for part in parts]) == sorted(places), shown
        assert "| **Total** |" in shown[shown.index("### Run Steps") : shown.index(title)]
    assert page.startswith("# PL-Sim_1-CI-CD-CT-MULTI-Hello-001 Pipeline Result\n\n## Environment\n")


def test_each_step_links_its_log_and_its_json(remote, tmp_path, monkeypatch):
    results, reports = job(tmp_path, "broken at 10.1.2.3")
    log = results.path / "run-001-test-unit.log"
    log.write_text("output\n")
    saved = {"started": "2026-01-15T10:00:00+09:00", "tests": ["CT-UART-001"]}
    log.with_suffix(".json").write_text(json.dumps(saved))
    reports[0].steps[0].log = str(log)
    reports[0].steps.append(StepReport("check", "never"))
    silent = results.path / "run-001-build-CI-A-001.build.log"
    silent.touch()
    silent.with_suffix(".json").write_text(json.dumps(saved | {"tests": []}))
    reports[0].steps.append(StepReport("build", "CI-A-001.build", "passed", log=str(silent)))
    (results.path / "run-001-test-CT-UART-001.json").write_text(json.dumps({"test_id": "CT-UART-001", "status": "PASS", "seconds": 1, "mode": "mock", "metrics": {}, "statistics": {}, "sub_tests": []}))
    results.finish_run(results.path / "run-001", reports[0])
    folder = f"docs/tests/server-a/{results.path.name}"
    for details in (False, True):
        configure(tmp_path, monkeypatch, f'server = "server-a"\npublish_details = {str(details).lower()}')
        db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)
        page, step = show(remote, f"db_result_00:{folder}.md"), json.loads(show(remote, f"db_result_00:{folder}/run-001-test-unit.json"))
        shown = f"[Log]({results.path.name}/run-001-test-unit.log), " if details else ""
        assert f"| test.unit | failed | 2026-01-15 10:00:00 | 1.5 | volt = 3.3 | {shown}[JSON]({results.path.name}/run-001-test-unit.json) |" in page
        assert re.search(rf"\| \[CT-UART-001\].* \| {re.escape(f'[JSON]({results.path.name}/run-001-test-CT-UART-001.json) |')}", page)  # its own one
        assert "| **PASS** | 1 of 1 |" in (table := page.partition("## CI / CD")[2].partition("\n#")[0]) and "CI-A-001.build" not in table and page.count("CI-A-001.build.json)") == 1  # only in the steps
        assert not details or "printed nothing" in show(remote, f"db_result_00:{folder}/run-001-build-CI-A-001.build.log")
        assert "| check.never | waiting | - | 0 | - | - |" in page
        assert step["step"] == "test.unit" and step["status"] == "failed" and step["started"] == saved["started"]
        assert step.get("failure") == ("broken at <address>" if details else None)


def test_each_test_links_its_own_log_and_json(remote, tmp_path, monkeypatch):
    """Several tests run in one step, but each of them has files of its own: in the table, in its details, and in the lists of the site."""
    results, reports = job(tmp_path, "broken")
    log = results.path / "run-001-test-unit.log"
    log.write_text("output of the step\n")
    log.with_suffix(".json").write_text(json.dumps({"started": "2026-01-15T10:00:00+09:00", "tests": ["CT-UART-001", "CT-UART-002"]}))
    reports[0].steps[0].log = str(log)
    for name in ("CT-UART-001", "CT-UART-002"):
        path = results.path / f"run-001-test-{name}.json"
        path.write_text(json.dumps({"test_id": name, "status": "PASS", "seconds": 1, "mode": "mock", "metrics": {"errors": 0}, "statistics": {}, "sub_tests": [{"name": "at 10.1.2.3", "status": "PASS"}]}))
        path.with_suffix(".log").write_text(f"{name}, mock: PASS at 10.1.2.3\n")
    results.finish_run(results.path / "run-001", reports[0])
    assert "[Log](run-001-test-CT-UART-002.log), [JSON](run-001-test-CT-UART-002.json) |" in (results.path / "report.md").read_text()
    folder, day = "docs/tests/server-a", results.path.name
    for details in (False, True):
        configure(tmp_path, monkeypatch, f'server = "server-a"\npublish_details = {str(details).lower()}')
        published = db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)
        page = show(remote, f"db_result_00:{folder}/{day}.md")
        for name in ("CT-UART-001", "CT-UART-002"):
            shown, saved = f"[Log]({day}/run-001-test-{name}.log), " if details else "", f"[JSON]({day}/run-001-test-{name}.json)"
            assert re.search(rf"\| \[{name}\].* {re.escape(f'| {shown}{saved} |')}", page)
            assert f"| Log, JSON | {shown}{saved} |" in page[page.index(f"### {name}") :]
            data = json.loads(show(remote, f"db_result_00:{folder}/{day}/run-001-test-{name}.json"))
            assert data["test_id"] == name and data["metrics"] == {"errors": 0}
            assert data.get("sub_tests") == ([{"name": "at <address>", "status": "PASS"}] if details else None)
        assert published.tests["CT-UART-001"]["json"] == "run-001-test-CT-UART-001.json"
        if details:
            assert show(remote, f"db_result_00:{folder}/{day}/run-001-test-CT-UART-001.log").strip() == "CT-UART-001, mock: PASS at <address>"
            assert "run-001-test-CT-UART-001.log" not in page.partition("## Run Logs")[2].partition("\n## ")[0]


def test_details_of_older_tests_get_their_files(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import with_files

    page = ["### CT-A-001", "", "| Item | Value |", "|---|---|", "| Result | PASS |", "", "## Captures"]
    step = {"step": "test.a", "tests": ["CT-A-001"], "log": "run-001-test-a.log", "json": "run-001-test-a.json"}
    data = {"run_id": "r", "server": "s", "tests": {"CT-A-001": {}}, "last_run": [step]}
    new = with_files(page, data)
    assert new[5:7] == ["| Log, JSON | [Log](r/run-001-test-a.log), [JSON](r/run-001-test-a.json) |", ""] and with_files(new, data) == new
    assert with_files(page, data | {"last_run": [{"step": "test.a"}]})[5:7] == ["| Log, JSON | [JSON](r.json) |", ""]  # before each step had its files


def test_older_pages_get_the_titles_of_today(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import titles_of_today

    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "run-001-build-CI-A-001.build.log").touch()
    old = ["# PL-Sim_1-CI-CD-CT-MULTI-Hello-001 Test Result", "## Test Summary", "## Tests", "| Step | Result | Seconds | Values |", "|---|---|---|---|", "| build.CI-A-001.build | passed | 1 |  |", "| test.uart | passed | 1 |  |", ""]
    data = {"run_id": "r", "pipeline": "PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "kind": "pipeline", "tests": {"CT-UART-001": {}}}
    new = titles_of_today(old, data, tmp_path / "r.md")
    assert new[:4] == ["# PL-Sim_1-CI-CD-CT-MULTI-Hello-001 Pipeline Result", "## PIPELINE Summary", "## CT", "| Step | Result | Seconds | Values | Log, JSON |"]
    assert new[5].endswith("| [Log](r/run-001-build-CI-A-001.build.log) |") and new[6].endswith("|  | - |")
    assert titles_of_today(list(new), data, tmp_path / "r.md") == new  # a page of today stays as it is


def test_every_result_has_its_date_and_run_time(remote, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import when

    results, reports = job(tmp_path)
    data = db_branch.public_data(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports, "server-a")
    assert data["started"] and data["ended"] and data["total_seconds"] >= 0
    page = db_branch.public_page(data | {"started": "2026-01-15T10:00:42+09:00", "ended": "2026-01-15T10:02:47+09:00", "total_seconds": 125}, [])
    assert "| **Execution date** | 2026-01-15 10:00:42 |" in page and "| **Total time** | 2 min 5 s, from 2026-01-15 10:00:42 to 2026-01-15 10:02:47 |" in page
    old = {"server": "s", "run_id": "20260115-100000-x", "statistics": {"runs": 1}, "last_run": [{"seconds": 1.5}, {"seconds": 2}]}
    assert when(old | {"total_seconds": 125}, "x.md") == "[2026-01-15 10:00](x.md)<br/>2 min 5 s"
    assert when(old) == "[2026-01-15 10:00](s/20260115-100000-x.md)<br/>about 3.5 s" and when(old | {"statistics": {"runs": 2}}) == "[2026-01-15 10:00](s/20260115-100000-x.md)"


def test_older_pipelines_and_boards_get_their_letters(monkeypatch):
    """Board-ESP32 was a board and a pipeline. The place decides, and an address never changes."""
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import ids_of_today

    for old, new in (
        ("# Board-ESP32 Pipeline Result", "# PL-ESP32-CI-CD-CT-MULTI-Debug-001 Pipeline Result"), ("# hello Test Result", "# PL-Sim_1-CI-CD-CT-MULTI-Hello-001 Test Result"),
        ("| PIPELINE_ID | Board-ESP32 |", "| PIPELINE_ID | PL-ESP32-CI-CD-CT-MULTI-Debug-001 |"), ("| **Target Board** | Board-ESP32 |", "| **BOARD_ID** | BD-ESP32 |"),
        ('"pipeline": "Board-ESP32"', '"pipeline": "PL-ESP32-CI-CD-CT-MULTI-Debug-001"'), ('"board": "HIL Board-ESP32"', '"board": "HIL BD-ESP32"'),
        ("sim-1 (virtual), Sim-ESP32", "BD-Sim_1 (virtual), BD-Sim_ESP32"), ("Board-ESP32-S3 and Mock-Tests", "BD-ESP32_S3 and PL-NoBoard-CT-MULTI-Mock-001"),
        ("| HW_ID | HW-AM62A7-002, HW-FIFO-001 |", "| HW_ID | HW-PCB-AM62A7-CUSTOM-001, HW-RTL-FIFO-001 |"), ("BD-ESP32-S3-Own (only its design)", "BD-ESP32_S3_Custom (only its design)"),
        ("| PIPELINE_ID | PL-ESP32-S3 |", "| PIPELINE_ID | PL-ESP32_S3-CI-CD-CT-MULTI-Full-001 |"), ('"board": "HIL BD-ESP32-S3"', '"board": "HIL BD-ESP32_S3"'),
        ("[Log](20260101-100000-PL-hello.log) on BD-Sim-1.", "[Log](20260101-100000-PL-hello.log) on BD-Sim_1."), ("[JSON](20260101-100000-Board-ESP32.json)", "[JSON](20260101-100000-Board-ESP32.json)"), ("| Execution ID | 20260101-100000-hello |", "| Execution ID | 20260101-100000-hello |"),
    ):
        assert ids_of_today(old) == new and ids_of_today(new) == new


def test_a_pipeline_links_to_its_folder(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    monkeypatch.chdir(Path(__file__).parents[2])
    from add_results import pipeline_link, repository

    assert pipeline_link("PL-Sim_1-CI-CD-CT-MULTI-Hello-001") == f"[PL-Sim_1-CI-CD-CT-MULTI-Hello-001]({repository()}/tree/main/mcp/pipeline_runner/PL-Sim_1-CI-CD-CT-MULTI-Hello-001)" and repository()
    assert pipeline_link("only-on-a-server") == "only-on-a-server" and pipeline_link("../hello") == "../hello"


def test_every_id_in_a_table_is_a_link(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2] / "scripts"))
    from add_results import link_ids, link_tables

    def link(line):
        return link_ids(line, "../", "server.md", {"CT-UART-001": "#ct-uart-001"})

    assert link("| CT_ID | CT-UART-001, CT-UART-009 |") == "| CT_ID | [CT-UART-001](#ct-uart-001), CT-UART-009 |"  # only what has a result here
    assert link("| BOARD_ID | BD-ESP32, connected to ft2232 |") == "| BOARD_ID | [BD-ESP32](server.md#bd-esp32), connected to ft2232 |"
    assert link("| CD-A-001 | on the board: CI-A-001@6a48ae7 |") == "| [CD-A-001](../../pipeline/ci-cd-ct.md#continuous-deployment-cd) | on the board: [CI-A-001](../../pipeline/ci-cd-ct.md#continuous-integration-ci)@6a48ae7 |"
    for same in ("| RUN_ID | 20260115-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001 |", "| build.CI-A-001.build | passed |", "| [CT-UART-001](x.md) | `BD-A` |", "| [Log](run-001-build-CI-A-001.keep.log) |", "| CT-UART-* |", "BD-ESP32 is a board"):
        assert link(same) == same  # a longer name, a link, code, a group, or no table
    assert link("| BD-Lab.v2 | BD-ESP32.cfg |") == "| [BD-Lab.v2](server.md#bd-labv2) | BD-ESP32.cfg |"  # a name with a dot, and a file
    page = ["| CI-A-001 |", "````text", "| CI-A-001 |", "```", "| CI-A-001 |", "````", "| BD-A | BD-B |"]
    assert link_tables(page, "../", {"BD-A"}, {}) == ["| [CI-A-001](../../pipeline/ci-cd-ct.md#continuous-integration-ci) |", *page[1:6], "| [BD-A](#bd-a) | BD-B |"]


def test_each_part_leads_to_its_list(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import with_lists

    page = with_lists(["## PIPELINE Summary", "## CI / CD", "## CT", "## CT Details", "### CT-UART-001", "### DV-ERC-001"])
    assert page == ["## PIPELINE Summary", "", "Go Back to all [Pipeline Results](../pipeline-results.md)", "## CI / CD", "", "Go Back to all [CI/CD Results](../ci-cd-results.md)", "## CT", "", "Go Back to all [CT Results](../ct-results.md)", "## CT Details",
                    "### CT-UART-001", "", "Go Back to all [CT Results](../ct-results.md)", "### DV-ERC-001", "", "Go Back to all [Hardware Results](../hardware-results.md)"]  # fmt: skip
    assert with_lists(["## DV Summary"])[2] == "Go Back to all [Hardware Results](../hardware-results.md)"
    links = issues.Links(index="https://a/tests/index.html")
    assert issues._with_ways(["## CT Summary", "x"], links) == ["## CT Summary", "", "Go Back to all [CT Results](https://a/tests/ct-results.html)", "x"]
    assert "[Patch Results](https://a/tests/patch-results.html)" in issues._with_ways(["## Patch Summary"], links)[2]
    assert issues._with_ways(["## CT"], issues.Links()) == ["## CT Results (All)"]  # without a site


def test_older_pages_get_the_order_of_today(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import in_order_of_today

    old = ["# x", "## PIPELINE Summary", "| Execution ID | r |", "## CT", "| table |", "", "### CT-A-001", "| Item |", "", "## Run Steps", "| a | [Log](r/run-001-test-a.log) |", "",
           "## Log", "", "- [run-001-log-uart.log](r/run-001-log-uart.log)", "- [run-001-test-a.log](r/run-001-test-a.log)"]  # fmt: skip
    data = {"run_id": "r", "tests": {"CT-A-001": {}}}
    new = in_order_of_today(old, data)
    assert [line for line in new if line.startswith("#")] == ["# x", "## PIPELINE Summary", "## CT", "## Run Steps", "## Run Logs", "## CT Details", "### CT-A-001"]
    assert "| Report | [JSON](r.json) |" in new and "| uart | run-001 | [Log](r/run-001-log-uart.log) |" in new
    assert sum("run-001-test-a.log" in line for line in new) == 1 and in_order_of_today(list(new), data) == new
    assert in_order_of_today(["# x", "### Other Logs"], data) == ["# x", "### Run Logs"]  # its name until v0.27.1
    steps = ["# x", "### Steps of the Last Run", "", "| Step |"]
    assert in_order_of_today(steps, data) == ["# x", "### Run Steps", "", "| Step |"]
    assert in_order_of_today(steps, data | {"statistics": {"runs": 10}}) == ["# x", "### Run Steps", "", "Of run 10 of 10, the last one.", "", "| Step |"]


def test_parts_say_that_all_results_are_in_them(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import titles_of_parts

    new = ['<a id="ci-cd"></a>', "", "## CI/CD Results (All)", "| t |", '<a id="ct"></a>', "", "## CT Results (All)", "## CT Details"]
    assert titles_of_parts(["## CI / CD", "| t |", "## CT", "## CT Details"]) == new and titles_of_parts(new) == new


def test_files_of_ci_and_cd_are_only_in_the_steps(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import files_only_once

    old = ["## CI / CD", "", "| CI_ID / CD_ID | Time (s) | Log, JSON |", "|---|---:|---|", "| CI-A-001 | 2 | Log: [a](a)<br/>JSON: [a](b) |", "", "## CT", "| CT_ID | Log, JSON |", "| CT-A-001 | [Log](c) |"]
    new = files_only_once(old)
    assert new == ["## CI / CD", "", "| CI_ID / CD_ID | Time (s) |", "|---|---:|", "| CI-A-001 | 2 |", *old[5:]] and files_only_once(new) == new


def test_older_pages_get_one_column_for_log_and_json(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import one_column

    old = ["| Step | Log | JSON |", "|---|---|---|", "| a \\| b | [Log](l) | [JSON](j) |", "| c | - | [JSON](j) |", "| CI-A-001 | [keep](l) | [keep](j) |", "| d | - | - |", "| **Total** | | |", "", "| Log | [Log](l) |", "| JSON | [JSON](j) |"]
    new = one_column(old)
    assert new == ["| Step | Log, JSON |", "|---|---|", "| a \\| b | [Log](l), [JSON](j) |", "| c | [JSON](j) |", "| CI-A-001 | Log: [keep](l)<br/>JSON: [keep](j) |", "| d | - |", "| **Total** | |", "", "| Log, JSON | [Log](l), [JSON](j) |"]
    assert one_column(new) == new


def test_only_the_end_of_a_large_log_is_read(tmp_path):
    log = tmp_path / "a.log"
    log.write_text("".join(f"line {number}\n" for number in range(5000)))
    lines, before = db_branch._lines(log)
    assert len(lines) == db_branch.LOG_LINES + db_branch.MORE_LINES and before == 5000 - len(lines)
    text = db_branch._public_text(lines, before)
    assert text.startswith("... the first 4000 lines are only on the server\nline 4000\n") and text.endswith("line 4999\n")


def test_steps_and_logs_belong_to_the_summary(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import below_summary

    old = ["# x", "", "## CT Summary", "", "| a |", "", "## CT", "| t |", "", "## Run Steps", "| s |", "", "## Captures", "![c](c)", "", "## Compare Results of the Same Test", "| o |"]
    new = "\n".join(below_summary(old))
    assert new == "# x\n\n## CT Summary\n\n| a |\n\n### Run Steps\n| s |\n\n### Compare Results of the Same Test\n| o |\n\n## CT\n| t |\n\n## Captures\n![c](c)\n"
    assert "\n".join(below_summary(new.split("\n"))).rstrip() == new.rstrip()
    assert below_summary(["# x", "## Captures"]) == ["# x", "## Captures"]


def test_explanations_are_below_the_tables(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import tables_first

    texts = ["**Terms:**", "", "- **Edge**: A change.", "", "**Why this test:** Because."]
    head, values, rest = ["### CT-A-001", "", "| Item |", "| a |", ""], ["| Measurement |", "| b |"], ["", "**What the picture shows:** A line.", "", "![x](x.svg)", "", "### CT-A-002", "", "| Item |"]
    new = tables_first([*head, *texts, "", *values, "", "**What the values mean:** b.", *rest])
    assert new == [*head, *values, "", *texts, "", "**What the values mean:** b.", *rest]
    assert tables_first(new) == new
    without = [*head, *texts, "", "### CT-A-002", "", "| Item |"]  # a test without values
    assert tables_first(without) == without


def test_lists_link_the_log_and_the_json(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import job_cells

    steps = [{"log": f"run-001-{name}.log", "json": f"run-001-{name}.json", "tests": tests} for name, tests in (("build", []), ("uart", ["CT-A-001", "CT-A-002"]), ("jtag", ["CT-A-003"]))]
    data = {"server": "s", "run_id": "r", "last_run": steps, "tests": {f"CT-A-00{number}": {} for number in (1, 2, 3)}}
    assert job_cells(data) == "[3 Logs](s/r.md#run-steps)<br/>[JSON](s/r.json)"
    assert job_cells(data, ["CT-A-003"], "../") == "[Log](../s/r/run-001-jtag.log)<br/>[JSON](../s/r/run-001-jtag.json)"
    assert job_cells(data, ["CT-A-001", "CT-A-002"]) == "[Log](s/r/run-001-uart.log)<br/>[JSON](s/r/run-001-uart.json)"  # one step has run both
    assert job_cells(data, data["tests"]) == "[2 Logs](s/r.md#ct)<br/>[JSON](s/r.json)"
    assert job_cells({"server": "s", "run_id": "r"}) == "[JSON](s/r.json)"  # before logs were kept


def test_page_describes_each_test():
    values = {"mode": "mock", "passed": 2, "failed": 1, "skipped": 0, "seconds": 0.5, "values": {"error": [0.01, 0.03, 0.02]}}
    test = values | {"description": "Check A | B", "category": "timing", "fixture_id": "FIXTURE-001", "picture": "A flat line is right.", "sources": "[Board](https://example.com/board)", "why": "It breaks often.", "measured": "`error` is small.", "terms": {"Edge": "A change."}}
    data = {
        "run_id": "20260115-100000-board-test", "server": "server-a", "pipeline": "CT-A-001", "test_id": "CT-A-001", "source": "",
        "fixture_mode": "mock", "board": "MOCK", "target_board": "BD-Sim_1 (virtual)", "equipment": "none", "failed_steps": [], "last_run": [], "tests": {"CT-A-001": test},
        "statistics": {"runs": 3, "failed_runs": 1, "failure_percent": 33.3, "lowest_percent": 6, "highest_percent": 79, "failures_by_step": {}},
    }  # fmt: skip
    page = db_branch.public_page(data, [("CT-A-001: Wave", "x/wave.svg"), ("other", "x/other.svg")])
    assert "| [CT-A-001](#ct-a-001) | Check A \\| B | **FAIL** | 2 of 3 | 0.5 |" in page and "| Description | Check A \\| B |" in page and "| Fixture ID | FIXTURE-001 |" in page
    assert "| Sources | [Board](https://example.com/board) |" in page
    assert "| error | 0.02 | 0.01 | 0.03 |" in page and "Pipeline" not in page
    assert "All samples" not in page
    page = db_branch.public_page(data, [("CT-A-001: Wave", "x/wave.svg"), ("other", "x/other.svg")], recordings=["x/wave.vcd"], site="https://o.github.io/n/tests/a")
    assert "![Wave](x/wave.svg)\n\nAll samples: [open in the browser](https://app.surfer-project.org/?load_url=https%3A%2F%2Fo.github.io%2Fn%2Ftests%2Fa%2Fx%2Fwave.vcd), or [download for GTKWave](x/wave.vcd)\n" in page and page.count("All samples") == 1
    parts = ["| error |", "**Terms:**\n\n- **Edge**: A change.\n", "**Why this test:** It breaks", "**What the values mean:** `error` is", "**What the picture shows:**"]
    assert sorted(parts, key=page.index) == parts
    assert page.index("### CT-A-001") < page.index("**What the picture shows:** A flat line is right.") < page.index("![Wave](x/wave.svg)") < page.index("## Captures") < page.index("![other]")


@pytest.mark.parametrize("details", [False, True])
def test_patches_have_their_own_page(remote, tmp_path, monkeypatch, details):
    from pipeline_runner.bugs import Records

    records = tmp_path / "result"
    text = (tmp_path / "target_boards.toml").read_text()
    (tmp_path / "target_boards.toml").write_text(f'result_dir = "{records}"\n' + text + f"publish_details = {str(details).lower()}\n")
    results, reports = job(tmp_path)
    report = json.loads((results.path / "report.json").read_text())
    report["tests"] = {"CT-UART-001": {"mode": "mock", "passed": 7, "failed": 3, "values": {"jitter": [1, 2, 2]}}}
    (results.path / "report.json").write_text(json.dumps(report))
    bug = Records(records).report_bug("UART loses a byte", results.path.name, [], "It does | not wait at 10.0.0.1.\nReally.", ["src/uart.c:42"], "", 12, "claude")
    Records(records).propose_patch(bug.bug_id, "Wait for the end", "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+secret_line\n", "claude")
    (results.path / "run-001-source-CI-A-001.json").write_text(json.dumps({"commit": "a" * 40, "branch": "work/uart", "not_committed": []}))
    monkeypatch.setattr(db_branch, "public_repository", lambda project: "https://github.com/owner/firmware")
    monkeypatch.setattr(db_branch, "public_branches", lambda project: {"main", "work/uart"})
    monkeypatch.setattr(db_branch, "is_pushed", lambda project, address, commit: True)
    monkeypatch.setattr(db_branch, "merge_of", lambda *arguments: pytest.fail("the patch has no commit yet"))
    monkeypatch.setattr(db_branch, "load_projects", lambda: SimpleNamespace(find=Path, names=["firmware"]))
    patch = tmp_path / "result" / results.folder / "patches" / "PT-UART-001" / "patch.json"
    patch.write_text(json.dumps(json.loads(patch.read_text()) | {"project": "firmware"}))
    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)

    clone = tmp_path / "clone"
    clone.mkdir()
    git("init", "--quiet", folder=clone)
    git("remote", "add", "origin", str(remote), folder=clone)
    (clone / "mkdocs.yml").write_text("repo_url: https://github.com/owner/name\n")
    for name in ("index.md", "ci-cd-results.md", "ct-results.md", "pipeline-results.md", "patch-results.md", "hardware-results.md", "all-servers.md"):
        (tmp_path / name).write_text("<!-- issue-continuous-table -->\n## Issue\n<!-- issue-table -->\n## Local\n<!-- db-list -->\n## State\n<!-- continuous-table -->\n## Recent\n<!-- recent-table -->\n")
    script = Path(__file__).parents[2] / "scripts" / "add_results.py"
    subprocess.run([sys.executable, str(script), "--index", str(tmp_path / "index.md")], cwd=clone, check=True)
    page = (clone / "docs/tests/patch-results.md").read_text()
    table, of_issue, local, state, recent = re.split(r"^## (?:Issue|Local|State|Recent)$", page, flags=re.MULTILINE)
    each = (clone / "docs/tests/server-a/patches/PT-UART-001.md").read_text()
    named = "**[PT-UART-001](server-a/patches/PT-UART-001.md)**"
    assert f"<br/>[#12](https://github.com/owner/name/issues/12) | {named}<br/>**proposed** | [BG-UART-001](server-a/patches/PT-UART-001-bug.log) |" in of_issue
    assert "| [db_result_00](all-servers.md#manage-servers) |" in of_issue and "no results" in local and "no results" in state and "no results" in recent  # all of them are of the issue
    assert "**Patches: 1**, 1 proposed, 0 approved" in table
    assert all(re.search(r'<span class="one-line">\d{4}-\d\d-\d\d \d\d:\d\d</span>', part) for part in (table, of_issue))  # the time as well
    assert "| Date | Repository | Patch Count | Merged | Bugs |" in table and "Log, JSON" not in page
    assert f"| Test logs | [Result](../../server-a/{results.path.name}.md) |\n" in each  # of the job that has failed
    source = "[owner/firmware](https://github.com/owner/firmware)" if details else "Only on the server"
    assert f" | {source} | **0 / 1**<br/>verified | **0 / 0**<br/>merged | **0 / 1**<br/>fixed | 1 | 0 | 0 | {named}<br/>proposed | [db_result_00]" in table and each.startswith("# PT-UART-001 Patch Result\n")
    assert "failed in 3 of 10 runs (jitter = 1 to 2) | Not verified yet |" in each and f"](../../server-a/{results.path.name}.md)" in each and "[Patch Results](../../patch-results.md)" in each
    assert "[#12](https://github.com/owner/name/issues/12)" in each
    folder = clone / "docs/tests/server-a/patches"
    bug_log, fix_log, git_log = ((folder / f"PT-UART-001-{name}.log").read_text() for name in ("bug", "fix", "git"))
    assert ("UART loses a byte" in bug_log) == details == ("Wait for the end" in fix_log) == ("+secret_line" in fix_log) == (folder / "PT-UART-001-analysis.log").is_file()
    data = json.loads((folder / "PT-UART-001.json").read_text())
    place = {"branch": "work/uart" if details else None, "commit": "a" * 40, "not_committed_changes": False, "push": True if details else None, "result": None, "run_id": results.path.name}
    assert data["with_the_bug"] == place and data["repository"] == ("https://github.com/owner/firmware" if details else None)
    assert data["with_the_patch"] == dict.fromkeys(place) | {"not_committed_changes": False, "merge": None, "pull_request": None}
    git_lines = f"Repository:   https://github.com/owner/firmware\nBranch:       work/uart\nCommit:       {'a' * 40}\nPushed:       yes\nLink:         https://github.com/owner/firmware/commit/{'a' * 40}\n"
    assert (git_lines in bug_log) == details and f"Commit:       {'a' * 40}\n" in bug_log and "Commit:       none yet\nResult:       not verified yet\n" in git_log and (git_lines in git_log) == details and f"RUN_ID:       {results.path.name}\n" in git_log and "Commit:" not in fix_log
    assert "    failed in 3 of 10 runs (jitter = 1 to 2)" in bug_log and "    Not verified yet" in fix_log
    if details:
        assert "It does | not wait at <address>.\nReally.\n\nSource:\n    src/uart.c:42\n" in (folder / "PT-UART-001-analysis.log").read_text()
    logs = "server-a/patches/PT-UART-001"
    analysis = f"[Analysis]({logs}-analysis.log)" if details else "Analysis"
    steps = f"[Bug]({logs}-bug.log) → {analysis} → [Fix]({logs}-fix.log) → [Git]({logs}-git.log), [JSON]({logs}.json)"
    assert f"| Patch Information | {steps.replace('(server-a', '(../../server-a')} |" in each
    assert ("+secret_line" in git("log", "--all", "-p", "-m", folder=remote)) == details  # only because the project is public
    commit = f"[`aaaaaaa`](https://github.com/owner/firmware/commit/{'a' * 40})" if details else "`aaaaaaa`"
    branch = "[work/uart](https://github.com/owner/firmware/tree/work/uart) " if details else ""
    table_steps = f'<span class="one-line">{steps}</span>'
    assert re.search(re.escape(f'| {table_steps} | <span class="one-line">Bug: {branch}{commit}</span> | ') + r"[^|]+ \| mock \|", of_issue) and "| Target Branch / Commit | BOARD_ID | Mode |" in of_issue
    assert ("| Patch file | [PT-UART-001.diff](../../server-a/patches/PT-UART-001.diff) |" in each) == details
    assert (clone / "docs/tests/server-a/patches/PT-UART-001.diff").is_file() == details
    assert "\n## How to Apply It\n" in each and "**You approve it in GitHub issue #12**, with the label `patch:approved`" in each and "the server applies it by itself" in each and "or with this command: the first answer counts" in each and "lnxdev-cli patch approve PT-UART-001 " in each
    assert ("\n## Change\n\n~~~~diff\n--- a/x\n" in each) == details
    raw = "\ncurl -LO https://raw.githubusercontent.com/owner/name/db_result_00/docs/tests/server-a/patches/PT-UART-001.diff\n"
    assert (raw in each) == details == ("\ngit clone https://github.com/owner/firmware.git\n" in each)

    monkeypatch.setattr(db_branch, "public_repository", lambda project: "")  # it is private now
    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)
    assert "patches/PT-UART-001.diff" not in "".join(files(remote, "db_result_00"))


def test_patches_and_bugs_of_a_repository_are_counted(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import patch_parts

    patch = {"issue": None, "mode": "mock", "commit": "", "failed_run": "", "verified_run": "", "date": "2026-01-01", "tests": []}
    entries = [("a", "PT-A-001", "BG-A-001", "rejected"), ("a", "PT-A-002", "BG-A-001", "verified"), ("a", "PT-B-001", "BG-B-001", "proposed"), ("b", "PT-A-001", "BG-A-001", "approved")]
    table = patch_parts([(server, patch | {"patch_id": name, "bug_id": bug, "state": state}) for server, name, bug, state in entries], [], {}, {})["continuous-table"]
    from add_results import patch_tables_and_pages

    pages = patch_tables_and_pages([(server, patch | {"patch_id": name, "bug_id": bug, "state": state}) for server, name, bug, state in entries], [], {}, {})[1]
    assert sorted(page for page in pages if page.endswith(".md")) == ["a/patches/PT-A-001.md", "a/patches/PT-A-002.md", "a/patches/PT-B-001.md", "b/patches/PT-A-001.md"]
    each = "".join(text for page, text in pages.items() if page.endswith(".md"))
    assert each.count("**Do not apply it:**") == 1 and each.count("### On the Server") == 3 and each.count("patch approve") == 1  # only the proposed one
    with_issue = [(server, patch | {"patch_id": name, "bug_id": bug, "state": state, "issue": 7 if server == "b" else None}) for server, name, bug, state in entries]
    parts = patch_parts(with_issue, [], {}, {})  # each patch counts only once: with those of the issues, or with the local ones
    assert "**Patches: 3**" in parts["continuous-table"] and "**Patches: 1**, 0 proposed, 1 approved" in parts["issue-continuous-table"]
    assert "| **1 / 3**<br/>verified | **0 / 1**<br/>merged | **1 / 2**<br/>fixed | 1 | 0 | 1 |" in table and "| **0 / 1**<br/>verified | **0 / 0**<br/>merged | **0 / 1**<br/>fixed | 0 | 1 | 0 |" in table


def test_the_log_of_a_bug_has_the_log_of_the_failed_test(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import RESULTS, add_patch_pages

    job = tmp_path / RESULTS / "a" / "20260101-100000-PL-A"
    job.mkdir(parents=True)
    for number, state in enumerate(("PASS", "FAIL", "FAIL"), 1):
        (job / f"run-00{number}-test-CT-A-001.log").write_text(f"CT-A-001, mock: {state} after 1 s\nrun {number}\n")
    (job / "run-001-test-CT-A-002.log").write_text("CT-A-002, mock: FAIL after 1 s\n")
    patch = {"patch_id": "PT-A-001", "failed_run": job.name, "tests": [{"test_id": "CT-A-001"}]}
    for name, run, log in (("PT-A-001", job.name, True), ("PT-A-002", "", False), ("PT-A-003", "../a", False)):
        add_patch_pages({f"a/patches/{name}-bug.log": "Bug\n"}, tmp_path, [("a", patch | {"patch_id": name, "failed_run": run})])
        text = (tmp_path / RESULTS / "a/patches" / f"{name}-bug.log").read_text()
        assert text.startswith("Bug\n") and ("run 2" in text) == log and "run 1" not in text and "run 3" not in text and "CT-A-002" not in text


def test_only_a_public_repository_is_named(tmp_path, monkeypatch):
    from pipeline_runner import bugs

    asked = []

    def urlopen(request, timeout):
        asked.append(request.full_url)
        if "secret" in request.full_url:
            raise OSError("404")
        return nullcontext()

    monkeypatch.setattr(bugs.urllib.request, "urlopen", urlopen)
    git("init", "--quiet", folder=tmp_path)
    assert bugs.public_repository(tmp_path) == ""  # it has no remote
    git("remote", "add", "origin", "x", folder=tmp_path)
    for url, address in {
        "git@github.com:owner/a.b.git": "https://github.com/owner/a.b", "https://github.com/owner/a": "https://github.com/owner/a",
        "git@github.com:owner/secret.git": "", "git@gitlab.example.com:owner/a.git": "", "/srv/git/a": "", "https://token@github.com/owner/a": "",
    }.items():  # fmt: skip
        git("remote", "set-url", "origin", url, folder=tmp_path)
        assert bugs.public_repository(tmp_path) == address
    assert len(asked) == 3


def test_a_branch_has_a_link_only_if_it_exists(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import commit_link

    from pipeline_runner.bugs import public_branches

    address = "https://github.com/owner/firmware"
    assert commit_link("a" * 40, address, "fix/x").endswith(") in fix/x")
    assert commit_link("a" * 40, address, "fix/x", True).endswith(f") in [fix/x]({address}/tree/fix/x)")
    assert " in " not in commit_link("a" * 40, address) and commit_link("", address, "fix/x", True) == "-"
    assert commit_link("a" * 40, address, "fix/x", False, ["a" * 40]) == "`aaaaaaa` (not pushed yet) in fix/x"
    other = tmp_path / "other"
    other.mkdir()
    git("init", "--quiet", "--initial-branch", "work/uart", folder=other)
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "--quiet", "--allow-empty", "-m", "one", folder=other)
    git("init", "--quiet", folder=tmp_path)
    assert public_branches(tmp_path) == set()
    git("remote", "add", "origin", str(other), folder=tmp_path)
    assert public_branches(tmp_path) == {"work/uart"}


def test_the_log_of_git_says_whether_a_patch_is_pushed(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import patch_logs

    patch = {"patch_id": "PT-A-001", "bug_id": "BG-A-001", "state": "approved", "mode": "mock", "tests": [], "failed_run": "", "verified_run": "", "commit": "a" * 40, "repository": "https://github.com/owner/a", "verified_branch": "fix/pt-a-001"}
    assert "Pushed" not in patch_logs(patch, {})["Git"]  # a server until v0.27.1 does not say it
    text = patch_logs(patch | {"not_pushed": ["a" * 40]}, {})["Git"]
    assert "Branch:       fix/pt-a-001\n" in text and "Pushed:       no\n" in text and "Link:" not in text
    assert "Merged:       into main\nPull request: https://github.com/owner/a/pull/4 (merged)\n" in patch_logs(patch | {"merge": "main", "pull_request": {"number": 4, "state": "merged"}}, {})["Git"]
    assert f"Pushed:       yes\nLink:         https://github.com/owner/a/commit/{'a' * 40}\n" in patch_logs(patch | {"not_pushed": []}, {})["Git"]


FIXED = {"state": "verified", "commit": "a" * 40, "merge": "", "not_pushed": [], "repository": "https://github.com/owner/a", "failed_branch": "work", "verified_branch": "fix/a"}


@pytest.mark.parametrize(
    ("facts", "current", "following"),
    [
        ({"state": "proposed", "shown_in": 7}, "proposed", "approve or reject (you, issue #7)"),
        ({"state": "approved", "approved_in": "terminal"}, "proposed -> approved (local)", "apply and test (server)"),
        (FIXED | {"approved_in": "issue", "issue": 7}, "proposed -> approved (issue #7) -> verified -> (merge or pull request)", "merge or pull request (you): https://github.com/owner/a/compare/work...fix/a?expand=1"),
        (FIXED | {"not_pushed": ["a" * 40]}, "proposed -> approved -> verified -> (merge or pull request)", "merge or pull request (you)"),
        (FIXED | {"pull_request": {"number": 4, "state": "open"}}, "proposed -> approved -> verified -> (merge or pull request)", "pull request #4 (you): https://github.com/owner/a/pull/4"),
        (FIXED | {"merge": "main", "approved_in": "auto"}, "proposed -> approved (automatic) -> verified -> merged", "none"),
        ({"state": "verified"}, "proposed -> approved -> verified -> (merge or pull request)", "commit, then merge or pull request (you)"),
        ({"state": "rejected"}, "proposed -> rejected", "none"),
    ],
)  # fmt: skip
def test_the_log_of_a_patch_says_what_comes_next(monkeypatch, facts, current, following):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import patch_json, patch_logs

    patch = {"patch_id": "PT-A-001", "bug_id": "BG-A-001", "date": "", "mode": "mock", "tests": [], "failed_run": "", "verified_run": "", "commit": ""} | facts
    assert f"State:        {facts['state']}\nCurrent Step: {current}\nNext Step:    {following}\n" in patch_logs(patch, {})["Git"]
    text = patch_logs(patch | {"failed_run": "RUN-1", "root_cause": "word " * 30}, {})["Git"]
    assert "Analysis:     word word" in text and f"\n{'':<14}word" in text and text.index("Analysis:") < text.index("RUN_ID:       RUN-1") < text.index("With the patch:")
    data = json.loads(patch_json(patch, {}))
    assert (data["current_step"], data["next_step"]) == (current, following)


def test_ci_and_cd_name_the_patch_that_they_have_tested(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import link_patches

    jobs = [{"run_id": name} for name in ("RUN-1", "RUN-2", "RUN-3", "RUN-4")]
    patch = {"patch_id": "PT-UART-001", "bug_id": "BG-UART-001", "failed_run": "RUN-1", "verified_run": "RUN-2", "jobs": {"RUN-2": "tested", "RUN-3": "merged"}}
    link_patches(jobs, [("s", patch), ("s", patch | {"patch_id": "PT-UART-002", "verified_run": "", "jobs": {}})])
    links = [job.get("patch_links") for job in jobs]
    assert [len(own or []) for own in links] == [1, 1, 1, 0]
    assert links[0][0].startswith("[BG-UART-001](s/") and links[1][0].endswith("PT-UART-001.md) tested") and links[2][0].endswith(" merged")


def test_a_verified_patch_links_its_merge_or_pull_request(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import merge_link

    assert merge_link(FIXED) == ("merge or pull request", "https://github.com/owner/a/compare/work...fix/a?expand=1")
    assert merge_link(FIXED | {"failed_branch": ""})[1] == "https://github.com/owner/a/compare/fix/a?expand=1"
    assert merge_link(FIXED | {"pull_request": {"number": 4, "state": "open"}}) == ("pull request #4", "https://github.com/owner/a/pull/4")
    assert merge_link(FIXED | {"merge": "work", "pull_request": {"number": 4, "state": "merged"}}) == ("pull request #4", "https://github.com/owner/a/pull/4")
    for facts in ({"state": "approved"}, {"merge": "main"}, {"not_pushed": ["a" * 40]}, {"repository": "https://example.com/a/b"}, {"verified_branch": "a b)"}):
        assert merge_link(FIXED | facts) == ("", "")


def test_the_merge_has_its_own_line_in_the_table(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import patch_tables_and_pages

    patch = FIXED | {"patch_id": "PT-A-001", "bug_id": "BG-A-001", "issue": None, "mode": "mock", "failed_run": "", "verified_run": "", "date": "2026-01-01", "tests": []}
    tables, pages = patch_tables_and_pages([("a", patch)], [], {}, {})
    text = "".join(tables.values())
    merge = "→ Merge: [merge or pull request](https://github.com/owner/a/compare/work...fix/a?expand=1), [JSON](a/patches/PT-A-001.json)"
    assert f'[Git](a/patches/PT-A-001-git.log)</span><br/><span class="one-line">{merge}</span> |' in text
    assert f" → [Git](../../a/patches/PT-A-001-git.log) {merge.replace('(a/patches/', '(../../a/patches/')} |" in pages["a/patches/PT-A-001.md"]


@pytest.mark.parametrize(
    ("pulls", "status", "expected"),
    [
        ([], "diverged", {"merge": "", "pull_request": None}), ([], "behind", {"merge": "main", "pull_request": None}),
        ([{"number": 3, "state": "open", "merged_at": None}], "ahead", {"merge": "", "pull_request": {"number": 3, "state": "open"}}),
        ([{"number": 4, "state": "closed", "merged_at": "x", "base": {"ref": "work"}}, {"number": 3, "state": "closed", "merged_at": None}], "ahead", {"merge": "work", "pull_request": {"number": 4, "state": "merged"}}),
        ({"message": "limit"}, "", {}),
    ],
)  # fmt: skip
def test_where_a_commit_was_merged(tmp_path, monkeypatch, pulls, status, expected):
    from io import BytesIO

    from pipeline_runner import bugs

    other = tmp_path / "other"
    other.mkdir()
    git("init", "--quiet", "--initial-branch", "main", folder=other)
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "--quiet", "--allow-empty", "-m", "one", folder=other)
    git("init", "--quiet", folder=tmp_path)
    git("remote", "add", "origin", str(other), folder=tmp_path)
    answers = {"commits/abc1234/pulls": pulls, "compare/main...abc1234": {"status": status}}
    monkeypatch.setattr(bugs.urllib.request, "urlopen", lambda request, timeout: nullcontext(BytesIO(json.dumps(answers[request.full_url.removeprefix("https://api.github.com/repos/owner/a/")]).encode())))
    assert bugs.merge_of(tmp_path, "https://github.com/owner/a", "abc1234") == expected


@pytest.mark.parametrize(("answer", "pushed"), [(None, True), (404, False), (429, True)])
def test_a_commit_that_is_not_on_github(tmp_path, monkeypatch, answer, pushed):
    from pipeline_runner import bugs

    asked = []

    def urlopen(request, timeout):
        asked.append(request.full_url)
        if answer:
            raise bugs.urllib.error.HTTPError(request.full_url, answer, "", None, None)
        return nullcontext()

    monkeypatch.setattr(bugs.urllib.request, "urlopen", urlopen)
    git("init", "--quiet", folder=tmp_path)
    assert bugs.is_pushed(tmp_path, "https://github.com/owner/a", "c" * 40) == pushed
    assert asked == [f"https://github.com/owner/a/commit/{'c' * 40}"]
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "--quiet", "--allow-empty", "-m", "one", folder=tmp_path)
    commit = git("rev-parse", "HEAD", folder=tmp_path).strip()
    git("update-ref", "refs/remotes/origin/main", commit, folder=tmp_path)
    assert bugs.is_pushed(tmp_path, "https://github.com/owner/a", commit) and len(asked) == 1  # Git knows it already


def test_the_commit_of_a_job(tmp_path):
    from pipeline_runner.bugs import source_of_run

    folder = tmp_path / "BD-A" / "20260115-100000-PL-A"
    folder.mkdir(parents=True)
    (folder / "report.json").write_text("{}")
    assert source_of_run(tmp_path, folder.name) == source_of_run(tmp_path, "") == ("", "")
    (folder / "run-001-source-CI-A-001.json").write_text(json.dumps({"commit": "b" * 40, "branch": "main", "not_committed": [{"path": "x"}]}))
    assert source_of_run(tmp_path, folder.name) == ("b" * 40 + "+", "main")


def test_each_server_describes_itself(remote, tmp_path, monkeypatch, capsys):
    from main_mcp import make_config

    board = """
[devices.board-a]
serial = "/dev/serial/by-id/usb-SECRET-if01"
equipments = ["ft2232"]
"""
    (tmp_path / "test_equipments.ftdi.toml").write_text("""
[equipment.ft2232]
description = "FT2232H"
usb_id = "ffff:ffff"
serial_number = "SECRET"
channels = { A = ["jtag"], B = ["uart"] }
""")
    for name in ("Server-JH", "server-b"):
        configure(tmp_path, monkeypatch, f'server = "{name}"' + board)
        monkeypatch.setattr(sys, "argv", ["lnxdev-cli config", "--server"])
        assert make_config.main() == 0 and "Nothing was sent" in capsys.readouterr().out
        assert not branches(remote) or name not in "".join(files(remote, "db_result_00"))
        monkeypatch.setattr(sys, "argv", ["lnxdev-cli config", "--server", "--publish"])
        assert make_config.main() == 0
    for number, name in enumerate(("Server-JH", "server-b")):
        settings = [f"docs/tests/{name}/settings/{file}" for file in ("target_boards.toml", "test_equipments.ftdi.toml")]
        assert files(remote, f"db_result_0{number}") == ["README.md", f"docs/tests/{name}/server.json", *settings]
    assert "SECRET" not in git("log", "--all", "-p", folder=remote)
    text = show(remote, "db_result_00:docs/tests/Server-JH/server.json")
    data = json.loads(text)
    assert "SECRET" not in text and getpass.getuser() not in text.replace("root", "")
    assert ["USB-UART", "board-a", "ft2232", "115200 baud", "Not connected"] in data["interfaces"]
    assert data["equipment"] == [["ft2232", "FT2232H", "board-a", "ffff:ffff", "A: jtag, B: uart", "Not connected"]]
    assert data["pipelines"] == [["PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "none", "Yes", "No"]] and data["version"] == "from the source"
    settings = {(part, setting): value for part, setting, value, _ in data["settings"]}
    assert settings["Results on This Site", "server"] == "Server-JH" and settings["Tests From GitHub Issues", "[issues]"] == "off"
    assert settings["Equipment: ft2232", "allow_outputs"] == "off" and settings["Equipment: ft2232", "channels"] == "A: jtag, B: uart"
    assert settings["Board: board-a", "equipments"] == "ft2232" and "/dev/" not in text and "github.com" not in text
    assert ["Source control", "git"] in [row[:2] for row in data["programs"] if row[3] == "Installed"]


def test_a_server_that_cannot_describe_itself_still_publishes(remote, tmp_path, monkeypatch, capsys):
    def fail(*_):
        raise OSError("no /proc")

    monkeypatch.setattr(db_branch, "describe_server", fail)
    results, reports = job(tmp_path)
    db_branch.publish(load_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001"), results, reports)
    assert "no /proc" in capsys.readouterr().err and "docs/tests/server-a/server.json" not in files(remote, "db_result_00")


def test_what_a_server_can_test(tmp_path, monkeypatch):
    """The same tests on two servers: one has the instrument, the other does not."""
    from main_mcp.config import DeviceEntry
    from pipeline_runner import server_info

    folder = tmp_path / "mcp"
    folder.mkdir()
    (folder / "pytest").symlink_to(Path(__file__).parents[1] / "pytest")
    config = tmp_path / "target_boards.toml"
    config.write_text(f'[folders]\nmcp = "{folder}"\nprograms = "{tmp_path}"\nproject = "{tmp_path}"\nresult = "{tmp_path}"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))
    chip = DeviceEntry("FT2232H", None, None, 0, None, usb_id="0403:6010", channels={"A": ["jtag"], "B": ["uart"]}, file="test_equipments.ft2232.toml")
    board = DeviceEntry("Board", None, None, 0, "BD-A.cfg", equipments=["ft2232"], names=("IF-TA-JTAG-A",))

    def hil(entries, states):
        return {row[0]: row[3] for row in server_info.test_rows(entries, states)}

    without, unplugged = hil({}, {}), hil({"ft2232": chip, "BD-A": board}, {"ft2232": server_info.UNPLUGGED})
    ready = hil({"ft2232": chip, "BD-A": board}, {"ft2232": server_info.CONNECTED})
    assert without["CT-JTAG-001"] .startswith("No: no board has IF-TA-JTAG and test_equipments.ft2232.toml or ")
    assert unplugged["CT-JTAG-001"] == "No: ft2232 is not connected"
    assert ready["CT-JTAG-001"] == "Yes" and ready["CT-DIGILENT-001"] == "No: no board has test_equipments.digilent.toml"
    assert ready["CT-FTDI-012"].startswith("Off: it drives pins") and ready["CT-FTDI-001"] == "Yes"
    assert ready["CT-UART-001"] == "Not implemented yet"


def test_version_comes_from_the_tag(tmp_path, monkeypatch):
    from pipeline_runner import server_info

    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    assert server_info.software_version() == "from the source"
    for text, shown in (("v0.7.0", "v0.7.0"), ("v0.7.0-46-g25c2b85", "v0.7.0 + 46 commits (25c2b85)")):
        (tmp_path / "version").write_text(f"{text}\n")
        assert server_info.software_version() == shown


def test_programs_are_sorted_by_their_kind(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2] / "scripts"))
    from add_results import PROGRAM_KINDS, program_tables

    from pipeline_runner import server_info

    known = [name for _, _, uses in PROGRAM_KINDS for name in uses]
    assert sorted(known) == sorted([*(name for _, name, _ in server_info.PROGRAMS), server_info.WAVEFORMS])
    text = "\n".join(program_tables([
        ["Profile", "perf", "6.8", "Installed"], ["Profile", "strace", "-", "Not installed"],  # from version 0.9.0
        ["Base", "git", "2.4", "Installed"], ["New", "abc", "1.0", "Installed"],
    ]))  # fmt: skip
    assert [line for line in text.splitlines() if line.startswith("===")] == ['=== "Source Control"', '=== "Test Tools"', '=== "Profilers"', '=== "New"']
    assert "    | **perf** | Functions that need the processor | 6.8 |" in text and "| **Not installed** |" in text
    assert "3 of 4 installed. Missing, or without function: strace." in text and "#" not in text  # tabs keep the table of contents short
    assert program_tables([]) == ["", "None."]


def test_the_local_llm_has_one_section(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2] / "scripts"))
    from add_results import server_page

    keys = ("system", "software", "interfaces", "equipment", "tests", "pipelines")
    data = {"server": "Server-JH", "version": "v1.0", "updated": "today"} | {key: [] for key in keys}
    data |= {"programs": [["Local LLM", "ollama", "0.4", "Installed"], ["Base", "git", "2.4", "Installed"]], "settings": [["Local LLM", "model", "a", "The model"]]}
    old, new = server_page(data, [], {}), server_page(data | {"local_llm": [["Model", "a"], ["Uses the GPU", "YES"], ["CUDA in use", "12"]]}, [], {})
    assert old.count("### Local LLM") == 1 and "| **ollama** |" in old  # from a server before version 0.23.0
    assert "| **Model** |" not in new  # it is one of the settings above
    assert new.count("### Local LLM") == 1 and "| **ollama** |" not in new and "| **git** |" in new
    assert new.index("| **model** | a |") < new.index("| **Uses the GPU** | YES |") < new.index("| **CUDA in use** | 12 |") < new.index("## Setup Target Board")


def test_the_system_names_the_graphics_card(monkeypatch):
    from pipeline_runner import server_info

    monkeypatch.setattr(server_info, "gpu_memory_gb", lambda: ("NVIDIA X", 5.99))
    monkeypatch.setattr(server_info, "nvidia_driver", lambda: [["NVIDIA driver", "621.47"], ["CUDA of the driver", "13.5"]])
    assert server_info.read_system()[-3:] == [["GPU", "NVIDIA X, 6 GB"], ["NVIDIA driver", "621.47"], ["CUDA of the driver", "13.5"]]
    monkeypatch.setattr(server_info, "gpu_memory_gb", lambda: None)
    monkeypatch.setattr(server_info, "nvidia_driver", list)
    assert server_info.read_system()[-1] == ["GPU", "none that Linux can see"]


def test_a_server_with_a_new_name_keeps_its_results(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2] / "scripts"))
    from add_results import add_ways_back, known_servers, result_parts, server_table

    keys = ("system", "software", "programs", "interfaces", "equipment", "tests", "pipelines")
    new = {"server": "Server-JH", "former_names": "server-a, ../x", "version": "v1.0", "updated": "today"} | {key: [] for key in keys} | {"system": [["OS", "Ubuntu"]]}
    result = {"server": "server-a", "run_id": "20260101-000000-x", "test_id": "CT-A-001", "pipeline": "CT-A-001", "board": "b", "statistics": {"runs": 1, "failed_runs": 0},
              "tests": {"CT-A-001": {"mode": "mock", "passed": 1, "failed": 0}}}  # fmt: skip
    known = known_servers({"Server-JH": new})
    assert known == {"server-a": "Server-JH", "Server-JH": "Server-JH"}
    assert known_servers({"Server-JH": new, "server-a": {}})["server-a"] == "server-a"  # another server really has this name
    for name in ("server-a", "Server-JH"):
        (tmp_path / "docs/tests" / name).mkdir(parents=True)
    page = tmp_path / "docs/tests/server-a/20260101-000000-x.md"
    page.write_text("# x\n\n| Server | server-a |\n\n**Terms:**\n\n- **Edge**: A change.\n- **Step**: A jump.\n\n**Why this test:** Because.\n\n**What the picture shows:** A line.\n")
    add_ways_back([result], tmp_path, known)
    assert '\n\n??? abstract "Terms: the words on this page"\n    - **Edge**: A change.\n    - **Step**: A jump.\n\n??? question "Test: why it is important"\n    Because.\n\n' in page.read_text()
    assert '\n\n??? info "Picture: what it shows"\n    A line.\n\n' in page.read_text()  # a box, which GitHub would not show
    assert "| Server | [Server-JH](../Server-JH/server.md) |" in page.read_text()
    table = server_table({"Server-JH": new}, [result], tmp_path, known)["server-list"]
    assert "server-a" not in table and "2026-01-01 00:00" in table
    text = (tmp_path / "docs/tests/Server-JH/server.md").read_text()
    assert "Its name was server-a before." in text and "](../server-a/20260101-000000-x.md#ct-a-001)" in text
    text = result_parts([result], "test", known, {"Server-JH": new})["recent-table"]
    assert "](server-a/20260101-000000-x.md)" in text and "| - | [JSON](" in text


def test_test_ids_have_one_tab_for_each_kind(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2] / "scripts"))
    from add_results import TEST_KINDS, shown_group, test_tables

    from sub_mcp.boards.known_tests import read_tests

    tests = [test["test_id"] for test in read_tests(Path(__file__).parents[1] / "pytest")]
    known = {name for _, _, names in TEST_KINDS for name in names}
    assert {shown_group(test) for test in tests} == known  # a new group needs a name on the page
    text = "\n".join(test_tables([[test, "x", "Yes", "No: a"] for test in tests] + [["CT-NEW-001", "y", "Yes", "Yes"]]))
    assert all(text.count(f"| {test} |") == 1 for test in tests)
    assert '=== "Other"' in text and "| Serial connection | CT-UART-001 |" in text and "| **Other** | - | 1 | 1 | **1** |" in text and "#" not in text
    assert test_tables([]) == ["", "None."]


def test_perf_of_ubuntu_that_refuses_the_kernel(monkeypatch):
    from pipeline_runner import server_info

    monkeypatch.setattr(server_info, "PROGRAMS", [("Profilers", "perf", "--version")])
    monkeypatch.setattr(server_info, "find_perf", lambda: sys.executable)
    assert server_info.read_programs()[0] == ["Profilers", "perf", sys.version.split()[0], "Installed"]


def test_version_links_to_github(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2] / "scripts"))
    from add_results import version_links

    config = tmp_path / "mkdocs.yml"
    assert version_links("v0.7.0", config) == "v0.7.0"  # no such file
    config.write_text("site_name: x\nrepo_url: https://github.com/a/b\n")
    assert version_links("v0.7.0", config) == "[v0.7.0](https://github.com/a/b/releases/tag/v0.7.0)"
    text = version_links("v0.7.0 + 44 commits (506ebdc)", config)
    assert "[44 commits](https://github.com/a/b/compare/v0.7.0...506ebdc)" in text and "[506ebdc](https://github.com/a/b/commit/506ebdc)" in text
    for other in ("from the source", "v1.0 (x)](https://other.example)"):
        assert version_links(other, config) == other


def test_hardware_results_name_the_version(tmp_path, monkeypatch):
    """The newest result of each test counts for its design. Tests with mock do not belong to one, and calculations without a design have their own row."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import hw_parts

    def result(day, **tests):
        data = {name.replace("_", "-"): {"mode": mode, "passed": not failed, "failed": failed, "hw_ids": hw_ids} for name, (mode, failed, *hw_ids) in tests.items()}
        return {"run_id": f"2026010{day}-100000-t", "server": "s", "board": "none", "pipeline": f"job-{day}", "db_branch": "db_result_00", "tests": data}

    jobs = [
        result(1, DV_ERC_001=("mock", 1, "HW-APP-001"), DV_DRC_001=("mock", 1, "HW-APP-001")),
        result(2, DV_ERC_001=("mock", 0, "HW-APP-001"), DV_SIM_001=("mock", 0)),
        result(3, CT_UART_002=("hil", 0, "HW-APP-002", "HW-PCB-FILTER-001"), CT_UART_001=("mock", 0, "HW-APP-002")),
    ]
    parts = hw_parts(jobs, {}, {"s": {"system": [["OS", "Linux"]], "interfaces": [], "equipment": [], "settings": [["Board: board-a", "hw_ids", "HW-APP-002, HW-PCB-FILTER-001", ""], ["Board: board-a", "target", "real board", ""]]}})
    second, module, alone, first = parts["continuous-table"].splitlines()[2:6]
    assert alone.startswith("| 2026-01-02 10:00 | - | **[No design](s/20260102-100000-t.md)** | - | - | passed<br/>1 / 1 | - | - | **passed**<br/>1 / 1 passed |")
    assert first.startswith("| 2026-01-02 10:00 | Not in a board yet | **[HW-APP-001](s/20260102-100000-t.md)** | passed<br/>1 / 1 | **failed**<br/>0 / 1 | - | - | - | **failed**<br/>1 / 3 passed | [db_result_00](all-servers.md#manage-servers) |")
    assert second.startswith("| 2026-01-03 10:00 | board-a | **[HW-APP-002](s/20260103-100000-t.md)** | - | - | - | - | passed<br/>1 / 1 | **passed**<br/>1 / 1 passed |")
    assert module.startswith("| 2026-01-03 10:00 | board-a | **[HW-PCB-FILTER-001](s/20260103-100000-t.md)** | - | - | - | - | passed<br/>1 / 1 | **passed**<br/>1 / 1 passed |")  # a board has several designs
    assert len(parts["recent-table"].splitlines()) == 7 and "| **failed**<br/>0 / 2 |" in parts["recent-table"]
    assert "| board-a | **[HW-PCB-FILTER-001](s/20260103-100000-t.md)** | [CT-UART-002](s/20260103-100000-t.md#ct-uart-002) | **passed**<br/>1 / 1 |" in parts["recent-table"]
    assert "no results" in hw_parts([], {}, {})["continuous-table"]
    (tmp_path / "mcp" / "pipeline_runner").mkdir(parents=True)
    (tmp_path / "mcp" / "pipeline_runner" / "hw_ids.toml").write_text('[HW-APP-001]\nboard = "BD-APP"\n')  # an EVM: built by somebody else
    parts = hw_parts(jobs, {}, {})
    assert "| [BD-APP](../hardware/overview.md#hw_id-versions-of-a-design) (only its design) | **[HW-APP-001](" in parts["continuous-table"]


def test_ct_results_have_no_checks_of_a_design(monkeypatch):
    """A DV_ID reads only files, so it says nothing about a board. It is in Hardware Results, also when it has ended before its test."""
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import hw_parts, result_parts

    def result(day, test_id, failed, **tests):
        return {"run_id": f"2026010{day}-100000-t", "server": "s", "board": "none", "pipeline": f"PL-{day}", "db_branch": "db_result_00", "kind": "test" if test_id else "pipeline", "test_id": test_id,
                "statistics": {"runs": 1, "failed_runs": failed}, "tests": {name.replace("_", "-"): {"mode": "mock", "passed": not bad, "failed": bad} for name, bad in tests.items()}}  # fmt: skip

    jobs = [
        result(1, "DV-SIM-001", 0, DV_SIM_001=0), result(2, "DV-SIM-002", 1), result(3, None, 1, DV_SIM_003=1),
        result(4, None, 1, DV_SIM_004=1, CT_UART_001=0), result(5, "CT-UART-002,DV-SIM-005", 1, DV_SIM_005=1, CT_UART_002=0), result(6, "CT-UART-003", 1),
    ]  # fmt: skip
    ct, hw = result_parts(jobs, "test", {}, {}), hw_parts(jobs, {}, {})
    assert "DV-" not in "".join(ct.values()) and [day for day in range(1, 7) if f"2026010{day}-100000-t" in ct["recent-table"]] == [4, 5, 6]
    assert ct["recent-table"].count("| **passed**<br/>1 / 1 |") == 2 and "| **failed**<br/>0 / 1 |" in ct["recent-table"]  # only the DV_ID had failed
    assert [number for number in range(1, 6) if f"[DV-SIM-00{number}]" in hw["recent-table"]] == [1, 2, 3, 4, 5]
    assert "**failed**<br/>1 / 5 passed" in hw["continuous-table"]


def test_the_link_to_the_viewer_draws_the_signals(tmp_path, monkeypatch):
    """Surfer loads the file of the link, but shows only its start page until a signal is chosen."""
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import show_signals, viewer_commands

    look, voltage = "toggle_side_panel;theme_select light+", "item_set_analog interpolated;item_set_height 12"
    assert viewer_commands(vcd([("Channel 1", [0.0, 1.5]), ("Channel 2", [1.0, 2.0])], 1000)) == f"{look};scope_add_recursive capture;item_focus a;{voltage};item_focus b;{voltage};item_unfocus;zoom_fit"
    assert viewer_commands(vcd([("DIO 0", [0, 1])], 1000, digital=True)) == f"{look};scope_add_recursive capture;zoom_fit"
    logic = "$scope module top $end $var wire 1 ! clk $end $scope module fifo $end $var reg 8 # data $end $upscope $end $upscope $end $scope module b;c $end $upscope $end $enddefinitions $end #0"
    assert viewer_commands(logic) == f"{look};scope_add_recursive top;zoom_fit" and viewer_commands("no recording") == ""

    link = "All samples: [open in the browser](https://app.surfer-project.org/?load_url=https%3A%2F%2Fo.github.io%2Fr%2F{0}.vcd{1}), or [download for GTKWave](r/{0}.vcd)\n"
    (tmp_path / "r").mkdir()
    (tmp_path / "r/wave.vcd").write_text(vcd([("DIO 0", [0, 1])], 1000, digital=True))
    page = tmp_path / "r.md"
    page.write_text(link.format("wave", "") + link.format("missing", ""))
    for _ in range(2):  # a second time changes nothing
        show_signals([page, tmp_path / "r/wave.vcd"])
        assert page.read_text() == link.format("wave", "&startup_commands=toggle_side_panel%3Btheme_select%20light%2B%3Bscope_add_recursive%20capture%3Bzoom_fit") + link.format("missing", "")


def test_the_voltage_link_uses_the_viewer_from_the_tag(tmp_path, monkeypatch):
    """The tagged site opens voltages in its own graph when it has the page."""
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import VOLTAGE_PAGE, show_signals

    monkeypatch.chdir(tmp_path)
    folder = VOLTAGE_PAGE.parent / "server"
    run = folder / "20260101-100000-t"
    run.mkdir(parents=True)
    (run / "voltage.vcd").write_text(vcd([("Channel 1 (V)", [0.0, 1.5])], 1000))
    (run / "digital.vcd").write_text(vcd([("DIO 0", [0, 1])], 1000, digital=True))
    page = run.with_suffix(".md")
    link = f"All samples: [open in the browser](https://app.surfer-project.org/?load_url=https%3A%2F%2Fo.github.io%2F{{0}}.vcd{{1}}), or [download for GTKWave]({run.name}/{{0}}.vcd)\n"
    original = link.format("voltage", "") + link.format("digital", "")
    page.write_text(original)
    show_signals([page])
    digital = link.format("digital", "&startup_commands=toggle_side_panel%3Btheme_select%20light%2B%3Bscope_add_recursive%20capture%3Bzoom_fit")
    assert page.read_text() == link.format("voltage", "&startup_commands=toggle_side_panel%3Btheme_select%20light%2B%3Bscope_add_recursive%20capture%3Bitem_focus%20a%3Bitem_set_analog%20interpolated%3Bitem_set_height%2012%3Bitem_unfocus%3Bzoom_fit") + digital

    VOLTAGE_PAGE.touch()
    expected = f"All samples: [open in the browser](../voltage.html?file=server/{run.name}/voltage.vcd), or [download for GTKWave]({run.name}/voltage.vcd)\n" + digital
    page.write_text(original)
    for _ in range(2):  # a second time changes nothing
        show_signals([page])
        assert page.read_text() == expected


def test_older_results_get_the_name_of_today(tmp_path, monkeypatch):
    """Published results from before the RUN_ID call it job_id."""
    monkeypatch.syspath_prepend(Path(__file__).parents[2] / "scripts")
    from add_results import use_new_names

    data, page = tmp_path / "a.json", tmp_path / "a.md"
    data.write_text('{"job_id": "20260101-100000-t", "failed_job": "x", "verified_job": ""}')
    page.write_text('The job_id in a text stays.\n\n"job_id": "20260101-100000-t"\n')
    use_new_names([data, page, tmp_path / "missing.json"])
    assert json.loads(data.read_text()) == {"run_id": "20260101-100000-t", "failed_run": "x", "verified_run": ""}
    assert page.read_text() == 'The job_id in a text stays.\n\n"run_id": "20260101-100000-t"\n'
