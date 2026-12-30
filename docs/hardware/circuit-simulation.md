# Circuit Simulation

<br/>

!!! abstract "Circuit Simulation"
    Calculates the circuit before it is built: voltages and currents with ngspice, and what the copper itself does with programs for fields.
    [Hardware Verification](overview.md) · [Schematic](schematic-erc.md) · [PCB Layout](pcb-layout-drc.md)

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **SPICE** | The usual way to describe and calculate an analog circuit |
    | **Parasitics** | Resistance, inductance, and capacitance that nobody has drawn, but every track has |
    | **Impedance** | How much a track resists a fast signal, in ohm. 50 ohm is usual. Where it changes, a part of the signal comes back |
    | **FR4** | The usual material of a board. Signals are slower on it than in air |
    | **Signal integrity** | Whether a fast signal still has the right shape at the end of its track |

```mermaid
flowchart LR
    SCH["Circuit diagram <br/> KiCad"] --> SIM["SIMULATION <br/> ngspice, Xyce"]
    LAY["Tracks of <br/> the layout"] --> FIELD["Copper <br/> FastHenry, FastCap, openEMS"]
    FIELD -->|real tracks| SIM
    SIM --> CHK["Test checks <br/> the limits"]
    CHK -->|wrong: change a value| SCH
    CHK --> RES["Passed"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class SCH,LAY entry
    class SIM focus
    class FIELD,CHK mcp
    class RES result
```

!!! info "Circuit simulation: what the picture shows"
    The simulation reads the circuit diagram itself, so nobody types the circuit again. The tracks of the layout can be a part of it, because each one also has an inductance and a capacitance.

## Tests

<br/>

<!-- tests:SIM -->

| DV_ID | What it checks | Interface and Tool | Fixture | mock | hil |
|---|---|---|---|---|---|
| `DV-SIM-001` | Simulate a low-pass filter with ngspice, and check its cutoff frequency with two capacitors | ngspice, Gerbv | `FIXTURE-024` | **Yes** | Not needed |
| `DV-SIM-002` | Simulate the start of a 3.3 V supply with ngspice: time, overshoot, and final voltage | ngspice, Gerbv | `FIXTURE-024` | **Yes** | Not needed |
| `DV-SIM-003` | Simulate the circuit diagram of KiCad itself with ngspice, and check its cutoff frequency | KiCad, ngspice, Gerbv | `FIXTURE-025` | **Yes** | Not needed |
| `DV-SIM-004` | Change a resistor in the circuit diagram of KiCad, and simulate it again with ngspice after each change | KiCad, ngspice, Gerbv | `FIXTURE-025` | **Yes** | Not needed |
| `DV-SIM-005` | Calculate the impedance of tracks from their inductance with FastHenry and their capacitance with FastCap | FastHenry, FastCap, ngspice | `FIXTURE-035` | **Yes** | Not needed |
| `DV-SIM-006` | Give the calculated track to ngspice: a fast edge overshoots, and a resistor that fits the track stops it | FastHenry, FastCap, ngspice | `FIXTURE-035` | **Yes** | Not needed |
| `DV-SIM-007` | Simulate a clock with ngspice, and show with GNU Radio which frequencies it sends out with fast and slow edges | ngspice, GNU Radio | `FIXTURE-036` | **Yes** | Not needed |
| `DV-SIM-008` | Calculate a line of 600 parts with ngspice and with Xyce: both must give the same delay | ngspice, Xyce | `FIXTURE-037` | **Yes** | Not needed |
| `DV-SIM-009` | Calculate the impedance of a track with openEMS from 1 to 5 GHz, in air and on FR4, and compare it with FastHenry and FastCap | openEMS, FastHenry, FastCap | `FIXTURE-038` | **Yes** | Not needed |
| `DV-SIM-010` | Check our impedance calculation with the reference board of TI for the AM62A7: USB, HDMI, camera, and LPDDR4 tracks | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-SIM-011` | Simulate bits of LPDDR4 through the longest data track of the TI board for the AM62A7, and through a track with a wrong width | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-SIM-012` | Simulate the reset pin of the ESP32-S3 when the supply starts: with the parts of the board, and without the capacitor | KiCad, ngspice | `FIXTURE-040` | **Yes** | Not needed |

<!-- /tests:SIM -->

`DV-SIM-003` gives the circuit diagram of KiCad to ngspice, so a wrong value in the drawing is found.

## Change and Simulate Again

<br/>

Change a value, look at the result, and change it again: this is how a circuit is developed. It works on Linux in two ways, with the **same file**.

!!! example "Screen: the circuit that you can change"
    The picture of `DV-SIM-004`: the example in `mcp/pytest/test_tools/pcb/simulation/`.

    ![A source V1, a resistor R1 of 1 kOhm, and a capacitor C1 of 100 nF in a circle](../imgs/pcb_simulation_circuit.svg)

    | On the screen | Meaning |
    |---|---|
    | **`V1`** | The source of the signal. A simulation needs one; on the real board it is another device |
    | **`GND`** | The zero point of all voltages. Without it, ngspice calculates nothing |
    | **`IN`**, **`OUT`** | Names of the lines, to find them in the result |

=== "By hand, with a window"

    ```bash
    cp -r ~/workspace/mcp/pytest/test_tools/pcb/simulation ~/my-circuit
    kicad ~/my-circuit/simulation.kicad_pro
    ```

    1. Open the circuit diagram, then **Inspect → Simulator**.
    2. Press **Run**, and choose the line `OUT`.
    3. Double-click `R1` in the diagram, change its value, and press **Run** again.

    WSL shows the window on Windows by itself. On a server without a screen, open the folder with KiCad on your own computer.

=== "Without a window"

    An AI agent or a pipeline does the same with the functions of `fixture_025`:

    ```python
    circuit = fixture_025.kicad.project("simulation") / "simulation.kicad_sch"
    fixture_025.kicad.set_value(circuit, "R1", "2k")
    curve = fixture_025.pcb.sweep(fixture_025.kicad.netlist(circuit))
    ```

!!! example "Screen: three values of the same resistor"
    The second picture of `DV-SIM-004`.

    ![Three curves that are flat on the left and fall on the right, the one of 10 kOhm first](../imgs/pcb_simulation_change.svg)

    With 1 kOhm the line falls at 1592 Hz, with 2 kOhm at 796 Hz, and with 10 kOhm at 159 Hz. If all lines were the same, the change would not have reached the simulation.

## ngspice

<br/>

Calculates the voltages and currents of an analog circuit, for example the start of a supply or a filter. The result can be compared with a measurement of [Digilent](../test-framework/test-equipment.md#digilent): if both differ, a part is wrong or the model is.

!!! example "Screen: a low-pass filter"
    The picture of `DV-SIM-001`.

    ![Two curves that are flat on the left and fall on the right; the one of 220 nF falls earlier](../imgs/pcb_low_pass.svg)

    | On the screen | Meaning |
    |---|---|
    | **0 dB**, on the left | Slow signals pass completely |
    | **The line falls** | Fast signals are held back. The cutoff frequency is at -3 dB: 1592 Hz with 100 nF |
    | **Second line** | A larger capacitor, 220 nF, moves it to 723 Hz |

    If the measured board falls at another frequency, look at the values of the resistor and the capacitor.

!!! example "Screen: the start of a supply"
    The picture of `DV-SIM-002`.

    ![The output rises to 3.3 V within one millisecond and stays there](../imgs/pcb_supply_start.svg)

    The voltage must be right within 2 ms and must not go more than 5 % above 3.3 V. A supply that starts too fast goes above the limit; the test makes this mistake on purpose, and finds it.

To calculate your own circuit, put `<name>.cir` into `mcp/pytest/test_tools/pcb/`, let it write `result.txt`, and call `fixture_024.pcb.simulate("<name>", c="220n")` in a test. The values replace those behind `.param`.

## Xyce

<br/>

Also calculates SPICE circuits, and is made for very large ones. Start with ngspice, and use Xyce only if that takes too long.

`DV-SIM-008` gives a line of 600 parts to both programs, and both must find the same delay: 380.5 ns on this server, as the formula says. Xyce has to be built from its source, which takes about 40 minutes.

## openEMS

<br/>

Calculates the electromagnetic field around the copper in three dimensions. It answers questions about fast signals such as USB or Ethernet: impedance, reflections, and crosstalk. One straight track takes half a minute, a whole board can take hours.

!!! example "Screen: the impedance of a track"
    The picture of `DV-SIM-009`: a track of 3 mm on a usual board of 1.6 mm.

    ![Two nearly flat lines: about 92 ohm in air and about 52 ohm on FR4](../imgs/pcb_field.svg)

    | On the screen | Meaning |
    |---|---|
    | **Upper line** | The track in air: 92 ohm. The formula says 93 ohm, FastHenry with FastCap 95 ohm |
    | **Lower line** | The same track on FR4: 52 ohm. So 3 mm is a good width for 50 ohm |
    | **Nearly flat** | Good: all frequencies see the same track |

    A line that goes up and down shows reflections, or a calculation with too little space around the track.

!!! note "openEMS: no cable or instrument is needed"
    It is only a calculation on the server. To **measure** a real board, you would need a 50 ohm cable and a network analyzer (VNA), which most people do not have at home. The Analog Discovery 2 is too slow for this. So the test compares the calculation with a known formula.

## FastHenry and FastCap

<br/>

| Tool | Calculates | Useful for |
|---|---|---|
| **FastHenry** | Resistance and inductance of tracks | Voltage drop and noise of a supply |
| **FastCap** | Capacitance between conductors | Slow edges, and signals that disturb each other |

The impedance of a track follows from both together. `DV-SIM-005` compares it with a formula for three widths. It also checks the speed of the signal, which must be that of light: a good proof, because the two programs know nothing of each other.

!!! example "Screen: a fast signal at the end of a track"
    The picture of `DV-SIM-006`: the calculated track is part of the circuit of ngspice.

    ![One line jumps to almost 6 V and swings, the other rises to 3.3 V and stays](../imgs/pcb_fast_edge.svg)

    | On the screen | Meaning |
    |---|---|
    | **Line that swings** | The output has 10 ohm, the track 50 ohm. The signal comes back from the end and adds up to 5.8 V |
    | **Line that stays at 3.3 V** | A resistor that fits the track. This is why fast lines often have a small resistor near the output |

    **A chip for 3.3 V can be damaged by 5.8 V.** Look at this for every fast line that is longer than a few centimeters.

!!! note "FastCap: which program suits each track"
    FastCap is right for a track **on the outside** of a board. For a thin track **between** two layers it was tried with the board of TI and gave wrong values. There, use the calculation of the cross section of `DV-SIM-010`: put the width, the distance, and the layers of your board into `mcp/pytest/test_tools/stackup.py`.

To calculate your own track, call `fixture_035.copper.track(width, height)` in a test, in mm. It is in air; on FR4 the impedance is lower, see [openEMS](#openems).

## GNU Radio

<br/>

Shows which frequencies a signal contains. A clock of 10 MHz also sends at 30, 50, 70 MHz, and so on, and can disturb a radio there.

!!! example "Screen: the frequencies of a clock"
    The picture of `DV-SIM-007`: ngspice makes the clock, GNU Radio takes it apart.

    ![Two falling lines; the one with slow edges is much lower at high frequencies](../imgs/pcb_clock_spectrum.svg)

    | On the screen | Meaning |
    |---|---|
    | **Upper line** | Edges of 1 ns: much is left at high frequencies |
    | **Lower line** | Edges of 10 ns: 19 dB less at 90 MHz, which is only a ninth |

    If a board disturbs radios, make the edges slower first. Many chips have a setting for it.

!!! note "GNU Radio: no receiver is available"
    GNU Radio can also receive **real** radio signals of a board. This needs a receiver, called SDR, which this server does not have. So the test uses only a calculated signal.

!!! success "Next"
    Check the logic of an FPGA in [RTL Verification](rtl-verification.md), or go on to [Signal & Waveform Analysis](signal-waveform-analysis.md).
