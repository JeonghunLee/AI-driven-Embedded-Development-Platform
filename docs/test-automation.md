# Test Automation

<br/>

!!! abstract "Test Automation"
    Tests a **board** by itself, each test by its [CT_ID](id-structure.md#all-ids) and as often as you want, and shows where to look when a test fails. It has two parts: the **Pytest Framework** runs the tests, and the **Test & Analysis Guide** helps to find the cause.
    [Pytest Framework](pytest-framework.md) · [CT Results](tests/ct-results.md) · [All IDs](id-structure.md)

```mermaid
flowchart LR
    subgraph START["WHO STARTS IT"]
        A["AI Agent <br/> run_test"]
        T["Terminal, comes last <br/> lnxdev-cli run"]
        I["GitHub issue <br/> ISSUE_ID"]
        P["Pipeline <br/> PIPELINE_ID"]
    end
    START --> CT["PYTEST FRAMEWORK <br/> CT_ID, mock or hil"]
    CT -->|tests| B["BOARD_ID <br/> the whole board"]
    CT -->|each run <br/> is kept| J[("RUN_ID <br/> results")]
    J -->|failed| G["ANALYSIS GUIDE <br/> kernel, firmware, <br/> time, network, hardware"]
    G -->|cause found| BUG["BUG_ID <br/> problem"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class A,T,I,P entry
    class CT,G focus
    class B target
    class J,BUG result
    style START fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
```

!!! info "What the picture shows"
    | In the picture | Meaning |
    |---|---|
    | **Who starts it** | Four ways, and all of them run the same tests |
    | **Pytest Framework** | Runs one `CT_ID` or a group, once or many times |
    | **RUN_ID** | The job that was started. It keeps the results: values, pictures, and logs |
    | **Analysis Guide** | Only after a failure: it names the first place to look |
    | **BUG_ID** | Is written after the analysis, when the cause is known. The change comes [after your approval](code-modification/approval-verification.md) |

## Which Tests Are Here

<br/>

| ID | Tests | Where |
|---|---|---|
| **CT_ID** | The **whole board**, with its firmware | Here |
| **DV_ID** | One **design** in the board (`HW_ID`): PCB, module, or the logic of an FPGA, as files | [Hardware Verification](hardware/overview.md) |

Both use pytest and the same commands.

| Mode | Hardware | Use it for |
|---|---|---|
| **`mock`** | None: the program imitates it | Checking the test itself, and the CI |
| **`hil`** | The real board and instruments, after your approval | The real result |

## Run the Tests

<br/>

| Page | Read it when you want to |
|---|---|
| **[Pytest Framework](pytest-framework.md)** | Run, repeat, or write a test |
| [Test Interfaces](test-framework/test-interfaces.md) | Talk to the board: UART, JTAG, USB, or network |
| [Test Equipment](test-framework/test-equipment.md) | Measure or control it with an instrument |
| [Test Tools](test-framework/test-tools.md) | Record why a test fails |
| [Profilers](test-framework/profilers.md) | Measure where the time goes |
| [Fixtures](test-framework/fixtures.md) | Combine two or more of these in one test |

An AI agent runs a test with `run_test`, and a [GitHub issue](tools/github-issue-driven-workflow.md) without an agent. The command is for a quick try, because it [comes last](tools/device-locks.md#commands-come-last):

```bash
lnxdev-cli list                    # all tests
lnxdev-cli run CT-UART-001         # once, without hardware
lnxdev-cli run CT-UART-001 -n 100  # 100 times, to find a rare failure
```

## Find the Cause

<br/>

Start with the row that fits what you see:

| You see | Start with |
|---|---|
| A board with **Linux** fails | [Linux Analysis](linux-analysis.md): first the kernel, then the program |
| **Firmware** crashes, hangs, or restarts | [Firmware Analysis](analysis/firmware-analysis.md) |
| It works, but is **too slow** | [Performance Analysis](analysis/performance-analysis.md) |
| Data gets **lost or late** on the network | [Network Analysis](analysis/network-analysis.md) |
| Software looks right, but the **signal or voltage** is wrong | [Hardware Analysis](analysis/hardware-analysis.md) |

!!! question "Why are the tests and the analysis two parts"
    A test only says **what** is wrong, and it does this without a person, day and night. **Why** it is wrong needs somebody who thinks: an AI agent, or you. So the machine repeats the tests, and the agent looks only at the failures.

!!! success "Next"
    Run your first test in the [Pytest Framework](pytest-framework.md), or build, flash, and test in one go with a [pipeline](pipeline/overview.md).
