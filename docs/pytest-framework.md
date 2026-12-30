# Pytest Framework

<br/>

!!! abstract "Pytest Framework"
    Tests of the **target board** and of its instruments. Each test has a [CT_ID](id-structure.md#all-ids), and runs without hardware (`mock`) or with it (`hil`).
    Details: [Test Interfaces](test-framework/test-interfaces.md) · [Test Equipment](test-framework/test-equipment.md) · [Test Tools](test-framework/test-tools.md) · [Profilers](test-framework/profilers.md) · [Fixtures](test-framework/fixtures.md) · [CT Results](tests/ct-results.md)

## Architecture

<br/>

```mermaid
flowchart LR
    ID["CT_ID <br/> CT-UART-001"] -.->|identifies| CASE["Test case <br/> what is checked"]
    CASE -->|two or more functions| FIX["FIXTURE <br/> combines them"]
    CASE -->|one function| ONE["Without a fixture <br/> only this function"]
    FIX --> IF["Test Interface <br/> USB-UART, USB-JTAG, <br/> Ethernet, USB, ..."]
    FIX --> EQ["Test Equipment <br/> FT2232H, Digilent, Saleae"]
    FIX --> TOOL["Test Tools, Profiler <br/> tcpdump, perf"]
    IF --> DUT["TARGET BOARD <br/> mock or real"]
    EQ -->|measures| DUT
    CASE --> RES["Result <br/> values, pictures"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class ID,CASE entry
    class FIX focus
    class ONE,IF,EQ,TOOL mcp
    class DUT target
    class RES result
```

| Layer | Folder in `mcp/pytest/` | Job |
|---|---|---|
| **CT_ID** | In the marker of each test | Only the identifier: it tells one test from another |
| Test case | `test_cases/` | One scenario with its checks |
| **[Fixture](test-framework/fixtures.md)** | `fixtures/` | Only for a test that combines two or more functions: connects them, and releases them |
| [Test Interfaces](test-framework/test-interfaces.md) | `test_interfaces/` | Talks to the target board |
| [Test Equipment](test-framework/test-equipment.md) | `test_equipments/` | Measures or controls the target board |
| [Test Tools](test-framework/test-tools.md) | `test_tools/` | Record why a test fails |
| [Profilers](test-framework/profilers.md) | `profilers/` | Measures where the time goes |
| Settings | `tests.toml` | Instruments of the `hil` tests, your own groups, time limit |

## Run a Test

<br/>

??? tip "VS Code Run and Debug: Test: CT_ID"
    | | |
    |---|---|
    | **Start** | VS Code Remote: ++ctrl+shift+d++, select **`Test: CT_ID`**, then ++f5++ |
    | **What it does** | Runs one test in the debugger, and stops at your breakpoints in its Python file |
    | **It asks for** | The `CT_ID` (`CT-UART-003`) |
    | **Then you see** | The line of the test, with its variables |
    | **Hardware** | None, `mock` |
    | Stop | ++shift+f5++ |

    The keys and the views: [VS Code Debugging](vs-code-debugging.md#debug-a-test).

??? tip "VS Code Task: CLI: Run CT"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `CLI: Run CT`** |
    | **What it does** | Runs one test, also with real hardware |
    | **It asks for** | The `CT_ID` (`CT-UART-001`), `mock` or `hil` (`mock`), the `BOARD_ID` (`NoBoard`), and the number of runs (`1`). With `hil`, also your `y` |
    | **Then you see** | `passed` or `failed`, and the folder with the logs |
    | In a terminal | `lnxdev-cli run <CT_ID> -m <mode> -b <BOARD_ID> -n <N>` |

Runs **one test or one group**, and builds and flashes nothing. Several steps in order, such as build, flash, and test, are a [pipeline](tools/pipeline-runner.md).

An AI agent uses `run_test("CT-UART-001", repeat=100)` and reads the result with `get_test_result`; a [GitHub issue](tools/github-issue-driven-workflow.md) does it without an agent.

The command in a terminal does the same, but it [comes last](tools/device-locks.md#commands-come-last) and is not recommended:

```bash
lnxdev-cli list                          # all tests and your own groups
lnxdev-cli run CT-UART-001               # once, mock: these are the defaults
lnxdev-cli run CT-UART-001 -n 10         # 10 times
lnxdev-cli run "CT-FTDI-*"               # one group
lnxdev-cli run smoke                     # your own group in mcp/pytest/tests.toml
lnxdev-cli run CT-FTDI-001 -m hil -b BD-ESP32 -n 100   # real hardware: name its board; it asks first
lnxdev-cli run CT-UART-001 -n 10 -i 5    # with a pause of 5 seconds between two runs
```

### Mock and HIL

With `hil`, `run_test` and `lnxdev-cli run <CT_ID>` first run the tests once in `mock`, so a test that is broken itself never reaches the hardware. A pipeline does not.

| Mode | Hardware | Approval |
|---|---|---|
| **`mock`** | None: the program imitates the instrument | Not needed |
| **`hil`** | The real instrument. The run locks it, so nobody else can use it meanwhile | Ask the user, then `--approved` |

!!! danger "Every CT protects the board: outputs are `off` until you allow them"
    | A test that ... | In `hil` |
    |---|---|
    | **only measures** | Runs at any time: every pin stays an input |
    | **sends a signal or a voltage** | Is left out, or stops before it drives anything, until you [allow the outputs](test-framework/test-equipment.md#allow-the-outputs) of its instrument |
    | **needs wires** | Runs only alone, never in a group: connect the wires first |

    To measure with such a test: check the wires, use the VS Code Task **`Equipment: Allow Outputs`**, run the test, and switch it off again.

### Speed of the Repetition

Without a pause, the next run starts at once. If a failure depends on this speed, compare both with the same number of runs, `-i 0` and `-i 5`.

??? question "Repetition speed: what does the difference tell?"
    | Result | Likely cause |
    |---|---|
    | Fails only **without a pause** | The board or the adapter needs time to recover between two runs |
    | Fails **only with** a pause | Something changes while nothing runs, for example the board sleeps or restarts |
    | Fails with both | It does not depend on the speed: look at the test, the firmware, and the wiring |

    A failure in 1 of 60 runs needs about 180 runs at each speed before a difference means something.

??? question "Repetition pause: where can the pause be set?"
    | Where | How | Longest pause |
    |---|---|---|
    | Terminal, also for a pipeline | `-i 5` | 3600 s |
    | **Settings of a pipeline**, for everyone who starts it | `sec_run_interval = 5` in `PL-<name>.toml`, or for all in `pipeline_runner.toml` | 600 s |
    | **Settings of the tests**, for everyone who starts one | `sec_run_interval = 5` in `mcp/pytest/tests.toml` | 600 s |
    | AI agent, one test | `sec_run_interval` of `run_test` | 3600 s |
    | AI agent, a pipeline | `sec_run_interval` of `delegate_work`; the board stays locked in the pause | 600 s |
    | [GitHub issue](tools/github-issue-driven-workflow.md#labels) | Label `interval:5`, from the form | 60 s |

    **Run interval** is the time between two runs. A pipeline also has a [**pause in run**](tools/pipeline-runner.md#pause-in-run-and-run-interval), the time before one step. The run interval in the settings is the default. What you give at the start, also `0`, comes first.

    The run interval is in the report of the job, so that results of different speeds are not mixed up. It is only **between** two runs, not between the steps inside a test.

??? question "Instrument pause: what happens to the instrument in the pause?"
    A test locks its instruments for each run. A job that waits for one gets it in the pause. The test then waits up to 10 minutes for its next turn and goes on. If an instrument is in use at the start, the command ends at once; `--wait 600` waits up to 600 seconds for it.

## All Tests

<br/>

Which of them have run with real hardware: [Implementation Status](development/implementation-status.md#tests-with-real-hardware).

| Group | What it checks | Tests |
|---|---|---|
| `CT-UART-*`, `CT-USB-001`, `CT-TOOL-*`, `CT-PROFILE-*`, ... | Interfaces of the target board and their combinations | [Test Interfaces](test-framework/test-interfaces.md#tests) |
| `CT-BENCH-*` | A real board with power supply, logic analyzer, and multimeter | [Bench](test-framework/test-equipment.md#bench) |
| `CT-FTDI-*` | Adapters with an FT2232H, FT4232H, or FT232H | [FTDI](test-framework/test-equipment.md#ftdi) |
| `CT-DIGILENT-*` | Analog Discovery 2 | [Digilent](test-framework/test-equipment.md#digilent) |
| `CT-SALEAE-*` | Saleae logic analyzer | [Saleae](test-framework/test-equipment.md#saleae) |
| `CT-SNIFFER-*` | Wi-Fi of the target board, heard by a second device | [Wi-Fi Sniffer](test-framework/test-equipment.md#wi-fi-sniffer) |
| `CT-FPGA-*` | Loading an FPGA | [FPGA](test-framework/test-equipment.md#fpga) |
| **`DV-*`** | **Designs** that are still files: circuit diagram, layout, circuit simulation, and the logic of an FPGA | [Hardware Verification](hardware/overview.md) |
| `CT-THERMAL-*` | Heat inspection of the PCB | [Thermal Camera](hardware/board-inspection.md#thermal-camera) |

!!! success "Next"
    Write a test of your own: [Add Your Own](test-framework/fixtures.md#add-your-own).
