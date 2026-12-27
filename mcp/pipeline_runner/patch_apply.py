"""Bring an approved patch into the project of the target board, as [patches] in server.toml says.

apply = "source" changes the files of the project. apply = "yocto" changes no source: it adds the patch as a file to a layer
and names it in SRC_URI of the recipe, and Yocto applies it when it builds. This repository of the server is never changed.
"""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import PatchesConfig
from pipeline_runner.bugs import Patch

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


def _git(project: Path, *arguments: str, text: str | None = None) -> str:
    try:
        done = subprocess.run(["git", "-C", str(project), *arguments], input=text or "", capture_output=True, encoding="utf-8", errors="replace", timeout=GIT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ToolError(f"git {arguments[0]} did not work: {exc}") from None
    if done.returncode:
        raise ToolError(f"git {arguments[0]} has failed: {(done.stderr or done.stdout).strip()[-1000:]}")
    return done.stdout.strip()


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
    recipe.write_text(text.rstrip("\n") + "\n".join([*lines, ""]), encoding="utf-8", newline="\n")
    return [str(path.relative_to(project)) for path in (file, recipe)]


def bring_in(project: Path, patch: Patch, config: PatchesConfig, recipe: str = "") -> Applied:
    """Apply it completely or not at all. Changes that somebody has not committed are never touched."""
    if patch.state != "approved":
        raise ToolError(f"{patch.patch_id} is {patch.state}. Only an approved patch may be applied.")
    if Path(_git(project, "rev-parse", "--show-toplevel")).resolve() != project.resolve():
        raise ToolError(f"{project} is not a Git repository of its own.")
    yocto = config.apply == "yocto"
    if bool(recipe) != yocto:
        raise ToolError('recipe is needed, and only used, with apply = "yocto" in [patches] of server.toml.')
    if changed := _git(project, "status", "--porcelain", "--", ".", ":(exclude)patches"):
        raise ToolError(f"The project has changes that are not committed. Ask the user first:\n{changed[:1000]}")
    before, branch = _git(project, "branch", "--show-current"), f"fix/{patch.patch_id.lower()}"
    if not config.branch:
        if not before:
            raise ToolError("The project is on no branch.")
        branch = before
    diff = patch.diff.rstrip("\n") + "\n"
    place = _check_recipe(project, recipe, patch) if yocto else None
    if not yocto:
        _git(project, "apply", "--check", "-", text=diff)
    if config.branch:
        _git(project, "switch", "--create", branch)  # fails if there is one with this name
    if place:
        files = _add_to_recipe(project, place, patch)
    else:
        _git(project, "apply", "-", text=diff)
        files = [line.split("\t", 2)[2] for line in _git(project, "apply", "--numstat", "-", text=diff).splitlines()]
    done = Applied(patch.patch_id, str(project), branch, files)
    if config.commit:
        pages = [path for path in (f"patches/{patch.patch_id}.md", f"patches/{patch.patch_id}.diff", "patches/PATCHES.md") if (project / path).exists()]
        try:
            _git(project, "add", "--all", "--", *files, *pages)
            _git(project, "commit", "-m", f"fix: {patch.summary}", "-m", f"Bug: {patch.bug_id}\nPatch: {patch.patch_id}")
            done.commit = _git(project, "rev-parse", "--short", "HEAD")
            if config.push:
                _git(project, "push", "--set-upstream", "origin", branch)
                done.pushed = True
        except ToolError as exc:
            done.warnings.append(str(exc))  # the change itself is there
    steps = [] if done.commit else ["commit it when the user asks for it"]
    steps += ["build it and run the tests of the bug, as often as they ran before", "then update_patch with verified"]
    done.next = ", ".join(steps)
    return done
