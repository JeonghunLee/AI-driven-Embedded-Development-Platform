# Development Workflow

<br/>

!!! abstract "Development Workflow"
    The whole way of one change, from an idea or a failure to a proven version on the board. Each step names its [ID](id-structure.md) and the page that explains it.
    [System Architecture](index.md) · [ID Structure](id-structure.md) · [CI/CD/CT Pipeline](pipeline/overview.md)

```mermaid
flowchart LR
    W["Wish, failure, <br/> or GitHub issue"] --> C["Change on <br/> a work branch"]
    C --> CI["CI <br/> build, verify"]
    CI --> CD["CD <br/> onto the board"]
    CD --> CT["CT <br/> tests"]
    CT -->|passed| M["Merge <br/> into main"]
    CT -->|failed| A["Analysis <br/> BUG_ID"]
    A --> P["PATCH_ID <br/> you approve"]
    P --> C

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class W entry
    class CI,CD,CT focus
    class C,M,A,P result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **CI, CD, CT** | Always in this order. One [pipeline](tools/pipeline-runner.md) can do all three |
    | The way back | A failure is analyzed and recorded first. The source is changed only after your approval |
    | Merge | Only when everything has passed |

## Step by Step

<br/>

| Step | What happens | ID | Page |
|---|---|---|---|
| **1. Prepare** | The server, its tools, and the board are ready | `BOARD_ID` | [Development Servers](development-servers.md), [Tool Installation](tool-installation.md) |
| **2. Reserve** | One AI agent takes the project and works on its own branch | - | [Change It Step by Step](host-and-target-management.md#change-it-step-by-step) |
| **3. Build and verify** | Compiler, size, unit test, memory | `CI_ID` | [CI](pipeline/ci-cd-ct.md#continuous-integration-ci) |
| **4. Deploy and flash** | The kept build goes onto the board | `CD_ID` | [CD](pipeline/ci-cd-ct.md#continuous-deployment-cd) |
| **5. Test** | First `mock`, then the real board with `hil` | `CT_ID` | [CT](pipeline/ci-cd-ct.md#continuous-testing-ct) |
| **6. Analyze** | Only after a failure: find the cause | `BUG_ID` | [Linux Analysis](linux-analysis.md), [Bug Management](code-modification/bug-management.md) |
| **7. Correct** | Propose, approve, apply, and run the same tests again | `PATCH_ID` | [Patch Management](code-modification/patch-management.md), [Verify a Patch](code-modification/patch-management.md#verify-a-patch) |
| **8. Look at the results** | Every job is kept | `RUN_ID` | [Execution Results](tests/index.md) |

!!! example "Virtual ESP32: try it without a board"
    The virtual ESP32 does all steps: `run_pipeline("PL-Sim_ESP32-CI-CD-CT-UART-Full-001")`. The same way with a real ESP32, and a real mistake in its firmware, is in [A Bug on a Real Board](pipeline/overview.md#example-a-bug-on-a-real-board).

## Who Starts It

<br/>

!!! note "Hardware design: it has its own way"
    A circuit, a PCB, or the logic of an FPGA has no CD and no board yet. It is checked with `DV-*` tests, see [Hardware Verification](hardware/overview.md).

| Start | When | Page |
|---|---|---|
| **You, in a terminal** | You know what to run | [CLI Commands](specification/cli-commands.md) |
| **An AI agent** | You describe the goal, and the agent chooses the steps | [MCP Overview](tools/overview.md) |
| A GitHub issue | You are not at the server, or somebody else asks | [GitHub Issue-driven Workflow](tools/github-issue-driven-workflow.md) |

!!! success "Next"
    Learn the names of all these steps in [ID Structure](id-structure.md).
