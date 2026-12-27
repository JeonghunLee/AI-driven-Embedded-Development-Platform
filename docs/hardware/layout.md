# PCB Layout: DRC

<br/>

!!! abstract "PCB Layout: DRC"
    The **Design Rule Check** of KiCad finds mistakes in the layout. After it, Gerbv looks at what the factory really gets.
    [Hardware Verification](overview.md) · [Schematic](schematic.md) · [Order and Finished Board](board.md)

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Layout** | Where the parts and the copper are on the board |
    | **DRC** | Design Rule Check: finds mistakes in the layout, such as two tracks that are too close |
    | **Gerber** | The files that the factory gets, one for each layer |

```mermaid
flowchart LR
    SCH["Circuit diagram"] --> SAME["Same design? <br/> DV-DRC-002"]
    LAY["Layout <br/> KiCad"] --> SAME
    SAME --> DRC["DRC <br/> DV-DRC-001"]
    DRC --> FAC["Files for the factory <br/> DV-DRC-003 to 005"]
    FAC --> ORD["Ready to order"]
    DRC -->|mistake| LAY

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class SCH,LAY entry
    class DRC focus
    class SAME,FAC mcp
    class ORD result
```

!!! info "What the picture shows"
    First the layout must have the same parts and connections as the circuit diagram. Then its rules are checked, and at last the files that are made from it.

## Tests

<br/>

<!-- tests:DRC -->

| DV_ID | What it checks | Fixture | mock | hil |
|---|---|---|---|---|
| `DV-DRC-001` | DRC with KiCad: the layout has no mistake; two tracks that are too close and a missing track are found | `FIXTURE-025` | **Yes** | Not needed |
| `DV-DRC-002` | Compare the layout with the circuit diagram: a changed value, a forgotten part, and a wrong connection are found; list the parts to buy | `FIXTURE-025` | **Yes** | Not needed |
| `DV-DRC-003` | Read the files for the factory with Gerbv: every layer, the size of the board, and copper near the edge | `FIXTURE-024` | **Yes** | Not needed |
| `DV-DRC-004` | Compare the holes with the copper on both sides, and find a drill file that is moved by 0.5 mm | `FIXTURE-024` | **Yes** | Not needed |
| `DV-DRC-005` | Make the files for the factory with KiCad, and check them with Gerbv: all layers, size, and holes | `FIXTURE-025` | **Yes** | Not needed |
| `DV-DRC-006` | Check the import of KiCad with the reference board of TI for the AM62A7: every connection is the same as in the list of TI | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-007` | Take a block out of the reference board of TI for the AM62A7: HDMI goes, and the rest stays as it is | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-008` | Measure the fast tracks of the reference board of TI for the AM62A7: LPDDR4, USB, camera, and HDMI | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-009` | Compare the list of parts of the TI board for the AM62A7 with its layout, and make the list for the own board without HDMI | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-010` | DRC with KiCad for the own board made from the TI board for the AM62A7: no track, via, or pad is too close to another; a mistake in an LPDDR4 track is found | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-011` | Make the files for the factory from the TI board for the AM62A7 with 12 layers: every hole is where TI has it, and lies on copper | `FIXTURE-039` | **Yes** | Not needed |

<!-- /tests:DRC -->

| Test | What happens |
|---|---|
| `DV-DRC-001` | **DRC**. Then two tracks are too close and one is missing, and both must be found |
| `DV-DRC-002` | **Compares** the layout with the diagram, and lists the parts to buy. Then a value, a part, and a connection are wrong, and all three must be found |
| `DV-DRC-005` | Makes the files for the factory and one `.zip`, and checks them with [Gerbv](#gerbv) |

## DRC With KiCad

<br/>

```bash
kicad-cli pcb drc --exit-code-violations --format json -o drc.json board.kicad_pcb
```

With `--exit-code-violations`, a broken rule fails the step. The circuit diagram of the example is in [Schematic](schematic.md#kicad).

## Gerbv

<br/>

Shows and exports the Gerber files, layer by layer. This is the last look at what the factory really gets.

!!! example "Screen: all layers of a board"
    The picture of `DV-DRC-003`: the small example board in `mcp/pytest/test_tools/pcb/example/`, not the board of the AM62A7.

    ![A board with blue copper on the front, an orange track on the back, and white holes in round pads](../imgs/pcb_layers.svg)

    | On the screen | Meaning |
    |---|---|
    | **Black frame** | The edge of the board |
    | **Red lines** | The measured size. It is 0.1 mm more than the ordered 50 mm x 30 mm, because the black line itself is 0.1 mm wide |
    | **Blue**, **orange** | Copper on the front and on the back |
    | **White circles** | Holes. Each one must be in the middle of its round pad |

!!! example "Screen: the holes of the same board"
    The picture of `DV-DRC-004`.

    ![The same board with a red circle and a number from 1 to 7 at each hole](../imgs/pcb_holes.svg)

    | On the screen | Meaning |
    |---|---|
    | **Red circles** | The holes in the drill file, which is another file than the copper |
    | **1 to 4** | Holes of 1.0 mm for the pins of a connector |
    | **5 to 7** | Holes of 3.2 mm for the screws |

    If all holes are moved in the same direction, the drill file has another origin than the layers.

| Test | Finds |
|---|---|
| `DV-DRC-003` | A layer that is missing or broken, a wrong size, and copper too close to the edge |
| `DV-DRC-004` | Holes that do not fit on the copper. It measures the copper around each hole, exact to 0.05 mm |

!!! danger "Gerbv says that all is well, even for a broken file"
    It ends with 0 if a file is missing or cannot be read. The tests therefore read its messages. Do the same in your own script.

## Reference Board of TI

<br/>

The small examples show how a tool works. Whether its result is **right for a real board** shows a board that already works: **SK-AM62A-LP**, the starter kit of TI for the **AM62A7**, with 12 layers and LPDDR4. TI publishes its layout, its layers, and the impedance of its tracks. The board itself is known to be good. It has two uses: it checks **our tools**, and it is the **start of an own board**, see [Start an Own Board](#start-an-own-board). The pipeline `PL-PCB-AM62A7` goes the whole way:

```mermaid
flowchart LR
    TI["HW-AM62A7-001 <br/> board of TI"] --> I["import <br/> DV-DRC-006"]
    I --> C["circuit <br/> DV-ERC-002"]
    C --> O["own-board <br/> DV-DRC-007"]
    O --> P["parts <br/> DV-DRC-009"]
    P --> L["layout <br/> DV-DRC-010"]
    L --> T["tracks <br/> DV-DRC-008, DV-SIM-010"]
    T --> S["signal <br/> DV-SIM-011"]
    S --> F["factory <br/> DV-DRC-011"]
    F --> OWN["HW-AM62A7-002 <br/> own board without HDMI"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class TI entry
    class I,C,O,P,L,T,S,F mcp
    class OWN result
```

!!! info "What the picture shows"
    | In the picture | Meaning |
    |---|---|
    | **Blue** | The board as TI publishes it |
    | **Violet** | The steps of the pipeline and their `DV_ID`s. A step that fails ends the run |
    | **Green** | The own board: 47 parts less, and everything else as good as before |

!!! example "Screen: our calculation and the values of TI"
    The picture of `DV-SIM-010`.

    ![Calculated points beside the line of the values that TI has ordered, from 40 to 100 ohm](../imgs/pcb_reference_impedance.svg)

    | On the screen | Meaning |
    |---|---|
    | **Straight line** | What TI has ordered from its factory: 40 ohm for LPDDR4 data, 90 ohm for USB, 100 ohm for HDMI and cameras |
    | **Other line** | What our calculation says for the same width, distance, and layers. The largest difference is 3.6 % |

    A track is not exactly a rectangle but a little narrower at its upper side. This is why the calculation is mostly 2 to 3 % too low.

| Test | What it shows |
|---|---|
| `DV-SIM-010` | The impedance is calculated correctly: 9 kinds of tracks, all within the tolerance of the factory |
| `DV-DRC-006` | KiCad reads the layout of another program (Allegro) without a mistake: all 5576 pins are connected as in the list of TI |
| `DV-DRC-007` | A block can be taken out: without HDMI, all other parts, connections, and fast tracks stay as they are, and KiCad reads the smaller board |
| `DV-DRC-008` | The fast tracks are measured from pin to pin, and a track that is 2 mm too long is found |
| `DV-ERC-002` | Each I2C line has a pull-up resistor and each supply a capacitor, also without HDMI. A resistor that is taken out is found |
| `DV-DRC-009` | The list of parts and the layout name the same 1482 parts, and the list for the own board has no HDMI chip any more |
| `DV-DRC-010` | DRC with the values of TI, 0.075 mm between two tracks: the own board has no mistake, and a detour in one memory track is found |
| `DV-DRC-011` | The files for the factory have all 12 layers, and all 4010 holes are where TI has them, within 0.01 mm |
| `DV-SIM-011` | Bits of the LPDDR4 arrive through the longest track, and a track with the wrong width is worse |

!!! example "Screen: bits at the memory"
    The picture of `DV-SIM-011`.

    ![Voltage at the memory for the track of TI and for a track of 80 ohm](../imgs/pcb_memory_bits.svg)

    | On the screen | Meaning |
    |---|---|
    | **Track of TI** | Every bit reaches its full voltage |
    | **Wrong track, 80 ohm** | A single bit does not reach it, and the voltage swings afterwards. Less is left to tell a 1 from a 0 |

    The output, the edge, and the pins are typical values of our own, not a model of TI or Micron. So compare the two lines, and do not take the voltages as those of the real board.

### Start an Own Board

Take the board of TI, remove what you do not need, and keep the values of the difficult tracks. The program reads three files of TI: the **circuit diagram** (PDF) gives the blocks, the **layout** the connections, and the **list of parts** the values.

!!! info "Terms"
    - **Block:** the parts for one purpose, such as HDMI. Here it is one page of the circuit diagram.
    - **Net:** all pins that are connected with each other.
    - **Skew:** how much later one signal arrives than another one that belongs to it. 1 mm of track is about 5.9 ps.
    - **Via:** a hole that leads a track to another layer.

!!! question "Why not simply delete the parts?"
    A block is connected with the rest: pins of the processor become free, a reset line loses its receiver, a regulator feeds nothing any more. If this is not seen, the own board has inputs without a level, or parts that nobody needs.

```bash
cd ~/workspace/mcp/pytest/test_tools
pcb-python board_design.py blocks                        # 1. which blocks the board has
pcb-python board_design.py remove "HDMI INTERFACE" --layout ~/own.kicad_pcb    # 2. what goes away; saves the smaller layout
pcb-python board_design.py circuit                       # missing pull-up resistors and capacitors
pcb-python board_design.py tracks                        # 3. the values to keep
pcb-python board_design.py tracks --own ~/own.kicad_pcb  # 4. after each change: compare the own layout
```

`pcb-python` is in `~/workspace/mcp/tools`. The report of step 2 for HDMI:

| Part of the report | HDMI of the AM62A7 board | What you do with it |
|---|---|---|
| Parts to remove | 47, with their values | Leave them out of the own list of parts |
| Free pins of the processor | 20 picture lines | Use them for something else, or look into the data sheet how an unused pin is connected |
| Lines that end in the rest | 17, such as reset, I2C, and audio | Decide for each one: a bus goes on, an input without a driver needs a resistor |
| Supplies that may go too | 6 | Remove the regulator, if it feeds nothing else |

The values of step 3, measured in the layout of TI from pin to pin:

| Tracks | Length | Largest difference | Vias |
|---|---|---|---|
| LPDDR4, 4 bytes of data | 16.3 to 25.7 mm; each byte has its own length | 0.02 to 0.07 mm in a byte | 2 |
| LPDDR4, clock and commands | 30.6 to 30.7 mm | 0.04 mm | 3 |
| USB 0 and USB 1 | 139.6 mm and 42.4 to 42.7 mm | 0.01 mm and 0.35 mm | 2 |
| Camera | 54.0 to 54.1 mm | 0.11 mm | 2 |
| HDMI | 9.6 to 9.7 mm | 0.04 mm | 0 |

An own layout may differ as much as the one of TI, or 1 % of the time of one bit if this is more. The 1 % is our own choice, not a rule of TI.

!!! warning "What it does not do"
    - The **circuit diagram** cannot be changed: TI has it only for OrCAD and as PDF, and KiCad opens neither. Draw the blocks that you keep again in KiCad. Only the layout can be changed directly.
    - 28 of 1482 parts, mostly capacitors of supplies, could not be given to a page. The report lists them: look at them yourself.
    - The DRC does not look at the **copper areas**: the import gives them other distances than TI did. Fill them again in KiCad and check them there. The lines that ended at HDMI are not checked either.
    - The length of the vias and of the wires inside the chips is not included.
    - The names of the tracks in `GROUPS` belong to this board. Another board needs its own.

These designs were opened with `kicad-cli pcb import` or with KiCad on this server:

| Processor of TI | Board | Where the design comes from | Format | License |
|---|---|---|---|---|
| **AM62A7** | SK-AM62A-LP | [Processor](https://www.ti.com/product/AM62A7), [page of the board](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) | Allegro | Terms of TI |
| **TDA4VM** | BeagleBone AI-64 | [beagleboard/beaglebone-ai-64](https://github.com/beagleboard/beaglebone-ai-64) | Allegro | CC-BY-4.0 |
| **AM625** | BeaglePlay | [beagleboard/beagleplay](https://github.com/beagleboard/beagleplay) | Altium | CC-BY-4.0 |
| **AM6232** | PocketBeagle 2, moved to KiCad | [mwelling/pocketbeagle2-kicad](https://github.com/mwelling/pocketbeagle2-kicad); [original](https://openbeagle.org/pocketbeagle/pocketbeagle-2) | KiCad, also the circuit diagram | Not stated in this repository |

!!! warning "Do not publish the files of TI"
    `scripts/setup_pcb_tools.sh boards` downloads the design of the AM62A7 from TI to your server, with its source in `SOURCE.txt`. The files belong to TI and are not in this repository.

!!! success "Next"
    Calculate how the circuit behaves: [Circuit Simulation](simulation.md).
