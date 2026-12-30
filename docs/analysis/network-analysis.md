# Network Analysis

<br/>

!!! abstract "Network Analysis"
    A connection is missing, slow, or loses data, by cable or Wi-Fi. Three steps: **measure** the performance, **capture** the packets, and **analyze** the recording.
    [Test Interfaces](../test-framework/test-interfaces.md) · [Network Profilers](../test-framework/profilers.md#network-profilers) · [Test Tools](../test-framework/test-tools.md) · [Wi-Fi Sniffer](../test-framework/test-equipment.md#wi-fi-sniffer)

```mermaid
flowchart LR
    P["No or bad <br/> connection"] --> K["LINK <br/> dmesg, /sys"]
    K --> A["1. PERFORMANCE <br/> iperf3"]
    A --> B["2. CAPTURE <br/> cable: tcpdump <br/> Wi-Fi: sniffer"]
    B -->|.pcap file| C["3. ANALYSIS <br/> Wireshark, tshark"]
    C --> R["Radio, network, <br/> or program?"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class P entry
    class K mcp
    class A,B,C focus
    class R result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Link first** | A cable or a driver is the most common reason, and the kernel knows it: [`get_kernel_log`](../tools/sub-mcp.md#profiling-mcp), then `get_kernel_state` for errors and lost packets |
    | **Performance** | How bad is it? A number that you can compare after the correction |
    | **Capture** | What was really sent and answered |
    | **Analysis** | Why: who has waited, and for whom |

## Performance

<br/>

| Question | Measured with | Good | Tried |
|---|---|---|---|
| **How fast is it (TCP)?** | [iperf3](../test-framework/profilers.md#iperf3), `CT-PROFILE-IPERF3-001` | Near the speed of the cable, such as 940 Mbit/s for 1 Gbit/s | Inside the server |
| **How many packets are lost (UDP), and how irregular do they arrive?** | [iperf3](../test-framework/profilers.md#iperf3), `CT-PROFILE-IPERF3-002` | No lost packets, and a small jitter | Inside the server |
| **How fast is the board?** | [iperf3 with a Linux board](../test-framework/profilers.md#iperf3-with-a-linux-board), a step of the pipeline `PL-Sim_Linux-CD-CT-UART-Boot-001` | What your board needs | With the virtual board |
| How long does a connection take? | `CT-NETWORK-002`: `slowest_connection_ms` | A few milliseconds in the same network | No: it needs a board with Linux |
| Is the server itself slow? | [vmstat](../test-framework/profilers.md#vmstat), [perf](../test-framework/profilers.md#perf) | The processor has time left | **Yes** |

The AI agent finds the lowest and the highest speed with `delegate_work("PL-NoBoard-CT-MULTI-Network-001", repeat=20)`.

!!! tip "Server speed: measure it first"
    It is the highest speed that this server can reach. If this is already low, each measurement of a board is wrong.

!!! danger "`iperf3`: it fills the network"
    Everybody else has almost no speed meanwhile. Measure a board in a network of its own, or ask before.

## Capture

<br/>

| What to record | With | How | Tried |
|---|---|---|---|
| **Packets on the server** while a program runs, also from other programs | [tcpdump](../test-framework/test-tools.md#tcpdump) | `step net --with tcpdump ./app` | Inside the server |
| **Packets between the server and a board** | `tcpdump` in `FIXTURE-014` | `CT-NETWORK-002` | No: it needs a board with Linux |
| What the board really received | `tcpdump` on the board | `tcpdump -i eth0 -c 1000 -w /tmp/board.pcap`, then copy the file | No |
| **Wi-Fi frames in the air** | [Wi-Fi sniffer](../test-framework/test-equipment.md#wi-fi-sniffer), an ESP32-S3 | `CT-SNIFFER-001` to `004` | **Real ESP32** |

The recording is a `.pcap` file in the [result folder](../workspace-structure.md), such as `run-001-profiling-net.pcap`.

!!! danger "Recordings: they contain other people and secrets"
    `tcpdump` records everything on the server while it runs, and a sniffer also hears your neighbors. The Wi-Fi tests keep only the frames of your own board, see [Privacy](../test-framework/test-equipment.md#privacy). **Never publish a raw recording.**

## Analysis

<br/>

Open the file with [Wireshark](../test-framework/test-tools.md#wireshark) on your PC, or ask `tshark` on the server:

| Question | Command | What it means |
|---|---|---|
| **Were packets sent again?** | `tshark -r net.pcap -Y tcp.analysis.retransmission` | Packets were lost on the way: cable, radio, or a full buffer |
| **How long does an answer take?** | `tshark -r net.pcap -Y tcp.analysis.ack_rtt -T fields -e tcp.analysis.ack_rtt` | Long from the beginning: the way. Long only sometimes: the load |
| Has the receiver no space left? | `tshark -r net.pcap -Y tcp.analysis.zero_window` | The program on the other side reads too slowly. The network is right |
| Was a connection refused or broken off? | `tshark -r net.pcap -Y "tcp.flags.reset == 1"` | No program listens on this port, or it has ended |
| Are packets broken? | `tshark -r net.pcap -Y _ws.malformed` | The program that sends builds them wrong |
| Who talks to whom, and how fast? | `tshark -r net.pcap -q -z conv,tcp` | Another connection uses the network |

### From the Numbers to the Cause

Compare the measured speed with the captured packets:

| Performance | Capture | Look at |
|---|---|---|
| Slow | Many packets sent again | Cable, switch, or radio |
| Slow | Nothing sent again, but the receiver has no space | The program that receives, with a [profiler](performance-analysis.md) |
| Slow | Nothing sent again, long pauses before sending | The program that sends |
| UDP loses packets | All of them have left the server | The way, or the buffer of the board |
| No connection | A question, but no answer | Address, firewall, or the board is off |
| No connection | No question at all | The program, or the wrong network of the server |

### Wi-Fi

The Wi-Fi sniffer answers these questions from outside of the board:

| Question | Test | What the real ESP32 answered |
|---|---|---|
| **Is the signal strong enough?** | `CT-SNIFFER-002` | -39 dBm on average, next to the sniffer. Weaker than -80 dBm is bad |
| **Does the board send again and again?** | `CT-SNIFFER-003` | Without an answer, it sends each frame about 32 times |
| **Does Wireshark see the same as the server?** | `CT-SNIFFER-005` | Yes, about 3280 frames in each run |
| Does the radio of the board receive? | `CT-ESP32-002` | It finds networks |

The AI agent runs `CT-SNIFFER-001`, `CT-ESP32-002`, `CT-SNIFFER-002`, and `CT-SNIFFER-003` together with `run_pipeline("PL-ESP32-CT-MULTI-Radio-001")`, after your approval. The others run alone, with `run_test`.

## Together in a Fixture

<br/>

Performance and capture belong to the **same moment**. A [fixture](../test-framework/fixtures.md) starts both, so the recording explains the number:

| Fixture | Combines | Answers | Real board |
|---|---|---|---|
| **`FIXTURE-014`** | Network + `tcpdump` + `perf` | Was the network slow, or the program? | Ready, **not tried** |
| **`FIXTURE-026`** | UART + Wi-Fi sniffer | The board says that it has sent. Was it in the air? | **Passed**, ESP32 |
| **`FIXTURE-006`** | UART + Wi-Fi sniffer + Wireshark | Does a second program confirm it? | **Passed**, ESP32 |
| `FIXTURE-008` | USB + network + Digilent | Does the board forward every packet? | Not yet: only `mock` |

!!! success "Next"
    Signals on the board itself are measured in [Hardware Analysis](hardware-analysis.md).
