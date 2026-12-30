# Development Roadmap

<br/>

!!! abstract "Development Roadmap"
    What is **planned**, what comes **only if it is needed**, and what is **not** planned. Without dates: most of it waits for hardware or for an account.
    [Implementation Status](implementation-status.md) · [Pipeline Plan](../pipeline-plan.md)

## Planned

<br/>

| What | State | Waits for |
|---|---|---|
| [Virtual Hardware](../tools/virtual-board.md#virtual-hardware): Renode, Verilator, and SystemC, next to QEMU | **Planned** | Renode: a board that it supports. Verilator and SystemC: a design that is too large for Icarus Verilog |
| [From a failed pipeline to the merge](../code-modification.md#from-a-failed-pipeline-to-the-merge): the server records the `BUG_ID`, and runs the whole pipeline before a patch is verified and before it is merged | **Planned** | Nothing: it is next |
| [Several channels in one Digilent](../tools/mcp-id-channel-management.md#several-channels-in-one-device): two runs use different functions of it at the same time | **Planned** | The Equipment MCP opens the device and shares it, because only one program can open it |
| [Load or flash a real FPGA](../hardware/rtl-verification.md#load-flash-and-test-an-fpga) as CI, CD, and CT, and its tests with `hil` | **Planned** | A board with an FPGA |
| [FTDI Extension](../test-framework/test-interfaces.md#ftdi-extension-fifo-cpld-and-fpga): the synchronous FIFO, and an own instrument in the FPGA | **Planned** | The same, an FT2232H of its own, and a server with Linux itself |
| Test of the [HDMI output](../test-framework/test-interfaces.md#hdmi) of a board | **Planned** | A board with HDMI, and a capture device |

### ESP32 Development

The ESP32 is the real board of this server, so its firmware is developed next. Build, flash, test, crash report, profiler, and Wi-Fi [work already](../tools/esp32.md#status). Each step below adds a function to the [test firmware](../tools/esp32.md#tests-inside-the-firmware), and proves a part of the server that has only `mock` today:

```mermaid
flowchart LR
    A["1. GPIO <br/> a pin that switches"] --> B["2. UART SIGNAL <br/> bits on the wire"]
    B --> C["3. SPI, I2C <br/> a chip that answers"]
    C --> D["4. WI-FI SPEED <br/> TCP and UDP"]
    D --> E["5. ESP32-S3 <br/> second target, USB"]
    E --> F["6. OWN APPLICATION <br/> in target_projects"]

    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class A,B,C,D,E focus
    class F result
```

!!! info "How to read the picture"
    From the simple to the difficult: each step uses what the step before has proven. The last one is not a test firmware, but a real application that goes the whole way from CI to a patch.

!!! tip "ESP32 development: start without hardware"
    Each new function is tried on the [virtual ESP32](../tools/esp32.md#pipelines) with `PL-Sim_ESP32-CI-CD-CT-UART-Full-001` where QEMU has it, and only then on the real board.

| Step | New in the firmware | Proves on the server | State | Waits for |
|---|---|---|---|---|
| **1. GPIO** | `!test gpio` switches a pin 1000 times a second: **works**, `CT-ESP32-007` | Measure firmware from outside with the Analog Discovery 2: [`--measure`](../tools/pipeline-runner.md#measure-in-a-step) and `capture_logic` with a real board | Firmware **works**, measuring from outside is **Planned** | [Two wires](../tools/esp32.md#wires-for-the-next-tests): the pin and ground |
| **2. UART signal** | Nothing | `FIXTURE-031` with `hil`, so that `CT-UART-005` checks the real bits | **Planned** | A wire to TX, and the `hil` part of the fixture |
| **3. SPI and I2C** | The ESP32 answers as a chip. SPI **works** inside the chip, `CT-ESP32-008` | The steps [`--spi` and `--i2c`](../tools/pipeline-runner.md#send-on-spi-and-i2c) | **Planned** | Wires, and your permission to switch outputs on |
| **4. Wi-Fi speed** | Join a network, and send with TCP and UDP | [Performance and capture](../analysis/network-analysis.md) of a real board, with `iperf3` | **Planned** | A Wi-Fi network for tests. Its password stays on the server |
| **5. ESP32-S3** | The test firmware for a second chip **works**, [`PL-ESP32_S3-CI-CD-CT-MULTI-Full-001`](../tools/esp32.md#an-esp32-s3-without-a-debug-probe). Data through its USB is next | Two target boards at the same time, and `CT-USB-001` with `hil` | Second chip **works**, USB is **Planned** | The `hil` part of the test. It cannot be the Wi-Fi sniffer meanwhile |
| **6. Own application** | Your application in `target_projects/` | CI, CD, CT, and after a real failure [`BUG_ID` and `PATCH_ID`](../code-modification.md), with the first entry in [Patch Results](../tests/patch-results.md) | **Planned** | Your decision what the application does |

## To Be Tried

<br/>

Implemented, but not proven with real hardware or a real account yet:

| What | Needs |
|---|---|
| Console, SSH, and network of a board | A board with Linux |
| `CT-NETWORK-002` | The same, and the permission of `tcpdump` |
| The other 9 tests of the Analog Discovery 2 [with wires](../test-framework/test-equipment.md#wires) | Wires, and the permission to switch the outputs on |
| Saleae, power supply, multimeter, and thermal camera | The instruments |
| cyclictest, `CT-PROFILE-CYCLICTEST-001` | The [permission](../test-framework/profilers.md#cyclictest) for real-time programs |
| Events of the kernel with LTTng | The kernel modules of LTTng, which WSL does not have |
| Order at PCBWay | A key of PCBWay |
| A server on a second real computer | The computer. Until now it was WSL, and a virtual machine |
| JTAG of the ESP32-S3 | Its right USB port, which the Wi-Fi sniffer uses. It was tried as a board with JTAG |
| Flash, debugging, and crash dump of a real Cortex-M | The board and a debug probe |
| `usbmon` | Linux without WSL, and a USB device |

## Only If Needed

<br/>

| What | When it would be needed |
|---|---|
| A queue of its own for each board | The queue of the Main MCP is for all boards. More only when many jobs wait for the same board, see [Which MCP Has a Queue](../tools/queue-management.md#which-mcp-has-a-queue) |
| JLCPCB | When you have an account for its API, see [Manufacturers](../hardware/pcb-layout-drc.md#manufacturers) |

## Not Planned

<br/>

| What | Reason |
|---|---|
| A program that pays an order | Only a person may do it |
| A program that uploads to Aisler | It has no public API |

## Releases

<br/>

What each version has brought is in the [releases on GitHub](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/releases). This site describes the version at the top of the page.

!!! success "Next"
    How a new tool is added: [Source Structure](../source-structure.md#add-an-mcp-tool).
