# Test Tools

<br/>

!!! abstract "Test Tools"
    Linux programs that find the cause of a problem in software and communication.
    To **measure the performance**, use the [Profilers](profilers.md). To check a circuit board or the logic of an FPGA, see [Hardware Verification](../hardware/overview.md).

## Linux Tools

<br/>

!!! danger "Linux tools: some do not work everywhere"
    Why this server uses Linux, and what is not possible in WSL: [Why Linux](../why-linux.md).

They show **why** a test fails: debuggers, tracers, memory checkers, packet recorders, and viewers of waveforms.

```mermaid
flowchart LR
    FAIL["A TEST FAILS"] --> D["Debug <br/> GDB, OpenOCD"]
    FAIL --> T["Trace <br/> strace, ltrace"]
    FAIL --> K["Kernel <br/> ftrace, eBPF, LTTng"]
    FAIL --> M["Memory and threads <br/> memcheck, helgrind"]
    FAIL --> C["Communication <br/> pyserial, tcpdump, usbmon"]
    D & T & K & M & C --> OUT["Cause in the report"]

    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class FAIL focus
    class D,T,K,M,C mcp
    class OUT result
```

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Debugger** | Stops a program and shows where it is and what its variables contain. GDB is one |
    | **Backtrace** | The list of functions that called each other, up to the place where the program stopped |
    | **Tracer** | Writes down each call that a program makes, without stopping it. `strace` and `ltrace` are tracers |
    | **eBPF** | Small, checked programs that run inside the kernel. `bpftrace` starts them |
    | **System call** | A request of a program to the kernel, for example to open a file or to wait |
    | **Memory leak** | Memory that a program asked for and never gave back |
    | **Register** | A small memory inside the processor or a chip, which controls it or shows its state |
    | **Packet** | One piece of data that is sent over a network or USB |

??? question "Linux tools: why they are important"
    | Reason | Example |
    |---|---|
    | **A test only tells that something is wrong** | "No answer from the board" can be the cable, the firmware, or the program on the server |
    | **Some mistakes do not fail a test** | A write behind the end of an array can work for months, and then crash |
    | **A rare failure is hard to repeat** | If the tool already runs during the test, the cause is recorded when it happens |

### Overview

<br/>

| Question | Tool | Looks at |
|---|---|---|
| **Where did it crash?** | [GDB](#gdb) | Program of the server, or firmware |
| **What is in a register of the board?** | [OpenOCD](#openocd) | Target board |
| **What does the board print?** | [pyserial](#pyserial) | Target board |
| **What does it ask the kernel for, and where does it wait?** | [strace](#strace) | Program of the server |
| **Which library functions does it call?** | [ltrace](#ltrace) | Program of the server |
| **Is memory used wrongly?** | [memcheck](#memcheck) | Program of the server |
| **Do threads disturb each other?** | [helgrind](#helgrind) | Program of the server |
| **Which packets are sent?** | [tcpdump](#tcpdump) | Network |
| **Which USB transfers?** | [usbmon](#usbmon) | USB |
| What is in the packets? | [Wireshark](#wireshark) | File of tcpdump or usbmon |
| **What does the signal look like?** | [GTKWave](../hardware/signal-waveform-analysis.md) | File of a test |
| **What has the kernel reported?** | [dmesg](../linux-analysis.md#dmesg) | Kernel of the server or the board |
| **Which program ran when, and which interrupts came?** | [ftrace](#ftrace) | Kernel |
| **How long did each program wait for a processor?** | [bpftrace](#bpftrace-ebpf) (eBPF) | Kernel |
| **What happened over a longer time, in the kernel and in the app?** | [LTTng](#lttng) | Kernel, and program of the server |

`step` is a line in the script of a [pipeline](../tools/pipeline-runner.md#steps). Names with `_`, such as `run_gdb`, are MCP tools for an AI agent. The most important lines are in the report, and the whole output is in `run-001-profiling-*`.

### Debug

Stop a program or a processor, and look inside.

#### GDB

<br/>

!!! danger "GDB: debugging changes the board"
    GDB can stop the firmware and write to its memory. On real hardware, an agent must ask for approval first, and lock the board.

!!! info "Blog, in Korean: GDB"
    | Post | Topic |
    |---|---|
    | [ESP32 OpenOCD 와 GDB 사용](https://ahyuo79.blogspot.com/2021/04/esp32-openocd.html) | GDB with an ESP32 |
    | [VS Code 설정 및 Debug](https://ahyuo79.blogspot.com/2020/06/vs-code-debug.html) | Debug a C program in VS Code |
    | [GNU binutils 관련 정리](https://ahyuo79.blogspot.com/2014/12/readelf-s.html) | GNU binutils |

    All posts: [Debug-GDB](https://ahyuo79.blogspot.com/search/label/Debug-GDB)

A debugger. It stops a program and shows where it is and what its variables contain.

| About | Details |
|---|---|
| **Program of the server** | `step crash --with gdb ./app` shows the functions that were running when it crashed |
| **Firmware** | `run_gdb`, or `step check --gdb "..."`, see [GDB](../development/serial-gdb-crash.md#gdb) |
| After a failed pipeline | `get_crash_dump` shows the fault, its cause, and the instruction, see [Crash Analysis](../development/serial-gdb-crash.md#crash-analysis) |
| Without hardware | [QEMU](../tools/virtual-board.md), a virtual board |
| Checked with | `CT-TOOL-GDB-001`: a crash made on purpose is found |

#### OpenOCD

<br/>

!!! info "Blog, in Korean: OpenOCD"
    | Post | Topic |
    |---|---|
    | [FTDI기반의 OpenOCD 설정 (FT2232)](https://ahyuo79.blogspot.com/2020/02/openocd-ftdi-jtag.html) | OpenOCD with an FT2232 |
    | [ESP32 OpenOCD 와 GDB 사용](https://ahyuo79.blogspot.com/2021/04/esp32-openocd.html) | OpenOCD with an ESP32 |

    All posts: [OpenOCD](https://ahyuo79.blogspot.com/search/label/OpenOCD)

Connects a debug probe with JTAG or SWD to the board.

| About | Details |
|---|---|
| **Shows** | Registers of the processor and of the chip |
| **Also does** | Flash and reset |
| How | `read_register`, `flash_firmware`, `reset_target`, see [OpenOCD](../development/serial-gdb-crash.md#openocd) |
| Checked with | `CT-JTAG-*` |

### Trace

Write down what a program calls, while it runs.

#### strace

<br/>

!!! info "Blog, in Korean: strace"
    | Post | Topic |
    |---|---|
    | [strace](https://ahyuo79.blogspot.com/2019/04/strace.html) | Options of `strace`, with examples |

    All posts: [Debug-Trace](https://ahyuo79.blogspot.com/search/label/Debug-Trace)

Writes down each request of a program to the kernel, such as opening a file or waiting.

| About | Details |
|---|---|
| **How** | `step calls --with strace ./app` |
| **Report shows** | Number of the system calls and the time in them, also while waiting |
| Use it when | A program hangs, or is slow without using the processor |
| Checked with | `CT-TOOL-STRACE-001` |

#### ltrace

<br/>

!!! info "Blog, in Korean: ltrace"
    | Post | Topic |
    |---|---|
    | [ltrace](https://ahyuo79.blogspot.com/2018/12/ltrace.html) | Calls of shared libraries with `ltrace` |

    All posts: [Debug-Trace](https://ahyuo79.blogspot.com/search/label/Debug-Trace)

Writes down the calls of library functions, such as `malloc` or `write`.

| About | Details |
|---|---|
| **How** | `step library --with ltrace ./app` |
| **Report shows** | Calls and time of each function |
| Use it when | You want to know how often a program uses a library |
| Checked with | `CT-TOOL-LTRACE-001` |

### Kernel Trace

Look **inside the kernel**, when [`dmesg`, `/proc`, and `/sys`](../linux-analysis.md#kernel-analysis) do not show the cause. The same tools also measure times, so their details are in [Profilers](profilers.md#ftrace).

!!! warning "Kernel trace tools: they need permissions"
    `ftrace` and `bpftrace` work only for `root`, and LTTng needs `root` or the group `tracing` for events of the kernel. Without the permission, the step tells what is missing. All three were tried with the real programs, LTTng only with the events of a program, not with those of the kernel.

#### ftrace

<br/>

Records which program runs when, and each interrupt. It is built into the kernel.

| About | Details |
|---|---|
| **How** | `step late --with ftrace ./app` |
| **Report shows** | The total, and the programs and interrupts that came most often |
| Use it when | A program is late only sometimes, and you want to know what ran instead |
| More | [Profilers: ftrace](profilers.md#ftrace) |

#### bpftrace (eBPF)

<br/>

Runs a small, checked program inside the kernel, which adds up the times there. So it saves little data.

| About | Details |
|---|---|
| **How** | `step wait --with bpftrace ./app`, or [your own program](profilers.md#your-own-ebpf-program) with `--with bpftrace=FILE.bt` |
| **Report shows** | The programs that waited longest for a processor |
| Use it when | A program is late although it has little to compute |
| More | [Profilers: bpftrace](profilers.md#bpftrace-ebpf) |

#### LTTng

<br/>

!!! info "Blog, in Korean: Kernel Trace"
    | Post | Topic |
    |---|---|
    | [ftrace 와 systrace](https://ahyuo79.blogspot.com/2020/05/ftrace-systrace.html) | Links about `ftrace` and `systrace` |
    | [Ecplise 혹은 Trace Compass 의 LTTng 이용](https://ahyuo79.blogspot.com/2020/07/ecplise-lttng-trace-compass.html) | LTTng with Trace Compass |

    All posts: [Debug-Trace](https://ahyuo79.blogspot.com/search/label/Debug-Trace)

Records events of the kernel and of your own app on one time line.

| About | Details |
|---|---|
| **How** | `step long --with lttng ./app` |
| **Report shows** | The most frequent events |
| Use it when | The problem needs a long time to appear |
| More | [Profilers: LTTng](profilers.md#lttng) |

### Memory and Threads

Find mistakes that often stay unnoticed for a long time.

#### memcheck

<br/>

!!! note "`memcheck` and `helgrind`: slow"
    `memcheck` and `helgrind` make a program many times slower, so set `--timeout`, and do not use them for tests of time. They work only for programs of the server. For a tool on a Linux board, use `step packets --ssh "..."`.

!!! info "Blog, in Korean: Memory leaks"
    | Post | Topic |
    |---|---|
    | [메모리 누수 탐지](https://ahyuo79.blogspot.com/2014/03/debug.html) | Ways to find a memory leak |

    All posts: [Debug-Memory](https://ahyuo79.blogspot.com/search/label/Debug-Memory)

Checks each access to memory while the program runs. It is a part of `valgrind`.

| About | Details |
|---|---|
| **How** | `step memory --with memcheck ./app` |
| **Report shows** | Invalid accesses, uninitialized values, and leaks |
| **The step fails for** | **Each memory error**, also memory that is definitely lost, even if the program ends without a message |
| Checked with | `CT-TOOL-MEMCHECK-001`: a leak made on purpose is found |

!!! example "Screen: memcheck finds two mistakes"
    The program writes five numbers into memory for four, and never frees it. It ends without an error message, but `memcheck` finds both. The colors were added for this page.

    ![Output of memcheck: an invalid write in line 8 of app.c, and 16 lost bytes that were requested in line 5](../imgs/test_tools_memcheck.png)

    | On the screen | Meaning |
    |---|---|
    | **`Invalid write of size 4`** | The program wrote 4 bytes where it must not |
    | **`app.c:8`** | The line that did it: look here first |
    | `0 bytes after a block of size 16` | Directly behind the memory, so it is one number too many |
    | **`definitely lost`** | A leak: nobody can free these 16 bytes any more |
    | `app.c:5` | The line that asked for the memory |

    Lines with `malloc` belong to the C library, not to your mistake. The numbers of the lines need a program that was built with `-g`.

#### helgrind

<br/>

Finds data that threads share without a lock. It is also a part of `valgrind`.

| About | Details |
|---|---|
| **How** | `step threads --with helgrind ./app` |
| **The step fails for** | **Each thread error**, also if it went well this time |
| Use it when | A program fails only sometimes |
| Checked with | `CT-TOOL-HELGRIND-001`: a race made on purpose is found |

### Communication

Record what goes over a serial port, the network, or USB.

#### pyserial

<br/>

Reads and writes the UART, where most boards print their messages.

| About | Details |
|---|---|
| **How** | `read_uart_log`, or `step boot --expect "ready"`, see [Serial Port](../development/serial-gdb-crash.md#serial-port) |
| Checked with | `CT-UART-*` |

#### tcpdump

<br/>

!!! danger "Packet captures: they can contain secrets"
    `tcpdump` and `usbmon` record everything on the server while the step runs, also the data of others. The `.pcap` file stays in the result folder and is never published.

!!! warning "`tcpdump`: limits"
    The packets are recorded on the computer, not on the wire, so electrical problems are not visible. Use an [oscilloscope or logic analyzer](test-equipment.md) for these.

!!! info "Blog, in Korean: Network"
    | Post | Topic |
    |---|---|
    | [TCPDUMP 사용법](https://ahyuo79.blogspot.com/2015/09/tcpdump.html) | Options of `tcpdump` |
    | [Android 의 TCPDUMP 설치 및 Linux Tool 설치(bash)](https://ahyuo79.blogspot.com/2015/03/httpsearchme.html) | `tcpdump` on Android |
    | [netstat 의 기본이용법 및 network 문제파악](https://ahyuo79.blogspot.com/2019/03/netstat.html) | `netstat`, and finding network problems |

    All posts: [Debug-Network](https://ahyuo79.blogspot.com/search/label/Debug-Network) · [NET-Packet Sniffer](https://ahyuo79.blogspot.com/search/label/NET-Packet%20Sniffer)

Records the packets of the network while a step or a test runs.

| About | Details |
|---|---|
| **How** | `step network --with tcpdump ./app` |
| **Report shows** | Packets of each connection |
| File | `run-001-profiling-network.pcap` |
| On a Linux board | `tcpdump -i eth0 -c 1000 -w /tmp/board.pcap`, then copy the file. It shows what the board really received |
| Checked with | `CT-NETWORK-002`, not tried with a real board yet |

#### usbmon

<br/>

!!! danger "`usbmon`: not possible in WSL"
    The kernel of WSL is built without `usbmon`. Use a computer with only Linux.

!!! info "Blog, in Korean: USB in Linux"
    | Post | Topic |
    |---|---|
    | [Linux USB Host URB 분석](https://ahyuo79.blogspot.com/2014/11/usb-host-gadget-debug-2.html) | USB transfers (URB) of a Linux host |
    | [Linux USB Descriptor 분석방법-1](https://ahyuo79.blogspot.com/2017/10/linux-usb-1.html) | USB descriptors in Linux 1 |
    | [Linux USB Descriptor 분석방법-2](https://ahyuo79.blogspot.com/2014/11/usb-debug.html) | USB descriptors in Linux 2 |
    | [USB Device Descriptor 기본구조](https://ahyuo79.blogspot.com/2014/10/usb-device-descriptor.html) | How a descriptor is built |
    | [USB OTG (Gadget) 이해 및 설정](https://ahyuo79.blogspot.com/2020/11/usb-device-gadget-cdc.html) | Linux as a USB device: gadget |
    | [USB OTG (Gadget Config FS) 사용법](https://ahyuo79.blogspot.com/2020/11/usb-otg-gadget-config-fs.html) | Gadget with ConfigFS |

    All posts: [IF-USB](https://ahyuo79.blogspot.com/search/label/IF-USB) · [Debug-USB](https://ahyuo79.blogspot.com/search/label/Debug-USB) · [IF-USB-DEVICE](https://ahyuo79.blogspot.com/search/label/IF-USB-DEVICE)

Records the USB transfers. It belongs to the Linux kernel.

| About | Details |
|---|---|
| **How** | `step usb --with usbmon ./app` |
| **Report shows** | Transfers of each USB device. The recording is `run-001-profiling-<step>.usb.pcap`, for Wireshark |
| State | Not tried with a real device yet. **Not possible in WSL** |

#### Wireshark

<br/>

Shows what is in each recorded packet. `tshark` is the same for the terminal.

| About | Details |
|---|---|
| **How** | Copy the `.pcap` file to your PC, and open it |
| In a test | `CT-SNIFFER-005` with `FIXTURE-006`: an ESP32 sends, the [Wi-Fi sniffer](test-equipment.md#wi-fi-sniffer) records, and `tshark` counts the frames. Its numbers must be those of the server |
| Without `tshark` | The test is skipped |

!!! info "Blog, in Korean: Wireshark"
    | Post | Topic |
    |---|---|
    | [Wireshark를 이용하여 Window에서 USB 분석](https://ahyuo79.blogspot.com/2016/04/wireshark-usb.html) | USB with Wireshark on Windows |
    | [Wireshark로 RTSP 와 H.264 분석](https://ahyuo79.blogspot.com/2016/12/wireshark-rtsp-h264.html) | RTSP and H.264 with Wireshark |

    All posts: [Tool-Wireshark](https://ahyuo79.blogspot.com/search/label/Tool-Wireshark)

With `tshark`, after `sudo apt install tshark`:

| Question | Command |
|---|---|
| **How many packets and bytes?** | `tshark -r network.pcap -q -z io,stat,0` |
| **Were packets sent again?** | `tshark -r network.pcap -Y tcp.analysis.retransmission` |
| How long does an answer take? | `tshark -r network.pcap -Y tcp.analysis.ack_rtt -T fields -e tcp.analysis.ack_rtt` |
| Are packets broken? | `tshark -r network.pcap -Y _ws.malformed` |
| Who talks to whom, and how fast? | `tshark -r network.pcap -q -z conv,tcp` |
| Which protocols are used? | `tshark -r network.pcap -q -z io,phs` |
| **Which USB transfers failed?** | `tshark -r usb.pcap -Y "usb.urb_status != 0"` |
| How much data for each USB endpoint? | `tshark -r usb.pcap -T fields -e usb.endpoint_address -e usb.data_len` |

The tests of these tools, what each one analyzes, and its log are in [Tests and Their Logs](profilers.md#tests-and-their-logs).

### In a Fixture

<br/>

A fixture starts and stops `strace`, `vmstat`, or `tcpdump` around a test, so that the test itself can check what they have recorded: `CT-TOOL-STRACE-001`, `CT-TOOL-VMSTAT-001`, and `CT-NETWORK-002`. See [Fixtures](fixtures.md#test-tools-and-profiler-in-a-fixture).

### Setup

<br/>

`lnxdev-cli config --check` shows what is missing, and `lnxdev-cli config --check --install` installs it, see [Tool Installation](../tool-installation.md). By hand:

```bash
sudo apt install gdb gdb-multiarch openocd valgrind strace ltrace tcpdump iverilog ngspice gerbv
```

Install `gtkwave` on the computer with a screen where you look at the waveforms:

```bash
sudo apt install gtkwave
```

`tcpdump` needs a permission to capture. This lets every user of the server capture all of its packets, so do it only on a development server:

```bash
sudo setcap cap_net_raw,cap_net_admin=eip "$(command -v tcpdump)"
```

!!! danger "`usbmon` setup: not possible in WSL"
    The kernel of WSL has no `usbmon`, so this command fails there. See [Limits of WSL](../why-linux.md#limits-of-wsl).

`usbmon` also needs the kernel module, and access to its devices. **WSL does not have it**, because its kernel is built without this module:

```bash
sudo modprobe usbmon
sudo setfacl -m "u:$USER:r" /dev/usbmon*       # until the next restart
```

A tool that is missing or has no permission makes the step fail, and the report shows the reason.

!!! success "Next"
    Measure the performance with the [Profilers](profilers.md).
