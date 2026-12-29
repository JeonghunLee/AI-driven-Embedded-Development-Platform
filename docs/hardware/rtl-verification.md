# RTL Verification

<br/>

!!! abstract "RTL Verification"
    Simulates the logic of an FPGA. **Icarus Verilog** calculates the signals, and **cocotb** controls it from Python and plays the chips around it.
    [Hardware Verification](overview.md) · [Signal & Waveform Analysis](signal-waveform-analysis.md) · [FTDI Extension](../test-framework/test-interfaces.md#ftdi-extension-fifo-cpld-and-fpga) · [FIFO of the FT2232H](../test-framework/test-equipment.md#fifo-of-the-ft2232h)

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **FPGA**, **CPLD** | Chips whose logic you program yourself; the CPLD is the small one: [CPLD or FPGA](../test-framework/test-interfaces.md#cpld-or-fpga) |
    | **RTL** | The source of this logic, in Verilog or VHDL |
    | **Simulation** | The computer calculates what each signal does. No board is needed |
    | **FIFO** | A queue: what goes in first comes out first. With it, a CPLD or an FPGA uses the FTDI chip: the [FTDI Extension](../test-framework/test-interfaces.md#ftdi-extension-fifo-cpld-and-fpga) |
    | **PWM** | A signal that is high for a part of each period, for example to dim a light |

??? question "Why is this important"
    A simulation shows **every** signal inside the logic. On a real FPGA you see only its pins. So a mistake is found before the image for the FPGA is built, which can take long.

```mermaid
flowchart LR
    RTL["Logic <br/> fpga/pwm.v"] --> SIM["SIMULATION <br/> Icarus Verilog"]
    CO["cocotb <br/> fpga/bench_pwm.py"] -->|clock, reset, data| SIM
    SIM --> VCD["Waveform <br/> .vcd"]
    VCD --> PY["Test checks <br/> edges and times"]
    PY --> RES["Passed or failed"]
    VCD -.->|you look at it| GTK["GTKWave"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class RTL,CO entry
    class SIM focus
    class VCD,PY mcp
    class RES,GTK result
```

```bash
sudo apt install iverilog
```

Then the AI agent simulates with `run_test("DV-RTL-*")`.

!!! example "Screen: a simulated PWM"
    The picture of `DV-RTL-001`.

    ![Signal out with five periods each of 25, 50, and 80 percent](../imgs/fpga_pwm.svg)

    | On the screen | Meaning |
    |---|---|
    | **`rst_n`** low | The reset at the beginning. `out` must stay low meanwhile |
    | **`out`** | Always 2 µs from one rising edge to the next, but high for 25%, 50%, and then 80% of it |

    If the periods differ, look at the counter in `pwm.v`.

## What Works Today

<br/>

**Real Verilog source is simulated.** Two small examples come with the server. No real FPGA was used yet:

| HW_ID | Source | What it is | Tests |
|---|---|---|---|
| `HW-RTL-PWM-001` | `fpga/pwm.v` | Output of a PWM | `DV-RTL-001` |
| `HW-RTL-FIFO-001` | `fpga/fifo_link.v` | FIFO between an FT2232H and the FPGA | `DV-RTL-002` to `005` |

**Mock** is the simulation on the server, **HIL** is a real FPGA:

| Part | ID | Mock | HIL |
|---|---|---|---|
| **Simulate the logic** with Icarus Verilog and cocotb | `HW-RTL-`, `DV-RTL-` | **Works** | Not needed: always `mock` |
| **Look at each signal**: waveform `.vcd` for GTKWave | `DV-RTL-` | **Works** | Not needed |
| Simulate large designs with Verilator | `HW-RTL-`, `DV-RTL-` | **Planned** | Not needed |
| **Load the logic into an FPGA** | `CT-FPGA-001` | **Works**: the FPGA is imitated | **Planned**: needs a board with an FPGA |

**Your own logic**, in three steps:

1. Put `<name>.v` and `bench_<name>.py` into `mcp/pytest/test_tools/fpga/`.
2. Write a test `DV-RTL-<NNN>` that calls `fixture_022.fpga.run("<name>")`.
3. Give the design its `HW_ID` in `hw_ids.toml`, such as `HW-RTL-<NAME>-001`, with this test: [Versions of a Design](overview.md#hw_id-versions-of-a-design).

Then `run_test("HW-RTL-<NAME>-001")` runs all its tests. The tests of the FIFO are explained at [FPGA](../test-framework/test-equipment.md#fifo-of-the-ft2232h).

## Tests

<br/>

<!-- tests:RTL -->

| DV_ID | What it checks | Fixture | mock | hil |
|---|---|---|---|---|
| `DV-RTL-001` | Simulate a PWM in an FPGA, and check its period and three duties in the waveform | `FIXTURE-022` | **Yes** | Not needed |
| `DV-RTL-002` | FIFO of an FT2232H and a simulated FPGA: 4096 random bytes come back, also with pauses | `FIXTURE-022` | **Yes** | Not needed |
| `DV-RTL-003` | FIFO of an FT2232H and a simulated FPGA: a counter arrives without lost bytes, also with pauses | `FIXTURE-022` | **Yes** | Not needed |
| `DV-RTL-004` | FIFO of an FT2232H and a simulated FPGA: all 256 inputs of a multiplier give the right result | `FIXTURE-022` | **Yes** | Not needed |
| `DV-RTL-005` | FIFO of an FT2232H and a simulated FPGA: signals inside the FPGA are recorded and sent | `FIXTURE-022` | **Yes** | Not needed |

<!-- /tests:RTL -->

Without Icarus Verilog, these tests are skipped. Loading a real FPGA is `CT-FPGA-001`, because it needs a board.

!!! note "Verilator"
    Verilator is another simulator, and much faster for large designs. It is **Planned**, see [Virtual Hardware](../tools/virtual-board.md#virtual-hardware): the logic of these tests is small, so Icarus Verilog is enough for them. cocotb can control both.

!!! success "Next"
    Look at the signals of a simulation: [Signal & Waveform Analysis](signal-waveform-analysis.md).
