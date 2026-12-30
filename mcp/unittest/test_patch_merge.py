"""After a verified patch passes again, the server merges it into the branch with its bug."""

import subprocess
from dataclasses import replace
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


@pytest.fixture
def hil_merge(server, monkeypatch):
    patch = server.records.patch("PT-UART-001")
    bug = replace(server.records.bug(patch.bug_id), mode="hil", runs_of={"CT-UART-001": 3})
    config = SimpleNamespace(name="test", kind="test", device="BD-A", board_id="BD-A", board="BD-A")
    full = SimpleNamespace(name="PL-A-CI-CD-CT-MULTI-Full-001", kind="pipeline", device="BD-A", board_id="", board="BD-A", directory=server.project.parent, script="step build --ci CI-A-001 # CI\n")
    pipelines = {full.name: full}
    ci = {"CI-A-001": SimpleNamespace(directory=server.project / "src"), "CI-B-001": SimpleNamespace(directory=server.project.parent / "other")}
    monkeypatch.setattr(server.records, "bug", lambda _: bug)
    monkeypatch.setattr(patch_merge, "test_of", lambda _: config)
    monkeypatch.setattr(patch_merge, "require_everything", lambda _: None)
    monkeypatch.setattr(patch_run, "load_pipelines", lambda: (pipelines, {"PL-B-CI-CD-CT-MULTI-Full-001": "Cannot read settings"}))

    def load(name):
        if name not in pipelines:
            raise ToolError("Cannot read settings")
        return pipelines[name]

    monkeypatch.setattr(patch_run, "load_pipeline", load)
    monkeypatch.setattr(patch_run, "load_ids", lambda: (ci, {}, {}))
    return bug, config, full, pipelines


@pytest.mark.parametrize("bug_passed, full_passed, by_hand", [(True, True, False), (True, False, False), (False, True, False), (True, True, True), (True, False, True)])
def test_the_full_pipeline_checks_the_joined_source(server, monkeypatch, hil_merge, bug_passed, full_passed, by_hand):
    _, config, full, _ = hil_merge
    name = "PT-UART-001"
    origin = server.git("ls-remote", "origin", "refs/heads/work")
    ran, told, required = [], [], []
    if by_hand:
        server.git("switch", "-q", "work")
        server.git("merge", "-q", "--no-ff", "-m", "Merge patch", "fix/pt-uart-001")
        assert patch_merge.merged_by_hand(server.records) == [name]

    def check(chosen, project, repeat, *args):
        assert required == [config, full]
        assert (chosen, project, repeat) == (config, server.project, 3)
        ran.append("RUN-BUG")
        return [(config, [SimpleNamespace(passed=bug_passed)], SimpleNamespace(path=Path("RUN-BUG")))]

    def test(chosen, repeat, *args):
        assert (chosen, repeat) == (full, 1)
        assert ran == ["RUN-BUG"] and full.name in told[-1]
        assert server.git("branch", "--show-current") == "merge/pt-uart-001"
        assert server.git("show", "HEAD:src/uart.c") == "new"
        assert server.git("ls-remote", "origin", "refs/heads/work") == origin
        ran.append("RUN-FULL")
        return [SimpleNamespace(passed=full_passed)], SimpleNamespace(path=Path("RUN-FULL"))

    monkeypatch.setattr(patch_merge, "require_everything", required.append)
    monkeypatch.setattr(patch_merge, "check", check)
    monkeypatch.setattr(patch_merge, "_test", test)
    monkeypatch.setattr(patch_merge, "describe_problems", lambda _: "failed")

    done = patch_merge.merge(server.records, name, "user", "terminal", tell=told.append, publish=False)

    assert ran == (["RUN-BUG", "RUN-FULL"] if bug_passed else ["RUN-BUG"])
    assert done.passed == (bug_passed and full_passed)
    assert done.run_id == ran[-1] and done.run_id in done.text
    patch = server.records.patch(name)
    assert [patch.jobs[run_id] for run_id in ran] == ["merged" if done.passed else "merge failed"] * len(ran)
    assert patch.merged_into == ("work" if done.passed or by_hand else "")
    assert patch_merge.needs_test(patch) == (by_hand and not done.passed)
    if done.passed and not by_hand:
        assert server.git("show", "origin/work:src/uart.c") == "new"
    else:
        assert server.git("ls-remote", "origin", "refs/heads/work") == origin


@pytest.mark.parametrize("skip", ["same pipeline", "no full pipeline", "other project"])
def test_the_merge_can_need_only_the_bug_check(server, monkeypatch, hil_merge, skip):
    _, config, full, pipelines = hil_merge
    if skip == "same pipeline":
        config = full
        monkeypatch.setattr(patch_merge, "test_of", lambda _: config)
    elif skip == "no full pipeline":
        pipelines.clear()
    else:
        full.directory, full.script = server.project, "step build --ci CI-B-001\n"  # without directory, a pipeline has the default project
    monkeypatch.setattr(patch_merge, "check", lambda *args: [(config, [SimpleNamespace(passed=True)], SimpleNamespace(path=Path("RUN-BUG")))])
    monkeypatch.setattr(patch_merge, "_test", lambda *args: pytest.fail("The full pipeline started"))

    done = patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert done.passed and done.run_id == "RUN-BUG"
    assert server.git("show", "origin/work:src/uart.c") == "new"


def test_the_merge_question_names_the_full_pipeline(server, monkeypatch, hil_merge):
    _, _, full, pipelines = hil_merge
    name = "PT-UART-001"
    monkeypatch.setattr(patch_run, "builds_of", lambda *args: [SimpleNamespace(name="CI-A-001-CD-A-001")])
    runs = "runs CI-A-001-CD-A-001, then CT-UART-001 on BD-A 3 times"
    pipelines.clear()
    assert f"{runs}." in patch_merge.describe_merge(server.records, server.records.patch(name))

    full.directory = server.project / "src"
    full.script = ""
    pipelines[full.name] = full
    runs += f", then {full.name} once."
    assert runs in patch_merge.describe_merge(server.records, server.records.patch(name))

    server.git("switch", "-q", "work")
    server.git("merge", "-q", "--no-ff", "-m", "Merge patch", "fix/pt-uart-001")
    assert patch_merge.merged_by_hand(server.records) == [name]
    assert f"The server {runs}" in patch_merge.describe_merge(server.records, server.records.patch(name))


@pytest.mark.parametrize("quote", ["", '"', "'"])
def test_the_full_pipeline_of_this_project_is_found_behind_another_one(server, hil_merge, quote):
    _, config, full, pipelines = hil_merge
    second = SimpleNamespace(**{**vars(full), "name": "PL-A-CI-CD-CT-MULTI-Full-002"})
    full.script = "step build --ci CI-B-001\n"
    second.script = f"step build --ci {quote}CI-A-001{quote} # project's build\n"
    pipelines[second.name] = second

    assert patch_run.full_pipeline(config, server.project) is second


def test_broken_settings_of_the_full_pipeline_stop_the_merge(server, monkeypatch, hil_merge):
    origin = server.git("ls-remote", "origin", "refs/heads/work")
    monkeypatch.setattr(patch_run, "load_pipelines", lambda: ({}, {"PL-A-CI-CD-CT-MULTI-Full-001": "Cannot read settings"}))
    monkeypatch.setattr(patch_run, "load_pipeline", lambda name: (_ for _ in ()).throw(ToolError("Cannot read settings")))
    monkeypatch.setattr(patch_merge, "check", lambda *args: pytest.fail("A test started"))

    with pytest.raises(ToolError, match="Cannot read settings"):
        patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert server.git("ls-remote", "origin", "refs/heads/work") == origin


@pytest.mark.parametrize("target, real", [("esp32", False), ("", True)])
@pytest.mark.parametrize("with_full", [False, True])
def test_the_merge_question_warns_about_real_boards_in_mock_mode(server, monkeypatch, hil_merge, target, real, with_full):
    bug, config, full, pipelines = hil_merge
    monkeypatch.setattr(server.records, "bug", lambda _: replace(bug, mode="mock"))
    monkeypatch.setattr(patch_run, "builds_of", lambda *args: [])
    monkeypatch.setattr(patch_merge, "load_config", lambda: SimpleNamespace(devices={"BD-A": SimpleNamespace(target=target)}))
    if with_full:
        config.device = ""
    else:
        config.kind = "pipeline"
        pipelines.clear()

    text = patch_merge.describe_merge(server.records, server.records.patch("PT-UART-001"))

    assert (f"then {full.name} once" in text) == with_full
    assert ("This changes the real board" in text) == real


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
    job = SimpleNamespace(path=Path("RUN-FAILED"))
    monkeypatch.setattr(patch_merge, "check", lambda *args: [(None, [report], job)])
    monkeypatch.setattr(patch_merge, "describe_problems", lambda _: "failed")

    done = patch_merge.merge(server.records, name, "user", "terminal", publish=False)

    assert not done.passed
    assert server.git("rev-parse", "origin/work") == work
    assert server.records.patch(name).merged_into == ""
    assert server.records.patch(name).jobs["RUN-FAILED"] == "merge failed"

    server.git("switch", "-q", "work")
    server.git("merge", "-q", "--no-ff", "-m", "Merge patch", "fix/pt-uart-001")
    assert patch_merge.merged_by_hand(server.records) == [name]
    assert patch_merge.needs_test(server.records.patch(name))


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
        return [(None, [SimpleNamespace(passed=True)], SimpleNamespace(path=Path("RUN-PUSH-REJECTED")))]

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
    assert server.records.patch("PT-UART-001").jobs["RUN-PUSH-REJECTED"] == "merge tested"


def test_push_is_recorded_when_local_branch_cannot_be_checked_out(server):
    name = "PT-UART-001"
    server.git("switch", "-q", "main")
    local = server.git("rev-parse", "work")
    server.git("worktree", "add", "-q", str(server.project.parent / "other"), "work")

    done = patch_merge.merge(server.records, name, "user", "terminal", publish=False)

    assert done.passed
    assert server.git("rev-parse", "work") == local
    assert server.git("show", "origin/work:src/uart.c") == "new"
    assert server.records.patch(name).merged_into == "work"


def test_moved_trial_is_kept_and_never_pushed(server, monkeypatch):
    name = "PT-UART-001"
    origin = server.git("rev-parse", "origin/work")

    def check(*args):
        server.git("commit", "-q", "--allow-empty", "-m", "User change on the trial")
        return [(None, [SimpleNamespace(passed=True)], SimpleNamespace(path=Path("RUN-MOVED")))]

    monkeypatch.setattr(patch_merge, "check", check)

    with pytest.raises(ToolError, match="moved during the test"):
        patch_merge.merge(server.records, name, "user", "terminal", publish=False)

    assert server.git("rev-parse", "origin/work") == origin
    assert server.git("log", "-1", "--format=%s", "merge/pt-uart-001") == "User change on the trial"
    assert server.records.patch(name).merged_into == ""


def test_remote_only_merge_is_checked_against_the_fetched_branch(server):
    name = "PT-UART-001"
    server.git("push", "-q", "origin", "fix/pt-uart-001:work")
    assert patch_merge.merged_by_hand(server.records) == [name]
    tracking = server.git("rev-parse", "origin/work")
    subprocess.run(
        ["git", "--git-dir", str(server.project.parent.parent / "origin.git"), "update-ref", "refs/heads/work", server.git("rev-parse", "work")],
        check=True,
    )

    with pytest.raises(ToolError, match="no longer in work"):
        patch_merge.merge(server.records, name, "user", "terminal", publish=False)

    assert server.git("rev-parse", "origin/work") != tracking
    assert patch_merge.merged_by_hand(server.records) == []
    assert server.records.patch(name).merged_into == ""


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

    assert done.passed and "passed there in RUN-GIT. GitHub does not have it yet: push work." in done.text
    assert not patch_merge.needs_test(server.records.patch("PT-UART-001"))
    assert server.records.patch("PT-UART-001").merged_in == "git"
    assert server.git("rev-parse", "origin/work") != server.git("rev-parse", "work")


def test_tested_squash_merge_stays_recorded_after_later_edit(server, monkeypatch):
    name = "PT-UART-001"
    server.git("switch", "-q", "work")
    server.git("merge", "-q", "--squash", "fix/pt-uart-001")
    server.git("commit", "-qm", "Squash patch")
    monkeypatch.setattr(patch_merge, "check", lambda *args: [(None, [SimpleNamespace(passed=True)], SimpleNamespace(path=Path("RUN-SQUASH")))])

    assert patch_merge.merged_by_hand(server.records) == [name]
    assert patch_merge.merge(server.records, name, "user", "terminal", publish=False).passed

    (server.project / "src" / "uart.c").write_text("later change\n")
    server.git("add", "src/uart.c")
    server.git("commit", "-qm", "Edit the squashed lines")
    patch = server.records.patch(name)
    assert not patch_merge._has_patch(server.project, "refs/heads/work", patch)
    assert patch_merge.merged_by_hand(server.records) == []
    patch = server.records.patch(name)
    assert patch.merged_into == "work"
    assert not patch_merge.needs_test(patch)


def test_squash_merge_is_noticed(server, monkeypatch):
    server.git("switch", "-q", "work")
    server.git("merge", "-q", "--squash", "fix/pt-uart-001")
    server.git("commit", "-qm", "Squash patch")
    patch = server.records.patch("PT-UART-001")
    patch.commit = "0" * 40
    monkeypatch.setattr(server.records, "patches", lambda: [patch])

    assert patch_merge.merged_by_hand(server.records) == ["PT-UART-001"]


def test_unmerged_patch_is_not_noticed(server):
    assert patch_merge.merged_by_hand(server.records) == []


def test_unreadable_tree_is_not_evidence_of_a_merge(server):
    patch = server.records.patch("PT-UART-001")

    with pytest.raises(ToolError, match="Cannot read the tree"):
        patch_merge._has_patch(server.project, "refs/heads/missing", patch)


def test_failed_test_after_hand_merge_keeps_merged_into(server, monkeypatch):
    server.git("switch", "-q", "work")
    server.git("merge", "-q", "--no-ff", "-m", "Merge patch", "fix/pt-uart-001")
    patch_merge.merged_by_hand(server.records)
    monkeypatch.setattr(patch_merge, "check", lambda *args: [(None, [SimpleNamespace(passed=False)], SimpleNamespace(path=Path("RUN-GIT")))])
    monkeypatch.setattr(patch_merge, "describe_problems", lambda _: "failed")

    done = patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert not done.passed and "Nothing was taken back" in done.text
    assert server.records.patch("PT-UART-001").merged_into == "work"
    assert patch_merge.needs_test(server.records.patch("PT-UART-001"))  # so it can be tested again

    server.git("reset", "-q", "--hard", "HEAD~1")  # the user takes the merge back
    assert patch_merge.merged_by_hand(server.records) == []
    patch = server.records.patch("PT-UART-001")
    assert patch.merged_into == "" and "taken back" in patch.history[-1] and patch_merge.can_merge(server.records, patch)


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


@pytest.mark.parametrize("tip", ["origin/work", "fix/pt-uart-001", "merge"])
def test_interrupted_trial_branch_is_replaced(server, tip):
    name = "PT-UART-001"
    trial = "merge/pt-uart-001"
    before = server.git("branch", "--show-current")
    if tip == "merge":
        server.git("switch", "-q", "-c", trial, "origin/work")
        server.git("merge", "-q", "--no-ff", "-m", "Merge patch", "-m", f"Patch: {name}", "fix/pt-uart-001")
        old_tip = server.git("rev-parse", "HEAD")
    else:
        server.git("branch", trial, tip)

    assert patch_merge.merge(server.records, name, "user", "terminal", publish=False).passed

    assert not server.git("branch", "--list", trial)
    if tip == "merge":
        assert server.git("branch", "--show-current") == ""
        assert server.git("rev-parse", "HEAD") == old_tip
    else:
        assert server.git("branch", "--show-current") == before


def test_existing_trial_branch_with_foreign_commits_is_kept(server):
    trial = "merge/pt-uart-001"
    before = server.git("branch", "--show-current")
    server.git("switch", "-q", "-c", trial, "fix/pt-uart-001")
    server.git("commit", "-q", "--allow-empty", "-m", "User change", "-m", "Patch: PT-UART-001")
    tip = server.git("rev-parse", "HEAD")
    server.git("switch", "-q", before)

    with pytest.raises(ToolError) as error:
        patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert str(error.value) == f"The branch {trial} has commits that are not of this server. Look at them, then delete or rename it."
    assert server.git("rev-parse", trial) == tip
    assert server.git("branch", "--show-current") == before


def test_detached_checkout_is_restored(server):
    server.git("checkout", "-q", "--detach", "main")
    before = server.git("rev-parse", "HEAD")

    assert patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False).passed

    assert server.git("branch", "--show-current") == ""
    assert server.git("rev-parse", "HEAD") == before
    assert not server.git("branch", "--list", "merge/pt-uart-001")


def test_ignored_file_in_the_way_is_kept(server):
    server.git("switch", "-q", "work")
    file = server.project / "local-data"
    file.write_text("tracked on work\n")
    server.git("add", "-f", "local-data")
    server.git("commit", "-qm", "Track local-data on work")
    server.git("push", "-q", "origin", "work")
    server.git("switch", "-q", "main")
    exclude = server.project / ".git" / "info" / "exclude"
    with exclude.open("a") as ignored:
        ignored.write("\n/local-data\n")
    file.write_text("user data\n")

    with pytest.raises(ToolError, match="local-data"):
        patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert file.read_text() == "user data\n"
    assert server.git("branch", "--show-current") == "main"


def test_cleanup_error_still_releases_the_project(server, monkeypatch):
    released = []
    release = patch_merge.locks.release

    def tidy(*args):
        raise OSError("cleanup failed")

    def record_release(name):
        release(name)
        released.append(name)

    monkeypatch.setattr(patch_merge, "_tidy", tidy)
    monkeypatch.setattr(patch_merge.locks, "release", record_release)

    with pytest.raises(OSError, match="cleanup failed"):
        patch_merge.merge(server.records, "PT-UART-001", "user", "terminal", publish=False)

    assert released == [patch_merge.project_name(server.project)]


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
    def merge(records, name, by, place, wait_seconds, tell, publish, *, test_only):
        assert (wait_seconds, tell, test_only) == (patch_cli.WAIT_SECONDS, patch_cli._tell, False)
        asked.append(name)
        return SimpleNamespace(passed=True, text="merged")

    monkeypatch.setattr(patch_cli, "merge", merge)

    def run(answers, *names, tty=True):
        lines = iter(answers)
        monkeypatch.setattr(patch_cli.sys, "stdin", SimpleNamespace(isatty=lambda: tty, readline=lambda: next(lines)))
        monkeypatch.setattr(patch_cli.sys, "argv", ["patch", "merge", *names])
        return patch_cli.main()

    assert run(["y\n"], "PT-UART-001", tty=False) == 1 and not asked
    assert run(["n\n"], "PT-UART-001") == 1 and not asked  # named by itself: it is missing
    assert run(["n\n"]) == 0 and not asked
    assert run(["y\n"]) == 0 and asked == ["PT-UART-001"]
    assert run(["y\n"], "PT-UART-002", "PT-UART-001") == 1
    assert asked == ["PT-UART-001", "PT-UART-001"]
    output = capsys.readouterr()
    assert "1 patch can be merged" in output.out and "-> work" in output.out
    assert "PT-UART-002" in output.err
    server.records.merged("PT-UART-001", "work", "abc", "user", "terminal")
    assert run([]) == 0 and "No patch can be merged" in capsys.readouterr().out


def test_yes_to_test_cannot_merge_after_the_user_takes_it_back(server, monkeypatch, capsys):
    name = "PT-UART-001"
    server.git("switch", "-q", "work")
    before = server.git("rev-parse", "work")
    origin = server.git("rev-parse", "origin/work")
    server.git("merge", "-q", "--no-ff", "-m", "Merge patch", "fix/pt-uart-001")

    def answer():
        assert f"Test {name}? [y/n]" in capsys.readouterr().out
        server.git("reset", "-q", "--hard", before)
        patch_merge.merged_by_hand(server.records)
        return "y\n"

    monkeypatch.setattr(patch_cli, "open_records", lambda: server.records)
    monkeypatch.setattr(patch_cli, "start_command", lambda start: start())
    monkeypatch.setattr(patch_cli.sys, "argv", ["patch", "merge", name])
    monkeypatch.setattr(patch_cli.sys, "stdin", SimpleNamespace(isatty=lambda: True, readline=answer))

    assert patch_cli.main() == 1
    assert f"{name} was not tested: {name} is no longer in work" in capsys.readouterr().out
    assert server.git("rev-parse", "work") == before
    assert server.git("rev-parse", "origin/work") == origin
    assert server.records.patch(name).merged_into == ""
