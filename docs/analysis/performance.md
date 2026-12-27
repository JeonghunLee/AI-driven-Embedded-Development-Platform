# Performance Analysis

<br/>

!!! abstract "Performance Analysis"
    It works, but too slowly or too late. This page leads to the right profiler. Each one is explained in [Profilers](../test-framework/profiler.md).
    [Linux Analysis](../linux-analysis.md) · [Firmware Analysis](firmware.md) · [Profilers](../test-framework/profiler.md)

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

| Question | Server, or board with Linux | Firmware without Linux |
|---|---|---|
| **Is everything busy?** | [vmstat](../test-framework/profiler.md#vmstat) | [FreeRTOS](../test-framework/profiler.md#freertos): share of each task |
| **Which program or task?** | [pidstat](../test-framework/profiler.md#pidstat), [iostat](../test-framework/profiler.md#iostat) for the disk | [FreeRTOS](../test-framework/profiler.md#freertos) |
| **Which function?** | [perf](../test-framework/profiler.md#perf), [uftrace](../test-framework/profiler.md#uftrace) | [profile_firmware](../test-framework/profiler.md#profile_firmware) |
| **Is it too late only sometimes?** | [cyclictest](../test-framework/profiler.md#cyclictest), then [ftrace](../test-framework/profiler.md#ftrace) | An instrument, see [Hardware Analysis](hardware.md) |
| Who needs the memory? | [massif](../test-framework/profiler.md#massif) | `CT-ESP32-001` |
| Is the disk slow? | [fio](../test-framework/profiler.md#fio) | - |
| Is the network slow? | [Network Analysis](network.md) | [Network Analysis](network.md) |

## Trust the Numbers

<br/>

| Rule | Reason |
|---|---|
| **Look at the server first** | A test can be late because the server was busy, and not the board |
| **Measure several times** | One run can be an exception. The result pages show the smallest and the largest value |
| **Set a limit** | `step size --max .text=2000 ...` finds the next change that makes it worse, see [Steps](../tools/pipeline.md#steps) |
| Change one thing at a time | Otherwise nobody knows what has helped |
| Compare only the same server | [WSL](../why-linux.md#limits-of-wsl) and a computer with Linux have different times |

!!! warning "A profiler costs time itself"
    `valgrind` makes a program many times slower, and `perf` nearly not at all. So use `valgrind` for mistakes and counts, not for times.

!!! success "Next"
    Is it the network? See [Network Analysis](network.md).
