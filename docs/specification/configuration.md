# Configuration

<br/>

!!! abstract "Configuration"
    All settings are TOML files on the server. This page tells which file has which setting, and which ones are secret.
    [System Specification](overview.md) · [CLI Commands](cli-commands.md) · [Workspace Structure](../workspace-structure.md) · [Register Devices](../tools/device-locks.md#register-devices)

**The settings of the MCP are in three folders** in `~/workspace/mcp/`:

| Folder | What it sets |
|---|---|
| **[`configs/`](#mcp-server-config-configs)** | The server, the boards, and the instruments |
| **[`pipeline_runner/`](#pipeline-config-pipeline_runner)** | The pipelines, and their IDs |
| **[`pytest/`](#test-config-pytest)** | The tests |

The settings of the **target** are beside them, in `~/workspace/`: [`target_tools/` and `target_dockers/`](#target-config-target_tools-target_dockers).

??? question "Configuration files: why several files"
    Files with **your equipment** (`configs/`) stay on the server. Files with **pipelines and IDs** have no private data, so they can be in Git and on this site.

## MCP Server Config: `configs/`

<br/>

!!! warning "Important: the file is ~/workspace/mcp/configs/server.toml"
    | Where | Path |
    |---|---|
    | **On the server**, the one that is used | **`~/workspace/mcp/configs/server.toml`** |
    | In this repository, only the defaults | `mcp/configs/server.toml` |

    The installation copies the defaults to the server, if there is no file yet. Change only the one on the server.

| File in `~/workspace/mcp/configs/` | What it sets | Explained in |
|---|---|---|
| **`target_boards.toml`** | Boards: serial port, OpenOCD or esptool, SSH, power, limits | [Settings of a Board](../tools/device-locks.md#settings-of-a-board) |
| **`server.toml`** | The MCP server itself | [Below](#lock_dir-result_dir-pipelines_dir) |
| `test_equipments.<name>.toml` | Instruments | [Settings of an Instrument](../tools/device-locks.md#settings-of-an-instrument) |
| `BD-<name>.cfg` | OpenOCD: debug probe and chip | [OpenOCD](../development/serial-gdb-crash.md#openocd) |

**Example:** [server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml), the file with all defaults. In yours, `[issues]` and `[db_branch]` have no `#` when you use them.

!!! warning "Default: the value when a line is missing in server.toml"
    | In `server.toml` | What happens |
    |---|---|
    | **The line is missing**, or begins with `#` | The **default** is used |
    | The line has a **wrong name or value** | **An error**, which names the setting. The default is not used |
    | The file is no correct TOML, such as `[folders` | An error for every setting |
    | **`[issues]` or `[db_branch]` is missing** | This function is off |
    | `[local_llm]` is missing | There is no local LLM: the agents do its work |

    `Required` has no default, so you must write it. **Installed value** is what the installation writes into the file.

Each part of the file, in the same order:

### `lock_dir`, `result_dir`, `pipelines_dir`

At the top of the file, before the first table. After a change of `lock_dir`, restart the Main MCP. See [Workspace Structure](../workspace-structure.md#files-of-each-mcp), [Result Data Format](result-data-format.md), and [Pipeline Runner](../tools/pipeline-runner.md#configure).

| Key | Installed value | Meaning |
|---|---|---|
| `lock_dir` | `{mcp}` | Files of the running MCPs |
| `result_dir` | `{result}` | All results. Without this line, they are deleted with the connection |
| `pipelines_dir` | `{mcp}/pipeline_runner` | The folder `pipeline_runner` |

### `[folders]`

**Example:** [`[folders]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L15)

**The table `[folders]` of `server.toml`: where the MCP server finds its folders.** Their names are only here. Other paths use them as `{name}`, such as `result_dir = "{result}"`.

A pipeline or `CI_ID` then has `directory = "{project}"`, which is also the default. Another project is `directory = "{target_projects}/<name>"`.

| Key | Installed value | Keeps |
|---|---|---|
| `workspace` | `~/workspace` | Everything below |
| **`target_projects`** | `{workspace}/target_projects` | [All projects](../workspace-structure.md#target-projects) for the target boards, and their patches in `patch/` |
| **`project`** | `{target_projects}/hello` | The project that is built if nothing else is said |
| **`target_tools`** | `{workspace}/target_tools` | The [cross compilers](../toolchains.md), and `<PROJECT>.toml` with the paths of those that a project uses |
| **`target_dockers`** | `{workspace}/target_dockers` | The [Dockerfiles](../toolchains.md#build-in-docker): a project that is named in one is built in its container |
| `result` | `{workspace}/result` | Reports, logs, captures, and drafts of all jobs |
| `mcp` | `{workspace}/mcp` | Settings, pipelines, tools, tests, and the [files of the running MCPs](../workspace-structure.md#files-of-each-mcp) |
| `programs` | `~/.local/bin` | The installed commands, such as `lnxdev-cli` |

`target_reference/` has no name here: it has the reference information for the target boards, and is always directly in the workspace. The installation always makes `target_dockers/` with this name, so move your files yourself after a change. `mcp/tools` has **only tools**: what runs on a board is in `target_projects`.

You can add names. They work in `lock_dir`, `result_dir`, `pipelines_dir`, `output_dir`, and the `directory` and each `command` of a pipeline, also in `mcp/pipeline_runner/`. A name can use the names above it.

!!! tip "`[folders]`: rename a folder"
    Wait until no job runs, rename the folder, and change its line in `[folders]`. The next run uses it. Only after a change of `lock_dir`, restart the Main MCP.

### `[local_llm]`

**Example:** [`[local_llm]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L34)

Model, time limit, and queue of the local LLM, see [Local LLM](../tools/local-llm.md#settings):

--8<-- "docs/tools/local-llm.md:llm-settings"

### `[patches]`

**Example:** [`[patches]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L47)

How a patch gets into the source of the target board, see [Patch Management](../code-modification/patch-management.md#options).

| Key | Default | Meaning |
|---|---|---|
| `approval_issue` | `"ask"` | Patches for a bug that a GitHub issue has found: you approve each one, in its issue or in a terminal. `"auto"`: agents apply them without asking |
| `approval_local` | `"ask"` | All other patches: the server opens an issue for each one, and you approve it there or in a terminal. `"auto"`: agents apply them without asking |
| `apply` | `"source"` | `"yocto"`: only add the patch file to a recipe |
| `branch` | `true` | A new branch for each patch |
| `commit` | `true` | Commit the change when it is applied. `false`: you commit it yourself |
| `push` | `false` | Option: also push the branch. Needs `commit = true` |

The older setting `approval` still works, for both kinds.

### `[monitor]`

**Example:** [`[monitor]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L56)

How often the server is checked, and when a run counts as `stalled`, see [Monitor MCP](../tools/monitor.md#monitor-mcp). All in seconds:

--8<-- "docs/tools/monitor.md:monitor-settings"

### `[github]`

**Example:** [`[github]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L64)

What an agent may use of the GitHub MCP, see [GitHub MCP](../tools/sub-mcp.md#github-mcp).

| Key | Default | Meaning |
|---|---|---|
| `toolsets` | `["issues"]` | Add `"pull_requests"` to allow them |

### `[issues]`

**Example:** [`[issues]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L70)

What a GitHub issue may start, see [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md#setup). Without this table, no issue starts anything.

| Key | Default | Meaning |
|---|---|---|
| `repository` | Required | `owner/name` |
| `pipelines` | `[]` | The only `PIPELINE_ID`, `CI_ID`, and `CD_ID` that an issue may start, without another approval. With a real board, `hil = true` is needed as well |
| `repeat` | `10` | Runs without a label such as `repeat:50`, 1 to 1000 |
| `most_repeats` | `100` | The highest number in this label, 1 to 1000 |
| `worktree` | `""` | Folder name, only if a pipeline has `{worktree}` in `directory` |
| `publish_details` | `false` | Also post error lines and the summary |
| `hil` | `false` | Issues may use real hardware |

### `[db_branch]`

**Example:** [`[db_branch]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L81)

Where results are published, and the name of this server, see [Results](../tests/index.md#setup). Without this table, nothing is published.

| Key | Default | Meaning |
|---|---|---|
| `repository` | Required | `owner/name` |
| `server` | Required | Your own name for this server. Everybody can see it |
| `former_names` | `[]` | [Names that it had before](../tests/all-servers.md) |
| `site` | `""` | Address of the site with the results |
| `publish_details` | `false` | Also publish logs, error lines, the summary, and for each [patch](../tests/patch-results.md) its analysis, its project, and the address of the project if it is public on GitHub |
| `settings_versions` | `3` | [Saved versions](../tests/all-servers.md#saved-settings) of the settings, 1 to 5 |

## Pipeline Config: `pipeline_runner/`

<br/>

| File in `~/workspace/mcp/pipeline_runner/` | What it sets | Explained in |
|---|---|---|
| **`ci_cd_ids.toml`** | Each `CI_ID` with its environment, and each `CD_ID` with its flash settings | [CI](../pipeline/ci-cd-ct.md#define-a-ci_id), [CD](../pipeline/ci-cd-ct.md#define-a-cd_id) |
| `hw_ids.toml` | Each `HW_ID`, a version of a hardware design | [HW_ID](../hardware/overview.md#hw_id-versions-of-a-design) |
| `pipeline_runner.toml` | What is the same for all pipelines | [Settings](../tools/pipeline-runner.md#settings) |
| `PL-<name>/PL-<name>.toml` | One pipeline; its steps are in `PL-<name>.sh` | [Pipeline Runner](../tools/pipeline-runner.md#configure) |

## Test Config: `pytest/`

<br/>

!!! warning "Important: the file is ~/workspace/mcp/pytest/tests.toml"
    **On the server**, this is the one that is used. In this repository, it is `mcp/pytest/tests.toml`. It holds for every test, alone or in a pipeline.

| File in `~/workspace/mcp/pytest/` | What it sets | Explained in |
|---|---|---|
| `tests.toml` | Time limit of a test, its instruments, and groups of tests | [Pytest](../pytest-framework.md) |

#### `timeout_seconds`, `sec_run_interval`

<br/>

**Example:** [`timeout_seconds` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L4)

| Key | Default | Meaning |
|---|---|---|
| `timeout_seconds` | `600` | Time limit of one run |
| `sec_run_interval` | `0` | Seconds between two runs of a repeated test, 0 to 600. `-i` of `lnxdev-cli run`, `sec_run_interval` of an AI agent, and the label `interval:5` come first |

#### `[needs_channels]`, `[needs_equipments]`, `[needs_second_board]`

<br/>

**Example:** [`[needs_channels]` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L17), [`[needs_equipments]` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L35), [`[needs_second_board]` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L42)

What a test needs with real hardware (`hil`). Each key is a `CT_ID`, or a group such as `"CT-UART-*"`; the exact name comes before the group. No board is named here:

| Table | Value | Example |
|---|---|---|
| **`[needs_channels]`** | The beginning of each channel that the board must have | `"CT-JTAG-*" = ["IF-TA-JTAG"]` |
| `[needs_equipments]` | The files of the instruments of which the board must have one | `"CT-SALEAE-*" = ["test_equipments.saleae.toml"]` |
| `[needs_second_board]` | The channels of a second board, which is reserved together with the first one | `"CT-SNIFFER-*" = ["IF-EQ-USB-CDC-WIFI-SNIFFER"]` |

#### `[test_groups]`

<br/>

**Example:** [`[test_groups]` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L46)

Your own name for several tests, such as `smoke = ["CT-UART-001", "CT-USB-001"]`, then `lnxdev-cli run smoke`.

## Target Config: `target_tools/`, `target_dockers/`

<br/>

| File in `~/workspace/` | What it sets | Explained in |
|---|---|---|
| **`target_tools/<PROJECT>.toml`** | The paths of the cross compilers of this project | [Toolchains](../toolchains.md#add-your-own) |
| **`target_dockers/Dockerfile.<target or host>.<name>.<version>`** | The image that builds a project. Its first lines name the image and the projects | [Docker MCP](../tools/sub-mcp.md#docker-mcp) |

## Settings of the Commands

<br/>

Which command needs settings before you use it, and where they are saved. All files are **on the server**:

| Command | Do you have to set something? | Where it is saved |
|---|---|---|
| `lnxdev-main_mcp` | No, the installation does it. Later your boards and instruments | `target_boards.toml`, `test_equipments.<name>.toml`, `server.toml` |
| **`lnxdev-agent_mcp`** | **Yes**, once in each AI agent | In the settings of the agent, see [Connect an Agent](../ai-agent-setup.md#connect-an-agent) |
| `lnxdev-cli run <CT_ID>` | `mock`: no. **`hil`: yes**, the board and its instruments. You choose the board with `-b` | `target_boards.toml`, `test_equipments.<name>.toml` |
| **`lnxdev-cli run <PIPELINE_ID>`** | **Yes**, for each pipeline of your own | `mcp/pipeline_runner/PL-<name>/PL-<name>.toml` and `PL-<name>.sh` |
| **`lnxdev-mcp-issues`** | **Yes**: the repository, a [Host Token](../github-docker-setup.md#register-the-host-token), and the entry in `cron` | `[issues]` in `server.toml`, the file `github-token-host`, `crontab -e` |
| `lnxdev-github-mcp` | Only for more than issues | `[github]` in `server.toml`, the file `github-token-host` |
| `lnxdev-pytest` | No | - |
| `lnxdev-cli patch` | Yes, `[patches]` | `server.toml` |
| `lnxdev-cli report` | No. Once `lnxdev-cli report install` for Word | `mcp/tools/pandoc` |
| `lnxdev-cli thermal` | No, everything is in its options | - |
| **`lnxdev-cli pcb-order`** | `look`: no. **All others: yes**, a key of PCBWay | The file `pcbway-key` |
| **`lnxdev-cli docker`** | No. `use` changes which image builds a project | The line `# projects:` in the Dockerfile |
| **`lnxdev-cli publish`** | **Yes**, `[db_branch]`, and a [Host Token](../github-docker-setup.md#register-the-host-token) with **Contents: Read and write** permission | `server.toml`, the file `github-token-host` |
| `lnxdev-cli project` | No. It asks for your name and e-mail address once | The Git repository of this project |
| `lnxdev-cli model` | `[local_llm]` | `server.toml` |
| `lnxdev-cli issues` | The same as `lnxdev-mcp-issues` | `[issues]` in `server.toml` |
| `lnxdev-cli list`, `status`, `use`, `debug`, `install`, `server` | No | - |
| `lnxdev-cli config` | No, it **writes** settings | `target_boards.toml`, `test_equipments.<name>.toml` |
| `lnxdev-cli pr` | The local LLM, and a [login of `gh`](../github-docker-setup.md#gh) to open the pull request | `[local_llm]` in `server.toml` |

The files are in these folders:

| Folder | Files | In Git? |
|---|---|---|
| **`~/workspace/mcp/configs/`** | `target_boards.toml`, `server.toml`, `test_equipments.<name>.toml` | No, internal details. Make a backup |
| `~/workspace/mcp/pipeline_runner/`, `~/workspace/mcp/pytest/` | Pipelines and `tests.toml` | A [local one](../workspace-structure.md#version-control) on the server |
| **`~/.config/lnxdev-mcp/`** | [`github-token-host`](../github-docker-setup.md#register-the-host-token), [`github-token-target-<repository>`](../github-docker-setup.md#register-the-target-token-or-key), `pcbway-key`, and `<board>.password` for a [console with a login](../linux-analysis.md); `target_boards.toml` is only a link to the file in `mcp/configs/` | **Never: they are secret.** Only you may read them, with `chmod 600` |

!!! tip "Command settings: an update keeps your settings"
    The installation creates `target_boards.toml` and `server.toml` only if there are none. See [Version Control](../workspace-structure.md#version-control).

**Two environment variables**, only for special cases:

| Variable | Meaning | Default |
|---|---|---|
| `LNXDEV_MCP_CONFIG` | Another `target_boards.toml`; `server.toml` is read from the same folder | `~/.config/lnxdev-mcp/target_boards.toml` |
| `GITHUB_PERSONAL_ACCESS_TOKEN` | The token for the GitHub MCP | The file `github-token-host` |

!!! success "Next"
    What a job leaves behind: [Result Data Format](result-data-format.md).
