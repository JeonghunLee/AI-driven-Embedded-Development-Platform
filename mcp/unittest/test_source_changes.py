"""The Patch MCP: which source is in a build."""

import json
import subprocess
import sys

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from test_ci_cd_ids import commit, server  # noqa: F401

from pipeline_runner import patch_cli
from pipeline_runner.bugs import Patch
from sub_mcp.patch import source_changes as changes_of

DIFF = "--- a/source\n+++ b/source\n@@ -1 +1 @@\n-one\n\\ No newline at end of file\n+two\n\\ No newline at end of file\n"


def patch(name="PT-APP-001", commit="", diff=DIFF):
    return Patch(name, "BG-APP-001", "approved", "Fix", diff, "claude", "2026-01-15", commit=commit)


def objects(project):
    return sorted(path for path in (project / ".git").rglob("*") if path.is_file())


def use(monkeypatch, project, *patches):
    monkeypatch.setattr(changes_of, "_records", lambda: [(project, patch) for patch in patches])


def test_every_kind_of_change_and_nothing_written(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (project / "old").write_text("a\nb\n")
    (project / ".gitignore").write_text("*.o\n")
    name = commit(tmp_path, "one")
    use(monkeypatch, project)
    clean = changes_of.read_changes(project)
    assert (clean.source, clean.not_committed, clean.diff, clean.patches) == (name, [], "", {}) and clean.commit.startswith(name) and clean.branch

    (project / "source").write_text("two")
    (project / "old").unlink()
    (project / "new file.c").write_text("x\ny\nz\n")
    (project / "app.o").write_text("ignored")
    (project / "picture").write_bytes(bytes(range(256)))
    (project / "patches").mkdir()
    (project / "patches" / "PATCHES.md").write_text("no source")
    staged = ["git", "-C", str(project), "ls-files", "--stage"]  # git status itself may write new times into the index
    before, index = objects(project), subprocess.run(staged, capture_output=True, check=True).stdout
    found = changes_of.read_changes(project)
    assert objects(project) == before and subprocess.run(staged, capture_output=True, check=True).stdout == index
    assert {(file.path, file.kind, file.added, file.removed) for file in found.not_committed} == {
        ("source", "modified", 1, 1), ("old", "deleted", 0, 2), ("new file.c", "new", 3, 0), ("picture", "new", None, None)
    }  # fmt: skip
    assert found.source.startswith(f"{name}+") and "+two" in found.diff and "+z" in found.diff and "ignored" not in found.diff
    text = changes_of.as_text(found)
    assert "4 files" in text and "+1 -1" in text and "binary" in text
    assert "source" not in changes_of.in_words(found).replace("Source", "") and "new file" not in changes_of.in_words(found)

    monkeypatch.setattr(changes_of, "MOST_BYTES", 50)
    assert (cut := changes_of.read_changes(project)).diff_cut and len(cut.diff) == 50 and len(cut.not_committed) == 4


def test_states_of_a_patch(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    commit(tmp_path, "one")
    use(monkeypatch, project, patch())
    assert changes_of.read_changes(project).patches == {}  # only approved, not applied
    (project / "source").write_text("two")
    assert changes_of.read_changes(project).patches == {"PT-APP-001": "not committed"}
    second = commit(tmp_path, "two")
    assert changes_of.read_changes(project).patches == {"PT-APP-001": "committed"}
    commit(tmp_path, "three")
    assert changes_of.read_changes(project).patches == {}
    use(monkeypatch, project, patch(commit=second))
    assert changes_of.read_changes(project).patches == {"PT-APP-001": "changed since"}
    use(monkeypatch, tmp_path / "another", patch(commit=second))
    assert changes_of.read_changes(project).patches == {}  # the patches of another project

    recipe = project / "meta/recipes-app/hello/files"
    recipe.mkdir(parents=True)
    (recipe / "PT-APP-002.patch").write_text(DIFF)
    use(monkeypatch, project, patch("PT-APP-002", diff=DIFF.replace("one", "x").replace("two", "y")))
    assert changes_of.read_changes(project).patches == {"PT-APP-002": "not committed"}


def test_without_git(tmp_path):
    found = changes_of.read_changes(tmp_path)
    assert found.source == "" and "not in Git" in changes_of.as_text(found) and "not in Git" in changes_of.in_words(found)


def test_a_build_keeps_its_source(server, tmp_path, monkeypatch, capsys):  # noqa: F811
    project = tmp_path / "project"
    first = changes_of.source_name(project)
    server("CI-APP-001")
    (project / "source").write_text("s3cr")
    [run] = server("CI-APP-001")
    build = run["builds"]["CI-APP-001"]
    assert build.startswith(f"{first}+")
    assert "s3cr" in next((tmp_path / "result").glob(f"*/{run['run_id']}/run-001-source-CI-APP-001.diff")).read_text()
    logs = "".join(path.read_text() for path in (tmp_path / "result").glob(f"*/{run['run_id']}/*.log"))
    assert "1 file not committed" in logs and "s3cr" not in logs

    found = changes_of.source_changes("CI-APP-001")
    assert (found.source, found.run_id, found.diff, [file.path for file in found.not_committed]) == (build, run["run_id"], "", ["source"])
    assert "s3cr" in changes_of.source_changes("CI-APP-001", diff=True).diff
    assert changes_of.source_changes("CI-APP-001", first).not_committed == []
    now = changes_of.source_changes()
    assert now.source == build and now.ci_id == ""

    second = commit(tmp_path, "2nd")
    server("CI-APP-001")
    found = changes_of.source_changes("CI-APP-001", since=build)
    assert found.source == second and [text.partition(" ")[2] for text in found.commits] == ["2nd"] and [file.path for file in found.files] == ["source"]

    monkeypatch.setattr(sys, "argv", ["lnxdev-cli patch", "changes", f"CI-APP-001@{build}", "--diff"])
    assert patch_cli.main() == 0
    text = capsys.readouterr().out
    assert text.startswith(f"CI-APP-001@{build}, built 20") and "modified  source" in text and "+s3cr" in text

    for arguments, reason in ((("CI-APP-001", "0000000"), "no passed build"), (("", "0000000"), "needs the ci_id"), (("CI-APP-001", None, "build-12345678"), "Only two builds"), (("CI-APP-001", None, "0000000"), "not in the repository")):
        with pytest.raises(ToolError, match=reason):
            changes_of.source_changes(*arguments)
    folder = next((tmp_path / "result").glob(f"*/builds/CI-APP-001/{second}"))
    (folder / "source.json").unlink()
    with pytest.raises(ToolError, match="no record"):
        changes_of.source_changes("CI-APP-001")


def test_a_failed_build_is_recorded_too(server, tmp_path):  # noqa: F811
    ids = tmp_path / "pipelines" / "ci_cd_ids.toml"
    ids.write_text(ids.read_text() + '\n[CI-BAD-001]\ndescription = "bad"\nsteps = ["build false"]\nkeep = ["app"]\n')
    [run] = server("CI-BAD-001", 1)
    data = json.loads(next((tmp_path / "result").glob(f"*/{run['run_id']}/run-001-source-CI-BAD-001.json")).read_text())
    assert data["source"] == changes_of.source_name(tmp_path / "project") and "diff" not in data
