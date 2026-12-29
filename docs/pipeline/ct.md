# Continuous Testing (CT)

<br/>

!!! abstract "Continuous Testing (CT)"
    Tests the running board, once or many times, and looks for the cause after a failure. Its tests have a [`CT_ID`](../id-structure.md#all-ids).
    [Overview](overview.md) · [Pytest Framework](../pytest-framework.md) · [Linux Analysis](../linux-analysis.md)

```mermaid
flowchart LR
    subgraph REQ["REQUEST: one of these"]
        RA["AI Agent <br/> through SSH"]
        RG["GitHub Issue <br/> label CT_ID:CT-UART-001"]
        RP["Command, comes last <br/> lnxdev-cli run"]
    end
    RA & RG & RP --> MAIN["MAIN MCP <br/> registers the job, <br/> gives the board"]
    MAIN -.- SUB["Sub MCPs <br/> left out here"]
    MAIN ==>|board is reserved| T["TEST <br/> steps and CT_ID"]
    BOARD["Board with <br/> the build of CD"] --> T
    T -->|again| T
    T -->|failed| A["Look for the cause <br/> 1. dmesg <br/> 2. /proc, /sys <br/> 3. own checks"]
    T -->|passed| R["Report"]
    A --> R
    R -->|result| MAIN

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef skip fill:none,stroke:#868e96,stroke-dasharray:5 5
    class SUB skip
    class BOARD,RA,RG,RP entry
    class MAIN focus
    class T,A build
    class R result
    style REQ fill:#1c7ed611,stroke:#1c7ed6,stroke-width:2px
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Request** | An agent asks with `run_test` for one test, or with `run_pipeline`; an issue with its label. A command is possible, but [comes last](../tools/device-locks.md#commands-come-last) |
    | **Main MCP** | Takes every request, no matter who asks. It registers the job and lets it start when nothing that it needs is in use; otherwise the request waits or is refused |
    | Sub MCPs, dotted | Left out: a pipeline runs its steps itself. The Sub MCPs of its area only show the status `pipeline` |
    | **Again** | While the build stays the same, only CT runs: `delegate_work` with `repeat` and `continuous` |
    | **Look for the cause** | Automatically, in this order, see [Kernel Analysis](../linux-analysis.md#kernel-analysis) |
    | Report | How often each test failed, with the errors and warnings |

## Two Ways to Test

<br/>

| | A check in a step | A test with a **`CT_ID`** |
|---|---|---|
| **For** | One text or one number | Several functions together, such as UART and oscilloscope |
| **Written as** | `--expect`, `--min`, `--max` | Python, with [pytest](../pytest-framework.md) |
| Example | `step boot --expect "tick"` | `step uart lnxdev-pytest "$MCP_DIR/pytest/test_cases" --test-id CT-UART-001` |
| Results | [Pipeline Results](../tests/pipeline-results.md) | [CT Results](../tests/ct-results.md) |

## Mock and HIL

<br/>

| | `mock` | `hil` |
|---|---|---|
| **Tests** | The test itself, with imitated devices. After a CD onto the virtual ESP32: **your firmware** in QEMU | **The real board and instruments** |
| **Needs** | Nothing | The devices, and the approval of the user |
| **Order** | First | After `mock` has passed. `run_test` with `hil` does this by itself; a pipeline of a real board, such as `PL-ESP32-Full`, runs its tests with `hil` at once |

!!! warning "Passed with `mock` does not mean that the board works"
    With an imitated device, it only shows that the test is right. Every report tells `MOCK` and `HIL` apart.

### Find a Mistake of the Firmware Without a Board

`PL-Sim-ESP32-Full` builds the firmware, starts it on the virtual ESP32, and lets the UART tests talk to it.

```mermaid
flowchart LR
    ASK["REQUEST <br/> AI Agent, GitHub Issue, <br/> or command"] --> MAIN["MAIN MCP"] --> CI
    CI["CI-ESP32-002 <br/> build"] --> CD["CD-ESP32-002 <br/> start in QEMU"]
    CD --> CT["CT-UART-002, CT-UART-003 <br/> mode mock"]
    CT <-->|UART| FW["Your firmware <br/> on the virtual ESP32"]
    CT -->|failed| BUG["BUG_ID <br/> then PATCH_ID"]
    BUG -->|patched source| CI

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class ASK entry
    class MAIN focus
    class CI,CD,CT native
    class FW target
    class BUG result
```

!!! note "What the picture shows"
    The whole way from the build to the patch needs no board. The result says `board: virtual ESP32` when a test has talked to the firmware, and nothing when the board was only imitated.

| In mock mode, the UART is | When |
|---|---|
| **Your firmware on the virtual ESP32** | The pipeline has `device = "BD-Sim-ESP32"`, and the test is `CT-UART-002` or `CT-UART-003` |
| An imitation in Python | In all other cases, also with `run_test` |

!!! warning "What QEMU cannot show"
    Wi-Fi, JTAG, voltages, and exact times need the real board. The tick may differ by 50 ms on the virtual ESP32, and by 10 ms on a real one.

!!! success "Next"
    Write the steps with the [Pipeline Runner](../tools/pipeline-runner.md), or start a test from outside with the [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md).
