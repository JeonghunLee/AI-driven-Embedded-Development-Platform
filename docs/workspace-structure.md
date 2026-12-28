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
project = "{workspace}/project-main"
result = "{workspace}/result"
mcp = "{workspace}/mcp"
programs = "~/.local/bin"

```

A pipeline then has `directory = "{project}"`.

| Name | Keeps |
|---|---|
| **`project`** | Your project for the target board |
| `result` | Reports, logs, captures, and drafts of all jobs |
| `mcp` | Settings, pipelines, tools, tests, and the [files of the running MCPs](#files-of-each-mcp) |
| `programs` | The installed commands, such as `lnxdev-pytest` |

You can add names, for example for a second project. They work in `lock_dir`, `result_dir`, `pipelines_dir`, `output_dir`, and the `directory` and each `command` of a pipeline, also in `mcp/pipeline_runner/`. A name can use the names above it.

!!! tip "Rename a folder"
    Wait until no job runs, rename the folder, and change its line in `[folders]`. The next run uses it. Only after a change of `lock_dir`, restart the Main MCP.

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
| `project-main/` | Its own repository | Clone it again |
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
