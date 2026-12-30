# Pipeline Runner

<br/>

!!! abstract "Pipeline Runner"
    Runs **two or more steps in order**, from the first to the last, and reports the result: build (**CI**), deploy and flash (**CD**), and test (**CT**).
    One command in a terminal, an MCP tool, or a GitHub issue starts it, and the **Main MCP** registers it. The agent analyzes only the **errors and warnings**. A single test is a job of [Pytest](../pytest-framework.md).
    [CI/CD/CT Pipeline](../pipeline/overview.md) · [Pipeline Plan](../pipeline-plan.md) · [GitHub Issue-driven Workflow](github-issue-driven-workflow.md)

## What Is a Pipeline

<br/>

A **pipeline** connects **at least two steps**, runs them one after another, and reports the result. Repeating it is an option.

It is a **macro**: a fixed list of steps, written once in a file and started with one command. Each step starts only when the one before has ended.

!!! info "Pipeline IDs: `PIPELINE_ID` and `CT_ID`"
    Both are explained in [ID Structure](../id-structure.md#all-ids).

    | | **PIPELINE_ID** | **CT_ID** |
    |---|---|---|
    | **What it names** | A pipeline: **several steps** in order | **One test**: a single check |
    | Example | `PL-Sim_1-CI-CD-CT-MULTI-Hello-001`, `PL-ESP32-CI-CD-CT-MULTI-Debug-001`, `PL-NoBoard-CT-MULTI-Mock-001` | `CT-UART-001` |
    | Where the name comes from | The folder in `mcp/pipeline_runner/`: `PL-Sim_1-CI-CD-CT-MULTI-Hello-001/PL-Sim_1-CI-CD-CT-MULTI-Hello-001.toml` | The marker of the test in `mcp/pytest/`: `CT`, the group, and a number |
    | Run it | `run_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001")` | `run_test("CT-UART-001")` |
    | Results | [Pipeline Results](../tests/pipeline-results.md) | [CT Results](../tests/ct-results.md) |

    **A pipeline can contain tests:** one of its steps then runs one or many CT_IDs. `PL-Sim_1-CI-CD-CT-MULTI-Hello-001` runs `CT-UART-001` among its other steps, `PL-NoBoard-CT-MULTI-Mock-001` runs many, and `PL-NoBoard-CI-Size-001` has none, because it only builds and measures the size. See [CT_IDs in a Pipeline](#ct_ids-in-a-pipeline).

```mermaid
flowchart LR
    subgraph REQ["REQUEST: one of these"]
        RA["AI Agent <br/> through SSH"]
        RG["GitHub Issue <br/> label PIPELINE_ID:PL-Sim_1-CI-CD-CT-MULTI-Hello-001"]
        RP["Command, comes last <br/> lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001"]
    end
    RA & RG & RP --> MAIN["MAIN MCP <br/> registers the job, <br/> gives its channels <br/> phase: busy"]
    MAIN -.- SUB["Sub MCPs <br/> left out here"]
    MAIN ==>|start| CI["CI <br/> Build"]
    CI --> CD["CD <br/> Deploy, then flash"]
    CD --> T1["CT <br/> Test Interface <br/> UART, GDB"]
    T1 -->|only after a failure| T2["Check <br/> Test Equipment <br/> power, scripts"]
    T1 --> ISSUES["ERRORS AND <br/> WARNINGS"]
    T2 --> ISSUES
    ISSUES -->|result| MAIN
    ISSUES --> FIX["AI Agent <br/> analyzes and fixes"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef skip fill:none,stroke:#868e96,stroke-dasharray:5 5
    class SUB skip
    class RA,RG,RP,FIX entry
    class CI,CD,T1,T2,ISSUES result
    class MAIN focus
    style REQ fill:#1c7ed611,stroke:#1c7ed6,stroke-width:2px
```

!!! info "Main MCP: every request goes through it"
    An AI agent, a GitHub issue, and a command all ask the **Main MCP**, which registers the job and gives the board. A command [comes last](device-locks.md#commands-come-last). So two requests never use the same board at the same time. The Sub MCPs are left out in the picture, because a pipeline runs its steps itself.

| Part | What it does | Example |
|---|---|---|
| **CI** | Builds the firmware | `make` |
| **CD** | Deploys the files and flashes the board | `hello.elf` on `BD-Sim_1` |
| **CT** | Tests the running board, once or many times | Wait for `tick` on the UART |
| Check | Looks for the cause, only after a failure | Measure the supply voltage |
| **Report** | Lists errors, warnings, and the failure rate | `report.md`, `report.json` |

Not every part is needed, but one step alone is not a pipeline: the runner refuses it. Use a single job for it:

| You want | Use | MCP tool of the AI agent |
|---|---|---|
| **Several steps in order**, such as build, flash, and test | Pipeline | `run_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001")`, or `delegate_work` |
| The same, many times | Pipeline with `repeat` | `delegate_work` with `repeat = 10` |
| **One test, also many times** | [Board test](../pytest-framework.md) of the Target Board MCP | `run_test("CT-UART-001", repeat=100)` |
| **Only a build** | A [`CI_ID`](../pipeline/ci-cd-ct.md#define-a-ci_id), with the [Build MCP](sub-mcp.md#build-mcp) | `build_project("CI-HELLO-001")` |

#### Channels of a Pipeline

**A pipeline tells the Main MCP before it starts which [channels](sub-mcp.md#status-channel-and-phase) it uses.** While it runs, their phase changes:

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    P["PL-ESP32-CI-CD-CT-MULTI-Full-001 <br/> names its channels"] --> M["MAIN MCP <br/> phase of each: <br/> idle?"]
    M -->|"no: wait"| M
    subgraph RUN["Its board: IF-TA-UART and IF-TA-JTAG are busy from the start to the end"]
        B["CI <br/> CI-ESP32-001"] --> D["CD <br/> CD-ESP32-001"] --> T["CT <br/> tests"]
    end
    M ==>|"yes: start"| B
    T --> E["All idle <br/> the next job starts"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef used fill:#e6498033,stroke:#e64980,stroke-width:2px
    classDef idle fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class P entry
    class M focus
    class B,D,T used
    class E idle
    style RUN fill:#e6498011,stroke:#e64980,stroke-dasharray:5 5
```

| When | Phase of its channels |
|---|---|
| **Before the start** | Is one of them `busy`, a job of `delegate_work` or an issue waits in line, and starts by itself. `run_pipeline` needs the lock of its board before, with `lock_device` |
| **From the start to the end** | Those of its board and instruments are `busy`: `IF-TA-*`, `IF-EQ-*`, `IF-MO-*` |
| A cable is gone | `missing`, with the place where it was. **Before the start, the pipeline then gets an [error](main-mcp.md#errors-before-the-start)** and does not begin |
| **At the end** | All are `idle`; one whose cable is gone stays `missing` |

!!! warning "One common channel or build folder is enough: the second pipeline waits"
    Two pipelines run at the same time **only when they have no channel, no `CI_ID` or `CD_ID`, and no build folder in common**. A CI has [no channel](sub-mcp.md#status-channel-and-phase); a CD needs those of its board. Otherwise the second one waits in line, and starts by itself when the first one has ended.

    | Two pipelines | In common | At the same time? |
    |---|---|---|
    | `PL-ESP32-CI-CD-CT-MULTI-Full-001` and `PL-Sim_Linux-CD-CT-UART-Boot-001` | Nothing | **Yes** |
    | `PL-ESP32-CI-CD-CT-MULTI-Full-001` and `PL-ESP32-CT-MULTI-Check-001` | `IF-TA-UART-ESP32-…`, `IF-TA-JTAG-ESP32-…` | **No**, the second waits |
    | `PL-Sim_1-CI-CD-CT-MULTI-Hello-001` and `PL-Sim_1-CI-CD-CT-UART-Stress-001` | `IF-MO-UART-Sim_1` | **No**, a virtual board is a board too |
    | Two with different `CI_ID`s of one source, each with its own [`build_folder`](../pipeline/ci-cd-ct.md#define-a-ci_id) | Nothing | **Yes** |
    | Two with the same `CI_ID`, or without `build_folder` in the same source | The `CI_ID` or the source | **No**, until the first has kept its build or has ended |

See the channels of all pipelines before you start one:

```console
$ lnxdev-cli list
PL-ESP32-CI-CD-CT-MULTI-Full-001: HIL BD-ESP32, in ~/workspace/target_projects/hello
  channels: IF-TA-JTAG-ESP32-0403:6010-A, IF-TA-UART-ESP32-0403:6010-B
PL-Sim_Linux-CD-CT-UART-Boot-001: MOCK BD-Sim_Linux, in ~/workspace/target_projects/linux-arm64
  channels: IF-MO-UART-Sim_Linux
```

An agent reads the same in `channels` of `get_pipelines`, and the report of each run has them in its table **Environment**.

#### Why Use a Pipeline

Most work on a board is the same few steps, again and again. With single MCP tools the AI agent decides before **every step**; with a pipeline it decides **once**.

```mermaid
flowchart TB
    subgraph Tools["Single MCP tools: the agent takes part in every step, and each call goes through the MAIN MCP"]
        direction LR
        A1["AI Agent"] --> B1["Build"] --> A2["AI Agent"] --> F1["Flash"] --> A3["AI Agent"] --> T1["Test"] --> A4["AI Agent"]
    end
    subgraph Pipe["Pipeline: the agent takes part at the start and the end"]
        direction LR
        P1["REQUEST <br/> AI Agent, issue, command"] --> M1["MAIN MCP"] --> B2["Build"] --> F2["Flash"] --> T2["TEST <br/> repeated"] --> R["REPORT"] --> P2["AI Agent"]
    end
    Tools ~~~ Pipe

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class A1,A2,A3,A4,P1,P2 entry
    class M1 focus
    class B1,F1,T1,B2,F2 result
    class T2,R focus
    style Tools fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style Pipe fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

**Build and deploy are not required.** A pipeline can also have only tests, for a board that is ready:

```mermaid
flowchart TB
    subgraph All["Build, deploy, and test: after a change of the source"]
        direction LR
        S1["REQUEST"] --> MA["MAIN MCP"] --> B["CI <br/> Build"] --> F["CD <br/> Deploy, flash"] --> T["TEST"] --> R1["REPORT"]
    end
    subgraph Only["Only tests: the board already has its firmware"]
        direction LR
        S2["REQUEST"] --> MO["MAIN MCP"] --> T1["TEST 1 <br/> CT-UART-002"] --> T2["TEST 2 <br/> CT-JTAG-001"] --> T3["TEST 3 <br/> CT-ESP32-001"] --> R2["REPORT"]
    end
    All ~~~ Only

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class S1,S2 entry
    class MA,MO focus
    class B,F build
    class R1,R2 result
    class T,T1,T2,T3 focus
    style All fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style Only fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | Pipeline | When | Example |
    |---|---|---|
    | **Build, deploy, and test** | The source has changed | `PL-Sim_1-CI-CD-CT-MULTI-Hello-001`, `PL-ESP32-CI-CD-CT-MULTI-Debug-001` |
    | **Only tests** | The firmware stays the same, and several tests run in a fixed order | `PL-NoBoard-CT-MULTI-Mock-001`, `PL-ESP32-CT-MULTI-Check-001` |

    You choose the steps, for example also only build and deploy. A **single** test needs no pipeline: `run_test("CT-UART-001")`.

??? question "Pipeline: what it gives you"
    | Reason | What it means |
    |---|---|
    | **Fast repetition** | No language model between two steps, so a test can run hundreds of times, for example during the night |
    | **Same order every time** | The steps run strictly one after another, so two runs can be compared |
    | **Rare failures** | Many equal runs show how often a test fails, for example 3 of 100 |
    | Fewer tokens | The agent reads one report with errors and warnings, not the output of every step |
    | No AI agent needed | A person, `cron`, or GitHub Actions starts the same command. Only the Main MCP has to run |
    | Safe sharing | The board is reserved for the whole run, and nobody else can use it in between |
    | Time for other work | The agent can write code while the pipeline runs |

!!! tip "Pipeline: when not to use one"
    For a **single new question**, such as reading one register after a crash, use the MCP tools. If you repeat the same steps, make a pipeline of them.

#### Role of the AI Agent

An AI agent works in two ways, and chooses one for each task:

| | **1. Pipeline** | 2. MCP tools |
|---|---|---|
| For | Known steps, often repeated | One new question, for example after a failure |
| With | `run_pipeline`, `delegate_work`, or a GitHub issue | `lock_device`, `write_uart`, `run_gdb`, `read_register`, ... |
| The agent | Chooses or writes the pipeline, asks the user for approval, and analyzes the report | Reads each result and decides on the next step |
| Does not | Take part in the steps, count the runs, or decide pass or fail | Repeat the same steps by hand: make a pipeline of them |

## Configure

<br/>

The name of a pipeline follows a rule, such as `PL-ESP32-CI-CD-CT-MULTI-Full-001`: see [Name of a Pipeline](../id-structure.md#name-of-a-pipeline).

**Each pipeline has its own folder** in `~/workspace/mcp/pipeline_runner/`, so it is managed separately. The folder, the settings, and the script have the same name:

```text
mcp/pipeline_runner/
├── pipeline_runner.toml   # settings for all pipelines
├── ci_cd_ids.toml         # every CI_ID and CD_ID
├── hw_ids.toml            # every HW_ID, the versions of the designs
└── PL-Sim_1-CI-CD-CT-MULTI-Hello-001/
    ├── PL-Sim_1-CI-CD-CT-MULTI-Hello-001.toml      # settings of this pipeline
    ├── PL-Sim_1-CI-CD-CT-MULTI-Hello-001.sh        # its steps, from top to bottom
    └── README.md          # what it is for
```

!!! success "Real boards: the main pipeline passed on 2026-12-26"
    `PL-ESP32-CI-CD-CT-MULTI-Debug-001` **passed** on 2026-12-26 on `Server-JH`. `PL-ESP32-CI-CD-CT-MULTI-Full-001`, and those with Check, Profile, Crash, and Radio, **passed** on 2026-12-27, and `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` on 2026-12-28. See [Pipeline Results](../tests/pipeline-results.md).

!!! tip "Pipeline example: copy and rename its folder and files"
    Copy the folder of the pipeline that is closest to yours, and give the folder, the `.toml`, and the `.sh` the new name. Then write the `README.md` for it. Pipelines for a board with Linux and a bench with instruments come with the [example settings](../workspace-structure.md#example-settings).

These pipelines are ready; the installation adds them:

| Pipeline | What it does | Hardware |
|---|---|---|
| **`PL-Sim_1-CI-CD-CT-MULTI-Hello-001`** | Builds the example firmware, flashes it onto the virtual board `BD-Sim_1`, and tests it | None |
| `PL-NoBoard-CT-MULTI-Mock-001` | Runs many CT_IDs in a fixed order: connections, instruments, board | None |
| `PL-NoBoard-CI-CT-MULTI-Check-001` | CI of a small C library: build, size, unit test, memory errors, thread errors, coverage | None |
| `PL-NoBoard-CI-CT-MULTI-Profile-001` | Measures the same program with time, strace, callgrind, and massif | None |
| `PL-NoBoard-CI-Size-001` | Only CI: builds the example firmware and fails when it grows too much | None |
| `PL-Sim_1-CI-CD-CT-GDB-Crash-001` | A firmware crashes on purpose on `BD-Sim_1`, and GDB finds the place and the wrong address | None |
| `PL-Sim_1-CI-CD-CT-UART-Stress-001` | Short and long texts to `BD-Sim_1`, also after a pause; made for many runs | None |
| `PL-Filter-DV-MULTI-Design-001` | Circuit diagram, layout, simulation, tracks, and files for the factory, in this order | None |
| `PL-AM62A7_Custom-DV-MULTI-Design-001` | An own circuit board from the one of TI for the AM62A7: circuit, parts, layout, signals, and files for the factory; see [Reference Board of TI](../hardware/pcb-layout-drc.md#reference-board-of-ti) | None |
| `PL-ESP32_S3_Custom-DV-MULTI-Design-001` | An own circuit board from the one of Espressif for the ESP32-S3: circuit, parts, reset, and files for the factory; see [Board with an ESP32-S3](../hardware/pcb-layout-drc.md#board-with-an-esp32-s3) | None |
| `PL-FPGA-DV-RTL-Logic-001` | Simulates an FPGA: one part, its connection, then all together | None |
| `PL-NoBoard-CT-THERMAL-Check-001` | Temperatures of a circuit board, with images of an imitated camera | None |
| `PL-NoBoard-CT-MULTI-Network-001` | TCP and UDP inside the server, and its slow services | None |
| `PL-Server-Check-001` | Looks which programs are installed, and whether the Main MCP answers; changes nothing | None |
| `PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001` | Builds the ESP32 firmware and tests it on a virtual ESP32, see [ESP32](esp32.md) | None |
| `PL-Sim_ESP32-CI-CD-CT-UART-Full-001` | The same only with IDs: `CI_ID`, `CD_ID`, and `CT_ID`. The tests talk to the firmware in QEMU | None |
| `PL-Sim_Linux-CD-CT-UART-Boot-001` | Starts Linux on a virtual ARM64 board, and checks memory, kernel, and network on its console, see [Virtual Board With Linux](virtual-board.md#virtual-board-with-linux) | None |
| `PL-ESP32-CI-CD-CT-MULTI-Full-001` | CI, CD, and tests of the real ESP32, only with IDs | **Real, needs an approval** |
| `PL-ESP32-CI-CD-CT-MULTI-Debug-001` | The steps of `PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001` on the real ESP32: writes its flash, then tests its UART and JTAG | **Real, needs an approval** |
| `PL-ESP32-CT-MULTI-Check-001` | Checks in less than a minute whether the real ESP32 is healthy | **Real, needs an approval** |
| `PL-ESP32-CT-ESP32-Crash-001` | Lets the ESP32 crash and hang on purpose; it names the cause and starts again | **Real, needs an approval** |
| `PL-ESP32-CT-MULTI-Profile-001` | Memory, tasks, and functions of the ESP32 | **Real, needs an approval** |
| `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` | CI, CD, and tests of the real ESP32-S3 through its USB-UART. It replaces the firmware of the Wi-Fi sniffer | **Real, needs an approval** |
| `PL-ESP32-CT-MULTI-Radio-001` | An ESP32-S3 listens to the Wi-Fi of the ESP32 | **Two real boards, needs an approval** |

`PL-Sim_1-CI-CD-CT-MULTI-Hello-001` is the simplest one, on a [Virtual Board](virtual-board.md):

```toml
# PL-Sim_1-CI-CD-CT-MULTI-Hello-001.toml
device = "BD-Sim_1"
firmware = "hello.elf"
```

```bash
# PL-Sim_1-CI-CD-CT-MULTI-Hello-001.sh
step build make                                  # CI
step flash                                       # CD
step boot --expect "tick"                        # CT
step echo --send "#" --expect "#"
step print --gdb "break print" --gdb "continue" --gdb "bt" --expect "print"
step hot-spots --profile 3
```

!!! danger "Development server scripts: only reviewed files belong in `mcp/pipeline_runner/`"
    A script can run anything on the development server. Only files that the user has reviewed belong in `mcp/pipeline_runner/`.

**You decide what is in it:** CI, CI / CD, CI / CD / CT, or only CT, with two steps or more.

| Rule | Detail |
|---|---|
| Names | Without a TOML file and a script with the name of the folder, the pipeline does not run |
| **Failure** | The first step that fails ends the script. It counts, even if the script goes on with `|| true` |
| **Number of steps** | A script with only one step is refused before it starts; one without a step fails |
| `on_failure` | A function of the script that runs once after a failure, to find its cause. Only measure and read in it: nothing checks this |
| Change | Used by the next run, without a restart; a running one keeps its version, which is also in its result folder |
| Mistake in a file | Only this pipeline cannot run; `get_pipelines` and `lnxdev-cli list` show the reason |

### Settings

`pipeline_runner.toml` has the settings that all pipelines share. A pipeline can set them again for itself.

<!-- --8<-- [start:pipeline-settings] -->
| Setting | For all | Meaning |
|---|---|---|
| **`tools`** | Yes | Folders with programs, such as compilers. Those of the pipeline are searched first, then the common ones |
| **`report`** | Yes | Where to report besides the result folder, see [Reports](../tools/pipeline-runner.md#reports) |
| `directory` | Yes | Where the script starts |
| `timeout_seconds` | Yes | Limit of the whole script, 3600 by default |
| `sec_run_interval` | Yes | [Run interval](../pytest-framework.md#speed-of-the-repetition): time between two runs when the pipeline is repeated, 0 to 600. 0 by default, as fast as possible |
| **`device`** | No | The `BOARD_ID` of the pipeline, or `"NoBoard"`. Every pipeline has one. `delegate_work` locks the board; before `run_pipeline`, the agent locks it |
| `boards` | No | Other boards that the same firmware is meant for, such as `["BD-B"]`. `-b BD-B` chooses one. Only list boards with the same chip and the same wiring |
| `firmware` | No | ELF file for `step flash` and for the symbols of GDB |
| `uses` | No | Instruments that the script uses besides the power supply of the board; the run locks them |
| `test_groups` | No | Your own names for several CT_IDs, for example `smoke = ["CT-UART-001", "CT-USB-*"]` for `--test-id smoke` |
| `uses_hil` | No | Instruments that a CT_ID or a group uses, locked only with `--fixture-mode hil`, for example `"CT-FTDI-*" = ["ft2232"]` |
<!-- --8<-- [end:pipeline-settings] -->

#### Reports

The report goes to these places after a run. A report that fails never changes the result.

| Place | When | What |
|---|---|---|
| **`result/<BOARD_ID>/<RUN_ID>/`** | Always | `report.md` for people, `report.json` for agents, and all logs |
| Who started it | Always | Each step, and the result folder |
| **Main MCP** | Always | The latest 50 jobs, in `get_job_results`; `lnxdev-cli status` shows the newest 5 |
| One file for people | `report = ["html"]`, `["docx"]` | `report.html` or `report.docx` for Word, with the pictures in it, see below |
| Local LLM | `report = ["local-llm"]` | A summary of the errors and warnings in `report.md`, once after the last run |
| **DB Branch on GitHub** | `report = ["db-branch"]` | The report and SVG captures, on this site as well, see [Execution Results](../tests/index.md) |
| DB Branch, only for this run | `--publish` of `lnxdev-cli run` | The same, without a change of the settings |
| GitHub issue | Label `test:start` | See [GitHub Issue-driven Workflow](github-issue-driven-workflow.md). It needs no `report` |

`report.md` has one row for **each test** of all runs: how often it passed and failed, and between which limits its values were. The tests of `mcp/pytest/` do this by themselves. For other test programs, let them write a **JUnit** file whose name starts with `$RUN_PREFIX`:

```bash
step unit pytest --junitxml "$RUN_PREFIX-test-unit.xml"       # also: ctest --output-junit, gtest --gtest_output=xml:
```

One file for somebody without access to the server:

| Command | What it does |
|---|---|
| `lnxdev-cli report install` | Once: downloads Pandoc into `mcp/tools`, without administrator rights |
| **`lnxdev-cli report html`** | Writes `report.html` of the latest job |
| `lnxdev-cli report docx <RUN_ID>` | Writes `report.docx` of this job |

### Steps

A step has a name and does one thing. A name can tell its stage, such as `build.kernel` or `deploy.app`; `build`, `deploy`, and `flash` do so by themselves. All others are tests. With `--continuous`, the steps of build and deploy are skipped while the source stays the same.

<!-- --8<-- [start:step-options] -->
| Option of `step` | In the table below |
|---|---|
| No option, only a command | `command` |
| **`--ci CI_ID`**, **`--cd CD_ID`** | Not in the table: only for scripts, see [Combine Them](../pipeline/overview.md#combine-them) |
| **`--test CT_ID`** or `DV_ID`, `--mode mock` or `hil` | Not in the table: only for scripts, see [CT_IDs in a Pipeline](../tools/pipeline-runner.md#ct_ids-in-a-pipeline) |
| `--expect`, `--send`, `--power`, `--gdb` | The same name |
| `--uart "..."`, `--ssh "..."` | `uart_command`, `ssh_command` |
| **`--measure INSTRUMENT`**, `--channels 1,2` | `measure`, `channels`, see [Measure in a Step](../tools/pipeline-runner.md#measure-in-a-step) |
| **`--spi INSTRUMENT`**, **`--i2c INSTRUMENT`** | `spi`, `i2c`, with `address`, `read`, and `hertz`, see [Send on SPI and I2C](../tools/pipeline-runner.md#send-on-spi-and-i2c) |
| `--profile`, `--timeout`, `--off-seconds` | `profile_seconds`, `timeout_seconds`, `off_seconds` |
| **`--pause SECONDS`** or **`--pause-ms MILLISECONDS`**, for every step | `sec_pause_in_run` or `msec_pause_in_run`, see [Pause in Run and Run Interval](../tools/pipeline-runner.md#pause-in-run-and-run-interval) |
| `--with TOOL`, before a command: `perf`, `memcheck`, `helgrind`, `massif`, `callgrind`, `gprof`, `uftrace`, `strace`, `ltrace`, `gdb`, `time`, `vmstat`, `pidstat`, `iostat`, `tcpdump`, `usbmon`, `ftrace`, `bpftrace`, `lttng`. `bpftrace=FILE.bt` runs [your own eBPF program](../test-framework/profilers.md#your-own-ebpf-program) | `profiler`, see [Test Tools](../test-framework/test-tools.md) and [Profilers](../test-framework/profilers.md) |
| `--min NAME=NUMBER`, `--max NAME=NUMBER` | `values` |
<!-- --8<-- [end:step-options] -->

Scripts know the folders of `server.toml` as variables, such as `$PROJECT_DIR` and `$MCP_DIR`, and also `$DEVICE`, `$FIRMWARE`, `$RUN_DIR` (the folder of the job), and `$RUN_PREFIX`, with which each file of this repetition starts, for example `"$RUN_PREFIX-log-server.txt"`.

#### CT_IDs in a Pipeline

**One pipeline can run many CT_IDs**, in the order that you choose. A step runs one CT_ID, several with commas, or a group. A DV_ID works in the same way:

```bash
step interface --test "CT-UART-*,CT-JTAG-*"
step board     --test "CT-ESP32-001" --mode hil
```

`--test` runs `lnxdev-pytest "$MCP_DIR/pytest/test_cases" --test-id ...`, which older scripts write themselves.

| Name | What it is | Where its results are |
|---|---|---|
| **PIPELINE_ID** | The name of the pipeline, for example `PL-NoBoard-CT-MULTI-Mock-001` | [Pipeline Results](../tests/pipeline-results.md), with the CT_IDs inside it |
| **CT_ID** | One test, for example `CT-UART-001`; it can run alone or in several pipelines | [CT Results](../tests/ct-results.md), with the PIPELINE_ID that ran it |

`PL-NoBoard-CT-MULTI-Mock-001` is an example that needs no hardware: connections, then instruments, then the board.

!!! abstract "Fixtures in a pipeline"
    A CT_ID with a [fixture](../test-framework/fixtures.md) is **one step**. Inside it, the fixture can use several devices at the same time, such as one board that sends and another one that listens. The next step starts when the fixture has closed all of them.
    Name every instrument of the fixture in `uses`, so that it stays reserved during the whole run.

!!! note "USB-UART: the runner keeps it open for `device`"
    The runner keeps the USB-UART of `device` open, for `--expect` and for the log. For a step with `lnxdev-pytest`, it closes the USB-UART first and opens it again afterwards. So `--expect` and CT_IDs work in the same pipeline.
    Write `lnxdev-pytest` directly in the step. Hidden in a function that `bash -c` calls, the runner does not recognize it and keeps the USB-UART.
    What the board prints during such a step is in the log of the tests, and after the step also in `run-001-log-uart.log`. A later `--expect` does not see it.
    Another program that opens the USB-UART, such as `esptool`, fails in a pipeline with `device`. Leave out `device` there, and reserve the adapter with `uses = ["ft2232"]`.

### Pause in Run and Run Interval

!!! abstract "Order"
    **Steps always run one after another**, from top to bottom. The runner accepts only one step at a time: the next one starts when the one before it has ended. So no two steps use the board at the same time.

!!! note "Run timing: a pause is inside a run; an interval is between runs"
    A **run** goes once through all steps. A **pause in run** is inside a run, before one step. A **run interval** is between two runs. `-n 3` makes three runs with one [`RUN_ID`](../id-structure.md), and their files begin with `run-001`, `run-002`, and `run-003`.

In these pictures **time goes to the right**, and the server and **each device have their own row**. The signal is high while a step runs there. Every pipeline with a build starts on the server: `build`, then `flash`, then the tests.

#### Pause in Run

![Two rows: the server builds, then the board has flash, a pause of 2 seconds, boot, a pause of 5 seconds, and echo](../imgs/timing_pause.svg)

A pause in run is **inside** a run, before one step. Here, `boot` has `--pause 2`, and `echo` has `--pause 5`.

#### Run Interval

![Two rows: run 1 with build, flash, and boot, an interval of 5 seconds, and run 2 with all steps again](../imgs/timing_interval.svg)

The run interval is **between** two runs. It is counted from the end of a run, and there is none after the last one. With `0`, run 2 starts at once. The second build is short, because the source is the same.

#### Run Interval with --continuous

![Two rows: only run 1 has build and flash, runs 2 and 3 have only the test boot](../imgs/timing_continuous.svg)

With `--continuous`, only run 1 builds and flashes. The others only test, until a run fails or the source changes. The next two pictures use it as well. The run interval stays the same.

#### Board and Instrument

![Three rows: after boot there is a pause of 3 seconds, then the step measure uses the board and the instrument digilent at the same time](../imgs/timing_instrument.svg)

An instrument is one more row. The step `measure` uses both devices at the same time. The steps themselves still run one after another.

Without a pause, `measure` starts as soon as `boot` has passed. **The time between them is a setting of the step `measure`**, in seconds or in milliseconds:

| Variable | In the script of a pipeline | Unit | Example |
|---|---|---|---|
| **`sec_pause_in_run`** | `--pause 3` | Seconds, also `0.5` | A supply that has to settle, a network that comes up |
| **`msec_pause_in_run`** | `--pause-ms 300` | Whole milliseconds | A short time after the board is ready |

Use only one of them for a step: with both, the step fails and says so.

```bash
# boot ends when the board prints "Ready"
step boot    --expect "Ready"
# sec_pause_in_run = 3: starts 3 seconds after boot
step measure --pause 3 --measure digilent --channels 1 --min volts=3.2
# msec_pause_in_run = 300: starts 300 ms after measure
step again   --pause-ms 300 --measure digilent --channels 1 --min volts=3.2
```

In the [older format](#steps-in-target_boardstoml), they have their own names:

```toml
[pipelines.PL-A.test.measure]
measure = "digilent"
channels = ["1"]
values = { volts = { min = 3.2 } }
sec_pause_in_run = 3        # or msec_pause_in_run = 300
```

!!! warning "Pause timing: milliseconds are the shortest time, not exact"
    | Pause that was set | Real time between two steps |
    |---|---|
    | `--pause-ms 300` | **332 to 403 ms**, in 5 runs on Server-JH on 2026-12-29 |

    The pause is never shorter. Starting the next step takes about 30 to 100 ms more, and opening an instrument comes on top. So a pause of 5 ms makes no difference. To measure how long the board needs to start, use [`CT-BENCH-003`](../test-framework/test-equipment.md#bench-tests): the instrument records from before power on.

| Wait for | Use | When |
|---|---|---|
| **A text of the board** | `--expect "Ready"` of `boot`, and no pause | The board says when it is ready. This is the best: never too short, and never longer than needed |
| **A fixed time** | `sec_pause_in_run` or `msec_pause_in_run` of `measure` | Nothing tells when the value is stable, such as a voltage, a current, or a temperature |
| **Both** | As in the example | The board is ready, but the value needs a moment more |

#### Two Pipelines at Once

![Pipeline PL-A uses BD-A and digilent, and pipeline PL-B uses BD-B at the same time with another interval](../imgs/timing_two_pipelines.svg)

`PL-A` and `PL-B` have no [channel](#channels-of-a-pipeline) in common, so they run at the same time, each with its own run interval. If both needed `BD-A`, the second one would [wait](device-locks.md).

!!! info "Pause timing: compare pause in run with run interval"
    | | **Pause in Run** | **Run Interval** |
    |---|---|---|
    | Where | Before **one step** | Between **two runs** |
    | For what | The board needs time inside a run, for example until its power is stable or its network is up | The board or an adapter needs time to recover before everything starts again |
    | Setting | **`sec_pause_in_run`** or **`msec_pause_in_run`** of the step: `--pause 2`, `--pause-ms 300` | `sec_run_interval = 10` in `PL-<name>.toml`, or for all in `pipeline_runner.toml` |
    | Only once, at the start | - | `-i 10` of `lnxdev-cli run`, `sec_run_interval` of `delegate_work`, or the label `interval:10` |
    | Default | `0`: the next step starts at once | `0`: the next run starts at once |

    There is no run interval after the last run, and none when the pipeline runs only once.

```bash
step flash
step boot --pause 2 --expect "tick"              # starts 2 seconds after the flash
step echo --pause 5 --send "#" --expect "#"      # starts 5 seconds after boot has passed
```

!!! tip "Pause or `--expect`: wait for board text when possible"
    When the board prints something, wait for it with `--expect`: that is as fast as the board and never too short. Use a pause only when there is nothing to wait for.

| Rule | Detail |
|---|---|
| Without `--pause` | The next step starts at once |
| Time of the step | Does not contain the pause; the report has an own column **Pause before** |
| `timeout_seconds` of the script | Contains all pauses, so raise it for long ones |
| During a pause in run | The board and the instruments stay reserved, the status says `pause of 5 s before test.echo`, and the run can be stopped |
| **Run interval** (`sec_run_interval`, `--interval`) | Is something else: the time between two **runs** |

#### Steps in target_boards.toml

The older format, with all steps in `[pipelines.PL-<name>]` of `target_boards.toml`, still works. The examples in the rest of this page use it.

```toml
[pipelines.PL-smoke]
directory = "~/workspace/target_projects/hello"
device = "BD-Sim_1"
firmware = "hello.elf"
build = { firmware = { command = ["make"] } }
test = { boot = { expect = "tick" } }
```

| Setting | Meaning |
|---|---|
| **`directory`** | Where the commands run |
| `device` | The board under test. `delegate_work` locks it; before `run_pipeline`, the agent locks it |
| `boards` | Other boards that the same firmware is meant for; `-b` chooses one |
| `firmware` | ELF file that is flashed after the `deploy` steps |
| `build`, `deploy`, `test` | Named steps of the stage; they run in this order, and the first failure ends the run |
| `check` | Steps that run only after a failure in `deploy` or `test`, to find its cause; they can only measure and read |

| Step | Stage | Passes when |
|---|---|---|
| `command` | Any | The command exits with 0. It can use the [names of folders](../specification/configuration.md#folders), such as `{mcp}/pytest` |
| `expect` | Test | The text appears on the UART |
| `send` with `expect` | Test | The text appears after sending |
| **`uart_command`**, optionally with `expect` | Test, check | The command on the console of the board exits with 0 and its output contains the text |
| **`power`**: `"cycle"`, `"on"`, `"off"`, `"measure"` | Test; check only `"measure"` | The power supply did it, the current is within the limit, and with `expect` the text appears on the UART |
| **`ssh_command`**, optionally with `expect` | Test, check | The login works in time, the command on the board exits with 0, and its output contains the text |
| `gdb`, optionally with `expect` | Test | GDB finishes and its output contains the text |
| `profile_seconds` | Test | The firmware could be sampled: on a virtual board, or on a real one with `openocd` |

Only output that arrives **during the run** counts for `expect`. What the board printed before, for example in an earlier run, does not let a test pass.

Every step can set `sec_pause_in_run` or `msec_pause_in_run`, the time to wait before it, and `timeout_seconds`. The default is 600 for a `command`, 60 for an `ssh_command`, and 10 for the others.

A `command`, `uart_command`, `ssh_command`, or `power` step can also check numbers with `values`:

| Example | Meaning |
|---|---|
| `values = { MemAvailable = { min = 100000 } }` | The number after `MemAvailable` in the output; the last one if there are several |
| `values = { number = { max = 85000 } }` | The first number in the output, for example of `/sys/class/thermal/thermal_zone0/temp` |
| `values = { voltage = { min = 4.8, max = 5.2 } }` | The last measured value of a `power` step; `current` works in the same way |

## Connect the Board

<br/>

Pipelines differ in what is connected to the board. Describe it once in `target_boards.toml`; the pipelines then use it.

#### Test Interface

<br/>

| Connection | Setting of the board | Steps |
|---|---|---|
| **FTDI or other USB to UART adapter** | `serial = "/dev/serial/by-id/..."` | `expect`, `send`, `uart_command` |
| **Ethernet**, for a board with Linux | `ssh = "root@board.example"` | `ssh_command` |
| **Debug probe with OpenOCD**, such as FTDI JTAG | `openocd = "BD-A.cfg"`, see [OpenOCD](../development/serial-gdb-crash.md#openocd) | `flash`, `gdb` |
| **ESP32 without a debug probe** | `serial` and `esptool = "esp32s3"` | `flash`, and the steps of the UART |
| Virtual board | `target = "qemu-mps2-an385"` | `expect`, `send`, `gdb`, `profile_seconds`, `power = "cycle"` |

A `uart_command` needs an open shell on the console of the board. If the board asks for a login without a password, add a step before it: `login = { send = "root\n", expect = "# " }`. Never put a password into a pipeline.

!!! warning "SSH keys: the pipeline account must log in without a password or question"
    The login must work without a password and without a question. Log in once by hand as the account that runs the pipeline, so that the key of the board is known. Set the port and the key in `~/.ssh/config`.

An `ssh_command` waits until the login works, for example after a boot, and then runs once. Put UART steps before it, because they still work when the network does not:

```toml
[pipelines.PL-network]
directory = "~/workspace/target_projects/hello"
device = "BD-A"

[pipelines.PL-network.test]
boot = { power = "cycle", expect = "login:", timeout_seconds = 60 }
link = { ssh_command = ["ethtool", "eth0"], expect = "Link detected: yes" }
```

#### Test Equipment

<br/>

| Connection | Setting | Steps |
|---|---|---|
| **Power supply with SCPI** | `scpi = "psu.example:5025"` or a serial port such as `"/dev/ttyUSB1"`; the board gets `power` | `power` |
| Digilent, Saleae, multimeter | An own entry in `test_equipments.<name>.toml` | **`measure`** with `values` |
| Any other instrument | The same, for its lock | `command` with your script, `uses`, and `values` |

```toml
# test_equipments.power_supply.toml
[equipment.psu-1]
description = "Power supply"
scpi = "psu.example:5025"
```

```toml
# test_equipments.digilent.toml
[equipment.digilent]
description = "Digilent oscilloscope and logic analyzer"
digilent = "auto"
```

```toml
# target_boards.toml
[target.BD-A]
serial = "/dev/ttyUSB0"
openocd = "BD-A.cfg"
power = { supply = "psu-1", channel = 1, max_current = 0.5 }

[pipelines.PL-board]
directory = "~/workspace/target_projects/hello"
device = "BD-A"
firmware = "app.elf"          # flashed with OpenOCD after the deploy steps

[pipelines.PL-board.test]
boot = { power = "cycle", expect = "login:", timeout_seconds = 60 }
login = { send = "root\n", expect = "# " }
memory = { uart_command = ["cat", "/proc/meminfo"], values = { MemAvailable = { min = 100000 } } }

[pipelines.PL-board.check]
supply = { power = "measure" }
rail = { measure = "digilent", channels = ["1"], values = { volts = { min = 3.2, max = 3.4 } } }
```

#### Measure in a Step

`--measure` reads an instrument, and `--min` and `--max` decide whether the step passes. No script is needed. Name the instrument in `uses`, so that the run locks it.

```bash
# uses = ["psu-1", "dmm-1", "digilent", "saleae"] in the TOML file
step supply --measure psu-1    --min volts=4.9 --max amperes=0.5
step core   --measure dmm-1    --min value=1.75 --max value=1.85
step rail   --measure digilent --channels 1 --min volts=3.2 --max volts=3.4
step clock  --measure saleae   --channels D0,A1 --min D0_hertz=990 --max D0_hertz=1010
```

| Instrument | `--channels` | Names for `--min` and `--max` |
|---|---|---|
| Power supply | The output, such as `1`. Default: the selected one | `volts`, `amperes` |
| Multimeter with `query` | None | `value` |
| Digilent, voltage | `1` or `2`. Default: `1` | `volts`, `volts_min`, `volts_max` |
| Digilent, logic | `D0` to `D15` | `D0_edges`, `D0_first_edge` in seconds, `D0_hertz` |
| Saleae | `D0`, `A0`, ... | The same, and `A0_min`, `A0_max` in volts |

With several voltage channels, the names end with the channel: `volts_1`, `volts_2`. The log of the step has all values, also those without a limit. A measuring step never switches an output on.

#### Send on SPI and I2C

`--spi` and `--i2c` send bytes with a Digilent device and compare the answer, for example to see whether a chip on the board is alive.

```bash
# uses = ["digilent"] in the TOML file
step flash-id --spi digilent --channels D0,D1,D2,D3 --send "9f 00 00 00" --expect "ef 40"
step sensor   --i2c digilent --channels D4,D5 --address 0x68 --send "75" --read 1 --expect "68"
```

| Option | Default | Meaning |
|---|---|---|
| `--channels` | Needed | The pins. SPI: clock, MOSI, MISO, select. I2C: SCL, SDA |
| `--send` | None. Needed for SPI, and for I2C without `--read` | Bytes in hexadecimal. SPI returns one byte for each byte that it sends, so send `00` for each byte to read |
| `--address` | Needed for I2C | The 7-bit address, from `0x08` to `0x77` |
| `--read` | `0` | I2C only: how many bytes to read after `--send` |
| `--expect` | None | Bytes that must be in the answer |
| `--min`, `--max` | None | Limits of a single byte: `byte_0`, `byte_1`, ... |
| `--hertz` | `100000` | The clock |

SPI uses mode 0 with the highest bit first. After each step, all pins are released.

!!! danger "Output pins: these steps drive pins with 3.3 V"
    A board with 1.8 V can be damaged. So the step runs only when `allow_outputs = true` is set for this instrument, never on a pin in `input_only_pins` (such as `DIO3`), and only after your approval. It is not possible in a `check` step.

!!! warning "Real device: not yet tried with a real device"
    It is tested with an imitated WaveForms SDK. A real chip on real wires has not answered yet.

A real board with `openocd` or `esptool` is flashed with `firmware`: by `step flash` or a step with `--cd` in the script. Without both, leave out `firmware` and flash it with a `deploy` command.

!!! warning "Current limit: two high measurements switch off the output"
    `max_current` in ampere is required. If two measurements in a row are above it, the run switches the output off and fails. This check is slow, so also set the limit on the power supply itself.

!!! note "Instrument measurements: Digilent and Saleae tests use multiple instruments"
    For one measurement, use `--measure`, as [above](#measure-in-a-step). The tests [`CT-BENCH-*`](../test-framework/test-equipment.md#bench) use several instruments together, in a step such as `step signals lnxdev-pytest "$MCP_DIR/pytest" --test-id "CT-BENCH-002" --fixture-mode hil`. Without a pipeline, an AI agent measures with the [Equipment MCP](sub-mcp.md#equipment-mcp). For any other instrument, write a script that prints lines such as `rail 3.31`, and check them with `--min` and `--max`.

## Run a Pipeline

<br/>

??? tip "VS Code Task: CLI: List"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `CLI: List`** |
    | **What it does** | Lists everything that you can run. It runs nothing |
    | **It asks for** | Nothing |
    | **Then you see** | All pipelines with their steps, `CI_ID`s, `CD_ID`s, tests, and what cannot run here |
    | In a terminal | `lnxdev-cli list` |

??? tip "VS Code Task: CLI: Run"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `CLI: Run`** |
    | **What it does** | Runs one ID, such as a pipeline or a `CI_ID`. Its tests use no hardware (`mock`) |
    | **It asks for** | The ID (`PL-Sim_1-CI-CD-CT-MULTI-Hello-001`), and the number of runs (`1`) |
    | **Then you see** | Each step with `passed` or `failed`. Then it asks whether the result goes to GitHub |
    | In a terminal | `lnxdev-cli run <ID> --repeat <N>` |

Through an AI agent or a [GitHub issue](github-issue-driven-workflow.md). A command in a terminal is possible, but not recommended.

### Run Without MCP

!!! warning "Commands: running without MCP is not recommended"
    A command [comes last](device-locks.md#commands-come-last): it waits behind all agents and issues, and stops when one of these needs its board. Use an AI agent or a GitHub issue.

`lnxdev-cli run` runs a pipeline from a shell or `cron`. It locks the board and the instruments itself, so do not lock them before.

**The name is enough.** Everything else has a default:

```bash
lnxdev-cli list                    # the pipelines and all their steps
lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001            # one run
lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001 -n 100     # 100 runs, and the failure rate
lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001 -t 480     # again and again for 480 minutes, for example overnight
```

| Option | Default | What it does |
|---|---|---|
| **`-n 100`** | `1` | Number of runs, at most 100000 |
| **`-t 480`** | No limit | Starts no further run after this time, in minutes, at most 10080: 7 days. Without `-n`, it runs as often as possible |
| `-b BD-B` | The `device` of the pipeline | Runs on another board, which must be in `boards` of the pipeline |
| `-i 5` | `0`: as fast as possible | Pause between two runs, in seconds, at most 3600, see [Speed of the Repetition](../pytest-framework.md#speed-of-the-repetition) |
| `-x` | Off: do all runs | Ends at the first failure |
| **`-c`** | Off: do all steps | Same build: after a run that passed, only test again |
| `-w 600` | `0`: end at once | Waits for a board, an instrument, or a project in use, in seconds, and goes on after an agent or an issue has needed it |
| `-m hil` | What the pipeline sets | `mock` or `hil`, for a pipeline that uses `$FIXTURE_MODE` |
| `--test-id CT-UART-001` | What the pipeline sets | Only this test, for a pipeline that uses `$TEST_ID` |
| `--worktree NAME` | None | Name of the folder, only for a pipeline whose `directory` has `{worktree}` |
| `--publish`, `--no-publish` | Asks in a terminal, else off | Shows the result on this site, which is **public**, see [Execution Results](../tests/index.md) |
| `--approved` | Off: it asks | For real hardware without a terminal, only after the user has approved it |
| `--json` | Off: text | Prints the result as JSON |

They can be combined: `lnxdev-cli run PL-Sim_1-CI-CD-CT-MULTI-Hello-001 -n 100 -x -c`.

!!! tip "Run options: short options have long names"
    The short options also have long names, which are easier to read in a script: `-n` is `--repeat`, `-t` is `--minutes`, `-i` is `--interval`, `-x` is `--stop-on-failure`, `-c` is `--continuous`, `-w` is `--wait`, `-b` is `--board`, and `-m` is `--fixture-mode`.
    `--publish` and `--approved` have **no short form on purpose**, so that nobody types them by mistake.

**Read the result:** open `report.md` in the result folder that is printed at the end. After `delegate_work`, it also has the summary of the local LLM, marked as unverified.

!!! info "Firmware check: the runner compares the board with the firmware file"
    Before each repeated run, the runner compares the board with the firmware file. It writes nothing, so the flash memory does not wear out.

    | Board | How |
    |---|---|
    | Virtual | The checksum of the file that was started |
    | ESP32 with `openocd` | The board tells the checksum of the firmware that it runs |
    | Other board with `openocd` | OpenOCD compares the flash with the file, then **restarts the board** |
    | ESP32 with `esptool` | The board gives the checksum of its flash, then **it restarts** |
    | Without both | Not possible: the runner trusts the last run |

With `-c`, a run after the first one skips build, deploy, and flash:

| Situation | Runs |
|---|---|
| **Same source, and the run before has passed** | Only the tests. A virtual board is reset first; for a real one, begin the tests with `power = "cycle"` |
| Same source, but **another firmware is on the board** | Deploy, flash, and the tests. The log of `flash` has the reason |
| A program was added or updated in a folder of the search path, for example a new compiler | Everything |
| New commit, changed file, or new file that Git does not ignore | Everything |
| The run before has failed | Everything, because the board may be in a bad state |
| The folder is not in Git | Everything, every time |

!!! danger "Real hardware: the command needs approval"
    For a real board or instrument, the command shows the steps and asks. Without a terminal it refuses, unless `--approved` is set. **An agent may set `--approved` only after the user has approved this pipeline and the number of runs or the time.**

| Exit code | Meaning |
|---|---|
| 0 | Every run passed |
| 1 | At least one run failed |
| 2 | Not started or stopped early, for example because the board is in use |
| 130 | Interrupted with Ctrl+C or `SIGTERM`; the commands are ended and the board is released |

### Run With MCP

!!! example "Pipeline prompt: lock BD-Sim_1 and run the specified pipeline"
    Lock BD-Sim_1, run the PL-Sim_1-CI-CD-CT-MULTI-Hello-001 pipeline, and fix the errors and warnings it reports.

!!! tip "Pipeline results: set `result_dir` to keep each job folder"
    Set `result_dir` in `server.toml`; the installation does it. Every job then keeps its folder `<RUN_ID>` in the shared [workspace](../environment-verification.md), with `report.json` for all runs and the files of each run, which start with `run-001-`, `run-002-`, ...
    Without it, they are deleted when the agent disconnects.

!!! warning "Pipeline issues: keywords mark lines; step results determine pass or fail"
    Words such as `error`, `fault`, and `warning` mark a line. A step passes or fails by its result, not by its issues.

!!! danger "Real devices: agents need approval before `run_pipeline`"
    On real hardware, agents must ask for approval before `run_pipeline`. Do not use `lnxdev-cli use` for the same device inside a step: it would wait for the lock of the run.

| Behavior | Detail |
|---|---|
| Background | `run_pipeline` returns at once, so the agent can work on something else |
| **Stop** | `stop_pipeline` ends a build at once and gives the tests up to 20 seconds to clean up, but lets deploying and flashing finish; the run is marked `stopped` and does not count in the statistics. A lock from `lock_device` stays, so release it with `unlock_device`. Stop `lnxdev-cli run` with ++ctrl+c++ |
| Progress | For repeated runs, the status shows for example `run-037 of 100, 2 failed, test.boot` |
| Expected end | `get_job_status` and `lnxdev-cli status` show the usual and the slow time, from the latest 30 passed runs with the same steps, folder, and device; with fewer than 5 runs they show nothing |
| Order | Steps run one after another; different pipelines on different devices run at the same time |
| Failure | All later steps are skipped, and the `check` steps run if a deploy or test step had begun, but not after a stop |
| `skipped` | The step did not run, for example because the command is not installed on the board, or all of its tests were skipped because a program is missing; `failure` has the reason |
| `<CT_ID> failed, but the command ... has ended without an error` | The step **has failed**: the result of the test counts, not only the exit code. It is lost in a pipe, such as `pytest ... \| tee log`: write `set -o pipefail;` in front of it |
| `diagnose.result` | The run **has failed**, because its result could not be saved, such as with a full disk |
| `nothing-tested` | The run **has failed**, because every one of its tests was skipped. Else a missing program would look like a board without a mistake |
| Instruments | A run locks them itself; the agent locks only the board |
| `issues` | Lines of the logs that look like errors or warnings, errors first |
| `log` | Path of the full log of a step, for example for the [Local LLM](local-llm.md) |
| `run-001-log-uart.log` | What the board printed during the whole run (up to 2 MiB; if it was more, the first line says how much is missing), also while other steps ran. If the run failed and there are errors in it, the report has a step `diagnose.uart` |
| `run-001-log-docker.log` | Each container of the run: when, its image, what it ran, and for a build also how long and how it ended. No file: the run has not used Docker |
| **`diagnose.dmesg`**, `diagnose.dmesg-board` | First after a failure: what the kernel of the server and of the board has reported, see [Linux Analysis](../linux-analysis.md) |
| `diagnose.proc-sys`, `diagnose.proc-sys-board` | Next: what is unusual in `/proc` and `/sys`, such as full memory or heat |
| Crash | If a test fails and the virtual board has crashed, the crash dump is added |
| End | Commands stop when the agent disconnects |

!!! success "Next"
    Repeat a pipeline from a GitHub issue with [GitHub Issue-driven Workflow](github-issue-driven-workflow.md). Explain a crash with [Crash Analysis](../development/serial-gdb-crash.md#crash-analysis), or look closer with [Serial, GDB, and Crash Analysis](../development/serial-gdb-crash.md) and [Profilers](../test-framework/profilers.md).
