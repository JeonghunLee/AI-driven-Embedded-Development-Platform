# Workspace Structure

<br/>

!!! abstract "Workspace Structure"
    The folders on the development server: your project, everything that automates the boards, and the results. What is where, who fills it, and what to back up.
    [Check Workspace](workspace.md) · [Development Servers](development-servers.md) · [Configuration](specification/configuration.md)

## Structure and Roles

<br/>

--8<-- "README.md:workspace"

## Folder Names

<br/>

The names of the folders are in one place, `[folders]` in `mcp/configs/server.toml`. Other paths use them as `{name}`:

```toml
lock_dir = "{mcp}"
result_dir = "{result}"
pipelines_dir = "{mcp}/pipeline_runner"

[folders]
workspace = "~/workspace"
target_projects = "{workspace}/target_projects"
project = "{target_projects}/hello"
result = "{workspace}/result"
mcp = "{workspace}/mcp"
programs = "~/.local/bin"

```

A pipeline or `CI_ID` then has `directory = "{project}"`, which is also the default. Another project is `directory = "{target_projects}/<name>"`.

| Name | Keeps |
|---|---|
| **`target_projects`** | [All projects](#several-projects) for the target boards, and their patches in `patch/` |
| **`project`** | The one that is built if nothing else is said. It must be a folder in `target_projects` |
| `result` | Reports, logs, captures, and drafts of all jobs |
| `mcp` | Settings, pipelines, tools, tests, and the [files of the running MCPs](#files-of-each-mcp) |
| `programs` | The installed commands, such as `lnxdev-pytest` |

You can add names. They work in `lock_dir`, `result_dir`, `pipelines_dir`, `output_dir`, and the `directory` and each `command` of a pipeline, also in `mcp/pipeline_runner/`. A name can use the names above it.

!!! tip "Rename a folder"
    Wait until no job runs, rename the folder, and change its line in `[folders]`. The next run uses it. Only after a change of `lock_dir`, restart the Main MCP.

## Several Projects

<br/>

Each target has its own firmware or application, so each one is a project of its own:

```text
~/workspace/target_projects/
├── hello/                  # the example firmware of the installation
├── my-esp32/               # your project, a Git repository of its own
├── my-linux-app/           # one more
└── patch/                  # the patches of all of them
    ├── PATCHES.md          # one list, with the project of each patch
    └── my-esp32/
        ├── PT-UART-001.md
        └── PT-UART-001.diff
```

1. **Get the source** into a new folder. The name is that of the repository, or your own one:

    ```bash
    lnxdev-cli project clone git@github.com:OWNER/my-esp32.git
    lnxdev-cli project state                                     # shows all projects
    ```

2. **Give it a `CI_ID`** in `mcp/pipeline_runner/ci_cd_ids.toml`, see [Define a CI_ID](pipeline/ci.md#define-a-ci_id):

    ```toml
    [CI-APP-001]
    description = "My firmware"
    directory = "{target_projects}/my-esp32"
    steps = ["build make"]
    ```

3. **Work on it.** An agent reserves only this project, with `lock_device("my-esp32")`. The others go on.

| Question | Answer |
|---|---|
| Can two projects be built at the same time? | **Yes.** Only builds in the same project wait for each other |
| To which project does a `BUG_ID` belong? | To the one that the failed job has built. An agent can name another one with `project` of `report_bug` |
| Where are the results? | Still in `result/<BOARD_ID>/`: they belong to the board, and name the commit of the source |
| Is `patch/` in Git? | Not by itself: it is not in the repositories of the projects. The [commit message](code-modification/patch.md#where-it-is-kept) names the `PATCH_ID` |
| Which name is not possible? | `patch` |

!!! info "A server from before this version"
    It has one project, such as `~/workspace/project-main`, with its patches in `patches/`, and keeps working. An update does not move it. To change it, wait until no job runs, move the folder to `target_projects/<name>`, move the files of its `patches/` to `target_projects/patch/<name>`, and set the two lines above in `[folders]`.

## Files of Each MCP

<br/>

`main_mcp/` is the Main MCP, and `sub_mcp/` has one folder for each Sub MCP. An MCP that is not a process of its own has no files, and so no folder:

| Folder | MCP | Files | Today |
|---|---|---|---|
| **`main_mcp/`** | [Main MCP](tools/main-mcp.md) | Its socket, `state.json` with what is in use, `results.json` with the latest results, `issues.json` with the GitHub issues that still need an answer, and `notices.json` with the comments of those that wait | Yes |
| `sub_mcp/build/` | [Build MCP](tools/sub-mcp.md#build-mcp) | `log.txt` | Yes |
| `sub_mcp/boards/<name>/` | [Target Board MCP](tools/sub-mcp.md#target-board-mcp) | `log.txt`, one folder for each board | Yes |
| No folder | [Debug MCP](tools/sub-mcp.md#debug-mcp) | - | Yes: its jobs run in the Target Board MCP, because only one process can hold the connection to a board |
| `sub_mcp/profiling/` | [Profiling MCP](tools/sub-mcp.md#profiling-mcp) | `log.txt` | Yes |
| `sub_mcp/equipment/<name>/` | [Equipment MCP](tools/sub-mcp.md#equipment-mcp) | `log.txt`, one folder for each instrument | Yes |
| No folder | [Git MCP](tools/sub-mcp.md#git-mcp) | - | Does not exist; the command `git` does it |
| `sub_mcp/monitor/` | [Monitor MCP](tools/monitor.md#monitor-mcp) | `log.txt` with all events, such as a missing cable | Yes |
| `sub_mcp/local-llm/` | [Local LLM MCP](tools/local-llm.md) | `log.txt`, the queue, and `history.jsonl` | Yes |

`log.txt` shows when the MCP was started and its errors. Above 1 MB, it becomes `log.old.txt`, also while the MCP runs, and the MCP goes on in a new `log.txt`. No line is lost between the two. So each MCP keeps about 2 MB.

!!! info "Tasks of each Sub MCP"
    See [Sub MCP](tools/sub-mcp.md). `mcp/pipeline_runner/` keeps the definitions of the pipelines. They run without MCP, so their logs are only in `result/`.

!!! warning "Do not delete them while the Main MCP runs"
    The agents would lose the connection and the list of what is in use.

## Version Control

<br/>

| Folder | Git | If it is deleted |
|---|---|---|
| `target_projects/<name>/` | Its own repository | Clone it again |
| `target_projects/patch/` | No | The server writes the pages again from `result/`, with the next patch |
| **`mcp/pipeline_runner/`, `mcp/pytest/`** | **A local repository** in `mcp/`, without a remote | Lost without a backup |
| `mcp/configs/` | No, internal details | Lost without a backup |
| `mcp/tools/` | No, too large | Install the programs again |
| `mcp/main_mcp/`, `mcp/sub_mcp/` | No | Created again; only the history of the local LLM is lost |
| `result/` | No | Old results are lost |

Pipelines and tests are your work, so keep their history. Create the repository once. It leaves out the other folders:

```bash
cd ~/workspace/mcp
git init
printf '%s\n' /configs/ /tools/ /main_mcp/ /sub_mcp/ > .gitignore
git add . && git commit -m "chore: start the history of the pipelines and tests"
```

!!! warning "Keep internal details out of Git"
    `mcp/configs/` describes internal equipment, and logs can contain internal details. Never push the repository in `mcp/` to a public place.

!!! tip "Backup"
    A local repository is on the same disk. Copy it, and `mcp/configs/`, to another place from time to time.

!!! success "Next"
    Choose how the source is built: [Toolchains](toolchains.md).
