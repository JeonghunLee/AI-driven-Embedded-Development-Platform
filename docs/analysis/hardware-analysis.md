# Hardware Analysis

<br/>

!!! abstract "Hardware Analysis"
    The firmware looks right, but the board does not do what it should. This page says **where to look first**; the tests are in Board Verification.
    [Hardware Verification](../hardware/overview.md) · [Test Equipment](../test-framework/test-equipment.md) · [Firmware Analysis](firmware-analysis.md)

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

## Where to Look

<br/>

Go in this order, and stop where something is wrong:

| Order | Question | Page |
|---|---|---|
| **1** | **Is the voltage right, and how much current flows?** | [Power](../hardware/electrical-verification.md#power) |
| **2** | Does each chip answer: JTAG, UART, SPI, I2C, and Ethernet? | [Interface](../hardware/electrical-verification.md#interface) |
| **3** | Are level, clock, and time of the signal right? | [Signals](../hardware/signal-waveform-analysis.md#signals) |
| **4** | Is a part too warm? | [Thermal Camera](../hardware/board-inspection.md#thermal-camera) |
| **5** | Is the board wrong, or its design? | [Board or Design](../hardware/board-inspection.md#board-or-design) |

!!! success "Next"
    Correct the design in [Hardware Verification](../hardware/overview.md), or the source in [Host and Target Management](../host-and-target-management.md).
