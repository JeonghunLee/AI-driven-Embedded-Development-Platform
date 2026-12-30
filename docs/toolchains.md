# Toolchains

<br/>

!!! abstract "Toolchains"
    A toolchain turns your source into a program for one kind of processor. This page shows which ones the server uses, where they are, and how to add your own.
    [Target Boards](target-boards.md) · [Tool Installation](tool-installation.md) · [Pipeline Runner](tools/pipeline-runner.md)

```mermaid
flowchart LR
    SRC["Source"] --> TC["TOOLCHAIN <br/> compiler, assembler, <br/> linker, debugger"]
    TC --> A["Program for <br/> the server"]
    TC --> B["Firmware for a <br/> virtual board"]
    TC --> C["Firmware or program <br/> for a real board"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class SRC entry
    class TC focus
    class A,B,C result
```

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Toolchain** | The programs that build and debug: compiler, assembler, linker, and GDB |
    | **Cross compiler** | Runs on the server, but builds for another processor, such as an ARM |
    | **Target** | The processor that the program runs on |
    | **Prefix** | The beginning of all program names of a toolchain, such as `arm-none-eabi-` in `arm-none-eabi-gcc` |
    | **SDK** | A toolchain together with the libraries of a chip or a Linux system, such as ESP-IDF |

??? question "Toolchains: why they are important"
    | Reason | Example |
    |---|---|
    | **Another version builds another firmware** | A test fails, although nobody has changed the source |
    | **The server builds for everybody** | All agents and pipelines use the same version, and not the one of a single PC |

## Used Toolchains

<br/>

!!! note "Linux boards: they need their own toolchain"
    A board with Linux needs its own toolchain, usually the SDK of its manufacturer or of Yocto. The server has none, because it depends on your board. Add it as below.

| Target | Toolchain | Where | Used by |
|---|---|---|---|
| **ESP32**, real and virtual | ESP-IDF 6.1.1 with `xtensa-esp-elf` | The image `esp32-build`; without Docker `~/workspace/target_tools/esp-idf` | `BD-ESP32`, `BD-ESP32_S3`, `BD-Sim_ESP32`, see [ESP32 (ESP-IDF)](tools/esp32.md) |
| **Cortex-M3**, virtual | `arm-none-eabi-` of `binutils-arm-none-eabi`, and `gdb-multiarch` | Ubuntu | `PL-Sim_1-CI-CD-CT-MULTI-Hello-001`, `PL-NoBoard-CI-Size-001`, see [Virtual Board (QEMU)](tools/virtual-board.md) |
| **The server itself** | `gcc` and `make` | Ubuntu | `PL-NoBoard-CI-CT-MULTI-Check-001`, `PL-NoBoard-CI-CT-MULTI-Profile-001` |
| **FPGA**, simulation only | Icarus Verilog | Ubuntu | `PL-FPGA-DV-RTL-Logic-001`, `run_rtl_simulation` |

## Install

<br/>

| Toolchain | Command |
|---|---|
| Those of Ubuntu | `lnxdev-cli config --check --install`, or the task `Remote Setup-2: Install Missing Tools`, see [Tool Installation](tool-installation.md) |
| [ESP32](tools/esp32.md#tools) | **With Docker: nothing for the build**, the first one gets the image. `lnxdev-cli install esp-idf` then installs only the tools to flash and debug. Without Docker: `lnxdev-cli install esp-idf`, no `sudo` |

## Add Your Own

<br/>

**Each project has a file with its cross compilers, `~/workspace/target_tools/<PROJECT>.toml`.** It has the same name as the folder in `target_projects/`. Give each compiler a name, and the folder with its programs:

```toml
# ~/workspace/target_tools/my-board.toml, for target_projects/my-board
gcc-arm = "/opt/gcc-arm-14.2/bin"      # outside the workspace: the whole path
gcc-riscv = "gcc-riscv-13/bin"         # in target_tools: without a / in front
```

!!! info "Toolchain file: what it does"
    | Question | Answer |
    |---|---|
    | When is it used? | For every build in the folder of this project, by a pipeline or a `CI_ID`. Other projects do not see it |
    | Must a compiler in `target_tools/` be named as well? | **Yes.** Nothing there is found without the file |
    | Two compilers with the same program? | The first line is used |
    | Who makes the file? | `lnxdev-cli project clone` makes it for a new project, with examples. The installation has those of `hello` and `esp32-test-firmware` |

| Where is the compiler? | Line in the file | Example |
|---|---|---|
| **Outside**, such as an SDK of a manufacturer or of Yocto in `/opt` | The whole path. Leave the compiler where it is | `my-board.toml` above |
| **In `target_tools/`** | The path without a `/` in front | `esp32-test-firmware.toml`: `esp-idf = "esp-idf-tools/bin"` |
| Package of Ubuntu | `/usr/bin` | `hello.toml`: `arm-none-eabi = "/usr/bin"` |

!!! warning "`~/.bashrc`: do not add it there"
    `export PATH=...` there works only in your own terminal. The Main MCP, `cron`, and an AI agent do not read it.

Then check it, and use it in the script of a pipeline or in a `CI_ID`:

```bash
lnxdev-cli config --check                       # shows each one: Found, or Wrong if the folder does not exist
step build make CROSS_COMPILE=arm-none-linux-gnueabihf-
```

!!! tip "New toolchain: it builds again"
    With `--continuous`, the build is skipped while nothing has changed. The programs in `tools` count as well: after an update of the toolchain, the next run builds and flashes again.

!!! warning "Toolchains: do not put them into the repository"
    Toolchains are large and have their own licenses. They stay on the server, in `target_tools`.

| Setting | Meaning |
|---|---|
| **`target_tools/<PROJECT>.toml`** | For all builds of this project. Searched first. Only on this server, never in Git |
| `tools` in `pipeline_runner.toml` | For all pipelines; not for cross compilers |
| `tools` in the TOML file of one pipeline | Only for this one. Its folders are searched first, so it can use another version |
| `tools` in the [environment of a `CI_ID`](pipeline/ci-cd-ct.md#environment-of-a-ci_id) | Only for this `CI_ID`, searched before all others. `programs` there also checks the version |
| `{target_tools}` | The folder `~/workspace/target_tools`, only for cross compilers |
| `{mcp}` | The folder `~/workspace/mcp`; `{mcp}/tools` has all other programs |

## Build in Docker

<br/>

**Two settings: 1. Docker in `target_dockers/`, the default as long as it runs. 2. [Installed tools](#add-your-own) in `target_tools/`, an option.**

**This is the first choice: a Dockerfile has the whole build environment of a project.** The files are in `~/workspace/target_dockers/`, a few for all projects. Only the build goes into the container; the board stays with the server:

```mermaid
flowchart LR
    HUB[("Docker Hub <br/> images")] <--> BUILD["DOCKER <br/> build"]
    BUILD --> FW["Firmware"]
    FW --> HW["Server itself <br/> flash, JTAG, UART, <br/> instruments"]
    HW --> BOARD["Target board"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class HUB entry
    class BUILD focus
    class FW,HW result
    class BOARD target
```

```text
~/workspace/target_dockers/
├── SKILL.md                       # skill for AI agents: how to make a Dockerfile here
├── Dockerfile.target.esp32.6.1.1  # target boards with an ESP32 or ESP32-S3
├── Dockerfile.target.arm.1.0      # target boards with ARM: Cortex-M, Cortex-R, ARM64 Linux
├── Dockerfile.host.tools.1.0      # work without a board: C and C++, FPGA, PCB
└── versions.txt                   # checksum of each version
```

!!! info "The name: `Dockerfile.host.<name>.<version>` or `Dockerfile.target.<name>.<version>`"
    | Part | Meaning |
    |---|---|
    | **`host`** | Tools for the work of the server itself, without a board |
    | **`target`** | Tools for a target board: compilers, SDK, and other development tools |
    | **`<name>`** | What it is for, such as a family of chips: `esp32`, `arm`. Never one project |
    | **`<version>`** | The same as that of the image in the first line |

!!! tip "Docker build environment: another environment or older version"
    Add your project to the line `projects` of the file that fits. To exchange the environment, **move the name into another file**, also into an older version. Nothing else changes, and the image is not made again.

!!! warning "Docker image version: it never changes"
    For a change, copy the file with a **higher version**, move the projects into it, and keep the old one without projects: an old build can then be repeated. `versions.txt` has the checksum of each version, and the CI stops when a version was changed.

The first two lines name the image, and **the projects that are built in it**:

```dockerfile
# image: jeonghunlee/esp32-build:6.1.1
# projects: esp32-test-firmware, wifisniffer
FROM espressif/idf:v6.1.1
```

| Question | Answer |
|---|---|
| When is it used? | For every [`CI_ID`](pipeline/ci-cd-ct.md#continuous-integration-ci) of a project that is named here. No setting turns it on |
| And without Docker, or when it does not run? | **1. Docker, 2. what is installed on the server**: the build uses `target_tools/<PROJECT>.toml`, as [above](#add-your-own), and `build.json` says so. A `CI_ID` with its own `tools` always does |
| Where does the image come from? | From [Docker Hub](https://hub.docker.com/u/jeonghunlee). If it is not there, or was made from another `Dockerfile`, the server makes it |
| What does the container see? | Only the folder of the project. Boards and instruments stay with the server, because a USB device gets lost in a container after a reset |
| How many run at once? | **One build for every 4 processors**, at least one: 3 on a server with 12. The next one waits. They share the processors, so each one takes longer than alone |
| Which image is used now, and how do I change it? | [Docker MCP](tools/sub-mcp.md#docker-mcp) |
| How do I see it? | The step `environment` and `build.json` of the build name the image |

Install Docker and register an image: [Docker Images](github-docker-setup.md#docker-images).

!!! warning "Docker image: what must not be in it"
    Source, passwords, keys, and SDKs whose license does not allow it: everybody can download a public image.

### Ready Images

??? question "Ready images: why not one for each project?"
    Each image takes space, and time for its download. Projects that share one download it once. Tools for a board and tools for the server stay apart, so that no build downloads the other half.

**Few images, each for several projects.** They are on [Docker Hub](https://hub.docker.com/u/jeonghunlee):

| For | Image | Builds |
|---|---|---|
| **Target board** | `esp32-build:6.1.1` | ESP32 and ESP32-S3, with ESP-IDF 6.1.1 |
| **Target board** | `arm-build:1.0` | Firmware for a Cortex-M or Cortex-R, and programs, kernel, and U-Boot for ARM64 Linux, such as the AM62A7 |
| **Server** | `host-build:1.0` | Work without a board: C and C++ with Valgrind and coverage, FPGA logic with cocotb and Yosys, PCB with KiCad and ngspice |

### Host Tools in Docker

**KiCad, ngspice, and Gerbv run in Docker too**, in the image `host-build`:

```bash
lnxdev-cli install host-tools
```

??? question "Icarus Verilog: why it stays on the server"
    Its simulations load Python of the server, and get a limit for the size of their waveform. A container would be outside this limit.

!!! note "Host tools: still on the server"
    Only four small programs for flash, GDB, and QEMU: `lnxdev-cli install esp-idf`, [0.3 GB in 20 seconds](tools/esp32.md#tools). ESP-IDF itself stays in the image.

| Question | Answer |
|---|---|
| What changes for you? | Nothing: `kicad-cli`, `ngspice`, and `gerbv` have the same names, for you, the tests, and the pipelines |
| How fast? | **0.1 seconds** for each start, because one container always stays |
| And when Docker does not run? | The programs of Ubuntu are used, if they are installed. That is an option |
| Does it need a lock? | No, it uses no device. Any number of them can run at once |
| What does the container see? | Only `~/workspace` and `/tmp`, and it has no network |

!!! success "Next"
    Choose where the firmware runs: [Target Boards](target-boards.md), [Virtual Board (QEMU)](tools/virtual-board.md), or [ESP32 (ESP-IDF)](tools/esp32.md).
