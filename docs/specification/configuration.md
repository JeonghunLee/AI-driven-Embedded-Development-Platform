# Configuration

<br/>

!!! abstract "Configuration"
    **Every setting of the server is on this page**: which file has it, what it means, and which files are secret.
    [System Specification](overview.md) · [CLI Commands](cli-commands.md) · [Workspace Structure](../workspace-structure.md) · [Register Devices](../tools/device-locks.md#register-devices)

!!! danger "Important: read this before you change a setting"
    | Rule | What goes wrong otherwise |
    |---|---|
    | **Change the files on the server**, in `~/workspace/`, never those of this repository | Nothing happens: the repository has only the defaults |
    | **A wrong name or value is an error**, a missing line means the default | The server names the setting, and does not start this work |
    | **Never copy a token or password** into a project, an issue, or a chat | Everybody who reads it can log in as you |
    | **`allow_outputs = true` only with the wires in view** | An instrument that drives a wrong pin can destroy the board |
    | **`hil = true` lets GitHub issues use the real boards** | An issue flashes a board while nobody is there |
    | **`"auto"` in `[patches]` changes your source without a question** | A wrong patch is in your source before you have read it |

**All settings, by their place on the server.** Most settings are never needed: **the boxes below are closed. Select a file here, and its box opens:**

| Place | File | What it sets |
|---|---|---|
| **`~/workspace/mcp/configs/`** | **[`server.toml`](#servertoml)** | The MCP server: folders, local LLM, patches, issues, results |
| | **[`target_boards.toml`](#target_boardstoml)** | The boards |
| | [`test_equipments.<name>.toml`](#test_equipmentsnametoml) | The instruments |
| | [`BD-<name>.cfg`](#bd-namecfg) | OpenOCD: debug probe and chip |
| **`~/workspace/mcp/pipeline_runner/`** | **[`ci_cd_ids.toml`](#ci_cd_idstoml)** | Each `CI_ID` and `CD_ID` |
| | [`hw_ids.toml`](#hw_idstoml) | Each `HW_ID` |
| | [`pipeline_runner.toml`, `PL-<name>.toml`](#pipeline_runnertoml-pl-nametoml) | All pipelines, and one pipeline |
| | [`PL-<name>.sh`](#pl-namesh) | The steps of a pipeline |
| **`~/workspace/mcp/pytest/`** | [`tests.toml`](#test-config-pytest) | The tests: time limit, what they need, groups |
| **`~/workspace/`** | [`target_tools/<PROJECT>.toml`](#target_tools) | The cross compilers of a project |
| | [`target_dockers/Dockerfile.*`](#target_dockers) | The image that builds a project |
| | [`.vscode/*.json`](#vscode-files) | Tasks, Run and Debug, and tests in VS Code |
| **`~/.config/lnxdev-mcp/`** | **[Tokens and passwords](#tokens-keys-and-passwords)** | The logins of the server |
| **Linux itself** | [Services, `cron`, and permissions](#services-cron-and-permissions) | What starts by itself, and what this account may do |

??? question "Configuration files: why several files"
    Files with **your equipment** (`configs/`) stay on the server. Files with **pipelines and IDs** have no private data, so they can be in Git and on this site.

## MCP Server Config: `configs/`

<br/>

### `server.toml`

<br/>

??? note "mcp/configs [server.toml]: the file and its defaults"
    <a id="server-defaults"></a>

    !!! warning "Important: the file is ~/workspace/mcp/configs/server.toml"
        | Where | Path |
        |---|---|
        | **On the server**, the one that is used | **`~/workspace/mcp/configs/server.toml`** |
        | In this repository, only the defaults | `mcp/configs/server.toml` |

        The installation copies the defaults to the server, if there is no file yet. Change only the one on the server.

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

Each part of it, in the same order:

??? note "mcp/configs [lock_dir, result_dir, pipelines_dir]: the first lines"
    <a id="lock_dir-result_dir-pipelines_dir"></a>

    At the top of the file, before the first table. After a change of `lock_dir`, restart the Main MCP. See [Workspace Structure](../workspace-structure.md#files-of-each-mcp), [Result Data Format](result-data-format.md), and [Pipeline Runner](../tools/pipeline-runner.md#configure).

    | Key | Installed value | Meaning |
    |---|---|---|
    | `lock_dir` | `{mcp}` | Files of the running MCPs |
    | `result_dir` | `{result}` | All results. Without this line, they are deleted with the connection |
    | `pipelines_dir` | `{mcp}/pipeline_runner` | The folder `pipeline_runner` |

??? note "mcp/configs [folders]: where the server finds its folders"
    <a id="folders"></a>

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

??? note "mcp/configs [local_llm]: model and queue of the local LLM"
    <a id="local_llm"></a>

    **Example:** [`[local_llm]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L34)

    Model, time limit, and queue of the local LLM, see [Local LLM](../tools/local-llm.md#settings):

    --8<-- "docs/tools/local-llm.md:llm-settings"

??? note "mcp/configs [patches]: how a patch gets into the source"
    <a id="patches"></a>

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

??? note "mcp/configs [monitor]: how often the server is checked"
    <a id="monitor"></a>

    **Example:** [`[monitor]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L56)

    How often the server is checked, and when a run counts as `stalled`, see [Monitor MCP](../tools/monitor.md#monitor-mcp). All in seconds:

    --8<-- "docs/tools/monitor.md:monitor-settings"

??? note "mcp/configs [github]: what an agent may use of GitHub"
    <a id="github"></a>

    **Example:** [`[github]` in server.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/server.toml#L64)

    What an agent may use of the GitHub MCP, see [GitHub MCP](../tools/sub-mcp.md#github-mcp).

    | Key | Default | Meaning |
    |---|---|---|
    | `toolsets` | `["issues"]` | Add `"pull_requests"` to allow them |

??? note "mcp/configs [issues]: what a GitHub issue may start"
    <a id="issues"></a>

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

??? note "mcp/configs [db_branch]: where results are published"
    <a id="db_branch"></a>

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

??? note "mcp/configs [target_boards.toml]: the boards"
    <a id="target_boardstoml"></a>

    !!! warning "Important: the file is ~/workspace/mcp/configs/target_boards.toml"
        Each board is a table `[target.<BOARD_ID>]`. All settings are optional: write only what is really connected. See [Register Devices](../tools/device-locks.md#register-devices).

    **Example:** [target_boards.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/target_boards.toml), and [complete settings](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/examples) for typical servers.

    --8<-- "docs/tools/device-locks.md:board-settings"

??? note "mcp/configs [test_equipments.&lt;name&gt;.toml]: the instruments"
    <a id="test_equipmentsnametoml"></a>

    !!! warning "Important: the file is ~/workspace/mcp/configs/test_equipments.&lt;name&gt;.toml"
        One file for each kind of instrument. Each instrument is a table `[equipment.<name>]`, and a board names the file in `equipments`.

    **Example:** [test_equipments.ft2232.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/test_equipments.ft2232.toml), [test_equipments.digilent.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/test_equipments.digilent.toml)

    --8<-- "docs/tools/device-locks.md:instrument-settings"

    !!! danger "`allow_outputs`: change it only with the wires in view"
        Use the VS Code Task **`Equipment: Allow Outputs`**, or `lnxdev-cli outputs`. See [Allow the Outputs](../test-framework/test-equipment.md#allow-the-outputs).

    What the instrument changes at the board, in `[equipment.<name>.board_changes]`:

    --8<-- "docs/tools/device-locks.md:instrument-changes"

??? note "mcp/configs [BD-&lt;name&gt;.cfg]: debug probe and chip"
    <a id="bd-namecfg"></a>

    The settings of OpenOCD, in its own language: the debug probe, the chip, and the speed of JTAG. `openocd` of the board names this file. See [OpenOCD](../development/serial-gdb-crash.md#openocd).

    **Example:** [BD-ESP32.cfg](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/BD-ESP32.cfg)

## Pipeline Config: `pipeline_runner/`

<br/>

??? note "mcp/pipeline_runner [ci_cd_ids.toml]: each CI_ID and CD_ID"
    <a id="ci_cd_idstoml"></a>

    **Example:** [ci_cd_ids.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pipeline_runner/ci_cd_ids.toml)

    A build is a table `[<CI_ID>]`:

    --8<-- "docs/pipeline/ci-cd-ct.md:ci-id-settings"

    What it builds with, in `[<CI_ID>.environment]`:

    --8<-- "docs/pipeline/ci-cd-ct.md:ci-id-environment"

    What brings a build onto a board is a table `[<CD_ID>]`:

    --8<-- "docs/pipeline/ci-cd-ct.md:cd-id-settings"

    How it writes, in `[<CD_ID>.flash]`:

    --8<-- "docs/pipeline/ci-cd-ct.md:cd-id-flash"

??? note "mcp/pipeline_runner [hw_ids.toml]: each HW_ID"
    <a id="hw_idstoml"></a>

    **Example:** [hw_ids.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pipeline_runner/hw_ids.toml). One version of a hardware design is a table `[<HW_ID>]`:

    --8<-- "docs/hardware/overview.md:hw-id-settings"

??? note "mcp/pipeline_runner [PL-&lt;name&gt;.toml]: one pipeline, or all"
    <a id="pipeline_runnertoml-pl-nametoml"></a>

    **Example:** [pipeline_runner.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pipeline_runner/pipeline_runner.toml). The settings with **Yes** can be there, for all pipelines. Each one can be in the file of a single pipeline:

    --8<-- "docs/tools/pipeline-runner.md:pipeline-settings"

??? note "mcp/pipeline_runner [PL-&lt;name&gt;.sh]: the steps of a pipeline"
    <a id="pl-namesh"></a>

    One line `step <name> [options] <command>` for each step, see [Steps](../tools/pipeline-runner.md#steps):

    --8<-- "docs/tools/pipeline-runner.md:step-options"

## Test Config: `pytest/`

<br/>

!!! warning "Important: the file is ~/workspace/mcp/pytest/tests.toml"
    **On the server**, this is the one that is used. In this repository, it is `mcp/pytest/tests.toml`. It holds for every test, alone or in a pipeline.

??? note "mcp/pytest [timeout_seconds, sec_run_interval]: time limit and pause"
    <a id="timeout_seconds-sec_run_interval"></a>

    **Example:** [`timeout_seconds` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L4)

    | Key | Default | Meaning |
    |---|---|---|
    | `timeout_seconds` | `600` | Time limit of one run |
    | `sec_run_interval` | `0` | Seconds between two runs of a repeated test, 0 to 600. `-i` of `lnxdev-cli run`, `sec_run_interval` of an AI agent, and the label `interval:5` come first |

??? note "mcp/pytest [needs_*]: what a test needs"
    <a id="needs_channels"></a>

    **Example:** [`[needs_channels]` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L17), [`[needs_equipments]` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L35), [`[needs_second_board]` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L42)

    What a test needs with real hardware (`hil`). Each key is a `CT_ID`, or a group such as `"CT-UART-*"`; the exact name comes before the group. No board is named here:

    | Table | Value | Example |
    |---|---|---|
    | **`[needs_channels]`** | The beginning of each channel that the board must have | `"CT-JTAG-*" = ["IF-TA-JTAG"]` |
    | `[needs_equipments]` | The files of the instruments of which the board must have one | `"CT-SALEAE-*" = ["test_equipments.saleae.toml"]` |
    | `[needs_second_board]` | The channels of a second board, which is reserved together with the first one | `"CT-SNIFFER-*" = ["IF-EQ-USB-CDC-WIFI-SNIFFER"]` |

??? note "mcp/pytest [test_groups]: your own name for several tests"
    <a id="test_groups"></a>

    **Example:** [`[test_groups]` in tests.toml](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/pytest/tests.toml#L46)

    Your own name for several tests, such as `smoke = ["CT-UART-001", "CT-USB-001"]`, then `lnxdev-cli run smoke`.

## Target Config: `target_tools/`, `target_dockers/`

<br/>

??? note "target_tools [&lt;PROJECT&gt;.toml]: the cross compilers of a project"
    <a id="target_tools"></a>

    One line for each compiler: a name of your own, and the folder with its programs. See [Add Your Own](../toolchains.md#add-your-own).

    | Line | Meaning |
    |---|---|
    | `gcc-arm = "/opt/gcc-arm-14.2/bin"` | Outside the workspace: the whole path |
    | `gcc-riscv = "gcc-riscv-13/bin"` | In `target_tools/`: without a `/` in front |

??? note "target_dockers [Dockerfile.*]: the image that builds a project"
    <a id="target_dockers"></a>

    The first two lines are settings of this server. See [Build in Docker](../toolchains.md#build-in-docker).

    | Line | Meaning |
    |---|---|
    | `# image: <account>/<name>-build:<version>` | The name of the image |
    | `# projects: esp32-test-firmware, wifisniffer` | The projects that are built in it. `lnxdev-cli docker use` changes this line |

## VS Code Config: `.vscode/`

<br/>

??? note ".vscode [*.json]: tasks, debugging, and tests"
    <a id="vscode-files"></a>

    In `~/workspace/.vscode/`. **Each installation writes these files again**; if you have changed one, yours is then `<name>.before-update`:

    | File | What it sets | Explained in |
    |---|---|---|
    | `tasks.json` | The tasks of the menu **Terminal → Run Task** | [Remote Tasks](../vs-code-tasks.md#remote-tasks) |
    | `launch.json` | The entries of **Run and Debug** | [VS Code Debugging](../vs-code-debugging.md#the-menu) |
    | `settings.json` | The tests in the **Testing** view | [Testing View](../vs-code-tasks.md#tests-in-the-testing-view) |
    | `extensions.json` | The extensions that VS Code offers to install | [Extensions](../vs-code-debugging.md#extensions) |

## Server System Config

<br/>

What is **outside `~/workspace`**: the logins, and the settings of Linux.

??? note "~/.config/lnxdev-mcp [tokens]: where the logins are"
    <a id="tokens-keys-and-passwords"></a>

    !!! danger "Secret: never copy these files into a project, an issue, or a chat"
        Only your account may read them (`chmod 600`). The server does not publish them.

    | File | What it is for | Who writes it |
    |---|---|---|
    | **`~/.config/lnxdev-mcp/github-token-host`** | [Host Token](../github-docker-setup.md#register-the-host-token): GitHub issues, and results on the DB Branch | VS Code Task `Remote Setup Option A: GitHub Host HTTPS-Token` |
    | **`~/.config/lnxdev-mcp/github-token-target-<repository>`** | [Target Token](../github-docker-setup.md#register-the-target-token-or-key): push of one target project | VS Code Task `Remote Setup Option B: GitHub Target HTTPS-Token` |
    | `~/.ssh/github_<owner>_<repository>` | Target Key: the same push with SSH, instead of the token | VS Code Task `Remote Setup Option B: GitHub Target SSH Key` |
    | `~/.ssh/authorized_keys` | The public key of **your PC**, so that you and the AI agents can log in | VS Code Task `Host Setup-1: Copy SSH Key` |
    | `~/.ssh/config` | Names, ports, and keys of the boards with `ssh` | You |
    | `~/.config/lnxdev-mcp/<BOARD_ID>.password` | Password of a [console with a login](../linux-analysis.md#console-first) | You |
    | `~/.config/lnxdev-mcp/pcbway-key` | Key of the [PCB manufacturer](../hardware/pcb-layout-drc.md#order-with-pcbway) | You |
    | `~/.docker/config.json` | Login to Docker Hub, only to [push an image](../github-docker-setup.md#docker-token) | `docker login` |

    `~/.config/lnxdev-mcp/target_boards.toml` is no secret: it is only a link to the file in `~/workspace/mcp/configs/`.

??? note "Linux [system]: services, cron, and permissions"
    <a id="services-cron-and-permissions"></a>

    | Place | What it sets | Look at it, or change it |
    |---|---|---|
    | **`~/.config/systemd/user/lnxdev-main_mcp.service`** | The Main MCP starts with the server. The installation writes it | `lnxdev-cli server state`, `restart`, `log` |
    | **`crontab -e`** | [`lnxdev-mcp-issues`](../github-docker-setup.md#github-issues) looks for GitHub issues every 10 minutes | `crontab -l` |
    | `~/.config/systemd/user/docker.service` | Docker without administrator rights | `systemctl --user status docker` |
    | `/etc/systemd/system/ollama.service.d/gpu.conf` | Which part of CUDA Ollama uses, only if the [graphics card needs it](../tools/local-llm.md#check-local-llm) | `lnxdev-cli model --fix` |
    | `/etc/ssh/sshd_config.d/10-lnxdev.conf` | The [SSH server](../linux-server-setup.md#ssh-server) | `sudo systemctl restart ssh` |
    | Group `dialout` | This account may use the serial ports | `sudo usermod -aG dialout "$USER"` |
    | `/etc/security/limits.d/lnxdev.conf` | `cyclictest` may use real-time priority | See [Permissions](../tool-installation.md#permissions) |
    | Rights of single programs, such as `tcpdump` and `perf` | What they may see without `sudo` | See [Permissions](../tool-installation.md#permissions) |

    | Folder of the installation | What is in it |
    |---|---|
    | `~/.local/share/lnxdev-mcp/` | The installed server. **Never change it by hand**: install again |
    | `~/.local/bin/` | Its commands, such as `lnxdev-cli` |

## Settings of the Commands

<br/>

??? note "lnxdev-cli [commands]: which one needs settings"
    <a id="command-settings"></a>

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
    | **`lnxdev-cli outputs`** | No, it **writes** `allow_outputs` | `test_equipments.<name>.toml` |
    | `lnxdev-cli list`, `status`, `use`, `debug`, `install`, `server`, `ai-log` | No | - |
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
