# ID Structure

<br/>

!!! abstract "ID Structure"
    Everything that is asked for, built, tested, found, or fixed here has an ID. This page defines all of them: what each one means, how its name is built, and where its results are.
    [CI/CD/CT Pipeline](pipeline/overview.md) · [Hardware Verification](hardware/overview.md) · [Execution Results](tests/index.md)

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    I["ISSUE_ID <br/> request"] ==> M["MAIN MCP <br/> registers the job"]
    M ==>|only CI/CD| CICD
    M ==>|everything| P
    M ==>|only tests| CT
    subgraph WORK["WORK: can be repeated"]
        subgraph CICD["CI/CD"]
            CI["CI_ID, CI- <br/> build"] --> CD["CD_ID, CD- <br/> flash"]
        end
        P["PIPELINE_ID, PL- <br/> all steps in order"] --> CICD
        P --> CT["CT_ID, CT- <br/> test of a board"]
        P --> DV["DV_ID, DV- <br/> test of a design"]
    end
    subgraph THING["WHAT IS TESTED"]
        B["BOARD_ID, BD- <br/> board"]
        H["HW_ID, HW- <br/> PCB, module, <br/> FPGA logic"] -->|are in| B
    end
    CICD --> B
    CT -->|tests| B
    DV -->|checks| H
    WORK -->|each run <br/> is kept| J[("RUN_ID <br/> results")]
    CT & DV -->|failed, <br/> analyzed| BUG["BUG_ID, BG- <br/> problem"]
    BUG --> F["PATCH_ID, PT- <br/> change"]
    F -->|build and <br/> test again| P

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class I entry
    class CI,CD,CT,DV,P build
    class H,B,M focus
    class J,BUG,F result
    style CICD fill:#7048e822,stroke:#7048e8
    style WORK fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style THING fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! info "ID structure: what the picture shows"
    | Part | Meaning |
    |---|---|
    | **Request** | Somebody asks for a run on GitHub. One issue asks for **one** of five: a `PIPELINE_ID`; `CT_ID`s; a `CI_ID`, a `CD_ID`, or both; an `HW_ID`; or a `PATCH_ID` or `BUG_ID`. Each has its own [form](specification/github-issue-forms.md) |
    | **MAIN MCP** | Every job is registered here first, whether an issue, an AI agent, or a person has started it. It reserves the board, so a board has only one job at a time |
    | **Work** | Is defined once and runs as often as you want |
    | **What is tested** | **`BOARD_ID`**: the whole board. **`HW_ID`**: one design in it, such as its PCB, a module, or the logic of an FPGA; a board has one or several. A `DV_ID` checks one `HW_ID`, and a `CT_ID` tests the whole board. |
    | **RUN_ID** | One job that was really started, and where its results are kept. You look into it |
    | **BUG_ID, PATCH_ID** | Come after a **failed `CT_ID` or `DV_ID`**: first the analysis, then the change, and then the same test again |

## All IDs

<br/>

!!! abstract "The first two letters say what it is"
    No two kinds have the same letters, so each title, link, and folder shows at once what it is. A virtual board is `BD-Sim_...`.
    Only two have none: an `ISSUE_ID` is the number of GitHub, and a `RUN_ID` begins with its time, then the ID that ran: `20260115-100000-CT-UART-001`. A group of tests is `CT-UART-all`, and all checks of a design have its `HW_ID`. Until v0.24, the `RUN_ID` of tests ended with `board-test`.

!!! info "Old ID names: names until v0.16"
    Pipelines and boards had no letters: `Board-ESP32` was a board **and** a pipeline. The site shows older results with the names of today; only their `RUN_ID` stays, because it is the name of the folder. `lnxdev-cli run hello` still finds `PL-Sim_1-CI-CD-CT-MULTI-Hello-001`.

    **On a server**, the installation renames the boards in `target_boards.toml`, their folders in `result/`, and the pipelines that come with this software. It keeps the old settings as `target_boards.toml.before-v0.17`. Pipelines of your own keep their names, so rename them yourself: the folder and the files in it.

!!! note "IF- names: they are no IDs"
    They belong to the devices of the server, see [Sub MCP](tools/sub-mcp.md#status-channel-and-phase).

| Kind | ID | Short for | Definition | Used for | Example |
|---|---|---|---|---|---|
| **Request** | **ISSUE_ID** | - (the number of GitHub) | Number of a [GitHub issue](tools/github-issue-driven-workflow.md) | **Ask** for a run from outside, and get the answer in the same place | `#12` |
| **Work** | **PIPELINE_ID** (`PL-`) | <b>P</b>ipe<b>l</b>ine | A list of steps in a fixed order: CI, CD, tests, or only tests | **Run everything** with one command | `PL-ESP32-CI-CD-CT-MULTI-Debug-001` |
| | **CI_ID** (`CI-`) | <b>C</b>ontinuous <b>I</b>ntegration | Steps that build and verify one source | **Build** in a [fixed environment](pipeline/ci-cd-ct.md#environment-of-a-ci_id), find mistakes without a board, and keep the build for CD | `CI-ESP32-001` |
| | **CD_ID** (`CD-`) | <b>C</b>ontinuous <b>D</b>eployment | One board, and the `CI_ID` whose build it gets | **Deploy and flash** with its [flash settings](pipeline/ci-cd-ct.md#flash-settings-of-a-cd_id), also an older build to go back: `lnxdev-cli run CD-HELLO-001@<commit>` | `CD-ESP32-001` |
| | **CT_ID** (`CT-`) | <b>C</b>ontinuous <b>T</b>esting | One test of a **board** with [pytest](pytest-framework.md), or a group of them | **Check** one function of the board, with `mock` or `hil` | `CT-UART-001` |
| | **DV_ID** (`DV-`) | <b>D</b>esign <b>V</b>erification | One test of a **design** with pytest, or a group of them: a circuit board (PCB), or the logic of an FPGA | **Check** one property of the design, before a board exists | `DV-ERC-001` |
| **What is tested** | **HW_ID** (`HW-`) | <b>H</b>ard<b>w</b>are design | One **version** of a hardware design: the PCB of a board, a module such as a filter, or the logic of an FPGA | **Improve** a design step by step, and compare its versions | `HW-PCB-AM62A7-001` |
| | **BOARD_ID** (`BD-`) | <b>B</b>oar<b>d</b> | The name of a **whole** board, real or virtual, in `target_boards.toml`. It has one or several `HW_ID`s | **Keep together** what its jobs share: builds, bugs, patches, reports, and captures | `BD-ESP32` |
| **Record** | **RUN_ID** | - (begins with its time) | One job that was started: its time, and what ran. All its repetitions belong to it | **Ask** for its result, and find it again later | `20260115-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001` |
| | **BUG_ID** (`BG-`) | <b>B</b>u<b>g</b> | A problem that has to be fixed, written **after the analysis** of a failed `CT_ID` or `DV_ID` | **Keep** what fails, where in the source, and why, until it is fixed | `BG-UART-001` |
| | **PATCH_ID** (`PT-`) | <b>P</b>a<b>t</b>ch | One change of the target source for a `BUG_ID` | **Fix** the bug: propose, approve, apply, and prove the change | `PT-UART-001` |

### What the Letters Stand For

**The first letters** say what kind of ID it is:

| Letters | Short for | ID |
|---|---|---|
| **`PL`** | <b>P</b>ipe<b>l</b>ine | `PIPELINE_ID` |
| **`CI`** | <b>C</b>ontinuous <b>I</b>ntegration: build and verify the source | `CI_ID` |
| **`CD`** | <b>C</b>ontinuous <b>D</b>eployment: bring the build onto a board | `CD_ID` |
| **`CT`** | <b>C</b>ontinuous <b>T</b>esting: test the board | `CT_ID` |
| **`DV`** | <b>D</b>esign <b>V</b>erification: check a design before the board exists | `DV_ID` |
| **`BD`** | <b>B</b>oar<b>d</b> | `BOARD_ID` |
| **`HW`** | <b>H</b>ard<b>w</b>are design | `HW_ID` |
| **`BG`** | <b>B</b>u<b>g</b> | `BUG_ID` |
| **`PT`** | <b>P</b>a<b>t</b>ch | `PATCH_ID` |

**The letters in the middle** of a `DV_ID` and an `HW_ID` say what is checked:

| Letters | Short for | Meaning | Example |
|---|---|---|---|
| **`ERC`** | <b>E</b>lectrical <b>R</b>ule <b>C</b>heck | The circuit diagram: is each pin connected as it must be? | `DV-ERC-001` |
| **`DRC`** | <b>D</b>esign <b>R</b>ule <b>C</b>heck | The layout: widths and distances of the tracks | `DV-DRC-001` |
| **`SIM`** | <b>Sim</b>ulation | The circuit in a simulator | `DV-SIM-001` |
| **`RTL`** | <b>R</b>egister <b>T</b>ransfer <b>L</b>evel | The logic of an FPGA | `DV-RTL-001`, `HW-RTL-PWM-001` |
| **`PCB`** | <b>P</b>rinted <b>C</b>ircuit <b>B</b>oard | The circuit board | `HW-PCB-FILTER-001` |

**How all of them belong together: the `RUN_ID` is at the top.** Each start gets one, and everything that ran is recorded below it:

<!-- --8<-- [start:run-id-structure] -->
```mermaid
---
config:
  flowchart:
    curve: step
---
flowchart TB
    R["RUN_ID <br/> one start: when, and what"]
    subgraph ALONE[" "]
        CI["CI_ID, CI- <br/> build, <br/> started alone"]
        CD["CD_ID, CD- <br/> flash, <br/> started alone"]
        CT["CT_ID, CT- <br/> test of the board, <br/> started alone"]
    end
    subgraph PIPE[" "]
        P["PIPELINE_ID, PL- <br/> all steps, one <br/> after another"]
        PCI["CI_ID <br/> step 1: build"]
        PCD["CD_ID <br/> step 2: flash"]
        PCT["CT_ID <br/> step 3: test"]
        P --> PCI
        P --> PCD
        P --> PCT
    end
    subgraph ON[" "]
        B["BOARD_ID, BD- <br/> the whole board"]
        H["HW_ID, HW- <br/> one design in it"]
        D["DV_ID, DV- <br/> check of this design <div style='text-align:left'>1. DV-ERC- circuit diagram <br/> 2. DV-DRC- layout <br/> 3. DV-SIM- simulation <br/> 4. DV-RTL- FPGA logic</div>"]
        B --> H --> D
    end
    R ==> CI
    R ==> CD
    R ==> CT
    R ==> P
    R ==> B

    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef test fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    class R focus
    class P,PCI,PCD,PCT build
    class CI,CD,CT test
    class B,H,D entry
    style ALONE fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
    style PIPE fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style ON fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
```

Green: `CI_ID`, `CD_ID`, and `CT_ID` run on their own. Violet: a pipeline contains them as its steps, all three or only some. Blue: the board with its designs. The same as a list:

```text
RUN_ID
├── CI_ID                 build, started alone
├── CD_ID                 flash, started alone
├── CT_ID                 test of the board, started alone
├── PIPELINE_ID           all steps in a fixed order
│   ├── CI_ID
│   ├── CD_ID
│   └── CT_ID
└── BOARD_ID              the whole board
    └── HW_ID             one design in it, with its version: PCB, module, FPGA logic
        ├── DV-ERC-       PCB, circuit diagram: is each pin connected as it must be?
        ├── DV-DRC-       PCB, layout: widths and distances of the tracks, files for the factory
        ├── DV-SIM-       PCB, simulation: does the circuit do what it must, before it is built?
        └── DV-RTL-       FPGA, simulation of the logic: are its signals right?
```

**A pipeline contains `CI_ID`, `CD_ID`, and `CT_ID`.** Each of these three can also be started alone, so they are there twice. **The prefix of a `DV_ID` tells its kind:** `DV-ERC-`, `DV-DRC-`, and `DV-SIM-` for a circuit board, `DV-RTL-` for the logic of an FPGA.
<!-- --8<-- [end:run-id-structure] -->

!!! note "ID folders: they are sorted by board"
    On the disk, the folder of a `RUN_ID` is in the folder of its board, `result/<BOARD_ID>/<RUN_ID>/`, or of its design, `result/<BOARD_ID>/hw/<HW_ID>/<RUN_ID>/`, see [Folders](#folders). So all runs of one board are in one place.

| Example of a `RUN_ID` | Its IDs |
|---|---|
| `20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Full-001` | `PL-ESP32-CI-CD-CT-MULTI-Full-001`, `CI-ESP32-001`, `CD-ESP32-001`, `CT-UART-002`, `BD-ESP32` |
| `20260115-103000-CT-UART-001` | `CT-UART-001`, and the board |
| `20260115-110000-HW-PCB-FILTER-001` | `BD-Filter`, `HW-PCB-FILTER-001`, and all its checks: `DV-ERC-001`, `DV-DRC-001`, `DV-SIM-001`, ... |

!!! tip "Hardware tests: the HW_ID is enough"
    `run_test("HW-PCB-FILTER-001")`, `lnxdev-cli run HW-PCB-FILTER-001`, and the HW Request run **all checks of this design**. You need a `DV_ID` only for a single check.

| You want to | You need |
|---|---|
| **Change** a design | A new **`HW_ID`**: the next number |
| **Check** a design, also with a simulation | All **`DV_ID`** checks of it |
| **Test the real board** | A **`CT_ID`** |

**The letters in the middle** of a `CT_ID` say what is tested:

| Letters | Short for | Example |
|---|---|---|
| **`UART`** | <b>U</b>niversal <b>A</b>synchronous <b>R</b>eceiver-<b>T</b>ransmitter: the serial port | `CT-UART-001` |
| **`JTAG`** | <b>J</b>oint <b>T</b>est <b>A</b>ction <b>G</b>roup: the port of the debugger | `CT-JTAG-001` |
| **`USB`** | <b>U</b>niversal <b>S</b>erial <b>B</b>us | `CT-USB-001` |
| **`SPI`** | <b>S</b>erial <b>P</b>eripheral <b>I</b>nterface | `CT-SPI-001` |
| **`I2C`** | <b>I</b>nter-<b>I</b>ntegrated <b>C</b>ircuit | `CT-I2C-001` |
| **`MDIO`** | <b>M</b>anagement <b>D</b>ata <b>I</b>nput/<b>O</b>utput: the registers of an Ethernet chip | `CT-MDIO-001` |
| **`GPIO`** | <b>G</b>eneral <b>P</b>urpose <b>I</b>nput/<b>O</b>utput: single pins | `CT-GPIO-001` |
| **`FIFO`** | <b>F</b>irst <b>I</b>n, <b>F</b>irst <b>O</b>ut: fast data to an FPGA | `CT-FIFO-001` |
| **`FTDI`** | <b>F</b>uture <b>T</b>echnology <b>D</b>evices <b>I</b>nternational: the maker of the USB chip | `CT-FTDI-001` |
| **`FPGA`** | <b>F</b>ield <b>P</b>rogrammable <b>G</b>ate <b>A</b>rray | `CT-FPGA-001` |
| `NETWORK`, `PROFILE`, `THERMAL`, ... | No abbreviation: the word itself | `CT-NETWORK-001` |

### Choose, Then Run

Most IDs are a **choice**: what should run. The `RUN_ID` is the job that was really **started**:

| | Choice | Job |
|---|---|---|
| **ID** | `PIPELINE_ID`, `CI_ID`, `CD_ID`, `CT_ID`, `DV_ID` | **`RUN_ID`** |
| **Question** | What should run? | What did run, and when? |
| How many | Defined once | A new one with each start |
| Example | `PL-ESP32-CI-CD-CT-MULTI-Debug-001` | `20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Debug-001` |

Between the two is the **Main MCP**:

```mermaid
flowchart LR
    C["CHOICE <br/> PIPELINE_ID, CI_ID, <br/> CD_ID, CT_ID, DV_ID"] --> M["MAIN MCP <br/> registers the job"]
    M -->|free| R["Pipeline Runner <br/> runs it, also repeated"]
    M -->|in use| W["Waits, or is refused"]
    R --> J[("RUN_ID <br/> a folder with files")]
    R -->|status, result| M

    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class C build
    class M focus
    class R,W mcp
    class J result
```

!!! info "Board use: when the board is in use"
    | Started by | What happens |
    |---|---|
    | `delegate_work`, `collect_logs` | Wait in the [queue of the Main MCP](tools/queue-management.md#queue-of-the-main-mcp) |
    | `lnxdev-cli run` | Wait only with `--wait <seconds>`, [behind all others](tools/device-locks.md#commands-come-last), otherwise they are refused |
    | A GitHub issue | See [GitHub Issue-driven Workflow](tools/github-issue-driven-workflow.md) |

!!! info "RUN_ID: run-001 is no ID"
    A job that is repeated 100 times has **one** `RUN_ID`. Inside its folder, the files of each repetition start with its number: `run-001` to `run-100`.

    Each repetition is **stored separately**, with its own results and logs, so one failure among 100 runs can still be examined.

The folder of a job has only files, and the files of each repetition start with its number:

```text
PIPELINE_ID  PL-ESP32-CI-CD-CT-MULTI-Debug-001
├── RUN_ID  20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Debug-001   a folder: started in the morning, repeated 3 times
│   ├── report.json                          all repetitions together
│   ├── run-001-report.json, run-001-*       files of the first repetition
│   ├── run-002-report.json, run-002-*       files of the second repetition
│   └── run-003-report.json, run-003-*       files of the third repetition
└── RUN_ID  20260115-180000-PL-ESP32-CI-CD-CT-MULTI-Debug-001   a folder: started again in the evening
    ├── report.json
    └── run-001-report.json, run-001-*
```

### What a RUN_ID Records

<br/>

A pipeline has several IDs. All of them are kept below its one `RUN_ID`:

```text
RUN_ID  20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Full-001
├── report.json                              PIPELINE_ID, BOARD_ID, HW_ID, and the statistics of all repetitions
├── run-001-report.json                      first repetition: each step with its CI_ID or CD_ID, and the build on the board
├── run-001-build-CI-ESP32-001.build.log     output of a step of CI
├── run-001-build-CI-ESP32-001.build.json    result of this step
├── run-001-deploy-CD-ESP32-001.flash.log    output of CD
├── run-001-test-CT-UART-002.log             what this CT_ID has written
├── run-001-test-CT-UART-002.json            result of this CT_ID
├── run-001-log-uart.log                     what the board has printed
├── run-001-log-docker.log                   each container: image, command, result, and time
├── run-002-report.json                      second repetition
└── run-002-test-CT-UART-002.json
```

| Recorded ID | Where | Answers |
|---|---|---|
| **PIPELINE_ID** | `report.json` | What was started |
| **CI_ID**, **CD_ID** | `run-001-report.json` | Which build was made, and which one was on the board |
| **CT_ID**, **DV_ID** | `report.json` for all repetitions, `run-001-test-<CT_ID>.json` for one | Which test has failed, and how often |
| **BOARD_ID**, **HW_ID** | `report.json` | On which board, with which version of the hardware |

All fields are in the [Result Format](specification/result-data-format.md).

## How a Name Is Built

<br/>

!!! warning "ID parts: `-` separates the parts, `_` the words of one part"
    `BD-ESP32_S3` is one board, so `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` can be read in one way only. Never write a `-` inside the name of a board.

Most names have three parts: `CI-ESP32-001`.

| Part | In the example | Meaning |
|---|---|---|
| **Kind** | `CI` | What it is, see the next table |
| **Group** | `ESP32` | The board, the function, or the design, in capital letters and digits |
| **Number** | `001` | Always three digits |

!!! warning "ID numbers: never use a number twice"
    Old results, issues, and commits name it. If something changes its meaning, give it a new number.

| ID | Short for | Form | What the number means | Who gives it |
|---|---|---|---|---|
| **CI_ID** | <b>C</b>ontinuous <b>I</b>ntegration | `CI-<GROUP>-<NNN>` | The next free one | You |
| **CD_ID** | <b>C</b>ontinuous <b>D</b>eployment | `CD-<GROUP>-<NNN>`. **Planned** for an FPGA: `CD-FPGA-LOAD-<NNN>`, `CD-FPGA-FLASH-<NNN>` | The next free one | You |
| **CT_ID** | <b>C</b>ontinuous <b>T</b>esting | `CT-<GROUP>-<NNN>`. The group has one word, or two: `CT-JTAG-PROFILE-001`, `CT-PROFILE-PERF-001` | The next free one; `*` instead of it means the whole group. `CT-JTAG-*` has `CT-JTAG-PROFILE-001` too. `CT-*-PROFILE-*` are all profilers **through** an interface or an instrument | Who writes the test |
| **DV_ID** | <b>D</b>esign <b>V</b>erification | `DV-<ERC, DRC, SIM, or RTL>-<NNN>` | The same | Who writes the test |
| **HW_ID** | <b>H</b>ard<b>w</b>are design | `HW-<PCB or RTL>-<DESIGN>-<NNN>` | The **version** of the design | You |
| **BUG_ID** | <b>B</b>u<b>g</b> | `BG-<GROUP>-<NNN>` | The next free one of the server; the group is that of the test | The server |
| **PATCH_ID** | <b>P</b>a<b>t</b>ch | `PT-<GROUP>-<NNN>` | The same | The server |
| **RUN_ID** | - (begins with its time) | `<date>-<time>-<name>` | None: the time makes it unique. A second job with this name in the same second gets `-2` at the end, on all boards together | The server |
| **PIPELINE_ID** | <b>P</b>ipe<b>l</b>ine | `PL-<board>-<stages>-<kind>-<purpose>-<NNN>`, the name of its folder, see [Name of a Pipeline](#name-of-a-pipeline) | The next free one | You |
| **BOARD_ID** | <b>B</b>oar<b>d</b> | `BD-<name>`, the name in `target_boards.toml`, with `_` between its words: `BD-ESP32_S3`; a virtual board is `BD-Sim_<name>` | None | You |
| **ISSUE_ID** | - (the number of GitHub) | `#<number>` | The next one of the repository | GitHub |

### Name of a Pipeline

The name says on which board it runs, what it does, and what for:

```text
PL-<board>-<stages>-<kind>-<purpose>-<NNN>

PL-ESP32-CI-CD-CT-MULTI-Full-001      builds, flashes, and tests the ESP32, with several kinds of tests
PL-ESP32-CT-ESP32-Crash-001           only tests: a crash and a hang on purpose
PL-Filter-DV-MULTI-Design-001         checks the design of a circuit board
```

!!! note "Pipeline name: at most 38 characters"
    GitHub allows 50 characters in a label, and an issue names the pipeline as `PIPELINE_ID:<name>`.

| Part | Rule | Examples |
|---|---|---|
| **Board** | The `BOARD_ID` without `BD-`, or `NoBoard`. Exactly as the board is named: `PL-ESP32_S3-...` for `BD-ESP32_S3`. For a design, the board that it belongs to | `ESP32`, `ESP32_S3`, `Sim_1`, `NoBoard` |
| **Stages** | Only those that the pipeline has, in this order: `CI`, `CD`, `CT`. A design has `DV` | `CI-CD-CT`, `CT`, `DV` |
| **Kind** | **One kind** of tests: its group or its tool. **Two or more: `MULTI`**. Without a test, it is left out | `UART`, `GDB`, `MULTI` |
| **Purpose** | One word, only its first letter is a capital one, so that the name never ends like a `CT_ID` | `Full`, `Check`, `Crash` |
| **Number** | Three digits, the next free one | `001` |

`PL-Server-Check-001` checks the server itself, so it has no board and no stages. To make a pipeline, see [Configure](tools/pipeline-runner.md#configure).

??? note "Old names: the names until v0.26.0"
    Pipelines were shorter, such as `PL-ESP32-Full` and `PL-hello`, and boards had a `-` inside, such as `BD-ESP32-S3`. Commands and GitHub issues still find them. The update of a server renames the folders, the settings, and the results, and the site shows older results with the names of today.

### CT and DV

The name of a test starts with its kind:

| Start | Stage | Checks | Groups |
|---|---|---|---|
| **`CT`** | [Continuous Testing](pipeline/ci-cd-ct.md#continuous-testing-ct) | A board, with `mock` or `hil` | `CT-UART-*`, `CT-JTAG-*`, `CT-NETWORK-*`, `CT-PROFILE-*`, and [others](pytest-framework.md#all-tests) |
| **`DV`** | [Design Verification](hardware/overview.md) | A design, only files | `DV-ERC-*` circuit diagram, `DV-DRC-*` layout, `DV-SIM-*` circuit simulation, `DV-RTL-*` logic of an FPGA |

--8<-- "docs/hardware/overview.md:two-hardware-tests"

## How They Are Connected

<br/>

| From | To | Why |
|---|---|---|
| ISSUE_ID | PIPELINE_ID, CI_ID, CD_ID, CT_ID, HW_ID, BUG_ID, PATCH_ID | An issue asks for a pipeline, for a test of a board (`CT`), for CI and CD, for the checks of a design (`HW_ID`, with its `DV-*` tests), or to test a bug or a patch again |
| CI_ID | CD_ID | CD takes exactly the build that CI has kept |
| CD_ID | BOARD_ID | `cd_ids` of the board, or `board` of the `CD_ID` |
| **HW_ID** | **HW_ID** | `based_on`: the version that it was made from |
| **HW_ID** | **BOARD_ID** | `hw_ids` in `target_boards.toml`: the designs in this board, each with its version. For a board that is not built yet, or that you do not have, `board` in `hw_ids.toml` names it |
| HW_ID | DV_ID | `tests`: the `DV-*` tests that verify this design. If several versions name the same test, the newest one gets the result |
| **CT_ID, DV_ID** | **BUG_ID** | A bug always names the test that shows it. Without this test, nobody can prove that it is fixed |
| **BUG_ID** | **PATCH_ID** | A bug can need several patches, and a patch belongs to one bug |
| PIPELINE_ID, CI_ID, CD_ID, CT_ID, DV_ID, HW_ID | RUN_ID | Each start gives a new one |
| **RUN_ID** | **BUG_ID** | The job in which the test has failed |
| PATCH_ID | RUN_ID | The job in which the same test has passed proves the patch |

## Where They Are Defined and Used

<br/>

| ID | Defined in | Run it | Label of an issue | Published results |
|---|---|---|---|---|
| **ISSUE_ID** | GitHub gives the number | The label `test:start` starts what the issue asks for | - | A comment in the issue |
| **PIPELINE_ID** | The folder in `mcp/pipeline_runner/` | `run_pipeline("PL-Sim_1-CI-CD-CT-MULTI-Hello-001")` | `PIPELINE_ID:` | [Pipeline Results](tests/pipeline-results.md) |
| **CI_ID** | `mcp/pipeline_runner/ci_cd_ids.toml` | `build_project("CI-HELLO-001")` | `CI_ID:` | [CI/CD Results](tests/ci-cd-results.md) |
| **CD_ID** | The same file | `run_pipeline("CD-HELLO-001")` | `CD_ID:` | [CI/CD Results](tests/ci-cd-results.md) |
| **CT_ID** | The marker of a test in `mcp/pytest/` | `run_test("CT-UART-001")` | `CT_ID:` | [CT Results](tests/ct-results.md) |
| **HW_ID** | `mcp/pipeline_runner/hw_ids.toml` | `run_test("HW-PCB-FILTER-001")` runs all its `DV_ID`s | `HW_ID:` | [Hardware Results](tests/hardware-results.md) |
| **BOARD_ID** | `mcp/configs/target_boards.toml`; for a board that you do not have or that is not built yet, `board` in `hw_ids.toml` | - | - | [All Servers](tests/all-servers.md) |
| **RUN_ID** | The server gives it at the start | Returned by `run_test`, `run_pipeline`, `build_project`, and `delegate_work` | - | Its own page |
| **DV_ID** | The marker of a test in `mcp/pytest/` | `run_test("DV-ERC-001")` | With its `HW_ID` | [Hardware Results](tests/hardware-results.md) |
| **BUG_ID** | Written after the analysis of a failed `CT_ID` or `DV_ID` | `report_bug`, `get_bugs` | `BUG_ID:` | [Patch Results](tests/patch-results.md); the answer to an issue names it |
| **PATCH_ID** | Written for a `BUG_ID` | `propose_patch`, `apply_patch`, `update_patch`; for you, `lnxdev-cli patch` | `PATCH_ID:`, to test it again | [Patch Results](tests/patch-results.md) |

### Folders

??? question "Design folders: why designs have a folder below the board"
    They belong to the board, also before it is built. But a design has no firmware, no UART, and no lock. It has versions instead. A board has builds, bugs, and patches that all its jobs share.

The folders of the workspace have the same names:

```text
~/workspace/
├── target_projects/patch/<PROJECT>/<PATCH_ID>.md   # the patch, to read; <PATCH_ID>.diff: the change
├── mcp/
│   ├── configs/target_boards.toml                # BOARD_ID, and the hw_ids of a board
│   ├── pipeline_runner/
│   │   ├── <PIPELINE_ID>/                  # settings and steps
│   │   ├── ci_cd_ids.toml                  # CI_ID and CD_ID
│   │   └── hw_ids.toml                     # HW_ID
│   └── pytest/test_cases/                  # CT_ID or DV_ID, in the marker of each test
└── result/
    ├── <BOARD_ID>/
    │   ├── <RUN_ID>/run-001-test-<CT_ID>.json
    │   ├── builds/<CI_ID>/<commit>/        # CD_ID takes the build from here
    │   ├── bugs/<BUG_ID>/
    │   ├── patches/<PATCH_ID>/
    │   └── hw/<HW_ID>/<RUN_ID>/            # design verification: each version of a design in this board
    └── NoBoard/                           # jobs without a board; inside as above
```

## Questions

<br/>

??? question "Issue and bug records: ISSUE_ID or BUG_ID"
    | | **ISSUE_ID** | **BUG_ID** |
    |---|---|---|
    | **Is** | A **request** or a question | A **problem to fix**, whose cause is known |
    | **Comes** | Before the run | After a failed test and its analysis |
    | **Without the other** | All tests of the issue passed: there is no bug | An agent found the bug without an issue |

    If both exist, each one names the other.

??? question "IDs: why an ID for each"
    | Reason | Example |
    |---|---|
    | **Each one can run alone** | Only build, or only flash the board again |
    | **Each one can be used again** | One `CI_ID` for several boards, one `CT_ID` in several pipelines |
    | **A failure says where it belongs** | `CI-ESP32-001` failed: the source. `CD-ESP32-001` failed: the connection to the board |

??? question "Test IDs: why CT_ID and DV_ID, and not one name"
    They check different things, so the first two letters already tell which one it is:

    | | **CT_ID** | **DV_ID** |
    |---|---|---|
    | **Checks** | A **board** that runs, real or virtual | A **design** that is still a file: PCB, circuit, or the logic of an FPGA |
    | Stage | Continuous Testing, after CI and CD | Design Verification, before a board exists |
    | `mock` and `hil` | Both | Only files, so no board |
    | From a GitHub issue | CT Request | HW Request, with the `HW_ID` of the design |

    Both are tests with pytest and run with the same commands. So the commands and stored results have one name for both: `--test-id`, `$TEST_ID`, and `test_id`.

??? question "CT_IDs: why are there so many"
    CI and CD are **one job** each: build this source, flash this board. CT is **divided into many small tests**:

    | Divided by | Example |
    |---|---|
    | **Function** | `CT-UART-*`, `CT-JTAG-*`, `CT-NETWORK-*`. A test that profiles **through** an interface or an instrument has its name in front: `CT-JTAG-PROFILE-001`, and with a Digilent it would be `CT-DIGILENT-PROFILE-<NNN>`. The other profilers are Linux tools of the **server**, with the name of the tool behind it: `CT-PROFILE-PERF-001`, `CT-PROFILE-IPERF3-001`. The test tools have the same form: `CT-TOOL-STRACE-001`. With two or more tools it is `CT-PROFILE-MULTI-<NNN>` or `CT-TOOL-MULTI-<NNN>`, and its [fixture](test-framework/fixtures.md) names them |
    | **Single check** | `CT-UART-001`, `CT-UART-002`, ... |
    | **With or without hardware** | The same `CT_ID` as `mock` or `hil` |

    So a failure names the exact check, only this one is repeated, and one `CT_ID` fits into several pipelines.

??? question "Hardware IDs: why HW_ID, and not PCB_ID"
    Not every hardware design is a circuit board: the logic of an FPGA also has versions, and its own checks. One ID for both keeps them together. The [picture of a board with its designs](hardware/overview.md#board_id-hw_id-and-dv_id) shows how they belong together.

!!! success "Next"
    See which [MCP tool takes which ID](tools/mcp-id-channel-management.md).
    See how CI, CD, and tests are [combined in a pipeline](pipeline/overview.md#combine-them), or [verify a design](hardware/overview.md).
