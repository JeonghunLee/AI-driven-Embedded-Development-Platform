# Overview

<br/>

!!! abstract "Overview"
    An AI agent works with two kinds of tools: **MCP tools** for everything that is shared, such as boards and instruments, and **Linux native tools** for its own work on the server.
    [MCP Tools](#mcp-tools) · [Linux Native Tools](#linux-native-tools)

```mermaid
flowchart LR
    A["AI Agent"] ==> SSH["SSH <br/> to the server"]
    SSH -->|STDIO: <br/> shared hardware, <br/> status| M["MCP TOOLS <br/> flash_firmware, <br/> run_test"]
    SSH -->|shell: <br/> own files <br/> and programs| N["LINUX NATIVE TOOLS <br/> git, make, gdb"]
    M -->|starts them, <br/> after the lock| N2["Linux native tools <br/> openocd, perf"]
    N2 --> B["Boards and <br/> instruments"]
    N --> S["Project <br/> on the server"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class A,SSH entry
    class M,N focus
    class N2,B,S result
```

| | MCP Tools | Linux Native Tools |
|---|---|---|
| **What** | Functions of this server that an agent calls | Programs of Linux that an agent or you start in a shell |
| **Use for** | Boards, instruments, the local LLM, status of all agents | Files, Git, builds, unit tests |
| Protects shared devices | **Yes**, with a [lock](device-locks.md) | No |
| Needs a shell on the server | No | Yes |
| Example | `run_test`, `get_devices` | `git status`, `make` |

## MCP Tools

<br/>

MCP (Model Context Protocol) is how an AI agent calls functions of a server. This server offers the tools below, so that several agents can share the same boards without disturbing each other. Before an agent works on a device itself, it needs the [lock](device-locks.md). Delegated work locks the device on its own.

--8<-- "README.md:mcp-work"

### Typical Order

```mermaid
flowchart LR
    LIST["get_devices"] --> LOCK["lock_device"]
    LOCK --> FLASH["flash_firmware"]
    FLASH --> UART["read_uart_log"]
    UART --> OK{"Works?"}
    OK -->|yes| UNLOCK["unlock_device"]
    OK -->|no| DUMP["get_crash_dump"]
    DUMP -->|fix and rebuild| FLASH

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class LIST,LOCK entry
    class FLASH,UART,UNLOCK result
    class DUMP focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **`lock_device`** | Before everything that touches the board |
    | Fix and rebuild | The board stays locked during this loop, so nobody else changes it |
    | **`unlock_device`** | Never forget it: others wait for the board |

### List of MCP Tools

Each tool belongs to the [Main MCP](main-mcp.md), to one [Sub MCP](sub-mcp.md), or to the [Pipeline Runner](pipeline-runner.md). Today all of them are called through one server, `lnxdev-agent_mcp`.

!!! info "MCP tools: the server can do more than these tools"
    A tool is for a **single question**. Most measurements are tests, so they have no tool of their own: an agent starts them with `run_test` or `run_pipeline`.

    | You want | How |
    |---|---|
    | Send on SPI, I2C, or GPIO, generators, Wi-Fi sniffer | `run_test` with the test of the [Test Interfaces](../test-framework/test-interfaces.md) or [Test Equipment](../test-framework/test-equipment.md) |
    | Check of a circuit board or of the logic of an FPGA | `run_test` with `DV-*`, see [Hardware Verification](../hardware/overview.md) |
    | `valgrind`, `strace`, `tcpdump`, `iperf3`, `gprof` | A step of a [pipeline](pipeline-runner.md), or a test with a [Profiler](../test-framework/profilers.md) |
    | Read and write GitHub issues | [GitHub MCP](sub-mcp.md#github-mcp) |

There are **55 tools**. Three Sub MCPs have none of them, because they work in another way:

| MCP | Tools | What they do |
|---|---|---|
| **[Main MCP](main-mcp.md)** | 9 | Status, results, logs, devices, and locks |
| **[Target Board MCP](sub-mcp.md#target-board-mcp)** | 8 | Flash, reset, UART, and tests |
| **[Local LLM MCP](local-llm.md)** | 8 | Easy work, logs, and reports |
| [Pipeline Runner](pipeline-runner.md) | 4 | Start, stop, and results of pipelines |
| **[Patch MCP](sub-mcp.md#patch-mcp)** | 6 | [Bugs, patches, and the changes in a build](../host-and-target-management.md) |
| [Debug MCP](sub-mcp.md#debug-mcp) | 3 | Registers, crash dump, and GDB |
| [Equipment MCP](sub-mcp.md#equipment-mcp) | 6 | Voltage, current, waveforms, logic signals, and protocols |
| [Profiling MCP](sub-mcp.md#profiling-mcp) | 5 | Kernel messages and state, firmware, CPU, and memory |
| [Build MCP](sub-mcp.md#build-mcp) | 4 | Build, and its result; simulation of an FPGA |
| [Docker MCP](sub-mcp.md#docker-mcp) | 2 | State of Docker and its images, and in which one a project is built |
| [Monitor MCP](monitor.md) | None | Looks at every channel, run, and Sub MCP by itself. You see it in `get_mcp_status` of the Main MCP |
| [CLI MCP](sub-mcp.md#cli-mcp) | None | Takes the commands of people and cron: `lnxdev-cli` |
| [GitHub MCP](sub-mcp.md#github-mcp) | Its own | Issues. A server of its own, `lnxdev-github-mcp`, with the tools of GitHub |

!!! info "Sub MCP status: meanings in `get_mcp_status`"
    | Status | Meaning in `get_mcp_status` |
    |---|---|
    | `idle` | Nothing is registered, and nothing is missing. It does not mean that the board answers |
    | **`error`** | A tool is not installed, or the serial port of a board or an instrument does not exist, for example because the cable was unplugged; Ollama does not answer, or its model is not installed. The reason is shown |
    | `used` | **A part of it** is in use, and another job still fits: the Build MCP, the Profiling MCP, the Debug MCP with a free board, or the CLI MCP |
    | **`busy`** | **All of it** is in use, and the next job waits: a board or an instrument that a pipeline, an agent, a command, or a test with `hil` holds, Docker during a build, or the local LLM with a job |

    Every user is shown with its times, for example `running for 40 s, usually 1 min 40 s, about 1 min left`, and below it the jobs that wait, the next one first.

    `jobs` names the single job that runs, and `process` tells whether the process of the Sub MCP is alive. A single `run_gdb` shows the board as `busy`, and the Debug MCP as `used` while another board is free. Git is not in the list, because the command `git` does this work. A device without any connection in `target_boards.toml` counts as an instrument.

!!! info "Board tools: real and virtual boards support different tools"
    `read_uart_log`, `write_uart`, and `run_gdb` work on both. `flash_firmware`, `reset_target`, `read_register`, `get_crash_dump` (Cortex-M), and `profile_firmware` need a [Virtual Board](virtual-board.md), or a real board with [OpenOCD](../development/serial-gdb-crash.md#openocd). An [ESP32 without a debug probe](esp32.md#an-esp32-s3-without-a-debug-probe) has `flash_firmware`, `reset_target`, and the UART, but no `run_gdb`. On a real board, `profile_firmware` also needs the ELF file that runs on it.

!!! danger "Device state: some tools change it"
    `flash_firmware` and `reset_target` replace or restart the running firmware.
    `write_uart` can run commands on the board, and `run_gdb` can stop it and write to its memory.
    `run_pipeline` and `delegate_work` can do all of this.
    On real hardware, agents must ask for approval first.

!!! note "Register reads: can have side effects"
    Some peripheral registers change when `read_register` reads them, for example flags that clear on read.

All **55 tools**, sorted by MCP. The Monitor, CLI, and GitHub MCP are not here, because they have none of these:

| MCP | Tool | Purpose | Needs lock |
|---|---|---|---|
| **Main MCP** | `get_system_info` | OS, kernel, CPU, memory, root disk, and uptime | No |
| **Main MCP** | `get_job_status` | What runs now for all agents: pipelines with their current step and the expected end, and devices in use | No |
| **Main MCP** | `get_job_results` | Latest results of all pipelines, also of other agents, with the result folder | No |
| **Main MCP** | `get_job_log` | The complete stored logs of a job by its `RUN_ID`: list its files, read them in parts, or search in them | No |
| **Main MCP** | `get_mcp_status` | Which areas are free, and who waits for them: build, profiling, debug, the local LLM, each board and instrument, and each project that is built. Its [queue](queue-management.md#what-the-queue-knows): why each job waits, and when it starts | No |
| **Main MCP** | `get_devices` | Shared devices and who has locked them | No |
| **Main MCP** | `get_usb_adapters` | FTDI chips, Digilent devices, and UART adapters on the USB, with id and serial number; opens nothing | No |
| **Main MCP** | `lock_device` | Lock a device or a [project](main-mcp.md#one-agent-for-each-project) for exclusive use, or extend the lock | No |
| **Main MCP** | `unlock_device` | Release a device or a project; a virtual board stops | Yes |
| Build MCP | `build_project` | Build and verify a `CI_ID` and keep the build, in the background; [not a pipeline with a script](sub-mcp.md#build-mcp) | No |
| Build MCP | `get_build_status` | Result of a build, with the errors and warnings of each step | No |
| Build MCP | `run_rtl_simulation` | Simulate Verilog files with their testbench in Icarus Verilog | No |
| Build MCP | `get_waveform` | Changes of the signals in a simulation, or in another `.vcd` file | No |
| Docker MCP | `get_docker_status` | Does Docker run, its images and versions, who builds in one and what it needs, and do the settings fit | No |
| Docker MCP | `use_docker_image` | Build a project in another image or an older version, or with the installed tools | No, but refused while somebody builds it |
| Target Board MCP | `flash_firmware` | Load an ELF file onto a device and start it | Yes |
| Target Board MCP | `reset_target` | Reset a device and restart its firmware | Yes |
| Target Board MCP | `read_uart_log` | UART output since the last flash or reset, or since a serial port was locked | Yes |
| Target Board MCP | `write_uart` | Send text over the UART | Yes |
| Target Board MCP | `get_test_list` | The [board tests](../pytest-framework.md) with their modes, the channels that each one uses with `hil`, who has them now (`busy`), and your own groups | No |
| Target Board MCP | `run_test` | Run one test or a group in the background, once or repeatedly; different tests at the same time | No, it locks the instruments itself, and waits for them |
| Target Board MCP | `get_test_result` | Failed runs, failure rate, and the first errors | No |
| Target Board MCP | `stop_test` | Stop the tests of `run_test` | No |
| Debug MCP | `read_register` | A core register, peripheral register, or memory word | Yes |
| Debug MCP | `get_crash_dump` | Fault type, cause, failing instruction, registers, and stack | Yes |
| Debug MCP | `run_gdb` | Run GDB commands such as breakpoints and backtraces | Yes |
| Equipment MCP | `measure_voltage` | DC voltage with a Digilent device or an SCPI power supply | Yes |
| Equipment MCP | `measure_current` | Current at the output of an SCPI power supply | Yes |
| Equipment MCP | `capture_waveform` | Record voltages with a Digilent device: limits, mean, frequency, and files as SVG, CSV, for MATLAB, and for GTKWave | Yes |
| Equipment MCP | `measure_value` | One number of an SCPI instrument such as a multimeter | Yes |
| Equipment MCP | `capture_logic` | Logic levels with a Saleae or a Digilent device: edges, frequency, and files as SVG and for GTKWave | Yes |
| Equipment MCP | `decode_protocol` | What a UART, SPI, or I2C has sent, with a Saleae | Yes |
| Profiling MCP | `get_kernel_log` | **First look after a failure:** messages of the kernel (`dmesg`) of this server or of a board | Only for a board |
| Profiling MCP | `get_kernel_state` | Memory, load, heat, network errors, disk, and USB from `/proc` and `/sys` | Only for a board |
| Profiling MCP | `profile_firmware` | Functions in which firmware spends its time | Yes |
| Profiling MCP | `get_cpu_profile` | Functions in which a Linux process spends its CPU time | No |
| Profiling MCP | `get_memory_usage` | Linux processes that use the most memory; `limit`: `10`, at most `100` | No |
| Pipeline Runner | `get_pipelines` | Configured pipelines and their steps, and every CI_ID and CD_ID. With the channels of a pipeline and a CD_ID (a CI_ID has none), who uses it now (`busy`), and an `error` if something is missing now | No |
| Pipeline Runner | `run_pipeline` | Build, deploy, flash, and test in the background, one step after another; also one CI_ID or CD_ID alone | If it uses a device |
| Pipeline Runner | `get_pipeline_result` | State of a run, with the errors and warnings of each step | No |
| Pipeline Runner | `stop_pipeline` | Stop a run of this connection; deploying and flashing are finished first | No |
| Patch MCP | `get_bugs` | Recorded bugs (BUG_ID) with their root cause and patches | No |
| Patch MCP | `get_source_changes` | Which commit, patches, and other changes are in a build, or in the source now, see [Source in a Build](../code-modification/patch-management.md#source-in-a-build) | No |
| Patch MCP | `report_bug` | Record a problem of the source after the analysis of a failed test | No |
| Patch MCP | `propose_patch` | Record a recommended fix (PATCH_ID); it changes no source | No |
| Patch MCP | `apply_patch` | Apply an approved patch to the source of the target board, or add it to a recipe of Yocto, see [Options](../code-modification/patch-management.md#options) | Your approval of the patch, unless `auto` |
| Patch MCP | `update_patch` | Record that a patch is verified or rejected | No |
| Local LLM MCP | `get_local_llm` | Configured model, installed models, and how much of the model is in the graphics card | No |
| Local LLM MCP | `ask_local_llm` | Start an easy task; the answer is returned or written to a file | No |
| Local LLM MCP | `get_local_llm_result` | Collect the answers of a started job | No |
| Local LLM MCP | `delegate_work` | Run a pipeline, summarize its logs, commit, and push | No, it locks the device itself |
| Local LLM MCP | `get_delegated_work` | Result of the delegated work | No |
| Local LLM MCP | `collect_logs` | Collect and check UART logs and files from `/proc` and `/sys` | No, except for the log so far |
| Local LLM MCP | `get_local_llm_jobs` | The open and finished jobs of your account; `limit`: `20`, at most `100` | No |
| Local LLM MCP | `get_local_llm_report` | Report of one job: who, when, request, and results | No |

### Options of the Tools

An AI agent sees all options with their limits by itself. These are the ones that are not on another page:

??? info "Tool options: defaults and meanings"
    | Tool | Option | Default | Meaning |
    |---|---|---|---|
    | **All that start work or return its result** | `wait_seconds` | `0` | Waits up to 50 seconds for the result. With `0`, the answer comes at once, and you ask later with the `RUN_ID` |
    | `capture_waveform` | `channels` | `[1]` | Channels of the oscilloscope, up to 4 |
    | | `sample_rate`, `samples` | `1000000`, `8000` | Samples in a second, and how many: 16 to 65536, together at most 15 seconds |
    | | `range_volts` | `50` | `50`: -25 V to +25 V. `5`: about -2.5 V to +2.5 V, more exact |
    | | `trigger_level` | None | Starts at an edge at this voltage, -25 to 25 |
    | | `trigger_edge` | `"rising"` | Or `"falling"` |
    | | `trigger_channel` | The first of `channels` | Where it looks for the edge |
    | | `trigger_timeout_seconds` | `5` | How long it waits for the edge, up to 30 |
    | `get_waveform` | `start_ns`, `end_ns` | `0`, the end | Only this part of the time |
    | | `signals` | The first 16 | Up to 32 names |
    | | `limit` | `200` | Most changes for each signal, up to 2000 |
    | `get_cpu_profile` | `pid` | Needed | The process |
    | | `seconds` | `5` | How long, up to 30 |
    | `collect_logs` | `uart_device` | None | Reads the UART of this board. Without it, `files` is needed |
    | | `uart_seconds` | `10` | How long it listens, up to 600, if you have not locked the board |
    | | `analyze` | `true` | `false`: only collect, without an answer of the model |

## Linux Native Tools

<br/>

These are the usual programs of Linux. MCP is not needed for them: an agent starts them directly in the shell, which is faster and shows the whole output.

--8<-- "README.md:native-tools"

### Native Tools Behind MCP

!!! warning "Device lock: reserve before using native tools"
    `openocd` or a serial terminal in a shell can disturb the test of another agent. Reserve the device first: `lnxdev-cli use BD-A openocd ...`

The MCP tools use Linux native tools as well. They only add the status, the waiting line, and the report:

| Sub MCP | Starts these Linux native tools |
|---|---|
| Build MCP | `make`, `cmake`, `ninja`, `gcc`, `iverilog`, `vvp` |
| Target Board MCP | `openocd`, `esptool`, `ssh`, `qemu-system-arm`, `qemu-system-xtensa`, `qemu-system-aarch64`; pyserial for the UART |
| Debug MCP | `gdb-multiarch`, `openocd` |
| Profiling MCP | `dmesg`, files in `/proc` and `/sys`, and `perf` |
| Equipment MCP | No program of Linux: the WaveForms SDK for Digilent, the program Logic 2 for Saleae, and SCPI commands for power supplies and multimeters |
| Local LLM MCP | `ollama`, `git`, [`gh`](../github-docker-setup.md#gh) |
| Patch MCP | Only `git` |
| Docker MCP | Only `docker` |
| Monitor MCP | Files in `/sys` and `/proc`, and `ip` for the network. It opens no device |
| CLI MCP | None itself: `lnxdev-cli` starts what you ask for |
| GitHub MCP | `github-mcp-server`, the official program of GitHub |

!!! success "Next"
    Register your boards in [Device Locks](device-locks.md), or start without hardware on the [Virtual Board](virtual-board.md).
