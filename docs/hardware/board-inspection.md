# Board Inspection

<br/>

!!! abstract "Board Inspection"
    The first look at the **finished board**: is a part too hot, and is it the board that was designed?
    [Electrical Verification](electrical-verification.md) · [Signal & Waveform Analysis](signal-waveform-analysis.md) · [Order the Board](pcb-layout-drc.md#order-the-board) · [Hardware Results](../tests/hardware-results.md)

```mermaid
flowchart LR
    B["Finished <br/> board"] --> H["HEAT <br/> thermal image"]
    H --> N["Name of the <br/> hot part"]
    N --> D["Compare with <br/> the design"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class B entry
    class H focus
    class N,D result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Heat** | One picture shows the temperature of the whole board, without touching it |
    | Name of the hot part | The layout of the board tells which part is at this place |
    | Compare with the design | Is the part mounted wrong, or was it designed wrong? |

## Thermal Camera

<br/>

For the **heat inspection of a PCB**: it shows the temperature of the whole board in one picture, without touching it.

!!! abstract "Terms"
    - **PCB**: the printed circuit board with all its parts.
    - **Hot spot**: a small place that is much warmer than its surroundings.
    - **Thermal image**: a picture in which each pixel is a temperature.

??? question "Thermal camera: why temperature matters"
    A part can get too hot while all functions still work. Then every other test passes, and the board fails later. A sensor inside the processor sees only the processor, but the camera also sees the regulators, the connectors, and the PCB itself.

| Question of the inspection | Possible cause | Test |
|---|---|---|
| Is a place much warmer than the board? | Short circuit, bad solder joint, wrong or damaged part | `CT-THERMAL-003` |
| Does a part exceed its limit under load? | Missing heat sink, regulator with too much load | `CT-THERMAL-002` |
| What warms up when the load starts? | Shows which part uses the power | `CT-THERMAL-004` |
| How hot will it get in the end? | Too little cooling, seen before the board is hot | `CT-THERMAL-005` |

The camera shows **where** it is hot, not why. Measure the voltage and current there next, for example with [Digilent](../test-framework/test-equipment.md#digilent). To analyze your own images, see [Thermal Images](../tools/sub-mcp.md#thermal-images-of-the-target-board).

### Thermal Camera Tests

<!-- tests:THERMAL -->

| CT_ID | What it checks | Interface and Tool | Fixture | mock | hil |
|---|---|---|---|---|---|
| `CT-THERMAL-001` | Take a thermal image of the board and check its range | Thermal Camera | - | **Yes** | Not yet |
| `CT-THERMAL-002` | Check the temperature of each part of the board under load | Thermal Camera | - | **Yes** | Not yet |
| `CT-THERMAL-003` | Find the places that are much warmer than the board | Thermal Camera | - | **Yes** | Not yet |
| `CT-THERMAL-004` | Compare the board before and under load, and find what warms up | Thermal Camera | - | **Yes** | Not yet |
| `CT-THERMAL-005` | Predict the final temperature of the processor from its warm-up | Thermal Camera | - | **Yes** | Not yet |

<!-- /tests:THERMAL -->

## Find the Hot Part

<br/>

Save the picture of any camera as CSV, with one temperature for each pixel. Then the server names the hot part:

```bash
lnxdev-cli thermal load.csv --before idle.csv --limit 60 --svg heat.svg     # how hot, and how much warmer
lnxdev-cli thermal load.csv -b board.kicad_pcb -p U1 --limit 60             # name the hot part
```

A pipeline fails when a part is too warm:

```bash
step heat --max cpu=85 --max hot_spots=1 lnxdev-cli thermal load.csv --area cpu=48,38,24,24 --limit 60
```

!!! warning "Real camera: it has not been tried"
    The analysis works with images that exist, and the tests with an imitated camera. Taking an image from a real camera is not implemented.

!!! note "Shiny metal: it looks colder than it is"
    A shiny surface reflects the heat of its surroundings. Put a piece of matt tape on it, and measure there.

| Heat | Power | Look at |
|---|---|---|
| One hot place | Too much current | A short circuit at this part |
| One hot place | Normal current | A bad solder joint, or missing cooling |
| The regulator is hot | More current than designed | What is behind it: a part that takes too much |
| Everything is warm | Normal current | The case, or the air around the board |

### Python for PCB Data

!!! note "PCB data filter: tried with two boards"
    The filter board of our tests, and the reference board of TI with 649 parts on its upper side, which takes 9 seconds to read. No image of a real thermal camera was used yet.

Python connects the image with the design:

| Task | How |
|---|---|
| **Name the part at a hot spot** | `lnxdev-cli thermal load.csv -b board.kicad_pcb` reads the places of the parts from the layout, see [Name the Hot Part](../tools/sub-mcp.md#name-the-hot-part) |
| Compare a simulation with a formula or a second program | The tests [`DV-*`](overview.md#kinds-of-verification), for example ngspice with Xyce |
| Report | Every test writes its values and pictures into the [report](../tools/pipeline-runner.md#reports) |

## Board or Design

<br/>

| The measurement shows | Continue with |
|---|---|
| **The board differs from its design** | The board: a solder joint, a wrong part, a short circuit |
| **The board is as designed, but the design is wrong** | A new version of the design, the next [`HW_ID`](overview.md#hw_id-versions-of-a-design), checked with `DV-*` tests |
| **The hardware is right** | [Firmware Analysis](../analysis/firmware-analysis.md) |

!!! success "Next"
    Measure the voltage and the current: [Electrical Verification](electrical-verification.md).
