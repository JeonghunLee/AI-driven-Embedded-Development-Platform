"""After a verified patch passes again, the server merges it into the branch with its bug."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from pipeline_runner import patch_cli, patch_merge, patch_run
from test_patch_run import Server


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    result = Server(tmp_path)
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(origin)], check=True)
    result.git("remote", "add", "origin", str(origin))
    result.git("push", "-q", "-u", "origin", "main", "work")
    with result.settings.open("a") as settings:
        settings.write("[patches]\npush = true\n")
    name = result.patch()
    result.approve(name)
    assert result.follow(name).passed
    return result


def test_verified_patch_is_merged_and_pushed(server):
    before = server.git("branch", "--show-current")
    main = server.git("rev-parse", "origin/main")

    done = patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert done.passed
    work = subprocess.run(
        ["git", "--git-dir", str(server.project.parent.parent / "origin.git"), "show", "work:src/uart.c"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert work == "new\n"
    merge_message = subprocess.run(
        ["git", "--git-dir", str(server.project.parent.parent / "origin.git"), "log", "-1", "--format=%B", "work"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "Patch: PT-UART-001" in merge_message
    patch = server.records.patch("PT-UART-001")
    assert (patch.merged_into, patch.merged_in) == ("work", "terminal")
    assert server.git("branch", "--show-current") == before
    assert not server.git("branch", "--list", "merge/pt-uart-001")
    assert server.git("rev-parse", "origin/main") == main


def test_failed_merged_source_is_not_pushed(server, monkeypatch):
    name = "PT-UART-001"
    work = server.git("rev-parse", "origin/work")
    report = SimpleNamespace(passed=False)
    job = SimpleNamespace(path=None)
    monkeypatch.setattr(patch_merge, "check", lambda *args: [(None, [report], job)])
    monkeypatch.setattr(patch_merge, "describe_problems", lambda _: "failed")

    done = patch_merge.merge(server.records, name, "user", "terminal", publish=False)

    assert not done.passed
    assert server.git("rev-parse", "origin/work") == work
    assert server.records.patch(name).merged_into == ""


def test_conflict_leaves_origin_and_project_clean(server):
    clone = server.project.parent / "other"
    subprocess.run(["git", "clone", "-q", str(server.project.parent.parent / "origin.git"), str(clone)], check=True)
    subprocess.run(["git", "-C", str(clone), "switch", "-q", "work"], check=True)
    for key in ("user.name", "user.email"):
        subprocess.run(["git", "-C", str(clone), "config", key, "a"], check=True)
    (clone / "src" / "uart.c").write_text("someone else\n")
    subprocess.run(["git", "-C", str(clone), "add", "src/uart.c"], check=True)
    subprocess.run(["git", "-C", str(clone), "commit", "-qm", "other change"], check=True)
    subprocess.run(["git", "-C", str(clone), "push", "-q", "origin", "work"], check=True)
    pushed = subprocess.run(
        ["git", "--git-dir", str(server.project.parent.parent / "origin.git"), "rev-parse", "work"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    with pytest.raises(ToolError, match="does not fit"):
        patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert subprocess.run(
        ["git", "--git-dir", str(server.project.parent.parent / "origin.git"), "rev-parse", "work"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip() == pushed
    assert not server.git("branch", "--list", "merge/pt-uart-001")
    assert not server.git("status", "--porcelain", "--untracked-files=no")
    assert server.records.patch("PT-UART-001").merged_into == ""


def test_push_rejects_a_branch_that_moves_during_test(server, monkeypatch):
    clone = server.project.parent / "other"
    subprocess.run(["git", "clone", "-q", str(server.project.parent.parent / "origin.git"), str(clone)], check=True)
    subprocess.run(["git", "-C", str(clone), "switch", "-q", "work"], check=True)
    for key in ("user.name", "user.email"):
        subprocess.run(["git", "-C", str(clone), "config", key, "a"], check=True)

    def push_during_test(*args):
        (clone / "src" / "uart.c").write_text("concurrent change\n")
        subprocess.run(["git", "-C", str(clone), "add", "src/uart.c"], check=True)
        subprocess.run(["git", "-C", str(clone), "commit", "-qm", "concurrent change"], check=True)
        subprocess.run(["git", "-C", str(clone), "push", "-q", "origin", "work"], check=True)
        return [(None, [SimpleNamespace(passed=True)], SimpleNamespace(path=None))]

    monkeypatch.setattr(patch_merge, "check", push_during_test)

    with pytest.raises(ToolError):
        patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    pushed = subprocess.run(
        ["git", "--git-dir", str(server.project.parent.parent / "origin.git"), "show", "work:src/uart.c"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert pushed == "concurrent change\n"
    assert server.records.patch("PT-UART-001").merged_into == ""


def test_local_commit_missing_from_origin_is_rejected(server):
    server.git("switch", "-q", "work")
    server.git("commit", "-q", "--allow-empty", "-m", "local only")

    with pytest.raises(ToolError, match="Push them first"):
        patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)


def test_patch_merged_by_hand_is_noticed_and_tested_without_push(server, monkeypatch):
    server.git("switch", "-q", "work")
    server.git("merge", "-q", "--no-ff", "-m", "Merge patch", "fix/pt-uart-001")
    monkeypatch.setattr(patch_merge, "check", lambda *args: [(None, [SimpleNamespace(passed=True)], SimpleNamespace(path=Path("RUN-GIT")))])
    monkeypatch.setattr(patch_merge, "_publish", lambda *args: None)

    assert patch_merge.merged_by_hand(server.records) == ["PT-UART-001"]
    done = patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert done.passed and "passed there in RUN-GIT" in done.text
    assert server.records.patch("PT-UART-001").merged_in == "git"
    assert server.git("rev-parse", "origin/work") != server.git("rev-parse", "work")


def test_squash_merge_is_noticed(server):
    server.git("switch", "-q", "work")
    server.git("merge", "-q", "--squash", "fix/pt-uart-001")
    server.git("commit", "-qm", "Squash patch")

    assert patch_merge.merged_by_hand(server.records) == ["PT-UART-001"]


def test_unmerged_patch_is_not_noticed(server):
    assert patch_merge.merged_by_hand(server.records) == []


def test_failed_test_after_hand_merge_keeps_merged_into(server, monkeypatch):
    server.git("switch", "-q", "work")
    server.git("merge", "-q", "--no-ff", "-m", "Merge patch", "fix/pt-uart-001")
    patch_merge.merged_by_hand(server.records)
    monkeypatch.setattr(patch_merge, "check", lambda *args: [(None, [SimpleNamespace(passed=False)], SimpleNamespace(path=Path("RUN-GIT")))])
    monkeypatch.setattr(patch_merge, "describe_problems", lambda _: "failed")

    done = patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert not done.passed and "Nothing was taken back" in done.text
    assert server.records.patch("PT-UART-001").merged_into == "work"


def test_unverified_and_already_merged_patches_are_rejected(server):
    with pytest.raises(ToolError):
        patch_merge.merge(server.records, "PT-UART-002", "user", "terminal", publish=False)
    patch = server.records.patch("PT-UART-001")
    server.records.merged(patch.patch_id, "work", "abc123", "user", "terminal")
    with pytest.raises(ToolError, match="merged into work already"):
        patch_merge.merge(server.records, patch.patch_id, "user", "terminal", publish=False)


def test_uncommitted_project_changes_are_kept(server):
    dirty = server.project / "src" / "uart.c"
    dirty.write_text("uncommitted\n")

    with pytest.raises(ToolError, match="not committed"):
        patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert dirty.read_text() == "uncommitted\n"
    assert server.git("status", "--porcelain", "--untracked-files=no")


def test_it_builds_and_flashes_before_a_single_test(tmp_path, monkeypatch):
    """Without CI and CD, the test would see the old firmware of the board."""
    project = tmp_path / "hello"
    ci = {name: SimpleNamespace(directory=folder) for name, folder in (("CI-A-001", project), ("CI-A-002", project / "sub"), ("CI-B-001", tmp_path / "other"))}
    cd = {"CD-A-001": SimpleNamespace(cd_id="CD-A-001", ci_id="CI-A-001", board="BD-A")}
    monkeypatch.setattr(patch_run, "load_ids", lambda: (ci, cd, {}))
    monkeypatch.setattr(patch_run, "load_id", lambda name: SimpleNamespace(name=name))
    monkeypatch.setattr(patch_run, "load_ci_cd", lambda *names: SimpleNamespace(name="-".join(names)))
    monkeypatch.setattr(patch_run, "load_config", lambda: SimpleNamespace(devices={"BD-C": SimpleNamespace(ci_ids=("CI-A-002",))}))

    def names(device, script="", build=()):
        return [job.name for job in patch_run.builds_of(SimpleNamespace(device=device, script=script, build=build), project)]

    assert names("BD-A") == ["CI-A-001-CD-A-001"]
    assert names(None) == ["CI-A-001", "CI-A-002"]  # without a board, every build of the project
    assert names("BD-C") == ["CI-A-002"]
    assert names("BD-A", "step build --ci CI-A-001\n") == names("BD-A", build=("make",)) == []  # the pipeline does it itself


def test_a_failed_build_ends_the_check(monkeypatch):
    ran, released = [], []
    jobs_of = {name: SimpleNamespace(name=name, device=device) for name, device in (("CI", None), ("CD", "BD-A"), ("CT", "BD-A"))}
    monkeypatch.setattr(patch_run, "_release", lambda config: released.append(config.device))

    def run(config, repeat, *_, keep=False):
        ran.append((config.name, repeat, keep))
        return [SimpleNamespace(passed=config.name != "CD")], SimpleNamespace(path=Path(f"RUN-{config.name}"))

    monkeypatch.setattr(patch_run, "builds_of", lambda *_: [jobs_of["CI"], jobs_of["CD"]])
    monkeypatch.setattr(patch_run, "_test", run)
    jobs = patch_run.check(jobs_of["CT"], Path(), 5, "", 0, print)
    assert ran == [("CI", 1, True), ("CD", 1, True)] and patch_run.run_ids(jobs) == ["RUN-CI", "RUN-CD"]
    monkeypatch.setattr(patch_run, "builds_of", lambda *_: [jobs_of["CI"]])
    patch_run.check(jobs_of["CT"], Path(), 5, "", 0, print)
    assert ran[-2:] == [("CI", 1, True), ("CT", 5, False)] and released == ["BD-A", "BD-A"]
    flashed = [(jobs_of[name], [], SimpleNamespace(path=Path(f"RUN-{name}"))) for name in ("CI", "CD", "CT")]
    assert patch_run.flashed_in(flashed) == "RUN-CD" and patch_run.flashed_in([flashed[0], flashed[2]]) == ""


def test_the_command_asks_a_person(server, monkeypatch, capsys):
    asked = []
    monkeypatch.setattr(patch_cli, "open_records", lambda: server.records)
    monkeypatch.setattr(patch_cli, "start_command", lambda start: start())
    monkeypatch.setattr(patch_cli, "merge", lambda records, name, *_: asked.append(name) or SimpleNamespace(passed=True, text="merged"))

    def run(answers, *names, tty=True):
        lines = iter(answers)
        monkeypatch.setattr(patch_cli.sys, "stdin", SimpleNamespace(isatty=lambda: tty, readline=lambda: next(lines)))
        monkeypatch.setattr(patch_cli.sys, "argv", ["patch", "merge", *names])
        return patch_cli.main()

    assert run(["y\n"], "PT-UART-001", tty=False) == 1 and not asked
    assert run(["n\n"], "PT-UART-001") == 1 and not asked  # named by itself: it is missing
    assert run(["n\n"]) == 0 and not asked
    assert run(["y\n"]) == 0 and asked == ["PT-UART-001"]
    text = capsys.readouterr().out
    assert "1 patch can be merged" in text and "-> work" in text
    server.records.merged("PT-UART-001", "work", "abc", "user", "terminal")
    assert run([]) == 0 and "No patch can be merged" in capsys.readouterr().out
