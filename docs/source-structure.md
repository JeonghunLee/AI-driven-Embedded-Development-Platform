# Source Structure

<br/>

!!! abstract "Source Structure"
    Where to find what in the repository, and how a tool call passes through the code.
    [MCP Overview](tools/overview.md) · [System Architecture](index.md)

```mermaid
flowchart LR
    AGENT["AI Agent"] --> SSH["SSH <br/> to the server"] -->|STDIO| SERVER["server.py <br/> all MCP tools"]
    SERVER --> LOCKS["Devices <br/> devices, locks, uart, <br/> scpi, gdb, qemu"]
    SERVER --> PIPE["CI / CD / CT <br/> pipeline.py"]
    SERVER --> LLM["Sub Agent <br/> work_queue, work, <br/> llm_mcp, local_llm"]
    CONFIG["config.py <br/> target_boards.toml, server.toml"] --> SERVER

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class AGENT,SSH,CONFIG entry
    class LOCKS,PIPE,LLM result
    class SERVER focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **`server.py`** | Every MCP tool starts here. It only checks the request, and leaves the work to the others |
    | Devices, CI / CD / CT, Sub Agent | The modules that do the work, in `sub_mcp/` and `pipeline_runner/` |
    | `config.py` | Reads the settings again for every call, so a change needs no restart |

## Repository

<br/>

```text
AI-driven-Embedded-Development-Platform/
├── mcp/                             # the MCPs, pipelines, and tests; same folder names as ~/workspace/mcp/ on a server
│   ├── configs/                     # default settings: target_boards.toml, server.toml, test_equipments.<name>.toml
│   │   ├── SKILL.md                 # skill for AI agents: how to make these files
│   │   └── examples/                # complete settings for typical servers, one folder for each, such as BD-ESP32/
│   ├── main_mcp/                    # source of the Main MCP; server.py defines all MCP tools
│   ├── pipeline_runner/             # source that runs pipelines without MCP; hw_ids.toml and ci_cd_ids.toml define IDs, pipeline_runner.toml the settings for all pipelines
│   │   ├── SKILL.md                 # skill for AI agents: how to make a pipeline
│   │   └── PL-<name>/               # one pipeline: PL-<name>.toml, PL-<name>.sh, README.md
│   ├── pytest/                      # tests of the boards; tests.toml: instruments, groups, and time limit
│   │   ├── fixtures/                # combinations of interfaces and instruments
│   │   ├── profilers/               # profilers, such as iperf3
│   │   ├── test_cases/              # the tests, such as test_fixture_001_uart_timing.py
│   │   ├── test_equipments/         # instruments: digilent/, fpga/, ftdi/, saleae/, thermal_camera/, wifi_sniffer/
│   │   ├── test_interfaces/         # communication: fifo/, gpio/, i2c/, jtag/, mdio/, network/, spi/, uart/, usb/
│   │   └── test_tools/              # test tools, such as backtrace, KiCad, and FPGA simulation
│   ├── sub_mcp/                     # source of the Sub MCPs
│   │   ├── boards/                  # Target Board MCP
│   │   ├── build/                   # Build MCP
│   │   ├── docker/                  # Docker MCP
│   │   ├── cli/                     # CLI MCP: commands in a terminal
│   │   ├── debug/                   # Debug MCP
│   │   ├── equipment/               # Equipment MCP
│   │   ├── local_llm/               # Local LLM MCP
│   │   ├── monitor/                 # Monitor MCP
│   │   ├── patch/                   # Patch MCP
│   │   └── profiling/               # Profiling MCP
│   ├── tools/                       # only a README.md; the programs are installed on the server
│   └── unittest/                    # tests of the MCPs themselves; not installed on the server
├── target_projects/                 # as on the server, which gets a copy
│   ├── hello/                       # small firmware for the virtual board: hello.s, Makefile
│   └── esp32-test-firmware/         # firmware of the ESP32, the ESP32-S3, and the virtual ESP32
├── target_tools/                    # hello.toml, esp32-test-firmware.toml: the paths of their cross compilers; the compilers are only on the server
├── target_dockers/                  # Dockerfile.target.esp32.6.1.1, Dockerfile.target.arm.1.0, and Dockerfile.host.tools.1.0: each builds several projects
├── target_reference/                # reference information for target boards: here only README.md and SKILL.md; the designs are downloaded on the server
├── scripts/                         # installation, keys, and checks of the documentation
├── docs/                            # pages of this site
│   └── SKILL.md                     # skill for AI agents: how to write a page; not on the site
├── .github/
│   ├── ISSUE_TEMPLATE/              # forms for issues: CT, pipeline, CI/CD, hardware, patch, feature
│   ├── workflows/                   # CI, site and release, title of issues
│   └── pull_request_template.md
├── .vscode/
│   ├── extensions.json              # the extensions that VS Code offers on your PC
│   └── tasks.json                   # VS Code Tasks, such as Host Setup-2: Install on Server
├── .claude/
│   └── skills/                      # one folder for each skill: lets Claude Code find the SKILL.md in mcp/ and target_*/
├── .agents/
│   └── skills/                      # the same for Codex
├── .codex/
│   └── config.toml                  # connects Codex with lnxdev and the GitHub MCP, through SSH
├── AGENTS.md                        # rules for all AI agents
├── CLAUDE.md                        # loads AGENTS.md for Claude Code
├── README.md                        # overview; some pages of this site include parts of it
├── mkdocs.yml                       # menu and settings of this site
├── pyproject.toml                   # version, dependencies, and commands
├── requirements.txt                 # Python packages for development
├── requirements-apt.txt             # packages of Ubuntu
├── requirements-pcb.txt             # Python packages of the PCB tools
├── LICENSE                          # GPL-3.0
└── LICENSE-EXAMPLES                 # MIT-0 for the examples
```

## Server Modules

<br/>

The source is in `mcp/`, with `main_mcp/` for the Main MCP, `pipeline_runner/` for the pipelines, which are no MCP, and **one folder in `sub_mcp/` for each Sub MCP**, like the folders of the running MCPs in the [workspace](workspace-structure.md#files-of-each-mcp). **Start reading at `server.py`**: it defines every MCP tool in one short function and leaves the work to the other modules.

| Folder | Module | Task |
|---|---|---|
| **`main_mcp/`** | **`server.py`** | Defines the MCP tools, and locks devices for delegated work |
| | `board_channels.py` | The channels of each board with its instruments, and whether a `CT_ID` fits a `BOARD_ID` |
| | `config.py` | Reads `target_boards.toml` and `server.toml` again for every call |
| | `former_names.py` | The names of the pipelines until v0.26.0, so that commands, issues, and older results still find them |
| | **`main_mcp.py`** | The service that always runs: who uses which device and pipeline |
| | `locks.py` | Connects a process with the Main MCP and keeps its device locks |
| | `request_queue.py` | Passes the jobs to the process of a Sub MCP and the answers back; starts the process again |
| | `sub_mcp.py` | Both ends of this connection: the loop of a Sub MCP, and how a client asks it |
| | `process_name.py` | The names of our processes in `ps` and `htop` |
| | `waiting.py` | "waiting for ..." in a terminal, when something needs more than 3 seconds |
| | `channels.py` | Every UART, JTAG, and other channel with its name, its phase, and its mode: real or virtual |
| | `mcp_status.py` | Status of each Sub MCP: `idle`, `used`, `busy`, or `error` |
| | `secrets.py` | Removes passwords, tokens, and keys from the AI logs before they are stored |
| | `queue_plan.py` | When each waiting job starts, from its channels and the time estimates |
| | `job_errors.py` | What is missing for a job, before it starts |
| | `saved_settings.py` | Which settings may be public, and how a new installation gets them back |
| | `make_config.py` | `lnxdev-cli config`: writes the settings of the connected devices |
| | `checklist.py`, `check_settings.py` | `lnxdev-cli config --check`: which programs are installed, and whether the settings match the connected devices |
| **`pipeline_runner/`** | `pipeline.py` | Runs build, deploy, flash, and test, and finds errors and warnings |
| | `pipeline_cli.py` | Runs pipelines without MCP |
| | `script.py`, `step.py` | Run the script of a pipeline, and its command `step` |
| | `bugs.py` | The records of each BUG_ID and PATCH_ID |
| | `patch_apply.py` | Applies an approved patch to the source of the target board, or adds it to a recipe of Yocto |
| | `bug_cli.py` | `lnxdev-cli bug`: the user shows and records bugs |
| | `patch_cli.py` | `lnxdev-cli patch`: the user shows, proposes, approves, merges, and rejects patches |
| | `patch_approval.py` | Asks the owner about a patch in its GitHub issue, and reads the answer: the labels `patch:approved` and `patch:rejected` |
| | `patch_run.py` | What follows an approval, without an AI agent: apply, commit, build (CI), flash (CD), test (CT), and record |
| | `patch_merge.py` | What follows the yes to a merge: join, build, flash, test, and only then push |
| | `builds.py` | The builds that a CI_ID has kept for a CD_ID |
| | `build_environment.py` | Environment of a `CI_ID`: checks the programs before the build, and names their versions for `build.json` |
| | `docker_build.py` | Runs the steps of a `CI_ID` in the container of its project, one build for every 4 processors, and gets or makes the image |
| | `reports.py` | Reports after the last run, for example to the local LLM |
| | `server_info.py` | Describes this server for the page [All Servers](tests/all-servers.md): version, system, programs, boards, tests, and pipelines |
| | `result_folders.py` | Finds the folder of a result: its BOARD_ID, or its HW_ID |
| | `db_branch.py` | Publishes reports on the branches `db_result_00`, ..., see [Execution Results](tests/index.md) |
| | `publish_cli.py` | `lnxdev-cli publish`: sends stored results to the DB Branch later |
| | `direct_tests.py` | Gives tests a result folder that a person has started with pytest itself, or in the Testing view of VS Code |
| | `documents.py` | The report as one HTML or Word file |
| | `job_logs.py` | The stored files of a job by lines, for `get_job_log` |
| | `test_results.py` | Results of the single tests, also from JUnit files |
| | `results.py` | Failure rates, and the result folder of each job |
| | `run_environment.py` | Where a job has run: server, board, its source, and equipment; the first table of every result |
| | `issues.py` | Runs what a labeled GitHub issue asks for: tests, a pipeline, a `CI_ID` or `CD_ID`, the checks of an `HW_ID`, or the test of a bug or patch |
| | `issue_form.py` | Reads the answers of a request form: the title and the labels. Used by GitHub Actions through `scripts/issue_title.py`, and by the server when an issue of the owner has no labels |
| | `github.py` | Installs and starts the official GitHub MCP |
| | `pcb_order.py` | Price and shopping cart of a PCB manufacturer |
| `sub_mcp/boards/` | `board_mcp.py` | The Target Board MCP: single jobs of one reserved board |
| | `board_test.py`, `known_tests.py` | Single tests of `mcp/pytest`: `lnxdev-cli run <CT_ID>`, and the list of all tests |
| | **`devices.py`** | What the server and the commands do with devices: lock, flash, UART commands, power |
| | `uart.py` | Collects UART output of a serial port or virtual board |
| | `console.py` | Logs in on the serial console of a board with Linux |
| | `ssh.py` | Commands on the Linux of a board |
| | `qemu.py` | Virtual boards: Cortex-M3, ESP32, and ARM64 with Linux |
| `sub_mcp/build/` | `build_mcp.py` | The Build MCP: only the build steps of a pipeline |
| | `build_state.py` | Tells whether the source has changed since the last run |
| | `rtl_simulation.py` | Simulates Verilog with Icarus Verilog, and reads the waveform |
| `sub_mcp/profiling/` | `profiling_mcp.py` | The Profiling MCP: single jobs without a board |
| | `kernel_log.py` | Kernel: messages of `dmesg`, of this server or of a board |
| | `kernel_state.py` | Kernel: memory, load, heat, network, and USB from `/proc` and `/sys` |
| | `profiler.py` | App: CPU and memory use of processes, and the profilers of `step --with` |
| | `record.py` | Runs a command while another program records, such as `tcpdump` |
| | `system.py` | CPU, memory, and system information |
| `sub_mcp/docker/` | `docker_mcp.py` | The Docker MCP: watches Docker and its builds, and reports to the Main MCP |
| | `docker_status.py` | Images, versions, use of processors and disk, and whether the settings fit |
| | `docker_cli.py` | `lnxdev-cli docker`: get, exchange, and delete images, and make a new version |
| `sub_mcp/monitor/` | `monitor_mcp.py` | The Monitor MCP: finds dead Sub MCPs, missing cables, and runs without progress |
| `sub_mcp/patch/` | `source_changes.py` | The Patch MCP: records which commit, patches, and other changes are in a build. Its bugs and patches are in `pipeline_runner/bugs.py` |
| `sub_mcp/cli/` | `cli.py` | `lnxdev-cli`: finds out what a command has to start, and starts it |
| | `install_tools.py` | `lnxdev-cli install`: the ESP32 tools, the PCB tools, and the reference boards |
| | `job_log.py`, `kernel.py` | `lnxdev-cli log` and `lnxdev-cli kernel`: a person reads the stored logs of a job, and the kernel |
| | `project.py` | `lnxdev-cli project`: puts the source of the target board into Git |
| | `service.py` | `lnxdev-cli server`: state, restart, and log of the Main MCP |
| | `cli_mcp.py` | The CLI MCP: commands of a terminal come last, and stop when an agent or an issue needs their devices |
| `sub_mcp/debug/` | `gdb.py` | Runs a limited set of GDB commands |
| | `esp32.py` | Finds the ESP32 tools, and joins the parts of an ESP-IDF build into one flash image |
| | `esptool.py` | Writes an ESP32 through its serial port, for a board without a debug probe |
| | `openocd.py` | Flashes, resets, and reads real boards with OpenOCD |
| | `server.py` | `lnxdev-cli debug`: connects the GDB of [VS Code](vs-code-debugging.md) with a board |
| | `elf.py` | Checks firmware files and finds function names |
| | `cortex_m.py` | Explains the fault registers after a crash |
| `sub_mcp/equipment/` | `equipment_mcp.py` | The Equipment MCP: measurements of one reserved instrument |
| | `scpi.py` | Controls power supplies, and reads multimeters |
| | `digilent.py` | Measures with a Digilent device; it has no functions for outputs |
| | `outputs.py` | `lnxdev-cli outputs`: a person allows the outputs of an instrument, or switches them off |
| | `measure.py` | `lnxdev-cli measure`: a person measures with an instrument |
| | `digilent_bus.py` | Sends on SPI and I2C with a Digilent device, only with `allow_outputs = true` |
| | `logic2.py`, `logic_capture.py` | Records with a Saleae through the program Logic 2, and reads edges and protocols |
| | `capture_files.py`, `capture_svg.py`, `capture_vcd.py` | Save a recorded waveform as CSV, for MATLAB, as SVG, and for GTKWave |
| | `thermal.py` | Analyzes the pictures of a thermal camera |
| | `board_parts.py` | Reads the places of the parts from a layout of KiCad, to name a hot part |
| | `usb.py` | Tells apart FTDI chips and other USB adapters without opening them |
| | `port_users.py` | Finds a program that uses a board or instrument without the Main MCP, such as `openocd` in a terminal |
| `sub_mcp/local_llm/` | `llm_mcp.py` | The Local LLM MCP: takes requests from the Main MCP and returns the responses |
| | `local_llm.py` | Talks to Ollama; the model gets and returns only text |
| | `ai_log.py` | Keeps [what each AI was asked](tools/local-llm.md#ai-logs), and hides secrets and source before the DB Branch gets it; `lnxdev-cli ai-log` |
| | `work_queue.py` | The jobs of all agents and their reports |
| | `work.py` | Delegated work: repeats, failure rate, summary, commit, push |
| | `pull_request.py` | Writes pull requests |
| | `models.py` | `lnxdev-cli model`: recommends a model of Ollama for the graphics card, compares the installed ones, and checks and repairs that the graphics card calculates |

## Scripts

<br/>

They are only in the repository, in `scripts/`.

| Script | Task |
|---|---|
| **`install_server.py`** | Installs or updates a server from this PC; it starts `setup_workspace.sh` there |
| `setup.sh`, `setup.ps1` for Windows | Creates the `.venv` for developing the server, and runs the tests; on Windows without the tests |
| **`run_unittests.py`** | Runs the unit tests on the server, for the Task [`Test: Unit Tests on Server`](vs-code-tasks.md#unit-tests-on-server). It starts `run_unittests.sh` there, and after a failure `explain_failures.py` asks the local LLM |
| `setup_linux_board.py` | Run by `lnxdev-cli install linux-board`: makes the small Linux of the virtual ARM64 board |
| `setup_esp_idf.sh` | Run by `lnxdev-cli install esp-idf`: installs esptool, QEMU, GDB, and OpenOCD for the ESP32, and without Docker also ESP-IDF |
| `setup_docker.sh` | Run by `lnxdev-cli install docker`: starts Docker for this account, without the rights of root |
| `setup_host_tools.sh` | Run by `lnxdev-cli install host-tools`: KiCad, ngspice, and Gerbv run in Docker |
| `setup_pcb_tools.sh` | Run by `lnxdev-cli install`: installs FastHenry, FastCap, the symbols of KiCad, a reference board of TI, GNU Radio, openEMS, and Xyce, without `sudo` |
| `setup_wifi_sniffer.sh` | Run by `lnxdev-cli install wifi-sniffer`: gets the source of the firmware for the Wi-Fi sniffer |
| `copy_ssh_key.sh`, `copy_ssh_key.ps1` for Windows, `setup_github_ssh.sh` | Login on the server, and from the server to GitHub, without a password |
| `setup_github_token.sh` | Registers the [Host Token or a Target Token](github-docker-setup.md#github-token): tries it, then saves it |
| `draw_timing.py` | Draws the timing diagrams in `docs/imgs/` |
| `rename_settings.py` | Changes the settings of a server before version 0.26.0, such as `devices.toml`, into `target_boards.toml` and `test_equipments.<name>.toml`. The installation runs it by itself, and keeps the old files |
| `list_tests.py` | Writes the supported tests into the issue form and these pages |
| `check_docs.py` | Checks that the documents agree with the source |
| `site_pages.py` | A hook of MkDocs: old addresses lead to the new ones, no empty space below headings, and IDs in one line |
| `make_html_site.py` | Puts the whole site into one HTML file, see [Documentation Tasks](vs-code-tasks.md#documentation-tasks) |
| `add_results.py`, `show_results.py` | Put the test results of the DB Branches into this site; `--index` names another page for them |
| `issue_title.py` | Title and labels of a request in an issue |
| `issue_messages.py` | [First answer](tools/github-issue-driven-workflow.md#every-request-gets-an-answer) in an issue, and the message for a server that is off |
| `attach_usb.ps1` for Windows | Gives the shared USB devices to WSL, one after another |
| **`target_manual/`** | A template: the [manual of one target board](target-boards.md#manual-of-a-board) as a site of its own. Copy it into the project of the board |
| **`vscode_server/`** | The VS Code files of the server: `tasks.json`, `launch.json`, `settings.json`, and `extensions.json`. Change them here: each installation copies them into `~/workspace/.vscode/` |
| **`vscode_target/`** | VS Code tasks for previewing and building a target manual. `lnxdev-cli project manual` copies them into the manual's `.vscode/` folder |
| `setup_workspace.sh`, `lnxdev-main_mcp.service` | Only used by `install_server.py`: the folders on the server, and the service of the Main MCP |
| `rename_ids.py` | Only used by `setup_workspace.sh`: gives the pipelines and boards of an older server their letters `PL-` and `BD-`, see [ID Structure](id-structure.md#all-ids) |

## Commands

<br/>

`pyproject.toml` defines the commands. The setup script links them in `~/.local/bin`.

| Command | Module | Started by |
|---|---|---|
| **`lnxdev-agent_mcp`** | `server.py` | The AI agent, one process for each connection |
| **`lnxdev-cli`** | `sub_mcp/cli/cli.py` | You: the [one command](specification/cli-commands.md) for everything below, and cron |
| **`lnxdev-main_mcp`** | `main_mcp.py` | `systemd`, always running |
| `lnxdev-pipeline`, `lnxdev-board-test`, `lnxdev-config`, `lnxdev-patch`, `lnxdev-report`, `lnxdev-thermal`, `lnxdev-pcb-order`, `lnxdev-mcp-pr` | - | **Old names** of parts of `lnxdev-cli`. They work until the next release, and tell the new name |
| `lnxdev-pytest` | `process_name.py` | A step of a pipeline: pytest with a name of its own in `htop` |
| `lnxdev-github-mcp` | `github.py` | An agent, and the issue runner, see [GitHub MCP](tools/sub-mcp.md#github-mcp) |
| `lnxdev-mcp-issues` | `issues.py` | cron, see [GitHub Issue-driven Workflow](tools/github-issue-driven-workflow.md) |

All names, also those that `htop` shows, are in [Process Names](workspace-structure.md#process-names).

## Example: Delegated Work

<br/>

!!! info "Process state: state between processes"
    Every connection has its own server process. They share the Main MCP, which knows who uses which device and who waits for it, and files: the job records in `lock_dir` and the results in `result_dir`.

What happens when an agent calls `delegate_work`:

1. `server.py` records the request in `work_queue.py`. The agent is free again.
2. `locks.py` gets the device from the Main MCP, as soon as no other job uses it.
3. `pipeline.py` builds, flashes, and tests, as often as requested.
4. `work.py` calculates the failure rate, and `local_llm.py` lets the model summarize the errors and warnings when its turn in the queue comes.
5. `work.py` commits and pushes, if the agent asked for it and every run passed.
6. `work_queue.py` keeps every result with its time for the report.

## Add an MCP Tool

<br/>

!!! warning "MCP messages: never print to stdout"
    STDIO carries the MCP messages, so a `print` in the server breaks the connection.

1. Write the work in the folder of its MCP. Raise `ToolError` for problems that the agent should read.
2. Add a short function with `@mcp.tool` in `server.py`. Its docstring tells the agents when to use it.
3. Test it in `mcp/unittest/`.
4. Add it to `README.md` and the [MCP Overview](tools/overview.md).

!!! success "Next"
    Run the tests with the Task [`Test: Unit Tests on Server`](vs-code-tasks.md#unit-tests-on-server), or see every tool in the [MCP Overview](tools/overview.md).
