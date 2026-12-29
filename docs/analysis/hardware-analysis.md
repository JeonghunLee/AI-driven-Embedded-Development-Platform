# Hardware Analysis

<br/>

!!! abstract "Hardware Analysis"
    The firmware looks right, but the board does not do what it should. Check its **power**, its **interfaces**, its **signals**, and its **heat**.
    [Test Equipment](../test-framework/test-equipment.md) · [Test Interfaces](../test-framework/test-interfaces.md) · [Hardware Verification](../hardware/overview.md) · [Firmware Analysis](firmware-analysis.md)

```mermaid
flowchart LR
    F["Board behaves <br/> strangely"] --> P["1. POWER <br/> voltage, current"]
    P --> I["2. INTERFACE <br/> does the chip <br/> answer?"]
    I --> S["3. SIGNALS <br/> level, clock, time"]
    S --> H["4. HEAT <br/> which part <br/> is too warm?"]
    H --> D["Compare with <br/> the design"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class F entry
    class P,I,S,H focus
    class D result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Power first** | A voltage that is too low makes every other result wrong |
    | **Interface** | Ask the board through its own connections, before you connect an instrument |
    | **Signals** | The interface is silent or has errors: look at the wire itself |
    | **Heat** | A part can become too hot while everything still works |
    | Compare with the design | The simulation tells what the signal should look like |

All tests on this page work with `mock`, so you can prepare them before the instrument is there. The column **Tried** is about real hardware.

## Power

<br/>

| Question | Equipment | Test | AI agent | Tried |
|---|---|---|---|---|
| **Is the voltage right, and how much current flows?** | [Power supply](../test-framework/test-equipment.md#power-supply) | `CT-BENCH-001` | `measure_voltage`, `measure_current` | No |
| **One exact value** | [Multimeter](../test-framework/test-equipment.md#multimeter) | `CT-BENCH-005` | `measure_value` | No |
| Does the voltage fall when the load starts? | [Digilent](../test-framework/test-equipment.md#digilent) oscilloscope | `CT-BENCH-004` | `capture_waveform` | Only the instrument, without a board |

| You see | Look at |
|---|---|
| Too much current at once | A short circuit. Switch it off, and look for the warm place in [Heat](#heat) |
| The voltage falls for a moment | The regulator is too weak, or a capacitor is missing |
| No current at all | A cable, a fuse, or the switch |

## Interface

<br/>

| Interface | Question | Test | Tried |
|---|---|---|---|
| **[JTAG](../test-framework/test-interfaces.md#all-interfaces)** | **Does the processor answer, with the right chip number?** | `CT-JTAG-001` | **Yes**, ESP32 |
| JTAG | Is the RAM right? | `CT-JTAG-004` | **Yes**, ESP32 |
| **UART** | Does the same come back that was sent? | `CT-UART-002` | **Yes**, ESP32 |
| **SPI, I2C** | Does the chip on the board answer? | `CT-SPI-001`, `CT-I2C-001`, or a step with [`--spi` or `--i2c`](../tools/pipeline-runner.md#send-on-spi-and-i2c) | No |
| **[MDIO](../test-framework/test-interfaces.md#mdio-ethernet-phy)** | Does the Ethernet PHY answer, and has it a link? | `CT-MDIO-001` | No |
| Ethernet | Is there a link, and does it have errors? | [Network Analysis](network-analysis.md) | Only with a virtual board |
| USB | Do all bytes arrive? | `CT-USB-001` | Only `mock` |
| **Wi-Fi** | How strong is the signal of the antenna? | `CT-SNIFFER-002` | **Yes**, ESP32 |
| The adapter itself | Is the [FTDI](../test-framework/test-equipment.md#ftdi) adapter right, and not the board wrong? | `CT-FTDI-001` to `011` | **Yes** |

| JTAG | UART | Look at |
|---|---|---|
| Answers | Answers | The hardware is alive: [Firmware Analysis](firmware-analysis.md) |
| Answers | Silent | The firmware, or the wires of the UART |
| Silent | Answers | The wires of JTAG, or the firmware uses these pins |
| Silent | Silent | [Power](#power), the clock, or the reset pin |

## Signals

<br/>

| Question | Equipment | Test | AI agent | Tried |
|---|---|---|---|---|
| **Does a pin change, and how fast?** | [Saleae](../test-framework/test-equipment.md#saleae), [Digilent](../test-framework/test-equipment.md#digilent) | `CT-BENCH-002` | `capture_logic` | Only the Digilent, without a board |
| **How long from power on to the first signal?** | Power supply and Saleae or Digilent | `CT-BENCH-003` | - | No |
| **Is the level right, such as 3.3 V?** | Digilent oscilloscope | `CT-BENCH-004` | `capture_waveform` | Only the Digilent, without a board |
| **Are the bits of the UART right?** | Digilent logic analyzer | `CT-UART-005` | `capture_logic` | No |
| What was sent on the bus? | Saleae, with its program Logic 2 | `CT-SALEAE-*` | `decode_protocol` | No |

Look at a recording with GTKWave, see [Waveform Analysis](../hardware/waveform-analysis.md).

!!! danger "Wrong wires can destroy the board"
    Check the voltage of each pin first, and connect ground before anything else. Outputs of an instrument stay off until you allow them, see [Protect the Hardware](../test-framework/test-equipment.md#protect-the-hardware).

## Heat

<br/>

A [thermal camera](../hardware/order-and-finished-board.md#thermal-camera) shows the temperature of the whole board in one picture, without touching it.

| Question | Test | Possible cause |
|---|---|---|
| **Is a place much warmer than the board?** | `CT-THERMAL-003` | Short circuit, bad solder joint, wrong or damaged part |
| **Is a part above its limit under load?** | `CT-THERMAL-002` | Missing heat sink, or a regulator with too much load |
| **What becomes warm when the load starts?** | `CT-THERMAL-004` | This part uses the power |
| **How hot will it be in the end?** | `CT-THERMAL-005` | Too little cooling. The first minute is enough to know it |
| How warm is the processor inside? | `get_kernel_state`, on a board with Linux | Load, or too little cooling |

Save the picture of any camera as CSV, with one temperature for each pixel. Then the server names the hot part:

```bash
lnxdev-cli thermal load.csv --before idle.csv --limit 60 --svg heat.svg     # how hot, and how much warmer
lnxdev-cli thermal load.csv -b board.kicad_pcb -p U1 --limit 60             # name the hot part
```

A pipeline fails when a part is too warm:

```bash
step heat --max cpu=85 --max hot_spots=1 lnxdev-cli thermal load.csv --area cpu=48,38,24,24 --limit 60
```

| Heat | Power | Look at |
|---|---|---|
| One hot place | Too much current | A short circuit at this part |
| One hot place | Normal current | A bad solder joint, or missing cooling |
| The regulator is hot | More current than designed | What is behind it: a part that takes too much |
| Everything is warm | Normal current | The case, or the air around the board |

!!! warning "Not tried with a real camera"
    The analysis works with images that exist, and the tests with an imitated camera. Taking an image from a real camera is not implemented.

!!! note "Metal looks colder than it is"
    A shiny surface reflects the heat of its surroundings. Put a piece of matt tape on it, and measure there.

## Together in a Fixture

<br/>

One value alone is seldom the answer. A [fixture](../test-framework/fixtures.md) records several at the same time:

| Fixture | Combines | Answers | Real board |
|---|---|---|---|
| **`FIXTURE-005`** | Power supply + Saleae + Digilent + SCPI instruments | Does the signal come at the right time after power on, and with the right current? | Ready, **not tried** |
| **`FIXTURE-018`** | UART + JTAG + firmware profiler | Does the board start again after each reset? | **Passed**, ESP32 |
| **`FIXTURE-026`** | UART + Wi-Fi sniffer | Does the antenna send what the firmware says? | **Passed**, ESP32 |
| `FIXTURE-031` | UART + Digilent logic analyzer | Are the bits on the wire right? | Not yet: only `mock` |

The thermal camera is no part of a fixture yet. Measure the heat in a step after the power, in the same pipeline, so that both belong to the same run.

## Board or Design

<br/>

| The measurement shows | Continue with |
|---|---|
| **The board differs from its design** | The board: a solder joint, a wrong part, a short circuit |
| **The board is as designed, but the design is wrong** | A new version of the design, the next [`HW_ID`](../hardware/overview.md#hw_id-versions-of-a-design), checked with `DV-*` tests |
| **The hardware is right** | [Firmware Analysis](firmware-analysis.md) |

!!! success "Next"
    Correct the design in [Hardware Verification](../hardware/overview.md), or the source in [Code Modification](../code-modification.md).
