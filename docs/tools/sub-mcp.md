# Sub MCP

<br/>

!!! abstract "Sub MCP"
    The **Slaves**: each one does the single jobs of one area for the [Main MCP](main-mcp.md) and keeps its own status.
    For known steps that repeat, use a [pipeline](pipeline-runner.md) instead.

## What Is a Sub MCP

<br/>

A Sub MCP is a **specialist** for one area, such as building or debugging. It gives the Linux native tools of its area to the AI agent as MCP tools. **A board or an instrument has one job at a time**; the Build MCP can do several, one for each `CI_ID` with its own build folder, and the Profiling MCP too.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    AGENT["AI Agent"] ==> SSH["SSH <br/> to the server"]
    subgraph MM["MAIN MCP: Master"]
        CON["lnxdev-agent_mcp <br/> STDIO, one for each agent"] ==>|local socket| MAIN["lnxdev-main_mcp <br/> status, channels, <br/> and phases, <br/> one for all agents"]
    end
    SSH ==>|STDIO| CON
    subgraph Sub["SUB MCP: Slaves"]
        M1["Build MCP"]
        M2["Profiling MCP"]
        M3["Target Board MCP <br/> one for each board"]
        M4["Debug MCP"]
        M5["Equipment MCP <br/> one for each instrument"]
        M7["Local LLM MCP"]
        M11["Patch MCP <br/> bugs, patches, <br/> changes in a build"]
        M9["Monitor MCP <br/> checks the others"]
        M12["Docker MCP <br/> images for the builds"]
        M10["CLI MCP <br/> commands, last in line"]
        M8["GitHub MCP, official <br/> issues, no board needed"]
    end
    subgraph Native["Linux native tools"]
        N1["make, gcc, pytest"]
        N2["perf, valgrind, strace, tcpdump"]
        N3["ssh, openocd, pyserial, QEMU"]
        N4["gdb-multiarch, openocd"]
        N5["SCPI, WaveForms SDK, Logic 2 API"]
        N6["git"]
        N7["ollama"]
        N8["github-mcp-server"]
        N9["docker"]
    end
    MAIN --> M1 & M2 & M3 & M4 & M5 & M7 & M11
    M9 -->|reports| MAIN
    M12 -->|reports| MAIN
    CMD["Command <br/> in a terminal"] --> M10 -->|registers| MAIN
    M1 --> N1
    M2 --> N2
    M3 --> N3
    M4 --> N4
    M5 --> N5
    M11 --> N6
    M7 --> N7
    M12 --> N9
    SSH -->|STDIO| M8 --> N8

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class MAIN focus
    class CON,M1,M2,M3,M4,M5,M7,M8,M9,M10,M11,M12 mcp
    class N1,N2,N3,N4,N5,N6,N7,N8,N9 native
    class AGENT,SSH,CMD entry
    style MM fill:#f08c0011,stroke:#f08c00,stroke-width:3px
    style Sub fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style Native fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

!!! info "Sub MCP connection: how the AI agent reaches a Sub MCP"
    | Step | Connection |
    |---|---|
    | **1. AI agent to the Main MCP** | **STDIO through SSH**: the agent starts `lnxdev-agent_mcp` on the server with SSH, and talks to it through its standard input and output |
    | **2. Inside the Main MCP** | STDIO belongs to one agent only, but all agents need the **same** status. So each agent has its own `lnxdev-agent_mcp`, and all of them ask the one `lnxdev-main_mcp` through a local Unix socket |
    | **3. Main MCP to the Sub MCP** | The Main MCP starts the Sub MCP and gives it the job, if the device is free |

    The agent never talks to a Sub MCP directly. The only exception is the **GitHub MCP**, `lnxdev-github-mcp`: it needs no device of this server.

!!! info "GitHub MCP: it does not commit"
    It reads and writes **issues** on the website, and needs no board. **Commit and push** is done by the command `git`, with a token or an SSH key, see [GitHub MCP](#github-mcp).

    An issue is only a **request**: `lnxdev-mcp-issues` brings it to the Main MCP, which registers it and gives the board, see [GitHub Issue-driven Workflow](github-issue-driven-workflow.md).

!!! info "Monitor MCP: it is also a Sub MCP"
    It is one of the Slaves of the Main MCP, but does no jobs, so it has no Linux tools of its own: it **checks the other Sub MCPs**. The Main MCP starts it together with itself, see [Monitor MCP](monitor.md#monitor-mcp).

!!! info "CLI MCP: it is the Sub MCP for commands"
    `lnxdev-cli run` goes through it to the Main MCP. So the Main MCP knows every job, also from a terminal, and an agent or a GitHub issue [comes first](device-locks.md#commands-come-last).

??? question "Sub MCPs: why use them?"
    | Reason | What it means |
    |---|---|
    | **A single new question** | The agent reads one register or one log, looks at the answer, and decides on the next step |
    | **Clear status** | `get_mcp_status` shows which area is free, in use, or missing a tool or a cable |
    | Work side by side | An area that nobody uses stays free while another one works |
    | Clear results | The agent gets a short answer instead of the raw output of a tool |
    | Easy to extend | A new board or instrument belongs to one area and does not change the others |

#### Rules

--8<-- "README.md:sub-mcp-tools"

--8<-- "README.md:sub-mcp-limits"

### Status, Channel, and Phase

<br/>

**Each Sub MCP has its own channels.** It watches their phases, gets its status from them, and reports all of it to the Main MCP:

```mermaid
---
config:
  flowchart:
    wrappingWidth: 320
    nodeSpacing: 18
    rankSpacing: 40
    padding: 8
    subGraphTitleMargin:
      top: 4
      bottom: 6
---
flowchart LR
    subgraph T1["Target Board MCP BD-ESP32, Status: busy"]
        direction LR
        A1["1#46; Channel: IF-TA-UART-ESP32 <br/> - Phase: busy"]
        A2["2#46; Channel: IF-TA-JTAG-ESP32 <br/> - Phase: busy"]
        A1 ~~~ A2
    end
    subgraph T3["Target Board MCP BD-ESP32_S3, Status: idle"]
        direction LR
        A3["1#46; Channel: IF-TA-UART-ESP32_S3 <br/> - Phase: new"]
    end
    subgraph E1["Equipment MCP digilent, Status: idle"]
        direction LR
        E4["1#46; Channel: IF-EQ-SCOPE-DIGILENT-1 <br/> - Phase: idle"]
    end
    subgraph E2["Equipment MCP wifi-sniffer, Status: error, Reason: no USB device"]
        direction LR
        E3["1#46; Channel: IF-EQ-USB-CDC-WIFI-SNIFFER <br/> - Phase: missing"]
    end
    subgraph B["Build MCP, Status: used"]
        direction LR
        W1["No channel <br/> runs CI-ESP32-001 <br/> for BD-ESP32"]
    end
    MAIN["MAIN MCP <br/> Status: used"]
    T1 ==>|report| MAIN
    T3 ==>|report| MAIN
    E1 ==>|report| MAIN
    E2 ==>|report| MAIN
    B ==>|report| MAIN

    classDef idle fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef busy fill:#e6498033,stroke:#e64980,stroke-width:2px
    classDef new fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef missing fill:#e0313155,stroke:#e03131,stroke-width:3px,stroke-dasharray:5 5
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class E4 idle
    class A1,A2 busy
    class A3 new
    class E3 missing
    class MAIN focus
    style T1 fill:#7048e822,stroke:#7048e8,stroke-width:3px
    style T3 fill:#7048e822,stroke:#7048e8,stroke-width:3px
    style E1 fill:#7048e822,stroke:#7048e8,stroke-width:3px
    style E2 fill:#7048e822,stroke:#7048e8,stroke-width:3px
    style B fill:#7048e822,stroke:#7048e8,stroke-width:3px
```

Each violet box is one Sub MCP with its own channels: green `idle`, pink `busy`, blue `new`, red `missing`. The Build MCP has none, and names the `CI_ID` that runs. What the Main MCP makes of all of them is in [Main MCP](main-mcp.md#status-channel-and-phase).

**Three words describe everything that is in use:**

<!-- --8<-- [start:three-words] -->
| Word | Belongs to | What it is | Values |
|---|---|---|---|
| **Status** | An **MCP**: the Main MCP, or a Sub MCP | The state of this MCP | `idle`, `used`, `busy`, `error` |
| **Channel** | A Sub MCP | **A resource, that is a device or a part of it**, which only one job can use at a time, e.g. a **USB channel** with a UART, a JTAG, or an instrument | Its **name**, no ID: `IF-TA-UART-ESP32-0403:6010-B` |
| **Phase** | A **channel** | The state of this channel | `idle`, `busy`, `new`, `missing` |

**Status and phase are not the same:** an MCP has a status, a channel has a phase. An MCP gets its status from the phases of its channels, and is also `error` when a program that it needs is missing.
<!-- --8<-- [end:three-words] -->

**Status of a Sub MCP:**

<!-- --8<-- [start:sub-status] -->
| Status | Meaning | Another job |
|---|---|---|
| `idle` | Nobody uses it | Starts at once, if its other channels are free too |
| `used` | **A part of it** is in use | Still fits |
| **`busy`** | **All of its resources** are in use. A board or an instrument belongs to one job, so it is `busy` at once | Waits |
| `error` | A tool or a cable is missing, always with its `reason` | [Is refused at once](main-mcp.md#errors-before-the-start) |
<!-- --8<-- [end:sub-status] -->

**A pipeline is not a status.** Its name, its `RUN_ID`, and its step are in the lines below the status.

**Channel of a Sub MCP: a resource that only one job can use at a time.** What each kind means:

<!-- --8<-- [start:channel-kinds] -->
| Channel | The resource | Sub MCP | HIL or MOCK | Used by |
|---|---|---|---|---|
| **UART** | The serial port of a board: its log and its commands | Target Board | HIL, and MOCK with a virtual board | `CD_ID`, `CT_ID` |
| **JTAG** | The debug connection of a board: flash, GDB, registers | Target Board | HIL | `CD_ID`, `CT_ID` |
| **MAC** | The network connection to a board, for SSH | Target Board | HIL | `CD_ID`, `CT_ID` |
| **USB** | A whole instrument, such as an oscilloscope or the Wi-Fi sniffer | Equipment | HIL | `CT_ID` |
| **SPI, I2C, FIFO, ...** | One channel of an FTDI chip that is used to test or measure | Equipment | HIL, and MOCK in a test with `mock` | `CT_ID` |
<!-- --8<-- [end:channel-kinds] -->

<!-- --8<-- [start:ci-cd-no-channel] -->
!!! tip "CI, CD, and CT are IDs, no channels: only `IF-` is a channel"
    The ID of CI and CD has the **target board** and a **number**, such as `CI-ESP32-001`. So it exists only once, and **the same ID never runs twice at the same time**.

    | | Checks channels before it starts? | What it reserves |
    |---|---|---|
    | **CI** | **No**: it is the ID of a target project and only builds files, so different ones run in parallel | Its `CI_ID`, and its `build_folder` in the source. Without `build_folder`, the whole source |
    | **CD** | **Yes**, those of its board: `IF-TA-JTAG-*`, `IF-TA-UART-*`. One `busy`: it waits. One `missing`: `error` | Its `CD_ID`, and the whole board |
    | **CT**, `hil` | **Yes**, those of its board and instruments: `IF-TA-*`, `IF-EQ-*` | The board and the instruments |
    | **CT**, `mock` | No device: it gets a simulated `IF-MO-*` | Nothing real |

!!! example "Builds: three builds of one source run at once"
    `CI-ESP32-001`, `CI-ESP32-002`, and `CI-ESP32S3-001` are all in the source `esp32-test-firmware`, but each one is for another target board and has [its own `build_folder`](../pipeline/ci-cd-ct.md#define-a-ci_id): `build-board`, `build-sim`, and `build-s3`. So they run **at the same time**. While they run, no agent and no patch can reserve or change this source.
<!-- --8<-- [end:ci-cd-no-channel] -->

**One chip can have several channels.** The FT2232H of a board is one USB device, but its JTAG (A) and its UART (B) are two channels. A job always gets **all channels of its board together**, because JTAG stops the processor, and then the UART is silent. Channels of different boards and instruments are used in parallel.

**One instrument can have several functions.** The Analog Discovery 2 is many instruments in one, and has 12 channels, such as `IF-EQ-SCOPE-DIGILENT-1` and `IF-EQ-WAVE-DIGILENT-1`. **One job gets all of them**, and can use the parts of the device at the same time:

<!-- --8<-- [start:instrument-functions] -->
| Part of the Analog Discovery 2 | Functions that share it | At the same time with |
|---|---|---|
| **Analog in**, 2 inputs | Oscilloscope, voltmeter, spectrum | All other parts |
| **Analog out**, 2 outputs | Wave generator | All other parts; network and impedance analyzer need it together with analog in |
| **Digital in**, 16 pins | Logic analyzer | All other parts |
| **Digital out**, the same 16 pins | Pattern generator | All other parts; SPI and I2C need it together with digital in |
| **Supplies**, V+ and V- | Power supply | All other parts |

| Who | Today |
|---|---|
| **One job, several functions** | **Works**: the [fixtures](../test-framework/fixtures.md) `FIXTURE-027` to `FIXTURE-032`, such as wave generator with oscilloscope, or oscilloscope with logic analyzer |
| **Two jobs, one function each** | **No, the second one waits**: only one program can open the device, so all its channels are reserved together. **Planned:** the Equipment MCP opens it and shares it |
<!-- --8<-- [end:instrument-functions] -->

**Name of a channel**, explained part by part in [Channel Naming](mcp-id-channel-management.md#channel-naming):

<!-- --8<-- [start:channel-names] -->
| Channel | Name | Example |
|---|---|---|
| **Target board**, HIL | `IF-TA-<kind>-<board>-<USB ID>` | `IF-TA-UART-ESP32_S3-10c4:ea60` |
| A chip with several channels | The same, and its letter at the end | `IF-TA-UART-ESP32-0403:6010-B` |
| A board in the network | The name in `ifconfig` instead of the USB ID | `IF-TA-MAC-<board>-eth0` |
| **Equipment**, HIL | `IF-EQ-<function>-<INSTRUMENT>-<USB ID>`, from `add_channels` of its file | `IF-EQ-LOGIC-DIGILENT-0403:6014` |
| **MOCK** | `IF-MO-<kind>-<virtual board or CT_ID>` | `IF-MO-UART-Sim_1` |
<!-- --8<-- [end:channel-names] -->

**Phase of a channel: the state of this resource now.** There are only four:

<!-- --8<-- [start:phases] -->
| Phase | Meaning |
|---|---|
| `idle` | Free |
| **`busy`** | A job uses it, so nobody else can; the lines above name the job with its `RUN_ID`, or the agent that has reserved it |
| **`new`** | It was just registered, or connected again. For about 2 seconds nobody can use it, because Linux is still setting its permissions |
| **`missing`** | Its cable or its board is gone, with the place where it was |
<!-- --8<-- [end:phases] -->

!!! danger "Phase `missing`: a job that needs this channel gets an `error` before it starts"
    1. A **Sub MCP** sees that the resource is gone. The **phase** of the channel is `missing`, and its own **status** is `error`, with the reason.
    2. The **Main MCP** knows the channels of each job, and [refuses](main-mcp.md#errors-before-the-start) those that need this one: a pipeline, a `CD_ID`, or a test. A `CI_ID` needs no channel. Nothing runs. All other jobs start as usual.

    | Sub MCP | Channel with the phase `missing` | Jobs that get the `error` |
    |---|---|---|
    | **Target Board MCP** | UART or JTAG of a board | Each pipeline, `CD_ID`, and test with this board |
    | **Equipment MCP** | USB of an instrument | Each pipeline and test that measures with it |

    **A missing program is no phase**, because no channel is gone: without Docker and without the compiler, a `CI_ID` gets the same kind of `error`, with this reason.

!!! tip "Same channel: wait. Different channels: at the same time"
    The Main MCP knows the channels of a pipeline **before it starts**. So you can start several at once: those without a common channel, build folder, or whole source run in parallel, and the others wait and start by themselves.

See it with `lnxdev-cli status`, see [an example](main-mcp.md#tools). How the channels are registered is in [Channels](device-locks.md#channels).

The rules for the names, how a phase changes, and an example with four runs are in [MCP ID & Channel Management](mcp-id-channel-management.md#status-channel-phase).

## The Sub MCPs

<br/>

**These are all: 11 Sub MCPs.** Each name leads to its description below.

| Sub MCP | What it does | Its channels | Today |
|---|---|---|---|
| **[Build MCP](#build-mcp)** | CI: build, unit test, RTL simulation | None: one build in each build folder | Yes |
| **[Target Board MCP](#target-board-mcp)** | CD and CT: deploy, flash, test, and logs, one for each board | `IF-TA-*`, and `IF-MO-*` of a virtual board | Yes |
| **[Debug MCP](#debug-mcp)** | GDB, registers, crash dump | Those of the board | Yes |
| **[Profiling MCP](#profiling-mcp)** | CPU, memory, packets | None: up to 8 jobs | Yes |
| **[Equipment MCP](#equipment-mcp)** | Measures, one for each instrument: today Digilent, Saleae, FTDI, Wi-Fi sniffer, power supply, and multimeter | `IF-EQ-*`, and `IF-MO-*` of a test with `mock` | Yes |
| **[Patch MCP](#patch-mcp)** | Bugs, patches, and the changes in a build | None: only records | Yes |
| **[Docker MCP](#docker-mcp)** | The images for the builds | None: one build for every 4 processors | Yes, always running |
| **[Local LLM MCP](#local-llm-mcp)** | Hands easy work to the local LLM | None: a queue | Yes |
| **[Monitor MCP](#monitor-mcp)** | Checks the others, and finds dead channels | Reports all of them | Yes, always running |
| **[CLI MCP](#cli-mcp)** | Commands in a terminal, last in line | Those of its job | Yes |
| **[GitHub MCP](#github-mcp)** | Reads and writes issues. The test of an issue is requested from the Main MCP | None | Yes |

??? info "Sub MCP processes: which ones run as their own processes?"
    The **Build MCP**, the **Profiling MCP**, the **Local LLM MCP**, and the **Target Board MCPs** and **Equipment MCPs**, one for each reserved board or instrument, are processes of their own, which the Main MCP starts. Each one starts with its first job. The **Monitor MCP** and the **Docker MCP** always run. The process of a board also does its debug and firmware profiling jobs.
    The Debug MCP has no process of its own, because only one process can hold the connection to a board. The CLI MCP has none either: the command itself does the work. The Patch MCP only reads and writes records, so it needs none.

**Not a Sub MCP, but also in `lnxdev-cli status`,** because only one job, or a limited number, can use them:

| Entry | What it is |
|---|---|
| **Pipeline Runner** | It runs the steps of a pipeline. Its run is shown at each Sub MCP that it uses, see [Pipeline Runner](pipeline-runner.md) |
| **Project** | A folder in `target_projects`: only one agent changes it at a time |
| **Mock tests** | How many tests with `mock` fit at the same time: one for each processor |

### Build MCP

CI: build, unit test, and RTL simulation.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["MAIN MCP"] --> M["BUILD MCP <br/> status, <br/> which CI_ID runs"]
    subgraph Do["Does"]
        D0["Build"]
        D1["Unit test"]
        D2["RTL simulation"]
    end
    subgraph With["Linux native tools"]
        N0["make, cmake, ninja <br/> gcc"]
        N1["pytest"]
        N2["iverilog, cocotb"]
    end
    O["Firmware, <br/> test result"]
    M --> D0 & D1 & D2
    D0 --> N0
    D1 --> N1
    D2 --> N2
    N0 & N1 & N2 --> O

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0,N1,N2 native
    class O result
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

| | Tools |
|---|---|
| **Build** | `build_project`, `get_build_status` |
| **RTL simulation** | `run_rtl_simulation`, `get_waveform` |

`run_rtl_simulation` searches the **whole** output for errors, so an early `ERROR` also fails a testbench that prints a lot after it. The tool returns only the end of the output, and the errors with their line numbers. `get_waveform` reads the signals:

| Value | Meaning | In the picture |
|---|---|---|
| `0`, `1`, or a number | The signal has this value | A line, low or high |
| **`x`** | **Unknown**, for example a register without a reset. A bus is also `x` if only some of its bits are known | A filled box with **X** |
| **`z`** | **Not driven** (high impedance), for example an output that is switched off | A dashed line in the middle with **Z** |

`x` and `z` are never shown as low. The letters need some space: for a short part, look at the times in the answer.

`build_project` builds and verifies a [`CI_ID`](../pipeline/ci-cd-ct.md#define-a-ci_id) and keeps the build for CD, for example to check whether a change compiles. It needs no board and no lock.

| `pipeline` | What happens |
|---|---|
| **A `CI_ID`**, such as `CI-HELLO-001` | Its steps, and the build is kept for CD |
| A table `[pipelines.PL-<name>.build]` in `target_boards.toml` | Only its `build` steps run |
| A pipeline with a script, such as `PL-Sim_1-CI-CD-CT-MULTI-Hello-001` | Refused: its steps are known only while it runs. Use its `CI_ID` |
| A `CD_ID` | Refused: it writes onto a board |

- The same pipeline never builds twice in one directory at the same time, also not while a pipeline run uses it.
- The logs are in `result/<BOARD_ID>/<time>-<CI_ID>`, or `<time>-<pipeline>-build` for the build steps of a pipeline. The latter do not count in the failure rate of the pipeline.
- The commands get the search path (`PATH`) of the agent, but none of its other environment variables.
- A build ends when the agent disconnects. If the Build MCP ends during a build, the build fails with the reason and is not repeated.

### Target Board MCP

CD and CT of one board, and its logs. **Every board has its own**, also a virtual one.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["MAIN MCP"] --> M["TARGET BOARD MCP <br/> one for each board <br/> status, channels: <br/> IF-TA-, IF-MO-"]
    subgraph Do["Does"]
        D0["CD <br/> deploy, flash, reset"]
        D1["CT <br/> target test"]
        D2["Collect logs <br/> UART, /proc, /sys"]
    end
    subgraph With["Linux native tools"]
        N0["openocd <br/> qemu-system"]
        N1["ssh"]
        N2["pyserial"]
    end
    O["Board <br/> MOCK or HIL"]
    M --> D0 & D1 & D2
    D0 --> N0
    D1 & D2 --> N1
    D1 & D2 --> N2
    N0 & N1 & N2 --> O

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0,N1,N2 native
    class O target
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

| | Tools |
|---|---|
| **Today** | `flash_firmware`, `reset_target`, `read_uart_log`, `write_uart`, see [Virtual Board](virtual-board.md) and [Serial, GDB, and Crash Analysis](../development/serial-gdb-crash.md) |
| **Tests** | `get_test_list`, `run_test`, `get_test_result`, `stop_test`, see [Run a Test](../pytest-framework.md#run-a-test) |

#### Mock and HIL

--8<-- "README.md:mock-hil"

### Debug MCP

GDB, registers, and crash dumps.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["MAIN MCP"] --> M["DEBUG MCP"]
    subgraph Do["Does"]
        D0["GDB session"]
        D1["Registers, memory"]
        D2["Crash dump"]
    end
    subgraph With["Linux native tools"]
        N0["gdb-multiarch"]
        N1["openocd, QEMU"]
        N2["addr2line"]
    end
    O["Board"]
    M --> D0 & D1 & D2
    D0 --> N0
    D1 & D2 --> N1
    D2 --> N2
    N0 & N1 & N2 --> O

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0,N1,N2 native
    class O target
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

| | Tools |
|---|---|
| **Today** | `run_gdb`, `read_register`, `get_crash_dump`, see [Serial, GDB, and Crash Analysis](../development/serial-gdb-crash.md) |
| Not tried yet | The crash dump of a real Cortex-M |

### Profiling MCP

Where firmware and Linux processes spend their time.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["MAIN MCP"] --> M["PROFILING MCP"]
    subgraph Do["Does"]
        D0["CPU, functions"]
        D1["Memory"]
        D2["Packets"]
    end
    subgraph With["Linux native tools"]
        N0["perf, valgrind, strace <br/> QEMU, OpenOCD"]
        N1["/proc"]
        N2["tcpdump"]
    end
    O["Profile"]
    M --> D0 & D1 & D2
    D0 --> N0
    D1 --> N1
    D2 --> N2
    N0 & N1 & N2 --> O

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0,N1,N2 native
    class O result
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

| | Tools |
|---|---|
| **Kernel** | `get_kernel_log`, `get_kernel_state`, see [Kernel Analysis](../linux-analysis.md#kernel-analysis) |
| **App** | `get_cpu_profile`, `get_memory_usage`, see [App Analysis](../linux-analysis.md#app-analysis) |
| **Firmware** | `profile_firmware`, see [Profilers](../test-framework/profilers.md) |

For a board, the jobs run in its Target Board MCP, because only one process can use its console.

### Equipment MCP

Measurements with one instrument. **Every instrument has its own.**

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["MAIN MCP"] --> M["EQUIPMENT MCP <br/> one for each instrument <br/> status, channels: IF-EQ-"]
    subgraph Do["Does"]
        D0["Power <br/> voltage, current"]
        D1["Waveform"]
        D2["Logic signals"]
    end
    subgraph With["Linux native tools"]
        N0["SCPI"]
        N1["WaveForms SDK"]
        N2["Logic 2 API"]
    end
    O["Test equipment"]
    M --> D0 & D1 & D2
    D0 & D1 --> N0
    D1 & D2 --> N1
    D2 --> N2
    N0 & N1 & N2 --> O

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef testing fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0,N1,N2 native
    class O testing
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

| | Tools |
|---|---|
| **Today** | `measure_voltage`, `measure_current`, `capture_waveform`, `measure_value`, `capture_logic`, `decode_protocol`. Pipelines also switch an SCPI power supply, and measure with `step <name> --measure`, see [Test Equipment](pipeline-runner.md#test-equipment). Tests use the same instruments, see [Bench](../test-framework/test-equipment.md#bench). |

!!! info "Real hardware: what was tried with real devices"
    | Tool | Real device | Only imitated |
    |---|---|---|
    | `measure_voltage`, `capture_waveform`, `capture_logic` | **Analog Discovery 2**, its inputs without wires | Saleae, power supply |
    | `measure_current` | - | Power supply |
    | `measure_value` | - | Multimeter |
    | `decode_protocol` | - | Saleae |

| Instrument | Setting in `test_equipments.<name>.toml` | Voltage | Current | Waveform | Logic signals | Protocol |
|---|---|---|---|---|---|---|
| **Digilent**, for example Analog Discovery 2 | `digilent = "auto"`, or the serial number if there are several | Yes | No | Yes | Yes, `DIO0` to `DIO15` | No |
| Power supply with SCPI | `scpi = "psu.example:5025"` | Yes | Yes | No | No | No |
| **Multimeter with SCPI** | `scpi`, and `query = "MEAS:VOLT:DC?"` | `measure_value`, if `query` asks for it | `measure_value`, if `query` asks for it | No | No | No |
| **Saleae** | `logic2 = "127.0.0.1:10430"` | As analog channels | No | As analog channels | Yes | UART, SPI, I2C |

!!! example "Equipment MCP prompt: lock Saleae and measure and decode signals"
    Lock the Saleae, record channels 0 and 1, and tell me the frequency of the clock. Then decode the UART on channel 2 with 115200 baud.

A Digilent device needs the [Adept Runtime and WaveForms](https://digilent.com/reference/software/waveforms/waveforms-3/start) for Linux. In WSL, Windows also has to pass the USB device on with [usbipd-win](https://learn.microsoft.com/windows/wsl/connect-usb); meanwhile, Windows programs cannot use it.

!!! danger "Avoid WSL for real devices: usbipd and USBPcap conflict"
    **WSL is a risk as soon as a USB device is used.** WSL cannot see USB itself, so Windows has to pass every device on with `usbipd`. Then two drivers want the same USB devices:

    | Driver on Windows | Why it is there |
    |---|---|
    | **`usbipd`** | Passes the USB device on to WSL. Without it, WSL has no board and no instrument |
    | **USBPcap** | Records USB on Windows. Wireshark can install it |

    **The two do not work together**; `usbipd` reports this itself. One PC with both has stopped with a **blue screen** twice (`0x139` and `0x10D`), and unsaved work is lost then.

    1. **Best: use a PC with Linux.** It needs neither of the two: Linux sees USB directly, and records it with `usbmon`. See [Why Linux](../why-linux.md).
    2. If it has to be WSL, **remove USBPcap first**. Wireshark still records networks without it.
    3. Save your work before you attach or detach a device, and do only one of these at a time.

#### Download the Digilent packages

!!! danger "Download required: two packages of Digilent"
    **Without them, no real Digilent device works.** They are not in `apt`, and Digilent lets only people download them, so nobody can do it for you. Take **both**, for **Linux 64-bit**:

    | | Package | Download | File to take | Name after the installation |
    |---|---|---|---|---|
    | **1** | **Adept Runtime**: USB connection to the device | **[Download Adept Runtime](https://digilent.com/reference/software/adept/runtime-previous-versions)** | **`digilent.adept.runtime_2.30.1_amd64.deb`** | `digilent.adept.runtime` |
    | **2** | **WaveForms**: the SDK that measures | **[Download WaveForms](https://digilent.com/reference/software/waveforms/waveforms-3/previous-versions)** | **`digilent.waveforms_3.25.1_amd64.deb`** | `digilent.waveforms` |

!!! warning "WaveForms: the Adept Runtime is also required"
    WaveForms 3.25.1 requires `digilent.adept.runtime` 2.27.9 or later, and Ubuntu 22.04 or later. Without the Adept Runtime, `apt` refuses to install it.

!!! warning "Digilent files: do not publish them"
    They belong to Digilent. Link to the download page instead of passing the files on. Git ignores `*.deb` in this repository.

The pages lead to the download site of Digilent, <https://cloud.digilent.com/>. Open them in a browser.

- In the list of WaveForms, take **WaveForms 3.25.1 - Linux (64-bit .deb)**. Not `.rpm`, and not **ARM 64-bit**, which is for boards such as a Raspberry Pi.
- The list of WaveForms does not contain the Adept Runtime. Get it from its own page.
- The right files contain `amd64` and end with `.deb`. A newer release is fine too.
- From Adept, take the **Runtime** for Linux 64-bit. The **Utilities** are not needed.
- From WaveForms, take the normal release, not **Beta** or **Qt5**.

Leave both files in **Downloads**, and run the task [`Remote Setup-2: Install Missing Tools`](../tool-installation.md#download-by-hand). By hand, install them together:

```bash
sudo mkdir -p /etc/xdg/menus /usr/share/desktop-directories    # a server without a desktop does not have them
sudo apt install --no-install-recommends ./digilent.adept.runtime_*.deb ./digilent.waveforms_*.deb
```

!!! failure "`xdg-desktop-menu: No writable system menu directory found`"
    **What it means:** WaveForms wants to put its **icon into the start menu** of a desktop. WSL and a server have no desktop, so the folder for the menu does not exist. It has nothing to do with the instrument or with USB.

    **Is it a problem?** Only if the installation stopped there. Look at the first two letters:

    ```bash
    dpkg -l digilent.waveforms
    ```

    | First letters | Meaning | What to do |
    |---|---|---|
    | **`ii`** | Installed completely | Nothing. You can forget the message |
    | `iF`, `iU` | Stopped before the end | Create the folders, and finish the installation as below |

    ```bash
    sudo mkdir -p /etc/xdg/menus /usr/share/desktop-directories
    sudo dpkg --configure -a
    ```

    The task `Remote Setup-2: Install Missing Tools` creates the folders by itself.

!!! success "Analog Discovery 2: checked with real hardware"
    Adept Runtime 2.30.1 and WaveForms 3.25.1 on Ubuntu 24.04 in WSL: 21 of 30 tests passed on the real device: those that only measure, those that drive its digital pins, and with [wires](../test-framework/test-equipment.md#wires) `005`, `007` to `009`, and `013`. The other 9 with wires were not tried.

Then ask the AI agent to test it:

| Test | MCP tool |
|---|---|
| 30 tests without the device | `run_test("CT-DIGILENT-*")` |
| The real device: 7 tests while `allow_outputs` is `false`, 16 with `true` | `run_test("CT-DIGILENT-*", fixture_mode="hil")`: without `board` it is `NoBoard`, where the instrument is |

!!! example "Equipment MCP prompt: lock scope-2 and measure voltage and frequency"
    Lock scope-2 and measure the voltage on channel 1. Then record channel 2 from a rising edge at 1.5 V and tell me the frequency.

Each `capture_waveform` saves files with the same name in `result/<BOARD_ID>/captures/`:

| File | For | Open it with |
|---|---|---|
| **`.svg`** | People: only the important part | A browser, or a report |
| `.csv` | Python, spreadsheets, and the program WaveForms | `pandas.read_csv("x.csv")` |
| `.mat` | **MATLAB**, Octave, and Python | `load("x.mat")` in MATLAB, `scipy.io.loadmat("x.mat")` in Python |
| `.vcd` | **GTKWave**, to zoom and compare signals | `gtkwave x.vcd`, after `sudo apt install gtkwave`; also on Windows |

The picture shows four periods of a repeating signal, or the place of the largest sudden change. A slow change is drawn as a whole, and a voltage that does not change gets no picture. The other files always have all samples.

The columns of the CSV file have the names that WaveForms uses for its own exports: `Time (s)`, `Channel 1 (V)`. An export of WaveForms can also have lines with `#` at the top; read it with `pandas.read_csv("x.csv", comment="#")`.

The variables in the `.mat` file are `seconds`, `channel_1_volt` and so on, and `sample_rate_hz`. For example, the spectrum of a signal:

=== "Python"

    ```python
    import numpy as np
    from scipy.io import loadmat

    data = loadmat("x.mat", squeeze_me=True)
    volts = data["channel_1_volt"]
    level = np.abs(np.fft.rfft(volts - volts.mean())) * 2 / len(volts)
    frequency = np.fft.rfftfreq(len(volts), 1 / data["sample_rate_hz"])
    print(frequency[level.argmax()], "Hz")
    ```

=== "MATLAB"

    ```matlab
    load("x.mat")
    n = numel(channel_1_volt);
    level = abs(fft(channel_1_volt - mean(channel_1_volt))) * 2 / n;
    [~, index] = max(level(1:floor(n / 2)));
    disp((index - 1) * sample_rate_hz / n + " Hz")
    ```

In a pipeline, an analysis is a step like any other, and its numbers can have limits:

```bash
step spectrum --max hz=1010 python3 analysis/spectrum.py
step spectrum --max hz=1010 matlab -batch "run('analysis/spectrum.m')"
```

#### Bench: Limits of a Board

The tests `CT-BENCH-*` switch a board on and measure it with its power supply, a Saleae logic analyzer, and other instruments with SCPI. What they measure is decided by the **limits of the board** in `target_boards.toml`: a test without a limit is left out of the group and named in the output.

```toml
[target.BD-A]
power = { supply = "psu-1", channel = 1, max_current = 0.5 }
equipments = ["test_equipments.power_supply.toml", "test_equipments.saleae.toml"]   # locked together with the board

[limits.BD-A]
voltage = { min = 3.2, max = 3.4, channel = "IF-EQ-SUPPLY-PSU-1" }      # channel: the instrument that measures it
D0_hertz = { min = 990, max = 1010, channel = "IF-EQ-LOGIC-SALEAE" }
D0_first_edge = { max = 0.3, channel = "IF-EQ-LOGIC-SALEAE" }
```

| Name of the limit | Measured with | Meaning |
|---|---|---|
| **`voltage`**, **`current`** | Power supply | At its output, after power on |
| `D0_edges`, `D0_hertz` | Saleae, digital channel 0 | Number of edges, and frequency |
| `D0_first_edge` | Saleae, digital channel 0 | Seconds from power on to the first edge, in five starts |
| `A0_min`, `A0_max` | Saleae, analog channel 0 | Lowest and highest voltage |
| `DIO1` | Digilent, digital pin 1 | Its level, 0 or 1, after the pins in `drive` of the board |
| `dmm-1` | The instrument with this name | Its answer to `query`, such as `MEAS:VOLT:DC?` |

| Instrument | Setting |
|---|---|
| Saleae | `logic2 = "127.0.0.1:10430"`: the program Logic 2 must run with its automation server on, and the package `logic2-automation` is needed |
| Digilent | In `equipments` of the board. `drive = { DIO0 = [0, 1] }` of the board gives pin 0 these levels, one after another; this needs `allow_outputs = true` |
| Multimeter | `scpi = "dmm.example:5025"` and `query = "MEAS:VOLT:DC?"` |

The AI agent runs `run_test("CT-BENCH-*", fixture_mode="hil", board="BD-A")`. The run locks the board and all its instruments.

!!! warning "Board power: the board is off afterwards"
    Each test switches the board off and on, and leaves it **off**. Above `max_current`, it is switched off at once.

!!! note "Simulated instruments: tests used simulated instruments"
    The power supply and Logic 2 were simulated. No real bench has been connected yet.

#### Thermal Images of the Target Board

For the heat inspection of a PCB, `lnxdev-cli thermal` analyzes an image of a thermal camera: which part of the board gets how hot, where the hot spots are, and what has warmed up. It reads the CSV file that the program of the camera saves, with one temperature in °C for each pixel, so it works with every camera.

```bash
lnxdev-cli thermal load.csv --before idle.csv --area cpu=48,38,24,24 --limit 60 --svg board.svg
```

<!-- --8<-- [start:thermal-options] -->
| Option | Result |
|---|---|
| None | `highest` with its place, `mean`, and `lowest` |
| **`--area cpu=x,y,width,height`** | `cpu`: the highest temperature of this part of the board, in pixels from the top left. Repeat it for each part |
| `--before idle.csv` | `rise` and `cpu_rise`: how much warmer it became. Camera and board must not move in between |
| `--limit 60` | `hot_spots`: the number of places above 60 °C, with a list |
| `--svg board.svg` | A picture with the areas and the hottest place |
<!-- --8<-- [end:thermal-options] -->

##### Name the Hot Part

With the layout of KiCad, every hot place gets the name of its part. KiCad does not have to be installed on the server.

```bash
lnxdev-cli thermal load.csv -b board.kicad_pcb -p U1 --limit 60
```

<!-- --8<-- [start:thermal-parts] -->
| Option | Default | What it does |
|---|---|---|
| **`-b board.kicad_pcb`** (`--board`) | None | Names the part at each hot place, such as `80.00 at x=31 y=22, 12 pixels, U1 (Regulator)`, or the nearest part with its distance |
| `-p U1` (`--part`) | None | The temperature of this part, for `--max`. No pixels have to be counted. Repeat it for each part |
| `-v 10,5,140,110` (`--view`) | The board fills the image | Where the board is in the image: x, y, width, and height in pixels |
| `-s bottom` (`--side`) | `top` | The side that the camera sees |
<!-- --8<-- [end:thermal-parts] -->

!!! warning "Part naming: the camera must look straight at the board"
    A turned or slanted board gives the wrong names. The place of a part is the rectangle around its pads, so check it in the picture of `--svg` first.

##### In a Pipeline

The numbers can have limits, so a board that gets too hot fails the step:

```bash
step heat --max cpu=85 --max hot_spots=1 lnxdev-cli thermal load.csv --area cpu=48,38,24,24 --limit 60
```

The tests `CT-THERMAL-*` in [Thermal Camera](../hardware/board-inspection.md#thermal-camera) do the same with an imitated camera, and predict the final temperature from the first images. Taking the images from a real camera (`hil`) is not implemented yet.

!!! warning "Thermal camera: shiny metal looks colder than it is"
    A camera measures radiation, and bare metal radiates little. Put matte tape or paint on such a part, and compare images of the same setup.

!!! warning "Digilent measurements: opening a device can end other work"
    They never switch on a supply or drive a pin. The device is opened with the first measurement and stays open until `unlock_device`. If another program has left signals running on it, they can end at that moment. The lock does not protect against programs that do not use the Main MCP, so make sure that nobody else uses the device.

!!! danger "Analog Discovery 2 inputs: limits of the inputs"
    The Analog Discovery 2 measures from -25 V to +25 V. Connect the grounds first, and never connect it to mains voltage.

!!! note "Real device tests: what was tested with real devices"
    The tests of the server use a simulated Digilent device and a simulated power supply. 21 of the 30 board tests also passed on a real Analog Discovery 2; the other 9 need more wires and were not tried. A real power supply was not tested yet.

### Patch MCP

Everything about changes of the **source of the target board**: what is wrong, how it is fixed, and which changes are in a build.

| Question | MCP tool | Page |
|---|---|---|
| Is this failure known? | `get_bugs` | [Bug Management](../code-modification/bug-management.md) |
| What is the cause? | `report_bug` | [Bug Management](../code-modification/bug-management.md) |
| How is it fixed? | `propose_patch`, `apply_patch`, `update_patch` | [Patch Management](../code-modification/patch-management.md) |
| **Which changes are in this build?** | `get_source_changes` | [Source in a Build](../code-modification/patch-management.md#source-in-a-build) |

It uses the command `git`, and has no process of its own: it needs no device, and keeps records in `result/` and in `target_projects/patch/`. Only `apply_patch` changes the source of a project. In a terminal, `lnxdev-cli patch` is its command.

### Docker MCP

The **images** that build the projects. It always runs, and reports to the Main MCP by itself.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["MAIN MCP"] --> M["DOCKER MCP"]
    subgraph Do["Does"]
        D0["Images and versions"]
        D1["Running containers <br/> and builds"]
        D2["CPU, memory, disk"]
    end
    subgraph With["Linux native tools"]
        N0["Dockerfile.target.* <br/> Dockerfile.host.*"]
        N1["docker"]
    end
    O["Report to the <br/> MAIN MCP"]
    M --> D0 & D1 & D2
    D0 --> N0 & N1
    D1 & D2 --> N1
    N0 & N1 --> O
    HUB[("DOCKER HUB")]
    N1 <==>|"pull: by itself <br/> push: DOCKER TOKEN"| HUB

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef out fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0,N1 native
    class O,HUB out
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

The images are on **Docker Hub**: getting one needs no token, registering your own does, see [Docker Hub](#docker-hub).

**Its five tasks:**

| | Task | Tool or command |
|---|---|---|
| **1** | **Dockerfile: build and version** | `lnxdev-cli docker build`, `lnxdev-cli docker new` |
| **2** | **What runs now, and the settings**: look and change | `get_docker_status`, `use_docker_image` |
| **3** | **How many containers run, and what they use**: processors, memory, disk, and the time of the last builds | `get_docker_status`, `lnxdev-cli docker` |
| **4** | **Exchange the image** of a project, also back to an older version | `use_docker_image`, `lnxdev-cli docker use` |
| **5** | **Report to the Main MCP**, every second, with a new look every 5 seconds: does Docker run, and which `RUN_ID` builds in it | `get_mcp_status`, entry `Docker MCP` |

**Which containers has a job used?** Its result page links the **docker** log under **Run Logs**, and `get_job_log` reads `run-001-log-docker.log`. It also has the calls of KiCad, ngspice, and Gerbv.

A build gets its image by itself. You need none of this for the daily work. Install Docker: [Docker Images](../github-docker-setup.md#docker-images).

#### Docker or Installed Tools

**Docker is the default, the installed tools are an option.** The Docker MCP checks whether both settings fit the state of Docker:

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    subgraph SET["Settings"]
        S1["1. DOCKER, the default <br/> target_dockers"]
        S2["2. INSTALLED TOOLS, an option <br/> target_tools"]
    end
    ENGINE["Docker <br/> images, builds, <br/> processors, disk"]
    DM["DOCKER MCP"]
    MAIN["MAIN MCP <br/> status, channels, <br/> and phases <br/> for everybody"]
    AG["AI Agent"]
    CMD["lnxdev-cli docker"]
    HUB[("DOCKER HUB <br/> images, versions")]
    HUB ==>|"docker pull, by itself <br/> no token"| ENGINE
    ENGINE ==>|"docker push, to register <br/> DOCKER TOKEN"| HUB
    S1 & S2 -->|"do they fit?"| DM
    ENGINE -->|"every 5 seconds"| DM
    DM ==>|"report, and options <br/> when Docker stops"| MAIN
    MAIN --> AG & CMD

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef set fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class AG,CMD entry
    class DM,MAIN,HUB focus
    class ENGINE native
    class S1,S2 set
    style SET fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | Part | Meaning |
    |---|---|
    | **1. Docker** | The default: as long as Docker runs, a project is built in the image that names it |
    | **2. Installed tools** | An option, only when Docker does not run, or when you choose it |
    | **Docker Hub** | Keeps the images, so nobody makes one twice. The server gets one by itself; to **register** your own, you need the [Docker Token](../github-docker-setup.md#docker-token) |
    | **Report** | The Main MCP always knows whether Docker runs and which `RUN_ID` builds in it, so an agent sees the real cause of a failed build |

Which project is built where: [Toolchains](../toolchains.md#build-in-docker).

#### Docker MCP Commands

An AI agent uses the two tools. For you, there is `lnxdev-cli docker`:

<!-- --8<-- [start:docker-commands] -->
| Command | What it does |
|---|---|
| **`lnxdev-cli docker`** | Everything at once: state, images, builds, use, settings, and what to correct |
| `lnxdev-cli docker build [FILE]` | Gets or makes an image, before the first build needs it. Without `FILE`: all images that a project uses |
| **`lnxdev-cli docker use <PROJECT> <FILE>`** | From now on, builds the project in another image; it makes no image itself. `none`: with the installed tools |
| `lnxdev-cli docker new <FILE> <VERSION>` | The next version of a Dockerfile, as a copy to change |
| `lnxdev-cli docker clean` | Deletes the images here that no project needs. They stay on Docker Hub |
<!-- --8<-- [end:docker-commands] -->

`<FILE>` is for example `target.arm.1.0`, with or without `Dockerfile.` before it.

??? example "Docker commands: a new version, and back"
    ```bash
    lnxdev-cli docker new target.arm 1.1          # copies the newest version, without its projects
    nano ~/workspace/target_dockers/Dockerfile.target.arm.1.1
    lnxdev-cli docker build target.arm.1.1
    lnxdev-cli docker use hello target.arm.1.1    # from now on
    lnxdev-cli docker use hello target.arm.1.0    # back: nothing is made again
    ```

!!! warning "Project use: `use` is refused while somebody builds it"
    `use` is refused while a run uses the project, and names its `RUN_ID`.

#### Docker Hub

**Docker Hub keeps the images.** A new server gets them in minutes instead of making them again:

| | Command | Who | Token |
|---|---|---|---|
| **Get an image** | `docker pull` | The server, **by itself** before the first build | None: the images are public |
| **Log in**, once | `docker login -u <account>` | You, on the server | The [Docker Token](../github-docker-setup.md#docker-token) as password |
| **Register an image** | `docker push <account>/<name>-build:<version>` | You, after a new version of a Dockerfile | Uses this login |

The steps are in [Docker Images](../github-docker-setup.md#docker-images).

!!! warning "Docker image: registering is never automatic"
    A pushed image is **public**. So the Docker MCP and the AI agents push nothing by themselves.

#### When Docker Stops

**The Main MCP tells everybody at once, with the options.** `lnxdev-cli status` then shows:

```text
  error     Docker MCP
            reason    Docker is installed, but does not run. Built with the installed tools meanwhile: CI-HELLO-001.
            Option 1: systemctl --user restart docker.
            Option 2: lnxdev-cli install esp-idf-full, to build CI-ESP32-001 without Docker.
```

!!! tip "Docker installs: is installing both worth it?"
    Usually not: the image starts again in seconds. Install `esp-idf-full` (6 GB) only when builds must go on without Docker.

| Case | What happens |
|---|---|
| The tools of the project are installed | It is built with them, and `build.json` has a note |
| They are missing | The build stops before its first step, and names Docker and the missing program |
| Docker stops **during** a build | The step fails with **the cause is Docker, not the source** |

### Local LLM MCP

The connection to the **local LLM**, which does the easy work: it runs jobs, sorts failures, and writes summaries.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["MAIN MCP"] --> M["LOCAL LLM MCP"]
    subgraph Do["Does"]
        D0["Queue <br/> FIFO or priority"]
        D1["Summaries, drafts"]
        D2["Status, reports"]
    end
    subgraph With["Linux native tools"]
        N0["ollama"]
    end
    O["Local LLM"]
    M --> D0 & D1 & D2
    D0 & D1 & D2 --> N0
    N0 --> O

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef out fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0 native
    class O out
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

| | Tools |
|---|---|
| **Hand over work** | `delegate_work`, `collect_logs`, `ask_local_llm` |
| **Read the answer** | `get_delegated_work`, `get_local_llm_report`, `get_local_llm_result` |

**It asks the Main MCP, like every agent.** It never takes a board by itself:

```mermaid
flowchart LR
    L["LOCAL LLM MCP <br/> work with a RUN_ID"]
    subgraph Main["MAIN MCP: knows every status, channel, and phase"]
        Q{"Are all <br/> channels free?"}
        U["Channels: busy <br/> Sub MCP: busy"]
        W["QUEUE <br/> predicted start"]
    end
    J["The work runs <br/> build, flash, test"]
    S["The model analyzes <br/> the errors"]
    L ==>|"1. asks for its channels"| Q
    Q -->|yes| U --> J
    Q -->|no| W -->|free| U
    J ==>|"2. asks for each status and phase"| S

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class L entry
    class Q focus
    class U,W mcp
    class J,S result
    style Main fill:#f08c0011,stroke:#f08c00,stroke-width:3px
```

| Request to the Main MCP | What it is good for |
|---|---|
| **1. The channels of its work**, before the start | The Main MCP marks them and their board as `busy`, so no other agent uses them. If one is in use, the work waits in the [queue of the Main MCP](queue-management.md#queue-of-the-main-mcp) |
| **2. The [status, channels, and phases](#status-channel-and-phase) of the server**, before the model analyzes errors | The model can tell a missing cable or compiler from an error of the firmware |

The status of the Local LLM MCP names the `RUN_ID` of each work, and the channels that it uses or waits for:

```text
busy      Local LLM MCP
          job       codex: PL-ESP32-CI-CD-CT-MULTI-Debug-001
          RUN_ID    20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Debug-001
          step      running, uses IF-TA-JTAG-ESP32-0403:6010-A, IF-TA-UART-ESP32-0403:6010-B
```

More in [Local LLM MCP](local-llm.md) and [Queue of the Local LLM](queue-management.md#queue-of-the-local-llm).

### Monitor MCP

It **checks the other Sub MCPs** all the time, and finds what has died. It always runs, and has no tools for the agent.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["MAIN MCP"] --> M["MONITOR MCP"]
    subgraph Do["Does"]
        D0["Sub MCPs alive?"]
        D1["USB channels <br/> and cables"]
        D2["Runs without <br/> progress"]
    end
    subgraph With["Linux native tools"]
        N0["/proc"]
        N1["/sys"]
    end
    O["Channels, phases, <br/> and events for the <br/> MAIN MCP"]
    M --> D0 & D1 & D2
    D0 & D2 --> N0
    D1 --> N1
    N0 & N1 --> O

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef out fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0,N1 native
    class O out
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

| It finds | Shown as |
|---|---|
| **A USB channel that is gone** | An event with its [name](device-locks.md#channels) and its place |
| A Sub MCP without a sign of life | `error`, and the Main MCP starts it again |
| A run without progress | `stalled` |

Read all of it with `get_mcp_status`. More in [Monitor MCP](monitor.md#monitor-mcp).

### CLI MCP

The **commands of people and cron**. They come last in line: an agent and a GitHub issue go first.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    Q["Command <br/> in a terminal"] --> M["CLI MCP"]
    subgraph Do["Does"]
        D0["Register the job"]
        D1["Wait in the line"]
        D2["Give way"]
    end
    subgraph With["Linux native tools"]
        N0["lnxdev-cli"]
    end
    O["MAIN MCP"]
    M --> D0 & D1 & D2
    D0 & D1 & D2 --> N0
    N0 --> O

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef out fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class Q entry
    class M focus
    class D0,D1,D2 mcp
    class N0 native
    class O out
    style Do fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style With fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

| Command | What it does |
|---|---|
| `lnxdev-cli run` | Runs a pipeline |
| `lnxdev-cli use` | Uses a board for one command |
| `lnxdev-cli status` | Shows who uses what |

**A command never touches a device by itself.** The CLI MCP asks the Main MCP for its channels, as the [Local LLM MCP](#local-llm-mcp) does. So the Main MCP knows them as `busy` too, with the `RUN_ID` of the command, and lets it wait in [its queue](queue-management.md#queue-of-the-main-mcp).

More in [Commands Come Last](device-locks.md#commands-come-last).

### GitHub MCP

**Issues** on GitHub, with the [official GitHub MCP](https://github.com/github/github-mcp-server). It is the only Sub MCP that the agent uses **directly**, because it needs no board.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    subgraph PC["YOUR PC (HOST)"]
        AG["AI Agent"] ==> GIT["git <br/> token or SSH key"]
        AG ==> GHC["gh <br/> your own login"]
    end
    AG ==> SSH["SSH <br/> to the server"]
    subgraph SRV["LINUX SERVER"]
        SSH ==>|"STDIO, only the <br/> text of issues"| GH["GITHUB MCP <br/> lnxdev-github-mcp"]
        RUN["lnxdev-mcp-issues <br/> tests from issues"] ==>|STDIO| GH
        RUN -->|request| MAIN["MAIN MCP"]
        SSH -->|STDIO| MAIN
    end
    subgraph WEB["GITHUB"]
        P["git push <br/> your source"]
        A["Actions <br/> has the CI passed?"]
        I["Issues"]
    end
    GIT ==> P
    GHC ==>|HTTPS| A & I
    GH ==>|"HTTPS, token"| I

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    class AG,SSH,RUN entry
    class GH,GIT,GHC focus
    class MAIN mcp
    class P,A,I result
    style PC fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style SRV fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style WEB fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
```

**The ways to GitHub:**

| Way | Where | Login | Does |
|---|---|---|---|
| **`git`** | Your PC (Host), by the AI agent or you | Your own token or SSH key | **`git push`** of your source |
| **`gh`** | Your PC (Host), by the AI agent. You can use the website | Your own, once with the browser | **Actions**: has the CI passed? And **issues** |
| **GitHub MCP** | Linux server, also at night | [Host Token](../github-docker-setup.md#register-the-host-token) | **Issues** only |

`git push` needs no `gh`, see [Commit and Push](../github-docker-setup.md#commit-and-push).

| Connection of the agent, through SSH with STDIO | For |
|---|---|
| **To the GitHub MCP**, `lnxdev-github-mcp` | Issues; pull requests only if you allow them. No board is used, so there is nothing to lock |
| To the Main MCP, `lnxdev-agent_mcp` | Boards, instruments, and builds |

An issue that starts a test goes through the program `lnxdev-mcp-issues` to the Main MCP as a **request**, see [GitHub Issue-driven Workflow](github-issue-driven-workflow.md).

#### GitHub MCP Setup

<br/>

| Step | Command |
|---|---|
| **1. Install it** into `mcp/tools/` | `~/.local/bin/lnxdev-github-mcp install` |
| 2. Save a token, if tests start from issues | See [Host Token](../github-docker-setup.md#register-the-host-token) |
| 3. Connect an agent | On your PC, with one of the commands below |

=== "Claude Code"

    ```bash
    claude mcp add github -- ssh -T dev-server .local/bin/lnxdev-github-mcp
    ```

=== "Codex"

    ```bash
    codex mcp add github -- ssh -T dev-server .local/bin/lnxdev-github-mcp
    ```

`dev-server` is the [name of your server](../linux-server-setup.md#the-name-dev-server). What the parts mean is in [AI Agent Setup](../ai-agent-setup.md#what-the-entry-means).

Without a [Host Token](../github-docker-setup.md#register-the-host-token), an agent can still use it: GitHub then asks you to log in with the browser, again after each start.

??? question "GitHub MCP: why it does not push"
    A commit starts with the changed files in **your folder**, and the GitHub MCP sees only what is already on GitHub. On the server, `git` pushes only the test results to the [DB Branch](../tests/index.md#server-and-db-branch), and what the local LLM gets with `delegate_work`.

**Pull requests are off.** Turn them on in `server.toml` only if you want them; the token then also needs **Pull requests: Read and write**:

```toml
[github]
toolsets = ["issues", "pull_requests"]
```

## All MCP Servers

<br/>

--8<-- "README.md:mcp-servers"

!!! success "Next"
    See every tool in [MCP Overview](overview.md), or the Master in [Main MCP](main-mcp.md).
