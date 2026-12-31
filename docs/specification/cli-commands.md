# CLI Commands

<br/>

!!! abstract "CLI Commands"
    The command `lnxdev-cli`, its options, and its exit codes. **For builds, flashing, and tests, use an AI agent or a GitHub issue instead**: commands are for the administration of the server.
    [System Specification](overview.md) · [Configuration](configuration.md) · [Process Names](../workspace-structure.md#process-names) · [MCP Tools](../tools/overview.md)

## Use an MCP Tool Instead

<br/>

??? question "MCP tools: why not a command?"
    The agent, the issue, and the command all ask the Main MCP, but a command [comes last](../tools/device-locks.md#commands-come-last): it waits behind all agents and issues, and stops when one of these needs its board. For a run that takes hours, a GitHub issue is the best way: it needs no open connection and no terminal.

You ask the AI agent, and it calls the tool. A [GitHub issue](../tools/github-issue-driven-workflow.md) does the same without an agent:

| You want | MCP tool of the AI agent | Form of a GitHub issue |
|---|---|---|
| **Build** | `build_project("CI-HELLO-001")` | CI/CD Request |
| **Bring a build onto the board** | `run_pipeline("CD-HELLO-001")` | CI/CD Request |
| **Run a pipeline** | `run_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001")` | PL Request |
| Repeat it, to find a rare failure | `delegate_work("PL-Sim_1-CI-CD-CT-MULTI-Hello-001", repeat=100)` | PL Request, with the number of runs |
| **Test a board** | `run_test("CT-UART-001")` | CT Request |
| **Check a design** | `run_test("DV-ERC-001")` | HW Request |
| See what is in use | `get_mcp_status` | - |
| See the latest results | `get_job_results`, `get_job_log` | The answer in the issue |

## One Command

<br/>

**`lnxdev-cli`** is the only command that you type. It is in `~/.local/bin`:

| Command | What it does |
|---|---|
| **`lnxdev-cli list`** | All pipelines, `CI_ID`s, `CD_ID`s, and tests; for a pipeline, a `CD_ID`, and the `hil` tests also their channels and who has them now (`busy`), and an `error` if something is missing now |
| **[`lnxdev-cli run <ID>`](#lnxdev-cli-run)** | Runs an ID. **Not recommended**: use an [MCP tool](#use-an-mcp-tool-instead) or an issue |
| **`lnxdev-cli status`** | What is in use, who waits, the latest results, and all Sub MCPs |
| [`lnxdev-cli use <device> <command>`](#lnxdev-cli-use) | Reserves a board, an instrument, or a project while a command runs |
| [`lnxdev-cli debug <board>`](../vs-code-debugging.md) | Connects GDB with a board. **You do not type it**: Run and Debug in VS Code starts it |
| [`lnxdev-cli config`](#lnxdev-cli-config) | Settings of connected devices, and the checklist |
| [`lnxdev-cli install`](#lnxdev-cli-install) | What Ubuntu does not have, such as the ESP32 tools, the PCB tools, and the reference boards |
| **[`lnxdev-cli docker`](../tools/sub-mcp.md#docker-mcp-commands)** | Images that build the projects: state, get, exchange, new version, and clean up |
| [`lnxdev-cli server state`, `restart`, `log`](#lnxdev-cli-server) | The Main MCP as a service |
| **[`lnxdev-cli project`](#lnxdev-cli-project)** | Puts the source of the target board into Git, and makes the [manual of a board](../target-boards.md#manual-of-a-board) |
| [`lnxdev-cli issues`](../tools/github-issue-driven-workflow.md) | Looks for new GitHub issues now, instead of waiting for `cron` |
| [`lnxdev-cli patch`](#lnxdev-cli-patch) | Shows, [approves](../code-modification/patch-management.md#approve-a-patch), [merges](../code-modification/patch-management.md#merge-a-patch), and rejects patches. Only you may do this |
| **[`lnxdev-cli ai-log`](#lnxdev-cli-ai-log)** | What the Local LLM and Codex were asked, and what they answered |
| **[`lnxdev-cli publish`](#lnxdev-cli-publish)** | Sends stored results to GitHub, so that the site shows them. Nothing runs again |
| `lnxdev-cli report html`, `docx`, `install` | [Report](../tools/pipeline-runner.md#reports) of a job as HTML or Word |
| **[`lnxdev-cli model`](#lnxdev-cli-model)** | Which model of Ollama fits the graphics card, and gives the right answers? |
| [`lnxdev-cli pr`](../tools/local-llm.md#write-pull-requests) | A pull request that the local LLM writes, only if you want one |
| **[`lnxdev-cli outputs`](../test-framework/test-equipment.md#allow-the-outputs)** | Lets tests drive the pins of an FTDI or Digilent device, or switches that off again. Needs a terminal and your `y` |
| `lnxdev-cli thermal` | [Thermal images](../tools/sub-mcp.md#thermal-images-of-the-target-board) |
| `lnxdev-cli pcb-order look`, `price`, `cart`, `state` | [Order the board](../hardware/pcb-layout-drc.md#order-with-pcbway) |

`lnxdev-cli <name> --help` shows all options, for example `lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001 --help`.

??? question "Commands: why one command?"
    Every command goes the same way: `lnxdev-cli`, the [CLI MCP](../tools/device-locks.md#commands-come-last), the Main MCP. So there is one lock, one place in the line, and one message if something is in use.

#### Without an AI Agent

These commands do what an AI agent does with an MCP tool. All of them ask for what you do not name:

| Command | What it does | VS Code Task |
|---|---|---|
| **[`lnxdev-cli log`](#lnxdev-cli-log)** | Shows the stored files of a job, and searches in them | `Results: Show Log` |
| **[`lnxdev-cli kernel`](#lnxdev-cli-kernel)** | Kernel messages, or the state of `/proc` and `/sys` | `Remote: Kernel Log`, `Remote: Kernel State` |
| **[`lnxdev-cli measure`](#lnxdev-cli-measure)** | Measures with an instrument. It drives no pin | `Equipment: Measure` |
| **[`lnxdev-cli bug`](#lnxdev-cli-bug)** | Shows the bugs, or records one after a failed test | `Target Bug: List`, `Target Bug: Record` |
| **[`lnxdev-cli patch propose`](#lnxdev-cli-patch)** | Records your own change of the source as a patch | `Target Patch: Propose` |

#### If Something Is in Use

The command ends with the exit code `2`, and tells who has it:

```text
IN USE BY ANOTHER JOB: nothing more was started
  In use   BD-ESP32
  Used by  Claude Code
  For      debug the UART
  Since    2026-01-15 10:00:00
  To wait  add --wait 600, in seconds
  See all  lnxdev-cli status
```

With `--wait`, it says why it waits, and again if the reason changes.

#### Old Names

They still work, but a later release removes them. Each one tells its new name:

| Old name | Now |
|---|---|
| `lnxdev-pipeline`, `lnxdev-board-test` | `lnxdev-cli list`, `lnxdev-cli run` |
| `lnxdev-main_mcp status`, `use` | `lnxdev-cli status`, `use` |
| `lnxdev-config`, `lnxdev-patch`, `lnxdev-report`, `lnxdev-thermal`, `lnxdev-pcb-order`, `lnxdev-mcp-pr` | `lnxdev-cli config`, `patch`, `report`, `thermal`, `pcb-order`, `pr` |
| `bash scripts/setup_esp_idf.sh`, `setup_pcb_tools.sh` | `lnxdev-cli install esp-idf`, `lnxdev-cli install copper libraries` |
| `systemctl --user` and `journalctl` for `lnxdev-main_mcp` | `lnxdev-cli server state`, `restart`, `log` |

#### Started by the Server or the Agent

!!! note "`lnxdev-mcp-issues`: it has no options"
    It looks once for new issues, runs them, and ends. Its settings are in [`[issues]`](configuration.md#issues).

You do not type them:

| Process name | What it does | Used by |
|---|---|---|
| **[`lnxdev-main_mcp serve`](../tools/main-mcp.md)** | Main MCP | `systemd` |
| **[`lnxdev-agent_mcp`](../ai-agent-setup.md#connect-an-agent)** | Connection of one AI agent | The AI agent |
| [`lnxdev-github-mcp`](../tools/sub-mcp.md#github-mcp) | [GitHub MCP](../tools/sub-mcp.md#github-mcp) | The AI agent |
| [`lnxdev-mcp-issues`](../tools/github-issue-driven-workflow.md) | [Tests from GitHub issues](../tools/github-issue-driven-workflow.md). By hand: `lnxdev-cli issues` | cron |
| [`lnxdev-pytest`](../pytest-framework.md) | Pytest of the installed server | A step of a pipeline |

## Options

<br/>

**Every option of every command is here**, each with its default.

### lnxdev-cli run

!!! warning "`lnxdev-cli run`: not recommended"
    It [comes last](../tools/device-locks.md#commands-come-last), and stops when an agent or an issue needs its board. It is for a quick try, and for `cron`. The AI agent uses `run_pipeline`, `delegate_work`, or `run_test`.

The first two letters of the ID say what runs, so the ID comes first and its options after it:

| ID | What runs | Example |
|---|---|---|
| `PL-` | A [pipeline](../tools/pipeline-runner.md) | `lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001` |
| `CI-`, `CD-` | One build, or bringing one onto the board | `lnxdev-cli run CD-HELLO-001@6a48ae7` |
| `CT-`, `DV-` | [Tests](../pytest-framework.md): one, a group, or a group of your own | `lnxdev-cli run "CT-UART-*"` |
| `HW-` | All checks of one [design](../hardware/overview.md): each `DV_ID` that belongs to it | `lnxdev-cli run HW-PCB-FILTER-001` |

| Option | Meaning | Default |
|---|---|---|
| `-n`, `--repeat` | Number of runs | `1`; with `-t`, as many as fit |
| `-t`, `--minutes` | Start no further run after this time | No limit |
| `-i`, `--interval` | Run interval: time between two runs, in seconds | `sec_run_interval` in the settings of the pipeline or of the tests, else `0` |
| `-x`, `--stop-on-failure` | End at the first run that fails | All runs |
| `-c`, `--continuous` | After a passed run, only test again while the source stays the same | All steps |
| `-b`, `--board` | Another board from `boards` of the pipeline | Its `device` |
| `-m`, `--fixture-mode` | `mock` or `hil` | What the pipeline sets |
| `--test-id` | Only this test, or a group such as `CT-UART-*`, if the script of the pipeline uses `$TEST_ID` | All of its tests |
| `-w`, `--wait` | Wait for a device or project that is in use, in seconds, and go on after an agent or an issue has needed it | `0`: end at once |
| `--worktree` | Folder name, only if `directory` has `{worktree}` | None |
| `--json` | One JSON report at the end, with `statistics`, `folder`, and `runs`. The saved report has more, see [Result Data Format](result-data-format.md) | Text |
| **`--approved`** | The user has approved this run on real hardware | Asks in a terminal, and wants the word `yes`; without a terminal it stops |
| **`--publish`**, `--no-publish` | Send the result to the DB Branch, which can be public, or do not ask for it | Asks at the end, if a person started it in a terminal, without `--json`, and `[db_branch]` is set; `report = ["db-branch"]` sends it anyway |

Tests have no `--continuous`, `--worktree`, and `--test-id`. Their `--fixture-mode` is `mock` by default.

### lnxdev-cli use

`lnxdev-cli use --wait 600 BD-ESP32 <command>` reserves a device, or a project such as `hello`, while this command runs.

| Option | Meaning | Default |
|---|---|---|
| `--wait` | Wait for a device that is in use, in seconds. It stands **before** the device | `0`: end at once |

### lnxdev-cli config

Without options, it shows the entries for connected devices and changes nothing.

| Option | Meaning | Default |
|---|---|---|
| **`--check`** | Checklist of programs, permissions, and devices | Off |
| `--install` | With `--check`: asks which of the missing programs to install, and installs them | Only shows them |
| `--write` | Write the new entries. Existing ones are never changed, only with `--restore`: then the old file stays as `<name>.before-restore` | Only shows them |
| `--board NAME=PORT` | Add a board with its UART. Can be repeated | None |
| `--product NAME=PRODUCT` | Name what an FTDI chip is built into. Can be repeated | None |
| `--example [NAME]` | Show an [example](../workspace-structure.md#example-settings), or with `--write` add it | Without a name: lists them |
| `--supported` | Supported boards, chips, and instruments | Off |
| `--server` | The description of this server | Off |
| `--publish` | With `--server`: send it to the DB Branch, which can be public | Only shows it |
| `--restore SERVER` | The [saved settings](../tests/all-servers.md#saved-settings) of a server; with `--write`, take them | Off |
| `--version N` | With `--restore`: an earlier version, 1 to 5 | `1`: the newest |
| `--repository OWNER/NAME` | With `--restore`: where the DB Branches are | `[db_branch]` in `server.toml` |

### lnxdev-cli install

`lnxdev-cli install` shows the names, and `lnxdev-cli install esp-idf` installs one of them, without `sudo` (only `docker` can need it): the tools for the ESP32 into `target_tools`, what runs on a board into `target_projects`, the reference boards into `target_reference`, and only tools into `mcp/tools`:

| Name | What it installs | Size |
|---|---|---|
| `esp-idf` | `esptool`, QEMU, GDB, and OpenOCD for the ESP32. **Without Docker** also ESP-IDF with its compilers | **0.3 GB**, without Docker 6 GB |
| `esp-idf-full` | The same with ESP-IDF and its compilers, **an option** to build also when Docker does not run | 6 GB |
| `docker` | [Docker](../github-docker-setup.md#docker-images) of this account, to build a project in a container. Only its packages of Ubuntu need `sudo` | 0.3 GB, and the images |
| `host-tools` | [KiCad, ngspice, and Gerbv in Docker](../toolchains.md#host-tools-in-docker), instead of their packages of Ubuntu | 0.7 GB, the image |
| `wifi-sniffer` | Source of the firmware for an ESP32-S3 that listens to the Wi-Fi of a board. It is not written to a board | 20 MB |
| `linux-board` | Small Linux for the [virtual ARM64 board](../tools/virtual-board.md) `BD-Sim_Linux` | 15 MB |
| `copper` | FastHenry, FastCap, and the impedance of tracks | 0.2 GB |
| `libraries` | Symbols and footprints of KiCad | 0.4 GB |
| `boards` | [Reference boards](../hardware/pcb-layout-drc.md) of TI and Espressif, into `target_reference` | 90 MB |
| `gnuradio`, `openems`, `xyce` | [Simulation](../hardware/circuit-simulation.md) of signals, fields, and large circuits | 2.4 GB, 3 GB, 3 GB with its libraries |

What Ubuntu has, such as `gdb`, comes with `lnxdev-cli config --check --install`.

### lnxdev-cli docker

The images that build the projects, explained in [Docker MCP](../tools/sub-mcp.md#docker-mcp):

--8<-- "docs/tools/sub-mcp.md:docker-commands"

`<FILE>` is a name such as `target.arm.1.0`. Without `[FILE]`, `build` makes all images that a project needs.

### lnxdev-cli model

Checks Ollama and the graphics card, and [recommends a model](../tools/local-llm.md#which-model). It downloads nothing and changes no setting; only `--fix` does, after you agree.

| Option | Meaning | Default |
|---|---|---|
| None | Shows whether Ollama answers and uses the graphics card, and the largest model that fits | - |
| **`--check`**, `-c` | Only: [does the graphics card calculate](../tools/local-llm.md#check-local-llm), how fast, and if not, why? The exit code is `0` only if all of the model is in it | - |
| **`--fix`**, `-f` | The same, and if the graphics card does not calculate: shows the commands, asks, and removes the cause with `sudo` | - |
| `--memory <GB>`, `-m` | Memory of the graphics card, if Ollama runs on another computer or on Windows | Read from this computer |
| `--try [<model> ...]`, `-t` | Each model does small tasks, and a program checks the answers | All installed models |
| `--repeat <N>`, `-n` | With `--try`, how often each model does each task | `1` |

### lnxdev-cli server

The Main MCP starts by itself with the server, and again when it stops. These are only for a problem:

| Command | What it does |
|---|---|
| `lnxdev-cli server state` | Does it run, and does it start by itself? |
| `lnxdev-cli server restart` | Restarts it, for example after a change of `lock_dir`. While a job uses something, it refuses with the exit code `2` and names the job |
| `lnxdev-cli server log` | Its last 50 messages; `-n 200` or `--lines 200` for more |

### lnxdev-cli project

The sources of the target boards are in `~/workspace/target_projects/`, [one folder for each](../workspace-structure.md#target-projects). Each one needs Git for [Source in a Build](../code-modification/patch-management.md#source-in-a-build) and for [patches](../code-modification/patch-management.md) on a branch:

| Command | What it does |
|---|---|
| **`state [NAME]`** | Is it in Git, who commits, and where is it pushed? Changes nothing. Default: all projects |
| **`init [NAME]`** | Makes a Git repository of the files that are there. It is only on this server; nothing goes to GitHub. Default: `project` in `server.toml` |
| `clone <address> [NAME]` | Gets another source from GitHub into a new folder. Default: the name of the repository. A folder that is there is never changed |
| `manual [BOARD_ID]` | Makes the board manual in its project. Without `BOARD_ID`, choose a board in the terminal. |

The [`Target Project: Install Manual` VS Code Task](../vs-code-tasks.md#target-manual-tasks) runs this command. The first board manual goes into `manual/` in the target project. A second board in the same project gets `manual-<BOARD>/`. Each manual includes its own `.vscode/tasks.json` for preview and build. Running the command again for the same board keeps the existing manual and its edits.

`init` and `clone` ask for your name and e-mail address if Git does not know them, and set them only for this project. `init`, `clone`, and `manual` end with exit code `2` while a job uses something.

### lnxdev-cli publish

Results in `~/workspace/result` go to GitHub by themselves only [in some cases](../tests/index.md#send-a-result-later). This command sends the others later:

| Command | What it does |
|---|---|
| **`lnxdev-cli publish`** | Only shows which results are not on GitHub yet, the newest 20 |
| **`lnxdev-cli publish <RUN_ID> ...`** | Sends these results |
| `lnxdev-cli publish --latest <N>`, `-l` | Sends the newest `N` that are not there yet, from 1 to 100. Default: none |
| `lnxdev-cli publish --again <RUN_ID>` | Sends a result once more that is there already, for example so that an older one also gets its [recordings for GTKWave](../hardware/signal-waveform-analysis.md). Default: it stays as it is |
| `lnxdev-cli publish --choose` | Shows the same list with numbers, and asks which ones to send. Default: it only shows them |

| Exit code | Meaning |
|---|---|
| `0` | All are sent, or were there already |
| `1` | At least one was not sent; the reason is shown |

### lnxdev-cli patch

It shows the patches, and only people approve or reject them with it:

| Command | Meaning |
|---|---|
| **`list`** | The patches of all projects that wait for you or for their test |
| **`list --all`** | Every patch of every project, below its project and boards |
| **`list --target`** | Only one project, which you choose by its number, with all of its patches. Or name it: `list <PROJECT>`, `list <BOARD_ID>` |
| **`approve`** | **You need no `PATCH_ID`:** choose the project by its number, then answer `[y/n]` for each patch that waits. Or name it: `approve <PROJECT>`, `approve <BOARD_ID>`. Here `n` is an answer, not a mistake |
| `show <PATCH_ID>` | The bug, its cause, and the change |
| **`propose [BUG_ID]`** | [Records your own change](../code-modification/patch-management.md#propose-your-own-change) of the source that is not committed yet. `--summary`, `-m`: what it changes. Default: it asks. It approves nothing |
| **`approve <PATCH_ID> ...`** | Shows each patch and asks `[y/n]`, then [applies and tests](../code-modification/patch-management.md#what-happens-after-your-approval) them. Needs a terminal; waits up to 4 hours for a board or project in use. A patch that was already answered in its GitHub issue is refused |
| **`merge`** | Merges verified patches: choose the project by its number, then answer `[y/n]` for each one. The server [tests it again](../code-modification/patch-management.md#merge-a-patch) together with the branch of the bug, then runs the whole pipeline of the board, and pushes only if all pass. Or name it: `merge <PATCH_ID>`, `<PROJECT>`, `<BOARD_ID>`. Needs a terminal |
| `apply <PATCH_ID> ...` | Applies and tests an approved patch again, such as after an interruption. It waits up to 4 hours for a board or project in use |
| `--no-publish`, with `approve`, `merge`, and `apply` | Keep the result on the server. Default: send it to the [DB Branch](../tests/index.md#server-and-db-branch), which can be public |
| `reject <PATCH_ID> "<reason>"` | Refuses it. It stays in the records |
| **`changes`** | What is changed in the source now, see [Source in a Build](../code-modification/patch-management.md#source-in-a-build) |
| `changes <CI_ID>`, `<CI_ID>@<build>` | What is in the source of a kept build; without `@` the newest one |
| `--project <name>`, `-p`, with `changes` | The source of another project in `target_projects`. Default: `project` in `server.toml` |
| `--since <build>`, `-s`, with `changes` | Also the commits and files after an earlier build. Default: not listed |
| `--diff`, `-d`, with `changes` | Also the change that is not committed. Default: only the files |

It ends with `0`, or with `1` after a mistake, another answer than yes, or a patch that is not verified. See [Approve a Patch](../code-modification/patch-management.md#approve-a-patch).

### Other Commands

??? info "`lnxdev-cli thermal`: options"
    --8<-- "docs/tools/sub-mcp.md:thermal-options"

    With the layout of KiCad:

    --8<-- "docs/tools/sub-mcp.md:thermal-parts"

??? info "`lnxdev-cli pr`: options"
    --8<-- "docs/tools/local-llm.md:pr-options"

??? info "`lnxdev-cli pcb-order`: options"
    For the board, with `price` and `cart`; `look` has only `--size`:

    --8<-- "docs/hardware/pcb-layout-drc.md:order-options"

    Only for `price`, for the shipping:

    --8<-- "docs/hardware/pcb-layout-drc.md:order-address"

    Only for `cart`:

    | Option | Default | Values |
    |---|---|---|
    | `--days` | Required | Days of production, from the answer to `price` |
    | **`--approved`** | Not approved | A person has allowed this upload of the design |

`list`, `status`, and `issues` have no options. These have their own page, and all their options are here:

| Command | What it needs | Default |
|---|---|---|
| `lnxdev-cli debug <board> [ELF]` | The board, and for a virtual one the ELF file | A real board goes on with its own firmware |
| `lnxdev-cli report html`, `docx` `[RUN_ID]` | Nothing more | The latest job |
| `lnxdev-cli report install` | Nothing: downloads Pandoc once | - |
| `lnxdev-cli thermal <image.csv>` | A CSV file of a thermal camera | Options below |
| `lnxdev-cli pr` | The local LLM | Options below |
| `lnxdev-cli pcb-order look`, `price`, `cart` `<board.zip>` | The Gerber files | Options below |
| `lnxdev-cli pcb-order state <order>` | The order number | - |

#### lnxdev-cli log

It needs no lock, because it only reads stored files:

| Command | Meaning |
|---|---|
| **`lnxdev-cli log`** | Choose one of the newest 20 jobs by its number, then a file |
| `lnxdev-cli log <RUN_ID> <FILE>` | This file. A part of the `RUN_ID` is enough if only one job has it |
| `--latest` | The newest job. Default: it asks |
| `--search <regex>`, `-s` | Only the lines with this text. Default: all lines |
| `--lines <N>`, `-n` | At most so many lines, up to 1000. Default: `200`. It prints the command for the next part |
| `--start <N>` | Begin at this line. Default: `1` |

#### lnxdev-cli kernel

It only reads:

| Command | Meaning |
|---|---|
| **`lnxdev-cli kernel`** | Warnings and errors in the kernel log of this server |
| **`lnxdev-cli kernel <BOARD>`** | The same of a board with Linux. It reserves the board while it reads |
| `--state` | Memory, load, temperature, network errors, disk, and USB. Default: the messages |
| `--level err`, `warn`, `info`, `-l` | This level and all more important ones. Default: `warn` |
| `--limit <N>`, `-n` | Only the newest, up to 1000. Default: `100`. It says how many older ones it does not show |

#### lnxdev-cli measure

It reserves the instrument, measures, and releases it. It drives no pin and switches no output on:

| Command | Meaning |
|---|---|
| **`lnxdev-cli measure`** | Choose the instrument and the measurement by their numbers |
| `lnxdev-cli measure <NAME> voltage`, `current` | Digilent (voltage only) or power supply |
| `lnxdev-cli measure <NAME> wave` | Waveform of a Digilent, as SVG, CSV, and VCD |
| `lnxdev-cli measure <NAME> logic` | Digital signals of a Digilent or Saleae: edges and frequency |
| `lnxdev-cli measure <NAME> value` | The multimeter |
| `--channel <N>`, `-c` | The channel; several times for `wave` and `logic`. Default: `1` for `wave`, `0` for `logic` |
| `--rate <N>`, `-r`, `--samples <N>` | Samples per second and their number, for `wave`. Default: `1000000` and `8000`, so 8 ms |
| `--range 5`, `50` | Input range in volts, for `wave`. Default: `50` |
| `--trigger <V>`, `-t`, `--edge rising`, `falling` | Begin at an edge of this voltage, for `wave`. Default: no trigger; `rising` |
| `--seconds <N>` | Length for `logic`. Default: that of the settings for a Saleae, `0.01` for a Digilent |

#### lnxdev-cli bug

A person records here what an AI agent records with `report_bug`:

| Command | Meaning |
|---|---|
| **`lnxdev-cli bug`** | The open bugs; `--all`, `-a` also the closed ones |
| `lnxdev-cli bug show <BUG_ID>` | Everything about one |
| **`lnxdev-cli bug add [RUN_ID]`** | [Records a bug](../code-modification/bug-management.md#record-a-bug-yourself). Default: choose a failed job by its number |
| `--title`, `-t`, `--cause`, `-r`, `--place`, `-p` | Answers its questions in advance. Default: it asks |

#### lnxdev-cli ai-log

What the Local LLM and Codex were asked, and what they answered. The [result page of a job](../tools/local-llm.md#ai-logs) shows what the Local LLM was asked about its logs; everything else stays on the server.

| Command | What it does |
|---|---|
| **`lnxdev-cli ai-log`** | Lists the newest requests |
| `lnxdev-cli ai-log --number <N>`, `-n` | So many of them. Default: `20` |
| **`lnxdev-cli ai-log <ID>`** | Shows one request with its whole prompt and answer |
| `lnxdev-cli ai-log --add codex` | Stores a request to an AI that does not work through this server: `codex` or `claude`. Default: it only shows them |

| Option of `--add` | Meaning | Default |
|---|---|---|
| `--model <name>` | Its model | Required |
| `--what <text>` | The work in a few words | Required |
| `--prompt <file>`, `--answer <file>` | The files with the prompt and the answer | Required |
| `--seconds <N>` | How long it took | `0`, not known |
| `--private` | The input after the task has source, so it and the answer stay on the server | Off |

## Exit Codes

<br/>

For scripts and `cron`:

| Exit code of `lnxdev-cli run` | Meaning |
|---|---|
| **`0`** | Every run passed |
| **`1`** | At least one run failed |
| **`2`** | Not run, or not to the end: a wrong name or option, a missing approval, a device that is in use, or an agent or issue that needed it |
| `130` | Ended with `Ctrl+C`. The board is released |

**All other commands:** `0` is good, and a wrong option is always `2`.

| Command | `0` | `1` | `2` |
|---|---|---|---|
| `list`, `status` | Shown | - | The settings are wrong, or the Main MCP does not answer |
| `use`, `debug` | The exit code of the command that ran | Unknown device or command, or its own exit code | The device is in use |
| `config` | Also when `--check` lists something missing | A mistake in the settings | - |
| `install` | Installed | Not installed; or the exit code of its script | An unknown name |
| `docker` | Good | Docker has a problem, or something does not fit | - |
| `model` | `--check`: all of the model is in the graphics card | It is not, or Ollama does not answer | - |
| `server` | Good | No `systemd`; or the exit code of `systemctl` | `restart`: a job uses something |
| `project` | Good | A mistake; nothing was changed | `init`, `clone`: a job uses something |
| `issues` | All answered, or another one is running already | At least one was not answered | - |
| `log`, `kernel`, `measure`, `bug` | Shown or recorded | Not done, with the reason; also when the board or instrument is in use | - |
| `patch`, `report`, `pr` | Done | Not done, with the reason | - |
| `publish` | All are on GitHub | At least one was not sent | - |
| `thermal`, `pcb-order` | Done | - | Not done, with the reason |

!!! success "Next"
    Where the settings of these commands are: [Configuration](configuration.md).
