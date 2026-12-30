# Workspace Structure

<br/>

!!! abstract "Workspace Structure"
    The folders on the development server have two sides: **Target**, your boards in `target_*`, and **MCP**, what automates them in `mcp/`. The results of both are in `result/`. What is where, who fills it, and what to back up.
    [Environment Verification](environment-verification.md) · [Development Servers](development-servers.md) · [Configuration](specification/configuration.md)

## Structure and Roles

<br/>

!!! info "MCP folders: their names and paths are settings"
    They are in `[folders]` of `mcp/configs/server.toml`, see [`[folders]`](specification/configuration.md#folders).

!!! info "Two sides: Target and MCP"
    The rest of this page has one part for each side, and then how they work together:

    | | Target | MCP |
    |---|---|---|
    | **Folders** | `target_*` | `mcp/` |
    | **What it is** | **What is tested**: your boards | **What tests it**: the MCP server |
    | **What is in it** | Source, compilers, designs | Settings of the server and the boards, pipelines, tests, programs |
    | **Example** | `target_projects/esp32-test-firmware/` is the firmware | `mcp/pytest/` has the tests of this firmware |
    | **When you change it** | The board or its firmware changes | The way of building or testing changes |

--8<-- "README.md:workspace"

## Target

<br/>

**`target_*`: everything about the boards themselves.** You and the AI agents work here:

| Folder | What is in it | In the repository | On the server | When you use it |
|---|---|---|---|---|
| **`target_projects/`** | **The source** of the boards, one folder for each project. A `CI_ID` builds one of them | `hello` and `esp32-test-firmware`, the examples | A copy, your own projects, and `patch/` with all patches | You write firmware, or [add a project](#target-projects) |
| **`target_dockers/`** | **The build environments**, one `Dockerfile` for several projects: the first choice for a build | `target.esp32`, `target.arm`, and `host.tools` | A copy, and the [Dockerfile](toolchains.md#build-in-docker) of your projects | A project needs another compiler or version |
| **`target_tools/`** | **Tools on the server itself**: OpenOCD, GDB, QEMU, `esptool`, and compilers for a build without Docker. `<PROJECT>.toml` has their paths | `hello.toml` and `esp32-test-firmware.toml` | A copy, and the programs | Docker does not run, or a compiler is in `/opt` |
| **`target_reference/`** | **Reference information for the target**: designs of other companies, such as TI and Espressif, with circuit, layout, and list of parts. It is only read, never built or flashed | A list | The reference boards, after `lnxdev-cli install boards`, never in Git | You start an own board, or compare a design |

**Does Docker run? This decides which settings of the target a build uses:**

```mermaid
flowchart LR
    CI["CI_ID <br/> builds a project"] --> Q{"Does Docker <br/> run?"}
    Q ==>|"yes, first choice"| D["TARGET DOCKER <br/> target_dockers/ <br/> Dockerfile.target.*"]
    Q -->|no| T["TARGET TOOLS <br/> target_tools/ <br/> PROJECT.toml"]
    D & T --> FW["Firmware <br/> for the board"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class CI entry
    class D focus
    class T target
    class FW result
```

!!! info "How to read the picture"
    | Docker | Settings that are used | Compiler |
    |---|---|---|
    | **Runs** | The `Dockerfile` in `target_dockers/` that names the project | In the image, the same on every server |
    | Does not run, or no `Dockerfile` names the project | `target_tools/<PROJECT>.toml` | Installed on this server |

    **No file is changed:** the server chooses again before each build. A `CI_ID` with `tools` of its own always uses these, see [Build in Docker](toolchains.md#build-in-docker).

### Target Projects

??? tip "VS Code Task: Target Project: State"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Project: State`** |
    | **What it does** | Shows whether each project is in Git. It changes nothing |
    | **It asks for** | Nothing |
    | **Then you see** | The branch, the commit, the files that are not committed, and the address of each project |
    | In a terminal | `lnxdev-cli project state` |

??? tip "VS Code Task: Target Project: Create Git"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Project: Create Git`** |
    | **What it does** | Puts a project into Git, only on this server |
    | **It asks for** | The project (`hello`) |
    | **Then you see** | Its first commit |
    | In a terminal | `lnxdev-cli project init <PROJECT>` |

??? tip "VS Code Task: Target Project: Clone from GitHub"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Project: Clone from GitHub`** |
    | **What it does** | Gets a project of yours from GitHub into `target_projects/` |
    | **It asks for** | Its address on GitHub, and your Git name and email if they are missing |
    | **Then you see** | The new folder |
    | In a terminal | `lnxdev-cli project clone <address>` |

**Target side: the source, `target_projects/`.** Each target has its own firmware or application, so each one is a project of its own:

```text
~/workspace/target_projects/
├── hello/                  # the example firmware for the virtual board BD-Sim_1
├── esp32-test-firmware/    # the firmware of BD-ESP32, BD-ESP32_S3, and BD-Sim_ESP32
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

2. **Say what builds it.** First choice is Docker: write the project into the line `# projects:` of a file in `target_dockers/`, see [Build in Docker](toolchains.md#build-in-docker). Without Docker, name its cross compiler in `target_tools/my-esp32.toml`, which step 1 has made, see [Toolchains](toolchains.md#add-your-own).

3. **Give it a `CI_ID`** in `mcp/pipeline_runner/ci_cd_ids.toml`, see [Define a CI_ID](pipeline/ci-cd-ct.md#define-a-ci_id):

    ```toml
    [CI-APP-001]
    description = "My firmware"
    directory = "{target_projects}/my-esp32"
    steps = ["build make"]
    ```

4. **Work on it.** An agent reserves only this project, with `lock_device("my-esp32")`. The others go on.

!!! info "Old server projects: the update does not move them"
    It has one project, such as `~/workspace/project-main`, with its patches in `patches/`, and keeps working. An update does not move it. To change it, wait until no job runs:

    | Order | What | How |
    |---|---|---|
    | 1 | Keep the old settings | `cp server.toml server.toml.before` in `mcp/configs` |
    | 2 | The project | Move `project-main` to `target_projects/<name>`, and the files of its `patches/` to `target_projects/patch/<name>` |
    | 3 | Its settings | Set `target_projects`, `project`, `target_tools`, and `target_dockers` in `[folders]`, see [`[folders]`](specification/configuration.md#folders) |
    | 4 | ESP-IDF, if it is in `mcp/tools` | Move `esp-idf` and `esp-idf-tools` to `target_tools`. Delete `esp-idf-tools/python_env`, and `idf.py`, `esptool`, `openocd-esp32`, `qemu-system-xtensa`, and `xtensa-esp32-elf-gdb` in `mcp/tools`: they have the old paths |
    | 5 | The new files | `Host Setup-2: Install on Server`. It adds `esp32-test-firmware` and `target_tools/<PROJECT>.toml` |
    | 6 | ESP-IDF again | `lnxdev-cli install esp-idf` makes what step 4 has deleted |
    | 7 | What is no tool, but was in `mcp/tools` until v0.21.0 | Nothing: step 5 moves `boards` to `target_reference`, and `wifisniffer` and `linux-arm64` to `target_projects` |
    | 8 | Labels on GitHub, if you use issues | Rename them once, see [Earlier Names](tools/github-issue-driven-workflow.md#labels) |

| Question | Answer |
|---|---|
| Can two projects be built at the same time? | **Yes.** Also several `CI_ID`s of the same project, when each one has its own [`build_folder`](pipeline/ci-cd-ct.md#define-a-ci_id). Otherwise they wait for each other |
| To which project does a `BUG_ID` belong? | To the one that the failed job has built. An agent can name another one with `project` of `report_bug` |
| Where are the results? | Still in `result/<BOARD_ID>/`: they belong to the board, and name the commit of the source |
| Is `patch/` in Git? | Not by itself: it is not in the repositories of the projects. The [commit message](code-modification/patch-management.md#where-it-is-kept) names the `PATCH_ID` |
| Can one project be for several boards? | **Yes**, such as `esp32-test-firmware`: each board has a `CI_ID` of its own, with a `build_folder` of its own, so they can be built at the same time |
| Which name is not possible? | `patch` |

#### Server to GitHub

!!! info "Target project Git: it is an optional setting"
    For the Git of your **target project**, only if the **server itself** pushes it. Register a token or a key for this project: [Target Project: Token or Key](github-docker-setup.md#register-the-target-token-or-key).

??? note "Without a token or key on the server: share the GitHub SSH key of your PC"
    It works only while you are connected, and reaches every repository of your GitHub account.

    The remote server then pushes to GitHub with the key of your PC. The key itself stays on your PC.

    1. On your PC, load your GitHub key into the SSH agent. On Windows, start the agent once in PowerShell as administrator: `Set-Service ssh-agent -StartupType Automatic; Start-Service ssh-agent`

        ```bash
        ssh-add ~/.ssh/id_ed25519      # the key that GitHub knows
        ssh -T git@github.com          # shows your GitHub name
        ```

    2. Allow it for this one server in `~/.ssh/config` on your PC:

        ```text
        Host dev-server
            ForwardAgent yes
        ```

    3. Connect again, with `ssh dev-server` or **Remote-SSH: Connect to Host**, and check it on the remote server:

        ```bash
        ssh-add -l                     # shows the key of your PC
        ssh -T git@github.com          # shows your GitHub name
        ```

        `Permission denied` or `Could not open a connection to your authentication agent` means that the agent on your PC does not run, or has no key: do step 1 again.

    4. The address of the repository must begin with `git@`. If the server had its own key before, remove that setting, because Git would use only that key:

        ```bash
        git remote set-url origin git@github.com:OWNER/REPOSITORY.git
        git config --unset core.sshCommand
        ```

    !!! danger "Share a key only with a server that you trust"
        While you are connected, every program of your account there can use it, also an AI agent. Never write `ForwardAgent yes` under `Host *`.

## MCP

<br/>

!!! note "MCP source: same names, other files"
    The Python source in `mcp/main_mcp/`, `mcp/sub_mcp/`, and `mcp/pipeline_runner/` is not copied into the workspace. The installation puts it into `~/.local`.

!!! note "Tests: `mcp/pytest/` tests boards; `mcp/unittest/` tests MCPs"
    `mcp/pytest/` tests your **boards** and runs in pipelines on the server. `mcp/unittest/` tests the **MCPs** and runs only here, before an installation.

**`mcp/`: what works with the boards.** You change here only settings, pipelines, and tests:

| Folder | What is in it | In the repository | On the server | Who changes it |
|---|---|---|---|---|
| **`mcp/configs/`** | Settings of the server, the boards, and the instruments | Defaults, which work with a virtual board | Your own [settings files](specification/configuration.md#mcp-server-config-configs), never in Git | You |
| **`mcp/pipeline_runner/`** | One folder for each pipeline, and all `CI_ID`s, `CD_ID`s, and `HW_ID`s | What all servers can use | A copy, and your own files | You and AI agents |
| **`mcp/pytest/`** | Tests of the boards, with a `CT_ID` or `DV_ID` | What all servers can use | A copy, and your own files | You and AI agents |
| `mcp/tools/` | Programs of the server, such as FastHenry and KiCad libraries | A list | The programs | `lnxdev-cli install` |
| `mcp/main_mcp/`, `mcp/sub_mcp/` | The MCPs | The source | Files of the running MCPs, such as logs | Nobody by hand |

### Channels of CD_ID and CT_ID

**You write each connection once. The server connects it with the `CD_ID`s and `CT_ID`s by itself, before each start:**

```mermaid
flowchart LR
    CONF["CONNECTIONS <br/> UART, JTAG, instrument <br/> written once by you"]
    USB["USB cable <br/> Linux finds it"] --> MON["MONITOR MCP <br/> alive or dead? <br/> every second"]
    subgraph CH["CHANNELS: the Main MCP keeps them"]
        TA["TARGET BOARD MCP <br/> IF-TA-UART-ESP32-... <br/> IF-TA-JTAG-ESP32-..."]
        EQ["EQUIPMENT MCP <br/> IF-EQ-SCOPE-DIGILENT-1-..."]
    end
    CONF ==>|names| CH
    MON -->|idle or missing| CH
    CH ==>|automatic| CD["CD_ID <br/> channels of its board"]
    CH ==>|automatic| CT["CT_ID with hil <br/> channels of its board <br/> and instruments"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class CONF,USB entry
    class MON build
    class TA,EQ focus
    class CD,CT result
    style CH fill:#f08c0011,stroke:#f08c00,stroke-width:2px
```

!!! info "How to read the picture"
    | Step | What happens | Who does it |
    |---|---|---|
    | 1 | The connections are written into the settings: `mcp/configs/target_boards.toml` | **You**, once. Linux sees only a USB adapter, not the board behind it |
    | 2 | Each connection becomes a channel with a name: `IF-TA-*` of a board, `IF-EQ-*` of an instrument | The server |
    | 3 | Each channel is checked once a second: is it there? | [Monitor MCP](tools/monitor.md#monitor-mcp) |
    | 4 | Each `CD_ID` and `CT_ID` gets the channels of its board and instruments | The server |
    | 5 | Before the start: idle, it starts; busy, it waits; missing, it is an [error](tools/main-mcp.md#errors-before-the-start) | Main MCP |

    A `CI_ID` is not in the picture: it needs no channel.

!!! question "USB connection: who knows a cable is connected?"
    | Who | Role | When its process runs |
    |---|---|---|
    | **[Monitor MCP](tools/monitor.md#monitor-mcp)** | **Only checks what is alive or dead**: every process and every channel. It opens none of them | Always, so it also notices a cable when nobody uses the board |
    | **[Target Board MCP](tools/sub-mcp.md#target-board-mcp)** | **Has the `IF-TA-*`** of its board, and opens them | Only while an agent has reserved the board. A pipeline opens them in its own process |
    | **[Equipment MCP](tools/sub-mcp.md#equipment-mcp)** | **Has the `IF-EQ-*`** of its instrument, and opens them | Only while an agent has reserved the instrument |
    | Main MCP | Keeps the phase of each channel for all agents | Always |

    **The Target Board MCP and the Equipment MCP do not watch the USB.** Without the cable, they only get an error when they open the port. `lnxdev-cli status` shows each channel below the MCP that has it, also when this MCP does not run now: the phase comes from the Monitor MCP.

!!! success "In short: `mcp/configs/` knows the channels"
    ```text
    ID  ->  board or instrument  ->  mcp/configs/  ->  channel
    ```

    | Question | The answer is in |
    |---|---|
    | Which board does this `CD_ID` use? | `mcp/pipeline_runner/ci_cd_ids.toml` |
    | Which instrument does this `CT_ID` use? | `mcp/pytest/tests.toml` |
    | **Which channels does this board have?** | **`mcp/configs/target_boards.toml`** |
    | **Which channel does this instrument have?** | **`mcp/configs/test_equipments.<name>.toml`** |

    So a `CD_ID` and a `CT_ID` never name a channel. **When a cable changes, correct only `mcp/configs/`:** the IDs stay as they are, and get the new channels by themselves.

    **Two IDs can lead to the same channel.** `CD-ESP32-001` belongs to `BD-ESP32`, and you start `CT-UART-*` on `BD-ESP32`: both need its UART and its JTAG. So the test waits until the board is flashed.

**The settings for this example:**

<!-- --8<-- [start:channel-settings] -->
```toml
[target.BD-ESP32]                      # mcp/configs/target_boards.toml: the channels come from here
serial = "/dev/ttyUSB1"                 # UART -> IF-TA-UART-ESP32-0403:6010-B
openocd = "BD-ESP32.cfg"                # JTAG -> IF-TA-JTAG-ESP32-0403:6010-A
equipments = ["test_equipments.ft2232.toml"]   # the debug probe that both go through
cd_ids = ["CD-ESP32-001"]               # so this CD_ID gets the UART and JTAG of this board
channels = ["IF-TA-JTAG-ESP32", "IF-TA-UART-ESP32"]
```

```toml
[CD-ESP32-001]                          # mcp/pipeline_runner/ci_cd_ids.toml
build = "CI-ESP32-001"
```

```toml
[needs_channels]                        # mcp/pytest/tests.toml
"CT-UART-*" = ["IF-TA-UART"]            # runs on every board with a UART; you name the board at the start
```
<!-- --8<-- [end:channel-settings] -->

!!! tip "Names of the channels: the full ones are in no file"
    The server makes them again from the connections, so they are right when a USB number changes. `get_pipelines` and `get_test_list` show them in `channels` for each ID.

??? question "JTAG configuration: when is a `.cfg` needed?"
    Only when the board is flashed or debugged through **JTAG**. OpenOCD does this, and reads its own kind of file: the debug probe with its USB ID, its pins, the chip, and the speed. A board with `esptool`, QEMU, or SSH needs none.

**How does the server know the channels?** It follows the names from file to file:

| Step | `CD-ESP32-001` | `CT-UART-*` with `hil` |
|---|---|---|
| 1. Find the board of the ID | `cd_ids` of `BD-ESP32` in `target_boards.toml` | `board="BD-ESP32"` of `run_test`, or `-b BD-ESP32` |
| 2. Find its connections | `serial` and `openocd` of `BD-ESP32` in `target_boards.toml` | The same. `tests.toml` says whether they are enough for the test |
| 3. Read the USB ID of the adapter | From Linux, `/sys/bus/usb/devices`: `0403:6010` | The same |
| 4. Make the names | `IF-TA-UART-ESP32-0403:6010-B` and `IF-TA-JTAG-ESP32-0403:6010-A` | The same two: it is the same hardware |
| 5. Ask for the phase | Main MCP, which has it from the Monitor MCP | The same |

### Files of Each MCP

**MCP side.** `main_mcp/` is the Main MCP, and `sub_mcp/` has one folder for each Sub MCP. An MCP that is not a process of its own has no files, and so no folder:

| Folder | MCP | Files | Today |
|---|---|---|---|
| **`main_mcp/`** | [Main MCP](tools/main-mcp.md) | Its socket, `state.json` with what is in use, `results.json` with the latest results, `issues.json` with the GitHub issues that still need an answer, and `notices.json` with the comments of those that wait | Yes |
| `sub_mcp/build/` | [Build MCP](tools/sub-mcp.md#build-mcp) | `log.txt` | Yes |
| `sub_mcp/boards/<name>/` | [Target Board MCP](tools/sub-mcp.md#target-board-mcp) | `log.txt`, one folder for each board | Yes |
| No folder | [Debug MCP](tools/sub-mcp.md#debug-mcp) | - | Yes: its jobs run in the Target Board MCP, because only one process can hold the connection to a board |
| `sub_mcp/profiling/` | [Profiling MCP](tools/sub-mcp.md#profiling-mcp) | `log.txt` | Yes |
| `sub_mcp/equipment/<name>/` | [Equipment MCP](tools/sub-mcp.md#equipment-mcp) | `log.txt`, one folder for each instrument | Yes |
| `sub_mcp/docker/` | [Docker MCP](tools/sub-mcp.md#docker-mcp) | `log.txt`: each build in Docker with its time, and when Docker has stopped | Yes |
| `sub_mcp/monitor/` | [Monitor MCP](tools/monitor.md#monitor-mcp) | `log.txt` with all events, such as a missing cable | Yes |
| `sub_mcp/local-llm/` | [Local LLM MCP](tools/local-llm.md) | `log.txt`, the queue, and `history.jsonl` | Yes |

`log.txt` shows when the MCP was started and its errors. Above 1 MB, it becomes `log.old.txt`, also while the MCP runs, and the MCP goes on in a new `log.txt`. No line is lost between the two. So each MCP keeps about 2 MB.

!!! info "Sub MCP files: tasks of each Sub MCP"
    See [Sub MCP](tools/sub-mcp.md). `mcp/pipeline_runner/` keeps the definitions of the pipelines. They run without MCP, so their logs are only in `result/`.

!!! warning "Main MCP files: do not delete them while it runs"
    The agents would lose the connection and the list of what is in use.

### Example Settings

There are **two kinds of examples**, in two folders. This section is about the settings:

| Side | Example of | Folder | What is there |
|---|---|---|---|
| **Target** | **Source** of a board | `target_projects/` | The projects `hello` and `esp32-test-firmware`, which you can build and copy, see [Target Projects](#target-projects) |
| **MCP** | **Settings** of a server | `mcp/configs/examples/` | One folder for each example in the table below: `target_boards.toml`, instruments, and for `BD-Bench` and `BD-Linux` also pipelines |

The settings are complete, so a new server does not start with empty files. The installation copies them into the workspace.

| Example | Boards | Instruments | Pipelines | Tried with real hardware |
|---|---|---|---|---|
| `Sim-Boards` | `BD-Sim_1`, `BD-Sim_ESP32`, `BD-Sim_Linux` | - | `PL-Sim_1-CI-CD-CT-MULTI-Hello-001`, `PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001`, `PL-Sim_Linux-CD-CT-UART-Boot-001` | Needs none |
| **`BD-ESP32`** | ESP32 with USB-UART and USB-JTAG | ESP-Prog (FT2232H) | All `PL-ESP32-*`, such as `PL-ESP32-CI-CD-CT-MULTI-Full-001` | Yes |
| **`BD-ESP32_S3`** | ESP32-S3 with USB-UART and USB-JTAG of its own, two cables | CP2102N of the board | `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` | Yes |
| `Server-JH` | All of the three above | ESP-Prog, Analog Discovery 2, Wi-Fi sniffer | All of the repository; also a `server.toml` | Yes |
| `BD-Linux` | Board with Linux: USB-UART, SSH, power | Power supply | `PL-Linux-CT-MULTI-Check-001`: power on, login, memory, network, errors | No |
| `BD-Bench` | A board that is measured | Power supply, multimeter, Digilent, Saleae | `PL-Bench-CT-BENCH-Check-001`: voltage, start, signals | No |

!!! note "Example settings: they only add entries"
    An entry that exists is never changed, also if you take several examples. When the adapter is connected, its serial port is filled in. The command names the values that you still have to set, such as `psu.example:5025`. It does not take `server.toml`: copy from there what you need.

!!! warning "Example settings: not tried with a real board"
    The examples with **No** are correct settings, but nobody has run them with a real board yet. Check the voltage limits and the texts of your firmware first.

```bash
lnxdev-cli config --example                        # list
lnxdev-cli config --example BD-ESP32               # only show
lnxdev-cli config --example BD-ESP32 --write       # add to your settings
lnxdev-cli config --example BD-ESP32_S3 --write    # also the second board, if you have one
lnxdev-cli config --check --install                # install the tools that these boards need
lnxdev-cli config --check                          # is it connected?
```

!!! abstract "Example or saved settings?"
    An example is for a **new** kind of server. To bring back a server that you had before, take its [saved settings](tests/all-servers.md#saved-settings).

### Process Names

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

#### What a Process Name Tells You

A process name has up to three parts, for example `lnxdev-sub_mcp_boards BD-<name>`:

| Part | Example | Meaning |
|---|---|---|
| **Prefix** | `lnxdev-` | Short for *Linux development*. Every program of this server has it, so you can tell it apart from all others |
| **Program** | `sub_mcp_boards` | What it does. `main_mcp` is the Main MCP, `agent_mcp` the connection of an agent, and `sub_mcp_...` a Sub MCP |
| Device | `BD-<name>` | Only if the program works for one board or instrument: its [name in the settings](#automate-a-board) |

!!! tip "Process names: one name for one program"
    The command and the process have the same name. **Select a process name in the tables to open its page.**

There are two groups:

| Group | Who starts it | Do you type it? |
|---|---|---|
| **[Commands](specification/cli-commands.md#one-command)** | You, an AI agent, `cron`, or `systemd` | Yes |
| [Sub MCPs](#sub-mcps) | The Main MCP | No, you only see it in `ps` and `htop` |

#### Sub MCPs

The Main MCP starts them, so you never type their names. The part after `sub_mcp_` is the folder of the source.

| Process name | Sub MCP | Source in `mcp/sub_mcp/` | Runs |
|---|---|---|---|
| **[`lnxdev-sub_mcp_boards BD-<name>`](tools/sub-mcp.md#target-board-mcp)** | Target Board MCP, one for each board | `boards/` | While the board is reserved |
| **[`lnxdev-sub_mcp_equipment <name>`](tools/sub-mcp.md#equipment-mcp)** | Equipment MCP, one for each instrument | `equipment/` | While the instrument is reserved |
| [`lnxdev-sub_mcp_build`](tools/sub-mcp.md#build-mcp) | Build MCP | `build/` | From its first job on |
| [`lnxdev-sub_mcp_profiling`](tools/sub-mcp.md#profiling-mcp) | Profiling MCP | `profiling/` | From its first job on |
| [`lnxdev-sub_mcp_docker`](tools/sub-mcp.md#docker-mcp) | Docker MCP | `docker/` | Always, when Docker is installed |
| [`lnxdev-sub_mcp_monitor`](tools/monitor.md#monitor-mcp) | Monitor MCP | `monitor/` | Always, beside the Main MCP |
| [`lnxdev-sub_mcp_local_llm`](tools/local-llm.md) | Local LLM MCP | `local_llm/` | From its first job on |

!!! example "Sub MCPs: several boards and instruments run at once"
    Each reserved board has a process of its own. The name does not switch the board, it only tells which one it is:

    ```text
    lnxdev-sub_mcp_boards BD-ESP32
    lnxdev-sub_mcp_boards BD-Linux
    ```

    Instruments are the same: `lnxdev-sub_mcp_equipment digilent` and `lnxdev-sub_mcp_equipment psu-1`.

    | Goal | How |
    |---|---|
    | **Add a board** | `[target.BD-<name>]` in `mcp/configs/target_boards.toml`, see [where the name is set](#automate-a-board) |
    | **Add an instrument** | `[equipment.<name>]` in `mcp/configs/test_equipments.<name>.toml` |
    | **Use a board** | Run its pipeline, such as `run_pipeline("PL-ESP32-CI-CD-CT-MULTI-Debug-001")`. `device` in the settings of the pipeline names the board |
    | See what is in use | `lnxdev-cli status` |

## Target and MCP Together

<br/>

**How Target and MCP work together**, for example for `BD-ESP32`:

| Step | Target | MCP |
|---|---|---|
| 1. Take the source | `target_projects/esp32-test-firmware/` | `mcp/pipeline_runner/ci_cd_ids.toml` names it in `CI-ESP32-001` |
| 2. Build it | `target_dockers/Dockerfile.target.esp32.6.1.1`, or without Docker the compiler in `target_tools/esp32-test-firmware.toml` | The Pipeline Runner starts the build |
| 3. Find the board | - | `mcp/configs/target_boards.toml` |
| 4. Flash it | OpenOCD in `target_tools/esp-idf-tools/` | `CD-ESP32-001`, with `mcp/configs/BD-ESP32.cfg` |
| 5. Test it | - | The tests in `mcp/pytest/`; the reports are in `result/BD-ESP32/` |

### Other Folders

**Neither Target nor MCP:** the results of both, and what only developers of this project need:

| Folder | What is in it | In the repository | On the server | Who changes it |
|---|---|---|---|---|
| `result/` | Reports, logs, and builds of all jobs | - | One folder for each `BOARD_ID` | The server |
| `mcp/unittest/`, `scripts/`, `docs/` | Tests of the MCPs themselves, the installation, and this site | **Only here** | - | Developers of this project |

### Automate a Board

Everything that belongs to a board has **the same name** after its [two letters](id-structure.md#all-ids), for example the board `BD-ESP32` and its pipelines `PL-ESP32-*`. So you see at once what belongs together, and a new board is a copy with another name.

??? info "Board name: where it is set"
    You choose the name in **one place**: the entry in `mcp/configs/target_boards.toml`. The others only refer to it:

    ```toml
    [target.BD-ESP32]            # mcp/configs/target_boards.toml: this is the name
    serial = "/dev/ttyUSB1"
    openocd = "BD-ESP32.cfg"      # the file mcp/configs/BD-ESP32.cfg
    ```

    ```toml
    device = "BD-ESP32"           # mcp/pipeline_runner/PL-ESP32-CI-CD-CT-MULTI-Debug-001/PL-ESP32-CI-CD-CT-MULTI-Debug-001.toml: the board of this pipeline
    ```

    | Place | Must it be the same? |
    |---|---|
    | **`[target.BD-<name>]`** | **This sets the name** |
    | `device` in the settings of the pipeline | **Yes**, otherwise the board is not found |
    | Name of the `.cfg` file, `BD-<name>.cfg`, and of the pipeline, `PL-<name>` | No, but the same name after the letters shows what belongs together |

    `lnxdev-cli config --write --board BD-ESP32=/dev/ttyUSB1` writes the entry with its UART for you, while the board is connected. To rename a board, change the entry and `device`.

!!! info "Instrument name: where it is set"
    It works in the same way, but each kind of instrument has a file of its own, `mcp/configs/test_equipments.<name>.toml`:

    ```toml
    [equipment.digilent]             # mcp/configs/test_equipments.digilent.toml: this is the name
    digilent = "auto"
    usb_id = "0403:6014"
    ```

    | Folder or file | What it has |
    |---|---|
    | **`mcp/configs/test_equipments.<name>.toml`** | **Your settings.** `[equipment.<name>]` sets the name |
    | `mcp/pytest/test_equipments/<kind>/` | The Python code of the tests that uses the instrument |
    | `mcp/sub_mcp/equipment/` | On the server, the log of each instrument. In the repository, the source of the Equipment MCP |

    `digilent` is only an example, others are `ft2232`, `saleae`, `wifi-sniffer`, or `psu-1`. If you rename one, change it also in `power` of a board. `equipments` has the name of the file, so it stays as it is.

| Step | What | Target | MCP |
|---|---|---|---|
| 1 | Project of the board | `target_projects/<name>/` | - |
| 2 | What builds it: Docker first, else a compiler on the server | [`target_dockers/`](toolchains.md#build-in-docker), or [`target_tools/<PROJECT>.toml`](toolchains.md#add-your-own) | Other programs: `mcp/tools/` |
| 3 | UART, SSH, GDB, and power of the board | - | `[target.BD-<name>]` in `mcp/configs/target_boards.toml`, see [Device Locks](tools/device-locks.md#register-devices) |
| 4 | Only with JTAG: an [OpenOCD configuration](development/serial-gdb-crash.md#openocd) | - | `mcp/configs/BD-<name>.cfg`, and `openocd = "BD-<name>.cfg"` in `target_boards.toml` |
| 5 | `CI_ID` and `CD_ID` | - | `mcp/pipeline_runner/ci_cd_ids.toml`, see [Define a CI_ID](pipeline/ci-cd-ct.md#define-a-ci_id) |
| 6 | Instruments, and their combination with interfaces | - | `mcp/configs/test_equipments.<name>.toml`, `mcp/pytest/fixtures/` |
| **7** | **Build, flash, and test** | - | `mcp/pipeline_runner/PL-<name>/`, with `PL-<name>.toml` and `PL-<name>.sh`, see [Pipeline Runner](tools/pipeline-runner.md#configure) |
| 8 | Tests in Python, if texts and limits are not enough | - | `mcp/pytest/test_cases/`, see [Pytest](pytest-framework.md) and [Fixtures](test-framework/fixtures.md#add-your-own) |
| 9 | Run it and read the report | - | `run_pipeline("PL-<name>")`, then `result/<BOARD_ID>/<RUN_ID>/` |

The log of its Target Board MCP is in `mcp/sub_mcp/boards/BD-<name>/`.

!!! note "Cross compiler: it is not found automatically yet"
    Programs directly in `mcp/tools/` are found. For a [cross compiler](toolchains.md#add-your-own) of your own, write its path into `target_tools/<PROJECT>.toml`. OpenOCD starts by itself for a board with `openocd` in `target_boards.toml`.

### Skills for AI Agents

Claude Code and Codex know **how to make the files of the workspace** from skills: a skill is a file `SKILL.md` with the steps and the rules for one kind of work. So you can ask *"Add my new board"* or *"Make a pipeline for it"* without explaining the files, and the result always has the same format.

**Target**

| Skill | Text | For |
|---|---|---|
| **`make-project`** | `target_projects/SKILL.md` | The [source of a board](#target-projects) |
| **`make-toolchain`** | `target_tools/SKILL.md` | A [cross compiler](toolchains.md#add-your-own) |
| **`make-docker`** | `target_dockers/SKILL.md` | A [Dockerfile](toolchains.md#build-in-docker) for a project |
| **`use-reference`** | `target_reference/SKILL.md` | A [design of another company](hardware/pcb-layout-drc.md#reference-board-of-ti) |

**MCP**

| Skill | Text | For |
|---|---|---|
| **`use-mcp`** | `mcp/SKILL.md` | The [MCP tools](tools/overview.md): which one for what, and how to lock a board |
| **`make-configs`** | `mcp/configs/SKILL.md` | The [settings files](#example-settings) of boards, debug probes, instruments, and the server |
| **`make-pipeline`** | `mcp/pipeline_runner/SKILL.md` | A [pipeline](tools/pipeline-runner.md): its settings, steps, and `README.md`, with a template for each |
| **`make-test`** | `mcp/pytest/SKILL.md` | A [test](pytest-framework.md) with its `CT_ID` or `DV_ID` |

**Only in the repository**

| Skill | Text | For |
|---|---|---|
| **`write-docs`** | `docs/SKILL.md`, only in the repository | A page of this site |

The installation copies all others to the server. `.claude/skills/<name>/SKILL.md` lets Claude Code find them, `.agents/skills/<name>/SKILL.md` Codex, and the section *Skills* of `AGENTS.md` tells both agents when to read them.

!!! info "Agent skills: README.md or SKILL.md?"
    | File | Says | Mainly for |
    |---|---|---|
    | `README.md` | **What** a folder is, and what is in it | People |
    | `SKILL.md` | **How** to make or use something there, in short steps | AI agents |

!!! note "Agent skill files: one text"
    The two files for the agents have only the name, the description, and the way to the text. Change only the text in the table; a test checks that name and description are the same in all three.

### Take Turns

!!! tip "Installation: update it by running `scripts/install_server.py`"
    Run `scripts/install_server.py` again with the new version of the repository.

!!! warning "Project access: only one agent at a time in each project"
    Reserve it first with `lock_device("hello")`: the Main MCP then refuses every build, flash, and patch of others there, also from a command or a GitHub issue. It cannot stop an agent that edits files without asking, so do not let Claude Code and Codex change the same project at the same time.

!!! tip "Server folder: why it is separate"
    An agent can change the source without breaking the server that it is using.

**Only one agent works in a project at a time:**

| Step | Command |
|---|---|
| Check that nobody is working | `git status` shows no changes |
| **Start a task** | `git switch -c feat/uart-timeout origin/main` |
| Hand over to the other agent | Commit the work, then the other agent goes on with the same branch |

### Development Environment

--8<-- "README.md:environment"

## Version Control

<br/>

The repository has the **same folders** as `~/workspace` on the server, and the installation copies them.

**Target**

| Folder | Git | If it is deleted |
|---|---|---|
| `target_projects/<name>/` | Its own repository | Clone it again |
| `target_projects/patch/` | No | The server writes the pages again from `result/`, with the next patch |
| `target_dockers/` | `target.esp32`, `target.arm`, and `host.tools` in this repository | Put your own Dockerfiles into the repository of the project, and copy them |
| `target_tools/` | No, too large | Install the cross compilers again. **Back up the `.toml` files** |
| `target_reference/` | No, the files belong to other companies | `lnxdev-cli install boards` downloads them again |

**MCP**

| Folder | Git | If it is deleted |
|---|---|---|
| **`mcp/pipeline_runner/`, `mcp/pytest/`** | **A local repository** in `mcp/`, without a remote | Lost without a backup |
| `mcp/configs/` | No, internal details | Lost without a backup |
| `mcp/tools/` | No, too large | Install the programs again |
| `mcp/main_mcp/`, `mcp/sub_mcp/` | No | Created again; only the history of the local LLM is lost |

**Results**

| Folder | Git | If it is deleted |
|---|---|---|
| `result/` | No | Old results are lost |

!!! warning "Git contents: keep internal details out"
    `mcp/configs/` describes internal equipment, and logs can contain internal details. Never push the repository in `mcp/` to a public place.

!!! tip "Repository backup: copy it and `mcp/configs/` elsewhere"
    A local repository is on the same disk. Copy it, and `mcp/configs/`, to another place from time to time.

Pipelines and tests are your work, so keep their history. Create the repository once. It leaves out the other folders:

```bash
cd ~/workspace/mcp
git init
printf '%s\n' /configs/ /tools/ /main_mcp/ /sub_mcp/ > .gitignore
git add . && git commit -m "chore: start the history of the pipelines and tests"
```

!!! success "Next"
    Choose how the source is built: [Toolchains](toolchains.md).
