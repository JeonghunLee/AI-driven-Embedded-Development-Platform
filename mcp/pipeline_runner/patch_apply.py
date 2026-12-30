"""Bring an approved patch into the project of the target board, as [patches] in server.toml says.

apply = "source" changes the files of the project. apply = "yocto" changes no source: it adds the patch as a file to a layer
and names it in SRC_URI of the recipe, and Yocto applies it when it builds. This repository of the server is never changed.
"""

import os
import re
import subprocess
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import PatchesConfig
from pipeline_runner.bugs import Patch
from pipeline_runner.github import git_login

RECIPE = re.compile(r"(?!/|-)[\w.+/%-]+\.(?:bb|bbappend)", re.ASCII)
GIT_SECONDS = 60


@dataclass
class Applied:
    patch_id: str
    project: str
    branch: str
    files: list[str]  # what was changed or added
    commit: str = ""  # "" without commit = true
    pushed: bool = False
    next: str = ""
    warnings: list[str] = field(default_factory=list)


def git(project: Path, *arguments: str, text: str | None = None, environment: dict[str, str] | None = None, raw: bool = False) -> str:
    try:
        done = subprocess.run(
            ["git", "-C", str(project), *arguments],
            input=(text or "").encode() if raw else text or "",
            capture_output=True, encoding=None if raw else "utf-8", errors=None if raw else "replace",
            timeout=GIT_SECONDS, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(environment or {})},
        )
        if done.returncode:
            error = done.stderr or done.stdout
            if raw:
                error = error.decode(errors="replace")
            raise ToolError(f"git {arguments[0]} has failed: {error.strip()[-1000:]}")
        return done.stdout.decode() if raw else done.stdout.strip()
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        raise ToolError(f"git {arguments[0]} did not work: {exc}") from None


def login_of(project: Path) -> dict[str, str] | None:
    """An address of GitHub with https:// uses the token of the project, or that of the server, every other one the SSH key of the project."""
    address = ""
    with suppress(ToolError):  # without a remote, the next command says so itself
        address = git(project, "remote", "get-url", "--push", "origin")
    return git_login(address) if address.startswith("https://github.com/") else None


def push(project: Path, branch: str, into: str = "") -> None:
    """Push a branch, or its commits into another one. Never with force: GitHub refuses it if that branch has moved."""
    try:
        git(project, "push", *([] if into else ["--set-upstream"]), "origin", f"{branch}:refs/heads/{into}" if into else branch, environment=login_of(project))
    except ToolError as exc:
        if any(sign in str(exc) for sign in ("403", "Authentication failed", "could not read Username", "Permission")):
            raise ToolError(f"{exc} The server needs a GitHub token for this repository, with Contents: Read and write, in ~/.config/lnxdev-mcp/github-token-target-<repository>.") from None
        raise


def _check_recipe(project: Path, recipe: str, patch: Patch) -> Path:
    if not RECIPE.fullmatch(recipe) or ".." in Path(recipe).parts:
        raise ToolError('recipe needs the path of a .bb or .bbappend file in the project, such as meta-app/recipes-app/hello/hello_%.bbappend.')
    path = project / recipe
    if not path.is_file() or not path.resolve().is_relative_to(project.resolve()):
        raise ToolError(f"There is no recipe {recipe} in {project}.")
    name = f"{patch.patch_id}.patch"
    if (path.parent / "files" / name).exists() or name in path.read_text(encoding="utf-8"):
        raise ToolError(f"{name} is already in {recipe}.")
    return path


def _add_to_recipe(project: Path, recipe: Path, patch: Patch) -> list[str]:
    """Add the patch file, and name it in the recipe."""
    name, text = f"{patch.patch_id}.patch", recipe.read_text(encoding="utf-8")
    file = recipe.parent / "files" / name
    lines = [""]
    if recipe.suffix == ".bbappend" and "FILESEXTRAPATHS" not in text:  # else Yocto looks only next to the .bb file
        lines.append('FILESEXTRAPATHS:prepend := "${THISDIR}/files:"')
    lines.append(f'SRC_URI += "file://{name}"')
    header = f"{patch.summary}\n\nBug: {patch.bug_id}\nPatch: {patch.patch_id}\nUpstream-Status: Pending\n---\n"  # Yocto checks the status
    file.parent.mkdir(exist_ok=True)
    file.write_text(header + patch.diff.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    try:
        recipe.write_text(text.rstrip("\n") + "\n".join([*lines, ""]), encoding="utf-8", newline="\n")
    except OSError:
        file.unlink()  # otherwise the next try says that it is already in
        raise
    return [str(path.relative_to(project)) for path in (file, recipe)]


def _is_empty(project: Path, branch: str) -> bool:
    """Whether this local branch exists, and all its commits are also in the current one."""
    try:
        git(project, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}")
        git(project, "merge-base", "--is-ancestor", f"refs/heads/{branch}", "HEAD")
    except ToolError:
        return False
    return True


def bring_in(project: Path, patch: Patch, config: PatchesConfig, recipe: str = "") -> Applied:
    """Apply it completely or not at all. Changes that somebody has not committed are never touched."""
    if patch.state != "approved":
        raise ToolError(f"{patch.patch_id} is {patch.state}. Only an approved patch may be applied.")
    if Path(git(project, "rev-parse", "--show-toplevel")).resolve() != project.resolve():
        raise ToolError(f"{project} is not a Git repository of its own.")
    yocto = config.apply == "yocto"
    if bool(recipe) != yocto:
        raise ToolError('recipe is needed, and only used, with apply = "yocto" in [patches] of server.toml.')
    if changed := git(project, "status", "--porcelain", "--", ".", ":(exclude)patches"):
        raise ToolError(f"The project has changes that are not committed. Ask the user first:\n{changed[:1000]}")
    before, branch = git(project, "branch", "--show-current"), f"fix/{patch.patch_id.lower()}"
    if not config.branch:
        if not before:
            raise ToolError("The project is on no branch.")
        branch = before
    diff = patch.diff.rstrip("\n") + "\n"
    place = _check_recipe(project, recipe, patch) if yocto else None
    if not yocto:
        git(project, "apply", "--check", "-", text=diff)
    if config.branch:
        # A branch without a commit of its own is left from a start that was interrupted. Any other one with this name stays, and the switch fails
        left = _is_empty(project, branch)
        git(project, "switch", "--force-create" if left else "--create", branch)
    if place:
        files = _add_to_recipe(project, place, patch)
    else:
        git(project, "apply", "-", text=diff)
        files = [line.split("\t", 2)[2] for line in git(project, "apply", "--numstat", "-", text=diff).splitlines()]
    done = Applied(patch.patch_id, str(project), branch, files)
    if config.commit:
        pages = [path for path in (f"patches/{patch.patch_id}.md", f"patches/{patch.patch_id}.diff", "patches/PATCHES.md") if (project / path).exists()]
        try:
            git(project, "add", "--all", "--", *files, *pages)
            git(project, "commit", "-m", f"fix: {patch.summary}", "-m", f"Bug: {patch.bug_id}\nPatch: {patch.patch_id}", "--", *files, *pages)  # not what somebody else has staged
            done.commit = git(project, "rev-parse", "--short", "HEAD")
            if config.push:
                push(project, branch)
                done.pushed = True
        except ToolError as exc:
            done.warnings.append(str(exc))  # the change itself is there
    steps = [] if done.commit else ["commit it when the user asks for it"]
    steps += ["build it and run the tests of the bug, as often as they ran before", "then update_patch with verified"]
    done.next = ", ".join(steps)
    return done
