# Firmware Analysis

<br/>

!!! abstract "Firmware Analysis"
    Find the cause of a problem in the firmware of a board **without Linux**, such as an ESP32 or a Cortex-M.
    [Linux Analysis](../linux-analysis.md) · [Serial, GDB, and Crash Analysis](../development/serial-gdb-crash.md)

!!! danger "UART console: most firmware bugs are found here"
    **Always look at the console first.** Most firmware says there what is wrong.

    | On the console | What it tells | Look at |
    |---|---|---|
    | **A crash report** | The function and the line | [Crash Analysis](../development/serial-gdb-crash.md#crash-analysis) |
    | **The text is wrong, or patterns do not come back** | The UART itself: baud rate, buffer, or cable | [`CT-UART-002`](../test-framework/test-interfaces.md#usb-uart-of-the-target-board) |
    | **Text is missing or late** | A lost interrupt, a full buffer, or a task that hangs | [`CT-UART-003`](../test-framework/test-interfaces.md#usb-uart-of-the-target-board) |
    | **No start text after a reset** | The board does not start | [`CT-UART-004`](../test-framework/test-interfaces.md#usb-uart-of-the-target-board) |

    **A `CT-UART` test that fails comes first, before all other bugs.** Without a working console, nobody sees the others. It becomes a [`BG-UART-<NNN>`](../code-modification/bug-management.md), and its fix a [`PT-UART-<NNN>`](../code-modification/patch-management.md). A message that is found after another failed test belongs to the `BUG_ID` of that test.

```mermaid
flowchart LR
    F["A test <br/> fails"] --> U["1. UART <br/> last text"]
    U -->|a crash report| C["2. CRASH <br/> function, line"]
    U -->|silent| J["3. JTAG <br/> where does <br/> it stand?"]
    U -->|wrong values| G["4. GDB <br/> breakpoint"]
    U -->|wrong time <br/> or signal| M["5. FIXTURE <br/> log and instrument <br/> together"]
    C & J & G & M --> B["BUG_ID"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class F entry
    class U focus
    class C,J,G,M,B result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **UART first** | It needs no stop of the processor, and most firmware says what is wrong |
    | JTAG and GDB | They stop the processor, so the times of the firmware change. Use them after the UART |
    | **Fixture** | The log shows only what the firmware believes. An instrument shows what really happens at its pins, see [Measure With a Fixture](#measure-with-a-fixture) |

## From the Symptom to the Tool

<br/>

| Symptom | Look at | How | Test that shows it |
|---|---|---|---|
| **It prints a crash and starts again** | The function in the report | [Crash Analysis](../development/serial-gdb-crash.md#crash-analysis): the test on an ESP32, or `get_crash_dump` on a Cortex-M | `CT-ESP32-003` |
| **It hangs** | The function in which it stands | The watchdog, or [`run_gdb`](../development/serial-gdb-crash.md#gdb) with `bt` | `CT-ESP32-004` |
| **Text is missing or late** | The UART log with its times | `read_uart_log` | `CT-UART-003` |
| Nothing is printed at all | Cable, power, and the chip number | [When the UART Fails](../pipeline-plan.md#when-the-uart-fails) | `CT-JTAG-001` |
| It does not start after a flash | Is this build on the board? | The report of the [CD_ID](../pipeline/ci-cd-ct.md#is-the-right-build-on-the-board) | `CT-UART-004` |
| It becomes slower or runs out of memory | Free memory, and the time of each task | [Tests Inside the Firmware](../tools/esp32.md#tests-inside-the-firmware) | `CT-ESP32-001`, `CT-ESP32-005` |
| **The log is right, but the signal, the time, or the current is wrong** | The pins of the board, at the same time as the log | [A fixture](#measure-with-a-fixture) | `CT-UART-005`, `CT-BENCH-003` |
| One function needs too much time | Share of each function | [`profile_firmware`](../test-framework/profilers.md#profile_firmware) | `CT-JTAG-PROFILE-001` |

## Measure With a Fixture

<br/>

A [fixture](../test-framework/fixtures.md) connects **two views of the same moment**: what the firmware says, and what an instrument or a second tool sees.

```mermaid
flowchart LR
    FW["FIRMWARE <br/> on the board"] -->|"says: UART, JTAG"| IN["Inside <br/> log, function, memory"]
    FW -->|"does: pins, current, radio"| OUT["Outside <br/> Digilent, Saleae, <br/> power supply, sniffer"]
    IN & OUT --> FIX["FIXTURE <br/> both at the same time"]
    FIX --> SAME{"Do they <br/> agree?"}
    SAME -->|no| WHERE["Look between them: <br/> driver, clock, pin"]
    SAME -->|"yes, but wrong"| LOGIC["The logic of <br/> the firmware"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class FW target
    class IN,OUT mcp
    class FIX,SAME focus
    class WHERE,LOGIC result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **They do not agree** | The firmware has sent the right data, but another thing is on the wire: the driver, the clock, or the pin is wrong |
    | **They agree, and both are wrong** | The hardware does what it is told. Look for the mistake in the source, with GDB |

### Which Fixture for Which Question

Take the fixture that combines what your question needs:

| Question | Fixture | Combines | Test | Real board |
|---|---|---|---|---|
| **Which function runs while the UART is late?** | `FIXTURE-018` | UART + JTAG + firmware profiler | `CT-UART-004`, `CT-JTAG-PROFILE-001` | **Passed**, ESP32 |
| **Which function has crashed or hangs?** | `FIXTURE-020` | UART + backtrace | `CT-ESP32-003`, `CT-ESP32-004` | **Passed**, ESP32 |
| **Has the radio really sent what the log says?** | `FIXTURE-026` | UART + Wi-Fi sniffer | `CT-SNIFFER-001` to `004` | **Passed**, ESP32 |
| **Are the bits and the clock of the UART right?** | `FIXTURE-031` | UART + logic analyzer of a Digilent | `CT-UART-005` | Not yet: only `mock` |
| **Are the bits and the times of a longer recording right?** | `FIXTURE-001` | UART + Saleae | `CT-UART-001` | Not yet: only `mock` |
| **How long does the firmware need from power on to its first signal?** | `FIXTURE-005` | Power supply + Saleae + Digilent + SCPI | `CT-BENCH-003` | Ready, **not tried** |
| **How much current does it need?** | `FIXTURE-005` | The same | `CT-BENCH-001` | Ready, **not tried** |
| **Does the firmware answer an input in the right way?** | `FIXTURE-005` | The same, and the Digilent drives the pins | `CT-BENCH-006` | Ready, **not tried** |

The limits for `CT-BENCH-*` belong to the board, in [`target_boards.toml`](../tools/device-locks.md#register-devices). All fixtures are in the [list](../test-framework/fixtures.md#available-fixtures).

### Example: the UART Log Has Wrong Letters

First measure how often it happens, then follow the signal from the pin to the code:

| Step | What you do | What it tells |
|---|---|---|
| 1 | `run_test("CT-UART-002", fixture_mode="hil", board="BD-ESP32", repeat=20)` | How often the letters are wrong |
| 2 | Measure the time of one bit, as `CT-UART-005` does with its fixture | At 115200 baud, one bit is 8.68 us long. More than 3 % away is the clock of the firmware |
| 3 | Compare the bytes on the wire with the bytes in the log | Right on the wire, wrong in the log: the receiver or the cable. Wrong on the wire: the firmware |
| 4 | Set a breakpoint in the function that sends, with [GDB](../development/serial-gdb-crash.md#gdb) | Whether the data was wrong before it was sent |

!!! note "UART log: step 2 on a real board"
    `FIXTURE-031` works only with `mock` until now. On a real board, connect TX of the board to a pin of the instrument, and lock the instrument, and record it with [`capture_logic`](../tools/sub-mcp.md#equipment-mcp) of the Equipment MCP: its inputs never drive the board.

This is the test of step 2. It asks the fixture for both sides, and compares them:

```python
uart.write(b"UART-OK")                                             # inside: what is sent
capture = fixture_031.digilent.capture_logic(sample_rate=5e6)      # outside: what is on the wire
assert 1 / capture.shortest_pulse(0) == pytest.approx(uart.baudrate, rel=0.03)
assert capture.decode_uart(0, uart.baudrate) == b"UART-OK"
```

### In a Pipeline

Without a test of your own, a step can [measure](../tools/pipeline-runner.md#measure-in-a-step) right after the firmware was started. Name the instruments in `uses`:

```bash
step flash
step boot   --expect "ready"                                                  # inside
step rail   --measure digilent --channels 1 --min volts=3.2 --max volts=3.4   # outside
step clock  --measure digilent --channels D0 --min D0_hertz=990 --max D0_hertz=1010
```

For your own combination, write a fixture: [Structure of a Fixture](../test-framework/fixtures.md#structure-of-a-fixture).

!!! danger "Instrument connection: connect ground first"
    Connect ground first, and check the voltage of the pin. Do not stop the processor with JTAG while you measure a time: the signal would stop as well.

!!! warning "Failed test: try the same build first"
    Run the failed test again with the same `CD_ID` and commit. A failure that comes only sometimes needs many runs: `run_test("CT-UART-003", fixture_mode="hil", board="BD-ESP32", repeat=100)`.

!!! danger "Board changes: these steps need approval on a real board"
    A flash, a reset, a stop with GDB, and a test with `hil` need the approval of the user on a real board. The virtual boards do not.

!!! success "Next"
    Write down what you have found: [Bug Management](../code-modification/bug-management.md).
