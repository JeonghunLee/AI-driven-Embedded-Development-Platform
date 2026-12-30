"""Merge a verified patch into the branch with its bug, after a yes of the user. An AI agent never does it.

    verified -> merge/pt-uart-001: both joined -> CI, CD, and CT of the joined source -> push -> merged

The two are joined and tested on a branch of their own. Only when the test passes, the result is pushed into the real
branch. After a conflict or a failed test, the real branch is as it was, and the patch stays verified.
"""

from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import NO_BOARD, load_patches_config
from main_mcp.job_errors import require_everything
from main_mcp.locks import when_free
from pipeline_runner.bugs import Patch, Records
from pipeline_runner.patch_apply import git, login_of, push
from pipeline_runner.patch_run import AGENT, LOCK_SECONDS, Followed, _has, _publish, check, repeats_of, require_free, run_ids, steps_of, test_of
from sub_mcp.boards.devices import locks, project_name, reserve_project
from sub_mcp.local_llm.work import describe_problems


def target_of(records: Records, patch: Patch) -> str:
    """Return the branch with the bug, into which the patch belongs."""
    if patch.state != "verified":
        raise ToolError(f"{patch.patch_id} is {patch.state}. Only a verified patch can be merged.")
    if patch.merged_into:
        raise ToolError(f"{patch.patch_id} is merged into {patch.merged_into} already.")
    if load_patches_config().apply == "yocto":
        raise ToolError(f'With apply = "yocto", {patch.patch_id} is a file in a recipe: merge its branch yourself.')
    if not patch.commit:
        raise ToolError(f"{patch.patch_id} is not committed, so there is nothing to merge.")
    base = records.source_of(patch)[1]
    if not base or base == f"fix/{patch.patch_id.lower()}":
        raise ToolError(f"The branch with the bug of {patch.patch_id} is not known. Merge fix/{patch.patch_id.lower()} yourself.")
    return base


def can_merge(records: Records, patch: Patch) -> bool:
    with suppress(ToolError):
        return bool(target_of(records, patch))
    return False


def describe_merge(records: Records, patch: Patch) -> str:
    """Return what the server does after a yes, for the question."""
    base, bug = target_of(records, patch), records.bug(patch.bug_id)
    config, repeat = test_of(bug), repeats_of(bug)
    lines = sum(line.startswith(("+", "-")) and not line.startswith(("+++", "---")) for line in patch.diff.splitlines())
    board = f" on {config.board_id}" if config.board_id not in ("", NO_BOARD) else ""
    real = " This changes the real board." if bug.mode == "hil" else ""
    after = "pushes it" if load_patches_config().push else "merges it on this server, without a push"
    return (
        f"{patch.patch_id}: {patch.commit} -> {base}, {lines} changed line{'s' * (lines != 1)}\n"
        f"The server joins both on a branch of their own, and runs {steps_of(config, bug, records.project_of(patch))}{board}{f' {repeat} times' if repeat > 1 else ''}.{real} "
        f"Only if it passes, the server {after} into {base}."
    )


def merge(records: Records, patch_id: str, by: str, place: str, wait_seconds: float = 0, tell: Callable[[str], None] = print, publish: bool = True) -> Followed:
    """Join, test, and push. DeviceBusy means that nothing was done, so it can start again later."""
    patch = records.patch(patch_id)
    base, bug, project, settings = target_of(records, patch), records.bug(patch.bug_id), records.project_of(patch), load_patches_config()
    config = test_of(bug)
    require_everything(config)
    name, trial = project_name(project), f"merge/{patch_id.lower()}"

    def reserve() -> None:
        require_free(project)
        reserve_project(name, AGENT, f"merge {patch_id}", LOCK_SECONDS)

    when_free(reserve, wait_seconds, tell)
    before = ""
    try:
        target_of(records, records.patch(patch_id))  # somebody can have merged it while this one waited for the project
        if changed := git(project, "status", "--porcelain", "--untracked-files=no"):
            raise ToolError(f"The project has changes that are not committed:\n{changed[:1000]}")
        before = git(project, "branch", "--show-current")
        start = _start_of(project, base, settings.push)
        if _is_in(project, patch.commit, start):  # merged by hand, or with a pull request
            records.merged(patch_id, base, "", by, place)
            return Followed(True, f"{patch_id} is in {base} already.")
        commit = _join(project, patch, start, trial)
        tell(f"Joined with {base} on the branch {trial}, commit {commit}")
        jobs = check(config, project, repeats_of(bug), f"test the merge of {patch_id}", wait_seconds, tell)
        records.tested(patch_id, run_ids(jobs), "merged")
        _, reports, job = jobs[-1]
        run_id = job.path.name if job.path else ""
        if failed := [report for report in reports if not report.passed]:
            records.not_merged(patch_id, f"the test {run_id} has failed")
            return Followed(False, f"{patch_id} is not merged, and {base} is as it was. The test {run_id} has failed: {describe_problems(failed)[:1000] or 'a step has failed'}", run_id)
        _finish(project, base, trial, settings.push)
        records.merged(patch_id, base, commit, by, place)
    finally:
        _tidy(project, before, trial)
        locks.release(name)
    if publish:
        _publish(jobs, patch, tell)
    return Followed(True, f"{patch_id} is merged into {base}, commit {commit}{'' if settings.push else ', only on this server: push = false in [patches]'}. Its build and test have passed again in {run_id}.", run_id)


def _start_of(project: Path, base: str, with_push: bool) -> str:
    """Return where the merge begins: the newest state of the branch on GitHub, or the local one without a push."""
    if not with_push:
        if not _has(project, base):
            raise ToolError(f"The branch {base} with the bug does not exist any more.")
        return base
    git(project, "fetch", "--quiet", "--prune", "origin", environment=login_of(project))
    if not _has(project, f"origin/{base}", "remotes"):
        raise ToolError(f"The branch {base} with the bug does not exist on GitHub any more.")
    if _has(project, base) and not _is_in(project, base, f"origin/{base}"):  # they would be pushed with the patch, and nobody has asked for that
        raise ToolError(f"{base} has commits on this server that GitHub does not have. Push them first.")
    return f"origin/{base}"


def _is_in(project: Path, commit: str, branch: str) -> bool:
    """Tell whether a branch has a commit."""
    git(project, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}")
    with suppress(ToolError):
        git(project, "merge-base", "--is-ancestor", commit, branch)
        return True
    return False


def _join(project: Path, patch: Patch, start: str, trial: str) -> str:
    """Join both on the branch trial, and return the commit. A branch that an interrupted start has left is made again."""
    git(project, "switch", "--quiet", "--no-track", "--force-create", trial, start)
    try:
        git(project, "merge", "--no-ff", "-m", f"Merge {patch.patch_id}: {patch.summary}", "-m", f"Bug: {patch.bug_id}\nPatch: {patch.patch_id}", patch.commit)
    except ToolError as exc:
        with suppress(ToolError):  # without a conflict there is nothing to end
            git(project, "merge", "--abort")
        raise ToolError(f"{patch.patch_id} does not fit {start} any more, because the same lines have changed. Nothing was merged. Propose a new patch, or merge it by hand. {exc}") from None
    return git(project, "rev-parse", "--short", "HEAD")


def _finish(project: Path, base: str, trial: str, with_push: bool) -> None:
    """Bring the tested commit into the real branch: first on GitHub, which refuses it if the branch has moved meanwhile."""
    if with_push:
        push(project, trial, base)
    if with_push and not _has(project, base):
        return
    git(project, "switch", "--quiet", base)
    git(project, "merge", "--quiet", "--ff-only", trial)


def _tidy(project: Path, before: str, trial: str) -> None:
    """Go back to the branch of before, and delete the one of the test."""
    with suppress(ToolError):  # a build can have changed a file: then everything stays, so that nobody loses it
        if before and git(project, "branch", "--show-current") != before:
            git(project, "switch", "--quiet", before)
        if _has(project, trial):
            git(project, "branch", "--quiet", "-D", trial)
