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

## To Be Tried

<br/>

Implemented, but not proven with real hardware or a real account yet:

| What | Needs |
|---|---|
| Console, SSH, and network of a board | A board with Linux |
| `CT-NETWORK-002` | The same, and the permission of `tcpdump` |
| The 14 tests of the Analog Discovery 2 [with wires](../test-framework/test-equipment.md#wires), and `CT-UART-005` | Wires, and the permission to switch the outputs on |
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
