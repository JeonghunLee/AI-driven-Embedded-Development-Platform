# VS Code Tasks

<br/>

!!! abstract "VS Code Tasks"
    Use the installed server from the menu of VS Code instead of typing commands: its tasks, **Run and Debug**, and the tests in the **Testing** view.
    Before: [Linux Server Setup](linux-server-setup.md) · Next: [VS Code Debugging](vs-code-debugging.md)

!!! danger "VS Code Remote: run Host Setup first"
    Run the **Host** Setup first: only then VS Code Remote has its window and its tasks. In the menu entry **Connect to Host**, VS Code itself says "Host" for the server.

A **VS Code Task** is a command that you start from a menu instead of typing it: select **Terminal > Run Task**, and select its name. It asks for what it needs, and can run again without harm. **The window decides where it runs**, and each window shows only its own tasks:

| | **VS Code Host** | **VS Code Remote** |
|---|---|---|
| **Runs on** | Your PC, Windows or Linux | The Linux server |
| **Open in VS Code** | This repository | `~/workspace` on the server, with **Remote-SSH: Connect to Host** |
| **Bottom left of the window** | No server name | `SSH: dev-server` |
| **File with the tasks** | `.vscode/tasks.json` of this repository | `~/workspace/.vscode/tasks.json`; the installation writes it from `scripts/vscode_server/tasks.json` |
| **Setup Tasks** | `Host Setup-1: Copy SSH Key`, an option, and `Host Setup-2: Install on Server` | `Remote Setup-1: Checklist` and `Remote Setup-2: Install Missing Tools` |
| Setup options | `Host Setup: Install venv on this`, `Host Setup: Attach USB to WSL` | `Remote Setup Option A: GitHub Host HTTPS-Token`, `Remote Setup Option B: GitHub Target HTTPS-Token`, `Remote Setup Option B: GitHub Target SSH Key` |
| Other tasks | `Test`, `Firmware`, `Mkdocs` | `CLI`, `Main MCP`, `Project`, `Results`, `Patch`, `Local LLM` |

**You need VS Code Remote (Linux server) only sometimes.** The AI agent runs on your PC, and sends its commands to the server through SSH by itself:

| You want to | VS Code Remote (Linux server) |
|---|---|
| Build, flash, test, and analyze logs | No: ask the AI agent on your PC |
| Install or update the server | No: `Host Setup-2: Install on Server` on your PC |
| Read results | No: on this site if they are [published](tests/index.md), otherwise ask the AI agent |
| Install tools, or give permissions, later | **Yes**: `Remote Setup-2: Install Missing Tools` |
| Click a test and run it | **Yes**: the [Testing view](#tests-in-the-testing-view) |
| Stop a board or a test at a line of its source | **Yes**: [Run and Debug](#run-and-debug) |
| Send older results to GitHub | **Yes**: `Results: Publish` |
| Approve a patch, which only you can do | **Yes**: `Target Patch: Approve` |
| Look at files of the server, or change them yourself | Useful |

!!! info "Blog, in Korean: VS Code"
    | Post | Topic |
    |---|---|
    | [Visual Studio Code](https://ahyuo79.blogspot.com/2020/02/visual-studio-code.html) | Basics and shortcuts |
    | [VS Code Extension](https://ahyuo79.blogspot.com/2022/09/vs-code-extension.html) | Extensions |
    | [VS Code 설정 및 Debug](https://ahyuo79.blogspot.com/2020/06/vs-code-debug.html) | Debug a C program |
    | [VS Code Git 사용법 및 Merge](https://ahyuo79.blogspot.com/2022/03/vs-code-git-merge.html) | Git and merge in VS Code |

    All posts: [IDE-VS Code](https://ahyuo79.blogspot.com/search/label/IDE-VS%20Code)

Instead of the window, `ssh dev-server` in a terminal and [`lnxdev-cli`](specification/cli-commands.md) do the same.

| Group | Tasks | What for | When |
|---|---|---|---|
| **[VS Code Host Tasks](linux-server-setup.md#vs-code-host-tasks)** | `Host Setup-1: Copy SSH Key`, `Host Setup-2: Install on Server` | Install the server, then [check it](linux-server-setup.md#check-the-installation) | Once, and again for an update |
| [Remote Tasks](#remote-tasks) | `Remote Setup-1: Checklist`, `Remote Setup-2: Install Missing Tools`, `Build: ...`, `CLI: ...`, `Main MCP: ...`, `Target Project: ...`, `Results: ...`, `Target Patch: ...` | Use the installed server | Every day |
| [Documentation Tasks](#documentation-tasks) | `Mkdocs: ...` | Read and check this site | When you read or write pages |
| [Development Tasks](#development-tasks) | `Test: ...`, `Firmware: ...` | Change the source of this server | Only for developers |

## Remote Tasks

<br/>

They use the installed server. Run them in **VS Code Remote (Linux server)**, in which `~/workspace` is open. The installation writes them into `~/workspace/.vscode/tasks.json`, each time again:

| Task | What it does | Terminal | Asks for (Default) |
|---|---|---|---|
| **`Remote Setup-1: Checklist`** | Shows [what is installed and what is missing](tool-installation.md#the-checklist) | `lnxdev-cli config --check` | - |
| `Remote Setup-2: Install Missing Tools` | The same, and installs what you choose | `lnxdev-cli config --check --install` | - |
| `Remote Setup Option A: GitHub Host HTTPS-Token` | Tries and saves the [token of this platform](github-docker-setup.md#register-the-host-token), for issues and results | `setup_github_token.sh host` | Token |
| `Remote Setup Option B: GitHub Target HTTPS-Token` | Tries and saves the [token of a target project](github-docker-setup.md#register-the-target-token-or-key), for its push | `setup_github_token.sh target <folder>` | Project (`hello`), token |
| `Remote Setup Option B: GitHub Target SSH Key` | Only for a project of your own: [a key for its Git](linux-server-setup.md) | `setup_github_ssh.sh <folder>` | Project (`hello`) |
| **`CLI: Status`** | Shows what is in use, by whom, and what has an error | `lnxdev-cli status` | - |
| `CLI: List` | Shows all [pipelines](tools/pipeline-runner.md) with their steps, `CI_ID`s, `CD_ID`s, [tests](pytest-framework.md), and your own groups | `lnxdev-cli list` | - |
| **`CLI: Run`** | Runs an ID. Tests run without hardware (`mock`). At the end it asks whether to [show the result on GitHub](tests/index.md#send-a-result-later) | `lnxdev-cli run <ID> --repeat <N>` | ID (`PL-Sim_1-CI-CD-CT-MULTI-Hello-001`), number of runs (`1`) |
| **`CLI: Run CT`** | Runs one test on a [board](tools/mcp-id-channel-management.md#board_id-of-a-test-and-a-pipeline), also with real hardware (`hil`). Then it asks before it starts | `lnxdev-cli run <CT_ID> -m <mode> -b <BOARD_ID> -n <N>` | CT_ID (`CT-UART-001`), mode (`mock`), BOARD_ID (`NoBoard`), number of runs (`1`) |
| `Main MCP: Restart` | Restarts the Main MCP, for example after a change of `lock_dir`. It refuses while a job uses something | `lnxdev-cli server restart` | - |
| `Main MCP: Log` | Only shows the last 50 messages of the Main MCP. It starts nothing: the Main MCP starts by itself with the server | `lnxdev-cli server log` | - |
| **`Local LLM: Check`** | [Does the graphics card calculate](tools/local-llm.md#check-local-llm), and if not, why? | `lnxdev-cli model --check` | - |
| `Local LLM: Fix GPU` | The same, and asks before it removes the cause with `sudo` | `lnxdev-cli model --fix` | - |
| `Local LLM: Recommend Model` | Checks Ollama and the graphics card, and [recommends a model](tools/local-llm.md#which-model) | `lnxdev-cli model` | - |
| `Local LLM: Compare Models` | Lets the models answer, and compares them | `lnxdev-cli model --try` | - |
| `Build: BD-Sim_1` | Builds `hello.elf` for the virtual board | `lnxdev-cli use hello make -C ~/workspace/target_projects/hello` | - |
| `Build: BD-Sim_ESP32` | Builds the ELF file for the virtual ESP32 | `lnxdev-cli run CI-ESP32-002 --no-publish` | - |
| `Build: BD-ESP32` | Builds the ELF file for the real ESP32 | `lnxdev-cli run CI-ESP32-001 --no-publish` | - |
| `Build: BD-ESP32_S3` | Builds the ELF file for the real ESP32-S3 | `lnxdev-cli run CI-ESP32S3-001 --no-publish` | - |
| `Target Project: State` | Shows which of your [projects](workspace-structure.md#target-projects) are in Git | `lnxdev-cli project state` | - |
| `Target Project: Create Git` | Puts one of them into Git, only on this server | `lnxdev-cli project init <PROJECT>` | Project (`hello`) |
| `Target Project: Clone from GitHub` | [Gets another one](specification/cli-commands.md#lnxdev-cli-project) | `lnxdev-cli project clone <address>` | Address (none) |
| `Target Project: Source Changes` | Shows [what is changed](code-modification/patch-management.md#source-in-a-build) in the source of a project now | `lnxdev-cli patch changes --project <PROJECT>` | Project (`hello`) |
| `Target Project: Install Manual` | Installs the [manual of a board](target-boards.md#manual-of-a-board) | `lnxdev-cli project manual` | Board in the terminal |
| `Target Project: Preview Manual` | Serves the manual at `http://127.0.0.1:8000/` through VS Code Remote | `.venv/bin/python -m mkdocs serve -a 127.0.0.1:8000` in the manual folder | Manual (`hello/manual`) |
| `Target Project: Changes in a Build` | The same for a build | `lnxdev-cli patch changes <CI_ID>` | `CI_ID` (`CI-HELLO-001`), for an older build `CI_ID@<commit>` |
| `AI Logs: List` | Shows what the Local LLM and Codex were asked | `lnxdev-cli ai-log` | - |
| `Results: Not on GitHub` | Shows which results are only on this server | `lnxdev-cli publish` | - |
| **`Results: Publish`** | Shows the same list with numbers, and [sends those](tests/index.md#send-a-result-later) that you choose | `lnxdev-cli publish --choose` | The numbers (none) |
| **`Results: Show Log`** | Shows a [stored log](specification/cli-commands.md#lnxdev-cli-log) of a job: build, flash, test, UART, or kernel | `lnxdev-cli log` | The number of the job, then of the file |
| `Remote: Kernel Log` | Shows warnings and errors of the [Linux kernel](linux-analysis.md#dmesg) of this server | `lnxdev-cli kernel` | - |
| `Remote: Kernel State` | Shows [memory, load, temperature, network, and USB](linux-analysis.md#proc-and-sys) of this server | `lnxdev-cli kernel --state` | - |
| **`Equipment: Measure`** | [Measures](test-framework/test-equipment.md#measure-by-hand) voltage, current, a waveform, or digital signals. It drives no pin | `lnxdev-cli measure` | The numbers of the instrument and of the measurement |
| **`Equipment: Allow Outputs`** | Lets tests [drive the pins of an instrument](test-framework/test-equipment.md#allow-the-outputs), or switches that off again. Only you do this, with the wires in view | `lnxdev-cli outputs` | The number of the instrument, then `y` or `n` |
| `Target Bug: List` | Shows the open [bugs](code-modification/bug-management.md) of all projects | `lnxdev-cli bug` | - |
| **`Target Bug: Record`** | [Records a bug](code-modification/bug-management.md#record-a-bug-yourself) after a failed test | `lnxdev-cli bug add` | The number of the job, title, root cause, place in the source, then `y` or `n` |
| **`Target Patch: Propose`** | [Records your own change](code-modification/patch-management.md#propose-your-own-change) of the source as a patch | `lnxdev-cli patch propose` | The number of the bug, one line about the change, then `y` or `n` |
| `Target Patch: List All` | Shows every [patch](code-modification/patch-management.md) of all projects, below its project and boards | `lnxdev-cli patch list --all` | - |
| `Target Patch: List Target` | Shows the patches of one project, which you choose by its number | `lnxdev-cli patch list --target` | The number of the project, in the terminal |
| `Target Patch: Approve` | Shows each patch of a project that waits, and asks `y/n`; then applies and tests the approved ones. Only you do this, and you need no `PATCH_ID` | `lnxdev-cli patch approve` | The number of the project if several wait, then `y` or `n` |
| **`Target Patch: Merge`** | Shows verified patches that can be merged, and asks `y/n` for each one. Then the server runs CI, CD, CT, and the whole pipeline of the board, and merges only if all pass. Only you do this | `lnxdev-cli patch merge` | The number of the project, then `y` or `n` |

`CLI: Run` is a command, so it [comes last](tools/device-locks.md#commands-come-last): it stops when an AI agent or a GitHub issue needs its board. If the board is in use, it says [by whom and since when](specification/cli-commands.md#if-something-is-in-use).

## Run and Debug

<br/>

Press ++f5++ in **Run and Debug** to debug the selected test or board. For a board, VS Code runs its `Build:` task first. The build uses no hardware. The page [VS Code Debugging](vs-code-debugging.md) shows the menu and the [extensions](vs-code-debugging.md#extensions) that the window needs.

## Tests in the Testing View

<br/>

!!! tip "Testing view: refresh tests when the view is empty"
    Select **Refresh Tests** at the top of the view, or reload the window. If the tests are still missing, install the server again: it writes `settings.json`.

The installation also writes `~/workspace/.vscode/settings.json`. In **VS Code Remote (Linux server)**, the flask symbol (**Testing**) then shows all [tests of the boards](pytest-framework.md), and a click runs one, a file, or all of them:

| Question | Answer |
|---|---|
| **What do I need?** | The extension **Python** of Microsoft, installed on the server: `Install in SSH: dev-server` |
| Which Python? | That of the installed server, `~/.local/share/lnxdev-mcp/bin/python`. Nothing else has to be installed |
| With real hardware? | No, all tests run as `mock`. For `hil`, ask the AI agent, or use a [GitHub issue](tools/github-issue-driven-workflow.md) |
| Where is the result? | In `~/workspace/result` with a `RUN_ID`, as after every other run |
| **How does it get to GitHub?** | VS Code gives pytest no terminal, so nobody can answer a question there. **Python Test Log** in **Output** shows the `RUN_ID`; send it with the task `Results: Publish` |

## Documentation Tasks

<br/>

Run them in any window, also on Windows. They need the packages of `requirements.txt` in `.venv`:

| Task | What it does |
|---|---|
| **`Mkdocs: Serve 8000`** | Shows this site with the [test results](tests/index.md) on <http://127.0.0.1:8000>, and shows every change at once |
| `Mkdocs: Build Strict` | Builds the site and fails on warnings, before a commit |
| `Mkdocs: One HTML File` | Puts the whole site into `mkdocs-site.html`, to send it to somebody: menus, search, and pictures work in it without a web server and without the internet |

### Target Manual Tasks

In the server workspace, run [`Target Project: Install Manual`](target-boards.md#manual-of-a-board) and select the board. The installer copies `scripts/vscode_target/tasks.json` to `.vscode/tasks.json` inside the generated `manual/` or `manual-<BOARD>/` folder.

Open that manual folder as a VS Code workspace. Its tasks work on Linux and Windows.

| Task | What it does |
|---|---|
| `Manual: Preview` | Serves the board manual at <http://127.0.0.1:8000/> |
| `Manual: Build` | Runs MkDocs in strict mode and writes the generated site to `site/` |

## Development Tasks

<br/>

For everybody who changes the source of this server, in the window of your PC (**VS Code Host**):

| Task | Runs on | What it does |
|---|---|---|
| **`Test: Unit Tests on Server`** | Windows or Linux | Tests this source on the server, many tests at the same time. It asks for the server; ++enter++ takes `dev-server` |
| `Firmware: Build Examples` | Linux or WSL | Builds `hello.elf` and `crash.elf` in `target_projects/hello` |

### Unit Tests on Server

**It needs no AI agent.** Start the task, and read the end of its output:

```mermaid
flowchart LR
    subgraph PC["Your PC: VS Code Host"]
        A["Task <br/> Test: Unit Tests on Server"]
    end
    subgraph SERVER["Linux server"]
        B["pytest: many tests <br/> at the same time"]
        C{"Failed?"}
        D["Local LLM <br/> names the errors"]
    end
    E["Result in the <br/> terminal of VS Code"]
    A -->|"the files as they are now, <br/> through SSH"| B --> C
    C -->|"no"| E
    C -->|"yes"| D --> E
    classDef pc fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef run fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class A,E pc
    class B,C run
    class D focus
    style PC fill:#1c7ed611,stroke:#1c7ed6
    style SERVER fill:#2f9e4411,stroke:#2f9e44
```

The picture shows the way of one start: the PC only sends the source and shows the result, and the server does the work.

| Question | Answer |
|---|---|
| **Which source** | The files as they are now, also those that you have not committed, but none that Git ignores |
| **How many at once** | As many as the server has CPU cores, less two |
| **Where** | In `~/.cache/lnxdev-mcp/unittest` on the server. The installed server and the workspace do not change, and no real board is used |
| **The first time** | It installs the Python packages of the tests, which takes longer |
| **After a failure** | The local LLM lists each failed test with its line and its error. This can be wrong: the output of pytest is above it. Without `[local_llm]`, only pytest answers |
| **Only some tests** | In a terminal: `python scripts/run_unittests.py dev-server mcp/unittest/test_thermal.py` |

!!! success "Next"
    [VS Code Debugging](vs-code-debugging.md): stop a test or a board at a line of its source.
