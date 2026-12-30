"""apply_patch: brings an approved patch into the project of the target board, as [patches] says."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import server
from main_mcp.config import Projects, load_patches_config
from pipeline_runner import github, patch_apply, patch_run
from pipeline_runner.bugs import Records, _contains
from sub_mcp.boards import devices
from test_bugs import DIFF, job, report

AGENT = SimpleNamespace(session=SimpleNamespace(client_params=None))


class Project:
    def __init__(self, folder: Path) -> None:
        self.folder, self.path, self.settings = folder, folder / "hello", folder / "target_boards.toml"
        (self.path / "src").mkdir(parents=True)
        (self.path / "src" / "uart.c").write_text("old\n")
        recipe = self.path / "meta-app" / "hello"
        recipe.mkdir(parents=True)
        (recipe / "hello_%.bbappend").write_text("# hello\n")
        subprocess.run(["git", "init", "-q", "-b", "main", self.path], check=True)
        self.git("config", "user.name", "a")
        self.git("config", "user.email", "a@example.com")
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        self.records = Records(folder, Projects(None, self.path))
        self.set("")

    def git(self, *arguments: str) -> str:
        return subprocess.run(["git", "-C", self.path, *arguments], check=True, capture_output=True, text=True).stdout.strip()

    def set(self, patches: str) -> None:
        self.settings.write_text(f'lock_dir = "{self.folder}"\nresult_dir = "{self.folder}"\n[folders]\nproject = "{self.path}"\n[patches]\n{patches}\n')

    def patch(self, approve: bool = True) -> str:
        bug = report(self.records, job(self.folder, "first", -5, CT_UART_001=(0, 1)))
        name = self.records.propose_patch(bug.bug_id, "Wait", DIFF, "claude").patch_id
        if approve:
            self.records.update_patch(name, "approved", "", "", "", "user")
        return name

    def source(self) -> str:
        return (self.path / "src" / "uart.c").read_text()


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))
    return Project(tmp_path)


def test_a_new_branch_with_a_commit_is_the_default(project):
    name = project.patch()
    done = server.apply_patch(name, AGENT)
    assert (done.branch, done.commit, done.pushed) == ("fix/pt-uart-001", project.git("rev-parse", "--short", "HEAD"), False)
    assert project.git("log", "--format=%s").splitlines() == ["fix: Wait", "first"] and project.git("branch", "--show-current") == done.branch


def test_a_new_branch_without_a_commit(project):
    project.set("commit = false")
    name = project.patch()
    done = server.apply_patch(name, AGENT)
    assert (done.branch, done.files, done.commit, done.pushed) == ("fix/pt-uart-001", ["src/uart.c"], "", False)
    assert project.source() == "new\n" and project.git("branch", "--show-current") == done.branch
    assert project.git("log", "--format=%s") == "first"
    assert "applied to the source on the branch fix/pt-uart-001" in project.records.patch(name).history[-1]
    assert not server.main_client().status()  # the project is free again


def test_commit_and_push_on_the_present_branch(project):
    subprocess.run(["git", "init", "-q", "--bare", project.folder / "origin.git"], check=True)
    project.git("remote", "add", "origin", str(project.folder / "origin.git"))
    project.git("switch", "-qc", "work")
    project.set("branch = false\ncommit = true\npush = true")
    name = project.patch()
    done = server.apply_patch(name, AGENT)
    assert done.branch == "work" and done.pushed and not done.warnings and project.records.patch(name).commit == done.commit
    assert project.git("log", "-1", "--format=%B").splitlines() == ["fix: Wait", "", "Bug: BG-UART-001", f"Patch: {name}"]
    assert project.git("rev-parse", "origin/work") == project.git("rev-parse", "HEAD")
    kept = project.git("ls-tree", "-r", "--name-only", "HEAD")
    assert f"patches/{name}.diff" in kept and f"patches/{name}.md" in kept and "patches/PATCHES.md" in kept


def test_a_failed_push_is_told(project):
    project.set("commit = true\npush = true")
    done = server.apply_patch(project.patch(), AGENT)
    assert done.commit and not done.pushed and "git push has failed" in done.warnings[0]


def test_a_project_can_have_its_own_token(tmp_path, monkeypatch):
    monkeypatch.setattr(github, "TOKEN_FILE", tmp_path / "github-token-host")
    monkeypatch.delenv(github.TOKEN, raising=False)
    for name, text in (("github-token-host", "of-the-server"), ("github-token-target-hello", "of-hello")):
        (tmp_path / name).write_text(f"{text}\n")
        (tmp_path / name).chmod(0o600)
    assert github.read_token() == github.read_token("https://github.com/owner/other") == "of-the-server"
    assert github.read_token("https://github.com/owner/hello.git") == github.read_token("https://github.com/owner/hello") == "of-hello"
    monkeypatch.setenv(github.TOKEN, "of-the-environment")
    assert (github.read_token(), github.read_token("https://github.com/owner/hello")) == ("of-the-environment", "of-hello")
    (tmp_path / "github-token-target-hello").chmod(0o644)
    with pytest.raises(ToolError, match="chmod 600"):
        github.read_token("https://github.com/owner/hello")


@pytest.mark.parametrize(("address", "login"), [("https://github.com/owner/hello.git", True), ("git@github.com:owner/hello.git", False), ("https://example.com/owner/hello.git", False)])
def test_only_github_gets_the_token(project, monkeypatch, address, login):
    used = []
    project.git("remote", "add", "origin", address)
    monkeypatch.setattr(patch_apply, "git_login", lambda address: {"LOGIN": "secret"})
    real = subprocess.run

    def run(command, **options):
        if "push" not in command:
            return real(command, **options)
        used.append("LOGIN" in options["env"])
        return SimpleNamespace(returncode=128, stdout="", stderr="fatal: The requested URL returned error: 403")

    monkeypatch.setattr(patch_apply.subprocess, "run", run)
    with pytest.raises(ToolError, match="needs a GitHub token for this repository, with Contents") as error:
        patch_apply.push(project.path, "main")
    assert used == [login] and "secret" not in str(error.value)


def test_yocto_gets_only_the_patch(project):
    project.set('apply = "yocto"\ncommit = true')
    name, recipe = project.patch(), "meta-app/hello/hello_%.bbappend"
    for wrong, reason in (("", "recipe is needed"), ("../hello.bb", "recipe needs the path"), ("meta-app/none.bb", "There is no recipe")):
        with pytest.raises(ToolError, match=reason):
            server.apply_patch(name, AGENT, wrong)
    assert project.git("branch", "--show-current") == "main"
    done = server.apply_patch(name, AGENT, recipe)
    assert done.files == [f"meta-app/hello/files/{name}.patch", recipe] and project.source() == "old\n"
    assert (project.path / recipe).read_text() == f'# hello\nFILESEXTRAPATHS:prepend := "${{THISDIR}}/files:"\nSRC_URI += "file://{name}.patch"\n'
    text = (project.path / done.files[0]).read_text()
    assert "Upstream-Status: Pending" in text and text.endswith(DIFF)
    project.git("apply", "--check", done.files[0])  # the header does not disturb it
    patch = project.records.patch(name)
    assert _contains(project.path, done.commit, patch) and not _contains(project.path, "main", patch)


def test_what_is_refused(project):
    name = project.patch(approve=False)
    with pytest.raises(ToolError, match="Only an approved patch"):
        server.apply_patch(name, AGENT)
    project.records.update_patch(name, "approved", "", "", "", "user")
    with pytest.raises(ToolError, match="only used, with"):
        server.apply_patch(name, AGENT, "meta-app/hello/hello_%.bbappend")
    (project.path / "note.txt").write_text("of the user")
    with pytest.raises(ToolError, match="not committed"):
        server.apply_patch(name, AGENT)
    (project.path / "note.txt").unlink()
    (project.path / "src" / "uart.c").write_text("other\n")
    project.git("commit", "-qam", "other")
    with pytest.raises(ToolError, match="git apply has failed"):
        server.apply_patch(name, AGENT)
    assert project.git("branch", "--list") == "* main" and project.source() == "other\n"


def test_not_while_another_agent_or_a_pipeline_works_there(project, monkeypatch):
    name = project.patch()
    for resource, reason in ((f"project/{project.path}", "is reserved by"), (f"pipeline/x in {project.path}", "still running"), (f"project/{project.path}#build", "still running")):
        claim = SimpleNamespace(resource=resource, agent="codex", purpose="work", expires_at="later", command="", hardware=lambda resource=resource: {resource})
        with monkeypatch.context() as patched, pytest.raises(ToolError, match=reason):
            for place in (patch_run, devices):
                patched.setattr(place, "main_client", lambda claim=claim: SimpleNamespace(status=lambda: [claim]))
            server.apply_patch(name, AGENT)
    assert project.source() == "old\n"


@pytest.mark.parametrize("text", ['apply = "git"', "branch = 1", 'commit = "yes"', "commit = false\npush = true", "merge = true", 'approval = "no"', 'approval_issue = "label"', 'approval_local = "yes"'])
def test_wrong_settings(project, text):
    project.set(text)
    with pytest.raises(ToolError, match=r"\[patches\]"):
        load_patches_config()


def test_failed_recipe_write_leaves_no_patch(tmp_path, monkeypatch):
    recipe = tmp_path / "hello.bb"
    recipe.write_text("# hello\n")
    patch = SimpleNamespace(patch_id="PT-UART-001", bug_id="BG-UART-001", summary="Wait", diff="diff")
    write_text = Path.write_text

    def write(path, text, **kwargs):
        if 'SRC_URI += ' in text:
            raise OSError("recipe write failed")
        return write_text(path, text, **kwargs)

    monkeypatch.setattr(Path, "write_text", write)
    with pytest.raises(OSError, match="recipe write failed"):
        patch_apply._add_to_recipe(tmp_path, recipe, patch)
    assert recipe.read_text() == "# hello\n" and not (tmp_path / "files" / "PT-UART-001.patch").exists()


def test_patch_missing_from_bug_record_blocks_another_proposal(project):
    name = project.patch(approve=False)
    patch = project.records.patch(name)
    bug = project.records.bug(patch.bug_id)
    bug.patches.clear()
    project.records._save(bug)
    with pytest.raises(ToolError, match=f"{name} for {bug.bug_id} is not finished"):
        project.records.propose_patch(bug.bug_id, "Wait", patch.diff, "claude")
