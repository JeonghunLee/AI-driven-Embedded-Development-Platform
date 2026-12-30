# Environment Verification

<br/>

!!! abstract "Environment Verification"
    After the [installation on the server](linux-server-setup.md): **what the workspace is**, whether **every folder is there**, and whether **everything runs**.
    [Basics](#basics) · [Structure](#check-the-structure) · [Status](#check-the-status) · [GitHub](#check-github) · [VS Code](#check-vs-code) · [AI Agent](#check-the-connection-of-the-ai-agent)

## Basics

<br/>

The **workspace** is the folder `~/workspace` on the server. It has everything that you work with. The installation creates it, and an update keeps your files. The server itself is outside, in `~/.local`.

```mermaid
flowchart LR
    WS["~/WORKSPACE"] --> TP["target_projects/ <br/> your sources"]
    WS --> TD["target_dockers/ <br/> build environments"]
    WS --> TT["target_tools/ <br/> cross compilers"]
    WS --> TR["target_reference/ <br/> reference information <br/> for the target"]
    WS --> M["mcp/ <br/> settings, pipelines, <br/> tests, tools"]
    WS --> R["result/ <br/> logs and reports"]
    WS --> V[".vscode/ <br/> menus of VS Code"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class WS focus
    class TP,TD,TT,TR entry
    class M,V mcp
    class R result
```

!!! tip "Workspace folders: what `target_`, `mcp/`, and `result/` mean"
    **`target_` is for your boards**, `mcp/` for what automates them, and `result/` is what came out.

## Check the Structure

<br/>

!!! info "Workspace structure: every folder in detail"
    The whole tree, who fills what, and what to back up: [Workspace Structure](workspace-structure.md).

!!! tip "Missing files: run the installation again"
    Run the [installation](linux-server-setup.md#install-from-the-repository) again. It creates what is missing and keeps your files.

Open `~/workspace` in VS Code on the server, or type `ls -A ~/workspace`:

| You should see | What it is | After the installation |
|---|---|---|
| **`target_projects/`** | One folder for each project | `hello` and `esp32-test-firmware`, the examples |
| **`target_dockers/`** | The [Dockerfiles](toolchains.md#build-in-docker) of the projects that are built in a container | `Dockerfile.target.esp32.6.1.1`, `Dockerfile.target.arm.1.0`, and `Dockerfile.host.tools.1.0` |
| **`target_tools/`** | The [cross compilers](toolchains.md) | `hello.toml` and `esp32-test-firmware.toml` |
| **`target_reference/`** | [Reference boards](hardware/pcb-layout-drc.md) of TI and Espressif; do not change them | `README.md`; `AM62A7` and `ESP32-S3` after `lnxdev-cli install boards` |
| **`mcp/`** | Your settings in `configs/`, the pipelines, the tests, and the tools | Settings for virtual boards; [add your own](workspace-structure.md#automate-a-board) |
| `result/` | One folder for each board, and in it one for each run | `NoBoard`, empty until the first run |
| `.vscode/` | [Tasks](vs-code-tasks.md#remote-tasks), [tests](vs-code-tasks.md#tests-in-the-testing-view), and [Run and Debug](vs-code-debugging.md) | Four files |

## Check the Status

<br/>

| Check | Command, or task | You should see |
|---|---|---|
| **The Main MCP runs** | [`lnxdev-cli status`](specification/cli-commands.md#one-command), task `CLI: Status` | `The Main MCP is running` |
| Your boards are registered | The same | A line `Target Board MCP` for each board, without `error` |
| It starts again by itself | `lnxdev-cli server state` | `active (running)`, and `enabled` |
| **The cross compilers are there** | The same as the next line, part `Cross compilers of the projects` | `Found` for each one |
| **The programs are there** | `lnxdev-cli config --check`, task [`Remote Setup-1: Checklist`](tool-installation.md#the-checklist) | `OK` for what you need, and `Connected` for your devices |
| Your projects are in Git | `lnxdev-cli project state`, task `Target Project: State` | A commit for each project. `hello` and `esp32-test-firmware` are not in Git at first |

What runs on the server now, and is it well? There are **two steps**, because a process that runs can still wait or have a problem:

```mermaid
flowchart LR
    FIND["1. FIND <br/> which programs run? <br/> ps, htop, pgrep"] --> STATE["2. STATUS <br/> what do they do? <br/> lnxdev-cli status"]
    STATE --> OK["idle, used, busy <br/> all is well"]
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

??? example "Test server: one agent is connected"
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
      idle      Target Board MCP BD-Sim_1
      error     Equipment MCP digilent
                reason    No Digilent device is connected to the server.
      error     Equipment MCP ft2232 (same hardware as BD-ESP32)
                reason    No device with the USB ID 0403:6010 is connected to the server.
      idle      Local LLM MCP
    ```

| Status | Meaning | What to do |
|---|---|---|
| **`idle`** | Nobody uses it, and nothing is missing | You can use it |
| `used` | **A part of it** is in use | You can use it: another job still fits |
| **`busy`** | **All of it** is in use, by a pipeline, an agent, a test with `hil`, or a single job. The lines below name the run and the step | Wait, or let your job wait with `--wait <seconds>` |
| **`error`** | A tool or a cable is missing. The `reason` is in the line below | Correct it. For a USB device, see [Settings and Devices](tool-installation.md#settings-and-devices) |

An AI agent asks the same with `get_mcp_status`, and with `get_job_status` how long a run still takes.

### If Something Is Wrong

<br/>

!!! danger "Pipeline jobs: do not end them with `kill`"
    A job can be writing to the flash of a board. End a pipeline with `stop_pipeline`, or with `Ctrl+C` in its terminal, and never stop the Main MCP to get a device.

| Problem | Look here |
|---|---|
| **`lnxdev-main_mcp` is not there** | `lnxdev-cli server state` and `lnxdev-cli server log`. It normally starts again by itself |
| A Sub MCP had an error | `~/workspace/mcp/sub_mcp/<folder>/log.txt`, see [Files of Each MCP](workspace-structure.md#files-of-each-mcp) |
| A run failed | `report.md` in `~/workspace/result/<BOARD_ID>/<RUN_ID>/` |
| Tests from GitHub issues do not start | `~/workspace/mcp/main_mcp/issues.log` |

## Check GitHub

<br/>

Only if you use [issues or the result site](github-docker-setup.md). The server and your PC reach GitHub in different ways, so check both:

| Where | Check | Command | You should see |
|---|---|---|---|
| **Your PC (Host)** | [`git`](github-docker-setup.md#commit-and-push) may push. This sends nothing | `git push --dry-run` | No `denied`, `403`, or `failed` |
| **Your PC (Host)** | [`gh`](github-docker-setup.md#gh) is logged in. The AI agent needs it to see whether the CI has passed | `gh auth status` | `Logged in to github.com` |
| **Server** | Only you can read the token | `stat -c %a ~/.config/lnxdev-mcp/github-token-host` | `600` |
| **Server** | The Host Token works for your repository | The command below | `200` |
| Server | It looks for issues by itself | `crontab -l` | A line with `lnxdev-mcp-issues` |

```bash
# on the server; put in your own OWNER/REPOSITORY
printf 'Authorization: Bearer %s' "$(cat ~/.config/lnxdev-mcp/github-token-host)" | curl -s -o /dev/null -w '%{http_code}\n' -H @- 'https://api.github.com/repos/OWNER/REPOSITORY/issues?per_page=1'
```

!!! info "`gh` login: it is right that the server is not logged in"
    The server works with its [tokens](github-docker-setup.md#github-token) and without `gh`. The Target Token of a project is tried when you [register it](github-docker-setup.md#register-the-target-token-or-key).

| You see | Cause | What to do |
|---|---|---|
| `gh: command not found`, on your PC | It is not installed | [cli.github.com](https://cli.github.com/) |
| `401` | The token has expired or was deleted | [Renew the token](github-docker-setup.md#renew-or-delete-a-token) |
| `403` or `404` | The token is not for this repository, or a permission is missing | [Create the Host Token](github-docker-setup.md#register-the-host-token) again |

## Check VS Code

<br/>

**VS Code Remote (Linux server)** has two parts: the window on your PC, and the **VS Code Server** (`vscode-server`) on Linux. The extension **Remote - SSH** connects them:

```mermaid
flowchart LR
    subgraph PC["HOST: your PC, Windows or Linux"]
        UI["VS Code <br/> window, keyboard"] --> EXT["Extension <br/> REMOTE - SSH"]
    end
    subgraph SRV["SERVER: Linux"]
        VS["VS CODE SERVER <br/> ~/.vscode-server"]
        VS --> WS["~/workspace <br/> files, tasks"]
        VS --> DBG["Tests, debugger, <br/> terminal"]
    end
    EXT ==>|SSH| VS

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class UI entry
    class EXT,VS focus
    class WS,DBG result
    style PC fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style SRV fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Remote - SSH** | You install it once, on your PC |
    | **VS Code Server** | Comes by itself with the first connection, into `~/.vscode-server`. It is a part of VS Code, **not the MCP server** of this project |
    | Files, tasks, tests, debugger | Run on the server. Your PC only shows them |

??? question "Remote - SSH: how to install and use it"
    | Step | What to do |
    |---|---|
    | **1. Install it on your PC** | **Extensions**, search `ms-vscode-remote.remote-ssh`, **Install** |
    | **2. Connect** | Press ++f1++, select **Remote-SSH: Connect to Host**, then `dev-server`. The name comes from [`~/.ssh/config`](linux-server-setup.md#the-name-dev-server) |
    | **3. Open the folder** | **File → Open Folder**, `~/workspace` |
    | **4. Look at the bottom left** | It says `SSH: dev-server` |

    | Problem | What helps |
    |---|---|
    | It asks for a password each time | Run [`Host Setup-1: Copy SSH Key`](linux-server-setup.md#pc-to-server) on your PC |
    | The first connection takes long | It downloads the VS Code Server once, and again after an update of VS Code |
    | The window does not connect any more | Press ++f1++, **Remote-SSH: Kill VS Code Server on Host**, then connect again. This does not stop the MCP server |
    | An extension does nothing | Install it in this window too, with **Install in SSH: dev-server** |

Now check in this window, in which `~/workspace` is open:

| Check | Where | You should see |
|---|---|---|
| **The extensions are there** | **Extensions**, type `@recommended` | [All three](vs-code-debugging.md#extensions) installed in `SSH: dev-server` |
| The tasks are there | **Terminal → Run Task** | `Remote Setup-1: Checklist`, `CLI: Status`, and the [others](vs-code-tasks.md#remote-tasks) |
| **The tests are found** | The flask symbol, **Testing** | [`mcp/pytest/test_cases`](vs-code-tasks.md#tests-in-the-testing-view) with its tests |
| **The debugger works** | **Run and Debug**, `Board: BD-Sim_1, hello`, ++f5++ | It stops at the first line, in `reset`, see [VS Code Debugging](vs-code-debugging.md#debug-a-board) |

## Check the Connection of the AI Agent

<br/>

!!! tip "Agent tools: the agent has no lnxdev tools"
    See [Connect an Agent](ai-agent-setup.md#connect-an-agent).

Ask it in a new conversation:

| Check | Ask | You should see |
|---|---|---|
| **The agent is connected** | "Show the devices of lnxdev" | Your boards and `BD-Sim_1` |
| The pipelines can be used | "Show the pipelines": [`get_pipelines`](tools/overview.md) | `PL-Sim_1-CI-CD-CT-MULTI-Hello-001` and your own ones. One with an `error` names what is missing |
| The tests are there | "Show the tests": [`get_test_list`](tools/overview.md) | `CT-UART-001` and the others |
| The local LLM is ready, if you use it | "Is the local LLM ready?" | The configured model is installed |

!!! success "Next"
    Get [your project](workspace-structure.md#target-projects), [describe your board](workspace-structure.md#automate-a-board), and run a [pipeline](tools/pipeline-runner.md).
