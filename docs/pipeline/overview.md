# CI/CD/CT Pipeline

<br/>

!!! abstract "CI/CD/CT Pipeline"
    From the source to a tested board, in three stages: **CI** builds, **CD** brings the build onto the board, and **CT** tests it there.
    [CI](ci.md) · [CD](cd.md) · [CT](ct.md) · [Pipeline Runner](../tools/pipeline.md) · [GitHub Issue-driven Workflow](../tools/repeat-tests.md)

```mermaid
flowchart LR
    SRC["Source"] --> CI
    subgraph PIPE["PIPELINE_ID: any combination"]
        CI["CI_ID <br/> build and verify"]
        CI -->|build| CD["CD_ID <br/> deploy and flash"]
        CD -->|running <br/> board| CT["TEST_ID <br/> test the board, <br/> once or many times"]
    end
    CT -->|results| REP["REPORT"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class SRC entry
    class CI,CD build
    class CT focus
    class REP result
    style PIPE fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | Stage | Question | Ends with |
    |---|---|---|
    | **[CI](ci.md)**, Continuous Integration | Does the source build, and is the result sound? | A build |
    | **[CD](cd.md)**, Continuous Deployment | Is exactly this build on the board, and does it start? | A running board |
    | **[CT](ct.md)**, Continuous Testing | Does the board do what it should, also after 100 runs? | Results of tests |

## Four IDs

<br/>

Each kind of work has an ID of its own:

| ID | What it does | Example |
|---|---|---|
| **CI_ID** | **Build and verify** the source, before it is integrated into `main` | `CI-ESP32-001` |
| **CD_ID** | **Deploy and flash** the build of a `CI_ID` onto a board | `CD-ESP32-001` |
| **TEST_ID** | **Run one or several tests**, with [pytest](../pytest_framework.md) | `CT-UART-001` |
| **PIPELINE_ID** | **Manage them together**, in the order that you choose | `Board-ESP32` |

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

    So a failure names the exact check, only this one is repeated, and one `TEST_ID` fits into several pipelines. `CT` is the stage, and `TEST_ID` is a single test in it.

### Combine Them

A `PIPELINE_ID` contains what you want:

| You want | In the pipeline |
|---|---|
| **Everything** | `CI_ID`, then `CD_ID`, then `TEST_ID` |
| **Only CI and CD** | `CI_ID`, then `CD_ID` |
| **Test a board that is ready** | Only `TEST_ID`, several of them |
| **Flash again, then test** | `CD_ID`, then `TEST_ID` |

The script of a pipeline names them instead of the single commands:

```bash
# my-board/my-board.sh, with device = "Board-ESP32" in my-board.toml
step build --ci CI-ESP32-001
step flash --cd CD-ESP32-001
step test  --test "CT-UART-*,CT-JTAG-*"
```

!!! info "What the script says"
    | Option | Meaning |
    |---|---|
    | `--ci CI-ESP32-001` | All steps of this `CI_ID`, then the build is kept |
    | `--cd CD-ESP32-001` | The build of **this run**; without CI in the script, the newest one that has passed |
    | `--test "..."` | One `TEST_ID`, several with commas, or a group with `*` |
    | `--mode hil` | Tests with the real board. Default: `mock`, or what `--fixture-mode` says |

!!! note "One ID alone needs no pipeline"
    A pipeline connects at least two steps. One ID runs by itself, also many times:

    ```bash
    lnxdev-pipeline list                    # shows every CI_ID and CD_ID
    lnxdev-pipeline run CI-ESP32-001
    lnxdev-pipeline run CD-ESP32-001        # a real board asks you first
    lnxdev-board-test run CT-UART-001
    ```

### From CI to CD

CD needs no source and no toolchain, only the build that CI has kept:

| Part | Meaning |
|---|---|
| `result/builds/CI-ESP32-001/6a48ae7/` | The kept build: `CI_ID`, then the commit of the source |
| `CD-ESP32-001` | Deploys the newest build of its `CI_ID` that has passed |
| `CD-ESP32-001@6a48ae7` | Deploys the build of this commit, for example to go back to the one of last week |

!!! note "Name of a kept build"
    | Name | Source |
    |---|---|
    | `6a48ae7` | Exactly this commit |
    | `6a48ae7+3f2c` | This commit with changes that are not committed. Files that Git ignores do not count |
    | `build-1a2b3c4d` | Not in Git: a checksum of the kept files |

    Only a build whose steps have **all passed** is kept. Nothing deletes old builds: remove folders that you no longer need.

!!! note "Without an ID"
    `step build make` and `step flash` still work in a script, but keep no build.

## What an ID Gives You

<br/>

```mermaid
flowchart LR
    P["PIPELINE_ID"] --> CI["CI_ID"]
    P --> CD["CD_ID"]
    P --> T["TEST_ID"]
    T --> R["Test Results <br/> Debugger Results <br/> Profiler Results"]
    CI --> L["Logs"]
    CD --> L
    R --> L
    L --> S["Source Code <br/> References"]
    S --> C["Root Cause <br/> Analysis"]
    C --> F["Recommended Fix"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class P entry
    class CI,CD,T build
    class R,L result
    class S,C,F focus
```

!!! info "How to read the picture"
    | Result | Of | Where | State |
    |---|---|---|---|
    | **Test Results** | `TEST_ID` | `test/`, and the page of the job on this site | Works |
    | **Debugger Results** | `TEST_ID` | `debug/`: GDB, and the reason of a crash | Works |
    | **Profiler Results** | `TEST_ID` | `profiling/` | Works |
    | **Logs** | Every ID | `build/`, `deploy/`, `logs/`, with a list of errors and warnings | Works |
    | **Source Code References** | Every ID | File and line behind an error | **Planned**. Today the AI agent looks for them |
    | **Root Cause Analysis** | Every ID | Why it failed, written by an AI agent | **Planned**. Today it is in the answer of the agent, not in the report |
    | **Recommended Fix** | Every ID | What to change, see [Code Modification](../code-modification.md) | **Planned**. It is only a proposal: you approve it |

    The folders are in `result/<job_id>/run-001/`.

!!! question "Why the last three belong to every ID"
    A build or a flash can fail as well. `CI-ESP32-001` failed: the compiler names a file and a line, and there is a cause and a fix, although no test has run.

!!! success "Next"
    Start with [CI](ci.md), or run the ready pipeline `hello` with the [Pipeline Runner](../tools/pipeline.md).
