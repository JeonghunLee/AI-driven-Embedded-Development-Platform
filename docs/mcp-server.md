# Setup Linux Server

<br/>

!!! abstract "Setup Linux Server"
    Install the MCP server on the Linux development server, then the programs of the tests, and register the server with **Claude Code** or **Codex**.
    [Setup Tasks](#setup-tasks) · [Check](#check-the-installation) · [Install Tools](#install-tools) · [Connect an Agent](#connect-an-agent) · [SSH Keys](#ssh-keys)
    Next: [Setup GitHub](github-setup.md) · [Check Workspace](workspace.md)

```mermaid
flowchart LR
    AGENT["AI Agent <br/> Claude Code / Codex"] -->|STDIO| SSH["SSH"]
    SSH --> SERVER["MCP Server <br/> lnxdev-agent_mcp"]
    SERVER --> DEV["Boards and <br/> equipment"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class AGENT entry
    class SSH,DEV result
    class SERVER focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **STDIO** | The agent talks to the MCP server through its input and output, so no port is open |
    | **SSH** | The only way of an agent to the server, also if both are on the same PC |

!!! info "What comes after this page"
    | Order | Page | Needed |
    |---|---|---|
    | 1 | **Setup Linux Server**: the server, its workspace, the [programs of the tests](#install-tools), and the AI agent | Always |
    | 2 | [Setup GitHub](github-setup.md): tests from issues, and results on this site | Optional |
    | 3 | [Check Workspace](workspace.md): check everything, then connect your boards | Always |

## VS Code Tasks

<br/>

A **VS Code Task** is a command that you start from a menu instead of typing it: select **Terminal > Run Task**, and select its name. It asks for what it needs, and can run again without harm. **The window decides where it runs**, and each window shows only its own tasks:

| Tasks | Runs on | Open this folder in VS Code | Source of the tasks |
|---|---|---|---|
| `Setup-1: Copy SSH Key`, `Setup-2: Install on Server`, `Test`, `Firmware`, and `Mkdocs` | Your computer | This repository | `.vscode/tasks.json` |
| `Setup-1: Checklist`, `Setup-2: Install Missing Tools`, `Main MCP`, `CLI`, `Project`, `Results`, and `Patch` | The Linux server | `~/workspace` on the server, with **Remote-SSH: Connect to Host** | `scripts/server_tasks.json`; the installation writes it into `~/workspace/.vscode/tasks.json` |

**Each window counts its Setup Tasks from 1.** Do both on your PC first: only then the server has its window and its tasks.

**You need the window on the server only sometimes.** The AI agent runs on your PC, and sends its commands to the server through SSH by itself:

| You want to | Window on the server |
|---|---|
| Build, flash, test, and analyze logs | No: ask the AI agent on your PC |
| Install or update the server | No: `Setup-2: Install on Server` on your PC |
| Read results | No: on this site if they are [published](tests/index.md), otherwise ask the AI agent |
| Install tools, or give permissions, later | **Yes**: `Setup-2: Install Missing Tools` |
| Click a test and run it | **Yes**: the [Testing view](#tests-in-the-testing-view) |
| Stop a board or a test at a line of its source | **Yes**: [Run and Debug](#run-and-debug) |
| Send older results to GitHub | **Yes**: `Results: Publish` |
| Approve a patch, which only you can do | **Yes**: `Patch: Approve` |
| Look at files of the server, or change them yourself | Useful |

Instead of the window, `ssh dev-server` in a terminal and [`lnxdev-cli`](specification/cli.md) do the same.

| Group | Tasks | What for | When |
|---|---|---|---|
| **[Setup Tasks](#setup-tasks)** | `Setup-1: ...` and `Setup-2: ...`, first on your PC, then on the server | Install the server, then [check it](#check-the-installation) | Once, and again for an update |
| [Server Tasks](#server-tasks) | `CLI: ...`, `Main MCP: ...`, `Project: ...`, `Results: ...`, `Patch: ...` | Use the installed server | Every day |
| [Documentation Tasks](#documentation-tasks) | `Mkdocs: ...` | Read and check this site | When you read or write pages |
| [Development Tasks](#development-tasks) | `Test: ...`, `Firmware: ...` | Change the source of this server | Only for developers |

!!! info "Blog, in Korean: VS Code"
    | Post | Topic |
    |---|---|
    | [Visual Studio Code](https://ahyuo79.blogspot.com/2020/02/visual-studio-code.html) | Basics and shortcuts |
    | [VS Code Extension](https://ahyuo79.blogspot.com/2022/09/vs-code-extension.html) | Extensions |
    | [VS Code 설정 및 Debug](https://ahyuo79.blogspot.com/2020/06/vs-code-debug.html) | Debug a C program |
    | [VS Code Git 사용법 및 Merge](https://ahyuo79.blogspot.com/2022/03/vs-code-git-merge.html) | Git and merge in VS Code |

    All posts: [IDE-VS Code](https://ahyuo79.blogspot.com/search/label/IDE-VS%20Code)

### Setup Tasks

They install the server. The whole way, from the installation to the check:

```mermaid
flowchart LR
    subgraph PC["VS Code window on your PC"]
        K["1. Copy <br/> SSH key"] --> I["2. INSTALL <br/> server and tools"]
        I --> C["3. Connect <br/> the AI agent"]
    end
    subgraph SRV["VS Code window on the server"]
        S["4. Status"] --> T["5. Board <br/> test"]
        T --> P["6. Pipeline"]
    end
    C --> S

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class K,C entry
    class I focus
    class S,T,P result
    style PC fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style SRV fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
```

Run them in the VS Code window **on your PC**, in this order:

| Order | Task | What it does | It asks for |
|---|---|---|---|
| **1** | `Setup-1: Copy SSH Key` | Lets your PC log in to the server without a password | The server, and its password once |
| **2** | **`Setup-2: Install on Server`** | Installs the server and the [workspace](workspace.md), and starts the Main MCP. Then it **installs the missing tools** | The server, [which tools](#a-way-of-its-own), and the password of the server for packages |
| **3** | No task: [connect an agent](#connect-an-agent) in a terminal | Registers `lnxdev` with Claude Code or Codex | - |

**What to type as the server:**

| Your server | Type |
|---|---|
| A Linux computer | `user@IP`, with the account and the IP address of the **server** |
| WSL on this PC | `user@127.0.0.1`. On Windows, the tasks also take the Wi-Fi or LAN address of your PC, and use `127.0.0.1` instead |
| Has a name in `~/.ssh/config` | The name, such as [`dev-server`](#the-name-dev-server) |

If `Setup-1` does not ask for a password, your key is already on the server.

!!! info "The server is a Linux server"
    The installation goes only through SSH, to a Linux computer with Ubuntu. For a trial without one, Ubuntu in WSL also works if it has an [SSH server](#connect-an-agent), and is installed in the same way. WSL has limits that a real server does not have, for example with USB: **read the [limits of WSL](why-linux.md#limits-of-wsl) first**.

Three more Setup Tasks are only for special cases:

| Task | Only if | Run it in |
|---|---|---|
| `Setup: GitHub SSH Key` | The local LLM commits and pushes, see [Server to GitHub](#server-to-github) | Window on the server |
| `Setup: Attach USB to WSL` | The server is WSL on this PC. After each restart it gives [your USB devices](why-linux.md#commands-that-only-wsl-needs) to WSL | Window on your PC, Windows |
| `Setup: Install venv on this` | You change the source of this server. It creates `.venv` and runs the tests; it does **not** install the server. On Windows it only creates `.venv`, for the documents | Linux, WSL, or Windows |

### The Name dev-server

`dev-server` is **not a real computer name**. It is a short name for the address of your server, and only your PC knows it. You choose it yourself, in the file `~/.ssh/config` on your PC:

```text
Host dev-server
    HostName 192.0.2.10              # IP address of the server; 127.0.0.1 for WSL on this PC
    User your-account                # your account on the server
    IdentityFile ~/.ssh/id_ed25519   # your private key, which stays on your PC
    IdentitiesOnly yes               # use only this key, if you have several
```

Then `ssh dev-server` is the same as `ssh your-account@192.0.2.10`.

| Why a name | |
|---|---|
| **One place to change** | If the server gets another address, change only `HostName`. VS Code, Claude Code, and Codex stay as they are |
| **Nothing private in a repository** | A file such as `.codex/config.toml` then has neither the address nor the account |

`Setup-1` and `Setup-2` also work without it, with `user@IP`. [Connect an Agent](#connect-an-agent) uses the name. On another PC, write it into the `~/.ssh/config` there as well.

### Check the Installation

First look at the output of step 2. Before the question about the tools, it must have `The Main MCP is running` and `Ready.`

Then open a second VS Code window **on the server**, with **Remote-SSH: Connect to Host**, and open the folder `~/workspace` there. The installation has put all tasks of the server into it, so you need no copy of this repository. Run these tasks:

| Order | Check | Task | You should see |
|---|---|---|---|
| **4** | **The Main MCP runs** | `CLI: Status` | `The Main MCP is running`, and `idle` for your boards |
| **5** | A test works, without hardware | `CLI: Run` with `CT-UART-001` | `0 of 1 runs failed` |
| **6** | A whole pipeline works | `CLI: Run` with `PL-hello` | `passed` for every step; needs the tools of the [Virtual Board](tools/virtual-board.md) |
| **7** | The agent is connected | No task: `claude mcp list` on your PC | `lnxdev` with `Connected` |

| You see | Cause | What to do |
|---|---|---|
| `Permission denied` in step 2 | The key is not on the server | Run `Setup-1: Copy SSH Key` again |
| `Connection timed out` | The address is wrong, or the server has no SSH server there | Type `user@IP` of the **server**; for WSL on this PC `user@127.0.0.1` |
| `cannot run here` in `CLI: List` | The board of this pipeline is not in the settings | [Describe the board](workspace-structure.md#automate-a-board), or take the [settings that you had](#install-again) |
| `openocd-esp32`, `esptool`, or `qemu-system-xtensa` is not installed | ESP-IDF brings them, and it is optional | `Setup-2: Install Missing Tools`, or `lnxdev-cli install esp-idf` |
| `Python 3.11 or later with venv is required` | It is missing on the server | `sudo apt install python3 python3-venv` on the server |
| `FAILED, the reason is above the list` | A tool could not be installed; the others are | Read the message of its command above the list, then run `Setup-2: Install Missing Tools` again, and choose only this one |
| A permission is missing, such as for `get_kernel_log`, `perf`, or `tcpdump` | Ubuntu allows it only for administrators | Choose its number in `Setup-2: Install Missing Tools`, see [Permissions](#permissions) |
| The Main MCP does not run | The service has stopped | `Main MCP: Log` shows why, then `Main MCP: Restart` |
| `error` for a board or an instrument | The cable or a program is missing; the reason is in the same line | Connect or install it, then `CLI: Status` again |
| `lnxdev` is missing or not connected | The agent is not registered, or uses an old path | [Connect an Agent](#connect-an-agent) again, and start a new conversation |

**What needs what:** a new installation has only the virtual board `BD-Sim-1`.

| You want to use | Also needed |
|---|---|
| `PL-hello`, and tests with `mock` | Nothing more |
| A real ESP32 | ESP-IDF, and the board in `devices.toml` |
| An instrument, such as the Analog Discovery 2 | Its programs, and its file `pytest.test_equipments.<name>.toml` |
| **Tests from GitHub issues** | The GitHub MCP, a [token](github-setup.md#token), and `[issues]` in `server.toml`, see [Setup GitHub](github-setup.md) |
| Results on the public site | `[db_branch]` in `server.toml`, see [Result Site](github-setup.md#result-site) |

!!! tip "More checks"
    The folders, the settings, and what to ask the agent are in [Check Workspace](workspace.md).

!!! info "Blog, in Korean: Services with systemd"
    | Post | Topic |
    |---|---|
    | [systemctl 사용법 과 networkctl/timedatectl 설정 및 그외설정](https://ahyuo79.blogspot.com/2017/03/systemctl.html) | `systemctl`: start, stop, and check a service |
    | [systemd 의 logrotate 분석 과 Timer 사용법](https://ahyuo79.blogspot.com/2020/08/systemd-logrotate-timer.html) | Timers of systemd, and `logrotate` |
    | [dmesg 와 systemd-analyze 비교](https://ahyuo79.blogspot.com/2017/04/systemd-analyze.html) | How long each service needs at the start |

    All posts: [Linux-init/systemd](https://ahyuo79.blogspot.com/search/label/Linux-init%2Fsystemd)

### Server Tasks

They use the installed server. Run them in the window **on the server**, in which `~/workspace` is open. The installation writes them into `~/workspace/.vscode/tasks.json`, and updates them until you change this file yourself:

| Task | What it does | Terminal |
|---|---|---|
| **`Local LLM: Check`** | [Does the graphics card calculate](tools/local-llm.md#check-local-llm), and if not, why? | `lnxdev-cli model --check` |
| `Local LLM: Fix GPU` | The same, and asks before it removes the cause with `sudo` | `lnxdev-cli model --fix` |
| `Local LLM: Recommend Model`, `Local LLM: Compare Models` | Checks Ollama and the graphics card, and [recommends a model](tools/local-llm.md#which-model) | `lnxdev-cli model`, `lnxdev-cli model --try` |
| **`CLI: Status`** | Shows what is in use, by whom, and what has an error | `lnxdev-cli status` |
| `Main MCP: Restart` | Restarts the Main MCP, for example after a change of `lock_dir`. It refuses while a job uses something | `lnxdev-cli server restart` |
| `Main MCP: Log` | Only shows the last 50 messages of the Main MCP. It starts nothing: the Main MCP starts by itself with the server | `lnxdev-cli server log` |
| `CLI: List` | Shows all [pipelines](tools/pipeline.md) with their steps, `CI_ID`s, `CD_ID`s, [tests](pytest_framework.md), and your own groups | `lnxdev-cli list` |
| **`CLI: Run`** | Asks for an ID and the number of runs, and runs it. Tests run without hardware (`mock`). At the end it asks whether to [show the result on GitHub](tests/index.md#send-a-result-later) | `lnxdev-cli run PL-hello` |
| `Project: Build hello` | Builds the example firmware. [Run and Debug](vscode-debug.md) starts it by itself | `lnxdev-cli use hello make` |
| `Project: State`, `Create Git`, `Clone from GitHub` | Shows which of your [projects](workspace-structure.md#several-projects) are in Git, puts one there, or [gets another one](specification/cli.md#lnxdev-cli-project) | `lnxdev-cli project` |
| `Project: Source Changes`, `Changes in a Build` | Shows [what is changed](code-modification/source-changes.md) in the source of a project now, or in a build | `lnxdev-cli patch changes` |
| `Results: Not on GitHub` | Shows which results are only on this server | `lnxdev-cli publish` |
| **`Results: Publish`** | Shows the same list with numbers, and [sends those](tests/index.md#send-a-result-later) that you choose | `lnxdev-cli publish --choose` |
| `Patch: List`, `Approve` | Shows the [patches](code-modification/patch.md) that wait, and approves one | `lnxdev-cli patch list` |

`CLI: Run` is a command, so it [comes last](tools/device-locks.md#commands-come-last): it stops when an AI agent or a GitHub issue needs its board. If the board is in use, it says [by whom and since when](specification/cli.md#if-something-is-in-use).

### Run and Debug

The installation also writes a menu for **Run and Debug**: press ++f5++ to stop a test, a virtual board, or a real board at a line of its source. The page [Debug in VS Code](vscode-debug.md) shows it, and the [extensions](vscode-debug.md#extensions) that the window needs.

### Tests in the Testing View

The installation also writes `~/workspace/.vscode/settings.json`. In the window **on the server**, the flask symbol (**Testing**) then shows all [tests of the boards](pytest_framework.md), and a click runs one, a file, or all of them:

| Question | Answer |
|---|---|
| **What do I need?** | The extension **Python** of Microsoft, installed on the server: `Install in SSH: dev-server` |
| Which Python? | That of the installed server, `~/.local/share/lnxdev-mcp/bin/python`. Nothing else has to be installed |
| With real hardware? | No, all tests run as `mock`. For `hil`, ask the AI agent, or use a [GitHub issue](tools/repeat-tests.md) |
| Where is the result? | In `~/workspace/result` with a `RUN_ID`, as after every other run |
| **How does it get to GitHub?** | VS Code gives pytest no terminal, so nobody can answer a question there. **Python Test Log** in **Output** shows the `RUN_ID`; send it with the task `Results: Publish` |

!!! tip "The view is empty"
    Select **Refresh Tests** at the top of the view, or reload the window. If you have a `settings.json` of your own, the installation keeps it: copy the lines from `scripts/server_settings.json` of this repository.

### Documentation Tasks

Run them in any window, also on Windows. They need the packages of `requirements.txt` in `.venv`:

| Task | What it does |
|---|---|
| **`Mkdocs: Serve 8000`** | Shows this site with the [test results](tests/index.md) on <http://127.0.0.1:8000>, and shows every change at once |
| `Mkdocs: Build Strict` | Builds the site and fails on warnings, before a commit |

### Development Tasks

Run them on Linux or WSL, after `Setup: Install venv on this`:

| Task | What it does |
|---|---|
| `Test: Pytest` | Tests the source of this server |
| `Firmware: Build Examples` | Builds `hello.elf` and `crash.elf` in `target_projects/hello` |

## Install from the Repository

<br/>

The same installation in a terminal, without VS Code. You clone this repository to your PC, and it installs the server from there. The server gets the programs and the [workspace](workspace.md), but no source.

!!! warning "Requirements"
    | Computer | Needs |
    |---|---|
    | Your PC | Python 3.11 or later, Git, and SSH |
    | Linux server | Python 3.11 or later with its `venv` module, and access to the Python package index. On Ubuntu: `sudo apt install python3 python3-venv` |

1. Clone the repository on your PC.

    ```bash
    git clone https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform.git
    cd AI-driven-Embedded-Development-Platform
    ```

2. Let your PC log in to the server without a password, see [PC to Server](#pc-to-server).

3. Install on the server. [`dev-server`](#the-name-dev-server) is its name in `~/.ssh/config`; `user@IP` also works. In a terminal, it then asks which [missing tools](#install-tools) to install.

    === "SSH"

        ```bash
        python scripts/install_server.py dev-server
        ```

    === "This Linux computer"

        ```bash
        python3 scripts/install_server.py --local
        ```

4. Describe your boards on the server in `~/workspace/mcp/configs/devices.toml`, see [Device Locks](tools/device-locks.md#register-devices). A virtual board and the pipeline `PL-hello` are already there. For an ESP32, a board with Linux, or a bench, start with the [example settings](workspace-structure.md#example-settings). For a server that had settings before, take its [saved settings](tests/remote-server.md#saved-settings).

| The script | On the server |
|---|---|
| Installs the server | In `~/.local/share/lnxdev-mcp`, with its commands in `~/.local/bin` |
| Creates the workspace | With the example firmware `hello` and `esp32` in `target_projects/`, and the files of `mcp/` in this repository. An update replaces only files that nobody has changed on the server |
| Writes `.vscode/` of the workspace | Four files: the [tasks](#server-tasks), the [Testing view](#tests-in-the-testing-view), [Run and Debug](#run-and-debug), and the [extensions](vscode-debug.md#extensions). A file that you have changed is kept |
| Creates `devices.toml` and `server.toml` | Only if there is no `devices.toml`; `~/.config/lnxdev-mcp/devices.toml` is a link to it. If you have deleted the workspace, both are made again |
| **Starts the Main MCP** | As the service `lnxdev-main_mcp` of your account; `systemd` restarts it when it is dead. With `--no-service` it is not started |

!!! tip "Update"
    Run the same command again. It installs your last commit, keeps your settings and every file that you have changed, and restarts the Main MCP. Boards in use stay with the processes that use them.

### Install Again

<br/>

To begin with a new workspace, **rename the old one instead of deleting it**. It is the only place of your settings and of all results that are not published:

```bash
mv ~/workspace ~/workspace_2        # on the server, while no test is running; take a name that does not exist yet
```

Then run `Setup-2: Install on Server`.

!!! warning "Reload the VS Code window of the server"
    A window that was open before still looks at the old folder: its files are those of `~/workspace_2`, and the **Testing** view stays empty. Press ++f1++, and select **Developer: Reload Window**.

Take from the old one what you need:

| What | After the new installation | To get it back |
|---|---|---|
| **GitHub token**, `~/.config/lnxdev-mcp/github-token` | **Still there**: it is [outside the workspace](github-setup.md#save-the-token) | Nothing to do |
| Packages of Ubuntu, the Digilent programs, and the permissions | Still there | Nothing to do |
| Cross compilers in `target_tools`, reference boards in `target_reference`, and tools in `mcp/tools` | Missing | Install them again, see [Install Tools](#install-tools) |
| Paths of your cross compilers, `target_tools/<PROJECT>.toml` | Only `hello.toml` and `esp32.toml` | Copy those of your own projects |
| Boards and instruments in `mcp/configs` | Only the examples | Copy `devices.toml` and `pytest.test_equipments.*.toml` from the old workspace, or take the [saved settings](tests/remote-server.md#saved-settings) |
| `mcp/configs/server.toml` | Default values | Compare, and take over only what you want |
| `result/`, and your sources in `target_projects/` | Empty, and the small example | They stay in the old workspace. Move the folders of your projects from there, or [clone them](specification/cli.md#lnxdev-cli-project) again |

!!! warning "Do not copy server.toml without reading it"
    It can switch on two things at once: `[issues]` with `hil = true` lets GitHub issues use your **real boards**, and `[db_branch]` **publishes results**. Look at both before you copy them.

!!! note "To develop the server"
    `bash scripts/setup.sh` creates a `.venv` in this repository on Linux or WSL and runs the tests. On Windows, `scripts/setup.ps1` creates it without the tests. The installed server does not need it.

## Install Tools

<br/>

The tests need programs on the server: debuggers, simulators, KiCad, drivers. **`Setup-2: Install on Server` already asks for the missing ones** at its end. Later, do it with the two tasks of the server. A few programs must be **downloaded by hand**, because their makers allow it only to people.

```mermaid
flowchart LR
    CHECK["CHECKLIST <br/> what is missing?"] --> AUTO["1. Automatic <br/> Ubuntu, KiCad, <br/> ESP-IDF, PCB tools"]
    CHECK --> HAND["2. Download by hand <br/> Digilent"]
    CHECK --> OWN["3. A way of its own <br/> Ollama"]
    CHECK --> PERM["4. Permission <br/> UART, tcpdump, perf"]
    HAND -->|file in Downloads| TASK["Setup-2: Install <br/> Missing Tools"]
    AUTO --> TASK
    TASK --> OK["Ready"]
    OWN & PERM -->|you type it| OK

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class CHECK focus
    class AUTO,TASK mcp
    class HAND,OWN,PERM entry
    class OK result
```

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Task** | An entry of the VS Code menu **Terminal → Run Task**. Each window shows only its own tasks: those of the server are in the window in which `~/workspace` of the server is open |
    | **Package** | A program that Ubuntu installs and updates itself |
    | **Repository** | A place where Ubuntu finds packages. KiCad has one of its own, because that of Ubuntu is too old |
    | **`.deb` file** | A package that you download as a file |

!!! question "Why is this important"
    A test needs its programs. If one is missing, the test fails or is skipped, and this looks like a problem of the board. The checklist shows it **before** you search in the wrong place.

### The Checklist

<br/>

Run them in the VS Code window **on the server**, in which `~/workspace` is open:

| Order | Task | What it does | Terminal |
|---|---|---|---|
| **1** | **`Setup-1: Checklist`** | Shows what is there and what is missing: programs, permissions, and [the devices in the settings](#settings-and-devices). It changes nothing | `lnxdev-cli config --check` |
| **2** | Your browser | [Download](#download-by-hand) the files that the checklist names, with their links; only with a Digilent device | - |
| **3** | **`Setup-2: Install Missing Tools`** | **Asks what to install**, and installs it: packages, downloaded files, ESP-IDF, PCB tools, Pandoc, and [permissions](#permissions). Packages, files, and permissions need your password | `lnxdev-cli config --check --install` |
| **4** | `Setup-1: Checklist` again | Shows what is left, such as [a way of its own](#a-way-of-its-own) | `lnxdev-cli config --check` |

!!! example "Screen: the checklist of a server"
    The programs, designs, and permissions of a server in WSL. Everything is installed. `usbmon` is not possible in WSL, `nsys` and `ncu` need an NVIDIA GPU that Linux can see, `cyclictest` waits for your [permission](#permissions), and `trace-cmd` and `bpftrace` work only for root. The colors were added for this page. The list goes on with [the devices](#settings-and-devices).

    ![Checklist with 61 entries in 17 groups: cyclictest, trace-cmd, and bpftrace have no permission, usbmon and the two for an NVIDIA GPU are not possible, all others are OK](imgs/setup_checklist.png)

    | On the screen | Meaning |
    |---|---|
    | First column | `[x]` ready, `[ ]` something to do, `[-]` not needed or not possible here |
    | **Name** | The program or permission. A name with `design`, such as `ESP32-S3 design`, means the files of a reference board. Without them, the tests of this board are skipped |
    | **State** | See the table below |
    | Last column | What you need it for. If you do not need this, you can leave it out |
    | **Below the list** | What is missing, divided into the same four kinds as this page |

!!! example "The end of the list, if something is missing"
    An example of a new server. Each part tells you what to do:

    ```text
    54 of 61 are ready or not needed.

    Automatic: the task "Setup-2: Install Missing Tools" in the window on the server, or lnxdev-cli config --check --install
      gdb ngspice kicad
      lnxdev-cli install esp-idf

    Download by hand in a browser, then start the same task:
      Adept Runtime     digilent.adept.runtime_*amd64.deb
                        https://digilent.com/reference/software/adept/runtime-previous-versions
      WaveForms SDK     digilent.waveforms_*amd64.deb
                        https://digilent.com/reference/software/waveforms/waveforms-3/previous-versions

    With a way of its own:
      ollama            See the page Local LLM of the documentation

    Permissions, which only you decide; the same task offers those with a command:
      tcpdump           sudo setcap cap_net_raw,cap_net_admin=eip "$(command -v tcpdump)"     # every user can then see all packets
    ```

#### Settings and Devices

The second part of the list compares the settings in `mcp/configs` with what is really connected, and looks whether the [cross compilers](toolchains.md) of each project are there. It opens no device.

!!! info "`BD-ESP32` is only an example"
    Every board in your settings is checked in the same way. Its name is `BD-<name>`. You choose it in `mcp/configs/devices.toml`, see [where the name is set](workspace-structure.md#automate-a-board):

    | Name | Meaning |
    |---|---|
    | **`BD-<name>`** | Any real board with UART, SSH, JTAG, or SWD, such as `BD-ESP32` or `BD-Linux` |
    | `BD-Sim-<name>` | A virtual board in QEMU, such as `BD-Sim-1` |

    Each connection of a board has its own line. To add your board, see [Example Settings](workspace-structure.md#example-settings).

The screens of this page come from a server with an ESP32:

```text
Instruments in the settings
  [x] digilent          Connected            Analog Discovery 2, 0403:6014
  [x] ft2232            Connected            FT2232H on ESP-Prog, 0403:6010
  [x] wifi-sniffer      Connected            ESP32-S3 that listens to the Wi-Fi of the board on ESP32-S3-DevKitC-1, 303a:4001

Boards in the settings
  [x] BD-Sim-1          No hardware needed   Virtual UART and GDB, QEMU
  [x] BD-ESP32          Connected            USB-UART, ft2232
  [x] BD-ESP32          Connected            USB-JTAG or SWD, ft2232
```

!!! example "Screen: the devices of a server"
    The end of the same list. Everything in the settings is connected, so tests with real hardware can start. One more USB device is connected, but not in the settings.

    ![Three instruments and the two real boards are connected, the three virtual boards need no hardware, and a CP2102N is not in the settings](imgs/setup_checklist_devices.png)

    | On the screen | Meaning |
    |---|---|
    | **Instruments in the settings** | The three USB devices are in the settings, and Linux sees them |
    | **Boards in the settings** | One line for each connection of each `BD-<name>`. Here `BD-ESP32` has a UART and a JTAG. Both use the `ft2232`, so without it both are `Not connected` |
    | `No hardware needed` | The virtual boards `BD-Sim-1`, `BD-Sim-ESP32`, and `BD-Sim-Linux` can be tested at once |
    | `Used as an instrument` | The `BD-ESP32-S3` is not tested: it is the `wifi-sniffer` |
    | **Connected, but new** | Linux sees a USB device that nobody has described. Here it is the second USB port of the ESP32-S3 board, with the chip CP2102N. The tests do not need it, so it can stay like this |
    | **Below the list** | What to do. If something is `Not connected`, also the commands for Windows that attach a device to WSL again |

| State | Meaning | What to do |
|---|---|---|
| `Connected` | It is in the settings, and Linux sees it | Nothing |
| `No hardware needed` | A virtual board | Nothing |
| `Found` | The folder of a [cross compiler](toolchains.md) that `target_tools/<PROJECT>.toml` names is there | Nothing |
| `Not installed` | The project `esp32` is there, but not ESP-IDF, or another compiler that belongs into `target_tools` | Nothing, if you do not build this project. Otherwise install it, such as with `lnxdev-cli install esp-idf` |
| **`Not connected`** | It is in the settings, but Linux does not see it | Check cable and power. In WSL, attach it again with `usbipd` |
| **`Not in the settings`** | It is connected, but nobody has described it | `lnxdev-cli config --write` |
| **`Wrong`** | A pipeline or an ID has a mistake, or the folder of a cross compiler does not exist | Correct the file that is named in the line |
| `Not checked` | Only a test can tell, such as a board with `ssh` | Run a test |

#### States of the Programs

<br/>

| State | Meaning | What to do |
|---|---|---|
| `OK` | It is there, and this account may use it, also if no device in the settings needs it yet | Nothing |
| **`MISSING`** | It is not installed | See below the list how to get it |
| **`NO PERMISSION`** | It is installed, but this account may not use it | Decide yourself: choose it by its number in `Setup-2: Install Missing Tools`, or type the command at the end of the list |
| `not needed` | It is not installed, and nothing in the settings uses it | Nothing. For the Digilent programs, the links are below the list |
| `not possible` | This server does not have what it needs, such as `usbmon` in the kernel of WSL, or an NVIDIA GPU for `nsys` | For `usbmon`, use a server with Linux and without WSL. For `nsys`, see [NVIDIA GPU Profilers](test-framework/profiler.md#nvidia-gpu-profilers) |

!!! warning "Permissions are never set automatically"
    Some of them let every user of the server see all network packets or USB transfers. So `Setup-2: Install Missing Tools` gives a permission only if you choose its number. Enter alone never does.

!!! danger "`usbmon` does not work in WSL"
    The kernel of WSL is built without it, and no installation changes this. The checklist shows `[-]` and `not possible`. To record USB transfers, use a computer with only Linux. All other tools of this page also work in WSL. See all [limits of WSL](why-linux.md#limits-of-wsl).

### Automatic

<br/>

`Setup-2: Install Missing Tools` installs all of these.

<!-- tools:automatic -->

| Group | Program | What you need it for | Package |
|---|---|---|---|
| **Linux Server** | `python3-venv` | Install this server and the PCB tools | `python3-venv` |
|  | `ssh` | Connection of the AI agents and to boards with Linux | `openssh-client` |
| **Source Control** | `git` | Versions of your source; in VS Code: Source Control | `git` |
| **GitHub** | `gh` | [Pull requests, and the state of the CI](github-setup.md#what-gh-is-for) | `gh` |
|  | `crontab` | [Look for new GitHub issues every 10 minutes](github-setup.md#start-by-itself) | `cron` |
| **Toolchains** | `gcc` | Build programs of the server | `gcc` |
|  | `g++` | Build FastCap, a PCB tool | `g++` |
|  | `cmake` | Build FastCap, a PCB tool | `cmake` |
|  | `make` | Build the source of a project | `make` |
|  | `arm-none-eabi-as` | Build the example firmware of the virtual board | `binutils-arm-none-eabi` |
| **Target Boards - Virtual Board** | `qemu-system-arm` | Virtual Cortex-M3 board | `qemu-system-arm` |
| **Hardware Verification - PCB** | `kicad-cli` | Check a design, and make the files for the factory | `kicad` from `ppa:kicad/kicad-10.0-releases` |
|  | `gerbv` | Check the files for the factory | `gerbv` |
|  | `ngspice` | Simulate an analog circuit | `ngspice` |
| **Hardware Verification - RTL and Waveform** | `iverilog` | Simulate the logic of an FPGA; its waveform opens in GTKWave | `iverilog` |
|  | `gtkwave` | Waveforms (.vcd) as a graph; in VS Code: VaporView | `gtkwave` |
| **Test Interfaces** | `lsusb` | Is the USB device connected? | `usbutils` |
|  | `setfacl` | Allow one user to use a device | `acl` |
| **Test Tools - Debug** | `openocd` | Flash and debug through JTAG or SWD; in VS Code: Run and Debug | `openocd` |
|  | `gdb-multiarch` | Debug a board; in VS Code: Run and Debug | `gdb-multiarch` |
|  | `gdb` | Crash of a program | `gdb` |
| **Test Tools - Tools** | `strace` | Calls of the kernel | `strace` |
|  | `ltrace` | Calls of libraries | `ltrace` |
|  | `valgrind` | memcheck, helgrind, massif, and callgrind; callgrind as a graph: KCachegrind | `valgrind` |
|  | `tcpdump` | Record network packets; the file opens in Wireshark | `tcpdump` |
|  | `tshark` | What is in the recorded packets; Wireshark without a window | `tshark` |
| **Profilers - System** | `perf` | Functions that need the CPU; as a graph: speedscope | `linux-tools-generic` |
|  | `time` | Time and memory of a program | `time` |
|  | `gprof` | Time and calls of each function | `binutils` |
|  | `uftrace` | Exact time of each call of a function; as a graph: Perfetto | `uftrace` |
|  | `vmstat` | Load of the server | `procps` |
|  | `pidstat` | Which process loads the processor, and which the disk; also iostat | `sysstat` |
|  | `fio` | Speed of the disk | `fio` |
|  | `iperf3` | Speed of the network | `iperf3` |
|  | `systemd-analyze` | What was slow when the server started; draws a picture | `systemd` |
| **Profilers - Kernel** | `cyclictest` | How late Linux reacts; the test draws a picture | `rt-tests` |
|  | `trace-cmd` | What happens inside the kernel (ftrace), only for root; as a graph: KernelShark | `trace-cmd` |
|  | `bpftrace` | Small programs inside the kernel (eBPF); works only for root | `bpftrace` |
|  | `lttng` | Events that programs send (LTTng); as a graph: Trace Compass | `lttng-tools` |
|  | `babeltrace2` | Read the events of LTTng | `babeltrace2` |

<!-- /tools:automatic -->

### Download by Hand

<br/>

!!! warning "No program may download these"
    Digilent lets only people download them, and nobody else may publish them. `apt` does not have them either. So you get them in a browser: if they are not installed, the checklist shows both links, also without such a device in the settings. The task then finds them in your folder **Downloads** and installs them.

<!-- tools:download -->

| Group | Program | What you need it for | Download page and file |
|---|---|---|---|
| **Test Equipment** | `Adept Runtime` | USB connection to a Digilent device | [Open](https://digilent.com/reference/software/adept/runtime-previous-versions), `digilent.adept.runtime_*amd64.deb` |
|  | `WaveForms SDK` | Measure with a Digilent device; its waveform opens in GTKWave | [Open](https://digilent.com/reference/software/waveforms/waveforms-3/previous-versions), `digilent.waveforms_*amd64.deb` |

<!-- /tools:download -->

1. Open both pages, and take the files for **Linux 64-bit** that end with `amd64.deb`. Which entry is the right one is explained in [Download the Digilent packages](tools/sub-mcp.md#download-the-digilent-packages).
2. Leave them in **Downloads**: `~/Downloads` on the server, or the folder Downloads of Windows with WSL. For another server, copy them there: `scp digilent.*.deb dev-server:Downloads/`.
3. Run `Setup-2: Install Missing Tools`. It checks that the files are really these packages, and installs both. Without a Digilent device in the settings, choose their number in the list; Enter alone does not install them.

### A Way of Its Own

<br/>

**`Setup-2: Install Missing Tools` also installs these tools.** It shows a numbered list, and you choose:

```text
What shall be installed?

   1  Packages: gtkwave fio (asks for your password)
   2  fasthenry, fastcap, pcb-python: lnxdev-cli install copper (230 MB)
   3  Linux for ARM64: lnxdev-cli install linux-board (15 MB)  (only if you want it)
   4  idf.py: lnxdev-cli install esp-idf (6 GB, about 4 minutes)  (only if you want it)
   5  wifisniffer: lnxdev-cli install wifi-sniffer (20 MB, only the source)  (only if you want it)

Numbers such as "1 3", Enter for 1 to 2, 0 for nothing:
```

**Enter** installs everything that is missing, without the tools that your settings do not need. In a script, without a terminal, it does the same. **0** installs nothing, and you can do it later. To leave out the question in `Setup-2: Install on Server`, type `python scripts/install_server.py <server> --no-tools`.

| Only if you want it | It becomes `MISSING`, and Enter installs it too |
|---|---|
| Linux for ARM64 | When a virtual board with Linux is in your settings, such as `BD-Sim-Linux` |
| ESP-IDF | When an ESP32 is in your [settings](workspace-structure.md#automate-a-board), also a virtual one |
| Wi-Fi sniffer, GNU Radio, openEMS, Xyce | Never: choose its number |

`nsys` and `ncu` are only for an NVIDIA GPU. The checklist looks for the GPU: without one that Linux can see, they are `not possible`. With one, they are `MISSING` until you install them from the page of NVIDIA, see [NVIDIA GPU Profilers](test-framework/profiler.md#nvidia-gpu-profilers).

The Wi-Fi sniffer brings only the source of its firmware, [wifisniffer](https://github.com/JeonghunLee/wifisniffer). Writing it to the ESP32-S3 replaces the firmware there, so you do that yourself.

<!-- tools:own -->

| Group | Program | What you need it for | How |
|---|---|---|---|
| **Linux Server** | `pandoc` | Reports as Word and other files | `lnxdev-cli report install` |
| **Local LLM** | `ollama` | Easy work of the agents | See the page Local LLM of the documentation |
| **Target Boards - Virtual Board** | `Linux for ARM64` | Virtual board with Linux, for PL-Sim-Linux | `lnxdev-cli install linux-board` |
| **Target Boards - ESP32** | `idf.py` | Build, flash, and debug an ESP32, also the virtual one | `lnxdev-cli install esp-idf` |
| **Hardware Verification - PCB** | `KiCad libraries` | Symbols and footprints, to draw your own circuits | `lnxdev-cli install libraries` |
|  | `fasthenry` | Resistance and inductance of a track | `lnxdev-cli install copper` |
|  | `fastcap` | Capacitance between tracks | `lnxdev-cli install copper` |
|  | `pcb-python` | Impedance of a track from the layers of the board | `lnxdev-cli install copper` |
|  | `gnuradio-python` | Frequencies of a signal, with GNU Radio (2.4 GB) | `lnxdev-cli install gnuradio` |
|  | `openems-python` | Fields of fast signals, with openEMS (3 GB) | `lnxdev-cli install openems` |
|  | `Xyce` | Simulate a very large circuit | `lnxdev-cli install xyce` |
| **Hardware Verification - RTL and Waveform** | `cocotb` | Python part of the same simulation | It comes with the server, by the task Setup-2: Install on Server |
| **Target Reference Boards** | `AM62A7 design` | Board of TI to start an own one from, for the tests of PL-PCB-AM62A7 | `lnxdev-cli install boards` |
|  | `ESP32-S3 design` | Board of Espressif to start an own one from, for the tests of PL-PCB-ESP32S3 | `lnxdev-cli install boards` |
| **Test Equipment** | `wifisniffer` | Record the Wi-Fi of a board with an ESP32-S3; the file opens in Wireshark | `lnxdev-cli install wifi-sniffer` |
| **Test Tools - Tools** | `usbmon` | Record USB transfers, the kernel must have it; the file opens in Wireshark | `sudo modprobe usbmon` |
| **Profilers - NVIDIA GPU** | `nsys` | Nsight Systems, only for NVIDIA: when the CPU and the GPU work; draws a time line | Download: https://developer.nvidia.com/nsight-systems/get-started |
|  | `ncu` | Nsight Compute, only for NVIDIA: why one CUDA kernel is slow; as a graph: its window | Download: https://developer.nvidia.com/tools-overview/nsight-compute/get-started |

<!-- /tools:own -->

!!! danger "Not in WSL"
    `usbmon` needs a computer with only Linux. In WSL, `sudo modprobe usbmon` fails.

See [ESP32](tools/esp32.md) and [Local LLM](tools/local-llm.md). ESP-IDF also contains its own OpenOCD and the virtual ESP32.

### Permissions

<br/>

!!! warning "Permissions are never set automatically"
    Some of them let every user of the server see all network packets or USB transfers. So `Setup-2: Install Missing Tools` shows each one with its command, and gives it only if you choose its number. Enter alone never does.

!!! info "When it begins to work"
    `serial ports` and `cyclictest` need a restart of the server, because the Main MCP keeps the old rights until then. In WSL, that is `wsl --shutdown` on Windows. `trace-cmd` and `bpftrace` are only for root, so they are not offered.

<!-- tools:permission -->

| Group | Program | What you need it for | Command |
|---|---|---|---|
| **Test Interfaces** | `serial ports` | Read and write the UART | `sudo usermod -aG dialout "$USER"` |
| **Test Tools - Tools** | `tcpdump` | Record network packets; the file opens in Wireshark | `sudo setcap cap_net_raw,cap_net_admin=eip "$(command -v tcpdump)"` |
|  | `usbmon` | Record USB transfers, the kernel must have it; the file opens in Wireshark | `sudo setfacl -m "u:$USER:r" /dev/usbmon*` |
| **Profilers - System** | `perf` | Functions that need the CPU; as a graph: speedscope | `sudo sysctl kernel.perf_event_paranoid=2` |
| **Profilers - Kernel** | `cyclictest` | How late Linux reacts; the test draws a picture | `echo "$USER - rtprio 80" | sudo tee /etc/security/limits.d/lnxdev.conf` |
|  | `trace-cmd` | What happens inside the kernel (ftrace), only for root; as a graph: KernelShark | `Only root can use it: run it on a board through SSH, or by hand with sudo` |
|  | `bpftrace` | Small programs inside the kernel (eBPF); works only for root | `Only root can use it: run it on a board through SSH, or by hand with sudo` |

<!-- /tools:permission -->

### Lists of Packages

<br/>

Every package is in one of these files, so a new server gets the same ones:

| File | What is in it | Installed by | Where |
|---|---|---|---|
| **`requirements-apt.txt`** | All [packages of Ubuntu](#automatic) | `lnxdev-cli config --check --install` | The system, with `sudo` |
| **`pyproject.toml`** | Python packages of the server, and of the tests of boards | `Setup-2: Install on Server` | `~/.local/share/lnxdev-mcp` |
| **`requirements.txt`** | The same, and those to change the server: tests and MkDocs | `Setup: Install venv on this` | `.venv` of this repository |
| **`requirements-pcb.txt`** | Python packages of the PCB tools | `lnxdev-cli install copper` | `~/workspace/mcp/tools/pcb-calculation` |

!!! info "Why several files"
    Each one belongs to an environment of its own. An update of the PCB tools can then not break the server, and nothing is installed into the Python of the system.

!!! tip "Add a package"
    | Package | Where to add it |
    |---|---|
    | **Ubuntu** | `mcp/main_mcp/checklist.py`, then `python scripts/list_tests.py`. It writes `requirements-apt.txt` and the table [Automatic](#automatic) |
    | **Python** | The file of its environment, with a range of versions such as `>=5,<7` |

### On Your PC

<br/>

The checklist looks only at the server. These programs belong to the PC in front of you:

| Program | What you need it for | How |
|---|---|---|
| **VS Code** with Remote-SSH or WSL | The tasks | [Setup Tasks](#setup-tasks) |
| `usbipd` | Only with WSL: gives a USB device to the server | [Download](https://github.com/dorssel/usbipd-win/releases), then its [commands](why-linux.md#commands-that-only-wsl-needs) |
| GTKWave | Look at the waveforms of a simulation | `sudo apt install gtkwave`, or [Download](https://gtkwave.sourceforge.net/) |

### See It as a Graph

<br/>

The report says in words what was found. To look at everything yourself, open the file of the job in one of these programs. The checklist names them at the end of a line.

| Recorded with | Open it with | How |
|---|---|---|
| `iverilog`, Digilent, Saleae | **GTKWave**, or **VaporView** in VS Code | Open the `.vcd` file, see [Waveform Analysis](hardware/waveform.md) |
| `tcpdump`, `usbmon`, `wifisniffer` | **Wireshark** | Open the `.pcap` file, see [Wireshark](test-framework/test-tools.md#wireshark) |
| `perf` | **[speedscope](https://www.speedscope.app/)**, in the browser | `perf script -i speed.perf > speed.txt`, then open `speed.txt` |
| `uftrace` | **[Perfetto](https://ui.perfetto.dev/)**, in the browser | `uftrace dump -d <folder> --chrome > calls.json`, then open `calls.json` |
| `callgrind` | **KCachegrind** | Open the file of the job |
| `ftrace` | **KernelShark** | Open the file of the job |
| `lttng` | **Trace Compass** | Open the folder of the recording |
| `nsys`, `ncu` | **Nsight Systems**, **Nsight Compute** | Open the `.nsys-rep` or `.ncu-rep` file on your PC, see [NVIDIA GPU Profilers](test-framework/profiler.md#nvidia-gpu-profilers) |
| `systemd-analyze`, `cyclictest` | VS Code or a browser | The tests save an `.svg` picture |
| `gdb-multiarch`, `openocd` | **Run and Debug** in VS Code | Press ++f5++, see [Debug in VS Code](vscode-debug.md#debug-a-board) |
| `git` | **Source Control** in VS Code | Press ++ctrl+shift+g++ |

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **VaporView** | Extension of VS Code, `lramseyer.vaporview`. It shows waveforms next to your source, without copying the file to your PC |
    | **speedscope** | Shows which function needs the time as a flame graph: the wider, the longer |
    | **Perfetto** | Shows each call of a function on a time line |

!!! note "What was checked"
    On 2026-12-29 `perf`, `uftrace`, `callgrind`, and `systemd-analyze` wrote these files on Server-JH. The windows of VaporView, speedscope, Perfetto, KCachegrind, KernelShark, Trace Compass, and Nsight were not opened.

More extensions, sorted by tool, are in [More Extensions for the Tools](vscode-debug.md#more-extensions-for-the-tools).

!!! warning "Do not open the serial port in VS Code"
    An extension such as Serial Monitor opens the port without asking the Main MCP. Another job could then lose data. Use [`lnxdev-cli use`](tools/device-locks.md) for it.

## Connect an Agent

<br/>

Install the agent first, as in [Setup AI Agents](agent-setup.md). [`dev-server`](#the-name-dev-server) is the name of your server in `~/.ssh/config`. An agent connects **only through SSH**, also to a server on the same PC.

=== "Claude Code"

    ```bash
    claude mcp add lnxdev -- ssh -T dev-server .local/bin/lnxdev-agent_mcp
    ```

=== "Codex"

    ```bash
    codex mcp add lnxdev -- ssh -T dev-server .local/bin/lnxdev-agent_mcp
    ```

!!! warning "Is it registered without SSH?"
    Look with `claude mcp get lnxdev` or `codex mcp get lnxdev`. The command must be `ssh`. If it is `wsl.exe` or something else, remove it, then add it again as above:

    === "Claude Code"

        ```bash
        claude mcp remove lnxdev
        ```

    === "Codex"

        ```bash
        codex mcp remove lnxdev
        ```

    What the entry means, and in which files it can be, is in [Setup AI Agents](agent-setup.md#what-the-entry-means).

The [GitHub MCP](tools/github-mcp.md#setup) is a second entry, also through SSH. Agents need it only to read and write issues.

!!! info "Who does what"
    | Part | Job |
    |---|---|
    | `ssh` on your PC | The agent starts it. It connects to the server, and passes input and output on |
    | `sshd` on the server | The package `openssh-server` of Ubuntu. It checks your key, and starts `lnxdev-agent_mcp` |
    | `lnxdev-agent_mcp` | Speaks only STDIO, and does not know that SSH is in between |

    Tried with these servers:

    | Server | What worked |
    |---|---|
    | Ubuntu in WSL, on the same PC | Login with a key, the installation into a new workspace, and **Claude Code and Codex** through SSH: `PL-hello`, `CT-UART-001`, and `PL-ESP32-Check` with a real ESP32. When both asked for the ESP32 at the same time, one waited until the other was ready |
    | A **new Ubuntu 24.04 server** in a virtual machine (QEMU), with its own kernel, network, and SSH server | The first key was copied with a password, then the installation, an agent that has run a test three times, and the Main MCP that started by itself after the power was switched off and on |

    A server on a **second real computer** was not tried yet.

!!! tip "The agent says that it has no lnxdev tools"
    The connection through SSH takes one or two seconds. `claude -p`, which answers once and ends, does not wait for it: the server is still `pending`. Let it wait:

    ```bash
    MCP_CONNECTION_NONBLOCKING=false claude -p "Show the status of the server with get_mcp_status."
    ```

    In a normal session, look with `/mcp` whether `lnxdev` is connected. On a very slow server the connection can take longer than `claude -p` waits, even with this setting: the emulated one needed 20 to 35 seconds. Use a normal session there.

!!! warning "The server needs an SSH server"
    `sudo apt install openssh-server` installs it, and it listens on **every network** of the server at once. If only your own PC may connect, for example with WSL and `networkingMode=mirrored`, write this file **before** the installation:

    ```text
    # /etc/ssh/sshd_config.d/10-lnxdev.conf
    ListenAddress 127.0.0.1
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    PermitRootLogin no
    ```

    Without a password login, `Setup-1: Copy SSH Key` cannot copy the first key. Then add your public key to `~/.ssh/authorized_keys` on the server yourself. For a server on another computer, leave out `ListenAddress`, and copy the key before you switch off the password.

!!! warning "SSH key login"
    SSH must log in with a key, because STDIO cannot answer a password prompt. Set it up in [PC to Server](#pc-to-server).

## SSH Keys

<br/>

There are two connections with an SSH key. **GitHub issues and published results need none**: they use a [token](github-setup.md#token).

```mermaid
flowchart LR
    PC["Your PC"] -->|"1. log in <br/> SSH key of the PC"| SRV["DEVELOPMENT <br/> SERVER"]
    SRV -->|"2. commit, push <br/> own key, or shared <br/> GitHub SSH key of the PC"| GH["GitHub"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class PC entry
    class SRV focus
    class GH result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **1. Log in** | From your PC to the server, with the SSH key of your PC |
    | **2. Commit, push** | From the server to GitHub. The server has a key of its own, or uses that of your PC while you are connected |

### PC to Server

The AI agent and VS Code then log in without a password. Run the task `Setup-1: Copy SSH Key` on your PC, or:

=== "Linux"

    ```bash
    bash scripts/copy_ssh_key.sh dev-server
    ```

=== "Windows"

    ```powershell
    powershell -ExecutionPolicy Bypass -File scripts/copy_ssh_key.ps1 dev-server
    ```

### Server to GitHub

Your SSH connection to the server is not a connection to GitHub. `git push` in a window on the server goes **directly from the server to GitHub**, which needs a login of its own. These go to GitHub, each in its own way:

| What | From | Login | Setup |
|---|---|---|---|
| Source of this platform | Your PC | SSH key of your PC | - |
| Test results, and answers to issues | The server, [by itself](tests/index.md#how-the-server-pushes-a-result) | Token, through HTTPS | [Setup GitHub](github-setup.md) |
| **Source of your board**, `~/workspace/target_projects/<name>` | The server | **SSH key** | **This section** |

`~/workspace` itself is no Git repository, and must not become one: `mcp/configs/` belongs to this server, and `result/` and `mcp/tools/` and `target_tools/` are large. Only each project in `target_projects/` is one. It needs three things, and an SSH key is only the first:

| A project needs | What for | Command on the server |
|---|---|---|
| **SSH key** | GitHub lets the server in | See the two ways below |
| **Clone** | Where to push | `lnxdev-cli project clone git@github.com:OWNER/REPOSITORY.git` |
| **Name and email** | Who has made the commit. In a public repository everybody can read them; GitHub offers a [private address](https://github.com/settings/emails) | The clone asks for them |

!!! note "The example that is there"
    After the installation, `target_projects/hello` has a small example. A clone gets a folder next to it, with the name of the repository. Without a repository on GitHub, `lnxdev-cli project init` puts the example into Git, only on this server. See [Several Projects](workspace-structure.md#several-projects).

For the SSH key, the server can have **its own key**, or **share the GitHub SSH key of your PC** over the remote connection (SSH or VS Code Remote-SSH). Choose one for each repository:

| | **Own key of the server** | **Share the GitHub SSH key of your PC with the remote server** |
|---|---|---|
| How | The server has its own deploy key | The remote server uses the key of your PC while you are connected (*SSH agent forwarding*) |
| **Works without you** | **Yes**: the local LLM and `cron` can push at night | No, only while you are logged in |
| Reaches | Only this one repository | Every repository of your GitHub account |
| Private key | A second one, on the server | Stays on your PC, and is never copied |
| Use it for | **The local LLM and automatic work** | Your own `git push` in a terminal on the server |

=== "Own key of the server"

    1. Run the task `Setup: GitHub SSH Key` in the window on the server, or the script. It asks for the Git name and email if they are missing, and shows a public key.

        ```bash
        bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_ssh.sh ~/workspace/target_projects/my-esp32
        ```

    2. Add the key on the GitHub page that it names, and turn on **Allow write access**.
    3. Press Enter. The script checks that the server can push.

=== "Share the GitHub SSH key of your PC"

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
    While you are connected, an administrator of the server, and every program of your account there, can use the key for all of your repositories. This includes AI agents. Never write `ForwardAgent yes` under `Host *`.

!!! info "Private keys stay where they are"
    No private key is copied in either way. To revoke the own key of the server, delete it in the repository under **Settings > Deploy keys**.

!!! note "WSL on this PC"
    Agent forwarding is only for SSH. A WSL with an SSH server can use the key of your PC as well.

!!! note "Pull requests need more"
    An SSH key can push, but not open pull requests or read issues. Issues need the [GitHub MCP](tools/github-mcp.md), and pull requests the GitHub CLI [`gh`](github-setup.md#what-gh-is-for), with a login of its own. See [Who Does What](github-setup.md#who-does-what).

!!! success "Next"
    [Setup GitHub](github-setup.md) if you want issues and results on this site, otherwise [check the workspace](workspace.md).
