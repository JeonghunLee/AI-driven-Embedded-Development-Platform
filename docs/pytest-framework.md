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

A board test is a single job of the [Target Board MCP](tools/sub-mcp.md#target-board-mcp). It builds and flashes nothing, so it can repeat a test often. An AI agent runs it with `run_test("CT-UART-001", repeat=100)` and reads the result with `get_test_result`; a [GitHub issue](tools/github-issue-driven-workflow.md) does it without an agent.

The command in a terminal does the same, but it [comes last](tools/device-locks.md#commands-come-last) and is not recommended:

```bash
lnxdev-cli list                          # all tests and your own groups
lnxdev-cli run CT-UART-001               # once, mock: these are the defaults
lnxdev-cli run CT-UART-001 -n 10         # 10 times
lnxdev-cli run "CT-FTDI-*"               # one group
lnxdev-cli run smoke                     # your own group in mcp/pytest/tests.toml
lnxdev-cli run CT-FTDI-001 -m hil -n 100 # real hardware: it asks first
lnxdev-cli run CT-UART-001 -n 10 -i 5    # with a pause of 5 seconds between two runs
```

### Test or Pipeline

<br/>

| | Board test | [Pipeline Runner](tools/pipeline-runner.md) |
|---|---|---|
| **What** | One test or a group | At least two steps in order, such as build, flash, and test |
| Repeat | `-n`, 1 by default | `-n`, 1 by default |
| Belongs to | Target Board MCP | Pipeline Runner |
| Status of the Sub MCP | `busy` | `pipeline` |

### Speed of the Repetition

Without `-i` and without a setting below, the next run starts as soon as the last one has ended. That can be too fast for the hardware, for example when an adapter is not ready again. So compare both speeds with the same number of runs:

| Result | Likely cause |
|---|---|
| Fails only **without a pause** | The board or the adapter needs time to recover between two runs |
| Fails **only with** a pause | Something changes while nothing runs, for example the board sleeps or restarts |
| Fails with both | It does not depend on the speed: look at the test, the firmware, and the wiring |

| Where | How | Longest pause |
|---|---|---|
| Terminal, also for a pipeline | `-i 5` | 3600 s |
| **Settings of a pipeline**, for everyone who starts it | `sec_run_interval = 5` in `PL-<name>.toml`, or for all in `pipeline_runner.toml` | 600 s |
| **Settings of the tests**, for everyone who starts one | `sec_run_interval = 5` in `mcp/pytest/tests.toml` | 600 s |
| AI agent, one test | `sec_run_interval` of `run_test` | 3600 s |
| AI agent, a pipeline | `sec_run_interval` of `delegate_work`; the board stays locked in the pause | 600 s |
| [GitHub issue](tools/issue-labels.md) | Label `interval:5`, from the form | 60 s |

**Run interval** is the time between two runs. A pipeline also has a [**pause in run**](tools/pipeline-runner.md#pause-in-run-and-run-interval), the time before one step. The run interval in the settings is the default. What you give at the start, also `0`, comes first.

The run interval is in the report of the job, so that results of different speeds are not mixed up. It is only **between** two runs, not between the steps inside a test.

!!! note "Rare failures need many runs"
    A failure in 1 of 60 runs needs about 180 runs at each speed before a difference means something.

!!! warning "The instrument is free in the pause"
    A test locks its instruments for each run. A job that waits for one gets it in the pause. The test then waits up to 10 minutes for its next turn and goes on. If an instrument is in use at the start, the command ends at once; `--wait 600` waits up to 600 seconds for it.

### Mock and HIL

With `hil`, `run_test` and `lnxdev-cli run <CT_ID>` first run the tests once in `mock`, so a test that is broken itself never reaches the hardware. A pipeline does not.

| Mode | Hardware | Approval |
|---|---|---|
| **`mock`** | None: the program imitates the instrument | Not needed |
| **`hil`** | The real instrument. The run locks it, so nobody else can use it meanwhile | Ask the user, then `--approved` |

## HIL: What Works With Real Hardware

<br/>

| Part | Implemented | Tried with real hardware |
|---|---|---|
| **FT2232H**, `CT-FTDI-*` | **Yes**: 11 of 18 tests use only the loopback inside the chip | **Passed** on 2026-12-26: these 11, with a board connected |
| **Digilent**, `CT-DIGILENT-*` | **Yes**: 7 of 30 tests use only inputs, and 9 drive pins without wires | Passed on a real Analog Discovery 2. Needs [Adept and WaveForms](tools/sub-mcp.md#download-the-digilent-packages) for Linux on the server, in WSL too; those of Windows are not enough |
| Bench, `CT-BENCH-*`, and Saleae, `CT-SALEAE-*` | **Yes** | Not yet: the instruments are missing |
| **USB-JTAG of the target board**, `CT-JTAG-001` | **Yes**: only the chip number | Works with an ESP32. **1 of 421 runs failed** on 2026-12-26: a read had no answer. That was with the old firmware, and before the test discarded an old byte of the adapter. Since then, **0 of 500 runs failed**. This does not prove the cause: a failure that rare stays away in 500 runs with a chance of about 30%. See [issue 9](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/9) |
| **USB-UART of the target board**, `CT-UART-002` to `004` | **Yes** | **Passed** on 2026-12-26 with an ESP32; `002` and `003` again on 2026-12-27, when `003` also [found a mistake in the firmware](pipeline/overview.md#example-a-bug-on-a-real-board). `002` and `003` also with an ESP32-S3 on 2026-12-28 |
| **Processor and RAM of the target board**, `CT-JTAG-002` to `004` | **Yes** | **Passed** on 2026-12-26 and 2026-12-27 with an ESP32 |
| **Profilers**, `CT-PROFILE-001` to `004`, and **test tools**, `CT-TOOL-001` to `006` | **Yes** | **Passed** on 2026-12-26 and 2026-12-27 with an ESP32 |
| Profilers of the server, `CT-PROFILE-007` to `011` | Not needed: they measure the server itself, with `mock` | cyclictest (`010`) was not tried anywhere |
| **Wi-Fi, memory, crash, watchdog, FreeRTOS, a pin, and SPI of an ESP32**, `CT-ESP32-001` to `008` | **Yes** | **Passed** on 2026-12-26 to 2026-12-28 with an ESP32, and on 2026-12-28 with an ESP32-S3 |
| Network of the target board, `CT-NETWORK-002` | **Yes** | Not yet: needs a board with Linux, and the permission of `tcpdump` |
| Wi-Fi sniffer, `CT-SNIFFER-*` | **Yes** | **Passed** on 2026-12-26 and 2026-12-27: all 5, with an ESP32 that sends and an ESP32-S3 that listens |
| USB of the target board, FPGA, and thermal camera | Not yet: only `mock` | The hardware is missing |
| Start from a [GitHub issue](tools/github-issue-driven-workflow.md) | **Yes**, with `hil = true` in `[issues]` | **Works**: a pipeline with the real ESP32 in [issue 104](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/104), and tests in [issue 9](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/9) and [issue 10](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/10) |

### USB-JTAG of the Target Board

`CT-JTAG-001` is the first test that talks to the chip of a real target board. It needs no firmware of its own and changes nothing in the flash.

| Part | Name | Job |
|---|---|---|
| Interface | `test_interfaces/jtag/hil/hil_chip_number.py` | Reads the chip number (IDCODE) through the FT2232H |
| Fixture | None: only USB-JTAG is used | The run locks the adapter, and with it the board |
| Test | `CT-JTAG-001` | The chip number is valid, and the same in each of 10 reads. If a read has no answer, the result tells which one |

| Rule | Reason |
|---|---|
| **Only the chip number is read** | The flash and the memory of the board belong to its owner |
| No reset, no halt, and the serial port stays closed | The firmware goes on, and its output is not recorded |
| Drives only TCK, TDI, and TMS | They are the three inputs of JTAG; every other pin stays an input |

!!! warning "Permission for JTAG"
    The channel must be for JTAG alone: `A = ["jtag"]` in `[equipment.ft2232.channels]` of `pytest.test_equipments.ftdi.toml`. It does not need `allow_outputs = true`, which would also allow the other tests to drive pins.

### USB-UART of the Target Board

These tests need the [test firmware](tools/esp32.md) of the pipeline `PL-ESP32` on the board (`PL-ESP32-S3` for an ESP32-S3), and `serial` in `devices.toml`.

| CT_ID | Checks | Result on 2026-12-26 |
|---|---|---|
| **`CT-UART-002`** | 1252 bytes with difficult patterns come back unchanged | 0 wrong |
| `CT-UART-003` | One tick each second, and none is missing | 1001.7 ms |
| `CT-UART-004` | After a restart through JTAG, the board prints `boot` | 320 ms at most |

!!! bug "Found by these tests"
    Opening a serial port and then switching DTR and RTS one after another **restarts an ESP32**. The tests leave both alone.

## All Tests

<br/>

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

## Identifiers

<br/>

```python
@pytest.mark.ct(
    test_id="CT-UART-001",
    category="timing",
    fixture_id="FIXTURE-001",
    fixture_mode="mock",
    description="Data and bit timing of a UART",
)
def test_uart_timing(fixture_001, ct_result): ...
```

| Field | Needed | Meaning |
|---|---|---|
| **`test_id`** | Yes | Unique. It selects the test, and is its name in the results |
| `category` | Yes | `communication`, `timing`, `functional`, or `debug` |
| `fixture_id` | If it combines two or more parts | The same number as in the names of the file and of the fixture |
| `interface`, `equipment`, `tool`, or `profiler` | If it has a single part | The name of this part, [instead of a fixture](test-framework/fixtures.md#a-test-without-a-fixture) |
| `fixture_mode` | Yes | The mode without `-m` |
| `description` | Yes | What it checks, shown in the results |
| `outputs` | If it drives pins or a supply | What it drives; a group leaves it out in `hil`, unless the settings allow it |
| `picture` | If it saves a picture | What it shows, how it looks when all is right, and where to look otherwise. It is in the result page and in the answer to an issue |
| `terms` | If its words need an explanation | Names from `mcp/pytest/terms.py`, for example `["Impedance", "FR4"]`; the result page explains them |
| `why` | If the reason is not obvious | Why this is tested, and what goes wrong without it |
| `measured` | If it has values | What each value means |
| `sources` | If it uses a design or data of others | Links to the original pages, as in `DV-SIM-010`. They are in the result page and in the answer to an issue |
| `wiring` | If it needs wires | Which ones; a group leaves it out in `hil` |

!!! success "Next"
    Run several steps in order, such as build, flash, and these tests, with a [pipeline](tools/pipeline-runner.md).
