# Network Analysis

<br/>

!!! abstract "Network Analysis"
    Find out why a connection is missing, slow, or loses data: by cable or Wi-Fi.
    [Test Interfaces](../test-framework/test-interface.md) · [Test Tools](../test-framework/test-tools.md) · [Wi-Fi Sniffer](../test-framework/test-equipment.md#wi-fi-sniffer)

```mermaid
flowchart LR
    P["No or bad <br/> connection"] --> A["1. KERNEL <br/> link, errors"]
    A --> B["2. PACKETS <br/> tcpdump"]
    B --> C["3. SPEED <br/> iperf3"]
    A -->|Wi-Fi| D["4. RADIO <br/> sniffer"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class P entry
    class A focus
    class B,C,D result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Kernel first** | A cable or a driver is the most common reason, and the kernel knows it |
    | Packets | What is really sent and answered |
    | Radio | Wi-Fi can be bad although the program is right |

## Step by Step

<br/>

| Question | Tool | How | Tried |
|---|---|---|---|
| **Is there a link, and does it have errors?** | [`dmesg`, `/sys`](../linux-analysis.md#kernel-analysis) | `get_kernel_log`, `get_kernel_state` | On the server and a virtual board |
| **Do packets come and go?** | [tcpdump](../test-framework/test-tools.md#tcpdump) | `step net --with tcpdump ...` | Inside the server |
| **How fast is it, and is something lost?** | [iperf3](../test-framework/profiler.md#iperf3) | `CT-PROFILE-007` for TCP, `CT-PROFILE-008` for UDP | Inside the server, and with `Sim-Linux` |
| Does the board answer on a port? | Test | `CT-NETWORK-002` | Not with a real board: it needs one with Linux |
| **Is the Wi-Fi signal strong enough?** | [Wi-Fi sniffer](../test-framework/test-equipment.md#wi-fi-sniffer) | `CT-SNIFFER-002` | **Real ESP32** |
| **Does the board repeat its frames?** | [Wi-Fi sniffer](../test-framework/test-equipment.md#wi-fi-sniffer) | `CT-SNIFFER-003` | **Real ESP32** |
| Does the radio of an ESP32 receive? | Test inside the firmware | `CT-ESP32-002` | **Real ESP32** |
| **Does another program see the same in the recording?** | [Wireshark](../test-framework/test-tools.md#wireshark) | `CT-SNIFFER-005` | **Real ESP32** |

!!! danger "Recordings contain other people"
    The air is shared, so a sniffer also hears your neighbors. The tests keep only the frames of your own board, see [Privacy](../test-framework/test-equipment.md#privacy). Never publish a raw recording.

!!! success "Next"
    Signals on the board itself are measured in [Hardware Analysis](hardware.md).
