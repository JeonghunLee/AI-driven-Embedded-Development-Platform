# Performance Analysis

<br/>

!!! abstract "Performance Analysis"
    It works, but too slowly or too late. This page leads to the right profiler. Each one is explained in [Profilers](../test-framework/profilers.md).
    [Linux Analysis](../linux-analysis.md) · [Firmware Analysis](firmware-analysis.md) · [Profilers](../test-framework/profilers.md)

```mermaid
flowchart LR
    S["Too slow"] --> Q1["1. WHERE? <br/> server, board, <br/> or network"]
    Q1 --> Q2["2. WHICH <br/> program or task?"]
    Q2 --> Q3["3. WHICH <br/> function?"]
    Q3 --> Q4["Change one thing, <br/> measure again"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class S entry
    class Q1,Q2,Q3 focus
    class Q4 result
```

!!! info "How to read the picture"
    Go from the large to the small. A slow function is worth nothing if the real reason is another program that needs the processor.

## Which Profiler

<br/>

A **profiler** measures where the time or the memory goes. Begin with the first line that fits, and go down only when it does not answer the question:

| Question | Server, or board with Linux | Firmware without Linux |
|---|---|---|
| **Is everything busy?** | [vmstat](../test-framework/profilers.md#vmstat) | [FreeRTOS](../test-framework/profilers.md#freertos): share of each task |
| **Which program or task?** | [pidstat](../test-framework/profilers.md#pidstat), [iostat](../test-framework/profilers.md#iostat) for the disk | [FreeRTOS](../test-framework/profilers.md#freertos) |
| **Which function?** | [perf](../test-framework/profilers.md#perf), [uftrace](../test-framework/profilers.md#uftrace) | [profile_firmware](../test-framework/profilers.md#profile_firmware) |
| **Is it too late only sometimes?** | [cyclictest](../test-framework/profilers.md#cyclictest), then [ftrace](../test-framework/profilers.md#ftrace) | An instrument, see [Hardware Analysis](hardware-analysis.md) |
| Who needs the memory? | On the whole server: `get_memory_usage`. In one program: [massif](../test-framework/profilers.md#massif) | `CT-ESP32-001` |
| Is the disk slow? | [fio](../test-framework/profilers.md#fio) | - |
| Is the network slow? | [Network Analysis](network-analysis.md) | [Network Analysis](network-analysis.md) |

## All Profilers

<br/>

| Profiler | Shows | Start it with | Test | Tried with the real program or board |
|---|---|---|---|---|
| **[profile_firmware](../test-framework/profilers.md#profile_firmware)** | Share of each function of the firmware | `step hot-spots --profile 25` | `CT-JTAG-PROFILE-001` | **Yes**, ESP32 |
| **[FreeRTOS](../test-framework/profilers.md#freertos)** | Share of each task | The test | `CT-ESP32-005` | **Yes**, ESP32 |
| **[perf](../test-framework/profilers.md#perf)** | Share of each function of a program | `--with perf`, `get_cpu_profile` | `CT-PROFILE-PERF-001` | **Yes** |
| [gprof](../test-framework/profilers.md#gprof), [uftrace](../test-framework/profilers.md#uftrace) | Time and number of calls | `--with gprof`, `--with uftrace` | - | **Yes** |
| [callgrind](../test-framework/profilers.md#callgrind) | Instructions of each function | `--with callgrind` | - | **Yes** |
| **[massif](../test-framework/profilers.md#massif)** | Who asks for the memory | `--with massif` | `CT-PROFILE-MASSIF-001` | **Yes** |
| [time](../test-framework/profilers.md#time) | Time and memory of the whole program | `--with time` | `CT-PROFILE-TIME-001` | **Yes** |
| [vmstat](../test-framework/profilers.md#vmstat) | Load of the whole server | `--with vmstat` | `CT-TOOL-VMSTAT-001` | **Yes** |
| [pidstat](../test-framework/profilers.md#pidstat), [iostat](../test-framework/profilers.md#iostat) | Load of each process, and of the disk | `--with pidstat`, `--with iostat` | - | **Yes**, in the CI |
| [fio](../test-framework/profilers.md#fio) | Speed of the disk | The test | `CT-PROFILE-FIO-001` | **Yes**, in the CI |
| [cyclictest](../test-framework/profilers.md#cyclictest) | How late Linux reacts | The test | `CT-PROFILE-CYCLICTEST-001` | No: it needs a permission |
| [ftrace](../test-framework/profilers.md#ftrace), [bpftrace](../test-framework/profilers.md#bpftrace-ebpf) | What the kernel did, and who waited | `--with ftrace`, `--with bpftrace` | - | **Yes**, only as `root` |
| [LTTng](../test-framework/profilers.md#lttng) | Events over a long time | `--with lttng` | - | **Yes**, only events of a program |
| [Nsight Systems, Nsight Compute](../test-framework/profilers.md#nvidia-gpu-profilers) | What an NVIDIA GPU does | By hand, or as the command of a step | - | No: the driver on Server-JH is too old |
| **[iperf3](../test-framework/profilers.md#iperf3)** | Speed of the network, and lost packets | The test | `CT-PROFILE-IPERF3-001`, `CT-PROFILE-IPERF3-002` | **Yes**, inside the server |
| [bootchart](../test-framework/profilers.md#bootchart) | What is slow at the start | The test | `CT-PROFILE-SYSTEMD-001` | **Yes**, on the server |

`--with` stands before a command in a [step of a pipeline](../tools/pipeline-runner.md#steps): `step speed --with perf ./app`.

### Example: the Firmware Is Too Slow

Each step narrows down where the time goes:

| Step | Profiler | What the real ESP32 answered |
|---|---|---|
| 1. Which task? | `CT-ESP32-005`, FreeRTOS | The task `work` needs 25.0 % of one processor |
| 2. Which function? | `CT-JTAG-PROFILE-001`, `profile_firmware` | `busy`, with 23.4 % |
| 3. Is it better now? | The same test after the change, with the same number of seconds | Differences of a few percent mean nothing |

The AI agent measures memory, tasks, and functions, one after another, with `run_pipeline("PL-ESP32-CT-MULTI-Profile-001")`, after your approval.

### A Profiler in a Fixture

!!! tip "Timing: exact times need an instrument"
    A profiler looks only now and then, and slows the program down. For a time in microseconds, let the firmware switch a pin and measure it from outside, see [Measure With a Fixture](firmware-analysis.md#measure-with-a-fixture).

A profiler alone shows that something is slow. Together with an interface, a [fixture](../test-framework/fixtures.md#test-tools-and-profiler-in-a-fixture) shows **what the board did meanwhile**:

| Fixture | Combines | Answers | Real board |
|---|---|---|---|
| **`FIXTURE-018`** | UART + JTAG + `profile_firmware` | In which function is the firmware while it talks? | **Passed**, ESP32 |
| **`FIXTURE-019`** | UART + `perf` + `vmstat` + `strace` | Is the board slow, or the server that tests it? | **Passed**, ESP32 |
| `FIXTURE-021` | UART + `massif` + `time` and other tools | How much time and memory does a program need that talks to the board? | **Passed**, ESP32 |
| `FIXTURE-014` | Network + `tcpdump` + `perf` | Is the network slow, or the program? | Ready, **not tried** |

## Trust the Numbers

<br/>

!!! warning "Profiler: it costs time itself"
    `valgrind` makes a program many times slower, and `perf` hardly at all. So use `valgrind` for mistakes and counts, not for times.

| Rule | Reason |
|---|---|
| **Look at the server first** | A test can be late because the server was busy, and not the board |
| **Measure several times** | One run can be an exception. The result pages show the smallest and the largest value |
| **Set a limit** | `step size --max .text=2000 ...` finds the next change that makes it worse, see [Steps](../tools/pipeline-runner.md#steps) |
| Change one thing at a time | Otherwise nobody knows what has helped |
| Compare only the same server | [WSL](../why-linux.md#limits-of-wsl) and a computer with Linux have different times |

!!! success "Next"
    Is it the network? See [Network Analysis](network-analysis.md).
