# Check Workspace

<br/>

!!! abstract "Check Workspace"
    After the [installation on the server](mcp-server.md): **what the workspace is**, whether **every folder is there**, and whether **everything runs**.
    [Basics](#basics) · [Structure](#check-the-structure) · [Status](#check-the-status) · [GitHub](#check-github) · [AI Agent](#check-the-connection-of-the-ai-agent)

## Basics

<br/>

The **workspace** is the folder `~/workspace` on the server. It has everything that you work with: your sources, the settings and steps for the boards, and the results. The installation creates it, and an update keeps your files. The server itself is outside, in `~/.local`.

```mermaid
flowchart LR
    subgraph IN["WHAT YOU FILL"]
        PROJ["TARGET_PROJECTS <br/> sources of the boards"]
        DEF["MCP <br/> configs, pipeline_runner <br/> tools, pytest"]
    end
    subgraph RUN["WHAT RUNS"]
        PIPE["PIPELINE <br/> build, flash, test"]
        MCP["MAIN MCP, <br/> SUB MCPS"]
    end
    PROJ -->|1. source| PIPE
    DEF -->|2. steps, settings, tools| PIPE
    PIPE <-->|3. who uses the board| MCP
    PIPE -->|4. logs, report| RES["RESULT <br/> one folder per job"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class PROJ entry
    class DEF,PIPE focus
    class MCP mcp
    class RES result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **What you fill** | Your source, and the settings and steps for it |
    | What runs | The installation brings it. Do not change it by hand |
    | Result | Written by the server. Read it, but do not edit it |

## Check the Structure

<br/>

Open `~/workspace` in VS Code on the server, or type:

```bash
ls ~/workspace ~/workspace/mcp ~/workspace/target_projects ~/workspace/target_tools ~/workspace/target_reference
```

| You should see | What it is | After the installation |
|---|---|---|
| **`target_projects/`** | [One folder for each project](workspace-structure.md#several-projects), and the patches of all of them in `patch/` | `hello`, an example firmware, and `esp32`, that of the ESP32 boards. `patch/` comes with the first patch |
| **`mcp/configs/`** | Your settings: `devices.toml` for the boards, `server.toml` for the server, and one file for each kind of instrument | Virtual boards; [add your own](workspace-structure.md#automate-a-board) |
| `mcp/pipeline_runner/` | One folder for each [pipeline](tools/pipeline.md) | Those of the repository |
| `mcp/pytest/` | The [tests of the boards](pytest_framework.md) | Those of the repository |
| **`target_tools/`** | The [cross compilers](toolchains.md) for your boards, one folder for each, and `<PROJECT>.toml` with their paths | `hello.toml` and `esp32.toml` with the paths for these projects, and `esp-idf` with `esp-idf-tools` if you chose it |
| **`target_reference/`** | The [reference boards](hardware/layout.md) of TI and Espressif, one folder for each. Read them, but do not change them: an own board begins with a copy | `AM62A7` and `ESP32-S3`, from `Setup-2: Install on Server` or `lnxdev-cli install boards` |
| `mcp/tools/` | All other programs, such as the KiCad libraries | What you chose in [Install Tools](mcp-server.md#install-tools) |
| `mcp/main_mcp/`, `mcp/sub_mcp/` | Files of the running MCPs. Do not change them | Their logs |
| `result/` | [One folder for each board](tests/index.md), and in it one for each run | Empty until the first run |
| `.vscode/` | The [tasks](mcp-server.md#server-tasks) and the [Testing view](mcp-server.md#tests-in-the-testing-view) | `tasks.json` and `settings.json` |

Every folder down to the last level is in [Workspace Structure](workspace-structure.md).

!!! tip "Something is missing"
    Run the [installation](mcp-server.md#install-from-the-repository) again. It creates what is missing and keeps your files.

## Check the Status

<br/>

| Check | Command, or task | You should see |
|---|---|---|
| **The Main MCP runs** | [`lnxdev-cli status`](specification/cli.md#one-command), task `CLI: Status` | `The Main MCP is running` |
| Your boards are registered | The same | A line `Target Board MCP` for each board, without `error` |
| It starts again by itself | `lnxdev-cli server state` | `active (running)`, and `enabled` |
| **The cross compilers are there** | The same as the next line, part `Cross compilers of the projects` | `Found` for each one |
| **The programs are there** | `lnxdev-cli config --check`, task [`Setup-1: Checklist`](mcp-server.md#the-checklist) | `OK` for what you need, and `Connected` for your devices |
| Your projects are in Git | `lnxdev-cli project state`, task `Project: State` | A commit for each project. `hello` is not in Git at first |

What runs on the server now, and is it well? There are **two steps**, because a process that runs can still wait or have a problem:

```mermaid
flowchart LR
    FIND["1. FIND <br/> which programs run? <br/> ps, htop, pgrep"] --> STATE["2. STATUS <br/> what do they do? <br/> lnxdev-cli status"]
    STATE --> OK["idle, pipeline, busy <br/> all is well"]
    STATE --> BAD["error <br/> tool or cable <br/> is missing"]
    BAD --> LOG["log.txt <br/> of this Sub MCP"]

    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef problem fill:#e0313133,stroke:#e03131,stroke-width:2px
    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    class FIND,STATE focus
    class OK result
    class BAD problem
    class LOG entry
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **1. Find** | Shows only that a program runs |
    | **2. Status** | Shows what it does, and whether something is missing |
    | log.txt | Tells the reason of an `error` |

### Step 1: Find the Programs

<br/>

`ps` and `htop` are programs of Linux. They show every process, so search for the prefix `lnxdev-`:

```bash
ps -aux | grep lnxdev-          # all programs of this server
```

| Goal | How |
|---|---|
| All programs in `htop` | Press `F4` and type `lnxdev` |
| Only the Sub MCPs | `pgrep -af ^lnxdev-sub_mcp` |
| Count the connected agents | `pgrep -fc ^lnxdev-agent_mcp` |

!!! example "A server where nothing is tested, with one connected agent"
    ```text
        PID STAT     ELAPSED %CPU   RSS COMMAND
        397 Ss         12:36  0.2 69364 lnxdev-main_mcp
        497 Ssl+       12:35  0.1 80712 lnxdev-agent_mcp
        509 Ssl+       12:35  0.1 35572 lnxdev-github-mcp stdio --toolsets issues
    ```

    | On the screen | Meaning |
    |---|---|
    | **`lnxdev-main_mcp`** | **Must always be there.** If not, see the table below |
    | `lnxdev-agent_mcp` | One for each connected AI agent |
    | No `lnxdev-sub_mcp_...` | Normal: they run only while they are needed, see [Sub MCPs](workspace-structure.md#sub-mcps) |
    | `STAT` | `S` waits for work, which is normal. `R` uses the CPU now. `D` waits for a device or a disk. `T` is stopped, and `Z` has ended |
    | `ELAPSED`, `%CPU`, `RSS` | How long it runs, how much of the CPU it needs, and its memory in KiB |

### Step 2: Check Their Status

<br/>

`ps` does not know what a program is doing. The Main MCP knows it for every board, instrument, and Sub MCP, also for those that do not run now:

```bash
lnxdev-cli status
```

!!! example "The same server: the USB devices are not connected"
    A part of the output:

    ```text
    The Main MCP is running. Nothing is in use.

    Sub MCPs:
      idle      Build MCP
      idle      Target Board MCP BD-Sim-1
      error     Equipment MCP digilent: No Digilent device is connected to the server.
      error     Equipment MCP ft2232 (same hardware as BD-ESP32): No device with the USB ID 0403:6010 is connected to the server.
      idle      Local LLM MCP
    ```

| Status | Meaning | What to do |
|---|---|---|
| **`idle`** | Nobody uses it, and nothing is missing | You can use it |
| **`pipeline`** | A pipeline uses it. The line below names the run and the step | Wait, or let your job wait with `--wait <seconds>` |
| **`busy`** | An agent has reserved it, a test with `hil` uses it, or it does a single job | The same |
| **`error`** | A tool or a cable is missing. The reason is in the same line | Correct it. For a USB device, see [Settings and Devices](mcp-server.md#settings-and-devices) |

An AI agent asks the same with `get_mcp_status`, and with `get_job_status` how long a run still takes.

### If Something Is Wrong

<br/>

| Problem | Look here |
|---|---|
| **`lnxdev-main_mcp` is not there** | `lnxdev-cli server state` and `lnxdev-cli server log`. It normally starts again by itself |
| A Sub MCP had an error | `~/workspace/mcp/sub_mcp/<folder>/log.txt`, see [Files of Each MCP](workspace-structure.md#files-of-each-mcp) |
| A run failed | `report.md` in `~/workspace/result/<BOARD_ID>/<RUN_ID>/` |
| Tests from GitHub issues do not start | `~/workspace/mcp/main_mcp/issues.log` |

!!! danger "Do not end them with `kill`"
    A job can be writing to the flash of a board. End a pipeline with `stop_pipeline`, or with `Ctrl+C` in its terminal, and never stop the Main MCP to get a device.

## Check GitHub

<br/>

Only if you use [issues or the result site](github-setup.md). The server and your PC reach GitHub in different ways, so check both:

| Where | Check | Command | You should see |
|---|---|---|---|
| **Your PC** | `gh` is logged in. The AI agent needs it to see [whether the CI has passed](github-setup.md#what-gh-is-for) | `gh auth status` | `Logged in to github.com` |
| **Server** | Only you can read the token | `stat -c %a ~/.config/lnxdev-mcp/github-token` | `600` |
| **Server** | The token works for your repository | The command below | The number of an issue |
| Server | It looks for issues by itself | `crontab -l` | A line with `lnxdev-mcp-issues` |

```bash
# on the server; the token is used only for this one command
GH_TOKEN="$(cat ~/.config/lnxdev-mcp/github-token)" gh issue list --repo OWNER/REPOSITORY --limit 1
```

| You see | Cause | What to do |
|---|---|---|
| `gh: command not found` | It is not installed | Server: `Setup-2: Install Missing Tools`. PC: [cli.github.com](https://cli.github.com/) |
| `HTTP 401` or `Bad credentials` | The token has expired or was deleted | [Renew the token](github-setup.md#renew-the-token) |
| `HTTP 403` or `404` | The token is not for this repository, or a permission is missing | [Create the token](github-setup.md#create-the-token) again |

!!! info "On the server, `gh` is not logged in, and that is right"
    The server itself works with the [token](github-setup.md#token) and without `gh`. Here `gh` is only a quick way to try the token.

## Check the Connection of the AI Agent

<br/>

Ask it in a new conversation:

| Check | Ask | You should see |
|---|---|---|
| **The agent is connected** | "Show the devices of lnxdev" | Your boards and `BD-Sim-1` |
| The pipelines can be used | "Show the pipelines": [`get_pipelines`](tools/overview.md) | `PL-hello` and your own ones, and none that is not usable |
| The tests are there | "Show the tests": [`get_test_list`](tools/overview.md) | `CT-UART-001` and the others |
| The local LLM is ready, if you use it | "Is the local LLM ready?" | The configured model is installed |

!!! tip "The agent has no tools of lnxdev"
    See [Connect an Agent](mcp-server.md#connect-an-agent).

!!! success "Next"
    Get [your project](workspace-structure.md#several-projects), [describe your board](workspace-structure.md#automate-a-board), and run a [pipeline](tools/pipeline.md).
