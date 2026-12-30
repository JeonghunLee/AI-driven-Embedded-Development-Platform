# Linux Server Setup

<br/>

!!! abstract "Linux Server Setup"
    Install the MCP server on the Linux development server, and log in to it with a key.
    [VS Code Host Tasks](#vs-code-host-tasks) · [PC to Server](#pc-to-server) · [Check](#check-the-installation) · [Install](#install-from-the-repository)
    Next: [Tool Installation](tool-installation.md)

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

!!! info "Setup steps: what comes after this page"
    | Order | Page | Needed |
    |---|---|---|
    | 1 | **Linux Server Setup**: the server, its workspace, and the login with a key | Always |
    | 2 | [Tool Installation](tool-installation.md): the programs of the tests | If one is missing |
    | 3 | [AI Agent Setup](ai-agent-setup.md): install Claude Code or Codex, and connect it | Always |
    | 4 | [GitHub and Docker Setup](github-docker-setup.md): tests from issues, results on a site, and builds in Docker | Optional |
    | 5 | [Environment Verification](environment-verification.md): check everything, then connect your boards | Always |

## VS Code Host Tasks

<br/>

!!! danger "Host Tasks: in VS Code Host (your PC)"
    The **VS Code Host Tasks** install the server. They are in `.vscode/tasks.json` of this repository: open this repository in **VS Code Host (your PC, Windows or Linux)**, then select **Terminal → Run Task**. VS Code Remote (Linux server) has [other tasks](vs-code-tasks.md), the **Remote Tasks**.

??? question "Host Task: what it is and how to start it"
    A **VS Code Task** is a command that you select in a menu instead of typing it. A **Host Task** runs on your PC, and reaches the server through SSH.

    | Step | In VS Code Host (your PC) |
    |---|---|
    | **1. Open this repository** | **File → Open Folder**, the folder of the clone. The bottom left must **not** say `SSH: dev-server` |
    | **2. Open the list** | **Terminal → Run Task** |
    | **3. Select the task** | `Host Setup-2: Install on Server`. Before it, only if the server still asks for a password: `Host Setup-1: Copy SSH Key` |
    | **4. Type the server** | In the field at the top, such as `dev-server` |
    | **5. Answer in the terminal below** | The password of the server, and which tools to install |

    | | **Host Tasks** | **Remote Tasks** |
    |---|---|---|
    | Install the server | **Yes** | No |
    | Checklist, missing tools | No | [Yes](tool-installation.md#the-checklist) |
    | Runs on | Your PC | The Linux server |

The whole way, from the installation to the check:

```mermaid
flowchart LR
    subgraph PC["VS Code Host: your PC, Windows or Linux"]
        K["1. Copy <br/> SSH key"] --> I["2. INSTALL <br/> server and tools"]
        I --> C["3. Connect <br/> the AI agent"]
    end
    subgraph SRV["VS Code Remote (Linux server)"]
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

Run the Host Tasks in this order:

| Order | Host Task | What it does | It asks for |
|---|---|---|---|
| **1**, option | `Host Setup-1: Copy SSH Key` | **Only if `ssh dev-server` still asks for a password.** Lets your PC, and with it the AI agent, log in to the server | The server, and its password once |
| **2** | **`Host Setup-2: Install on Server`** | Installs the server and the [workspace](environment-verification.md), and starts the Main MCP. Then it **installs the missing tools** | The server, [which tools](tool-installation.md#a-way-of-its-own), and the password of the server for packages |
| **3** | No task: [connect an agent](ai-agent-setup.md#connect-an-agent) in a terminal | Registers `lnxdev` with Claude Code or Codex | - |

!!! info "SSH keys: two, both an option"
    | Task | From → to | What for | Needed only if |
    |---|---|---|---|
    | `Host Setup-1: Copy SSH Key` | Your PC → the server | Log in to the server: the AI agent and VS Code. **Not for Git** | The server still asks for a password |
    | `Remote Setup Option B: GitHub Target SSH Key` | The server → GitHub | **The Git of your target project**, in `target_projects/<name>/` | The server itself pushes it to GitHub |

!!! info "Server OS: the server is a Linux server"
    The installation goes only through SSH, to a Linux computer with Ubuntu. For a trial without one, Ubuntu in WSL also works if it has an [SSH server](#ssh-server), and is installed in the same way. WSL has limits that a real server does not have, for example with USB: **read the [limits of WSL](why-linux.md#limits-of-wsl) first**.

**What to type as the server:**

| Your server | Type |
|---|---|
| A Linux computer | `user@IP`, with the account and the IP address of the **server** |
| WSL on this PC | `user@127.0.0.1`. On Windows, the tasks also take the Wi-Fi or LAN address of your PC, and use `127.0.0.1` instead |
| Has a name in `~/.ssh/config` | The name, such as [`dev-server`](#the-name-dev-server) |

#### Setup Options

Nobody needs these for the installation. Each one is only for a special case:

| Task | Only if | Run it in |
|---|---|---|
| `Remote Setup Option A: GitHub Host HTTPS-Token` | Tests start from GitHub issues, or results go to the result site, see [Host Token](github-docker-setup.md#register-the-host-token) | VS Code Remote (Linux server) |
| `Remote Setup Option B: GitHub Target HTTPS-Token` | The server pushes a target project over `https://`, see [Target Token](github-docker-setup.md#register-the-target-token-or-key) | VS Code Remote (Linux server) |
| `Remote Setup Option B: GitHub Target SSH Key` | **For the Git of your target project**: the server itself pushes `target_projects/<name>/` to GitHub, see [Server to GitHub](workspace-structure.md#server-to-github) | VS Code Remote (Linux server) |
| `Host Setup: Attach USB to WSL` | The server is WSL on this PC. After each restart it gives [your USB devices](why-linux.md#commands-that-only-wsl-needs) to WSL | VS Code Host (your PC), only Windows |
| `Host Setup: Install venv on this` | You change the source of this server. It creates `.venv` and runs the tests; it does **not** install the server. On Windows it only creates `.venv`, for the documents | Linux, WSL, or Windows |

## The Name dev-server

<br/>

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

`Host Setup-1` and `Host Setup-2` also work without it, with `user@IP`. [Connect an Agent](ai-agent-setup.md#connect-an-agent) uses the name. On another PC, write it into the `~/.ssh/config` there as well.

## PC to Server

<br/>

The AI agent and VS Code then log in with a key, without a password. They need this, because an agent cannot answer a password prompt. Run the task `Host Setup-1: Copy SSH Key` on your PC, or:

=== "Linux"

    ```bash
    bash scripts/copy_ssh_key.sh dev-server
    ```

=== "Windows"

    ```powershell
    powershell -ExecutionPolicy Bypass -File scripts/copy_ssh_key.ps1 dev-server
    ```

### SSH Server

It must run on the server before the installation.

!!! warning "SSH server: the server needs an SSH server"
    `sudo apt install openssh-server` installs it, and it listens on **every network** of the server at once. If only your own PC may connect, for example with WSL and `networkingMode=mirrored`, write this file **before** the installation:

    ```text
    # /etc/ssh/sshd_config.d/10-lnxdev.conf
    ListenAddress 127.0.0.1
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    PermitRootLogin no
    ```

    Without a password login, `Host Setup-1: Copy SSH Key` cannot copy the first key. Then add your public key to `~/.ssh/authorized_keys` on the server yourself. For a server on another computer, leave out `ListenAddress`, and copy the key before you switch off the password.

## Check the Installation

<br/>

First look at the output of step 2. Before the question about the tools, it must have `The Main MCP is running` and `Ready.`

Then open **VS Code Remote (Linux server)**, a second window, with **Remote-SSH: Connect to Host**, and open the folder `~/workspace` there. The installation has put all tasks of the server into it, so you need no copy of this repository. Run these tasks:

| Order | Check | Task | You should see |
|---|---|---|---|
| **4** | **The Main MCP runs** | `CLI: Status` | `The Main MCP is running`, and `idle` for your boards |
| **5** | A test works, without hardware | `CLI: Run` with `CT-UART-001` | `0 of 1 runs failed` |
| **6** | A whole pipeline works | `CLI: Run` with `PL-Sim_1-CI-CD-CT-MULTI-Hello-001` | `passed` for every step; needs the tools of the [Virtual Board](tools/virtual-board.md) |
| **7** | The agent is connected | No task: `claude mcp list` on your PC | `lnxdev` with `Connected` |

| You see | Cause | What to do |
|---|---|---|
| `Permission denied` in step 2 | The key is not on the server | Run `Host Setup-1: Copy SSH Key` again |
| `Connection timed out` | The address is wrong, or the server has no SSH server there | Type `user@IP` of the **server**; for WSL on this PC `user@127.0.0.1` |
| `cannot run here` in `CLI: List` | The board of this pipeline is not in the settings | [Describe the board](workspace-structure.md#automate-a-board), or take the [settings that you had](#install-again) |
| `openocd-esp32`, `esptool`, or `qemu-system-xtensa` is not installed | They are only for an ESP32, and optional | `Remote Setup-2: Install Missing Tools`, or `lnxdev-cli install esp-idf` |
| `Python 3.12 or later with venv is required` | It is missing on the server | `sudo apt install python3 python3-venv` on the server |
| `FAILED, the reason is above the list` | A tool could not be installed; the others are | Read the message of its command above the list, then run `Remote Setup-2: Install Missing Tools` again, and choose only this one |
| A permission is missing, such as for `get_kernel_log`, `perf`, or `tcpdump` | Ubuntu allows it only for administrators | Choose its number in `Remote Setup-2: Install Missing Tools`, see [Permissions](tool-installation.md#permissions) |
| The Main MCP does not run | The service has stopped | `Main MCP: Log` shows why, then `Main MCP: Restart` |
| `error` for a board or an instrument | The cable or a program is missing; the `reason` is in the line below | Connect or install it, then `CLI: Status` again |
| `lnxdev` is missing or not connected | The agent is not registered, or uses an old path | [Connect an Agent](ai-agent-setup.md#connect-an-agent) again, and start a new conversation |

!!! tip "Installation: more checks"
    The folders, the settings, and what to ask the agent are in [Environment Verification](environment-verification.md).

!!! info "Blog, in Korean: Services with systemd"
    | Post | Topic |
    |---|---|
    | [systemctl 사용법 과 networkctl/timedatectl 설정 및 그외설정](https://ahyuo79.blogspot.com/2017/03/systemctl.html) | `systemctl`: start, stop, and check a service |
    | [systemd 의 logrotate 분석 과 Timer 사용법](https://ahyuo79.blogspot.com/2020/08/systemd-logrotate-timer.html) | Timers of systemd, and `logrotate` |
    | [dmesg 와 systemd-analyze 비교](https://ahyuo79.blogspot.com/2017/04/systemd-analyze.html) | How long each service needs at the start |

    All posts: [Linux-init/systemd](https://ahyuo79.blogspot.com/search/label/Linux-init%2Fsystemd)

**What needs what:** a new installation has only the virtual board `BD-Sim_1`.

| You want to use | Also needed |
|---|---|
| `PL-Sim_1-CI-CD-CT-MULTI-Hello-001` | Only the tools of the [Virtual Board](tools/virtual-board.md). Tests with `mock` need nothing |
| A real ESP32 | The [ESP32 tools](tools/esp32.md#tools), and the board in `target_boards.toml` |
| Builds in Docker | Docker, see [Docker Images](github-docker-setup.md#docker-images) |
| An instrument, such as the Analog Discovery 2 | Its programs, and its file `test_equipments.<name>.toml` |
| **Tests from GitHub issues** | The GitHub MCP, a [Host Token](github-docker-setup.md#register-the-host-token), and `[issues]` in `server.toml`, see [GitHub and Docker Setup](github-docker-setup.md) |
| Results on the public site | `[db_branch]` in `server.toml`, see [Result Site](github-docker-setup.md#result-site) |

## Install from the Repository

<br/>

The same installation in a terminal, without VS Code. You clone this repository to your PC, and it installs the server from there. The server gets the programs and the [workspace](environment-verification.md), but no source.

!!! warning "Installation: what the server needs"
    | Computer | Needs |
    |---|---|
    | Your PC | Python 3.11 or later, Git, and SSH |
    | Linux server | Python 3.12 or later, as in Ubuntu 24.04, with its `venv` module, and access to the Python package index. On Ubuntu: `sudo apt install python3 python3-venv` |

1. Clone the repository on your PC.

    ```bash
    git clone https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform.git
    cd AI-driven-Embedded-Development-Platform
    ```

2. Let your PC log in to the server without a password, see [PC to Server](#pc-to-server).

3. Install on the server. [`dev-server`](#the-name-dev-server) is its name in `~/.ssh/config`; `user@IP` also works. In a terminal, it then asks which [missing tools](tool-installation.md) to install.

    === "SSH"

        ```bash
        python scripts/install_server.py dev-server
        ```

    === "This Linux computer"

        ```bash
        python3 scripts/install_server.py --local
        ```

4. Describe your boards on the server in `~/workspace/mcp/configs/target_boards.toml`, see [Device Locks](tools/device-locks.md#register-devices). A virtual board and the pipeline `PL-Sim_1-CI-CD-CT-MULTI-Hello-001` are already there. For an ESP32, a board with Linux, or a bench, start with the [example settings](workspace-structure.md#example-settings). For a server that had settings before, take its [saved settings](tests/all-servers.md#saved-settings).

??? note "Old settings: settings from before 0.26.0"
    An update gives the files in `mcp/configs/` their new names by itself, and keeps your values:

    | Before | Since 0.26.0 |
    |---|---|
    | `devices.toml`, `[devices.BD-A]`, `[devices.BD-A.limits]` | `target_boards.toml`, `[target.BD-A]`, `[limits.BD-A]` |
    | `pytest.test_equipments.<name>.toml` | `test_equipments.<name>.toml`, one file for each FTDI chip |

    The old `devices.toml` stays as `devices.toml.before-v0.26`. If both the old and the new file have boards, the update stops, and names both: put your boards into the new file, and start it again.

!!! tip "Update: run the same command again"
    Run the same command again. It installs your last commit, keeps your settings and every file that you have changed, and restarts the Main MCP. Boards in use stay with the processes that use them.

| The script | On the server |
|---|---|
| Installs the server | In `~/.local/share/lnxdev-mcp`, with its commands in `~/.local/bin` |
| Creates the workspace | With the example firmware `hello` and `esp32-test-firmware` in `target_projects/`, and the files of `mcp/` in this repository. An update replaces only files that nobody has changed on the server |
| Writes `.vscode/` of the workspace | Four files: the [tasks](vs-code-tasks.md#remote-tasks), the [Testing view](vs-code-tasks.md#tests-in-the-testing-view), [Run and Debug](vs-code-tasks.md#run-and-debug), and the [extensions](vs-code-debugging.md#extensions). They are copied each time. A file that you have changed stays as `<name>.json.before-update` |
| Creates `target_boards.toml` and `server.toml` | Only if there is no `target_boards.toml`; `~/.config/lnxdev-mcp/target_boards.toml` is a link to it. If you have deleted the workspace, both are made again |
| **Starts the Main MCP** | As the service `lnxdev-main_mcp` of your account; `systemd` restarts it when it is dead. With `--no-service`, or without `systemd`, it is not started: run `lnxdev-main_mcp serve` yourself |

### Install Again

<br/>

To begin with a new workspace, **rename the old one instead of deleting it**. It is the only place of your settings and of all results that are not published:

```bash
mv ~/workspace ~/workspace_before   # on the server, while no test is running; take a name that does not exist yet
```

!!! warning "VS Code Remote: reload VS Code Remote (Linux server)"
    A window that was open before still looks at the old folder: its files are those of `~/workspace_before`, and the **Testing** view stays empty. Press ++f1++, and select **Developer: Reload Window**.

**Always keep one old workspace** to compare with, and delete only an older one. Then, in this order:

| Step | What | Check |
|---|---|---|
| 1 | `Host Setup-2: Install on Server`, through SSH | `lnxdev-cli status` |
| 2 | Settings and tokens, see the table below | `lnxdev-cli config --check` |
| 3 | `Remote Setup-2: Install Missing Tools` | The same list. `MISSING` is left only for programs that you do not need, such as `nsys` and `ncu` without an NVIDIA GPU |
| 4 | [Docker](toolchains.md#build-in-docker): the images are still there, or come with the first build. Only `lnxdev-cli install host-tools` again, for the new folder | `lnxdev-cli docker` |
| 5 | Tests, first one that builds: `PL-ESP32-CI-CD-CT-MULTI-Full-001` before `PL-ESP32-CT-ESP32-Crash-001` and `PL-ESP32-CT-MULTI-Profile-001`, which need its firmware | [Pipeline Results](tests/pipeline-results.md) |

!!! warning "server.toml: do not copy it without reading it"
    It can switch on two things at once: `[issues]` with `hil = true` lets GitHub issues use your **real boards**, and `[db_branch]` **publishes results**. Look at both before you copy them.

!!! note "Server development: to develop the server"
    `bash scripts/setup.sh` creates a `.venv` in this repository on Linux or WSL and runs the tests. On Windows, `scripts/setup.ps1` creates it without the tests. The installed server does not need it.

Take from the old one what you need:

| What | After the new installation | To get it back |
|---|---|---|
| **Host Token**, `~/.config/lnxdev-mcp/github-token-host` | **Still there**: it is [outside the workspace](github-docker-setup.md#github-token) | Nothing to do |
| **Docker Hub token**, `~/.docker/config.json`, and the images | **Still there** | Nothing to do |
| Packages of Ubuntu, the Digilent programs, and the permissions | Still there | Nothing to do |
| ESP32 tools and cross compilers in `target_tools`, reference boards in `target_reference`, and tools in `mcp/tools` | Missing | Install them again, see [Tool Installation](tool-installation.md) |
| **Program for GitHub issues**, `mcp/tools/github-mcp-server` | Missing: `issues.log` names it, and no issue is answered | `~/.local/bin/lnxdev-github-mcp install` |
| Your Dockerfiles in `target_dockers` | Only `target.esp32`, `target.arm`, and `host.tools` | Copy those of your own projects |
| Paths of your cross compilers, `target_tools/<PROJECT>.toml` | Only `hello.toml` and `esp32-test-firmware.toml` | Copy those of your own projects |
| Boards and instruments in `mcp/configs` | Only the examples | Copy `target_boards.toml` and `test_equipments.*.toml` from the old workspace, or take the [saved settings](tests/all-servers.md#saved-settings) |
| `mcp/configs/server.toml` | Default values | Compare, and take over only what you want |
| Your sources in `target_projects/` | Only the examples `hello` and `esp32-test-firmware` | Copy the folders of your projects from the old workspace, or [clone them](specification/cli-commands.md#lnxdev-cli-project) again |
| **Results, bugs, and patches**, `result/` and `target_projects/patch/` | Empty: the next bug and patch begin with `001` again | Copy them, see the commands below |

!!! warning "Records: copy them before server.toml"
    The numbers of `BUG_ID` and `PATCH_ID` come from `result/`. If GitHub issues or the result site are switched on in `server.toml` while it is empty, new bugs get numbers that the site already uses. So copy the records first, and `server.toml` last:

    ```bash
    cp -a --update=none ~/workspace_before/result/. ~/workspace/result/
    cp -a ~/workspace_before/target_projects/patch ~/workspace/target_projects/   # only if it exists
    lnxdev-cli patch list                                                          # the patches that you had
    ```

!!! success "Next"
    [Tool Installation](tool-installation.md) if a program of the tests is missing. Then [connect an agent](ai-agent-setup.md#connect-an-agent).
