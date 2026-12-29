# Order and Finished Board

<br/>

!!! abstract "Order and Finished Board"
    What comes after the [verification](overview.md): order the board, and compare the finished one with its design.
    [PCB Layout](pcb-layout-drc.md) · [Hardware Results](../tests/hardware-results.md)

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

!!! question "Why is this important"
    | Reason | Example |
    |---|---|
    | **Nobody types the size again** | It is read from the same files that are ordered |
    | **The price is known during the design** | A smaller hole or a fourth layer can cost several times as much |
    | **Only checked files are ordered** | The pipeline stops when a test fails |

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
| `price` | Asks for the price of each production time, and of the shipping | Size, options, city, and postal code; **not the design** |
| `cart` | Puts the board into the shopping cart | **The design.** Only with `--approved`, after a person has allowed it |
| `state` | Shows which steps of the production are finished | The order number |
| Pay | **Not possible with this command** | You do it on the website |

Give `cart` the same options for the board as `price`:

| Option | Default | Values |
|---|---|---|
| `--size` | Read from the files | `WIDTHxLENGTH` in mm, only for a board with a round outline |
| `--quantity` | `5` | 5, 10, 15, up to 1000 |
| `--thickness` | `1.6` | 0.4 to 2.0 mm |
| `--track` | `6` | Smallest track and distance: 3, 4, 5, 6, or 8 mil; 6 mil are 0.15 mm |
| `--color` | `Green` | Red, Yellow, Blue, White, Black, Purple, Matt black, Matt green |
| `--finish` | `HASL lead free` | Surface of the pads: HASL with lead, Immersion gold, OSP |

Only `price` needs the address, for the shipping:

| Option | Default | Values |
|---|---|---|
| `--city`, `--postal-code` | None, required | Where it is sent to |
| `--country`, `--country-name` | `KR`, `Korea, South` | Two letters, and the name |
| `--carrier` | `dhl` | sf-express, ems, e-packet, china-post, fedex, standard |

`cart` also needs `--days`, the days of production from the answer to `price`. The API does not name the currency of its prices, so check it in the shopping cart.

!!! tip "Get a key"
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

| Manufacturer | Connection | What a program can do | Access |
|---|---|---|---|
| **PCBWay**, used here | [API for partners](https://api-partner.pcbway.com/) | Its API has price, shopping cart, cancel, payment, and state of the production. `lnxdev-cli pcb-order` uses only price, shopping cart, and state | Ask PCBWay for it |
| **Any other**, such as JLCPCB or Aisler | [By hand](#order-from-another-manufacturer) on its website | Makes and checks the files. You upload them | Your account there |

!!! question "Why only PCBWay"
    | Manufacturer | Reason |
    |---|---|
    | JLCPCB | It has an [API](https://api.jlcpcb.com/), but only for accounts that have applied for it. It can be added when you have one |
    | Aisler | No public API. Its [plugin for KiCad](https://github.com/AislerHQ/PushForKiCad) uploads to an address that is not documented, so it can change at any time, and it cannot be tested without sending a design |

### Order from Another Manufacturer

The files are the same for every manufacturer, so only the upload is by hand:

1. Check the design and make the files: `run_pipeline("PL-PCB-AM62A7")` for the board of TI, `PL-PCB-ESP32S3` for the one of Espressif, or for your own board the steps of [PCB Layout](pcb-layout-drc.md).
2. Look once more at size, layers, and holes. This sends nothing: `lnxdev-cli pcb-order look board.zip`
3. Upload the `.zip` on the website, and compare the size and the number of layers there with step 2.

!!! danger "A program never pays"
    An order costs money and cannot be taken back once the production has started. The pipeline stops at the shopping cart, and a person checks the price, the files, and the address. The keys of the API stay on the server.

!!! warning "An upload gives your design to another company"
    Check first whether you may do this, for example with a design of your employer.

## Finished Board

<br/>

Measure the real board, and compare it with the design.

### Thermal Camera

For the **heat inspection of a PCB**: it shows the temperature of the whole board in one picture, without touching it.

!!! abstract "Terms"
    - **PCB**: the printed circuit board with all its parts.
    - **Hot spot**: a small place that is much warmer than its surroundings.
    - **Thermal image**: a picture in which each pixel is a temperature.

!!! question "Why is this important"
    A part can get too hot while all functions still work. Then every other test passes, and the board fails later. A sensor inside the processor sees only the processor, but the camera also sees the regulators, the connectors, and the PCB itself.

| Question of the inspection | Possible cause | Test |
|---|---|---|
| Is a place much warmer than the board? | Short circuit, bad solder joint, wrong or damaged part | `CT-THERMAL-003` |
| Does a part exceed its limit under load? | Missing heat sink, regulator with too much load | `CT-THERMAL-002` |
| What warms up when the load starts? | Shows which part uses the power | `CT-THERMAL-004` |
| How hot will it get in the end? | Too little cooling, seen after the first minute | `CT-THERMAL-005` |

The camera shows **where** it is hot, not why. Measure the voltage and current there next, for example with [Digilent](../test-framework/test-equipment.md#digilent). To analyze your own images, see [Thermal Images](../tools/sub-mcp.md#thermal-images-of-the-target-board).

#### Thermal Camera Tests

<!-- tests:THERMAL -->

| CT_ID | What it checks | Fixture | mock | hil |
|---|---|---|---|---|
| `CT-THERMAL-001` | Take a thermal image of the board and check its range | - | **Yes** | Not yet |
| `CT-THERMAL-002` | Check the temperature of each part of the board under load | - | **Yes** | Not yet |
| `CT-THERMAL-003` | Find the places that are much warmer than the board | - | **Yes** | Not yet |
| `CT-THERMAL-004` | Compare the board before and under load, and find what warms up | - | **Yes** | Not yet |
| `CT-THERMAL-005` | Predict the final temperature of the processor from its warm-up | - | **Yes** | Not yet |

<!-- /tests:THERMAL -->

### Python for PCB Data

Python connects the programs above:

| Task | How |
|---|---|
| **Name the part at a hot spot** | `lnxdev-cli thermal load.csv -b board.kicad_pcb` reads the places of the parts from the layout, see [Name the Hot Part](../tools/sub-mcp.md#name-the-hot-part) |
| Compare a simulation with a formula or a second program | The tests [`DV-*`](overview.md#kinds-of-verification), for example ngspice with Xyce |
| Report | Every test writes its values and pictures into the [report](../tools/pipeline-runner.md#reports) |

!!! note "Tried with"
    The filter board of our tests, and the reference board of TI with 649 parts on its upper side, which takes 9 seconds to read. No image of a real thermal camera was used yet.

### Test the Board

The functions of the finished board are tested with [pytest and real instruments](../test-framework/test-equipment.md#bench), `CT-*` with `hil`. With [`hw_ids`](overview.md#connect-it-with-a-real-board) in `devices.toml`, these results belong to the designs in this board.

!!! success "Next"
    Measure the finished board: [Hardware Analysis](../analysis/hardware-analysis.md).
