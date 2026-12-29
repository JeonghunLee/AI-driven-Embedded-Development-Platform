# Toolchains

<br/>

!!! abstract "Toolchains"
    A toolchain turns your source into a program for one kind of processor. This page shows which ones the server uses, where they are, and how to add your own.
    [Target Boards](target-boards.md) · [Install Tools](install-tools.md) · [Pipeline Runner](tools/pipeline-runner.md)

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

!!! question "Why is this important"
    | Reason | Example |
    |---|---|
    | **Another version builds another firmware** | A test fails, although nobody has changed the source |
    | **The server builds for everybody** | All agents and pipelines use the same version, and not the one of a single PC |

## Used Toolchains

<br/>

| Target | Toolchain | Where | Used by |
|---|---|---|---|
| **ESP32**, real and virtual | ESP-IDF 6.1.1 with `xtensa-esp-elf` | `~/workspace/target_tools/esp-idf` | `BD-ESP32`, `BD-Sim-ESP32`, see [ESP32 (ESP-IDF)](tools/esp32.md) |
| **Cortex-M3**, virtual | `arm-none-eabi-` of `binutils-arm-none-eabi`, and `gdb-multiarch` | Ubuntu | `PL-hello`, `PL-Firmware-Size`, see [Virtual Board (QEMU)](tools/virtual-board.md) |
| **The server itself** | `gcc` and `make` | Ubuntu | `PL-C-Check`, `PL-C-Profile` |
| **FPGA**, simulation only | Icarus Verilog | Ubuntu | `PL-FPGA-Check`, `run_rtl_simulation` |

!!! note "Boards with Linux"
    A board with Linux needs its own toolchain, usually the SDK of its manufacturer or of Yocto. The server has none, because it depends on your board. Add it as below.

## Install

<br/>

| Toolchain | Command |
|---|---|
| Those of Ubuntu | `lnxdev-cli config --check --install`, or the task `Setup-2: Install Missing Tools`, see [Install Tools](install-tools.md) |
| [ESP-IDF](tools/esp32.md#tools) | `lnxdev-cli install esp-idf`; no `sudo`, everything is in `target_tools` |

## Add Your Own

<br/>

**Each project has a file with its cross compilers, `~/workspace/target_tools/<PROJECT>.toml`.** It has the same name as the folder in `target_projects/`. Give each compiler a name, and the folder with its programs:

```toml
# ~/workspace/target_tools/my-board.toml, for target_projects/my-board
gcc-arm = "/opt/gcc-arm-14.2/bin"      # outside the workspace: the whole path
gcc-riscv = "gcc-riscv-13/bin"         # in target_tools: without a / in front
```

| Where is the compiler? | Line in the file | Example |
|---|---|---|
| **Outside**, such as an SDK of a manufacturer or of Yocto in `/opt` | The whole path. Leave the compiler where it is | `my-board.toml` above |
| **In `target_tools/`** | The path without a `/` in front | `esp32.toml`: `esp-idf = "esp-idf-tools/bin"` |
| Package of Ubuntu | `/usr/bin` | `hello.toml`: `arm-none-eabi = "/usr/bin"` |

!!! info "What the file does"
    | Question | Answer |
    |---|---|
    | When is it used? | For every build in the folder of this project, by a pipeline or a `CI_ID`. Other projects do not see it |
    | Must a compiler in `target_tools/` be named as well? | **Yes.** Nothing there is found without the file |
    | Two compilers with the same program? | The first line is used |
    | Who makes the file? | `lnxdev-cli project clone` makes it for a new project, with examples. The installation has those of `hello` and `esp32` |

Then check it, and use it in the script of a pipeline or in a `CI_ID`:

```bash
lnxdev-cli config --check                       # shows each one: Found, or Wrong if the folder does not exist
step build make CROSS_COMPILE=arm-none-linux-gnueabihf-
```

!!! warning "Not in ~/.bashrc"
    `export PATH=...` there works only in your own terminal. The Main MCP, `cron`, and an AI agent do not read it.

| Setting | Meaning |
|---|---|
| **`target_tools/<PROJECT>.toml`** | For all builds of this project. Searched first. Only on this server, never in Git |
| `tools` in `pipeline_runner.toml` | For all pipelines; not for cross compilers |
| `tools` in the TOML file of one pipeline | Only for this one. Its folders are searched first, so it can use another version |
| `tools` in the [environment of a `CI_ID`](pipeline/ci.md#environment-of-a-ci_id) | Only for this `CI_ID`, searched before all others. `programs` there also checks the version |
| `{target_tools}` | The folder `~/workspace/target_tools`, only for cross compilers |
| `{mcp}` | The folder `~/workspace/mcp`; `{mcp}/tools` has all other programs |

!!! tip "A new toolchain builds again"
    With `--continuous`, the build is skipped while nothing has changed. The programs in `tools` count as well: after an update of the toolchain, the next run builds and flashes again.

!!! warning "Not into the repository"
    Toolchains are large and have their own licenses. They stay on the server, in `target_tools`.

!!! success "Next"
    Choose where the firmware runs: [Target Boards](target-boards.md), [Virtual Board (QEMU)](tools/virtual-board.md), or [ESP32 (ESP-IDF)](tools/esp32.md).
