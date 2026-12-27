# Development Roadmap

<br/>

!!! abstract "Development Roadmap"
    What is **planned**, what comes **only if it is needed**, and what is **not** planned. Without dates: most of it waits for hardware or for an account.
    [Implementation Status](status.md) · [Pipeline Plan](../pipeline-plan.md)

## Planned

<br/>

| What | State | Waits for |
|---|---|---|
| Recordings in Wireshark, as `FIXTURE-006` | **Planned** | Postponed |
| Tests with a real FPGA | **Planned** | A board with an FPGA |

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
