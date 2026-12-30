# Profilers

<br/>

!!! abstract "Profilers"
    Find out where **firmware** and **Linux processes** spend their time and memory, how fast the **network** is, and what is slow when a computer **starts**.
    To find out what is **wrong** instead of slow, use the [Test Tools](test-tools.md). Which one to use first is in [Linux Analysis](../linux-analysis.md).

```mermaid
flowchart LR
    FW["Firmware on a real <br/> or virtual board"] --> PF["profile_firmware"]
    MEM["get_memory_usage"] -->|PID| PERF["get_cpu_profile"]
    PF --> OUT["Percent of time <br/> per function"]
    PERF --> OUT

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class FW,MEM entry
    class PF,PERF result
    class OUT focus
```

??? info "Terms: the words on this page"
    | Term | Meaning |
    |---|---|
    | **Profiler** | A program that measures where another program spends its time or memory |
    | **Sample** | One look at the processor: which function runs right now? Many samples give the share of each function |
    | **Hot spot** | A function that needs much of the time |
    | **Program counter** | The register with the address of the running instruction |
    | **ELF file** | The built firmware with the names of its functions |
    | **Heap** | The memory that a program asks for while it runs |
    | **PID** | The number of a running Linux process |
    | **Task** | A part of the firmware that FreeRTOS runs in turn with others |
    | **Throughput** | How much data arrives in a second |
    | **Jitter** | How irregular the packets arrive |
    | **Service** | A program that systemd starts in the background, such as the network |

??? question "Profilers: why they are important"
    | Reason | Example |
    |---|---|
    | **Guesses are often wrong** | The slow function is often not the one that looks complicated |
    | **Only a hot spot is worth the work** | Making a function with 1% of the time twice as fast saves 0.5% |
    | **A board has no spare time** | Firmware that computes too long misses data on the UART, or a deadline |

## Overview

<br/>

| Group | Question | Profiler |
|---|---|---|
| **[Firmware Profilers](#firmware-profilers)** | **Which function of the firmware needs the time?** | [profile_firmware](#profile_firmware) |
|  | **How much time does each task need?** | [FreeRTOS](#freertos) |
| **[Program Profilers](#program-profilers)** | **Which function of a program needs the time?** | [perf](#perf) |
|  | **How often is each function called, and how long does it take?** | [gprof](#gprof), [uftrace](#uftrace) |
|  | **How many instructions does each function need?** | [callgrind](#callgrind) |
|  | **How long does it take, and how much memory does it need?** | [time](#time) |
|  | **Who asks for the memory?** | [massif](#massif) |
| **[Server Monitors](#server-monitors)** | **Is the whole server busy?** | [vmstat](#vmstat) |
|  | **Which process loads the processor and the disk, second by second?** | [pidstat](#pidstat), [iostat](#iostat) |
|  | **Which process uses the most memory?** | [get_memory_usage](#get_memory_usage) |
|  | **How fast is the disk?** | [fio](#fio) |
| **[Kernel Profilers](#kernel-profilers)** | **How late does Linux react in the worst case?** | [cyclictest](#cyclictest) |
|  | **Which program ran when, and which interrupts came?** | [ftrace](#ftrace), [LTTng](#lttng) |
|  | **How long did each program wait for a processor?** | [bpftrace](#bpftrace-ebpf) (eBPF) |
| **[NVIDIA GPU Profilers](#nvidia-gpu-profilers)** | **Does the CPU wait for the GPU, or the GPU for the CPU?** | [Nsight Systems](#nsight-systems) |
|  | **Why is one CUDA kernel slow?** | [Nsight Compute](#nsight-compute) |
| **[Network Profilers](#network-profilers)** | **How fast is the network, and is something lost?** | [iperf3](#iperf3) |
| **[Boot Profilers](#boot-profilers)** | **What is slow when the computer starts?** | [bootchart](#bootchart) |

`--with` belongs to a [step of a pipeline](../tools/pipeline-runner.md#steps). The most important lines are in the report, and the whole output is in `run-001-profiling-<step>.log`. A recording has the ending of its tool, such as `.perf` or `.pcap`. For a program on a Linux board, use `step load --ssh "..."`.

!!! info "Blog, in Korean: Profile and trace"
    | Post | Topic |
    |---|---|
    | [Debug/Profile Tools](https://ahyuo79.blogspot.com/2015/09/debug-tool.html) | Overview of debug and profile tools |
    | [Yocto User Config 의 Profiling and Tracing](https://ahyuo79.blogspot.com/2020/04/yocto-profiling-and-tracing.html) | Profiling and tracing on an embedded Linux |
    | [ftrace 와 systrace](https://ahyuo79.blogspot.com/2020/05/ftrace-systrace.html) | Links about `ftrace` and `systrace` |
    | [Trace Compass](https://ahyuo79.blogspot.com/2019/10/trace-compass.html) | Trace Compass |
    | [Ecplise 혹은 Trace Compass 의 LTTng 이용](https://ahyuo79.blogspot.com/2020/07/ecplise-lttng-trace-compass.html) | LTTng with Trace Compass |

    All posts: [Debug-Profile](https://ahyuo79.blogspot.com/search/label/Debug-Profile) · [Debug-Trace](https://ahyuo79.blogspot.com/search/label/Debug-Trace)

## The Profilers

<br/>

Sorted by what you want to measure:

### Firmware Profilers

<br/>

They look into the **target board**, real or virtual.

#### profile_firmware

!!! note "`profile_firmware`: limits"
    It needs the symbols in the ELF file. QEMU does not model cycle timing, so compare shares, not durations.

Shows in which functions the firmware spends its time.

| About | Details |
|---|---|
| **AI agent** | `profile_firmware` |
| **Pipeline** | `step hot-spots --profile 3`, for 3 seconds |
| Method | Looks many times at the program counter, on a real board through JTAG |
| Checked with | `CT-JTAG-PROFILE-001` |

!!! example "`profile_firmware`: a prompt for the agent"
    Flash hello.elf on BD-Sim_1 and show in which functions it spends its time.

#### On a Real Board

!!! success "`busy` time: checked on 2026-12-26"
    The test firmware works for exactly **25%** of the time in the function `busy`. `CT-JTAG-PROFILE-001` measured **21% to 24%** on the real ESP32, in 4 runs with about 200 samples each. All were a little too low, so do not rely on differences of a few percent.

!!! warning "Board timing: the board runs slower meanwhile"
    The shares stay right, but the times on the board do not. Ask the user first, and do not measure the timing of a signal at the same time.

Name the ELF file that runs on the board: `profile_firmware("BD-ESP32", 25, "/.../esp32_test.elf")`. In a pipeline, `step hot-spots --profile 25` knows it already.

| About | Details |
|---|---|
| **How** | **ESP32 and Cortex-M**: JTAG stops the processor for a moment, reads which function runs, and lets it continue |
| | **ESP32-S3**: JTAG reads the register `DEBUGPC` while the firmware runs. It is **never stopped** |
| How often | ESP32: about 8 times a second, so measure for 20 seconds or more. ESP32-S3: about 11 000 times a second, so 4 seconds are enough |
| Processors | An ESP32 has two; both are counted |
| **Wrong firmware** | An ESP32 tells the checksum of its firmware. If it is another build, nothing is measured, because the names would be wrong |

!!! example "Screen: hot spots of the real ESP32"
    The result of `step hot-spots --profile 10` in the pipeline `PL-ESP32-CI-CD-CT-MULTI-Debug-001`. The colors were added for this page.

    ![Shares of the functions: esp_cpu_wait_for_intr 86.3 percent, busy 11.9 percent, and two others with about 1 percent](../imgs/profiler_hot_spots.png)

    | On the screen | Meaning |
    |---|---|
    | **`esp_cpu_wait_for_intr`** | The processor has nothing to do and waits. A high value is good: the board has time left |
    | **`busy`** | The hot spot: the function of our test firmware that computes on purpose |
    | `0.6%`, `1.2%` | Seen in one or two samples. Do not draw conclusions from it |

    `busy` uses 25% of **one** of the two processors, so about 12.5% of both. The screen shows 11.9%, because 10 seconds give only few samples. Measure longer for a better value.

#### FreeRTOS

Shows how much time each **task** of the firmware needs. FreeRTOS measures it itself, so no JTAG is needed.

| About | Details |
|---|---|
| **How** | The firmware reads the counters of FreeRTOS twice, with 2 seconds between, and sends the difference through the UART |
| Settings of the firmware | `CONFIG_FREERTOS_USE_TRACE_FACILITY` and `CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS` |
| Checked with | `CT-ESP32-005`: the task `work` needs a quarter of one processor. **Passed** on the real ESP32 on 2026-12-26: 25.0% |

!!! success "`busy` time: checked on 2026-12-26"
    Both profilers looked at the same firmware on the real ESP32. The task `work` runs the function `busy` for exactly 25% of the time:

    | Profiler | Measured |
    |---|---|
    | **FreeRTOS** | 25.0% |
    | `profile_firmware`, 209 samples | 23.4% |

!!! tip "`IDLE0` and `IDLE1`: the processors run them when idle"
    They run when nothing else has to be done, one on each processor. A high value is good: this processor has time left.

| | FreeRTOS | [profile_firmware](#profile_firmware) |
|---|---|---|
| **Shows** | Tasks | Functions |
| Needs | A setting in the firmware | JTAG and the ELF file |
| Board meanwhile | Runs almost at full speed | Is stopped again and again; an ESP32-S3 is not |

### Program Profilers

<br/>

They look into **one program** of the server: its time and its memory.

Five profilers show **each function**. Choose by what you need:

| Profiler | Shows for each function | How | Program meanwhile | Needs |
|---|---|---|---|---|
| **[perf](#perf)** | Share of the time | Looks 199 times a second | Almost full speed | Nothing. **Begin with it** |
| **[gprof](#gprof)** | Time, and number of calls | Counts calls, and looks 100 times a second | A little slower | `gcc -pg` |
| **[uftrace](#uftrace)** | Exact time, and number of calls | Records begin and end of each call | Slower with many short functions | `gcc -pg` |
| **[callgrind](#callgrind)** | Number of instructions | Runs the program in a simulated processor | Many times slower | Nothing |
| **[profile_firmware](#profile_firmware)** | Share of the time on the **board** | Looks through JTAG | Is stopped again and again; an ESP32-S3 is not | JTAG and the ELF file |

#### perf

!!! tip "`perf`: it waits instead of computing"
    `perf` shows only the time of the processor. If a program waits for a file or the network, use [strace](test-tools.md#strace).

!!! danger "`perf`: it complains about the kernel in WSL"
    Ubuntu has no `perf` for this kernel. The server finds one that works by itself, see [Limits of WSL](../why-linux.md#limits-of-wsl).

!!! warning "`perf`: it needs a permission"
    `perf` can usually profile only your own processes. If it is refused, check `/proc/sys/kernel/perf_event_paranoid`.

Shows in which functions a program of the server spends the time of the processor.

| About | Details |
|---|---|
| **AI agent** | `get_cpu_profile` for a running process, 1 to 30 seconds |
| **Pipeline** | `step speed --with perf ./app` |
| Use it when | The program computes too long |
| Look at everything | `perf report -i run-001-profiling-speed.perf`, or [as a graph](../tool-installation.md#see-it-as-a-graph) |
| Checked with | `CT-PROFILE-PERF-001` |

#### gprof

Counts how often each function is called, and estimates its time. It comes with the compiler.

| About | Details |
|---|---|
| **Prepare** | Build **and** link the program with `gcc -pg` |
| **Pipeline** | `step functions --with gprof ./app` |
| **Report shows** | Share, seconds, and calls of each function, the slowest first |
| Use it when | A function is perhaps not slow, but called too often |
| Limits | It does not see libraries, and nothing is written when the program crashes |

#### uftrace

Records the begin and the end of **every call**, so its times are exact also for a function that runs only once.

| About | Details |
|---|---|
| **Prepare** | Build the program with `gcc -pg` |
| **Pipeline** | `step functions --with uftrace ./app` |
| **Report shows** | Own time and calls of each function, and its time with the functions that it calls |
| Look at everything | `uftrace graph -d <folder>` shows who calls whom, `uftrace replay -d <folder>` every call in its order, or [as a graph](../tool-installation.md#see-it-as-a-graph) |

```text
195.100 ms big, 1 calls, 195.100 ms with the functions that it calls
44.670 ms small, 20 calls, 44.670 ms with the functions that it calls
```

This is from Server-JH: `small` needs only 2 ms, but it is called 20 times.

!!! note "`uftrace`: `Nothing was measured`"
    The program was built without `-pg`. Clean the project first: old object files are not compiled again by themselves.

#### callgrind

!!! note "`callgrind`: slow"
    `callgrind` makes a program many times slower. It counts instructions and not time, so waiting is not shown: use [perf](#perf) or [strace](test-tools.md#strace) for it.

Counts **every instruction** of a program, for each function. It is a part of `valgrind`.

| About | Details |
|---|---|
| **Pipeline** | `step calls --with callgrind ./app` |
| **Report shows** | The number of instructions, and the functions with the most of them |
| Use it when | You compare two versions: the number is almost the same in each run, but a time is not |
| Look at everything | `callgrind_annotate <file>`, or the program KCachegrind |

#### time

Gives a first overview of one program.

| About | Details |
|---|---|
| **Pipeline** | `step overview --with time ./app` |
| **Report shows** | Time, highest memory, and how often it had to wait |
| Checked with | `CT-PROFILE-TIME-001` |

#### massif

!!! note "`massif`: slow"
    `massif` makes a program many times slower, so set `--timeout`, and do not use it for tests of time.

Shows who asks for the memory. It is a part of `valgrind`.

| About | Details |
|---|---|
| **Pipeline** | `step heap --with massif ./app` |
| **Report shows** | Highest use of the heap, and the function that asked for it |
| Use it when | A program needs too much memory |
| Checked with | `CT-PROFILE-MASSIF-001`: one megabyte more is found |

### Server Monitors

<br/>

They look at the **whole server** and all its processes. If the server is busy, a test can fail although the board is right.

#### vmstat

Shows the load of the whole computer while a step runs.

| About | Details |
|---|---|
| **Pipeline** | `step load --with vmstat ./app` |
| **Report shows** | Processors, memory, and swap |
| Use it when | A program is slow only sometimes |
| Checked with | `CT-TOOL-VMSTAT-001` |

#### pidstat

Shows once a second how much each process uses the processor and the disk.

| About | Details |
|---|---|
| **Pipeline** | `step load --with pidstat ./app` |
| **Report shows** | The processes that needed the processor most on average, with their memory and what they wrote. A command that takes less than a second gives no values |
| Use it when | Another program may disturb the test |
| Package | `sysstat` |

#### iostat

Shows once a second how busy each disk is.

| About | Details |
|---|---|
| **Pipeline** | `step disk --with iostat ./app` |
| **Report shows** | The busiest disks, and the longest time that a write took on average in one second. A command that takes less than a second gives no values |
| Use it when | A program waits although the processor is free |
| Package | `sysstat` |

#### fio

Measures how fast the disk writes one large file, and reads small blocks at random places.

| About | Details |
|---|---|
| **Test** | `run_test("CT-PROFILE-FIO-001")` |
| **Result** | Megabytes per second, reads per second, and the slowest read |
| Use it when | Logs or results are written too slowly, or a memory card may be worn out |
| Package | `fio` |

#### get_memory_usage

!!! info "Blog, in Korean: State of a Linux server"
    | Post | Topic |
    |---|---|
    | [Proc 기본정보 사용](https://ahyuo79.blogspot.com/2017/02/proc.html) | What is in `/proc` |
    | [Kernel dmesg 및 debug 관련정보](https://ahyuo79.blogspot.com/2016/02/kernel-message.html) | Messages of the kernel, `dmesg` |

    All posts: [Debug-Kernel](https://ahyuo79.blogspot.com/search/label/Debug-Kernel) · [Debug-Info](https://ahyuo79.blogspot.com/search/label/Debug-Info)

Lists the Linux processes that use the most memory.

| About | Details |
|---|---|
| **AI agent** | `get_memory_usage`, up to 100 processes, `10` if not set |
| Method | Reads `/proc` |
| Next step | Give the PID to `get_cpu_profile` |

### Kernel Profilers

<br/>

They look **inside the kernel**. Read [`dmesg`, `/proc`, and `/sys`](../linux-analysis.md#kernel-analysis) first: most causes are already there.

!!! warning "Kernel profilers: permissions and what was tried"
    | Profiler | Needs | Tried with the real program |
    |---|---|---|
    | `cyclictest` | Permission for real-time priority | No |
    | `ftrace` | `root`. Access to `/sys/kernel/tracing` is not enough: `trace-cmd` also writes to `/proc/sys/kernel/ftrace_enabled` | **Yes**, on the server as `root` |
    | `bpftrace` | `root` | **Yes**, on the server as `root` |
    | LTTng | Its session daemon; `root` or the group `tracing` for events of the kernel | **Yes**, with the events of a program; not with those of the kernel |

    Without the permission, the test is skipped or the step tells what is missing. `lnxdev-cli config --check` shows it for your server.

#### cyclictest

Measures how late Linux wakes up a program that has to run every millisecond.

| About | Details |
|---|---|
| **Test** | `run_test("CT-PROFILE-CYCLICTEST-001")` |
| **Result** | The average and the longest delay in microseconds, and a picture of how often each delay was seen |
| Look at | **The longest delay**, not the average: one late reaction is enough to miss a deadline |
| Package | `rt-tests` |

#### ftrace

Records which program runs when, and each interrupt. It is built into the kernel.

| About | Details |
|---|---|
| **Pipeline** | `step late --with ftrace ./app` |
| **Report shows** | The total, and the programs and interrupts that came most often |
| Whole trace | `run-001-profiling-*`, a file for `trace-cmd report` or KernelShark |
| **One at a time** | The kernel has one buffer for it. A second step with `ftrace` [waits](../tools/device-locks.md#what-is-reserved) |
| Package | `trace-cmd` |

#### bpftrace (eBPF)

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **eBPF** | The technique: the kernel checks a small program, and then runs it inside itself |
    | **bpftrace** | The tool that starts such programs. This project uses eBPF only with this tool |
    | **Tracepoint** | A named place in the kernel where a program can listen, such as `block:block_rq_issue`. `sudo bpftrace -l` lists them |

Uses **eBPF**: a small, checked program runs inside the kernel and adds up the times there, so that little data has to be saved.

| About | Details |
|---|---|
| **Pipeline** | `step wait --with bpftrace ./app` |
| **Report shows** | The programs that waited longest for a processor, with the longest and the average time |
| Use it when | A program is late although it has little to compute |
| **Your own program** | `step disk --with bpftrace=disk.bt ./app`, see below |
| Package | `bpftrace` |

#### Your own eBPF program

<br/>

Without a file, the step measures the waiting for a processor. For another question, such as "how long does the disk or my driver need?", write a file for `bpftrace` whose name ends in `.bt`, and put it into the project. The path begins in the folder in which the step runs.

This one measures how long the disk needs for each request, `disk.bt`:

```c
tracepoint:block:block_rq_issue { @begin[args->dev, args->sector] = nsecs; }

tracepoint:block:block_rq_complete /@begin[args->dev, args->sector]/ {
    @disk_us = hist((nsecs - @begin[args->dev, args->sector]) / 1000);
    delete(@begin[args->dev, args->sector]);
}

END { clear(@begin); }
```

!!! tip "eBPF program: what it should do"
    Add up in maps (`@name`) and let `bpftrace` print them at the end. A `printf` for each event makes much output, and slows the measured app down.

| Where | How |
|---|---|
| **Script of a pipeline** | `step disk --with bpftrace=disk.bt ./app` |
| TOML file | `profiler = "bpftrace=disk.bt"` |
| **Report shows** | The last 20 lines that the program prints. The whole output is in `run-001-profiling-*` |

#### LTTng

Records events of the kernel and of your own app on one time line, also over a longer time.

| About | Details |
|---|---|
| **Pipeline** | `step long --with lttng ./app` |
| **Report shows** | The most frequent events |
| Without `root` | Only the events that your app sends. The group `tracing` is enough for those of the kernel |
| Look at the whole trace | [Trace Compass](https://ahyuo79.blogspot.com/2019/10/trace-compass.html), post in Korean |
| Packages | `lttng-tools`, `babeltrace2` |

### NVIDIA GPU Profilers

<br/>

They look into a program that computes on a **GPU of NVIDIA**. The other profilers of this page see only the processor.

!!! warning "NVIDIA GPU profilers: only for NVIDIA, not tried yet"
    They need an NVIDIA GPU that Linux can see: a server with such a card, or a Jetson board. The [checklist](../tool-installation.md#the-checklist) looks for it: without one, it says `not possible`.

!!! example "Server-JH GPU: what Nsight Systems needs"
    | What | On 2026-12-29 | Nsight Systems needs |
    |---|---|---|
    | **GPU** | GeForce RTX 2060, of the Turing generation | Turing or newer: **fits** |
    | **Driver of Windows** | 621.47, with CUDA 13.5 | CUDA 12.0, so driver 527.41 or newer: **fits** |
    | GPU visible in WSL | Yes, since this driver. `nvidia-smi` in WSL comes back when WSL is started again | Yes |

    Before, the driver was 457.49, and WSL saw no GPU. Another computer with an old one needs only a newer [driver from NVIDIA](https://www.nvidia.com/drivers/), installed **on Windows**. Never install a driver inside WSL. Look at yours with `nvidia-smi`, on Windows in PowerShell.

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **GPU** | Graphics processor. It computes many equal things at the same time |
    | **CUDA** | How a program uses a GPU of NVIDIA |
    | **CUDA kernel** | A function that runs on the GPU. It has nothing to do with the Linux kernel |
    | **Nsight** | The tools of NVIDIA to debug and measure such programs |

| | Nsight Systems | Nsight Compute |
|---|---|---|
| **Command** | `nsys` | `ncu` |
| **Shows** | The whole program on a time line: processor, GPU, and the copies between them | One CUDA kernel in detail: memory, and how well the GPU is used |
| Program meanwhile | Almost full speed | Much slower, because it runs each kernel several times |
| **Order** | **Begin with it** | Then the slowest kernel |
| GPU | See the [requirements](https://docs.nvidia.com/nsight-systems/InstallationGuide/index.html) of your version | See the [supported GPUs](https://docs.nvidia.com/nsight-compute/ReleaseNotes/topics/gpu-support.html) of your version |

#### Choose by the CUDA Version

<br/>

`nvidia-smi` shows the **CUDA Version** at the top right. It is the newest one that the driver can use. Take the Nsight that fits to it:

| `nvidia-smi` shows | Install |
|---|---|
| **12.0 or newer** | The newest Nsight, from the links below |
| 11.x or older | First a newer driver, if there is one for your GPU. Otherwise the Nsight in the [CUDA Toolkit of this version](https://developer.nvidia.com/cuda-toolkit-archive) |
| **No such command**, on a server with an NVIDIA GPU | First the driver. In WSL, that is the [driver of Windows](https://www.nvidia.com/drivers/) |

Which driver belongs to which CUDA is in the [release notes of CUDA](https://docs.nvidia.com/cuda/cuda-toolkit-release-notes/index.html).

#### Nsight Systems

It shows the whole program over time, on the CPU and the GPU:

| About | Details |
|---|---|
| **Install** | [Download](https://developer.nvidia.com/nsight-systems/get-started) from NVIDIA. For a Jetson board, take it from JetPack |
| **Record** | `nsys profile -o app ./app` writes `app.nsys-rep` |
| **Pipeline** | `step gpu nsys profile -o "$RUN_PREFIX-profiling-gpu" ./app` |
| As text | `nsys stats app.nsys-rep` |
| **As a graph** | Open the file in the program Nsight Systems on your PC |

#### Nsight Compute

!!! tip "Nsight Visual Studio Code Edition: debug CUDA in VS Code"
    The extension **Nsight Visual Studio Code Edition** (`nvidia.nsight-vscode-edition`) stops a CUDA program at a line of its source. It does not measure.

!!! info "Blog, in Korean: Nsight"
    | Post | Topic |
    |---|---|
    | [NVIDIA Nsight Tools (Jetpack 4.2)](https://ahyuo79.blogspot.com/2019/05/nvidia-nsight-tools-jetpack-42.html) | Nsight with a Jetson board |
    | [Nvidia 개발환경-Nsight Tools (JetPack 3.3)](https://ahyuo79.blogspot.com/2019/01/nvidia-nsight-tools-jetpack-33.html) | The same with an older JetPack |
    | [Nsight Eclipse Edition](https://ahyuo79.blogspot.com/2019/07/nsight-eclipse-edition.html) | Nsight in Eclipse |

    All posts: [IDE-Nsight](https://ahyuo79.blogspot.com/search/label/IDE-Nsight)

It looks into a single kernel on the GPU:

| About | Details |
|---|---|
| **Install** | [Download](https://developer.nvidia.com/tools-overview/nsight-compute/get-started) from NVIDIA |
| **Record** | `ncu -o app ./app` writes `app.ncu-rep` |
| **Pipeline** | `step kernels ncu -o "$RUN_PREFIX-profiling-kernels" ./app` |
| As text | `ncu --import app.ncu-rep` |
| **As a graph** | Open the file in the program Nsight Compute on your PC |

### Network Profilers

<br/>

They measure the **connection** between two computers.

#### iperf3

Sends data as fast as possible, and measures how much arrives.

| About | Details |
|---|---|
| **Test** | `run_test("CT-PROFILE-IPERF3-001")` for TCP, `CT-PROFILE-IPERF3-002` for UDP |
| **Result shows** | TCP: speed, and packets that were sent again. UDP: lost packets and jitter |
| Where | The tests run both ends inside the server. For a Linux board as the other end, see [below](#iperf3-with-a-linux-board) |
| Fixture | None: it is a [single part](fixtures.md#a-test-without-a-fixture) |

#### iperf3 With a Linux Board

The server receives, and the board sends. So the board needs no open port. The steps are from the pipeline `PL-Sim_Linux-CD-CT-UART-Boot-001`:

```bash
port=5201
iperf3 -s -1 -B 127.0.0.1 -p "$port" > "$RUN_PREFIX-log-iperf3-server.txt" &      # the server, for one test
step speed --uart "sh -c 'iperf3 -c 10.0.2.2 -p $port -t 3 -f m | awk \"/receiver/ {print \\\"mbits\\\", \\\$7}\"'" --min mbits=10 --timeout 30
```

| Change for a real board | To |
|---|---|
| `10.0.2.2` | The address of the server in the network of the board |
| `-B 127.0.0.1` | The same address, so that the board can reach it |
| `--min mbits=10` | What your network needs, such as `900` for 1 Gbit/s |

Tried with the virtual board on 2026-12-27, not yet with a real one.

!!! example "Screen: speed of TCP inside Server-JH"
    The picture of `CT-PROFILE-IPERF3-001`: 7.2 Gbit/s on average.

    ![Ten bars for the speed of TCP in two seconds, and below them the change from bar to bar as points](../imgs/profiler_iperf3.svg)

    | On the picture | Meaning |
    |---|---|
    | **Blue bars**, above | The speed in each 0.2 seconds, with its value. The axis begins at 0, so the heights can be compared |
    | **Green line** | The average |
    | **Between 6 and 8.5 Gbit/s** | Normal inside a computer: other programs need the processor too |
    | **A much shorter bar** | The sender had to wait: the processor was busy, or packets were lost |
    | **Orange points**, below | The change to the bar before, in percent. Near 0 is steady; far away from 0 is a sudden change |

??? question "`iperf3`: why measure inside the server first"
    It shows the highest speed that the server can reach. A board can never be measured faster than this, so a low value here would make each measurement of a board wrong.

!!! danger "`iperf3`: it fills the network"
    Everybody else in the network has almost no speed meanwhile. The tests stay inside the server, so they disturb nobody.

### Boot Profilers

<br/>

They show what a computer did **while it started**.

#### bootchart

!!! warning "Bootchart: a long bar is not always the reason"
    Services start at the same time. A slow one matters only if others wait for it: `systemd-analyze critical-chain` shows these.

!!! info "Blog, in Korean: Start of Linux"
    | Post | Topic |
    |---|---|
    | [bootchart](https://ahyuo79.blogspot.com/2017/03/bootchart.html) | The program `bootchart` |
    | [dmesg 와 systemd-analyze 비교](https://ahyuo79.blogspot.com/2017/04/systemd-analyze.html) | `dmesg` and `systemd-analyze` compared |
    | [Boot Time 관련 정리](https://ahyuo79.blogspot.com/2017/04/boot-speed.html) | Overview of the boot time |
    | [Linux Boot 속도개선](https://ahyuo79.blogspot.com/2016/10/linux-boot.html) | Make the start of Linux faster |

    All posts: [Debug-BootChart](https://ahyuo79.blogspot.com/search/label/Debug-BootChart) · [Linux-BootTime](https://ahyuo79.blogspot.com/search/label/Linux-BootTime)

One bar for each service, from its begin until it is ready. The program `bootchart` is old: today systemd records the same, and `systemd-analyze` reads it.

| About | Details |
|---|---|
| **Test** | `run_test("CT-PROFILE-SYSTEMD-001")` |
| **Result shows** | When the server was ready, the slowest services, and the picture |
| Is something started again? | No. It reads what systemd has recorded at the last start |
| By hand | `systemd-analyze blame`, `systemd-analyze critical-chain` |
| Fixture | None: it is a [single part](fixtures.md#a-test-without-a-fixture) |

!!! example "Screen: start of Server-JH"
    The picture of `CT-PROFILE-SYSTEMD-001`. The server was ready after 11.0 seconds.

    ![Bars of the twelve slowest services; systemd-tmpfiles-setup is the longest with 7.5 seconds](../imgs/profiler_boot_chart.svg)

    | On the picture | Meaning |
    |---|---|
    | **Left end of a bar** | The service begins |
    | **Length and number** | Seconds until it is ready |
    | **`systemd-tmpfiles-setup`** | The slowest one with 7.5 seconds: it cleans up and creates temporary files. Look here first |
    | Bars that begin only after its end | They may have waited for it |

## Tests and Their Logs

<br/>

Each test uses **one tool**, and its log has the **complete analysis** of this tool below `What <tool> has found`.

| CT_ID | Tool | What it analyzes | Values in the result |
|---|---|---|---|
| `CT-JTAG-PROFILE-001` | **OpenOCD**, through JTAG | Which function of the **firmware** runs, for each processor | `busy_percent`, `samples` |
| `CT-PROFILE-PERF-001` | **perf** | Which function of a program needs the CPU | `functions` |
| `CT-PROFILE-MASSIF-001` | **massif** of valgrind | Who asks for the memory, with file and line | `heap_bytes`, `heap_with_mistake_bytes` |
| `CT-PROFILE-TIME-001` | **GNU time** | Time, memory, and how often the program waited | `seconds`, `memory_kbytes`, `waited` |
| `CT-PROFILE-IPERF3-001` | **iperf3** | Speed of TCP, in each 0.2 s | `mbit_per_s`, `repeated_packets` |
| `CT-PROFILE-IPERF3-002` | **iperf3** | Lost packets of UDP, and how irregular they arrive | `lost_percent`, `jitter_ms` |
| `CT-PROFILE-SYSTEMD-001` | **systemd-analyze** | When each service started, and how long it took | `ready_after_s`, `slowest` |
| `CT-PROFILE-CYCLICTEST-001` | **cyclictest** | How often each delay of the wake-up was seen | `average_us`, `highest_us` |
| `CT-PROFILE-FIO-001` | **fio** | Speed and delay of the disk | `write_mb_per_s`, `read_slowest_us` |
| `CT-TOOL-STRACE-001` | **strace** | Which system calls, how often, and how long | `write_calls`, `read_calls` |
| `CT-TOOL-VMSTAT-001` | **vmstat** | How busy the server is | `load` |
| `CT-TOOL-MEMCHECK-001` | **memcheck** of valgrind | Memory that is never given back | `errors_with_mistake`, `found` |
| `CT-TOOL-HELGRIND-001` | **helgrind** of valgrind | Two threads that use the same data without a lock | `errors_with_mistake`, `found` |
| `CT-TOOL-GDB-001` | **gdb** | The function and the line of a crash | `crash` |
| `CT-TOOL-LTRACE-001` | **ltrace** | Which library functions, how often, and how long | `write_calls`, `most_time` |

The log is `run-001-test-<CT_ID>.log` in the folder of the `RUN_ID`, and on the page of the test in [Execution Results](../tests/index.md).

## In a Fixture

<br/>

The numbers until 0.25.2 are not used any more: `CT-PROFILE-001` is `CT-JTAG-PROFILE-001` now, `002` `PERF-001`, `003` `MASSIF-001`, `004` `TIME-001`, `007` and `008` `IPERF3-001` and `002`, `009` `SYSTEMD-001`, `010` `CYCLICTEST-001`, `011` `FIO-001`. Older results keep them.

`CT-JTAG-PROFILE-001` measures the firmware of the board, and `CT-PROFILE-PERF-001` the test program on the server with `perf`. See [Fixtures](fixtures.md#test-tools-and-profiler-in-a-fixture).

## Setup

<br/>

`lnxdev-cli config --check` shows what is missing, and `lnxdev-cli config --check --install` installs it, see [Tool Installation](../tool-installation.md). By hand:

```bash
sudo apt install linux-tools-generic valgrind time procps iperf3 binutils uftrace
```

A tool that is missing or has no permission makes the step fail, and the log shows the reason.

!!! success "Next"
    Connect interfaces and instruments with [Fixtures](fixtures.md), or run these steps in a [pipeline](../tools/pipeline-runner.md).
