# Development Roadmap

<br/>

!!! abstract "Development Roadmap"
    What is **planned**, what comes **only if it is needed**, and what is **not** planned. Without dates: most of it waits for hardware or for an account.
    [Implementation Status](status.md) · [Pipeline Plan](../pipeline-plan.md)

## Planned

<br/>

| What | State | Waits for |
|---|---|---|
| Tests with a real FPGA | **Planned** | A board with an FPGA |
| Test of the [HDMI output](../test-framework/test-interface.md#hdmi) of a board | **Planned** | A board with HDMI, and a capture device |

### ESP32 Development

The ESP32 is the real board of this server, so its firmware is developed next. Build, flash, test, crash report, profiler, and Wi-Fi [work already](../tools/esp32.md#status). Each step below adds a function to the [test firmware](../tools/esp32.md#tests-inside-the-firmware), and proves a part of the server that has only `mock` today:

```mermaid
flowchart LR
    A["1. GPIO <br/> a pin that switches"] --> B["2. UART SIGNAL <br/> bits on the wire"]
    B --> C["3. SPI, I2C <br/> a chip that answers"]
    C --> D["4. WI-FI SPEED <br/> TCP and UDP"]
    D --> E["5. ESP32-S3 <br/> second target, USB"]
    E --> F["6. OWN APPLICATION <br/> in project-main"]

    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class A,B,C,D,E focus
    class F result
```

!!! info "How to read the picture"
    From the simple to the difficult: each step uses what the step before has proven. The last one is not a test firmware, but a real application that goes the whole way from CI to a patch.

| Step | New in the firmware | Proves on the server | State | Waits for |
|---|---|---|---|---|
| **1. GPIO** | A command that switches a pin with a known frequency | Measure firmware from outside with the Analog Discovery 2: [`--measure`](../tools/pipeline.md#measure-in-a-step) and `capture_logic` with a real board | **Planned** | Two wires: the pin and ground |
| **2. UART signal** | Nothing | `FIXTURE-031` with `hil`, so that `CT-UART-005` checks the real bits | **Planned** | A wire to TX, and the `hil` part of the fixture |
| **3. SPI and I2C** | The ESP32 answers as a chip | The steps [`--spi` and `--i2c`](../tools/pipeline.md#send-on-spi-and-i2c) | **Planned** | Wires, and your permission to switch outputs on |
| **4. Wi-Fi speed** | Join a network, and send with TCP and UDP | [Performance and capture](../analysis/network.md) of a real board, with `iperf3` | **Planned** | A Wi-Fi network for tests. Its password stays on the server |
| **5. ESP32-S3** | The test firmware for a second chip, and data through its USB | Two target boards at the same time, and `CT-USB-001` with `hil` | **Planned** | A cable to its left USB port. It cannot be the Wi-Fi sniffer meanwhile |
| **6. Own application** | Your application in `project-main` | CI, CD, CT, and after a real failure [`BUG_ID` and `PATCH_ID`](../code-modification.md), with the first entry in [Patch Results](../tests/patch-results.md) | **Planned** | Your decision what the application does |

!!! tip "Without hardware first"
    Each new function is tried on the [virtual ESP32](../tools/esp32.md#pipelines) with `PL-Sim-ESP32-Full` where QEMU has it, and only then on the real board.

## To Be Tried

<br/>

Implemented, but not proven with real hardware or a real account yet:

| What | Needs |
|---|---|
| Console, SSH, and network of a board | A board with Linux |
| `CT-NETWORK-002` | The same, and the permission of `tcpdump` |
| The 14 tests of the Analog Discovery 2 [with wires](../test-framework/test-equipment.md#wires) | Wires, and the permission to switch the outputs on |
| Saleae, power supply, multimeter, and thermal camera | The instruments |
| cyclictest, `CT-PROFILE-010` | The [permission](../test-framework/profiler.md#cyclictest) for real-time programs |
| Events of the kernel with LTTng | The kernel modules of LTTng, which WSL does not have |
| Order at PCBWay | A key of PCBWay |
| A patch in a recipe of [Yocto](../code-modification/patch.md#yocto) | A Yocto project and its long build |
| A server on a second real computer | The computer. Until now it was WSL, and a virtual machine |
| An issue with a real failure: `needs-agent`, and the summary of the local LLM | A test that really fails |
| UART, flash, and JTAG of the ESP32-S3 | A cable to its left USB port |
| Flash, debugging, and crash dump of a real Cortex-M | The board and a debug probe |
| `usbmon` | Linux without WSL, and a USB device |

## Only If Needed

<br/>

| What | When it would be needed |
|---|---|
| A queue for boards | When many jobs wait for the same board, see [Queue Only If Needed](../tools/queue.md#queue-only-if-needed) |
| JLCPCB | When you have an account for its API, see [Manufacturers](../hardware/board.md#manufacturers) |

## Not Planned

<br/>

| What | Reason |
|---|---|
| A program that pays an order | Only a person may do it |
| A program that uploads to Aisler | It has no public API |
| Hardware verification from a GitHub issue | A design has no board and no rare failures. It is started on the server |

## Releases

<br/>

What each version has brought is in the [releases on GitHub](https://github.com/JeonghunLee/MCP-based-Linux-Development-Server/releases). This site describes the version at the top of the page.

!!! success "Next"
    How a new tool is added: [Source Structure](../source-structure.md#add-an-mcp-tool).
