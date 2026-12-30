# Hardware Verification

<br/>

!!! abstract "Hardware Verification"
    First **Design Verification**: the circuit diagram, the layout, and the logic of an FPGA, while all of it is still a file. Then **Board Verification**: the finished board. Each version of a design has an ID, the **`HW_ID`**, and each check has a name with **`DV`** (Design Verification).
    [All IDs](../id-structure.md) · [Hardware Results](../tests/hardware-results.md)

```mermaid
flowchart LR
    D["HW_ID <br/> version of <br/> a design"] --> DV
    subgraph DV["DESIGN: files"]
        direction TB
        ERC["Schematic"] ~~~ DRC["PCB Layout"] ~~~ SIM["Simulation"] ~~~ RTL["RTL"]
    end
    DV -->|passed| BV
    subgraph BV["BOARD: hil"]
        direction TB
        INS["Inspection"] ~~~ ELE["Electrical"] ~~~ SIG["Signals"]
    end
    BV --> R["Hardware <br/> Results"]
    R -->|better| N["HW_ID <br/> next number"]

    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class ERC,DRC,SIM,RTL,INS,ELE,SIG mcp
    class ERC,DRC,SIM,RTL,INS,ELE,SIG same
    class D,N focus
    class R result
    style DV fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style BV fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

!!! info "Hardware verification: what the picture shows"
    | In the picture | Meaning |
    |---|---|
    | **HW_ID** | One version of a design, such as `HW-PCB-AM62A7-001`. All checks belong to it |
    | **Design Verification** | Needs only files and programs, and no board |
    | **Board Verification** | Tests of the real board, which contains this version: its heat, its power and interfaces, and its signals |
    | **The next number** | A mistake is corrected in a new version. The results of both stay, so you see what has become better |

## BOARD_ID, HW_ID, and DV_ID

<br/>

A **board** contains one or several **designs**, and each design has its own **checks**:

```mermaid
flowchart LR
    B["BOARD_ID <br/> the whole board"] --> H1["HW_ID <br/> PCB of the board"]
    B --> H2["HW_ID <br/> module, <br/> such as a filter"]
    B --> H3["HW_ID <br/> logic of an FPGA"]
    H1 --> D1["DV_ID <br/> DV-ERC, DV-DRC, DV-SIM"]
    H2 --> D2["DV_ID <br/> DV-ERC, DV-DRC, DV-SIM"]
    H3 --> D3["DV_ID <br/> DV-RTL"]
    CT["CT_ID <br/> test with firmware"] --> B

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class B entry
    class H1,H2,H3 focus
    class D1,D2,D3,CT mcp
```

!!! info "Hardware IDs: what each one stands for"
    | ID | Stands for | Example |
    |---|---|---|
    | **BOARD_ID** | The **whole board**, real or virtual | `BD-ESP32` |
    | **HW_ID** | **One design** in it, with its version | `HW-PCB-FILTER-001`: run it, and all its checks run |
    | **DV_ID** | One **check of an `HW_ID`**, on files | `DV-DRC-001` |
    | **CT_ID** | One **test of the whole board** | `CT-UART-001` |

| Rule | Why |
|---|---|
| The PCB of the board is an `HW_ID` too | Its size, holes, and tracks are checked like any other design |
| **Every `HW_ID` belongs to a `BOARD_ID`**, also before the board is built | You choose the name first, such as `BD-AM62A7_Custom`, so all results of the board are found below one name |
| An own board that is made from an EVM has another `BOARD_ID` than the EVM | They are two boards: `BD-AM62A7` is the one of TI |
| An evaluation board (**EVM**) has a `BOARD_ID`, also if you do not have it | It is a real board of another company, such as `BD-AM62A7` |
| Without the real board, the results say *only its design* | Its files were checked, and no board was used |
| A board has only **one version** of each design | After a change, write the new number |
| A failed `CT_ID` with `hil` counts for **every** `HW_ID` of the board | The test sees the whole board, and cannot tell which part is wrong. The analysis finds it |

You name the designs of a board with [`hw_ids`](#connect-it-with-a-real-board).

## Kinds of Verification

<br/>

<!-- --8<-- [start:two-hardware-tests] -->
**`HW_ID` and `DV_ID` are all simulation: they run on the computer, without real hardware. The real board is tested with a `CT_ID` (`hil`).**

| | **`HW_ID`, `DV_ID`**: simulation | **`CT_ID`**: real board |
|---|---|---|
| **Question** | Is the **design** right? | Does the **finished board** work? |
| **When** | Before the board is built | After it is built |
| **Mock** | **Always** | Yes: the board or the instrument is imitated |
| **HIL**, real hardware | **Never** | **Yes** |
| **How** | Programs calculate from the design files: rules (`DV-ERC-`, `DV-DRC-`), the circuit (`DV-SIM-`), and the logic (`DV-RTL-`) | Firmware, UART, JTAG, and instruments, such as `CT-UART-*`, `CT-BENCH-*`, `CT-THERMAL-*` |
| **You start** | The `HW_ID`: all its `DV_ID`s run | The `CT_ID`, alone or in a pipeline |
| **Belongs to** | One version of a design, `HW_ID` | The whole board, `BOARD_ID` |
| **Results in** | `result/<BOARD_ID>/hw/<HW_ID>/` | `result/<BOARD_ID>/` |

**An `HW_ID` that has passed is not a tested board**: only its simulation is good. `hw_ids` in `target_boards.toml` connects both: the result of a `CT_ID` then names the version of each design in the board.

**These programs simulate the hardware:**

| Program | Simulates | For | State |
|---|---|---|---|
| **1. QEMU** | A whole board that runs your firmware | A virtual `BOARD_ID` (MOCK) and its `CT_ID`s | Works |
| **2. Renode** | A whole board with its sensors and buses, or several boards | A virtual `BOARD_ID` (MOCK) and its `CT_ID`s | **Planned** |
| **3. Verilator** | The logic of a large FPGA design, in Verilog | `HW-RTL-`, `DV-RTL-` | **Planned**; Icarus Verilog works |
| **4. SystemC** | A chip that does not exist yet, as a model in C++ | Not decided yet | **Planned** |
| ngspice and others | The circuit of a PCB | `HW-PCB-`, `DV-SIM-` | Works |
<!-- --8<-- [end:two-hardware-tests] -->

What works today, and what is still to do: [Simulation Programs](#simulation-programs).

**Design Verification** is simulation, and needs only files:

| Verification | Checks | Tests | Tools |
|---|---|---|---|
| **[Schematic](schematic-erc.md)** | Electrical Rule Check (**ERC**) of the circuit diagram | `DV-ERC-*` | KiCad |
| **[PCB Layout](pcb-layout-drc.md)** | Design Rule Check (**DRC**) of the layout, and the files for the factory | `DV-DRC-*` | KiCad, Gerbv |
| **[Circuit Simulation](circuit-simulation.md)** | Voltages, currents, and fast signals | `DV-SIM-*` | ngspice, Xyce, FastHenry, FastCap, openEMS, GNU Radio |
| **[RTL Verification](rtl-verification.md)** | The logic of an FPGA | `DV-RTL-*` | Icarus Verilog, cocotb |

??? question "Verification tools: why they matter"
    A mistake in software is corrected in minutes. A mistake in a PCB needs a new board, which takes weeks. These tools find it while it is still a file.

**Board Verification** needs the finished board (**HIL**, Hardware-in-the-Loop):

| Verification | Checks | Tests | Tools |
|---|---|---|---|
| **[Board Inspection](board-inspection.md)** | Heat of the board, and the name of the hot part | `CT-THERMAL-*` | Thermal camera |
| **[Electrical Verification](electrical-verification.md)** | Voltage and current, and whether each chip answers | `CT-BENCH-*`, `CT-JTAG-*`, `CT-UART-*`, and others | [Test Equipment](../test-framework/test-equipment.md), [Test Interfaces](../test-framework/test-interfaces.md) |
| **[Signal & Waveform Analysis](signal-waveform-analysis.md)** | Level, clock, and time of a signal | `CT-BENCH-002` to `004`, `CT-UART-005` | Oscilloscope, logic analyzer, GTKWave |

## Simulation Programs

<br/>

QEMU and ngspice work. **Renode, Verilator, and SystemC are planned: they are not implemented yet.**

| Program | State | What is still to do |
|---|---|---|
| **1. QEMU** | **Works** | - |
| **2. Renode** | **Planned** | Everything: a virtual board with sensors and buses, as a `BOARD_ID` with its `CT_ID`s |
| **3. Verilator** | **Planned** | Tests that use it. It is only installed in the image for the host tools; today Icarus Verilog checks the logic |
| **4. SystemC** | **Planned** | Everything, and first the decision which ID a model gets |
| ngspice and others | **Works** | - |

What each one simulates is in the table above, and more about 1 to 4 in [Virtual Hardware](../tools/virtual-board.md#virtual-hardware).

## HW_ID: Versions of a Design

<br/>

An `HW_ID` is one design: the PCB of a board, a module such as a filter, or the logic of an FPGA. Its name begins with the kind, `HW-PCB-` or `HW-RTL-`, so that nobody takes it for a board. Its number is the **version**: `HW-PCB-AM62A7-CUSTOM-001`, then `-002` after an improvement. `CUSTOM` is a design of our own, made from the board of another company. These come with the server, in `mcp/pipeline_runner/hw_ids.toml`:

<!-- hw-ids -->

| HW_ID | BOARD_ID | What it is | Based on | Changes | Tests |
|---|---|---|---|---|---|
| `HW-PCB-AM62A7-001` | `BD-AM62A7` | EVM SK-AM62A-LP of TI for the AM62A7, as TI publishes it: the start of an own design | - | - | `DV-DRC-006`, `008`, `DV-ERC-002`, `DV-SIM-010`, `011` |
| `HW-PCB-AM62A7-CUSTOM-001` | `BD-AM62A7_Custom` | Custom board of our own, made from the EVM of TI for the AM62A7 | `HW-PCB-AM62A7-001` | Without HDMI: 47 parts less | `DV-DRC-007`, `009` to `011` |
| `HW-PCB-ESP32S3-001` | `BD-ESP32_S3` | EVM ESP32-S3-DevKitC-1 v1.1 of Espressif, as Espressif publishes it: the start of an own design | - | - | `DV-DRC-012` |
| `HW-PCB-ESP32S3-CUSTOM-001` | `BD-ESP32_S3_Custom` | Custom board of our own with an ESP32-S3, made from the EVM of Espressif | `HW-PCB-ESP32S3-001` | Only the USB port of the chip: without the USB-UART chip and its port 21 parts less, and the capacitor C15 at the 5 V is mounted | `DV-DRC-013`, `014`, `DV-ERC-003`, `DV-SIM-012` |
| `HW-PCB-FILTER-001` | `BD-Filter` | Low-pass filter, the small example in mcp/pytest/test_tools/pcb/filter | - | - | `DV-DRC-001` to `005`, `DV-ERC-001`, `DV-SIM-001`, `003`, `004` |
| `HW-RTL-FIFO-001` | `BD-FPGA` | FIFO between an FT2232H and an FPGA, in mcp/pytest/test_tools/fpga/fifo_link.v | - | - | `DV-RTL-002` to `005` |
| `HW-RTL-PWM-001` | `BD-FPGA` | PWM in an FPGA, the small example in mcp/pytest/test_tools/fpga/pwm.v | - | - | `DV-RTL-001` |

<!-- /hw-ids -->

`HW-RTL-FIFO-001` is the logic of an [FTDI Extension](../test-framework/test-interfaces.md#ftdi-extension-fifo-cpld-and-fpga): a CPLD or an FPGA that uses the FTDI chip through its FIFO.

Add your own design, or the next version:

```toml
[HW-PCB-AM62A7-CUSTOM-002]
description = "Custom board of our own, made from the EVM of TI for the AM62A7"
board = "BD-AM62A7_Custom"
based_on = "HW-PCB-AM62A7-CUSTOM-001"
changes = "Also without audio"
tests = ["DV-DRC-010"]
```

<!-- --8<-- [start:hw-id-settings] -->
| Setting | Default | Meaning |
|---|---|---|
| **`description`** | Empty | What it is |
| **`board`** | None: the results say *Not in a board yet* | The `BOARD_ID` of the board that it belongs to, also before the board is built. The next version keeps it |
| `based_on` | None: the first version | The version that it was made from |
| `changes` | None | What is different from it |
| **`tests`** | None | The `DV-*` tests that verify this design |
<!-- --8<-- [end:hw-id-settings] -->

| Rule | Why |
|---|---|
| **Never change an old version**, add the next number | You can go back, and see which change has made a result better or worse |
| If several versions name the same test, the newest one gets the result | The test itself decides which files it reads, so change it together with the version |
| A job that checks **different designs**, such as `DV-*`, is in `hw/several-hw/`, below the board if all of them belong to the same one, else below `NoBoard` | No design gets the results of another one. [Hardware Results](../tests/hardware-results.md) still shows one row for each `HW_ID` |
| A test that belongs to no design is in `result/NoBoard/hw/no-hw/` | It checks a tool, such as the calculation of a track |

### Connect It With a Real Board

A finished board names **all designs in it** in `target_boards.toml`. Then its tests with real hardware appear beside the checks of each design:

```toml
[target.BD-A]
hw_ids = ["HW-PCB-AM62A7-CUSTOM-001", "HW-PCB-FILTER-001"]
```

The rules are in [BOARD_ID, HW_ID, and DV_ID](#board_id-hw_id-and-dv_id).

## Run It

<br/>

!!! note "Hardware checks: run them only when named"
    A [GitHub issue](../tools/github-issue-driven-workflow.md#five-forms) starts all checks of one `HW_ID`, with the form **HW Request**, or `PL-Filter-DV-MULTI-Design-001`, `PL-AM62A7_Custom-DV-MULTI-Design-001`, `PL-ESP32_S3_Custom-DV-MULTI-Design-001`, and `PL-FPGA-DV-RTL-Logic-001` with the form **PL Request**.

| The AI agent calls | What it checks |
|---|---|
| **`run_test("DV-*")`** | All checks of all designs |
| `run_test("DV-ERC-*")` | Only one kind |
| **`run_pipeline("PL-AM62A7_Custom-DV-MULTI-Design-001")`** | Circuit diagram, layout, simulation, tracks, and files for the factory, with the design of a real board: the one of TI for the AM62A7 |
| `run_pipeline("PL-ESP32_S3_Custom-DV-MULTI-Design-001")` | The same with a small board, that of Espressif for the ESP32-S3 |
| `run_pipeline("PL-Filter-DV-MULTI-Design-001")` | The same with a small filter |
| `run_pipeline("PL-FPGA-DV-RTL-Logic-001")` | The logic of an FPGA, from the inside to the outside |

| Where | What |
|---|---|
| `result/<BOARD_ID>/hw/<HW_ID>/<RUN_ID>/` | Report, pictures, and logs of each job |
| [Hardware Results](../tests/hardware-results.md) | The published results of each version |

### Former Names

Until version 0.19, the `HW_ID`s had no kind in their name. The site shows older results with the names of today:

| Before | Now |
|---|---|
| `HW-AM62A7-001` | `HW-PCB-AM62A7-001` |
| `HW-AM62A7-002` | `HW-PCB-AM62A7-CUSTOM-001`, because it is another board and not a version of the first one |
| `HW-ESP32S3-001`, `HW-ESP32S3-002` | `HW-PCB-ESP32S3-001`, `HW-PCB-ESP32S3-CUSTOM-001` |
| `HW-FILTER-001` | `HW-PCB-FILTER-001` |
| `HW-PWM-001`, `HW-FIFO-001` | `HW-RTL-PWM-001`, `HW-RTL-FIFO-001` |

Until version 0.13, the checks of designs were tests with `CT`. Older results keep these names:

| Before | Now |
|---|---|
| `CT-PCB-005` | `DV-ERC-001` |
| `CT-PCB-006`, `010`, `003`, `004`, `007`, `017`, `018`, `019` | `DV-DRC-001` to `008`, in this order |
| `CT-PCB-001`, `002`, `008`, `009`, `011` to `016` | `DV-SIM-001` to `010`, in this order |
| `CT-FPGA-002` to `006` | `DV-RTL-001` to `005`, in this order |

## Tools

<br/>

| State | Tool | Question | Ubuntu 24.04 |
|---|---|---|---|
| **Works** | [KiCad](schematic-erc.md#kicad) | Does the design keep the rules? | That of Ubuntu is version 7, and the tests need **8 or later**: use the repository of KiCad |
| **Works** | [ngspice](circuit-simulation.md#ngspice) | Does the analog circuit do what it should? | Package `ngspice` |
| **Works** | [Gerbv](pcb-layout-drc.md#gerbv) | Do the files for the factory show the right board? | Package `gerbv` |
| **Works** | [FastHenry and FastCap](circuit-simulation.md#fasthenry-and-fastcap) | How much do the tracks themselves disturb? | No package: `lnxdev-cli install copper` |
| **Works** | [openEMS](circuit-simulation.md#openems) | Does a fast signal arrive in the right shape? | No package: `lnxdev-cli install openems` |
| **Works**, without a receiver | [GNU Radio](circuit-simulation.md#gnu-radio) | Which frequencies does a signal contain? | `lnxdev-cli install gnuradio`, without `sudo` |
| **Works** | [Xyce](circuit-simulation.md#xyce) | The same as ngspice, for very large circuits | No package: `lnxdev-cli install xyce` |
| Only `mock` | [Thermal Camera](board-inspection.md#thermal-camera) | Does a part of the finished board get too hot? | `lnxdev-cli thermal` belongs to this server; a real camera is missing |

[Python](board-inspection.md#python-for-pcb-data) connects them and is already there.

```bash
sudo add-apt-repository ppa:kicad/kicad-10.0-releases
sudo apt install --no-install-recommends kicad ngspice gerbv
lnxdev-cli install copper libraries    # FastHenry, FastCap, and the symbols of KiCad; one minute
lnxdev-cli install boards              # the reference boards of TI and Espressif, into target_reference, 90 MB
lnxdev-cli install gnuradio openems    # large: 2.4 GB and 3 GB
```

Then the AI agent checks all designs with `run_test("DV-*")`.

!!! info "PCB tools: nothing changes in the system"
    `lnxdev-cli install` needs no `sudo`. It puts the PCB tools into `mcp/tools`, the reference boards into `target_reference`, and you remove a program by deleting its folder there.
    Downloads and builds stay in `~/.cache/pcb-build`, up to 7 GB. Delete this folder after the installation: no tool needs it.
    These programs are not part of this project and keep their own licenses: openEMS, GNU Radio, and Xyce have the GPL-3.0, FastHenry and FastCap that of the MIT.

A test is skipped if one of its programs is missing.

!!! success "Next"
    Start with the [Schematic](schematic-erc.md), or look at the [Hardware Results](../tests/hardware-results.md).
