# Continuous Testing (CT)

<br/>

!!! abstract "Continuous Testing (CT)"
    Tests the running board, once or many times, and looks for the cause after a failure. Its tests have a [`TEST_ID`](overview.md#four-ids).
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
| **Tests** | The test itself, with imitated devices | **The real board and instruments** |
| **Needs** | Nothing | The devices, and the approval of the user |
| **Order** | First | Only after `mock` has passed |

!!! warning "Passed with `mock` does not mean that the board works"
    It only shows that the test is right. Every report tells `MOCK` and `HIL` apart.

!!! success "Next"
    Write the steps with the [Pipeline Runner](../tools/pipeline.md), or start a test from outside with the [GitHub Issue-driven Workflow](../tools/repeat-tests.md).
