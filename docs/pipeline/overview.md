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

| ID | What it does | Example | State |
|---|---|---|---|
| **CI_ID** | **Build and verify** the source, before it is integrated into `main` | `CI-ESP32-001` | **Planned** |
| **CD_ID** | **Deploy and flash** the build of a `CI_ID` onto a board | `CD-ESP32-001` | **Planned** |
| **TEST_ID** | **Run one or several tests**, with [pytest](../pytest_framework.md) | `CT-UART-001` | Works |
| **PIPELINE_ID** | **Manage them together**, in the order that you choose | `Board-ESP32` | Works |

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

**Planned:** the script of a pipeline names them instead of the single commands:

```bash
# Board-ESP32.sh
step build --ci CI-ESP32-001
step flash --cd CD-ESP32-001
step test  --test "CT-UART-*,CT-JTAG-*"
```

!!! note "One ID alone needs no pipeline"
    A pipeline connects at least two steps. A single `TEST_ID` runs with `lnxdev-board-test run CT-UART-001`, also many times.

### From CI to CD

**Planned.** CD needs no source and no toolchain, only the build that CI has kept:

| Part | Meaning |
|---|---|
| `result/builds/CI-ESP32-001/6a48ae7/` | The kept build: `CI_ID`, then the commit of the source |
| `CD-ESP32-001` | Deploys the newest build of its `CI_ID` that has passed |
| `CD-ESP32-001@6a48ae7` | Deploys the build of this commit, for example to go back to the one of last week |

!!! note "Until then"
    CI and CD are steps in the script of a pipeline, such as `step build make` and `step flash`. A run is found by its folder `result/<job_id>/`.

!!! success "Next"
    Start with [CI](ci.md), or run the ready pipeline `hello` with the [Pipeline Runner](../tools/pipeline.md).
