# Firmware Analysis

<br/>

!!! abstract "Firmware Analysis"
    Find the cause of a problem in the firmware of a board **without Linux**, such as an ESP32 or a Cortex-M.
    [Linux Analysis](../linux-analysis.md) · [Serial and GDB](../tools/serial-and-gdb.md) · [Crash Analysis](../tools/crash-analysis.md)

```mermaid
flowchart LR
    F["A test <br/> fails"] --> U["1. UART <br/> last text"]
    U -->|a crash report| C["2. CRASH <br/> function, line"]
    U -->|silent| J["3. JTAG <br/> where does <br/> it stand?"]
    U -->|wrong values| G["4. GDB <br/> breakpoint"]
    C & J & G --> B["BUG_ID"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class F entry
    class U focus
    class C,J,G,B result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **UART first** | It needs no stop of the processor, and most firmware says what is wrong |
    | JTAG and GDB | They stop the processor, so the times of the firmware change. Use them after the UART |

## From the Symptom to the Tool

<br/>

| Symptom | Look at | How | Test that shows it |
|---|---|---|---|
| **It prints a crash and starts again** | The function in the report | [`step --crash`](../tools/pipeline.md#steps), or `get_crash_dump` on a Cortex-M | `CT-ESP32-003` |
| **It hangs** | The function in which it stands | The watchdog, or [`run_gdb`](../tools/serial-and-gdb.md#gdb) with `bt` | `CT-ESP32-004` |
| **Text is missing or late** | The UART log with its times | `read_uart_log` | `CT-UART-003` |
| Nothing is printed at all | Cable, power, and the chip number | [When the UART Fails](../pipeline-plan.md#when-the-uart-fails) | `CT-JTAG-001` |
| It does not start after a flash | Is this build on the board? | The report of the [CD_ID](../pipeline/cd.md#is-the-right-build-on-the-board) | `CT-UART-004` |
| It becomes slower or runs out of memory | Free memory, and the time of each task | [Tests Inside the Firmware](../tools/esp32.md#tests-inside-the-firmware) | `CT-ESP32-001`, `CT-ESP32-005` |
| One function needs too much time | Share of each function | [`profile_firmware`](../test-framework/profiler.md#profile_firmware) | `CT-PROFILE-001` |

!!! warning "Try the same build first"
    Run the failed test again with the same `CD_ID` and commit. A failure that comes only sometimes needs many runs: `lnxdev-board-test run CT-UART-003 -m hil -n 100 --approved`.

!!! danger "These steps change the board"
    A flash, a reset, and a stop with GDB need the approval of the user on a real board. The virtual boards do not.

!!! success "Next"
    Write down what you have found: [BUG Management](../code-modification/bug.md).
