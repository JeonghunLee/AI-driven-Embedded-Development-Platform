# Hardware Analysis

<br/>

!!! abstract "Hardware Analysis"
    The firmware looks right, but the board does not do what it should. Measure power, signals, and heat with an instrument.
    [Test Equipment](../test-framework/test-equipment.md) · [Hardware Verification](../hardware/overview.md) · [Firmware Analysis](firmware.md)

```mermaid
flowchart LR
    F["Board behaves <br/> strangely"] --> P["1. POWER <br/> voltage, current"]
    P --> S["2. SIGNALS <br/> UART, SPI, I2C, pins"]
    S --> H["3. HEAT"]
    H --> D["Compare with <br/> the design"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class F entry
    class P focus
    class S,H,D result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Power first** | A voltage that is too low makes every other result wrong |
    | Compare with the design | The simulation tells what the signal should look like |

## What to Measure

<br/>

| Question | Instrument | Test | Tried with real hardware |
|---|---|---|---|
| **Is the voltage right, and how much current flows?** | [Power supply](../test-framework/test-equipment.md#power-supply), [multimeter](../test-framework/test-equipment.md#multimeter) | `CT-BENCH-001`, `CT-BENCH-005` | No |
| **Are the bits of the UART right?** | [Digilent](../test-framework/test-equipment.md#digilent), [FTDI](../test-framework/test-equipment.md#ftdi) | `CT-UART-005` | No: it needs wires |
| **Does a pin change, and when?** | [Saleae](../test-framework/test-equipment.md#saleae), [Digilent](../test-framework/test-equipment.md#digilent) | `CT-BENCH-002`, `CT-BENCH-003` | No |
| Does the chip answer to JTAG? | [ESP-Prog](../test-framework/test-equipment.md#esp-prog) | `CT-JTAG-001` | **Yes** |
| Which part becomes too warm? | [Thermal camera](../hardware/board.md#thermal-camera) | `CT-THERMAL-001` to `005` | No |

All of them work with `mock`, so you can prepare the test before the instrument is there.

!!! danger "Wrong wires can destroy the board"
    Check the voltage of each pin first, and connect ground before anything else. Outputs of an instrument stay off until you allow them, see [Protect the Hardware](../test-framework/test-equipment.md#protect-the-hardware).

## Board or Design

<br/>

| The measurement shows | Continue with |
|---|---|
| **The board differs from its design** | The board: a solder joint, a wrong part, a short circuit |
| **The board is as designed, but the design is wrong** | A new version of the design, the next [`HW_ID`](../hardware/overview.md#hw_id-versions-of-a-design), checked with `DV-*` tests |
| **The hardware is right** | [Firmware Analysis](firmware.md) |

!!! success "Next"
    Correct the design in [Hardware Verification](../hardware/overview.md), or the source in [Code Modification](../code-modification.md).
