# Workspace Structure

<br/>

!!! abstract "Workspace Structure"
    The folders on the development server: your project, everything that automates the boards, and the results. What is where, who fills it, and what to back up.
    [Environment Verification](environment-verification.md) · [Development Servers](development-servers.md) · [Configuration](specification/configuration.md)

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
target_tools = "{workspace}/target_tools"
result = "{workspace}/result"
mcp = "{workspace}/mcp"
programs = "~/.local/bin"

```

A pipeline or `CI_ID` then has `directory = "{project}"`, which is also the default. Another project is `directory = "{target_projects}/<name>"`.

| Name | Keeps |
|---|---|
| **`target_projects`** | [All projects](#several-projects) for the target boards, and their patches in `patch/` |
| **`project`** | The one that is built if nothing else is said. It must be a folder in `target_projects` |
| **`target_tools`** | The [cross compilers](toolchains.md) for the target boards, such as ESP-IDF, and `<PROJECT>.toml` with the paths of those that a project uses. All other programs are in `mcp/tools` |
| `result` | Reports, logs, captures, and drafts of all jobs |
| `mcp` | Settings, pipelines, tools, tests, and the [files of the running MCPs](#files-of-each-mcp) |
| `programs` | The installed commands, such as `lnxdev-pytest` |

`target_dockers/` and `target_reference/` have no name here: they are always in the workspace, beside `target_projects/`. `mcp/tools` has **only tools**: what runs on a board is in `target_projects`.

You can add names. They work in `lock_dir`, `result_dir`, `pipelines_dir`, `output_dir`, and the `directory` and each `command` of a pipeline, also in `mcp/pipeline_runner/`. A name can use the names above it.

!!! tip "Rename a folder"
    Wait until no job runs, rename the folder, and change its line in `[folders]`. The next run uses it. Only after a change of `lock_dir`, restart the Main MCP.

## Several Projects

<br/>

Each target has its own firmware or application, so each one is a project of its own:

```text
~/workspace/target_projects/
├── hello/                  # the example firmware for the virtual board BD-Sim-1
├── esp32/                  # the firmware of BD-ESP32, BD-ESP32-S3, and BD-Sim-ESP32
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

2. **Name its cross compiler** in `target_tools/my-esp32.toml`, which step 1 has made, see [Toolchains](toolchains.md#add-your-own).

3. **Give it a `CI_ID`** in `mcp/pipeline_runner/ci_cd_ids.toml`, see [Define a CI_ID](pipeline/ci-cd-ct.md#define-a-ci_id):

    ```toml
    [CI-APP-001]
    description = "My firmware"
    directory = "{target_projects}/my-esp32"
    steps = ["build make"]
    ```

4. **Work on it.** An agent reserves only this project, with `lock_device("my-esp32")`. The others go on.

| Question | Answer |
|---|---|
| Can two projects be built at the same time? | **Yes.** Only builds in the same project wait for each other |
| To which project does a `BUG_ID` belong? | To the one that the failed job has built. An agent can name another one with `project` of `report_bug` |
| Where are the results? | Still in `result/<BOARD_ID>/`: they belong to the board, and name the commit of the source |
| Is `patch/` in Git? | Not by itself: it is not in the repositories of the projects. The [commit message](code-modification/patch-management.md#where-it-is-kept) names the `PATCH_ID` |
| Can one project be for several boards? | **Yes**, such as `esp32`: each board has a `CI_ID` with a build folder of its own |
| Which name is not possible? | `patch` |

!!! info "A server from before this version"
    It has one project, such as `~/workspace/project-main`, with its patches in `patches/`, and keeps working. An update does not move it. To change it, wait until no job runs:

    | Order | What | How |
    |---|---|---|
    | 1 | Keep the old settings | `cp server.toml server.toml.before` in `mcp/configs` |
    | 2 | The project | Move `project-main` to `target_projects/<name>`, and the files of its `patches/` to `target_projects/patch/<name>` |
    | 3 | Its settings | Set `target_projects`, `project`, and `target_tools` in `[folders]`, as [above](#folder-names) |
    | 4 | ESP-IDF, if it is in `mcp/tools` | Move `esp-idf` and `esp-idf-tools` to `target_tools`. Delete `esp-idf-tools/python_env`, and `idf.py`, `esptool`, `openocd-esp32`, `qemu-system-xtensa`, and `xtensa-esp32-elf-gdb` in `mcp/tools`: they have the old paths |
    | 5 | The new files | `Host Setup-2: Install on Server`. It adds `esp32` and `target_tools/<PROJECT>.toml` |
    | 6 | ESP-IDF again | `lnxdev-cli install esp-idf` makes what step 4 has deleted |
    | 7 | What is no tool, but was in `mcp/tools` until v0.21.0 | Nothing: step 5 moves `boards` to `target_reference`, and `wifisniffer` and `linux-arm64` to `target_projects` |
    | 8 | Labels on GitHub, if you use issues | Rename them once, see [Earlier Names](tools/github-issue-driven-workflow.md#labels) |

#### Server to GitHub

!!! info "An option, not needed"
    For the Git of your **target project**. Only if the **server itself** pushes it, for example when the local LLM commits at night. Results and issues use the [token](github-docker-setup.md#github-token), and you can push from your PC.

??? note "Option 1: an own key of the server"
    It works without you, and reaches only this one repository.

    1. Run the task `Remote Setup Option: GitHub SSH Key` in VS Code Remote (Linux server), or the script. It asks for the Git name and email if they are missing, and shows a public key.

        ```bash
        bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_ssh.sh ~/workspace/target_projects/my-esp32
        ```

    2. Add the key on the GitHub page that it names, and turn on **Allow write access**.
    3. Press Enter. The script checks that the server can push.

??? note "Option 2: share the GitHub SSH key of your PC"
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
| `sub_mcp/docker/` | [Docker MCP](tools/docker-mcp.md) | `log.txt`: each build in Docker with its time, and when Docker has stopped | Yes |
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
| `target_dockers/` | `target.esp32`, `target.arm`, and `host.tools` in this repository | Put your own Dockerfiles into the repository of the project, and copy them |
| `target_tools/` | No, too large | Install the cross compilers again. **Back up the `.toml` files** |
| `target_reference/` | No, the files belong to other companies | `lnxdev-cli install boards` downloads them again |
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

## Work in the Workspace

<br/>

The repository has the **same folders** as `~/workspace` on the server, and the installation copies them:

| Folder | In the repository | On the server |
|---|---|---|
| **`target_projects/`** | `hello` and `esp32`, the examples | A copy, your own projects, and `patch/` |
| **`target_dockers/`** | `target.esp32`, `target.arm`, and `host.tools` | A copy, and the [Dockerfile](toolchains.md#build-in-docker) of your projects |
| **`target_tools/`** | `hello.toml` and `esp32.toml` | A copy, and the cross compilers |
| **`target_reference/`** | A list | The reference boards, after `lnxdev-cli install boards` |
| `mcp/configs/` | Defaults, which work with a virtual board | Your own [settings files](specification/configuration.md#settings-files) |
| `mcp/pipeline_runner/`, `mcp/pytest/` | What all servers can use | A copy, and your own files |
| `mcp/tools/` | A list | The programs |
| `mcp/main_mcp/`, `mcp/sub_mcp/` | The source | Files of the running MCPs |
| `mcp/unittest/` with the tests of the MCPs themselves, `scripts/`, `docs/` | **Only here** | - |

!!! note "Same names, other files"
    The Python source in `mcp/main_mcp/`, `mcp/sub_mcp/`, and `mcp/pipeline_runner/` is not copied into the workspace. The installation puts it into `~/.local`.

!!! note "Two kinds of tests"
    `mcp/pytest/` tests your **boards** and runs in pipelines on the server. `mcp/unittest/` tests the **MCPs** and runs only here, before an installation.

#### Example Settings

The repository has complete settings for typical servers, so a new server does not start with empty files. The installation copies them to `mcp/configs/examples/`.

| Example | Boards | Instruments | Pipelines | Tried with real hardware |
|---|---|---|---|---|
| `Sim-Boards` | `BD-Sim-1`, `BD-Sim-ESP32`, `BD-Sim-Linux` | - | `PL-hello`, `PL-Sim-ESP32`, `PL-Sim-Linux` | Needs none |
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
    An example is for a **new** kind of server. To bring back a server that you had before, take its [saved settings](tests/all-servers.md#saved-settings).

### Skills for AI Agents

Claude Code and Codex know **how to make the files of the workspace** from skills: a skill is a file `SKILL.md` with the steps and the rules for one kind of work. So you can ask *"Add my new board"* or *"Make a pipeline for it"* without explaining the files, and the result always has the same format.

| Skill | Text | For |
|---|---|---|
| **`use-mcp`** | `mcp/SKILL.md` | The [MCP tools](tools/overview.md): which one for what, and how to lock a board |
| **`make-configs`** | `mcp/configs/SKILL.md` | The [settings files](#example-settings) of boards, debug probes, instruments, and the server |
| **`make-pipeline`** | `mcp/pipeline_runner/SKILL.md` | A [pipeline](tools/pipeline-runner.md): its settings, steps, and `README.md`, with a template for each |
| **`make-test`** | `mcp/pytest/SKILL.md` | A [test](pytest-framework.md) with its `CT_ID` or `DV_ID` |
| **`make-project`** | `target_projects/SKILL.md` | The [source of a board](#several-projects) |
| **`make-toolchain`** | `target_tools/SKILL.md` | A [cross compiler](toolchains.md#add-your-own) |
| **`make-docker`** | `target_dockers/SKILL.md` | A [Dockerfile](toolchains.md#build-in-docker) for a project |
| **`use-reference`** | `target_reference/SKILL.md` | A [design of another company](hardware/pcb-layout-drc.md#reference-board-of-ti) |
| **`write-docs`** | `docs/SKILL.md`, only in the repository | A page of this site |

The installation copies all others to the server. `.claude/skills/<name>/SKILL.md` lets Claude Code find them, `.agents/skills/<name>/SKILL.md` Codex, and the section *Skills* of `AGENTS.md` tells both agents when to read them.

!!! info "README.md or SKILL.md?"
    | File | Says | Mainly for |
    |---|---|---|
    | `README.md` | **What** a folder is, and what is in it | People |
    | `SKILL.md` | **How** to make or use something there, in short steps | AI agents |

!!! note "One text"
    The two files for the agents have only the name, the description, and the way to the text. Change only the text in the table; a test checks that name and description are the same in all three.

### Automate a Board

Everything that belongs to a board has **the same name** after its [two letters](id-structure.md#all-ids), for example the board `BD-ESP32` and its pipeline `PL-ESP32`. So you see at once what belongs together, and a new board is a copy with another name.

??? info "Where the name is set"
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
| 1 | Project of the board | `target_projects/<name>/` |
| 2 | Cross compiler; other programs | [`target_tools/`](toolchains.md#add-your-own); `mcp/tools/` |
| 3 | UART, SSH, GDB, and power of the board | `[devices.BD-<name>]` in `mcp/configs/devices.toml`, see [Device Locks](tools/device-locks.md#register-devices) |
| 4 | Debug probe: an [OpenOCD configuration](development/serial-gdb-crash.md#openocd) | `mcp/configs/BD-<name>.cfg`, and `openocd = "BD-<name>.cfg"` in `devices.toml` |
| 5 | Instruments, and their combination with interfaces | `mcp/pytest/test_equipments/`, `mcp/pytest/fixtures/` |
| **6** | **Build, flash, and test** | `mcp/pipeline_runner/PL-<name>/`, with `PL-<name>.toml` and `PL-<name>.sh`, see [Pipeline Runner](tools/pipeline-runner.md#configure) |
| 7 | Tests in Python, if texts and limits are not enough | `mcp/pytest/test_cases/`, see [Pytest](pytest-framework.md) and [Fixtures](test-framework/fixtures.md#add-your-own) |
| 8 | Run it and read the report | `run_pipeline("PL-<name>")`, then `result/<BOARD_ID>/<RUN_ID>/` |

The log of its Target Board MCP is in `mcp/sub_mcp/boards/BD-<name>/`.

!!! note "Not automatic yet"
    Programs directly in `mcp/tools/` are found. For a [cross compiler](toolchains.md#add-your-own) of your own, write its path into `target_tools/<PROJECT>.toml`. OpenOCD starts by itself for a board with `openocd` in `devices.toml`.

#### Take Turns

<br/>

| Step | Command |
|---|---|
| Check that nobody is working | `git status` shows no changes |
| **Start a task** | `git switch -c feat/uart-timeout origin/main` |
| Hand over to the other agent | Commit the work, then the other agent goes on with the same branch |

!!! tip "Update the installation"
    Run `scripts/install_server.py` again with the new version of the repository.

!!! warning "Only one agent at a time in each project"
    Reserve it first with `lock_device("hello")`: the Main MCP then refuses every build, flash, and patch of others there, also from a command or a GitHub issue. It cannot stop an agent that edits files without asking, so do not let Claude Code and Codex change the same project at the same time.

!!! tip "Why a separate server folder"
    An agent can change the source without breaking the server that it is using.

#### Development Environment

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

#### What a Process Name Tells You

A process name has up to three parts, for example `lnxdev-sub_mcp_boards BD-<name>`:

| Part | Example | Meaning |
|---|---|---|
| **Prefix** | `lnxdev-` | Short for *Linux development*. Every program of this server has it, so you can tell it apart from all others |
| **Program** | `sub_mcp_boards` | What it does. `main_mcp` is the Main MCP, `agent_mcp` the connection of an agent, and `sub_mcp_...` a Sub MCP |
| Device | `BD-<name>` | Only if the program works for one board or instrument: its [name in the settings](#automate-a-board) |

There are two groups:

| Group | Who starts it | Do you type it? |
|---|---|---|
| **[Commands](specification/cli-commands.md#one-command)** | You, an AI agent, `cron`, or `systemd` | Yes |
| [Sub MCPs](#sub-mcps) | The Main MCP | No, you only see it in `ps` and `htop` |

!!! tip "One name for one program"
    The command and the process have the same name. **Select a process name in the tables to open its page.**

#### Sub MCPs

The Main MCP starts them, so you never type their names. The part after `sub_mcp_` is the folder of the source.

| Process name | Sub MCP | Source in `mcp/sub_mcp/` | Runs |
|---|---|---|---|
| **[`lnxdev-sub_mcp_boards BD-<name>`](tools/sub-mcp.md#target-board-mcp)** | Target Board MCP, one for each board | `boards/` | While the board is reserved |
| **[`lnxdev-sub_mcp_equipment <name>`](tools/sub-mcp.md#equipment-mcp)** | Equipment MCP, one for each instrument | `equipment/` | While the instrument is reserved |
| [`lnxdev-sub_mcp_build`](tools/sub-mcp.md#build-mcp) | Build MCP | `build/` | From its first job on |
| [`lnxdev-sub_mcp_profiling`](tools/sub-mcp.md#profiling-mcp) | Profiling MCP | `profiling/` | From its first job on |
| [`lnxdev-sub_mcp_docker`](tools/docker-mcp.md) | Docker MCP | `docker/` | Always, when Docker is installed |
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

!!! success "Next"
    Choose how the source is built: [Toolchains](toolchains.md).
