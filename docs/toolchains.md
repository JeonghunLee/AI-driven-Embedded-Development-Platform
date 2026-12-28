# Toolchains

<br/>

!!! abstract "Toolchains"
    A toolchain turns your source into a program for one kind of processor. This page shows which ones the server uses, where they are, and how to add your own.
    [Target Boards](target-board.md) · [Install Tools](mcp-server.md#install-tools) · [Pipeline Runner](tools/pipeline.md)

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
| **ESP32**, real and virtual | ESP-IDF 6.1.1 with `xtensa-esp-elf` | `~/workspace/mcp/tools/esp-idf` | `BD-ESP32`, `BD-Sim-ESP32`, see [ESP32 (ESP-IDF)](tools/esp32.md) |
| **Cortex-M3**, virtual | `arm-none-eabi-` of `binutils-arm-none-eabi`, and `gdb-multiarch` | Ubuntu | `PL-hello`, `PL-Firmware-Size`, see [Virtual Board (QEMU)](tools/virtual-board.md) |
| **The server itself** | `gcc` and `make` | Ubuntu | `PL-C-Check`, `PL-C-Profile` |
| **FPGA**, simulation only | Icarus Verilog | Ubuntu | `PL-FPGA-Check`, `run_rtl_simulation` |

!!! note "Boards with Linux"
    A board with Linux needs its own toolchain, usually the SDK of its manufacturer or of Yocto. The server has none, because it depends on your board. Add it as below.

## Install

<br/>

| Toolchain | Command |
|---|---|
| Those of Ubuntu | `lnxdev-cli config --check --install`, or the task `Setup-2: Install Missing Tools`, see [Install Tools](mcp-server.md#install-tools) |
| ESP-IDF | `lnxdev-cli install esp-idf`; no `sudo`, everything is in `mcp/tools` |

## Add Your Own

<br/>

1. Unpack it into a folder of its own below `~/workspace/mcp/tools/`, with the version in the name, such as `gcc-arm-14.2/`.
2. Tell the pipelines where its programs are. This is needed only once, for all pipelines:

    ```toml
    # mcp/pipeline_runner/pipeline_runner.toml
    tools = ["{mcp}/tools", "{programs}", "{mcp}/tools/gcc-arm-14.2/bin"]
    ```

3. Use it in the script of a pipeline:

    ```bash
    step build make CROSS_COMPILE=arm-none-linux-gnueabihf-
    ```

| Setting | Meaning |
|---|---|
| `tools` in `pipeline_runner.toml` | For all pipelines |
| `tools` in the TOML file of one pipeline | Only for this one. Its folders are searched first, so it can use another version |
| `tools` in the [environment of a `CI_ID`](pipeline/ci.md#environment-of-a-ci_id) | Only for this `CI_ID`, searched before all others. `programs` there also checks the version |
| `{mcp}` | The folder `~/workspace/mcp` |

!!! tip "A new toolchain builds again"
    With `--continuous`, the build is skipped while nothing has changed. The programs in `tools` count as well: after an update of the toolchain, the next run builds and flashes again.

!!! warning "Not into the repository"
    Toolchains are large and have their own licenses. They stay on the server, in `mcp/tools`.

!!! success "Next"
    Choose where the firmware runs: [Target Boards](target-board.md), [Virtual Board (QEMU)](tools/virtual-board.md), or [ESP32 (ESP-IDF)](tools/esp32.md).
