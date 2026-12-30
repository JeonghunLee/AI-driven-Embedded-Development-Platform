# Schematic Verification (ERC)

<br/>

!!! abstract "Schematic Verification (ERC)"
    The **Electrical Rule Check** of KiCad finds mistakes in the circuit diagram before the layout is drawn.
    [Hardware Verification](overview.md) · [PCB Layout](pcb-layout-drc.md) · [Circuit Simulation](circuit-simulation.md)

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **ERC** | Electrical Rule Check: finds mistakes in the circuit diagram, such as an input that is not connected |
    | **PCB** | The printed circuit board: copper, holes, and parts |

```mermaid
flowchart LR
    DES["Circuit diagram <br/> KiCad"] --> ERC["ERC <br/> DV-ERC-001"]
    ERC -->|mistake| DES
    ERC -->|passed| LAY["PCB Layout"]
    ERC -->|passed| SIM["Circuit Simulation"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class DES entry
    class ERC focus
    class LAY,SIM result
```

!!! info "Circuit diagram: the layout and simulation use it"
    The layout and the simulation both use the circuit diagram. So it is checked first: a mistake here would come back in each later step.

## Tests

<br/>

<!-- tests:ERC -->

| DV_ID | What it checks | Interface and Tool | Fixture | mock | hil |
|---|---|---|---|---|---|
| `DV-ERC-001` | ERC with KiCad: the circuit diagram has no mistake, and a pin without a connection is found | KiCad, ngspice, Gerbv | `FIXTURE-025` | **Yes** | Not needed |
| `DV-ERC-002` | Check the circuit of the TI board for the AM62A7: each I2C line has a pull-up resistor, and each supply a capacitor | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-ERC-003` | Check the circuit around the ESP32-S3 module: reset, supply, start pins, and USB, on the board of Espressif and on the own one | KiCad, ngspice | `FIXTURE-040` | **Yes** | Not needed |

<!-- /tests:ERC -->

`DV-ERC-001` checks the diagram, then removes a line on purpose, which must be found.

## KiCad

<br/>

Draws the circuit diagram and the layout. Its program `kicad-cli` works without a window, so a pipeline can check every change of the design:

```bash
kicad-cli sch erc --exit-code-violations --format json -o erc.json board.kicad_sch
```

With `--exit-code-violations`, a broken rule fails the step.

!!! example "Screen: the circuit diagram that is checked"
    The picture of `DV-ERC-001`: the small example in `mcp/pytest/test_tools/pcb/filter/`, not the circuit of the AM62A7 board. The title shows the number of mistakes that KiCad has found.

    ![A connector with three pins, a resistor of 1 kOhm, and a capacitor of 100 nF](../imgs/pcb_kicad_circuit.svg)

    | On the screen | Meaning |
    |---|---|
    | **Green lines** | Connections. Every pin must end at one |
    | **`OUT`**, twice | Lines with the same name are connected, also without a line between them |
    | **`J1`**, **`R1`**, **`C1`** | The parts, with the same names on the finished board |

To check your own design, copy its folder to `mcp/pytest/test_tools/pcb/<name>/`, use `fixture_025.kicad.project("<name>")` in a test, and give it a [`HW_ID`](overview.md#hw_id-versions-of-a-design).

!!! warning "KiCad warnings: only errors fail a test"
    KiCad also gives warnings, for example that a library is not known on this server. The tests leave them out.

## EasyEDA

<br/>

!!! danger "EasyEDA import: do not import without a window"
    `kicad-cli` cannot read EasyEDA. The Python module of KiCad 10 can, but it was tried with a public example and is not reliable: the program crashed, and the check then showed hundreds of mistakes. So look at an imported design yourself before you order it. The way through the window has not been tried on this server yet.

EasyEDA is a program in the browser for circuit diagrams and layouts. You can draw there, but it has **no command line**, so a pipeline cannot check its files. Take the design into KiCad once; from then on, everything of this page works with it.

1. In EasyEDA, save the project as a file (backup).
2. In the window of KiCad: **File → Import Non-KiCad Project → EasyEDA**.
3. Look at the result, run ERC and DRC, and save it. Copy the folder to `mcp/pytest/test_tools/pcb/<name>/`.

If you only need the check of the files for the factory, export **Gerber** from EasyEDA and look at them with [Gerbv](pcb-layout-drc.md#gerbv).

!!! success "Next"
    Check the board itself: [PCB Layout Verification (DRC)](pcb-layout-drc.md).
