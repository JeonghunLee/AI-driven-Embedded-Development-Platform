# Target Getting Started

<br/>

!!! abstract "Target Getting Started"
    Configure a target project on the Linux development server, connect it to a board, and install its manual. Use the VS Code tasks to inspect the project, its builds, and the generated manual.
    [Host and Target Management](host-and-target-management.md) · [Target Projects](workspace-structure.md#target-projects) · [VS Code Tasks](vs-code-tasks.md#remote-tasks)

## Project Setup

<br/>

1. Open `~/workspace` in VS Code Remote and use **Terminal → Run Task**. Follow [Linux Server Setup](linux-server-setup.md#vs-code-host-tasks) if the server workspace or its tasks are missing.
2. Put the source in its own folder under `~/workspace/target_projects/`. Run `Target Project: Clone from GitHub` to clone an existing repository. For source already on the server, use `Target Project: Create Git` if the project has no Git repository. See [Target Projects](workspace-structure.md#target-projects).
3. Run `Target Project: State` to confirm the project, branch, and commit. See the [project CLI](specification/cli-commands.md#lnxdev-cli-project) for the corresponding terminal commands.
4. Configure a [toolchain or Docker image](toolchains.md) for the project. [Define a CI ID](pipeline/ci-cd-ct.md#define-a-ci_id) in `ci_cd_ids.toml` with its `directory` set to `{target_projects}/<PROJECT>`. In `target_boards.toml`, put that build first in the board's `ci_ids` so that manual installation can locate the project. See [Configure](tools/pipeline-runner.md#configure) for the board and pipeline settings.

## Install the Manual

<br/>

1. In the server workspace, run `Target Project: Install Manual` and select the board. The task creates `manual/` in the target project. Another board in the same project gets `manual-<BOARD>/`. See [Manual of a Board](target-boards.md#manual-of-a-board).
2. Run `Target Project: Preview Manual` from the server workspace and select the manual folder. To work directly in the target project, open the generated manual folder in VS Code and use [`Manual: Preview` or `Manual: Build`](vs-code-tasks.md#target-manual-tasks).
3. Fill in the board details and test results in the generated pages. Keep the manual with the firmware in the target repository.

## Review Changes

<br/>

Use these tasks from the server workspace when you need to trace a source or build change.

| VS Code task | What you get | Details |
|---|---|---|
| `Target Project: Source Changes` | The current source changes for the selected project | [Look at the Changes](code-modification/patch-management.md#look-at-the-changes) |
| `Target Project: Changes in a Build` | The commit and source changes included in a kept build | [Source in a Build](code-modification/patch-management.md#source-in-a-build) |
| `Target Patch: List Target` | The patches recorded for the selected project | [Remote Tasks](vs-code-tasks.md#remote-tasks) |

!!! success "Next"
    Configure the [CI/CD/CT pipeline](pipeline/overview.md) for your board. Track failures and fixes through [Host Bug Management](code-modification/bug-management.md) and [Host Patch Management](code-modification/patch-management.md).
