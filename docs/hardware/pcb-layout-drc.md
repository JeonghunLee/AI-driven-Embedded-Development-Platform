# PCB Layout Verification (DRC)

<br/>

!!! abstract "PCB Layout Verification (DRC)"
    The **Design Rule Check** of KiCad finds mistakes in the layout. After it, Gerbv looks at what the factory really gets, and the checked files can be [ordered](#order-the-board).
    [Hardware Verification](overview.md) · [Schematic](schematic-erc.md) · [Board Inspection](board-inspection.md)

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

!!! info "PCB layout verification: what the picture shows"
    First the layout must have the same parts and connections as the circuit diagram. Then its rules are checked, and at last the files that are made from it.

## Tests

<br/>

<!-- tests:DRC -->

| DV_ID | What it checks | Interface and Tool | Fixture | mock | hil |
|---|---|---|---|---|---|
| `DV-DRC-001` | DRC with KiCad: the layout has no mistake; two tracks that are too close and a missing track are found | KiCad, ngspice, Gerbv | `FIXTURE-025` | **Yes** | Not needed |
| `DV-DRC-002` | Compare the layout with the circuit diagram: a changed value, a forgotten part, and a wrong connection are found; list the parts to buy | KiCad, ngspice, Gerbv | `FIXTURE-025` | **Yes** | Not needed |
| `DV-DRC-003` | Read the files for the factory with Gerbv: every layer, the size of the board, and copper near the edge | ngspice, Gerbv | `FIXTURE-024` | **Yes** | Not needed |
| `DV-DRC-004` | Compare the holes with the copper on both sides, and find a drill file that is moved by 0.5 mm | ngspice, Gerbv | `FIXTURE-024` | **Yes** | Not needed |
| `DV-DRC-005` | Make the files for the factory with KiCad, and check them with Gerbv: all layers, size, and holes | KiCad, ngspice, Gerbv | `FIXTURE-025` | **Yes** | Not needed |
| `DV-DRC-006` | Check the import of KiCad with the reference board of TI for the AM62A7: every connection is the same as in the list of TI | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-007` | Take a block out of the reference board of TI for the AM62A7: HDMI goes, and the rest stays as it is | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-008` | Measure the fast tracks of the reference board of TI for the AM62A7: LPDDR4, USB, camera, and HDMI | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-009` | Compare the list of parts of the TI board for the AM62A7 with its layout, and make the list for the own board without HDMI | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-010` | DRC with KiCad for the own board made from the TI board for the AM62A7: no track, via, or pad is too close to another; a mistake in an LPDDR4 track is found | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-011` | Make the files for the factory from the TI board for the AM62A7 with 12 layers: every hole is where TI has it, and lies on copper | KiCad, Cross Section, ngspice | `FIXTURE-039` | **Yes** | Not needed |
| `DV-DRC-012` | Check the import of KiCad with the board of Espressif for the ESP32-S3: every connection and every hole is the same as in its own files | KiCad, ngspice | `FIXTURE-040` | **Yes** | Not needed |
| `DV-DRC-013` | Take the USB-UART chip and its port out of the ESP32-S3 board: the rest stays as it is, and the list of parts fits | KiCad, ngspice | `FIXTURE-040` | **Yes** | Not needed |
| `DV-DRC-014` | DRC and the files for the factory for the own ESP32-S3 board: nothing is too close, a mistake in a USB track is found, and no hole is new | KiCad, ngspice | `FIXTURE-040` | **Yes** | Not needed |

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

With `--exit-code-violations`, a broken rule fails the step. The circuit diagram of the example is in [Schematic](schematic-erc.md#kicad).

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

!!! danger "Gerbv: it reports success even for a broken file"
    It ends with 0 if a file is missing or cannot be read. The tests therefore read its messages. Do the same in your own script.

| Test | Finds |
|---|---|
| `DV-DRC-003` | A layer that is missing or broken, a wrong size, and copper too close to the edge |
| `DV-DRC-004` | Holes that do not fit on the copper. It measures the copper around each hole, exact to 0.05 mm |

## Reference Board of TI

<br/>

The small examples show how a tool works. Whether its result is **right for a real board** shows a board that already works: **SK-AM62A-LP**, the starter kit of TI for the **AM62A7**, with 12 layers and LPDDR4. TI publishes its layout, its layers, and the impedance of its tracks. The board itself is known to be good. It has two uses: it checks **our tools**, and it is the **start of an own board**, see [Start an Own Board](#start-an-own-board). The pipeline `PL-AM62A7_Custom-DV-MULTI-Design-001` goes the whole way:

```mermaid
flowchart LR
    TI["HW-PCB-AM62A7-001 <br/> board of TI"] --> WORK
    subgraph WORK["Steps"]
        direction TB
        C["Circuit <br/> import, circuit"] --> L["Own layout <br/> own-board, parts, layout"]
        L --> S["Signals <br/> tracks, signal"]
        S --> F["Factory <br/> 12 layers, 4010 holes"]
    end
    WORK --> OWN["HW-PCB-AM62A7-CUSTOM-001 <br/> own board"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class TI entry
    class C,L,S,F mcp
    class OWN focus
    style WORK fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

!!! info "TI reference board: what the picture shows"
    | In the picture | Meaning |
    |---|---|
    | **Blue** | The board as TI publishes it |
    | **Violet** | The eight steps of the pipeline, in this order. A step that fails ends the run. The table below has their `DV_ID`s |
    | **Green** | The own board without HDMI: 47 parts less, and everything else as good as before |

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

??? question "PCB blocks: why not simply delete the parts?"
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

!!! warning "Circuit diagram: what it does not do"
    - The **circuit diagram** cannot be changed: TI has it only for OrCAD and as PDF, and KiCad opens neither. Draw the blocks that you keep again in KiCad. Only the layout can be changed directly.
    - 28 of 1482 parts, mostly capacitors of supplies, could not be given to a page. The report lists them: look at them yourself.
    - The DRC does not look at the **copper areas**: the import gives them other distances than TI did. Fill them again in KiCad and check them there. The lines that ended at HDMI are not checked either.
    - The length of the vias and of the wires inside the chips is not included.
    - The names of the tracks in `GROUPS` belong to this board. Another board needs its own.

!!! warning "TI files: do not publish them"
    `lnxdev-cli install boards` downloads the design of the AM62A7 from TI into `~/workspace/target_reference/AM62A7` of your server, with its source in `SOURCE.txt`. The [checklist](../tool-installation.md#the-checklist) shows whether it is there, as `AM62A7 design`. The files belong to TI and are not in this repository.

These designs were opened with `kicad-cli pcb import` or with KiCad on this server:

| Processor of TI | Board | Where the design comes from | Format | License |
|---|---|---|---|---|
| **AM62A7** | SK-AM62A-LP | [Processor](https://www.ti.com/product/AM62A7), [page of the board](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) | Allegro | Terms of TI |
| **TDA4VM** | BeagleBone AI-64 | [beagleboard/beaglebone-ai-64](https://github.com/beagleboard/beaglebone-ai-64) | Allegro | CC-BY-4.0 |
| **AM625** | BeaglePlay | [beagleboard/beagleplay](https://github.com/beagleboard/beagleplay) | Altium | CC-BY-4.0 |
| **AM6232** | PocketBeagle 2, moved to KiCad | [mwelling/pocketbeagle2-kicad](https://github.com/mwelling/pocketbeagle2-kicad); [original](https://openbeagle.org/pocketbeagle/pocketbeagle-2) | KiCad, also the circuit diagram | Not stated in this repository |

## Board with an ESP32-S3

<br/>

The same way with a small board: the **ESP32-S3-DevKitC-1** of Espressif, with 2 layers and 48 parts. It has two USB ports. One of them needs the USB-UART chip CP2102N, and the other one leads directly to the ESP32-S3, which has a USB controller of its own for the firmware, the console, and JTAG. **So the own board has only this one.**

```mermaid
flowchart LR
    E["HW-PCB-ESP32S3-001 <br/> board of Espressif <br/> 48 places"] --> WORK
    subgraph WORK["Steps"]
        direction TB
        I["import <br/> pins and holes"] --> C["circuit <br/> rules of Espressif"]
        C --> O["own-board <br/> 21 parts less"]
        O --> R["reset <br/> after the supply"]
        R --> F["factory <br/> DRC, files"]
    end
    WORK --> OWN["HW-PCB-ESP32S3-CUSTOM-001 <br/> own board"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class E entry
    class I,C,O,R,F mcp
    class OWN focus
    style WORK fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

!!! info "ESP32-S3 board: what the picture shows"
    | In the picture | Meaning |
    |---|---|
    | **Blue** | The board as Espressif publishes it, version 1.1 |
    | **Violet** | The five steps of the pipeline `PL-ESP32_S3_Custom-DV-MULTI-Design-001`, in this order |
    | **Green** | The own board: one USB port, and 25 mounted parts instead of 44 |

??? question "C15: why it must be mounted on your board"
    Both USB ports share the capacitor `C3` at their 5 V, and it belongs to the port that goes away. Espressif has left a second place, `C15`, empty beside the other port. The own board needs the capacitor there. Without it, `DV-ERC-003` fails.

!!! note "PADS import: what it does not bring along"
    KiCad 10 leaves out the edge of the board when it reads a file of PADS. `boards.py` takes it from the same file. The test compares the result with the drill file that Espressif has given to its factory.

| Test | What it shows |
|---|---|
| `DV-DRC-012` | KiCad reads the layout of another program (PADS): all 203 pins and all 309 holes are as in the files of Espressif |
| `DV-ERC-003` | Reset, supply, start pins, and USB follow the rules of Espressif, on both boards. Six mistakes that were made on purpose are found |
| `DV-DRC-013` | The second port goes with 21 parts, everything else stays, and the list of parts fits |
| `DV-SIM-012` | The chip starts 13 ms after its supply is ready; at least 0.05 ms are needed |
| `DV-DRC-014` | DRC with the smallest values of the board of Espressif: no mistake, and a detour in a USB track is found |

!!! example "Screen: the reset pin when the supply starts"
    The picture of `DV-SIM-012`.

    ![Voltage at the reset pin: with the capacitor it rises slowly, without it at once](../imgs/pcb_reset_start.svg)

    | On the screen | Meaning |
    |---|---|
    | **With R5 and C6** | The pin rises slowly. The chip starts when it reaches about 2.5 V, long after the supply is ready |
    | **Without C6** | The pin rises with the supply, so the chip starts too early. Such a board starts only sometimes |

!!! warning "Copper areas: they are not checked"
    - **Copper areas:** the import gives them other distances. Fill them again in the window of KiCad, and look at the result.
    - **The antenna:** keep the free space around it as on the board of Espressif.
    - **The way through the factory:** nothing was ordered or built.

!!! quote "Source files: what they are and where they are"
    | What | Where |
    |---|---|
    | Board and its circuit diagram | [User guide of the ESP32-S3-DevKitC-1 v1.1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html) |
    | Layout, drill file, and list of parts | [Reference design](https://documentation.espressif.com/ESP32-S3-DevKitC-1_Reference_Design.zip) |
    | Rules for the circuit | [Hardware Design Guidelines of the ESP32-S3](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/index.html) |

    The files belong to Espressif. They are only on the server and not in this repository.

```bash
cd ~/workspace/mcp/pytest/test_tools
pcb-python board_design.py --board ESP32-S3 blocks
pcb-python board_design.py --board ESP32-S3 remove "USB TO UART" "AUTO PROGRAM" --layout ~/own-s3.kicad_pcb
```

## Order the Board

<br/>

**Written, but not tried with the real manufacturer yet**: PCBWay has to give you a key first. The way up to the files for the manufacturer works, see `DV-DRC-005`. A PCB can be ordered online, and some manufacturers let a program do a part of it. So the way from the design to the order can be one [pipeline](../tools/pipeline-runner.md):

```mermaid
flowchart LR
    subgraph DESIGN["Your design"]
        direction TB
        K["KiCad <br/> ERC, DRC"] --> E["Export <br/> Gerber, drill, parts"] --> C["CHECK <br/> DV tests"]
    end
    subgraph SHOP["Manufacturer"]
        direction TB
        Q["Price"] --> CART["Shopping cart"]
    end
    DESIGN -->|passed| SHOP
    SHOP --> YOU["YOU <br/> check and pay"]
    YOU --> ST["State of the production"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class K entry
    class E,C,Q,CART mcp
    class YOU focus
    class ST result
    style DESIGN fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style SHOP fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Gerber files** | One drawing for each layer of the board; the manufacturer works from them |
    | **API** | A website for programs instead of people |
    | **Key** | The password of a program. Who has it can order in your name |
    | **HASL**, **Immersion gold** | Surface of the pads: tin, or gold for very small parts |

??? question "Board order: why it matters"
    | Reason | Example |
    |---|---|
    | **Nobody types the size again** | It is read from the same files that are ordered |
    | **The price is known during the design** | A smaller hole or a fourth layer can cost several times as much |
    | **Order only checked files** | The pipeline stops when a test fails, but `cart` does not look at the results. Check them yourself first |

### Order with PCBWay

The command `lnxdev-cli pcb-order` does one step at a time:

```bash
lnxdev-cli pcb-order look  board.zip
lnxdev-cli pcb-order price board.zip --quantity 5 --city Seoul --postal-code 04524
lnxdev-cli pcb-order cart  board.zip --quantity 5 --days 3 --approved
lnxdev-cli pcb-order state W0002AS1
```

| Step | What it does | What leaves the server |
|---|---|---|
| `look` | Reads size, layers, and the smallest hole from the files | **Nothing** |
| `price` | Asks for the price of each production time, and of the shipping | Size, options, country, city, postal code, and the carrier; **not the design**. No hole may be smaller than 0.15 mm, as for `cart` |
| `cart` | Puts the board into the shopping cart | **The design.** Only with `--approved`, after a person has allowed it |
| `state` | Shows which steps of the production are finished | The order number |
| Pay | **Not possible with this command** | You do it on the website |

Give `cart` the same options for the board as `price`:

<!-- --8<-- [start:order-options] -->
| Option | Default | Values |
|---|---|---|
| `--size` | Read from the files | `WIDTHxLENGTH` in mm, needed only if the outline has arcs |
| `--quantity` | `5` | 5, 10, 15, 20, 25, 30, 40, 50, 75, 100, 125, 150, 200, then in steps of 50 to 500, and of 100 to 1000 |
| `--thickness` | `1.6` | 0.4, 0.6, 0.8, 1.0, 1.2, 1.6, or 2.0 mm |
| `--track` | `6` | Smallest track and distance: 3, 4, 5, 6, or 8 mil; 6 mil are 0.15 mm |
| `--color` | `Green` | Red, Yellow, Blue, White, Black, Purple, Matt black, Matt green |
| `--finish` | `HASL lead free` | Surface of the pads: HASL with lead, Immersion gold, OSP |
<!-- --8<-- [end:order-options] -->

Only `price` needs the address, for the shipping:

<!-- --8<-- [start:order-address] -->
| Option | Default | Values |
|---|---|---|
| `--city`, `--postal-code` | None, required | Where it is sent to |
| `--country`, `--country-name` | `KR`, `Korea, South` | Two letters, and the name |
| `--carrier` | `dhl` | sf-express, ems, e-packet, china-post, fedex, standard |
<!-- --8<-- [end:order-address] -->

`cart` also needs `--days`, the days of production from the answer to `price`. The API does not name the currency of its prices, so check it in the shopping cart. If `cart` ends with an error, look there before you try again: the board can be there already.

!!! tip "PCBWay API: get a key"
    1. Register at [PCBWay](https://www.pcbway.com/), then ask for access to the API at the address on [its page](https://www.pcbway.com/api_cooperation.html). PCBWay decides who gets it.
    2. Write the key into a file that only you can read:

    ```bash
    install -m 600 /dev/null ~/.config/lnxdev-mcp/pcbway-key
    nano ~/.config/lnxdev-mcp/pcbway-key
    ```

    Never put the key into a project, an issue, or a chat.

| What was tried | Result |
|---|---|
| Files of KiCad and of the example | **Read correctly** |
| All steps with an imitated manufacturer | **Passed** in the tests of this server |
| The real PCBWay | Not yet, a key is needed |

### Manufacturers

<br/>

??? question "PCBWay: why only this manufacturer"
    | Manufacturer | Reason |
    |---|---|
    | JLCPCB | It has an [API](https://api.jlcpcb.com/), but only for accounts that have applied for it. It can be added when you have one |
    | Aisler | No public API. Its [plugin for KiCad](https://github.com/AislerHQ/PushForKiCad) uploads to an address that is not documented, so it can change at any time, and it cannot be tested without sending a design |

| Manufacturer | Connection | What a program can do | Access |
|---|---|---|---|
| **PCBWay**, used here | [API for partners](https://api-partner.pcbway.com/) | Its API has price, shopping cart, cancel, payment, and state of the production. `lnxdev-cli pcb-order` uses only price, shopping cart, and state | Ask PCBWay for it |
| **Any other**, such as JLCPCB or Aisler | [By hand](#order-from-another-manufacturer) on its website | Makes and checks the files. You upload them | Your account there |

### Order from Another Manufacturer

!!! danger "Board order: a program never pays"
    An order costs money and cannot be taken back once the production has started. The pipeline stops at the shopping cart, and a person checks the price, the files, and the address. The keys of the API stay on the server.

!!! warning "Design upload: it gives your design to another company"
    Check first whether you may do this, for example with a design of your employer.

The files are the same for every manufacturer, so only the upload is by hand:

1. Check the design and make the files: `run_pipeline("PL-AM62A7_Custom-DV-MULTI-Design-001")` for the board of TI, `PL-ESP32_S3_Custom-DV-MULTI-Design-001` for the one of Espressif, or for your own board the steps of this page.
2. Look once more at size, layers, and holes. This sends nothing: `lnxdev-cli pcb-order look board.zip`
3. Upload the `.zip` on the website, and compare the size and the number of layers there with step 2.

!!! success "Next"
    Calculate how the circuit behaves: [Circuit Simulation](circuit-simulation.md).
