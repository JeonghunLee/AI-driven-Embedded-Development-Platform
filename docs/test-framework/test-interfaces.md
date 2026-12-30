# Test Interfaces

<br/>

!!! abstract "Test Interfaces"
    The connection to the **target board**: a test sends data through it and reads the answer.
    The same test works with an imitated board (`mock`) and a real one (`hil`), if it has both: some have only `mock`. [Fixtures](fixtures.md) connect it.

```mermaid
flowchart LR
    TEST["Test case"] --> FIX["Fixture"]
    FIX --> IF["TEST INTERFACE <br/> USB-UART, USB-JTAG, <br/> SWD, Ethernet, USB, <br/> Wi-Fi, SPI, I2C, <br/> MDIO, GPIO, FIFO"]
    IF <-->|write, read| DUT["TARGET BOARD <br/> mock or real"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class TEST,FIX entry
    class IF focus
    class DUT target
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Test interface** | The connection through which a test talks to the board |
    | mock or real | The test does not notice the difference |

## Common Contract

<br/>

Every interface in `test_interfaces/` has the same methods, from `TestInterface` in `test_interfaces/base.py`. So a test does not know which one it uses.

| Method | Does |
|---|---|
| `connect()`, `disconnect()` | Open and close the connection. The fixture calls them |
| **`write(data)`** | Send bytes, and return how many |
| **`read(size=-1)`** | Return the received bytes. The UART of a real board waits up to 3 seconds for `size` bytes and can return fewer, without the ticks of the example firmware |
| `execute(command)` | Send a text and read the answer |

## All Interfaces

<br/>

!!! info "Ethernet: one connection, several names"
    In the source and in the names of the tests, Ethernet is `network`: `test_interfaces/network/` and `CT-NETWORK-*`.

Each kind of connection to a board, also those that are not ready yet:

| Interface | Used for | Tests | `mock` | `hil` with a real board |
|---|---|---|---|---|
| **[USB-UART](#usb-uart-of-the-target-board)** | Console and log of the board | `CT-UART-*` | **Yes** | **Yes**: echo, ticks, and start of an ESP32 |
| **[USB-JTAG](#usb-jtag-of-the-target-board)** | Chip number, processor, and RAM. Flash and debug go through [OpenOCD](../development/serial-gdb-crash.md#openocd) | `CT-JTAG-*` | **Yes** | **Yes**, with an ESP32 |
| **SWD** | The same for an ARM processor, with two wires | None; the steps `flash` and `--gdb` use it through [OpenOCD](../development/serial-gdb-crash.md#openocd) | - | Ready, but **not tried**: needs a Cortex-M board and a debug probe |
| **Ethernet** | SSH, packets, and speed of a board with Linux | `CT-NETWORK-*`, `CT-GATEWAY-001` | **Yes** | `CT-NETWORK-002` is ready, but **not tried**: needs a board with Linux. The settings for one are in `mcp/configs/examples/BD-Linux/` |
| **USB** | Transfer data with a USB port of the board | `CT-USB-001`, `CT-BRIDGE-001` | **Yes** | Not yet: needs a board with USB |
| **Wi-Fi** | Radio of the board, asked through its UART or heard by the sniffer | `CT-ESP32-002`, [`CT-SNIFFER-*`](test-equipment.md#wi-fi-sniffer) | **Yes** | **Yes**, with an ESP32 |
| **[SPI, I2C, GPIO](#ftdi)** | Chips and pins of the board | `CT-SPI-001`, `CT-I2C-001`, `CT-GPIO-001` | **Yes** | Ready, but **not tried**: needs an FTDI adapter that is wired to them. Also the steps [`--spi` and `--i2c`](../tools/pipeline-runner.md#send-on-spi-and-i2c), not tried either |
| **[MDIO](#mdio-ethernet-phy)** | Ethernet PHY of the board: number, link, and speed | `CT-MDIO-001` | **Yes** | Ready, but **not tried**: needs the same |
| **[FIFO](#ftdi-extension-fifo-cpld-and-fpga)** | **FTDI Extension**: fast data between the PC and a CPLD or FPGA with your own logic | `CT-FIFO-001` | **Yes** | Ready, but **not tried**: needs an FPGA board |
| **[HDMI](#hdmi)** | Picture that the board shows | **Planned** | **Planned** | **Planned**: needs a board with HDMI and a capture device |

### FTDI

**One FTDI adapter is several interfaces.** The Linux PC is the USB host, the adapter is the USB device, and its pins go to the board:

```mermaid
flowchart LR
    PC["LINUX PC <br/> USB host"] <-->|USB| FTDI["FTDI ADAPTER <br/> USB device"]
    subgraph PINS["One at a time"]
        UART["UART"]
        JTAG["JTAG"]
        SPI["SPI"]
        I2C["I2C"]
        MDIO["MDIO"]
        GPIO["GPIO"]
        FIFO["FIFO"]
    end
    FTDI --> UART & JTAG & SPI & I2C & MDIO & GPIO & FIFO
    UART --> CON["Console"]
    JTAG --> CPU["Processor"]
    SPI --> MEM["Flash memory"]
    I2C --> SENS["Sensor, EEPROM"]
    MDIO --> PHY["Ethernet PHY"]
    GPIO --> PIN["Single pins"]
    FIFO --> FPGA["FTDI Extension: <br/> CPLD, FPGA"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef works fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef ready fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class PC entry
    class FTDI focus
    class UART,JTAG works
    class SPI,I2C,MDIO,GPIO,FIFO ready
    class CON,CPU,MEM,SENS,PHY,PIN,FPGA target
    style PINS fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | Color | Meaning |
    |---|---|
    | Gray box | Each channel of the chip does one of these functions at a time |
    | **Green** | Works today with a real board, through the ESP-Prog |
    | **Purple** | The code is ready and checked with `mock`, but **not tried** with a real board: the adapter needs wires to it |
    | Pink | What is at the other end, on the board |

**What the chip can do is not what you can use now.** The wires decide: the ESP-Prog, which is connected today, has wires only for JTAG and UART.

| Interface | Pins of the channel | Test with a board | With the ESP-Prog today | What you need for it |
|---|---|---|---|---|
| **UART** | TXD, RXD | `CT-UART-*` | **Yes**, channel B | - |
| **JTAG** | TCK, TDI, TDO, TMS | `CT-JTAG-*` | **Yes**, channel A | - |
| **SPI** | SCK, MOSI, MISO, CS | `CT-SPI-001` | No | An adapter with free pins, and wires to a flash memory |
| **I2C** | SCL, SDA | `CT-I2C-001` | No | The same, and pull-up resistors on both lines |
| **[MDIO](#mdio-ethernet-phy)** | MDC, MDIO | `CT-MDIO-001` | No | The same, and a pull-up resistor on MDIO |
| **GPIO** | Every free pin | `CT-GPIO-001` | No | An adapter with free pins |
| **[FIFO](#ftdi-extension-fifo-cpld-and-fpga)** | 8 data lines and 4 control lines | `CT-FIFO-001` | No | An FT2232H or FT232H of its own, whose EEPROM is set to FIFO, and an FPGA |

Tell the server what you have wired, with **one** function for the channel. This is also the permission to use its pins, so `allow_outputs` can stay `false`. Only driving a GPIO pin needs it, because nobody knows what is connected there.

```toml title="~/workspace/mcp/configs/test_equipments.ft2232.toml"
[equipment.ft2232.channels]
A = ["spi"]      # or jtag, i2c, mdio, gpio, fifo
B = ["uart"]
```

!!! danger "FT2232H pins: check the voltage before connecting wires"
    The pins of an FT2232H have 3.3 V. Many Ethernet PHYs and processors use 1.8 V or 2.5 V: put a level shifter between them.

If no channel is set for a test, it does not run, and says why:

```text
NOT RUN CT-SPI-001: ft2232 needs one channel for spi alone, such as A = ["spi"] in [equipment.ft2232.channels]. Now: A = jtag, B = uart.
```

The tests `CT-FTDI-012` to `018` check the same functions in the adapter itself, without a board: see [What the Tests Show](test-equipment.md#what-the-tests-show). Which chip has which channels is in [Chips](test-equipment.md#chips), and the pin numbers are in [Pins](test-equipment.md#pins).

### MDIO: Ethernet PHY

An Ethernet PHY is the chip between the processor and the network cable. MDIO is its management bus: two wires, on which up to 32 PHYs answer with their address.

| `CT-MDIO-001` | Shows |
|---|---|
| Asks all 32 addresses | Whether a PHY answers at all: supply, reset, and address are right |
| Reads its number 10 times | Maker and model, and whether the bus is reliable |
| Reads link and speed | Whether the cable works, and what both ends agreed on, such as `1000 Mbit/s full duplex` |

It only reads. No link is no failure, because the cable can be missing.

!!! warning "MDIO bus: only one master"
    The processor of the board normally uses MDIO itself. Keep it in reset during the test, or ask Linux on the board instead, with `ethtool` or `mdio-tools`.

!!! note "Real PHY: not tried with one yet"
    `mock` simulates a PHY bit by bit at its two pins, so the real code makes every bit. The bus uses the frames of IEEE 802.3 clause 22, as PHYs up to 1000 Mbit/s do. Clause 45 of faster PHYs is not supported.

### FTDI Extension: FIFO, CPLD, and FPGA

!!! abstract "FTDI Extension"
    **A CPLD or an FPGA that uses the FTDI chip through its FIFO is called an FTDI Extension.** The FTDI chip stays the way to the server, and your logic adds what the chip cannot do.

    | Part | Role | Explained in |
    |---|---|---|
    | **FTDI chip** | USB on one side, the FIFO on the other | [FTDI](#ftdi), [Chips and pins](test-equipment.md#ftdi) |
    | **FIFO** | The connection between both: pins, speed, settings | [FIFO of the FT2232H](test-equipment.md#fifo-of-the-ft2232h) |
    | **CPLD** or **FPGA** | The extension itself: your logic. A CPLD is small and simple, an FPGA large and with memory | [CPLD or FPGA](#cpld-or-fpga), [FPGA](test-equipment.md#fpga), [Simulation](../hardware/rtl-verification.md) |

**The other interfaces talk to a chip that exists. The FIFO talks to a CPLD or an FPGA, so you decide what is at the other end.** UART, SPI, I2C, and MDIO are fixed in the FTDI chip. What it cannot do, such as a camera, a parallel bus, or 16 signals at the same moment, is built in this logic, and the FIFO brings it to the server.

```mermaid
flowchart LR
    PC["LINUX PC <br/> pytest, pipeline"] <-->|USB| FTDI["FTDI <br/> FIFO"]
    FTDI <-->|"8 bits at once"| FPGA["FTDI EXTENSION <br/> your logic in a <br/> CPLD or FPGA"]
    FPGA --> A["Logic analyzer"]
    FPGA --> B["Camera, video"]
    FPGA --> C["ADC, DAC, radio"]
    FPGA --> D["Memory, bus"]
    A & B & C & D --> DUT["TARGET BOARD"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef ready fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class PC entry
    class FPGA focus
    class FTDI,A,B,C,D ready
    class DUT target
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **FIFO** | A queue in the FTDI chip: the byte that comes in first also goes out first. It brings data from USB to eight pins, and back |
    | **CPLD or FPGA** | The FTDI Extension. Its logic decides which instrument or interface it is |
    | Logic analyzer, camera, ... | Examples, most of them for an FPGA. Another image in it makes another one of them, with the same wires to the server |

| Role | Without the FIFO | With the FTDI Extension |
|---|---|---|
| **New interface** | Only what the FTDI chip has | Each protocol that you can write as logic, such as a parallel bus |
| **New instrument** | Buy one, such as a Saleae | An FPGA samples the signals of the board itself |
| **Speed** | SPI at most 30 Mbit/s, UART 12 Mbaud | Up to 40 MB/s, about ten times SPI |
| **Exact time** | Python and USB: about a millisecond | The clock of the CPLD or FPGA: nanoseconds. It answers the board itself, and the server only gets the result |

!!! warning "FTDI extension: not on Server-JH today"
    The ESP-Prog has no wires for it, and USB in WSL reaches only about 0.3 MB/s. This is the preparation for a later extension.

| Step of the extension | State |
|---|---|
| Send and receive through the asynchronous FIFO, `CT-FIFO-001` | **Ready**, checked with `mock` |
| Logic for the FPGA: send back, counter, multiplier, record signals, `DV-RTL-002` to `005` | **Works** in the [simulation](../hardware/rtl-verification.md), for the synchronous FIFO |
| The faster synchronous FIFO with a real adapter | **Planned** |
| A real CPLD or FPGA, and an instrument of your own in it | **Planned**: needs an adapter for it, a board with this chip, and a server with Linux itself |

How a FIFO works, its pins, and the speed of each chip: [FIFO of the FT2232H](test-equipment.md#fifo-of-the-ft2232h).

#### Inside the CPLD or FPGA

**One block receives the commands of the test, and the other blocks do the work at the pins of the board.** You take only the blocks that you need:

```mermaid
---
config:
  flowchart:
    rankSpacing: 35
    nodeSpacing: 30
---
flowchart TD
    PC["LINUX, Python, pytest"] <--> FTDI["FTDI: USB to FIFO"]
    FTDI <--> LOGIC
    subgraph LOGIC["CPLD or FPGA"]
        direction TB
        CTRL["Command Controller"]
        CTRL ~~~ A1["SPI"] & A2["I2C"] & A3["MDIO"]
        A1 ~~~ B1["UART"] ~~~ C1["Capture"]
        A2 ~~~ B2["GPIO"] ~~~ C2["Bus emulation"]
        A3 ~~~ B3["PWM"] ~~~ C3["Trigger"]
    end
    LOGIC <--> DUT["TARGET BOARD"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef native fill:#0c857933,stroke:#0c8579,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class PC entry
    class CTRL focus
    class FTDI mcp
    class A1,A2,A3,B1,B2,B3,C1,C2,C3 native
    class A1,A2,A3,B1,B2,B3,C1,C2,C3 same
    class PC,FTDI,CTRL,DUT wide
    class DUT target
    style LOGIC fill:#0c857911,stroke:#0c8579,stroke-width:3px
```

!!! note "CPLD or FPGA logic: what exists"
    The logic for a PWM (`DV-RTL-001`) and for recording signals (`DV-RTL-005`) works in the [simulation](../hardware/rtl-verification.md). The command controller and the other blocks are **Planned**.

The blocks differ in how much logic and memory they need, and this decides about the chip:

| Block | What it does | CPLD | FPGA |
|---|---|---|---|
| **Command controller** | Reads a command from the FIFO, starts a block, and sends the answer back | Yes, a small one | Yes |
| **SPI, I2C, MDIO, UART** | More buses at the same time than the FTDI chip has | A few | Many |
| **GPIO**, **PWM** | Many pins that change at the same moment, and exact pulses | Yes | Yes |
| **Trigger** | Waits for an event at the pins, and answers within nanoseconds | Yes | Yes |
| **Capture** | Records the signals of the board | Only straight into the FIFO: it has hardly any memory | Yes, first into its own memory, then slowly to the server |
| **Bus emulation** | Plays a chip that the board expects, such as a sensor or a memory | A few registers | Yes, also with much data |

#### CPLD or FPGA

Both are chips with your own logic, and the source is written in the same language, Verilog or VHDL. **Take a CPLD for a few simple blocks, and an FPGA for recording, video, or many blocks at once.**

| | CPLD | FPGA |
|---|---|---|
| **Size** | Small: usually hundreds to a few thousand logic cells | Large: thousands to millions |
| **Memory for data** | None, or very little | Blocks of memory inside |
| **After power on** | Works at once: it keeps its logic itself | Usually loads its logic first, often from a flash memory beside it |
| **Fits** | GPIO, PWM, trigger, a bus or two, other voltages at the pins | Logic analyzer, video, radio, bus emulation, fast FIFO |
| **FIFO of the FTDI chip** | The asynchronous one, up to about 8 MB/s, is the simple choice | Also the synchronous one, up to about 40 MB/s |

The server sees no difference: it only knows the FIFO, so `CT-FIFO-001` and the argument `fifo` are the same for both.

#### Uses of the FTDI Extension

In each case the FPGA is in the middle, and you write its logic. These uses need speed or memory, so a CPLD is too small for most of them. **None of it is ready to use here**: the server brings the bytes to the PC and checks that none is lost.

| Use | How | Example, and whether 40 MB/s are enough |
|---|---|---|
| **Video** | FPGA → FTDI → PC | 640 x 480, 16 bits, 30 pictures a second: 18 MB/s, yes. 1920 x 1080, 24 bits, 60 pictures: 373 MB/s, **no** |
| **Logic analyzer** | The FPGA samples the signals into the FIFO | 8 signals, 20 million samples a second: 20 MB/s, yes |
| **Radio (SDR)** | ADC → FPGA → FIFO | 5 million samples a second, I and Q with 16 bits each: 20 MB/s, yes |
| **Test of an ADC or DAC** | The FPGA sends to the DAC and records the ADC | 16 bits, 10 million samples a second: 20 MB/s, yes |
| **Check of an FPGA** | The PC sends test patterns and collects the results | As fast as the PC can: the logic waits. In the simulation this is `DV-RTL-004` |
| **Test of a memory** | Through a memory controller in the FPGA | The FPGA compares by itself, and sends only the errors |
| **Analysis of a bus** | The FPGA records the bus, then sends it to the PC | A short recording in the FPGA can be faster than USB |
| **Speed of a microcontroller** | Its parallel bus exchanges data with the FIFO | Usually the asynchronous mode, up to 8 MB/s |

#### Use the FTDI Extension

Do these steps once, in this order:

| Step | What to do |
|---|---|
| **1. Adapter** | Take an FT2232H or FT232H of its own, not the ESP-Prog: its wires go to JTAG and UART |
| **2. EEPROM** | Set channel A to **245 FIFO** with [FT_PROG](https://ftdichip.com/utilities/) of FTDI, a program for Windows. The server reads this setting and **never writes it** |
| **3. Wires** | Connect the 8 data lines and the 4 control lines to the CPLD or FPGA, see [Pins of the FIFO](test-equipment.md#pins-of-the-fifo), and ground. Both sides must have 3.3 V |
| **4. Logic** | Load logic into the CPLD or FPGA that sends every byte back, for the asynchronous FIFO. First check it in the [simulation](../hardware/rtl-verification.md) |
| **5. Setting** | Set `A = ["fifo"]` in [the settings of the adapter](#ftdi) |
| **6. Test** | Run `CT-FIFO-001`: it sends 64 KiB, compares each byte, and measures the speed |
| **7. Your extension** | Replace the logic by your own, and use the same FIFO in your test |

```bash
cd ~/workspace/mcp/pytest
lnxdev-pytest --test-id CT-FIFO-001                                        # without hardware
lnxdev-cli run CT-FIFO-001 -m hil -b BD-A                                  # with the FPGA at the board BD-A; asks you first
```

An AI agent uses `run_test("CT-FIFO-001")`, and asks you before `hil`. In a test of your own, the argument `fifo` is the connection, the same for `mock` and `hil`:

```python
def test_extension(fifo: FifoPort) -> None:
    fifo.write(b"\x01\x02\x03")     # to the FPGA
    answer = fifo.read(3)           # what its logic sends back
```

### USB-JTAG of the Target Board

`CT-JTAG-001` is the first test that talks to the chip of a real target board. It needs no firmware of its own and changes nothing in the flash.

| Part | Name | Job |
|---|---|---|
| Interface | `test_interfaces/jtag/hil/hil_chip_number.py` | Reads the chip number (IDCODE) through the FT2232H |
| Fixture | None: only USB-JTAG is used | The run locks the adapter, and with it the board |
| Test | `CT-JTAG-001` | The chip number is valid, and the same in each of 10 reads. If a read has no answer, the result tells which one |

!!! warning "USB-JTAG: permission for JTAG"
    The channel must be for JTAG alone: `A = ["jtag"]` in `[equipment.ft2232.channels]` of `test_equipments.ft2232.toml`. It does not need `allow_outputs = true`, which would also allow the other tests to drive pins.

| Rule | Reason |
|---|---|
| **Only the chip number is read** | The flash and the memory of the board belong to its owner |
| No reset, no halt, and the serial port stays closed | The firmware goes on, and its output is not recorded |
| Drives only TCK, TDI, and TMS | They are the three inputs of JTAG; every other pin stays an input |

### USB-UART of the Target Board

!!! bug "USB-UART tests: what they found"
    Opening a serial port and then switching DTR and RTS one after another **restarts an ESP32**. The tests leave both alone.

These tests need the [test firmware](../tools/esp32.md) of the pipeline `PL-ESP32-CI-CD-CT-MULTI-Debug-001` on the board (`PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` for an ESP32-S3), and `serial` in `target_boards.toml`.

| CT_ID | Checks | Result on 2026-12-26 |
|---|---|---|
| **`CT-UART-002`** | 1252 bytes with difficult patterns come back unchanged | 0 wrong |
| `CT-UART-003` | One tick each second, and none is missing | 1001.7 ms |
| `CT-UART-004` | After a restart through JTAG, the board prints `boot` | 320 ms at most |

### HDMI

**Planned: nothing of it exists yet.** The server would record the output of the board with an HDMI capture device on its USB, and a test would check it:

| Planned test | Question |
|---|---|
| Signal | Does the board send a picture at all? |
| Resolution and frame rate | Is it the mode that was set, such as 1920x1080 with 60 pictures a second? |
| Content | Is the picture black, frozen, or different from the expected one? |

What the server can check today is only the design of the connection: `DV-DRC-008` measures the [HDMI tracks of a circuit board](../hardware/pcb-layout-drc.md).

!!! info "HDMI: a real target board today"
    Use the steps of a [pipeline](../tools/pipeline-runner.md) for it: `--expect` and `--send` for the UART, `--ssh` for the network, and `--gdb` for JTAG. Look at a board yourself with [Serial, GDB, and Crash Analysis](../development/serial-gdb-crash.md).

## Tests

<br/>

<!-- tests:OTHER -->

| CT_ID | What it checks | Interface and Tool | Fixture | mock | hil |
|---|---|---|---|---|---|
| `CT-BRIDGE-001` | Forward USB data to UART and measure both links | USB-UART, USB (bulk transfer), Saleae, Digilent | `FIXTURE-007` | **Yes** | Not yet |
| `CT-ESP32-001` | Measure the free memory of the ESP32, and whether a test uses it up | USB-UART, Backtrace | `FIXTURE-020` | **Yes** | **Yes** |
| `CT-ESP32-002` | The radio of the ESP32 receives Wi-Fi networks, without joining one or showing its name | USB-UART, Backtrace | `FIXTURE-020` | **Yes** | **Yes** |
| `CT-ESP32-003` | Crash the firmware on purpose: the report names the function, and the board starts again | USB-UART, Backtrace | `FIXTURE-020` | **Yes** | Drives the reset line, and crashes the firmware |
| `CT-ESP32-004` | Let the firmware hang on purpose: the watchdog finds the function and restarts the board | USB-UART, Backtrace | `FIXTURE-020` | **Yes** | Drives the reset line, and stops the firmware |
| `CT-ESP32-005` | FreeRTOS measures the time of each task: the task work needs a quarter of one processor | USB-UART, Backtrace | `FIXTURE-020` | **Yes** | **Yes** |
| `CT-ESP32-006` | Send a command letter by letter with pauses, as from a computer that is very busy: the ESP32 must still run it | USB-UART, Backtrace | `FIXTURE-020` | **Yes** | **Yes** |
| `CT-ESP32-007` | Switch a pin of the ESP32 1000 times a second, and measure the same pin inside the chip | USB-UART, Backtrace | `FIXTURE-020` | **Yes** | Drives GPIO 4 of the ESP32, until its next restart |
| `CT-ESP32-008` | One SPI controller of the ESP32 sends to another one through its pins, in both directions, at 0.1, 1, and 4 MHz | USB-UART, Backtrace | `FIXTURE-020` | **Yes** | Drives GPIO 18, 19, 21, and 23 of the ESP32 |
| `CT-FIFO-001` | Send 64 KiB through the parallel FIFO to an FPGA that sends them back, and measure the speed | FIFO | - | **Yes** | Drives the eight data lines of the FIFO channel, together with the FPGA |
| `CT-GATEWAY-001` | Forward USB data to the network and check every packet | USB (bulk transfer), Network, Digilent | `FIXTURE-008` | **Yes** | Not yet |
| `CT-GPIO-001` | Read the pins of the board 200 times without driving one: none may flicker | GPIO | - | **Yes** | **Yes** |
| `CT-I2C-001` | Find the chips on the I2C bus of the board, and ask each one 10 times | I2C | - | **Yes** | Drives SCL and SDA of the I2C channel, only low |
| `CT-JTAG-001` | Read the chip number of the target board 10 times through JTAG | USB-JTAG chain | - | **Yes** | Drives TCK, TDI, and TMS of the JTAG channel |
| `CT-JTAG-002` | Stop the processor of the target board and let it continue, 5 times | USB-JTAG | - | **Yes** | Drives the JTAG channel, and stops the processor |
| `CT-JTAG-003` | Restart the target board and stop it at its first instruction, 5 times | USB-JTAG | - | **Yes** | Drives the JTAG channel, and restarts the board |
| `CT-JTAG-004` | Write patterns to free RAM of the target board and read them back | USB-JTAG | - | **Yes** | Drives the JTAG channel, and writes free RAM |
| `CT-JTAG-PROFILE-001` | Measure through JTAG where the firmware spends its time: a quarter in the function busy | USB-UART, USB-JTAG, Firmware | `FIXTURE-018` | **Yes** | Drives the JTAG channel, and stops an ESP32 for moments |
| `CT-MDIO-001` | Find the Ethernet PHY of the board through MDIO, read its number 10 times, and tell whether it has a link and how fast | MDIO | - | **Yes** | Drives MDC and MDIO of the MDIO channel, MDIO only low |
| `CT-NETWORK-001` | Send a network packet and read it back | Network | - | **Yes** | Not yet |
| `CT-NETWORK-002` | Connect 5 times to the SSH port of the target board, and record the packets and the CPU time | Network, tcpdump, perf | `FIXTURE-014` | **Yes** | **Yes** |
| `CT-PROFILE-CYCLICTEST-001` | Measure with cyclictest how late Linux wakes up a program that has to run every millisecond | cyclictest | - | **Yes** | Not yet |
| `CT-PROFILE-FIO-001` | Measure with fio how fast the disk of the server writes a file, and reads small blocks at random places | fio | - | **Yes** | Not yet |
| `CT-PROFILE-IPERF3-001` | Measure with iperf3 how fast TCP is inside the server | iperf3 | - | **Yes** | Not yet |
| `CT-PROFILE-IPERF3-002` | Measure with iperf3 how many packets of UDP are lost at 50 Mbit/s inside the server | iperf3 | - | **Yes** | Not yet |
| `CT-PROFILE-MASSIF-001` | Measure with massif the memory of a C program that talks to the UART: one megabyte more is found | USB-UART, massif | `FIXTURE-021` | **Yes** | **Yes** |
| `CT-PROFILE-PERF-001` | Find with perf the functions of the test that need the most CPU time | USB-UART, perf | `FIXTURE-019` | **Yes** | **Yes** |
| `CT-PROFILE-SYSTEMD-001` | Show with systemd-analyze which services were slow when the server started | systemd-analyze | - | **Yes** | Not yet |
| `CT-PROFILE-TIME-001` | Measure the time and the memory of a C program that talks to the UART | USB-UART, time | `FIXTURE-021` | **Yes** | **Yes** |
| `CT-SOFTCORE-001` | Program the FPGA soft core and measure its UART console | USB-UART, FPGA, Saleae | `FIXTURE-009` | **Yes** | Not yet |
| `CT-SPI-001` | Read the number of a flash memory on the board through SPI, 10 times at 0.1, 1, and 10 MHz | SPI | - | **Yes** | Drives SCK, MOSI, and CS of the SPI channel |
| `CT-SYSTEM-001` | Check every interface and instrument in one system test | USB-UART, USB (bulk transfer), Network, USB-JTAG, FPGA, Saleae, Digilent | `FIXTURE-010` | **Yes** | Not yet |
| `CT-TOOL-GDB-001` | A C program crashes on purpose after it has used the UART, and gdb names the function | USB-UART, gdb | `FIXTURE-021` | **Yes** | **Yes** |
| `CT-TOOL-HELGRIND-001` | A C program with two threads talks to the UART under helgrind: a race made on purpose is found | USB-UART, helgrind | `FIXTURE-021` | **Yes** | **Yes** |
| `CT-TOOL-LTRACE-001` | Count with ltrace the library functions that a C program calls while it talks to the UART | USB-UART, ltrace | `FIXTURE-021` | **Yes** | **Yes** |
| `CT-TOOL-MEMCHECK-001` | A C program talks to the UART under memcheck: no memory error, and a leak made on purpose is found | USB-UART, memcheck | `FIXTURE-021` | **Yes** | **Yes** |
| `CT-TOOL-STRACE-001` | Count with strace what the test asks the kernel for while it talks to the UART | USB-UART, strace | `FIXTURE-019` | **Yes** | **Yes** |
| `CT-TOOL-VMSTAT-001` | Measure with vmstat how busy the server is while the test talks to the UART | USB-UART, vmstat | `FIXTURE-019` | **Yes** | **Yes** |
| `CT-UART-001` | Data and bit timing of a UART | USB-UART, Saleae | `FIXTURE-001` | **Yes** | Not yet |
| `CT-UART-002` | Send patterns to the target board through its UART and get the same back | USB-UART | - | **Yes** | **Yes** |
| `CT-UART-003` | The target board sends its tick once a second, and none is missing | USB-UART | - | **Yes** | **Yes** |
| `CT-UART-004` | Restart the target board through JTAG and wait for its first text on the UART, 3 times | USB-UART, USB-JTAG, Firmware | `FIXTURE-018` | **Yes** | Drives the JTAG channel, and restarts the board |
| `CT-UART-005` | Send text through the UART, and check its bits and their time with the logic analyzer of a Digilent | USB-UART, Digilent Logic Analyzer | `FIXTURE-031` | **Yes** | Not yet |
| `CT-USB-001` | Send USB data and read it back | USB (bulk transfer), Digilent | `FIXTURE-002` | **Yes** | Not yet |

<!-- /tests:OTHER -->

!!! success "Next"
    Measure the board from outside: [Test Equipment](test-equipment.md).
