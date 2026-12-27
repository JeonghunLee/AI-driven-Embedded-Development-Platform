# Continuous Testing (CT)

<br/>

!!! abstract "Continuous Testing (CT)"
    Tests the running board, once or many times, and looks for the cause after a failure. Its tests have a [`TEST_ID`](overview.md#all-ids).
    [Overview](overview.md) · [Pytest Framework](../pytest_framework.md) · [Linux Analysis](../linux-analysis.md)

```mermaid
flowchart LR
    BOARD["Board with <br/> the build of CD"] --> T["TEST <br/> steps and TEST_ID"]
    T -->|again| T
    T -->|failed| A["Look for the cause <br/> 1. dmesg <br/> 2. /proc, /sys <br/> 3. own checks"]
    T -->|passed| R["Report"]
    A --> R

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class BOARD entry
    class T focus
    class A build
    class R result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Again** | While the build stays the same, only CT runs: `lnxdev-pipeline run hello -n 100 -c` |
    | **Look for the cause** | Automatically, in this order, see [Kernel Analysis](../linux-analysis.md#kernel-analysis) |
    | Report | How often each test failed, with the errors and warnings |

## Two Ways to Test

<br/>

| | A check in a step | A test with a **`TEST_ID`** |
|---|---|---|
| **For** | One text or one number | Several functions together, such as UART and oscilloscope |
| **Written as** | `--expect`, `--min`, `--max` | Python, with [pytest](../pytest_framework.md) |
| Example | `step boot --expect "tick"` | `step uart lnxdev-pytest "$MCP_DIR/pytest/test_cases" --test-id CT-UART-001` |
| Results | [Pipeline Results](../tests/pipeline-results.md) | [Pytest Results](../tests/pytest-results.md) |

## Mock and HIL

<br/>

| | `mock` | `hil` |
|---|---|---|
| **Tests** | The test itself, with imitated devices. After a CD onto the virtual ESP32: **your firmware** in QEMU | **The real board and instruments** |
| **Needs** | Nothing | The devices, and the approval of the user |
| **Order** | First | Only after `mock` has passed |

!!! warning "Passed with `mock` does not mean that the board works"
    With an imitated device, it only shows that the test is right. Every report tells `MOCK` and `HIL` apart.

### Find a Mistake of the Firmware Without a Board

`Sim-ESP32-Full` builds the firmware, starts it on the virtual ESP32, and lets the UART tests talk to it.

```mermaid
flowchart LR
    CI["CI-ESP32-002 <br/> build"] --> CD["CD-ESP32-002 <br/> start in QEMU"]
    CD --> CT["CT-UART-002, CT-UART-003 <br/> mode mock"]
    CT <-->|UART| FW["Your firmware <br/> on the virtual ESP32"]
    CT -->|failed| BUG["BUG_ID <br/> then PATCH_ID"]
    BUG -->|patched source| CI

    classDef step fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef board fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    classDef bug fill:#ffebee,stroke:#c62828,color:#b71c1c
    class CI,CD,CT step
    class FW board
    class BUG bug
```

!!! note "What the picture shows"
    The whole way from the build to the patch needs no board. The result says `board: virtual ESP32` when a test has talked to the firmware, and nothing when the board was only imitated.

| In mock mode, the UART is | When |
|---|---|
| **Your firmware on the virtual ESP32** | The pipeline has `device = "Sim-ESP32"`, and the test is `CT-UART-002` or `CT-UART-003` |
| An imitation in Python | In all other cases, also with `lnxdev-board-test` |

!!! warning "What QEMU cannot show"
    Wi-Fi, JTAG, voltages, and exact times need the real board. The tick may differ by 50 ms on the virtual ESP32, and by 10 ms on a real one.

!!! success "Next"
    Write the steps with the [Pipeline Runner](../tools/pipeline.md), or start a test from outside with the [GitHub Issue-driven Workflow](../tools/repeat-tests.md).
