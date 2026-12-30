# Fixtures

<br/>

!!! abstract "Fixtures"
    A fixture is for a **custom test**: you choose the functions that your test needs, and combine **two or more** of them.
    It combines the interface to the target board, the instruments, and the mode into **one ready-to-use set**, with [test tools and a profiler](#test-tools-and-profiler-in-a-fixture) if needed.
    A test asks for one fixture and gets everything connected. It is disconnected afterwards, also after a failure.

??? question "Fixtures: when you need one"
    Count the **functions**, not the devices. A function belongs to one of these four, and one device can have several:

    | Where | Functions, for example |
    |---|---|
    | **[Test Interfaces](test-interfaces.md)** | USB-UART, USB-JTAG, network, bulk transfer of USB |
    | **[Test Equipment](test-equipment.md)** | Wave generator, oscilloscope, logic analyzer, and power supply of the Analog Discovery 2; SPI, I2C, and GPIO of the FT2232H |
    | **[Test Tools](test-tools.md)** | `tcpdump`, `strace`, `gdb`, `ngspice` |
    | **[Profilers](profilers.md)** | `perf`, `massif`, `iperf3` |

    The FT2232H also has several: USB-JTAG, USB-UART, SPI, I2C, MDIO, GPIO, and FIFO. Only its USB-UART is **one** function. USB-JTAG on channel A and the USB-UART on channel B are **two**, as in `FIXTURE-018`.

    **USB is not a function, but a way to many of them.** So name the function behind it:

    | Connected through USB | Function | Counts as |
    |---|---|---|
    | CP210x, CH340, or one channel of an FT2232H | USB-UART | **One** |
    | FT2232H with both channels | USB-JTAG, USB-UART | **Two** |
    | A board that is a USB device itself | Bulk transfer, serial port (CDC), keyboard (HID), or storage | One for each that the test uses |

    A fixture combines **two or more functions**, from the same place or from different ones:

    | The test needs | Example | Fixture |
    |---|---|---|
    | **An interface and an instrument** | USB-UART + logic analyzer | **Yes** |
    | **Several interfaces** | USB-UART + USB-JTAG, as in `FIXTURE-018` | **Yes** |
    | **Several functions of one instrument** | Analog Discovery 2: wave generator + oscilloscope <br/> FT2232H: SPI + USB-UART | **Yes** |
    | **Test tools or a profiler beside them** | Network + `tcpdump` + `perf` | **Yes** |
    | A single function | Only `iperf3`, or only the oscilloscope | **No**: the test names the part itself, see [A Test Without a Fixture](#a-test-without-a-fixture) |

!!! warning "CT_ID and fixture: do not confuse them"
    | Name | What it is |
    |---|---|
    | **CT_ID** | The **identifier of a test**: it only tells one test from another. Every test has one |
    | **Fixture** | What a test **uses**: two or more combined functions. A test can have one, or none |

    | CT_ID | The test uses | Fixture |
    |---|---|---|
    | `CT-DIGILENT-005` | Wave generator + oscilloscope | **`FIXTURE-027`** |
    | `CT-UART-005` | USB-UART + logic analyzer | **`FIXTURE-031`** |
    | `CT-PROFILE-IPERF3-001` | Only `iperf3` | **None** |

    Several tests can use the same fixture. The numbers have nothing to do with each other: the test `CT-DIGILENT-005` does not use `FIXTURE-005`.

```mermaid
flowchart LR
    IF["Test Interface <br/> talks to the board"] --> FIX
    EQ["Test Equipment <br/> measures the board"] --> FIX
    TOOL["Test Tools <br/> record what happens"] --> FIX
    PROF["Profiler <br/> measures the time"] --> FIX
    MODE["Mode <br/> mock or hil"] --> FIX
    FIX["FIXTURE <br/> one set"] --> TEST["Test case <br/> uses the set"]
    TEST --> RES["Result"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class IF,EQ,TOOL,PROF,MODE entry
    class FIX focus
    class TEST mcp
    class RES result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Fixture** | Prepares everything that a test needs, and cleans up after it |
    | Four kinds on the left | A fixture combines at least two functions of them |
    | Mode | The same test runs with an imitated or with a real device |

## Available Fixtures

<br/>

!!! note "Fixture numbers: some are missing"
    Some numbers are not used, for example `FIXTURE-003`: these fixtures were removed, or are not written yet. Nothing is missing on your server.

All of them work with `mock`. The list is made from the source, so it shows what really exists:

| Column | Value | Meaning |
|---|---|---|
| **hil** | **Yes** | The code for the real devices exists |
| | Not yet | Only `mock` exists. A real device cannot be used yet |
| | Not needed | Programs that only calculate, such as a simulation. There is no hardware to use |
| **Tried with real hardware** | **Passed**, with a date | At least one of its tests has passed with the real devices. See each result in [CT Results](../tests/ct-results.md) |
| | No | The code exists, but nobody has run it with the real devices. It can still have mistakes |

<!-- fixtures -->

| Fixture | Combines | hil | Tried with real hardware | Tests |
|---|---|---|---|---|
| `FIXTURE-001` | USB-UART + Saleae | Not yet | - | `CT-UART-001` |
| `FIXTURE-002` | USB (bulk transfer) + Digilent | Not yet | - | `CT-USB-001` |
| `FIXTURE-004` | USB-JTAG + FPGA | Not yet | - | `CT-FPGA-001` |
| `FIXTURE-005` | Power Supply + Saleae + Digilent + SCPI | **Yes** | No | `CT-BENCH-001` to `006` |
| `FIXTURE-006` | USB-UART + Wi-Fi Sniffer + Wireshark | **Yes** | **Passed**, 2026-12-27 | `CT-SNIFFER-005` |
| `FIXTURE-007` | USB-UART + USB (bulk transfer) + Saleae + Digilent | Not yet | - | `CT-BRIDGE-001` |
| `FIXTURE-008` | USB (bulk transfer) + Network + Digilent | Not yet | - | `CT-GATEWAY-001` |
| `FIXTURE-009` | USB-UART + FPGA + Saleae | Not yet | - | `CT-SOFTCORE-001` |
| `FIXTURE-010` | USB-UART + USB (bulk transfer) + Network + USB-JTAG + FPGA + Saleae + Digilent | Not yet | - | `CT-SYSTEM-001` |
| `FIXTURE-014` | Network + tcpdump + perf | **Yes** | No | `CT-NETWORK-002` |
| `FIXTURE-018` | USB-UART (FT2232H channel B) + USB-JTAG (FT2232H channel A) + Firmware | **Yes** | **Passed**, 2026-12-26 | `CT-JTAG-PROFILE-001`, `CT-UART-004` |
| `FIXTURE-019` | USB-UART (FT2232H channel B) + strace + vmstat + perf | **Yes** | **Passed**, 2026-12-26 | `CT-PROFILE-PERF-001`, `CT-TOOL-STRACE-001`, `CT-TOOL-VMSTAT-001` |
| `FIXTURE-020` | USB-UART (FT2232H channel B) + Backtrace | **Yes** | **Passed**, 2026-12-26 | `CT-ESP32-001` to `008` |
| `FIXTURE-021` | USB-UART (FT2232H channel B) + memcheck + helgrind + gdb + ltrace + massif + time | **Yes** | **Passed**, 2026-12-26 | `CT-PROFILE-MASSIF-001`, `CT-PROFILE-TIME-001`, `CT-TOOL-GDB-001`, `CT-TOOL-HELGRIND-001`, `CT-TOOL-LTRACE-001`, `CT-TOOL-MEMCHECK-001` |
| `FIXTURE-022` | cocotb + Icarus Verilog | Not needed | - | `DV-RTL-001` to `005` |
| `FIXTURE-024` | ngspice + Gerbv | Not needed | - | `DV-DRC-003`, `004`, `DV-SIM-001`, `002` |
| `FIXTURE-025` | KiCad + ngspice + Gerbv | Not needed | - | `DV-DRC-001`, `002`, `005`, `DV-ERC-001`, `DV-SIM-003`, `004` |
| `FIXTURE-026` | USB-UART + Wi-Fi Sniffer | **Yes** | **Passed**, 2026-12-26 | `CT-SNIFFER-001` to `004` |
| `FIXTURE-027` | Digilent Wave Generator + Digilent Oscilloscope | **Yes** | **Passed**, 2026-12-30 | `CT-DIGILENT-005`, `007` to `009`, `013` to `015` |
| `FIXTURE-028` | Digilent Pattern Generator + Digilent Logic Analyzer | **Yes** | **Passed**, 2026-12-27 | `CT-DIGILENT-004`, `012`, `021` to `026` |
| `FIXTURE-029` | Digilent Power Supply + Digilent Oscilloscope | **Yes** | No | `CT-DIGILENT-006`, `018` |
| `FIXTURE-030` | Digilent Power Supply + Digilent I2C | **Yes** | No | `CT-DIGILENT-017` |
| `FIXTURE-031` | USB-UART + Digilent Logic Analyzer | Not yet | - | `CT-UART-005` |
| `FIXTURE-032` | Digilent Power Supply + Digilent Pattern Generator + Digilent Logic Analyzer + Digilent Oscilloscope | **Yes** | No | `CT-DIGILENT-029` |
| `FIXTURE-033` | FT2232H SPI + FT2232H USB-UART | **Yes** | No | `CT-FTDI-017` |
| `FIXTURE-034` | FT2232H I2C + FT2232H GPIO | **Yes** | No | `CT-FTDI-018` |
| `FIXTURE-035` | FastHenry + FastCap + ngspice | Not needed | - | `DV-SIM-005`, `006` |
| `FIXTURE-036` | ngspice + GNU Radio | Not needed | - | `DV-SIM-007` |
| `FIXTURE-037` | ngspice + Xyce | Not needed | - | `DV-SIM-008` |
| `FIXTURE-038` | openEMS + FastHenry + FastCap | Not needed | - | `DV-SIM-009` |
| `FIXTURE-039` | KiCad + Cross Section + ngspice | Not needed | - | `DV-DRC-006` to `011`, `DV-ERC-002`, `DV-SIM-010`, `011` |
| `FIXTURE-040` | KiCad + ngspice | Not needed | - | `DV-DRC-012` to `014`, `DV-ERC-003`, `DV-SIM-012` |

<!-- /fixtures -->

## How It Works

<br/>

What a fixture does in a run, how it is written, and how large it can be.

### What Happens in a Run

A fixture does more than connect: most problems are found **before** the hardware is touched, and everything is released **after** a failure.

```mermaid
flowchart TB
    subgraph Before["1. Before the test"]
        direction LR
        LOCK["Lock <br/> instruments, hil only"] --> CHECK["Check <br/> numbers, IDs, mode"] --> CREATE["Create <br/> mock or hil parts"]
    end
    subgraph During["2. The test"]
        direction LR
        CONNECT["Connect <br/> one after another"] --> TEST["TEST CASE <br/> uses the set"] --> REC["Record <br/> values, pictures"]
    end
    subgraph After["3. Always, also after a failure"]
        direction LR
        REL["Disconnect <br/> in reverse order"] --> FREE["Unlock <br/> the instruments"]
    end
    Before --> During --> After

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class LOCK,CHECK,CREATE entry
    class CONNECT,REC mcp
    class TEST focus
    class REL,FREE result
    style Before fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style During fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style After fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
```

| What can go wrong | What happens |
|---|---|
| **A part fails to connect** | The parts that are already connected are released, and the test fails |
| **The test fails** | Everything is released in reverse order |
| The fixture has no `hil` mode | The run stops. It never uses `mock` instead without telling you |
| A test of a group needs wires, or drives pins that the settings do not allow | It is left out in `hil`, and the output says `NOT RUN` with the reason |
| Two tests have the same CT_ID, or the numbers do not match | No test starts, and the message names the test |
| Somebody else uses the instrument | The run does not start; `--wait <seconds>` waits for it |

#### Structure of a Fixture

Each file in `fixtures/` has three parts:

| Part | Example | Purpose |
|---|---|---|
| **`FIXTURE_META`** | `"interfaces": ["USB-UART"]`, `"modes": {"mock": {"enabled": True}, "hil": {"enabled": False}}` | What it combines, and which modes exist. It is read without starting the test |
| **Data class** | `Fixture001(uart, saleae, mode)` | What the test gets |
| **Fixture function** | `fixture_001(request)` | Creates, connects, hands over, and releases |

The function of `FIXTURE-001` gives the UART to the logic analyzer, so the analyzer measures the data that the test sends:

| Step | Code | Purpose |
|---|---|---|
| Select | `effective_fixture_mode(request)` | `mock` or `hil` |
| Create | `uart = MockUARTInterface()` | The interface |
| **Combine** | `MockSaleaeController(uart)` | The instrument measures this interface |
| Connect | `with connected(uart, saleae):` | In this order |
| Hand over | `yield Fixture001(...)` | The test runs here |
| Release | End of `with` | In reverse order, also after a failure |

??? example "UART Saleae fixture: `fixture_001_uart_saleae.py`"

    ```python
    --8<-- "mcp/pytest/fixtures/fixture_001_uart_saleae.py"
    ```

??? example "UART timing test: `test_fixture_001_uart_timing.py`"

    ```python
    --8<-- "mcp/pytest/test_cases/test_fixture_001_uart_timing.py"
    ```

#### The Largest Fixture

`FIXTURE-010` connects four interfaces and three instruments for one test, `CT-SYSTEM-001`:

```mermaid
flowchart LR
    TEST["Test case <br/> CT-SYSTEM-001"] --> FIX["FIXTURE-010"]
    subgraph IF["Test Interface"]
        UART["USB-UART"]
        USB["USB"]
        NET["Network"]
        JTAG["USB-JTAG"]
    end
    subgraph EQ["Test Equipment"]
        SAL["Saleae"]
        DIG["Digilent"]
        FPGA["FPGA"]
    end
    FIX --> UART & USB & NET & JTAG & FPGA
    UART -->|bit timing| SAL
    USB -->|bus voltage| DIG

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class TEST entry
    class FIX focus
    class UART,USB,NET,JTAG result
    class SAL,DIG,FPGA mcp
    style IF fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
    style EQ fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

The test itself stays short, because it only uses `fixture_010.uart`, `fixture_010.saleae`, and so on.

??? example "Full system fixture: `fixture_010_full_system.py`"

    ```python
    --8<-- "mcp/pytest/fixtures/fixture_010_full_system.py"
    ```

## Test Tools and Profiler in a Fixture

<br/>

[Test Tools](test-tools.md) and the [Profilers](profilers.md) are parts of a fixture like an instrument: they start **before** the test and stop **after** it. So one test gives the result **and** what is needed to explain it.

```mermaid
flowchart LR
    subgraph SET["FIXTURE: one set"]
        direction LR
        START["1. Start <br/> tcpdump, perf"] --> CON["2. Connect <br/> network"]
        CON --> TEST["3. TEST CASE"]
        TEST --> DIS["4. Disconnect <br/> network"]
        DIS --> STOP["5. Stop <br/> perf, tcpdump"]
    end
    STOP --> OUT["Result, packets, <br/> and hot functions"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class START,STOP mcp
    class CON,DIS entry
    class TEST focus
    class OUT result
    style SET fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

The fixture names them, and connects them **first**, so that they also record the start of the others:

```python
FIXTURE_META = {
    "fixture_id": "FIXTURE-014",
    "interfaces": ["Network"],
    "equipments": [],
    "tools": ["tcpdump"],
    "profilers": ["perf"],
    ...
}

with connected(tcpdump, perf, network):
    yield Fixture014(network=network, tcpdump=tcpdump, perf=perf, mode=mode)
```

| Kind | Tools | How the fixture uses them |
|---|---|---|
| **Record beside the test** | `tcpdump`, `usbmon`, `ftrace`, `vmstat` | Start and stop around the test |
| **Watch a running program** | `perf`, `strace`, `gdb` | Attach to the program under test |
| Start the program themselves | `memcheck`, `helgrind`, `massif`, `ltrace`, `time` | The test starts its program through them: `fixture.memcheck.run([...])` |

| In a fixture | In a pipeline step with `--with` |
|---|---|
| **The test itself can check it**, for example "exactly 10 packets" | Only the report shows it |
| Belongs to one CT_ID, and also works when it is repeated or started from an issue | Belongs to one step |
| Written once in the fixture | One word before any command |

#### Ready Today

<br/>

!!! tip "`FIXTURE-019`: each test starts only one tool"
    Tools also measure each other. So in `FIXTURE-019`, each test starts only the one that it needs.

| Part | In | Shows |
|---|---|---|
| **Firmware profiler** | `FIXTURE-018` | In which functions the **target board** spends its time, through JTAG |
| `strace` | `FIXTURE-019` | What the test asks the kernel for, such as each `write` to the UART |
| `vmstat` | `FIXTURE-019` | How busy the server is meanwhile |
| **Backtrace** | `FIXTURE-020` | The functions that led to a crash of an ESP32 |
| `perf` | `FIXTURE-014`, `FIXTURE-019` | Which functions of the test need the CPU |
| `tcpdump` | `FIXTURE-014` | The packets between the server and the board |
| **Wireshark** | `FIXTURE-006` | Whether another program finds the same in the recorded Wi-Fi of the board |
| **`memcheck`, `helgrind`, `gdb`, `ltrace`** | `FIXTURE-021` | Mistakes of a C program that talks to the board: a leak, a race, and a crash are made on purpose and found |
| **`massif`, `time`** | `FIXTURE-021` | Memory and time of the same program |
| **`cocotb`, Icarus Verilog** | `FIXTURE-022` | Every signal inside the logic of an FPGA, without a board |
| **`ngspice`, `gerbv`** | `FIXTURE-024` | The circuit and the factory files of a board that does not exist yet |
| **KiCad** | `FIXTURE-025` | The same from the circuit diagram to the files for the factory |
| **FastHenry, FastCap, openEMS** | `FIXTURE-035`, `FIXTURE-038` | What the tracks themselves do: impedance and overshoot |
| **GNU Radio, Xyce** | `FIXTURE-036`, `FIXTURE-037` | Frequencies of a signal, and very large circuits |
| `usbmon`, `ftrace` | - | Not in a fixture: they need an administrator, and WSL has no `usbmon`. Use them in a [step](../tools/pipeline-runner.md#steps) |

In `mock` mode, a tool returns prepared data, so the test also runs without the tool and its permissions. The profilers of the server are the exception: `iperf3`, `systemd-analyze`, `cyclictest`, and `fio` really run, because they need no board.

!!! warning "Timing tools: they slow a program down"
    `strace`, `memcheck`, and similar tools slow a program down. Do not combine them with an instrument that measures its timing.

## Add Your Own

<br/>

### Fields of a Test

Every test begins with this marker:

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
| `interface`, `equipment`, `tool`, or `profiler` | If it has a single part | The name of this part, [instead of a fixture](#a-test-without-a-fixture) |
| `fixture_mode` | Yes | The mode without `-m` |
| `description` | Yes | What it checks, shown in the results |
| `outputs` | If it drives pins or a supply | What it drives; a group leaves it out in `hil`, unless the settings allow it |
| `picture` | If it saves a picture | What it shows, how it looks when all is right, and where to look otherwise. It is in the result page and in the answer to an issue |
| `terms` | If its words need an explanation | Names from `mcp/pytest/terms.py`, for example `["Impedance", "FR4"]`; the result page explains them |
| `why` | If the reason is not obvious | Why this is tested, and what goes wrong without it |
| `measured` | If it has values | What each value means |
| `sources` | If it uses a design or data of others | Links to the original pages, as in `DV-SIM-010`. They are in the result page and in the answer to an issue |
| `wiring` | If it needs wires | Which ones; a group leaves it out in `hil` |
| `needs` | If it needs `limits` of the board | Their names, such as `"DIO*"`; a group leaves it out in `hil` if the board has none of them |

### A Test Without a Fixture

With a single function there is nothing to combine. Name the part in the marker instead of `fixture_id`, and call the file `test_<name>.py`:

```python
@pytest.mark.ct(
    test_id="CT-PROFILE-IPERF3-001",
    category="timing",
    profiler="iperf3",
    fixture_mode="mock",
    description="Measure with iperf3 how fast TCP is inside the server",
)
def test_tcp(iperf, ct_result): ...
```

| Field | For |
|---|---|
| `interface` | One [Test Interface](test-interfaces.md) |
| `equipment` | One [instrument](test-equipment.md) |
| `tool` | One [Test Tool](test-tools.md) |
| `profiler` | One [Profiler](profilers.md) |

The name of the argument gives you the part, already connected. These are ready in `mcp/pytest/single_parts.py`:

| Marker | Argument | hil |
|---|---|---|
| `interface="USB-UART"` | `uart` | **Yes** |
| `interface="USB-JTAG"` | `processor` | **Yes** |
| `interface="USB-JTAG chain"` | `chip` | **Yes** |
| `equipment="Digilent"` | `digilent` | **Yes** |
| `equipment="FT2232H"` | `ftdi` | **Yes** |
| `equipment="Saleae"` | `saleae` | **Yes** |
| `equipment="Thermal Camera"` | `camera` | Not yet |
| `interface="SPI"`, `"I2C"`, `"MDIO"`, `"GPIO"`, or `"FIFO"` | `spi`, `i2c`, `mdio`, `gpio`, `fifo` | **Yes**, with an FTDI channel for it |
| `interface="Network"` | `network` | Not yet |
| `profiler="iperf3"` | `iperf` | Not yet |
| `profiler="systemd-analyze"`, `"cyclictest"`, or `"fio"` | - | Not yet |

Everything else is the same: CT_ID, `mock` and `hil`, results, repeating, and issues.

### A Test With a Fixture

`FIXTURE_META` names what is combined. With `functions`, each name can tell which of its functions are used; without it, it counts as one. A fixture with fewer than two is refused, and no test starts:

```python
"interfaces": [],
"equipments": ["Digilent"],
"functions": {"Digilent": ["Wave Generator", "Oscilloscope"]},
```

!!! warning "Fixture number: the same number is needed everywhere"
    The file, `FIXTURE_META`, the fixture, and the test need the same number. Otherwise no test starts, and the message names the file.

1. Create `fixtures/fixture_<number>_<name>.py` with `FIXTURE_META` and the fixture `fixture_<number>`.
2. Create `test_cases/test_fixture_<number>_<name>.py` with the marker `ct` and a new CT_ID.
3. Run it without hardware: `run_test("CT-NAME-001")`.
4. For `hil`, say in `tests.toml` what it needs, in `[needs_channels]` or `[needs_equipments]`, and for a second board, such as a Wi-Fi sniffer, in `[needs_second_board]`. Then it runs only on a board that has this, and locks it. Never name a board there: it is [chosen at the start](../tools/mcp-id-channel-management.md#board_id-of-a-test-and-a-pipeline).
5. In this repository, run `python scripts/list_tests.py`. It updates these pages and the forms for GitHub issues.

!!! success "Next"
    A test has failed? Continue with [Firmware Analysis](../analysis/firmware-analysis.md) or [Linux Analysis](../linux-analysis.md).
