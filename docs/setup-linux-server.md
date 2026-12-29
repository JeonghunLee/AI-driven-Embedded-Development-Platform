# Setup Linux Server

<br/>

!!! abstract "Setup Linux Server"
    Install the MCP server on the Linux development server, then the programs of the tests, and register the server with **Claude Code** or **Codex**.
    [Setup Tasks](#setup-tasks) · [Check](#check-the-installation) · [Install Tools](install-tools.md) · [Connect an Agent](#connect-an-agent) · [SSH Keys](ssh-keys.md)
    Next: [Setup GitHub](setup-github.md) · [Check Workspace](check-workspace.md)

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
    | 1 | **Setup Linux Server**: the server, its workspace, and the AI agent | Always |
    | 2 | [Install Tools](install-tools.md): the programs of the tests | If one is missing |
    | 3 | [Setup Docker](setup-docker.md): build in containers, and register images on Docker Hub | Optional |
    | 4 | [SSH Keys](ssh-keys.md): how the login works, and pushing from the server | Optional |
    | 5 | [Setup GitHub](setup-github.md): tests from issues, and results on this site | Optional |
    | 6 | [Check Workspace](check-workspace.md): check everything, then connect your boards | Always |

## Setup Tasks

<br/>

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
| **2** | **`Setup-2: Install on Server`** | Installs the server and the [workspace](check-workspace.md), and starts the Main MCP. Then it **installs the missing tools** | The server, [which tools](install-tools.md#a-way-of-its-own), and the password of the server for packages |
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
| `Setup: GitHub SSH Key` | The local LLM commits and pushes, see [Server to GitHub](ssh-keys.md#server-to-github) | Window on the server |
| `Setup: Attach USB to WSL` | The server is WSL on this PC. After each restart it gives [your USB devices](why-linux.md#commands-that-only-wsl-needs) to WSL | Window on your PC, Windows |
| `Setup: Install venv on this` | You change the source of this server. It creates `.venv` and runs the tests; it does **not** install the server. On Windows it only creates `.venv`, for the documents | Linux, WSL, or Windows |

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

`Setup-1` and `Setup-2` also work without it, with `user@IP`. [Connect an Agent](#connect-an-agent) uses the name. On another PC, write it into the `~/.ssh/config` there as well.

## Check the Installation

<br/>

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
| A permission is missing, such as for `get_kernel_log`, `perf`, or `tcpdump` | Ubuntu allows it only for administrators | Choose its number in `Setup-2: Install Missing Tools`, see [Permissions](install-tools.md#permissions) |
| The Main MCP does not run | The service has stopped | `Main MCP: Log` shows why, then `Main MCP: Restart` |
| `error` for a board or an instrument | The cable or a program is missing; the reason is in the same line | Connect or install it, then `CLI: Status` again |
| `lnxdev` is missing or not connected | The agent is not registered, or uses an old path | [Connect an Agent](#connect-an-agent) again, and start a new conversation |

**What needs what:** a new installation has only the virtual board `BD-Sim-1`.

| You want to use | Also needed |
|---|---|
| `PL-hello`, and tests with `mock` | Nothing more |
| A real ESP32 | ESP-IDF, and the board in `devices.toml` |
| Builds in Docker | Docker, see [Setup Docker](setup-docker.md) |
| An instrument, such as the Analog Discovery 2 | Its programs, and its file `pytest.test_equipments.<name>.toml` |
| **Tests from GitHub issues** | The GitHub MCP, a [token](setup-github.md#token), and `[issues]` in `server.toml`, see [Setup GitHub](setup-github.md) |
| Results on the public site | `[db_branch]` in `server.toml`, see [Result Site](setup-github.md#result-site) |

!!! tip "More checks"
    The folders, the settings, and what to ask the agent are in [Check Workspace](check-workspace.md).

!!! info "Blog, in Korean: Services with systemd"
    | Post | Topic |
    |---|---|
    | [systemctl 사용법 과 networkctl/timedatectl 설정 및 그외설정](https://ahyuo79.blogspot.com/2017/03/systemctl.html) | `systemctl`: start, stop, and check a service |
    | [systemd 의 logrotate 분석 과 Timer 사용법](https://ahyuo79.blogspot.com/2020/08/systemd-logrotate-timer.html) | Timers of systemd, and `logrotate` |
    | [dmesg 와 systemd-analyze 비교](https://ahyuo79.blogspot.com/2017/04/systemd-analyze.html) | How long each service needs at the start |

    All posts: [Linux-init/systemd](https://ahyuo79.blogspot.com/search/label/Linux-init%2Fsystemd)

## Install from the Repository

<br/>

The same installation in a terminal, without VS Code. You clone this repository to your PC, and it installs the server from there. The server gets the programs and the [workspace](check-workspace.md), but no source.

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

2. Let your PC log in to the server without a password, see [PC to Server](ssh-keys.md#pc-to-server).

3. Install on the server. [`dev-server`](#the-name-dev-server) is its name in `~/.ssh/config`; `user@IP` also works. In a terminal, it then asks which [missing tools](install-tools.md) to install.

    === "SSH"

        ```bash
        python scripts/install_server.py dev-server
        ```

    === "This Linux computer"

        ```bash
        python3 scripts/install_server.py --local
        ```

4. Describe your boards on the server in `~/workspace/mcp/configs/devices.toml`, see [Device Locks](tools/device-locks.md#register-devices). A virtual board and the pipeline `PL-hello` are already there. For an ESP32, a board with Linux, or a bench, start with the [example settings](workspace-structure.md#example-settings). For a server that had settings before, take its [saved settings](tests/all-servers.md#saved-settings).

| The script | On the server |
|---|---|
| Installs the server | In `~/.local/share/lnxdev-mcp`, with its commands in `~/.local/bin` |
| Creates the workspace | With the example firmware `hello` and `esp32` in `target_projects/`, and the files of `mcp/` in this repository. An update replaces only files that nobody has changed on the server |
| Writes `.vscode/` of the workspace | Four files: the [tasks](vs-code-tasks.md#server-tasks), the [Testing view](vs-code-tasks.md#tests-in-the-testing-view), [Run and Debug](vs-code-tasks.md#run-and-debug), and the [extensions](debug-in-vs-code.md#extensions). A file that you have changed is kept |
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
| **GitHub token**, `~/.config/lnxdev-mcp/github-token` | **Still there**: it is [outside the workspace](setup-github.md#save-the-token) | Nothing to do |
| Packages of Ubuntu, the Digilent programs, and the permissions | Still there | Nothing to do |
| Cross compilers in `target_tools`, reference boards in `target_reference`, and tools in `mcp/tools` | Missing | Install them again, see [Install Tools](install-tools.md) |
| Your Dockerfiles in `target_dockers` | Only `hello` and `esp32` | Copy those of your own projects |
| Paths of your cross compilers, `target_tools/<PROJECT>.toml` | Only `hello.toml` and `esp32.toml` | Copy those of your own projects |
| Boards and instruments in `mcp/configs` | Only the examples | Copy `devices.toml` and `pytest.test_equipments.*.toml` from the old workspace, or take the [saved settings](tests/all-servers.md#saved-settings) |
| `mcp/configs/server.toml` | Default values | Compare, and take over only what you want |
| `result/`, and your sources in `target_projects/` | Empty, and the small example | They stay in the old workspace. Move the folders of your projects from there, or [clone them](specification/cli-commands.md#lnxdev-cli-project) again |

!!! warning "Do not copy server.toml without reading it"
    It can switch on two things at once: `[issues]` with `hil = true` lets GitHub issues use your **real boards**, and `[db_branch]` **publishes results**. Look at both before you copy them.

!!! note "To develop the server"
    `bash scripts/setup.sh` creates a `.venv` in this repository on Linux or WSL and runs the tests. On Windows, `scripts/setup.ps1` creates it without the tests. The installed server does not need it.

## Connect an Agent

<br/>

Install the agent first, as in [Setup AI Agents](setup-ai-agents.md). [`dev-server`](#the-name-dev-server) is the name of your server in `~/.ssh/config`. An agent connects **only through SSH**, also to a server on the same PC.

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

    What the entry means, and in which files it can be, is in [Setup AI Agents](setup-ai-agents.md#what-the-entry-means).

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
    SSH must log in with a key, because STDIO cannot answer a password prompt. Set it up in [PC to Server](ssh-keys.md#pc-to-server).

!!! success "Next"
    [Install Tools](install-tools.md) if a program of the tests is missing, then [Check Workspace](check-workspace.md).
