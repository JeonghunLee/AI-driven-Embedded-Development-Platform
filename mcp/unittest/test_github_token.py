"""Tests of scripts/setup_github_token.sh, with a git and a curl that know one right token. They never ask GitHub."""

import base64
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts/setup_github_token.sh"
RIGHT = "github_pat_right"
HELPER = "credential.https://github.com.helper"


@pytest.fixture
def run(tmp_path):
    """Run the script with a home of its own, and enter a token."""
    bin_dir, project = tmp_path / "bin", tmp_path / "project"
    bin_dir.mkdir()
    login = base64.b64encode(f"x-access-token:{RIGHT}".encode()).decode()
    real = subprocess.run(["which", "git"], capture_output=True, text=True, check=True).stdout.strip()
    (bin_dir / "git").write_text(f'#!/bin/sh\n[ "$1" = push ] || exec {real} "$@"\n[ "$GIT_CONFIG_VALUE_1" = "Authorization: Basic {login}" ]\n')
    (bin_dir / "curl").write_text(f'#!/bin/sh\n[ "$(cat)" = "Authorization: Bearer {RIGHT}" ] && printf 200 || printf 401\n')
    for program in bin_dir.iterdir():
        program.chmod(0o755)
    environment = {**os.environ, "HOME": str(tmp_path), "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    git = ["git", "-C", str(project), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "first"], check=True)
    subprocess.run([*git, "remote", "add", "origin", "git@github.com:owner/my-board.git"], check=True)

    def start(token, *arguments):
        return subprocess.run(["bash", SCRIPT, *arguments], input=token + "\n", env=environment, capture_output=True, text=True)

    start.project, start.folder = project, tmp_path / ".config/lnxdev-mcp"
    return start


def config(project, name):
    return subprocess.run(["git", "-C", project, "config", "--local", "--get-all", name], capture_output=True, text=True).stdout.splitlines()


def test_target_token(run):
    subprocess.run(["git", "-C", run.project, "config", "credential.helper", "cache"], check=True)
    done = run(RIGHT, "target", str(run.project))
    file = run.folder / "github-token-target-my-board"
    assert done.returncode == 0, done.stderr
    assert file.read_text() == RIGHT + "\n" and file.stat().st_mode & 0o777 == 0o600
    assert RIGHT not in done.stdout + done.stderr + (run.project / ".git/config").read_text()  # only the name of the file
    assert config(run.project, "remote.origin.url") == ["https://github.com/owner/my-board.git"]
    helper = config(run.project, HELPER)[-1]
    answer = subprocess.run(["sh", "-c", helper.removeprefix("!")], env={**os.environ, "HOME": str(run.folder.parents[1])}, capture_output=True, text=True).stdout
    assert answer == f"username=x-access-token\npassword={RIGHT}\n"
    assert run("", "target", str(run.project)).returncode == 0 and file.read_text() == RIGHT + "\n"  # Enter keeps it
    assert len(config(run.project, HELPER)) == 2  # not once more with each run
    assert config(run.project, "credential.helper") == ["cache"]  # that of the user stays


@pytest.mark.parametrize("token", ["github_pat_wrong", "", "$(touch x)"])
def test_wrong_token_changes_nothing(run, token):
    done = run(token, "target", str(run.project))
    assert done.returncode == 1 and "Nothing has changed" in done.stderr
    assert not run.folder.exists() and config(run.project, "remote.origin.url") == ["git@github.com:owner/my-board.git"]


def test_wrong_token_keeps_the_saved_one(run):
    run(RIGHT, "host", "owner/platform")
    assert run("github_pat_wrong", "host", "owner/platform").returncode == 1
    assert [path.name for path in run.folder.iterdir()] == ["github-token-host"] and (run.folder / "github-token-host").read_text() == RIGHT + "\n"


def test_host_repository_from_the_settings(run):
    settings = run.folder.parents[1] / "workspace/mcp/configs/server.toml"
    settings.parent.mkdir(parents=True)
    settings.write_text('[issues]\nrepository = "owner/platform"\n')
    done = run(RIGHT, "host")
    assert done.returncode == 0 and "only owner/platform" in done.stdout


def test_without_an_address(run):
    subprocess.run(["git", "-C", run.project, "remote", "remove", "origin"], check=True)
    assert "is not a clone" in run(RIGHT, "target", str(run.project)).stderr
