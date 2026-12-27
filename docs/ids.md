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
    I["ISSUE_ID <br/> request"] ==>|only CI/CD| CICD
    I ==>|everything| P
    I ==>|only tests| T
    subgraph WORK["WORK: can be repeated"]
        subgraph CICD["CI/CD"]
            CI["CI_ID <br/> build"] --> CD["CD_ID <br/> flash"]
        end
        P["PIPELINE_ID"] --> CICD
        P --> T["TEST_ID <br/> CT-*, DV-*"]
    end
    subgraph THING["WHAT IS TESTED"]
        B["BOARD_ID <br/> board"]
        H["HW_ID <br/> design"] -->|is built as| B
    end
    CICD --> B
    T -->|CT| B
    T -->|DV| H
    WORK -->|each run <br/> is kept| J[("JOB_ID <br/> results")]
    T -->|failed, <br/> analyzed| BUG["BUG_ID <br/> problem"]
    BUG --> F["PATCH_ID <br/> change"]
    F -->|build and <br/> test again| P

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class I entry
    class CI,CD,T,P build
    class H,B focus
    class J,BUG,F result
    style CICD fill:#7048e822,stroke:#7048e8
    style WORK fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style THING fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! info "What the picture shows"
    | Part | Meaning |
    |---|---|
    | **Request** | Somebody asks for a run on GitHub. One issue asks for **one** of three: a `PIPELINE_ID`, `TEST_ID`s of a board, or a `CI_ID`, a `CD_ID`, or both. Each has its own [form](specification/issue-forms.md) |
    | **Work** | Is defined once and runs as often as you want |
    | **What is tested** | A design as files, or a board that was made from it |
    | **JOB_ID** | **Keeps the results** of one execution. It leads to nothing else: you look into it |
    | **BUG_ID, PATCH_ID** | Come after a **failed `TEST_ID`**: first the analysis, then the change, and then the same test again |

## All IDs

<br/>

| Kind | ID | Definition | Used for | Example |
|---|---|---|---|---|
| **Request** | **ISSUE_ID** | Number of a [GitHub issue](tools/repeat-tests.md) | **Ask** for a run from outside, and get the answer in the same place | `#12` |
| **Work** | **PIPELINE_ID** | A list of steps in a fixed order: CI, CD, tests, or only tests | **Run everything** with one command | `Board-ESP32` |
| | **CI_ID** | Steps that build and verify one source | **Build** in a [fixed environment](pipeline/ci.md#environment-of-a-ci_id), find mistakes without a board, and keep the build for CD | `CI-ESP32-001` |
| | **CD_ID** | One board, and the `CI_ID` whose build it gets | **Deploy and flash** with its [flash settings](pipeline/cd.md#flash-settings-of-a-cd_id), also an older build to go back | `CD-ESP32-001` |
| | **TEST_ID** | One test with [pytest](pytest_framework.md), or a group of them | **Check** one function of a board (`CT`), or one property of a design (`DV`) | `CT-UART-001`, `DV-ERC-001` |
| **What is tested** | **HW_ID** | One **version** of a hardware design: a circuit board, or the logic of an FPGA | **Improve** a design step by step, and compare its versions | `HW-AM62A7-001` |
| | **BOARD_ID** | The name of a real or virtual board in `devices.toml` | **Keep together** what its jobs share: builds, bugs, patches, reports, and captures | `Board-ESP32` |
| **Record** | **JOB_ID** | One execution: its time, and what ran | **Find** one result again | `20260115-100000-hello` |
| | **BUG_ID** | A problem that has to be fixed, written **after the analysis** of a failed `TEST_ID` | **Keep** what fails, where in the source, and why, until it is fixed | `BUG-UART-001` |
| | **PATCH_ID** | One change of the target source for a `BUG_ID` | **Fix** the bug: propose, approve, and prove the change | `PATCH-UART-001` |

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
| **TEST_ID** | `CT-<GROUP>-<NNN>`, `DV-<ERC, DRC, SIM, or RTL>-<NNN>` | The next free one; `*` instead of it means the whole group | Who writes the test |
| **HW_ID** | `HW-<DESIGN>-<NNN>` | The **version** of the design | You |
| **BUG_ID** | `BUG-<GROUP>-<NNN>` | The next free one of the server; the group is that of the test | The server |
| **PATCH_ID** | `PATCH-<GROUP>-<NNN>` | The same | The server |
| **JOB_ID** | `<date>-<time>-<name>` | None: the time makes it unique | The server |
| **PIPELINE_ID** | The name of its folder | None | You |
| **BOARD_ID** | The name in `devices.toml`; virtual boards start with `Sim-` | None | You |
| **ISSUE_ID** | `#<number>` | The next one of the repository | GitHub |

!!! warning "Never use a number twice"
    Old results, issues, and commits name it. If something changes its meaning, give it a new number.

### CT and DV

A `TEST_ID` starts with the stage that it belongs to:

| Start | Stage | Checks | Groups |
|---|---|---|---|
| **`CT`** | [Continuous Testing](pipeline/ct.md) | A board, with `mock` or `hil` | `CT-UART-*`, `CT-JTAG-*`, `CT-NETWORK-*`, `CT-PROFILE-*`, and [others](pytest_framework.md#all-tests) |
| **`DV`** | [Design Verification](hardware/overview.md) | A design, only files | `DV-ERC-*` circuit diagram, `DV-DRC-*` layout, `DV-SIM-*` circuit simulation, `DV-RTL-*` logic of an FPGA |

## How They Are Connected

<br/>

| From | To | Why |
|---|---|---|
| ISSUE_ID | PIPELINE_ID, CI_ID, CD_ID, TEST_ID | An issue asks for a pipeline, for a test of a board (`CT`), or for CI and CD. The checks of a design (`DV`) are only started on the server |
| CI_ID | CD_ID | CD takes exactly the build that CI has kept |
| CD_ID | BOARD_ID | Each `CD_ID` names its board |
| **HW_ID** | **HW_ID** | `based_on`: the version that it was made from |
| **HW_ID** | **BOARD_ID** | `hw_id` in `devices.toml`: the board was made from this version |
| HW_ID | TEST_ID | `tests`: the `DV-*` tests that verify this design |
| **TEST_ID** | **BUG_ID** | A bug always names the test that shows it. Without this test, nobody can prove that it is fixed |
| **BUG_ID** | **PATCH_ID** | A bug can need several patches, and a patch belongs to one bug |
| PATCH_ID | JOB_ID | The job in which the same test has passed proves the patch |

## Where They Are Defined and Used

<br/>

| ID | Defined in | Run it | Label of an issue | Published results |
|---|---|---|---|---|
| **ISSUE_ID** | GitHub gives the number | The label `test:repeat` starts what the issue asks for | - | A comment in the issue |
| **PIPELINE_ID** | The folder in `mcp/pipeline_runner/` | `lnxdev-pipeline run hello` | `pipeline:` | [Pipeline Results](tests/pipeline-results.md) |
| **CI_ID** | `mcp/pipeline_runner/ci_cd_ids.toml` | `lnxdev-pipeline run CI-HELLO-001` | `ci:` | [CI/CD Results](tests/ci-cd-results.md) |
| **CD_ID** | The same file | `lnxdev-pipeline run CD-HELLO-001` | `cd:` | [CI/CD Results](tests/ci-cd-results.md) |
| **TEST_ID** | The marker of a test in `mcp/pytest/` | `lnxdev-board-test run CT-UART-001` | `id:`, only for `CT` | [Pytest Results](tests/pytest-results.md) |
| **HW_ID** | `mcp/pipeline_runner/hw_ids.toml` | With its tests: `lnxdev-board-test run "DV-*"`, or `lnxdev-pipeline run PCB-Check` | - | [Hardware Results](tests/hardware-results.md) |
| **BOARD_ID** | `mcp/configs/devices.toml` | - | - | [Results by Server](tests/remote-server.md) |
| **JOB_ID** | The server gives it | - | - | Its own page |
| **BUG_ID** | Written after the analysis of a failed `TEST_ID` | `report_bug`, `get_bugs` | - | [Patch Results](tests/patch-results.md); the answer to an issue names it |
| **PATCH_ID** | Written for a `BUG_ID` | `propose_patch`, `update_patch` | - | [Patch Results](tests/patch-results.md) |

### Folders

The folders of the workspace have the same names:

```text
~/workspace/
├── project-main/patches/<PATCH_ID>/        # the patch, to read and to commit
├── mcp/
│   ├── configs/devices.toml                # BOARD_ID, and the hw_id of a board
│   ├── pipeline_runner/
│   │   ├── <PIPELINE_ID>/                  # settings and steps
│   │   ├── ci_cd_ids.toml                  # CI_ID and CD_ID
│   │   └── hw_ids.toml                     # HW_ID
│   └── pytest/test_cases/                  # TEST_ID, in the marker of each test
└── result/
    ├── <BOARD_ID>/
    │   ├── <JOB_ID>/run-001/test/<TEST_ID>.json
    │   ├── builds/<CI_ID>/<commit>/        # CD_ID takes the build from here
    │   ├── bugs/<BUG_ID>/
    │   └── patches/<PATCH_ID>/
    ├── no-board/                           # jobs without a board; inside as above
    └── hw/<HW_ID>/<JOB_ID>/                # design verification, for each version
```

!!! question "Why designs are separate"
    A design has no firmware, no UART, and no lock. It has versions instead. A board has builds, bugs, and patches that all its jobs share.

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
    | **Each one can be used again** | One `CI_ID` for several boards, one `TEST_ID` in several pipelines |
    | **A failure says where it belongs** | `CI-ESP32-001` failed: the source. `CD-ESP32-001` failed: the connection to the board |

!!! question "Why TEST_ID, and not CT_ID"
    CI and CD are **one job** each: build this source, flash this board. CT is **divided into many small tests**, and each one has its own ID:

    | Divided by | Example |
    |---|---|
    | **Function** | `CT-UART-*`, `CT-JTAG-*`, `CT-NETWORK-*`, `CT-PROFILE-*` |
    | **Single check** | `CT-UART-001`, `CT-UART-002`, ... |
    | **With or without hardware** | The same `TEST_ID` as `mock` or `hil` |

    So a failure names the exact check, only this one is repeated, and one `TEST_ID` fits into several pipelines. `CT` and `DV` are the stage, and `TEST_ID` is a single test in it.

!!! question "Why HW_ID, and not PCB_ID"
    Not every hardware design is a circuit board: the logic of an FPGA also has versions, and its own checks. One ID for both keeps them together.

!!! success "Next"
    See how CI, CD, and tests are [combined in a pipeline](pipeline/overview.md#combine-them), or [verify a design](hardware/overview.md).
