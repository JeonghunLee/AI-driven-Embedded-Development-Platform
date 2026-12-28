# Check Workspace

<br/>

!!! abstract "Check Workspace"
    There are **two projects**: one for the target board and one for this MCP server. **One AI agent at a time** works in each. The workspace has the project of the board, everything that automates it, and the results. The source of this server and the installed server are outside.
    [Install and Connect](mcp-server.md) creates it. Check it afterwards.
    [Check](#check-after-the-installation) · [Folders](workspace-structure.md) · [Work in the Workspace](#work-in-the-workspace) · [Process Names](#process-names)

```mermaid
flowchart LR
    subgraph IN["WHAT YOU FILL"]
        PROJ["PROJECT-MAIN <br/> source of the board"]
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

## Check After the Installation

<br/>

### On the Server

<br/>

| Check | Command | You should see |
|---|---|---|
| **The Main MCP runs** | [`lnxdev-cli status`](specification/cli.md#one-command) | `The Main MCP is running` |
| It starts again by itself | `lnxdev-cli server state` | `active (running)`, and `enabled` |
| **The folders exist** | `ls ~/workspace` | `mcp`, `project-main`, `result` |
| Your boards are registered | [`lnxdev-cli status`](specification/cli.md#one-command) | A line `Target Board MCP` for each board, without `error` |

### With the AI Agent

Ask it in a new conversation:

| Check | Ask | You should see |
|---|---|---|
| **The agent is connected** | "Show the devices of lnxdev" | Your boards and `BD-Sim-1` |
| The pipelines can be used | "Show the pipelines": [`get_pipelines`](tools/overview.md) | `PL-hello` and your own ones, and none that is not usable |
| The tests are there | "Show the tests": [`get_test_list`](tools/overview.md) | `CT-UART-001` and the others |
| The local LLM is ready, if you use it | "Is the local LLM ready?" | The configured model is installed |

!!! tip "Something is missing"
    Run the [installation](mcp-server.md#install-from-the-repository) again. It creates what is missing and keeps your files.

## Work in the Workspace

<br/>

From the first project to several agents.

### Create the Workspace

1. Install the server from this repository on your PC, as in [Install and Connect](mcp-server.md#install-from-the-repository). This creates the workspace.

    ```bash
    python scripts/install_server.py dev-server
    ```

2. Put your project for the target board into `~/workspace/project-main`. At first, it has the example firmware of the pipeline `PL-hello`, so remove both. The name is only an example: use the name of your project, and set it in [Folder Names](workspace-structure.md#folder-names).

3. Connect the agents through SSH to `~/.local/bin/lnxdev-agent_mcp`, as in [Connect an Agent](mcp-server.md#connect-an-agent).

The repository has the same `mcp/` folder as the server:

| Folder | In the repository | On the server |
|---|---|---|
| `mcp/configs/` | Defaults, which work with a virtual board | `devices.toml` with your boards, `pytest.test_equipments.<name>.toml` with your instruments, `server.toml` with the settings of the server |
| `mcp/pipeline_runner/`, `mcp/pytest/` | What all servers can use | A copy, and your own files |
| `mcp/tools/` | A list | The programs |
| `mcp/main_mcp/`, `mcp/sub_mcp/` | The source | Files of the running MCPs |
| `mcp/unittest/` with the tests of the MCPs themselves, `scripts/`, `docs/`, `examples/` | **Only here** | - |

!!! note "Same names, other files"
    The Python source in `mcp/main_mcp/`, `mcp/sub_mcp/`, and `mcp/pipeline_runner/` is not copied into the workspace. The installation puts it into `~/.local`.

!!! note "Two kinds of tests"
    `mcp/pytest/` tests your **boards** and runs in pipelines on the server. `mcp/unittest/` tests the **MCPs** and runs only here, before an installation.

### Example Settings

The repository has complete settings for typical servers, so a new server does not start with empty files. The installation copies them to `mcp/configs/examples/`.

| Example | Boards | Instruments | Pipelines | Tried with real hardware |
|---|---|---|---|---|
| `Sim-Boards` | `BD-Sim-1`, `BD-Sim-ESP32` | - | `PL-hello`, `PL-Sim-ESP32` | Needs none |
| **`BD-ESP32`** | ESP32 with USB-UART and USB-JTAG | ESP-Prog (FT2232H) | `PL-ESP32`, and `-Check`, `-Crash`, and `-Profile` of it | Yes |
| `Server-JH` | Both of them | ESP-Prog, Analog Discovery 2, Wi-Fi sniffer | All of the repository; also a `server.toml` | Yes |
| `BD-Linux` | Board with Linux: USB-UART, SSH, power | Power supply | `PL-Linux`: power on, login, memory, network, errors | No |
| `BD-Bench` | A board that is measured | Power supply, multimeter, Digilent, Saleae | `PL-Bench`: voltage, start, signals | No |

```bash
lnxdev-cli config --example                        # list
lnxdev-cli config --example BD-ESP32               # only show
lnxdev-cli config --example BD-ESP32 --write       # add to your settings
lnxdev-cli config --check                          # is it connected?
```

!!! note "It only adds"
    An entry that exists is never changed, also if you take several examples. When the adapter is connected, its serial port is filled in. The command names the values that you still have to set, such as `psu.example:5025`. It does not take `server.toml`: copy from there what you need.

!!! warning "Not tried"
    The examples with **No** are correct settings, but nobody has run them with a real board yet. Check the voltage limits and the texts of your firmware first.

!!! abstract "Example or saved settings?"
    An example is for a **new** kind of server. To bring back a server that you had before, take its [saved settings](tests/remote-server.md#saved-settings).

### Skill for the Settings

Claude Code and Codex know **how to make the settings files** from a skill: a file `SKILL.md` with the steps and the rules for one kind of work. So you can ask *"Add my new board"* without explaining the files.

| File | Purpose |
|---|---|
| **`mcp/configs/SKILL.md`** | The text: which file, the steps, a template for each file, how to find the values, and the check. The installation also copies it to the server |
| `.claude/skills/make-configs/SKILL.md` | Lets Claude Code find it |
| `.agents/skills/make-configs/SKILL.md` | Lets Codex find it |
| `AGENTS.md`, section *Skills* | Tells both agents when to read it |

!!! note "One text"
    The two files for the agents have only the name, the description, and the way to the text. Change only `mcp/configs/SKILL.md`; a test checks that name and description are the same in all three.

### Automate a Board

Everything that belongs to a board has **the same name** after its [two letters](ids.md#all-ids), for example the board `BD-ESP32` and its pipeline `PL-ESP32`. So you see at once what belongs together, and a new board is a copy with another name.

!!! info "Where the name is set"
    You choose the name in **one place**: the entry in `mcp/configs/devices.toml`. The others only refer to it:

    ```toml
    [devices.BD-ESP32]            # mcp/configs/devices.toml: this is the name
    serial = "/dev/ttyUSB1"
    openocd = "BD-ESP32.cfg"      # the file mcp/configs/BD-ESP32.cfg
    ```

    ```toml
    device = "BD-ESP32"           # mcp/pipeline_runner/PL-ESP32/PL-ESP32.toml: the board of this pipeline
    ```

    | Place | Must it be the same? |
    |---|---|
    | **`[devices.BD-<name>]`** | **This sets the name** |
    | `device` in the settings of the pipeline | **Yes**, otherwise the board is not found |
    | Name of the `.cfg` file, `BD-<name>.cfg`, and of the pipeline, `PL-<name>` | No, but the same name after the letters shows what belongs together |

    `lnxdev-cli config --write --board BD-ESP32=/dev/ttyUSB1` writes the entry with its UART for you, while the board is connected. To rename a board, change the entry and `device`.

!!! info "Where the name of an instrument is set"
    It works in the same way, but each kind of instrument has a file of its own, `mcp/configs/pytest.test_equipments.<name>.toml`:

    ```toml
    [equipment.digilent]             # mcp/configs/pytest.test_equipments.digilent.toml: this is the name
    digilent = "auto"
    usb_id = "0403:6014"
    ```

    | Folder or file | What it has |
    |---|---|
    | **`mcp/configs/pytest.test_equipments.<name>.toml`** | **Your settings.** `[equipment.<name>]` sets the name |
    | `mcp/pytest/test_equipments/<kind>/` | The Python code of the tests that uses the instrument |
    | `mcp/sub_mcp/equipment/` | On the server, the log of each instrument. In the repository, the source of the Equipment MCP |

    `digilent` is only an example, others are `ft2232`, `saleae`, `wifi-sniffer`, or `psu-1`. If you rename one, change it also in `equipments = ["ft2232"]` of a board, in `[uses_hil]` of `tests.toml`, and in the limits of a board.

| Step | What | Where |
|---|---|---|
| 1 | Project of the board | `project-main/`, or a folder with the name of the project |
| 2 | Compiler and other programs | `mcp/tools/` |
| 3 | UART, SSH, GDB, and power of the board | `[devices.BD-<name>]` in `mcp/configs/devices.toml`, see [Device Locks](tools/device-locks.md#register-devices) |
| 4 | Debug probe: an [OpenOCD configuration](tools/serial-and-gdb.md#openocd) | `mcp/configs/BD-<name>.cfg`, and `openocd = "BD-<name>.cfg"` in `devices.toml` |
| 5 | Instruments, and their combination with interfaces | `mcp/pytest/test_equipments/`, `mcp/pytest/fixtures/` |
| **6** | **Build, flash, and test** | `mcp/pipeline_runner/PL-<name>/`, with `PL-<name>.toml` and `PL-<name>.sh`, see [Pipeline Runner](tools/pipeline.md#configure) |
| 7 | Tests in Python, if texts and limits are not enough | `mcp/pytest/test_cases/`, see [Pytest](pytest_framework.md) and [Fixtures](test-framework/fixtures.md#add-your-own) |
| 8 | Run it and read the report | `run_pipeline("PL-<name>")`, then `result/<BOARD_ID>/<RUN_ID>/` |

The log of its Target Board MCP is in `mcp/sub_mcp/boards/BD-<name>/`.

!!! note "Not automatic yet"
    Programs directly in `mcp/tools/` are found. For a [toolchain](toolchains.md#add-your-own), add its `bin` folder to `tools` in `mcp/pipeline_runner/pipeline_runner.toml`. OpenOCD starts by itself for a board with `openocd` in `devices.toml`.

### Take Turns

<br/>

| Step | Command |
|---|---|
| Check that nobody is working | `git status` shows no changes |
| **Start a task** | `git switch -c feat/uart-timeout origin/main` |
| Hand over to the other agent | Commit the work, then the other agent goes on with the same branch |

!!! tip "Update the installation"
    Run `scripts/install_server.py` again with the new version of the repository.

!!! warning "Only one agent at a time in each project"
    Reserve it first with `lock_device("project-main")`: the Main MCP then refuses every build, flash, and patch of others there, also from a command or a GitHub issue. It cannot stop an agent that edits files without asking, so do not let Claude Code and Codex change the same project at the same time.

!!! tip "Why a separate server folder"
    An agent can change the source without breaking the server that it is using.

### Development Environment

--8<-- "README.md:environment"

## Process Names

<br/>

A **process** is a program that is running. Its **process name** is what `ps` and `htop` show for it. In this server, it is also the command that starts the program, so there is only one name to remember.

```mermaid
flowchart LR
    NAME["PROCESS NAME <br/> lnxdev-cli run"] --> CMD["Command <br/> you type it <br/> to start the program"]
    NAME --> PROC["Process <br/> ps and htop show it <br/> while the program runs"]
    NAME --> PAGE["Page <br/> explains <br/> what it does"]

    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class NAME focus
    class CMD,PROC,PAGE result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **One name** | The command that you type, the process that you see, and the page that explains it have the same name |

### What a Process Name Tells You

A process name has up to three parts, for example `lnxdev-sub_mcp_boards BD-<name>`:

| Part | Example | Meaning |
|---|---|---|
| **Prefix** | `lnxdev-` | Short for *Linux development*. Every program of this server has it, so you can tell it apart from all others |
| **Program** | `sub_mcp_boards` | What it does. `main_mcp` is the Main MCP, `agent_mcp` the connection of an agent, and `sub_mcp_...` a Sub MCP |
| Device | `BD-<name>` | Only if the program works for one board or instrument: its [name in the settings](#automate-a-board) |

There are two groups:

| Group | Who starts it | Do you type it? |
|---|---|---|
| **[Commands](specification/cli.md#one-command)** | You, an AI agent, `cron`, or `systemd` | Yes |
| [Sub MCPs](#sub-mcps) | The Main MCP | No, you only see it in `ps` and `htop` |

!!! tip "One name for one program"
    The command and the process have the same name. **Select a process name in the tables to open its page.**

### Sub MCPs

The Main MCP starts them, so you never type their names. The part after `sub_mcp_` is the folder of the source.

| Process name | Sub MCP | Source in `mcp/sub_mcp/` | Runs |
|---|---|---|---|
| **[`lnxdev-sub_mcp_boards BD-<name>`](tools/sub-mcp.md#target-board-mcp)** | Target Board MCP, one for each board | `boards/` | While the board is reserved |
| **[`lnxdev-sub_mcp_equipment <name>`](tools/sub-mcp.md#equipment-mcp)** | Equipment MCP, one for each instrument | `equipment/` | While the instrument is reserved |
| [`lnxdev-sub_mcp_build`](tools/sub-mcp.md#build-mcp) | Build MCP | `build/` | From its first job on |
| [`lnxdev-sub_mcp_profiling`](tools/sub-mcp.md#profiling-mcp) | Profiling MCP | `profiling/` | From its first job on |
| [`lnxdev-sub_mcp_monitor`](tools/monitor.md#monitor-mcp) | Monitor MCP | `monitor/` | Always, beside the Main MCP |
| [`lnxdev-sub_mcp_local_llm`](tools/local-llm.md) | Local LLM MCP | `local_llm/` | From its first job on |

!!! example "Several boards and instruments at the same time"
    Each reserved board has a process of its own. The name does not switch the board, it only tells which one it is:

    ```text
    lnxdev-sub_mcp_boards BD-ESP32
    lnxdev-sub_mcp_boards BD-Linux
    ```

    Instruments are the same: `lnxdev-sub_mcp_equipment digilent` and `lnxdev-sub_mcp_equipment psu-1`.

    | Goal | How |
    |---|---|
    | **Add a board** | `[devices.BD-<name>]` in `mcp/configs/devices.toml`, see [where the name is set](#automate-a-board) |
    | **Add an instrument** | `[equipment.<name>]` in `mcp/configs/pytest.test_equipments.<name>.toml` |
    | **Use a board** | Run its pipeline, such as `run_pipeline("PL-ESP32")`. `device` in the settings of the pipeline names the board |
    | See what is in use | `lnxdev-cli status` |

### Find Them

<br/>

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

#### Step 1: Find the Programs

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
    | No `lnxdev-sub_mcp_...` | Normal: they run only while they are needed, see [Sub MCPs](#sub-mcps) |
    | `STAT` | `S` waits for work, which is normal. `R` uses the CPU now. `D` waits for a device or a disk. `T` is stopped, and `Z` has ended |
    | `ELAPSED`, `%CPU`, `RSS` | How long it runs, how much of the CPU it needs, and its memory in KiB |

#### Step 2: Check Their Status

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
| **`error`** | A tool or a cable is missing. The reason is in the same line | Correct it. For a USB device, see [Settings and Devices](install-tools.md#settings-and-devices) |

An AI agent asks the same with `get_mcp_status`, and with `get_job_status` how long a run still takes.

#### If Something Is Wrong

<br/>

| Problem | Look here |
|---|---|
| **`lnxdev-main_mcp` is not there** | `lnxdev-cli server state` and `lnxdev-cli server log`. It normally starts again by itself |
| A Sub MCP had an error | `~/workspace/mcp/sub_mcp/<folder>/log.txt`, see [Files of Each MCP](workspace-structure.md#files-of-each-mcp) |
| A run failed | `report.md` in `~/workspace/result/<BOARD_ID>/<RUN_ID>/` |
| Tests from GitHub issues do not start | `~/workspace/mcp/main_mcp/issues.log` |

!!! danger "Do not end them with `kill`"
    A job can be writing to the flash of a board. End a pipeline with `stop_pipeline`, or with `Ctrl+C` in its terminal, and never stop the Main MCP to get a device.

!!! success "Next"
    Build and test the project with a [pipeline](tools/pipeline.md).
