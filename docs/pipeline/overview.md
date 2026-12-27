# CI/CD/CT Pipeline

<br/>

!!! abstract "CI/CD/CT Pipeline"
    From the source to a tested board, in three stages: **CI** builds, **CD** brings the build onto the board, and **CT** tests it there.
    [CI](ci.md) · [CD](cd.md) · [CT](ct.md) · [Pipeline Runner](../tools/pipeline.md) · [GitHub Issue-driven Workflow](../tools/repeat-tests.md)

```mermaid
flowchart LR
    SRC["Source"] --> CI["CI <br/> build and check"]
    CI -->|BUILD ID| CD["CD <br/> deploy and flash"]
    CD -->|BUILD ID <br/> on the board| CT["CT <br/> test the board, <br/> once or many times"]
    CT -->|TEST ID <br/> and BUILD ID| REP["REPORT"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class SRC entry
    class CI,CD build
    class CT focus
    class REP result
```

!!! info "How to read the picture"
    | Stage | Question | Ends with |
    |---|---|---|
    | **[CI](ci.md)**, Continuous Integration | Does the source build, and is the result sound? | A build |
    | **[CD](cd.md)**, Continuous Deployment | Is exactly this build on the board, and does it start? | A running board |
    | **[CT](ct.md)**, Continuous Testing | Does the board do what it should, also after 100 runs? | Results of tests |

## Three IDs

<br/>

A build is not a test. So CI and CD are named by a **BUILD ID**, and only CT has a **TEST ID**:

| | **BUILD ID** | **TEST ID** | **Pipeline ID** |
|---|---|---|---|
| **Stage** | CI and CD | CT | All of them |
| **What it names** | **What** is built and on the board | **Which check** runs | **Which steps** run, and in which order |
| Example | `BUILD-Board-ESP32-6a48ae7` | `CT-UART-001` | `Board-ESP32` |
| Changes | With every change of the source | Never | Never |
| State | **Planned** | Works | Works |

!!! question "Why a BUILD ID"
    | Reason | Example |
    |---|---|
    | **A result belongs to a build** | `CT-UART-001` failed: with which firmware? |
    | **CD can prove what is on the board** | The board still runs the build of yesterday |
    | **Two builds can be compared** | 0 of 100 runs failed before the change, and 4 of 100 after it |

### BUILD ID

**Planned.** Its parts:

| Part | Example | Meaning |
|---|---|---|
| `BUILD` | `BUILD` | Tells it apart from a TEST ID, which begins with `CT` |
| Pipeline ID | `Board-ESP32` | What was built, and for which board |
| Commit | `6a48ae7` | The commit of the source in Git |
| `+` and a checksum | `+3f2c` | Only if there are changes without a commit |

How each stage uses it:

| Stage | Needs | Gives |
|---|---|---|
| **CI** | The source | **A new BUILD ID.** The build is kept in `result/builds/<BUILD ID>/` |
| **CD** | **Only the BUILD ID**, no source and no toolchain | This build on the board |
| **CT** | The TEST ID; the BUILD ID is that of the board | A result with both IDs |

!!! note "Until then"
    A run is found by its folder `result/<job_id>/`. A [published result](../tests/index.md) has the commit, and before a repeated test the server compares the checksum of the firmware on the board with the build.

!!! success "Next"
    Start with [CI](ci.md), or run the ready pipeline `hello` with the [Pipeline Runner](../tools/pipeline.md).
