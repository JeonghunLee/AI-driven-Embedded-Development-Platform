"""Merge a verified patch into the branch with its bug, after a yes of the user. An AI agent never does it.

    verified -> merge/pt-uart-001: both joined -> CI, CD, and CT of the joined source -> push -> merged

The two are joined and tested on a branch of their own. Only when the test passes, the result is pushed into the real
branch. After a conflict or a failed test, the real branch is as it was, and the patch stays verified.
"""

import subprocess
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import NO_BOARD, load_config, load_patches_config
from main_mcp.job_errors import require_everything
from main_mcp.locks import when_free
from pipeline_runner.bugs import Patch, Records, _contains
from pipeline_runner.patch_apply import git, login_of, push
from pipeline_runner.patch_run import AGENT, LOCK_SECONDS, Followed, _has, _publish, _test, check, full_pipeline, repeats_of, require_free, run_ids, steps_of, test_of
from sub_mcp.boards.devices import locks, project_name, reserve_project
from sub_mcp.local_llm.work import describe_problems


def target_of(records: Records, patch: Patch) -> str:
    """Return the branch with the bug, into which the patch belongs."""
    if patch.state != "verified":
        raise ToolError(f"{patch.patch_id} is {patch.state}. Only a verified patch can be merged.")
    if patch.merged_into and not needs_test(patch):
        raise ToolError(f"{patch.patch_id} is merged into {patch.merged_into} already.")
    if load_patches_config().apply == "yocto":
        raise ToolError(f'With apply = "yocto", {patch.patch_id} is a file in a recipe: merge its branch yourself.')
    if not patch.commit:
        raise ToolError(f"{patch.patch_id} is not committed, so there is nothing to merge.")
    base = records.source_of(patch)[1]
    if not base or base == f"fix/{patch.patch_id.lower()}":
        raise ToolError(f"The branch with the bug of {patch.patch_id} is not known. Merge fix/{patch.patch_id.lower()} yourself.")
    return base


def needs_test(patch: Patch) -> bool:
    """Tell whether the user has merged it with Git, and the joined source has not passed its test yet."""
    return patch.merged_in == "git" and "merged" not in patch.jobs.values()


def can_merge(records: Records, patch: Patch) -> bool:
    if patch.merged_into:
        return False
    with suppress(ToolError):
        return bool(target_of(records, patch))
    return False


def merged_by_hand(records: Records) -> list[str]:
    """Record the patches that the user has merged with Git, for example in VS Code or with a pull request. It asks nobody on the network."""
    found = []
    for patch in records.patches():
        if patch.state != "verified" or not patch.commit or (patch.merged_into and not needs_test(patch)):
            continue
        try:
            base = patch.merged_into or target_of(records, patch)
            there = _found_in(records.project_of(patch), base, patch)
            if patch.merged_into and not there:
                records.taken_back(patch.patch_id)
            elif there and not patch.merged_into:
                records.merged(patch.patch_id, base, "", "Git", "git")
                found.append(patch.patch_id)
        except (ToolError, OSError, subprocess.TimeoutExpired):
            continue
    return found


def describe_merge(records: Records, patch: Patch) -> str:
    """Return what the server does after a yes, for the question."""
    base, bug = target_of(records, patch), records.bug(patch.bug_id)
    config, repeat = test_of(bug), repeats_of(bug)
    project = records.project_of(patch)
    full = full_pipeline(config, project)
    board = f" on {config.board_id}" if config.board_id not in ("", NO_BOARD) else ""
    real = bug.mode == "hil" or any(
        (device := getattr(job, "device", None)) and device != NO_BOARD
        and not getattr(load_config().devices.get(device), "target", None)
        for job in (config, full)
    )
    warning = " This changes the real board." if real else ""
    jobs = f"{steps_of(config, bug, project)}{board}{f' {repeat} times' if repeat > 1 else ''}"
    if full:
        jobs += f", then {full.name} once"
    if needs_test(patch):
        return f"{patch.patch_id} was merged into {base} with Git. The joined source is not tested yet.\nThe server runs {jobs}.{warning}"
    lines = sum(line.startswith(("+", "-")) and not line.startswith(("+++", "---")) for line in patch.diff.splitlines())
    after = "pushes it" if load_patches_config().push else "merges it on this server, without a push"
    return (
        f"{patch.patch_id}: {patch.commit} -> {base}, {lines} changed line{'s' * (lines != 1)}\n"
        f"The server joins both on a branch of their own, and runs {jobs}.{warning} "
        f"Only if {'both checks pass' if full else 'it passes'}, the server {after} into {base}."
    )


def merge(records: Records, patch_id: str, by: str, place: str, wait_seconds: float = 0, tell: Callable[[str], None] = print, publish: bool = True, *, test_only: bool = False) -> Followed:
    """Join, test, and push. DeviceBusy means that nothing was done, so it can start again later."""
    patch = records.patch(patch_id)
    test_only = test_only or needs_test(patch)
    base, bug, project, settings = target_of(records, patch), records.bug(patch.bug_id), records.project_of(patch), load_patches_config()
    config = test_of(bug)
    full = full_pipeline(config, project)
    require_everything(config)
    if full:
        require_everything(full)
    name, trial = project_name(project), f"merge/{patch_id.lower()}"

    def reserve() -> None:
        require_free(project)
        reserve_project(name, AGENT, f"merge {patch_id}", LOCK_SECONDS)

    when_free(reserve, wait_seconds, tell)
    before, detached, trial_tip = "", "", ""
    try:
        current = records.patch(patch_id)
        if target_of(records, current) != base or current.commit != patch.commit or records.project_of(current) != project:
            raise ToolError(f"The source of {patch_id} has changed. Ask about the merge again.")
        patch = current
        if changed := git(project, "status", "--porcelain", "--untracked-files=no"):
            raise ToolError(f"The project has changes that are not committed:\n{changed[:1000]}")
        before = git(project, "branch", "--show-current")
        if not before:
            detached = git(project, "rev-parse", "HEAD")
        found = _found_in(project, base, patch, remote=False)
        if not found:
            if settings.push:
                git(project, "fetch", "--quiet", "--prune", "origin", environment=login_of(project))
            found = _found_in(project, base, patch)
        if not found and (test_only or needs_test(patch)):
            raise ToolError(f"{patch_id} is no longer in {base}. Ask about the merge again.")
        start = found or _start_of(project, base, settings.push)
        already = bool(found)
        if already and not patch.merged_into:
            records.merged(patch_id, base, "", "Git", "git")
        start_tip = git(project, "rev-parse", "--verify", f"{start}^{{commit}}")
        if _has(project, trial):
            old_tip = git(project, "rev-parse", "--verify", f"refs/heads/{trial}")
            if not (_is_in(project, old_tip, start_tip) or _is_in(project, old_tip, patch.commit)):
                parents, _, message = git(project, "show", "-s", "--format=%P%n%B", old_tip).partition("\n")
                if len(parents.split()) < 2 or f"Patch: {patch_id}" not in message:
                    raise ToolError(f"The branch {trial} has commits that are not of this server. Look at them, then delete or rename it.")
            if before == trial:
                git(project, "checkout", "--quiet", "--no-overwrite-ignore", "--detach", old_tip)
                detached = old_tip
            git(project, "branch", "--quiet", "-D", trial)
        git(project, "checkout", "--quiet", "--no-overwrite-ignore", "--no-track", "-b", trial, start_tip)
        trial_tip = start_tip
        commit = ""
        if not already:
            _join(project, patch, start)
            trial_tip = git(project, "rev-parse", "HEAD")
            commit = git(project, "rev-parse", "--short", trial_tip)
            tell(f"Joined with {base} on the branch {trial}, commit {commit}")
        purpose = f"test the merge of {patch_id}"
        jobs = check(config, project, repeats_of(bug), purpose, wait_seconds, tell)
        if full and all(report.passed for report in jobs[-1][1]):
            tell(f"Running {full.name} once on the joined source.")
            jobs.append((full, *_test(full, 1, purpose, wait_seconds, tell)))
        _, reports, job = jobs[-1]
        passed = all(report.passed for report in reports)
        records.tested(patch_id, run_ids(jobs), "merge tested" if passed else "merge failed")
        run_id = job.path.name if job.path else ""
        if failed := [report for report in reports if not report.passed]:
            if already:
                return Followed(False, f"{patch_id} is in {base} already, but the test {run_id} has failed there: {describe_problems(failed)[:1000] or 'a step has failed'}. Nothing was taken back.", run_id)
            records.not_merged(patch_id, f"the test {run_id} has failed")
            return Followed(False, f"{patch_id} is not merged, and {base} is as it was. The test {run_id} has failed: {describe_problems(failed)[:1000] or 'a step has failed'}", run_id)
        later = _bring_in(records, patch, project, base, trial, trial_tip, found, commit, by, place, settings.push, run_ids(jobs), tell)
    finally:
        try:
            if trial_tip:
                _tidy(project, before, detached, trial, trial_tip)
        finally:
            locks.release(name)
    if publish:
        _publish(jobs, patch, tell)
    if already:
        return Followed(True, f"{patch_id} is in {base} already, and its build and test have passed there in {run_id}.{later}", run_id)
    return Followed(True, f"{patch_id} is merged into {base}, commit {commit}{'' if settings.push else ', only on this server: push = false in [patches]'}. Its build and test have passed again in {run_id}.", run_id)


def _bring_in(
    records: Records, patch: Patch, project: Path, base: str, trial: str, trial_tip: str,
    found: str, commit: str, by: str, place: str, with_push: bool, runs: list[str],
    tell: Callable[[str], None],
) -> str:
    """Check the tested refs, bring in the result, and return any push reminder."""
    patch_id = patch.patch_id
    if git(project, "rev-parse", "--verify", f"refs/heads/{trial}") != trial_tip or git(project, "rev-parse", "HEAD") != trial_tip:
        raise ToolError(f"The trial branch of {patch_id} moved during the test. Test it again.")
    if found:
        if git(project, "rev-parse", "--verify", f"{found}^{{commit}}") != trial_tip:
            raise ToolError(f"{base} moved during the test of {patch_id}. Test it again.")
        records.tested(patch_id, runs, "merged")
        if with_push and found == f"refs/heads/{base}":
            with suppress(ToolError):
                if not _found_in(project, base, patch, local=False):
                    return f" GitHub does not have it yet: push {base}."
        return ""
    if with_push:
        push(project, trial_tip, base)
        records.merged(patch_id, base, commit, by, place)
        if _has(project, base):
            try:
                _advance(project, base, trial_tip)
            except ToolError as exc:
                tell(f"{base} was pushed. The local branch could not be updated: {exc}")
    else:
        _advance(project, base, trial_tip)
        records.merged(patch_id, base, commit, by, place)
    records.tested(patch_id, runs, "merged")
    return ""


def _start_of(project: Path, base: str, with_push: bool) -> str:
    """Return where the merge begins: the newest state of the branch on GitHub, or the local one without a push."""
    if not with_push:
        if not _has(project, base):
            raise ToolError(f"The branch {base} with the bug does not exist any more.")
        return f"refs/heads/{base}"
    if not _has(project, f"origin/{base}", "remotes"):
        raise ToolError(f"The branch {base} with the bug does not exist on GitHub any more.")
    origin = f"refs/remotes/origin/{base}"
    if _has(project, base) and not _is_in(project, f"refs/heads/{base}", origin):  # they would be pushed with the patch, and nobody has asked for that
        raise ToolError(f"{base} has commits on this server that GitHub does not have. Push them first.")
    return origin


def _found_in(project: Path, base: str, patch: Patch, *, local: bool = True, remote: bool = True) -> str:
    """Return the ref with the patch already, or ""."""
    refs = [*[f"refs/heads/{base}"] * local, *[f"refs/remotes/origin/{base}"] * remote]
    known = set(git(project, "for-each-ref", "--format=%(refname)", *refs).splitlines())
    return next((ref for ref in refs if ref in known and _has_patch(project, ref, patch)), "")


def _has_patch(project: Path, branch: str, patch: Patch) -> bool:
    """A squash or a rebase has the change, but not the commit."""
    try:
        return _is_in(project, patch.commit, branch) or _contains(project, branch, patch, require_tree=True)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ToolError(f"Cannot check for {patch.patch_id} in {branch}: {exc}") from None


def _is_in(project: Path, commit: str, branch: str) -> bool:
    """Tell whether a branch has a commit."""
    with suppress(ToolError):
        git(project, "merge-base", "--is-ancestor", commit, branch)
        return True
    return False


def _join(project: Path, patch: Patch, start: str) -> None:
    """Join both on the checked-out trial branch."""
    try:
        git(project, "merge", "--no-overwrite-ignore", "--no-ff", "-m", f"Merge {patch.patch_id}: {patch.summary}", "-m", f"Bug: {patch.bug_id}\nPatch: {patch.patch_id}", patch.commit)
    except ToolError as exc:
        with suppress(ToolError):  # without a conflict there is nothing to end
            git(project, "merge", "--abort")
        raise ToolError(f"{patch.patch_id} does not fit {start} any more, because the same lines have changed. Nothing was merged. Propose a new patch, or merge fix/{patch.patch_id.lower()} in VS Code, where the Merge Editor shows both changes. {exc}") from None


def _advance(project: Path, base: str, commit: str) -> None:
    """Fast-forward the local branch to the tested commit."""
    git(project, "checkout", "--quiet", "--no-overwrite-ignore", base)
    git(project, "merge", "--quiet", "--no-overwrite-ignore", "--ff-only", commit)


def _tidy(project: Path, before: str, detached: str, trial: str, trial_tip: str) -> None:
    """Restore the original checkout and remove the trial if its tip is still ours."""
    with suppress(ToolError):  # a build can have changed a file: then everything stays, so that nobody loses it
        if detached:
            git(project, "checkout", "--quiet", "--no-overwrite-ignore", "--detach", detached)
        elif git(project, "branch", "--show-current") != before:
            git(project, "checkout", "--quiet", "--no-overwrite-ignore", before)
        if git(project, "rev-parse", "--verify", f"refs/heads/{trial}") == trial_tip:
            git(project, "branch", "--quiet", "-D", trial)
