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
    I["ISSUE_ID <br/> request"] ==> M["MAIN MCP <br/> registers the job, <br/> reserves the board"]
    M ==>|only CI/CD| CICD
    M ==>|everything| P
    M ==>|only tests| CT
    subgraph WORK["WORK: can be repeated"]
        subgraph CICD["CI/CD"]
            CI["CI_ID <br/> build"] --> CD["CD_ID <br/> flash"]
        end
        P["PIPELINE_ID"] --> CICD
        P --> CT["CT_ID <br/> test of a board"]
        P --> DV["DV_ID <br/> test of a design"]
    end
    subgraph THING["WHAT IS TESTED"]
        B["BOARD_ID <br/> board"]
        H["HW_ID <br/> PCB, module, <br/> FPGA logic"] -->|are in| B
    end
    CICD --> B
    CT -->|tests| B
    DV -->|checks| H
    WORK -->|each run <br/> is kept| J[("RUN_ID <br/> results")]
    CT & DV -->|failed, <br/> analyzed| BUG["BUG_ID <br/> problem"]
    BUG --> F["PATCH_ID <br/> change"]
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

!!! info "What the picture shows"
    | Part | Meaning |
    |---|---|
    | **Request** | Somebody asks for a run on GitHub. One issue asks for **one** of five: a `PIPELINE_ID`; `CT_ID`s; a `CI_ID`, a `CD_ID`, or both; an `HW_ID`; or a `PATCH_ID` or `BUG_ID`. Each has its own [form](specification/github-issue-forms.md) |
    | **MAIN MCP** | Every job is registered here first, whether an issue, an AI agent, or a person has started it. It reserves the board, so a board has only one job at a time |
    | **Work** | Is defined once and runs as often as you want |
    | **What is tested** | **`BOARD_ID`**: the whole board. **`HW_ID`**: one design in it, such as its PCB, a module, or the logic of an FPGA; a board has one or several. A `DV_ID` checks one `HW_ID`, and a `CT_ID` tests the whole board |
    | **RUN_ID** | One job that was really started, and where its results are kept. You look into it |
    | **BUG_ID, PATCH_ID** | Come after a **failed `CT_ID` or `DV_ID`**: first the analysis, then the change, and then the same test again |

## All IDs

<br/>

!!! abstract "The first two letters say what it is"
    Every ID that you choose or that the server gives begins with two letters, and no two kinds have the same. So each title, link, and folder shows at once what it is:

    | Letters | ID | Example |
    |---|---|---|
    | **`PL-`** | `PIPELINE_ID` | `PL-ESP32-Full` |
    | **`CI-`** | `CI_ID` | `CI-ESP32-001` |
    | **`CD-`** | `CD_ID` | `CD-ESP32-001` |
    | **`CT-`** | `CT_ID` | `CT-UART-001` |
    | **`DV-`** | `DV_ID` | `DV-ERC-001` |
    | **`BD-`** | `BOARD_ID` | `BD-ESP32`; a virtual board is `BD-Sim-...` |
    | **`HW-`** | `HW_ID` | `HW-PCB-FILTER-001` |
    | **`BG-`** | `BUG_ID` | `BG-UART-001` |
    | **`PT-`** | `PATCH_ID` | `PT-UART-001` |

    Only two have none: an `ISSUE_ID` is the number of GitHub, such as `#12`, and a `RUN_ID` begins with its time, then the ID that ran: `20260115-100000-PL-ESP32-Full`.

!!! info "Names until v0.16"
    Pipelines and boards had no letters: `Board-ESP32` was a board **and** a pipeline. The site shows older results with the names of today; only their `RUN_ID` stays, because it is the name of the folder. `lnxdev-cli run hello` still finds `PL-hello`.

    **On a server**, the installation renames the boards in `devices.toml`, their folders in `result/`, and the pipelines that come with this software. It keeps the old settings as `devices.toml.before-v0.17`. Pipelines of your own keep their names, so rename them yourself: the folder and the files in it.

| Kind | ID | Definition | Used for | Example |
|---|---|---|---|---|
| **Request** | **ISSUE_ID** | Number of a [GitHub issue](tools/github-issue-driven-workflow.md) | **Ask** for a run from outside, and get the answer in the same place | `#12` |
| **Work** | **PIPELINE_ID** | A list of steps in a fixed order: CI, CD, tests, or only tests | **Run everything** with one command | `PL-ESP32` |
| | **CI_ID** | Steps that build and verify one source | **Build** in a [fixed environment](pipeline/ci.md#environment-of-a-ci_id), find mistakes without a board, and keep the build for CD | `CI-ESP32-001` |
| | **CD_ID** | One board, and the `CI_ID` whose build it gets | **Deploy and flash** with its [flash settings](pipeline/cd.md#flash-settings-of-a-cd_id), also an older build to go back | `CD-ESP32-001` |
| | **CT_ID** | One test of a **board** with [pytest](pytest-framework.md), or a group of them | **Check** one function of the board, with `mock` or `hil` | `CT-UART-001` |
| | **DV_ID** | One test of a **design** with pytest, or a group of them: a circuit board (PCB), or the logic of an FPGA | **Check** one property of the design, before a board exists | `DV-ERC-001` |
| **What is tested** | **HW_ID** | One **version** of a hardware design: the PCB of a board, a module such as a filter, or the logic of an FPGA | **Improve** a design step by step, and compare its versions | `HW-PCB-AM62A7-001` |
| | **BOARD_ID** | The name of a **whole** board, real or virtual, in `devices.toml`. It has one or several `HW_ID`s | **Keep together** what its jobs share: builds, bugs, patches, reports, and captures | `BD-ESP32` |
| **Record** | **RUN_ID** | One job that was started: its time, and what ran. All its repetitions belong to it | **Ask** for its result, and find it again later | `20260115-100000-PL-hello` |
| | **BUG_ID** | A problem that has to be fixed, written **after the analysis** of a failed `CT_ID` or `DV_ID` | **Keep** what fails, where in the source, and why, until it is fixed | `BG-UART-001` |
| | **PATCH_ID** | One change of the target source for a `BUG_ID` | **Fix** the bug: propose, approve, apply, and prove the change | `PT-UART-001` |

### Choose, Then Run

Most IDs are a **choice**: what should run. The `RUN_ID` is the job that was really **started**:

| | Choice | Job |
|---|---|---|
| **ID** | `PIPELINE_ID`, `CI_ID`, `CD_ID`, `CT_ID`, `DV_ID` | **`RUN_ID`** |
| **Question** | What should run? | What did run, and when? |
| How many | Defined once | A new one with each start |
| Example | `PL-ESP32` | `20260115-100000-PL-ESP32` |

Between the two is the **Main MCP**:

```mermaid
flowchart LR
    C["CHOICE <br/> PIPELINE_ID, CI_ID, <br/> CD_ID, CT_ID, DV_ID"] --> M["MAIN MCP <br/> registers the job, <br/> reserves the board"]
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

!!! info "When the board is in use"
    | Started by | What happens |
    |---|---|
    | `delegate_work`, `collect_logs` | Wait in the line of the board |
    | `lnxdev-cli run` | Wait only with `--wait <seconds>`, [behind all others](tools/device-locks.md#commands-come-last), otherwise they are refused |
    | A GitHub issue | See [GitHub Issue-driven Workflow](tools/github-issue-driven-workflow.md) |

The folder of a job has only files, and the files of each repetition start with its number:

```text
PIPELINE_ID  PL-ESP32
├── RUN_ID  20260115-100000-PL-ESP32      a folder: started in the morning, repeated 3 times
│   ├── report.json                          all repetitions together
│   ├── run-001-report.json, run-001-*       files of the first repetition
│   ├── run-002-report.json, run-002-*       files of the second repetition
│   └── run-003-report.json, run-003-*       files of the third repetition
└── RUN_ID  20260115-180000-PL-ESP32      a folder: started again in the evening
    ├── report.json
    └── run-001-report.json, run-001-*
```

!!! info "run-001 is no ID"
    A job that is repeated 100 times has **one** `RUN_ID`. Inside its folder, the files of each repetition start with its number: `run-001` to `run-100`.

    Each repetition is **stored separately**, with its own results and logs, so one failure among 100 runs can still be examined.

### What a RUN_ID Records

<br/>

A pipeline has several IDs. All of them are kept below its one `RUN_ID`:

```text
RUN_ID  20260115-100000-PL-ESP32
├── report.json                              PIPELINE_ID, BOARD_ID, HW_ID, and the statistics of all repetitions
├── run-001-report.json                      first repetition: each step with its CI_ID or CD_ID, and the build on the board
├── run-001-build-CI-ESP32-001.build.log     output of a step of CI
├── run-001-build-CI-ESP32-001.build.json    result of this step
├── run-001-deploy-CD-ESP32-001.flash.log    output of CD
├── run-001-test-CT-UART-001.log             what this CT_ID has written
├── run-001-test-CT-UART-001.json            result of this CT_ID
├── run-001-log-uart.log                     what the board has printed
├── run-002-report.json                      second repetition
└── run-002-test-CT-UART-001.json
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

Most names have three parts: `CI-ESP32-001`.

| Part | In the example | Meaning |
|---|---|---|
| **Kind** | `CI` | What it is, see the next table |
| **Group** | `ESP32` | The board, the function, or the design, in capital letters and digits |
| **Number** | `001` | Always three digits |

| ID | Form | What the number means | Who gives it |
|---|---|---|---|
| **CI_ID** | `CI-<GROUP>-<NNN>` | The next free one | You |
| **CD_ID** | `CD-<GROUP>-<NNN>` | The next free one | You |
| **CT_ID** | `CT-<GROUP>-<NNN>` | The next free one; `*` instead of it means the whole group | Who writes the test |
| **DV_ID** | `DV-<ERC, DRC, SIM, or RTL>-<NNN>` | The same | Who writes the test |
| **HW_ID** | `HW-<DESIGN>-<NNN>` | The **version** of the design | You |
| **BUG_ID** | `BG-<GROUP>-<NNN>` | The next free one of the server; the group is that of the test | The server |
| **PATCH_ID** | `PT-<GROUP>-<NNN>` | The same | The server |
| **RUN_ID** | `<date>-<time>-<name>` | None: the time makes it unique. A second job with this name in the same second gets `-2` at the end, on all boards together | The server |
| **PIPELINE_ID** | `PL-<name>`, the name of its folder | None | You |
| **BOARD_ID** | `BD-<name>`, the name in `devices.toml`; a virtual board is `BD-Sim-<name>` | None | You |
| **ISSUE_ID** | `#<number>` | The next one of the repository | GitHub |

!!! warning "Never use a number twice"
    Old results, issues, and commits name it. If something changes its meaning, give it a new number.

### CT and DV

The name of a test starts with its kind:

| Start | Stage | Checks | Groups |
|---|---|---|---|
| **`CT`** | [Continuous Testing](pipeline/ct.md) | A board, with `mock` or `hil` | `CT-UART-*`, `CT-JTAG-*`, `CT-NETWORK-*`, `CT-PROFILE-*`, and [others](pytest-framework.md#all-tests) |
| **`DV`** | [Design Verification](hardware/overview.md) | A design, only files | `DV-ERC-*` circuit diagram, `DV-DRC-*` layout, `DV-SIM-*` circuit simulation, `DV-RTL-*` logic of an FPGA |

## How They Are Connected

<br/>

| From | To | Why |
|---|---|---|
| ISSUE_ID | PIPELINE_ID, CI_ID, CD_ID, CT_ID, HW_ID, BUG_ID, PATCH_ID | An issue asks for a pipeline, for a test of a board (`CT`), for CI and CD, for the checks of a design (`HW_ID`, with its `DV-*` tests), or to test a bug or a patch again |
| CI_ID | CD_ID | CD takes exactly the build that CI has kept |
| CD_ID | BOARD_ID | Each `CD_ID` names its board |
| **HW_ID** | **HW_ID** | `based_on`: the version that it was made from |
| **HW_ID** | **BOARD_ID** | `hw_ids` in `devices.toml`: the designs in this board, each with its version. For a board that is not built yet, or that you do not have, `board` in `hw_ids.toml` names it |
| HW_ID | DV_ID | `tests`: the `DV-*` tests that verify this design |
| **CT_ID, DV_ID** | **BUG_ID** | A bug always names the test that shows it. Without this test, nobody can prove that it is fixed |
| **BUG_ID** | **PATCH_ID** | A bug can need several patches, and a patch belongs to one bug |
| PIPELINE_ID, CI_ID, CD_ID, CT_ID, DV_ID | RUN_ID | Each start gives a new one |
| **RUN_ID** | **BUG_ID** | The job in which the test has failed |
| PATCH_ID | RUN_ID | The job in which the same test has passed proves the patch |

## Where They Are Defined and Used

<br/>

| ID | Defined in | Run it | Label of an issue | Published results |
|---|---|---|---|---|
| **ISSUE_ID** | GitHub gives the number | The label `test:start` starts what the issue asks for | - | A comment in the issue |
| **PIPELINE_ID** | The folder in `mcp/pipeline_runner/` | `run_pipeline("PL-hello")` | `PIPELINE_ID:` | [Pipeline Results](tests/pipeline-results.md) |
| **CI_ID** | `mcp/pipeline_runner/ci_cd_ids.toml` | `build_project("CI-HELLO-001")` | `CI_ID:` | [CI/CD Results](tests/ci-cd-results.md) |
| **CD_ID** | The same file | `run_pipeline("CD-HELLO-001")` | `CD_ID:` | [CI/CD Results](tests/ci-cd-results.md) |
| **CT_ID** | The marker of a test in `mcp/pytest/` | `run_test("CT-UART-001")` | `CT_ID:` | [CT Results](tests/ct-results.md) |
| **HW_ID** | `mcp/pipeline_runner/hw_ids.toml` | With its tests: `run_test("DV-*")`, or `run_pipeline("PL-PCB-Check")` | `HW_ID:` | [Hardware Results](tests/hardware-results.md) |
| **BOARD_ID** | `mcp/configs/devices.toml`; for a board that you do not have or that is not built yet, `board` in `hw_ids.toml` | - | - | [All Servers](tests/all-servers.md) |
| **RUN_ID** | The server gives it at the start | Returned by `run_test`, `run_pipeline`, `build_project`, and `delegate_work` | - | Its own page |
| **DV_ID** | The marker of a test in `mcp/pytest/` | `run_test("DV-ERC-001")` | With its `HW_ID` | [Hardware Results](tests/hardware-results.md) |
| **BUG_ID** | Written after the analysis of a failed `CT_ID` or `DV_ID` | `report_bug`, `get_bugs` | `BUG_ID:` | [Patch Results](tests/patch-results.md); the answer to an issue names it |
| **PATCH_ID** | Written for a `BUG_ID` | `propose_patch`, `apply_patch`, `update_patch`; for you, `lnxdev-cli patch` | `PATCH_ID:`, to test it again | [Patch Results](tests/patch-results.md) |

### Folders

The folders of the workspace have the same names:

```text
~/workspace/
├── target_projects/patch/<PROJECT>/<PATCH_ID>.md   # the patch, to read; <PATCH_ID>.diff: the change
├── mcp/
│   ├── configs/devices.toml                # BOARD_ID, and the hw_ids of a board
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
    └── no-board/                           # jobs without a board; inside as above
```

!!! question "Why designs have a folder of their own below the board"
    They belong to the board, also before it is built. But a design has no firmware, no UART, and no lock. It has versions instead. A board has builds, bugs, and patches that all its jobs share.

## Questions

<br/>

!!! question "ISSUE_ID or BUG_ID"
    | | **ISSUE_ID** | **BUG_ID** |
    |---|---|---|
    | **Is** | A **request** or a question | A **problem to fix**, whose cause is known |
    | **Comes** | Before the run | After a failed test and its analysis |
    | **Without the other** | All tests of the issue passed: there is no bug | An agent found the bug without an issue |

    If both exist, each one names the other.

!!! question "Why an ID for each"
    | Reason | Example |
    |---|---|
    | **Each one can run alone** | Only build, or only flash the board again |
    | **Each one can be used again** | One `CI_ID` for several boards, one `CT_ID` in several pipelines |
    | **A failure says where it belongs** | `CI-ESP32-001` failed: the source. `CD-ESP32-001` failed: the connection to the board |

!!! question "Why CT_ID and DV_ID, and not one name"
    They check different things, so the first two letters already tell which one it is:

    | | **CT_ID** | **DV_ID** |
    |---|---|---|
    | **Checks** | A **board** that runs, real or virtual | A **design** that is still a file: PCB, circuit, or the logic of an FPGA |
    | Stage | Continuous Testing, after CI and CD | Design Verification, before a board exists |
    | `mock` and `hil` | Both | Only files, so no board |
    | From a GitHub issue | CT Request | HW Request, with the `HW_ID` of the design |

    Both are tests with pytest and run with the same commands. So the commands and stored results have one name for both: `--test-id`, `$TEST_ID`, and `test_id`.

!!! question "Why are there so many CT_IDs"
    CI and CD are **one job** each: build this source, flash this board. CT is **divided into many small tests**:

    | Divided by | Example |
    |---|---|
    | **Function** | `CT-UART-*`, `CT-JTAG-*`, `CT-NETWORK-*`, `CT-PROFILE-*` |
    | **Single check** | `CT-UART-001`, `CT-UART-002`, ... |
    | **With or without hardware** | The same `CT_ID` as `mock` or `hil` |

    So a failure names the exact check, only this one is repeated, and one `CT_ID` fits into several pipelines.

!!! question "Why HW_ID, and not PCB_ID"
    Not every hardware design is a circuit board: the logic of an FPGA also has versions, and its own checks. One ID for both keeps them together. The [picture of a board with its designs](hardware/overview.md#board_id-hw_id-and-dv_id) shows how they belong together.

!!! success "Next"
    See which [MCP tool takes which ID](tools/ids-in-the-mcp.md).
    See how CI, CD, and tests are [combined in a pipeline](pipeline/overview.md#combine-them), or [verify a design](hardware/overview.md).
