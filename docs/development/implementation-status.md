# Implementation Status

<br/>

!!! abstract "Implementation Status"
    What works today, and with what it was tried. State of 2026-12-30.
    [Development Roadmap](development-roadmap.md) · [Pipeline Plan](../pipeline-plan.md) · [Source Structure](../source-structure.md)

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Works** | Implemented, and its tests pass |
    | **Tried with** | `mock` is only simulated, *virtual* is a board in QEMU, **real** is real hardware |
    | **Planned** | Not implemented |

## Server

<br/>

| Part | State | Tried with |
|---|---|---|
| **[Main MCP](../tools/main-mcp.md)**: status, locks, waiting line, time estimates | Works | **Real** boards |
| Connection of an agent **through SSH** with STDIO, and the installation through SSH | Works | Installed with the VS Code tasks. Then agents without a shell, two of them at the same time, have used 44 of the 50 tools that existed then, with a virtual board, the local LLM, a simulation, and a real Analog Discovery 2. An ESP32 was read through JTAG with a command. The server was WSL, on the same PC. Also on a new Ubuntu 24.04 server in a virtual machine: first key with a password, installation, an agent with a test, and a restart. **Not tried** with a second real computer, and not with Codex |
| **[One lock](../tools/device-locks.md)** for agents, GitHub issues, and commands, also for the project that is built | Works | **Real** ESP32. The project: only in the tests |
| **[CLI MCP](../tools/device-locks.md#commands-come-last)**: commands come last, and stop for agents and issues | Works | **Real** ESP32: an agent got the board of a command after 1.7 s, and after a flash had ended; the GitHub issue [#136](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/136) came before a command |
| **[Monitor](../tools/monitor.md)**: Sub MCPs, cables, runs without progress | Works | A pretended port, no real cable |
| [Skills](../workspace-structure.md#skills-for-ai-agents), so that agents make settings, pipelines, tests, projects, and toolchains in the same format | Works | Claude Code and Codex have each found `make-configs` by themselves, and followed it. Codex has written the files of a toolchain and a pipeline in the right format, without being told about the skills; they were only shown, not run |
| **[Sub MCPs](../tools/sub-mcp.md)**: build, boards, debug, profiling, equipment | Works | **Real** boards; see the instruments below |
| [Local LLM MCP](../tools/local-llm.md) | Works | Ollama on the server |
| [Recommend a model](../tools/local-llm.md#which-model) of Ollama for the graphics card: `lnxdev-cli model` | Works | **Real** graphics card with 6 GB, four models. Its memory is read in WSL since the driver 621.47 |
| [Check and fix the GPU](../tools/local-llm.md#check-local-llm) of the local LLM: `lnxdev-cli model --check`, `--fix`, and the Monitor MCP | Works | `--check` with a **real** RTX 2060. `--fix` only with imitated commands |
| [GitHub MCP](../tools/sub-mcp.md#github-mcp), and [tests from issues](../tools/github-issue-driven-workflow.md) | Works | **Real** boards. Real requests have passed, and some have failed and got `test:failed`, such as 1 of 10 runs of `CT-SNIFFER-002`. The full report on the server then had the summary of the local LLM (`BG-ESP32-001`) |
| An issue that is [kept by the Main MCP](../tools/github-issue-driven-workflow.md): interrupted runs, no internet | Works | An imitated GitHub |

## CI, CD, and CT

<br/>

| Part | State | Tried with |
|---|---|---|
| **`CI_ID`** with its environment, **`CD_ID`** with its flash settings | Works | **Real** ESP32 |
| [Build in Docker](../toolchains.md#build-in-docker), and [images on Docker Hub](../github-docker-setup.md#docker-images) | Works | `arm-build`: `CI-HELLO-001`, compiled from the beginning. `esp32-build`: `PL-Sim_ESP32-CI-CD-CT-UART-Full-001`, `PL-ESP32-CI-CD-CT-MULTI-Full-001` with the **real** ESP32, and `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` with the **real** ESP32-S3 |
| **[Status, channel, and phase](../tools/sub-mcp.md#status-channel-and-phase)** of all Sub MCPs, known by the Main MCP | Works | **Real** USB: 2 UARTs, 1 JTAG, an Analog Discovery 2; a detached one was shown as `missing`, and came back |
| **[Errors before the start](../tools/main-mcp.md#errors-before-the-start)** of a pipeline, CI, CD, or test | Works | **Real** server: a wrong board, and a pipeline that would have deleted the Wi-Fi sniffer |
| [Docker MCP](../tools/sub-mcp.md#docker-mcp) | Works | With a real build: containers counted, image exchanged and put back, and Docker stopped in the middle of a build: the failure names Docker, and the status its options |
| [Host tools in Docker](../toolchains.md#host-tools-in-docker) | Works | KiCad, ngspice, and Gerbv, with the same versions as on the server. 2026-12-30, after a new installation: `PL-Filter-DV-MULTI-Design-001` and `PL-AM62A7_Custom-DV-MULTI-Design-001`, 53 calls into the container |
| [Different tests at the same time](../tools/device-locks.md), and the place of each device on the USB | Works | **Real** boards: two agents with 13 jobs for the ESP32, the Digilent, and the sniffer at once, then 5 jobs repeated 3 to 5 times. Each one waited for its device, none for ever |
| **[`BOARD_ID` of every test and pipeline](../tools/mcp-id-channel-management.md#board_id-of-a-test-and-a-pipeline)**, with `NoBoard` | Works | **Real** ESP32, ESP32-S3, and Digilent, and all simulated tests |
| **`BUG_ID`** and **`PATCH_ID`** | Works | **Real** ESP32 |
| [Approval of a patch](../code-modification/patch-management.md#approve-a-patch) with `lnxdev-cli patch`, and `apply_patch` with its [options](../code-modification/patch-management.md#options): `ask` or `auto`, branch, commit, push | Works | Git projects made for the tests |
| The whole way from a failed test to `verified`, with the MCP tools of an installed server | Works | A practice project with the virtual board, with `ask` and `auto`. The target source had no real bug yet |
| The same for [Yocto](../code-modification/patch-management.md#yocto) | Works | A real build with `bitbake` (Yocto 5.0) applied the patch, and the program was right. **Not tried** on a board |
| [Pipelines](../tools/pipeline-runner.md), also repeated | Works | **Real** ESP32: the six pipelines of `BD-ESP32`, and `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` with the **real** ESP32-S3; also CI, CD, and CT only with IDs |
| Several projects in [`target_projects`](../workspace-structure.md), and the cross compilers in `target_tools` | Works | **Real** server: all pipelines without a board, and those of the **real** ESP32, with `hello` and `esp32-test-firmware` |
| [VS Code Debugging](../vs-code-debugging.md): a test, the virtual board, and an ESP32 | Works | The debug programs of the extensions on the server, with **BD-ESP32** as well. Started by a program, not by a click in the window |
| **Issues, two agents, and a command at the same time** | Works | **Real** boards, 2026-12-30: 9 issues ([#167](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/167) to [#175](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/175)), 7 jobs of agents, and one command. Two issues with a wrong `BOARD_ID` were refused with the reason, all others passed |
| CT Request on GitHub | Works | A real issue, [#103](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/103), with `mock` |
| Request on GitHub **without labels**: the server [reads the form itself](../tools/github-issue-driven-workflow.md#labels) | Works | **Real** issues, [#145](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/145) and [#146](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/146), made while the workflow that adds the labels was off |
| **PL Request on GitHub** | Works | A real issue, [#104](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/104), with the **real** ESP32: CI, CD, and CT |
| CI/CD Request on GitHub | Works | A real issue, [#102](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/102), with the virtual ESP32 |
| HW Request and PT Request on GitHub | Works | **Real** issues: `HW-PCB-FILTER-001`, `HW-RTL-FIFO-001`, `HW-RTL-PWM-001`, `HW-PCB-AM62A7-001`, and `HW-PCB-AM62A7-CUSTOM-001` ([#137](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/137), with the form of today), and the `BUG_ID` `BG-ESP32-001` on the real ESP32: found, corrected, and not seen again in 10 runs. A `PATCH_ID`, [#128](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/128), on a practice server with the virtual ESP32: *the bug is still there* before the change, and *did not appear* after it |

## Execution Results

<br/>

| Part | State | Tried with |
|---|---|---|
| **[All Servers](../tests/all-servers.md)**, with a tab for each kind of result | Works | The results of Server-JH. With several servers only in the tests |
| [Pipeline Results](../tests/pipeline-results.md), [CI/CD Results](../tests/ci-cd-results.md), [CT Results](../tests/ct-results.md), [Patch Results](../tests/patch-results.md), and [Hardware Results](../tests/hardware-results.md) | Works | The results of Server-JH |

## Boards and Instruments

<br/>

| Part | State | Tried with |
|---|---|---|
| **ESP32**: flash, UART, JTAG, crash, watchdog, FreeRTOS, radio | Works | **Real** |
| **ESP32-S3** as the Wi-Fi sniffer | Works | **Real** |
| **ESP32-S3** as a target board: flash and reset [through its UART](../tools/esp32.md#an-esp32-s3-without-a-debug-probe), crash, watchdog, FreeRTOS, radio | Works | **Real** |
| ESP32-S3: JTAG through its own USB port, `303a:1001` | Works | **Real**: flash, reset, registers, a breakpoint, `CT-JTAG-002` to `004`. After a restart of the chip its USB port is gone for a moment, so WSL needs `usbipd attach` again |
| Virtual Cortex-M3, ESP32, and ARM64 Linux | Works | Virtual |
| **FT2232H** | Works | **Real**: only the tests without wires |
| **Analog Discovery 2** | Works | **Real**: 21 of 30 tests: those that only measure, those that drive its digital pins, and with wires `005`, `007` to `009`, and `013`. The other 9 with wires only with `mock` |
| Cortex-M with a debug probe | Works | `mock`. The crash dump only on the virtual board |
| Board with Linux: console, SSH, network | Works | Virtual |
| Saleae, power supply, multimeter | Works | `mock` |
| Thermal camera | Works with images that exist | `mock`. Taking an image from a real camera is **not implemented** |
| FPGA with a real board | **Planned** | - |

### Tests With Real Hardware

What each group of tests can do with `hil`, and with which hardware it was tried:

| Part | Implemented | Tried with real hardware |
|---|---|---|
| **FT2232H**, `CT-FTDI-*` | **Yes**: 11 of 18 tests use only the loopback inside the chip | **Passed** on 2026-12-26: these 11, with a board connected |
| **Digilent**, `CT-DIGILENT-*` | **Yes**: 7 of 30 tests use only inputs, and 9 drive pins without wires | Passed on a real Analog Discovery 2. Needs [Adept and WaveForms](../tools/sub-mcp.md#download-the-digilent-packages) for Linux on the server, in WSL too; those of Windows are not enough |
| Bench, `CT-BENCH-*`, and Saleae, `CT-SALEAE-*` | **Yes** | Not yet: the instruments are missing |
| **USB-JTAG of the target board**, `CT-JTAG-001` | **Yes**: only the chip number | Works with an ESP32. **1 of 421 runs failed** on 2026-12-26: a read had no answer. That was with the old firmware, and before the test discarded an old byte of the adapter. Since then, **0 of 500 runs failed**. This does not prove the cause: a failure that rare stays away in 500 runs with a chance of about 30%. See [issue 9](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/9) |
| **USB-UART of the target board**, `CT-UART-002` to `004` | **Yes** | **Passed** on 2026-12-26 with an ESP32; `002` and `003` again on 2026-12-27, when `003` also [found a mistake in the firmware](../pipeline/overview.md#example-a-bug-on-a-real-board). `002` and `003` also with an ESP32-S3 on 2026-12-28 |
| **Processor and RAM of the target board**, `CT-JTAG-002` to `004` | **Yes** | **Passed** on 2026-12-26 and 2026-12-27 with an ESP32 |
| **Profilers**, `CT-JTAG-PROFILE-001`, `CT-PROFILE-PERF-001`, `CT-PROFILE-MASSIF-001`, and `CT-PROFILE-TIME-001`, and **test tools**, `CT-TOOL-*` | **Yes** | **Passed** on 2026-12-26 and 2026-12-27 with an ESP32 |
| Profilers of the server, the other `CT-PROFILE-*` | Not needed: they measure the server itself, with `mock` | cyclictest was not tried anywhere |
| **Wi-Fi, memory, crash, watchdog, FreeRTOS, a pin, and SPI of an ESP32**, `CT-ESP32-001` to `008` | **Yes** | **Passed** on 2026-12-26 to 2026-12-28 with an ESP32, and on 2026-12-28 with an ESP32-S3 |
| Network of the target board, `CT-NETWORK-002` | **Yes** | Not yet: needs a board with Linux, and the permission of `tcpdump` |
| Wi-Fi sniffer, `CT-SNIFFER-*` | **Yes** | **Passed** on 2026-12-26 and 2026-12-27: all 5, with an ESP32 that sends and an ESP32-S3 that listens |
| USB of the target board, FPGA, and thermal camera | Not yet: only `mock` | The hardware is missing |
| Start from a [GitHub issue](../tools/github-issue-driven-workflow.md) | **Yes**, with `hil = true` in `[issues]` | **Works**: a pipeline with the real ESP32 in [issue 104](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/104), and tests in [issue 9](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/9) and [issue 10](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/10) |

## Hardware Verification

<br/>

| Part | State | Tried with |
|---|---|---|
| **ERC, DRC, simulation, RTL**: all `DV-*` tests | Works | Real programs, such as KiCad and ngspice |
| An own circuit board from the one of TI: `PL-AM62A7_Custom-DV-MULTI-Design-001` | Works | The real design of the SK-AM62A-LP with 12 layers: circuit rules, list of parts, DRC, signals, and files for the factory. **Not checked**: copper areas. Nothing was built from it |
| An own circuit board with an ESP32-S3: `PL-ESP32_S3_Custom-DV-MULTI-Design-001` | Works | The real design of the ESP32-S3-DevKitC-1 v1.1: all pins and holes as in the files of Espressif, circuit rules, DRC, reset, and files for the factory. **Not checked**: copper areas and the antenna. Nothing was built from it |
| Order at PCBWay | Works | An imitated manufacturer. The real one needs a key |

## Problems Found

<br/>

What the complete test on 2026-12-30 has found: a new installation through SSH, all tests with `mock`, all pipelines, the real boards, and two agents at the same time.

| Problem | Cause | Now |
|---|---|---|
| **`PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` would have deleted the Wi-Fi sniffer**, and only then failed | The tests were compared with the board after the flash | **Refused before the start**, with the reason |
| A pipeline could use an instrument that it had not reserved | Only the board was compared | The test is refused: add the instrument to `uses` |
| Two pipelines of one agent could switch the same power supply | The supply was missing in the comparison | The second one is refused |
| A pipeline that had found a bug was repeated on its usual board | The board of the old result was not read | The same board again, and a wrong `BOARD_ID` is refused |
| `lnxdev-cli list` took 7 seconds | It read the USB and the settings again for each test | 2.6 seconds |
| A new installation left a link to the old `devices.toml` | The workspace behind it was gone | It is removed |
| `PL-ESP32-CT-ESP32-Crash-001` failed in the new workspace | The names of the functions come from the firmware, which was not built yet | No defect: [build first](../linux-server-setup.md#install-again) |
| The queue showed `channels none` for a test of an issue on `NoBoard` | The issue told only its name while it waited | It tells all its channels |
| The JTAG tests refused an ESP32-S3, and the profiler did not know its firmware | They had the addresses of an ESP32 only | Both chips are known. The place of the checksum comes from the ELF file. GDB for this chip is installed too: a breakpoint and `bt` worked on the **real** one |
| `CT-JTAG-PROFILE-001` failed on an ESP32-S3 | Each stop through its JTAG takes 0.3 seconds. The firmware was late afterwards, and looked busy for 98.9% of the time instead of 25% | An ESP32-S3 is not stopped any more: OpenOCD reads its register `DEBUGPC`, about 11 000 times a second |
| A lock of `lock_device` for a project can end during a build | A build of the agent that has reserved the project itself takes no lock of its own. When the time of `lock_device` is over before the build, another agent can build the same source | **Open**. Reserve longer than the build takes; the default is 30 minutes. Found by Codex in a review, not seen in a test |
| `lnxdev-cli use hello make`, killed with `kill -9`, can leave `make` running without a lock | The Main MCP gives the project back when the command is gone, and does not see its child | **Open**. End the command with ++ctrl+c++ |
| CI of `main` ended without a test | The download of the Ubuntu packages stood still on the computer of GitHub, until the limit of 20 minutes | Started again, and passed. Only a CI with the result `success` counts |
| `CT-TOOL-LTRACE-001`, number 006 of the test tools until 0.26.0, failed once: "0 calls of `write`", although every message came back | The server kept only the first 10 lines of `ltrace`, sorted by time. Once `write` was the ninth function, and was cut off | `strace` and `ltrace` keep 40 lines. Found by Claude Code and Codex independently |
| An ESP32-S3 was silent once: both cores were halted, without a debugger | Not known. It came after GDB, a flash through JTAG, and a restart by the watchdog; the same steps did not show it again | **Open**. `run_gdb` with `bt` shows where it stands, and lets it run again |
| A result did not tell which containers it had used | Docker was only named in the build step | `run-*-log-docker.log` of each run, and its link under **Run Logs** |
| Nobody could see what the Local LLM was asked | Only its answers were stored | [AI Logs](../tools/local-llm.md#ai-logs), on the page of each result |
| GitHub issues got no answer after the new installation | `github-mcp-server` is in the workspace, and was missing | [Install it again](../linux-server-setup.md#install-again) |

## Tools of the Server

<br/>

??? question "Server tools list: how it is kept right"
    `scripts/check_docs.py` compares the documents with the source in every CI: commands, options, the options of `step`, MCP tools, virtual boards, settings and their examples, fields of the results, and forms. Whether something was tried with real hardware is written by hand, see [Tests With Real Hardware](#tests-with-real-hardware).

| Part | State | Tried with |
|---|---|---|
| gdb, valgrind, strace, ltrace, tcpdump, perf, uftrace, iperf3 | Works | The real programs |
| pidstat, iostat, fio | Works | The real programs, in the CI on GitHub |
| cyclictest | Written | **Not tried**: neither the server nor the CI allows real-time programs |
| ftrace, bpftrace | Works, only for `root` | The real programs, on the server as `root` |
| LTTng | Works | The real program with the events of a program; events of the kernel were not tried |
| Wireshark in a test | Works | **Real** ESP32 and ESP32-S3: `tshark` reads the recorded Wi-Fi |

!!! success "Next"
    What comes next: [Development Roadmap](development-roadmap.md).
