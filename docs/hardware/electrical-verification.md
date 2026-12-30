# Electrical Verification

<br/>

!!! abstract "Electrical Verification"
    Checks the **power** of the finished board, and whether each **interface** answers.
    [Board Inspection](board-inspection.md) · [Signal & Waveform Analysis](signal-waveform-analysis.md) · [Test Equipment](../test-framework/test-equipment.md)

```mermaid
flowchart LR
    P["1. POWER <br/> voltage, current"] --> I["2. INTERFACE <br/> does the chip <br/> answer?"]
    I --> S["Signals, or <br/> the firmware"]

    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class P,I focus
    class S result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Power first** | A voltage that is too low makes every other result wrong |
    | **Interface** | Ask the board through its own connections, before you connect an instrument |

The tests work with `mock`, so you can prepare them before the instrument is there. The column **Tried** is about real hardware.

## Power

<br/>

| Question | Equipment | Test | AI agent | Tried |
|---|---|---|---|---|
| **Is the voltage right, and how much current flows?** | [Power supply](../test-framework/test-equipment.md#power-supply) | `CT-BENCH-001` | `measure_voltage`, `measure_current` | No |
| **One exact value** | [Multimeter](../test-framework/test-equipment.md#multimeter) | `CT-BENCH-005` | `measure_value` | No |
| Does the voltage fall when the load starts? | Saleae with analog inputs, or the [Digilent](../test-framework/test-equipment.md#digilent) oscilloscope | `CT-BENCH-004` with the Saleae | `capture_waveform` | Only the instrument, without a board |

| You see | Look at |
|---|---|
| Too much current at once | A short circuit. Switch it off, and look for the warm place in [Board Inspection](board-inspection.md#thermal-camera) |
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
| **[MDIO](../test-framework/test-interfaces.md#mdio-ethernet-phy)** | Does the Ethernet PHY answer, and does it have a link? | `CT-MDIO-001` | No |
| Ethernet | Is there a link, and does it have errors? | [Network Analysis](../analysis/network-analysis.md) | Only with a virtual board |
| USB | Do all bytes arrive? | `CT-USB-001` | Only `mock` |
| **Wi-Fi** | How strong is the signal of the antenna? | `CT-SNIFFER-002` | **Yes**, ESP32 |
| The adapter itself | Is the [FTDI](../test-framework/test-equipment.md#ftdi) adapter right, and not the board wrong? | `CT-FTDI-001` to `011` | **Yes** |

| JTAG | UART | Look at |
|---|---|---|
| Answers | Answers | The hardware is alive: [Firmware Analysis](../analysis/firmware-analysis.md) |
| Answers | Silent | The firmware, or the wires of the UART |
| Silent | Answers | The wires of JTAG, or the firmware uses these pins |
| Silent | Silent | [Power](#power), the clock, or the reset pin |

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

!!! note "Design results: they include real board tests"
    With [`hw_ids`](overview.md#connect-it-with-a-real-board) in `target_boards.toml`, the tests of a real board also appear beside the checks of its designs.

!!! success "Next"
    An interface is silent or has errors: look at the wire in [Signal & Waveform Analysis](signal-waveform-analysis.md).
