# Virtual Board (QEMU)

<br/>

!!! abstract "Virtual Board (QEMU)"
    Flash, reset, and debug firmware **without hardware** on a Cortex-M3 board (`mps2-an385`) emulated by QEMU.
    When firmware fails, continue with [Crash Analysis](../development/serial-gdb-crash.md#crash-analysis). For a virtual ESP32, see [ESP32](esp32.md). For a board with Linux, see [Virtual Board With Linux](#virtual-board-with-linux).

```mermaid
flowchart LR
    SRC["hello.s"] -->|make| ELF["hello.elf"]
    ELF -->|flash_firmware| QEMU["QEMU <br/> Cortex-M3"]
    QEMU -->|read_uart_log| LOG["boot <br/> tick <br/> tick"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class SRC entry
    class ELF,LOG result
    class QEMU focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **hello.elf** | The same file that a real board would get |
    | QEMU | Imitates the processor on the server. No cable and no approval is needed |
    | tick | The firmware writes it again and again, so a test sees that it is alive |

## Virtual Hardware

<br/>

Four programs replace hardware, each for **another part** of it. All of them run on the server, without a cable and without an approval.

```mermaid
flowchart LR
    VH["VIRTUAL HARDWARE"] --> B["A whole board <br/> runs your firmware"]
    VH --> L["Logic of a chip or an FPGA <br/> runs your design"]
    B --> Q["1. QEMU <br/> works"]
    B --> R["2. Renode <br/> Planned"]
    L --> V["3. Verilator <br/> Planned"]
    L --> C["4. SystemC <br/> Planned"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef planned fill:#868e9622,stroke:#868e96,stroke-width:2px,stroke-dasharray:5 5
    class VH focus
    class B,L entry
    class Q result
    class R,V,C planned
```

!!! info "How to read the picture"
    Green works today. Dashed is **Planned**: it is not in the server yet.

| Program | What it replaces | Use it for | ID | State |
|---|---|---|---|---|
| **1. QEMU** | A processor with its memory and UART | Firmware and Linux on one board | `BD-`, `CT-` | **Works** |
| **2. Renode** | A whole board with its sensors and buses, or several boards | Firmware that talks to I2C or SPI chips, and boards that talk to each other | `BD-`, `CT-` | **Planned** |
| **3. Verilator** | The logic of an FPGA, in Verilog | Large designs: it is much faster than Icarus Verilog | `HW-RTL-`, `DV-RTL-` | **Planned** |
| **4. SystemC** | A chip that does not exist yet, as a model in C++ | Trying an architecture before its RTL is written | Not decided yet | **Planned** |

Small logic is simulated today with **Icarus Verilog** and cocotb: [RTL Verification](../hardware/rtl-verification.md).

## Setup

<br/>

1. Install QEMU, the ARM assembler, and GDB.

    ```bash
    sudo apt install qemu-system-arm binutils-arm-none-eabi gdb-multiarch make
    ```

2. Build the example firmware. The installation has copied it to `target_projects/hello`.

    ```bash
    lnxdev-cli use hello make -C ~/workspace/target_projects/hello
    ```

3. `BD-Sim_1` is already in `~/workspace/mcp/configs/target_boards.toml`. Add another virtual board in the same way.

    ```toml
    [target.BD-Sim_1]
    description = "QEMU Cortex-M3 board"
    target = "qemu-mps2-an385"
    ```

## Run Firmware

<br/>

??? tip "VS Code Run and Debug: Board: BD-Sim_1, hello"
    | | |
    |---|---|
    | **Start** | VS Code Remote: ++ctrl+shift+d++, select **`Board: BD-Sim_1, hello`**, then ++f5++ |
    | **What it does** | Builds `target_projects/hello`, and starts it on the virtual board |
    | **It asks for** | Nothing |
    | **Then you see** | It stops at the first line, in `reset`. ++f5++ goes on to your breakpoint |
    | **Hardware** | None: QEMU |
    | Stop | ++shift+f5++. The board is then free for others again |

    The keys, the views, and what to do after an error: [VS Code Debugging](../vs-code-debugging.md#debug-a-board).

??? tip "VS Code Run and Debug: Board: BD-Sim_ESP32"
    | | |
    |---|---|
    | **Start** | VS Code Remote: ++ctrl+shift+d++, select **`Board: BD-Sim_ESP32`**, then ++f5++ |
    | **What it does** | Builds the test firmware, and starts it on the virtual ESP32 |
    | **It asks for** | Nothing. Set a breakpoint in `main.c` before |
    | **Then you see** | It stops at your breakpoint, such as in `tick` |
    | **Hardware** | None: QEMU |
    | Stop | ++shift+f5++. The board is then free for others again |

    The keys, the views, and what to do after an error: [VS Code Debugging](../vs-code-debugging.md#debug-a-board).

Ask the agent, for example:

!!! example "Virtual board prompt: lock BD-Sim_1, flash firmware, and show the UART log"
    Lock BD-Sim_1, flash /home/me/workspace/target_projects/hello/hello.elf, and show the UART log until "tick" appears.

!!! note "QEMU emulation: limits of emulation"
    QEMU does not reproduce exact timing, power behavior, or board-specific peripherals.

| Behavior | Detail |
|---|---|
| Firmware file | An absolute path to a 32-bit ARM ELF file on the Linux development server |
| UART log | Keeps the last 2 MiB, of which `read_uart_log` returns the last 32 KiB, and starts again at every flash or reset |
| UART input | `hello.elf` echoes what `write_uart` sends |
| End of the lock | Stops the board; its firmware and log are gone |

## Virtual Board With Linux

<br/>

`BD-Sim_Linux` is an ARM64 board that runs a small Linux in QEMU. It answers on its **UART console**, so the [Linux Analysis](../linux-analysis.md) can be tried without a real board.

```mermaid
flowchart LR
    K["vmlinuz <br/> kernel"] -->|step flash| Q["QEMU <br/> ARM64, 2 cores"]
    R["initrd.gz <br/> small Alpine Linux"] --> Q
    Q <-->|UART console| C["Commands <br/> dmesg, /proc, /sys"]
    Q <-->|network| N["This server <br/> 10.0.2.2"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class K,R entry
    class C,N result
    class Q focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **vmlinuz** | The kernel. It takes the place of the firmware, so you can test your own kernel in the same way |
    | **initrd.gz** | All programs. They are in memory only: each start is like new |
    | **UART console** | The server types commands here, as on a real board |
    | **10.0.2.2** | The address of this server, as the board sees it |

1. Make the small Linux once, on the server: choose it in `Remote Setup-2: Install Missing Tools`, or type the command below. It downloads about 15 MB from Alpine Linux, compares the checksums, and needs no `sudo`.

    ```bash
    lnxdev-cli install linux-board
    ```

2. Add the board to `target_boards.toml`.

    ```toml
    [target.BD-Sim_Linux]
    description = "QEMU ARM64 board with Linux"
    target = "qemu-arm64-linux"
    ```

3. Run its pipeline: start, memory, kernel messages, network, and `iperf3`.

    The AI agent does it with `run_pipeline("PL-Sim_Linux-CD-CT-UART-Boot-001")`.

!!! warning "Virtual board speed: not a measurement of a real board"
    QEMU calculates every ARM instruction on this computer. So the speed of the network and of programs says nothing about your board.

| | `BD-Sim_Linux` |
|---|---|
| **Works** | `flash_firmware`, `reset_target`, `read_uart_log`, `get_kernel_log`, `step --uart` |
| **Not tried** | `run_gdb`: QEMU offers it, but nobody has debugged this Linux yet |
| **Does not work** | Registers, crash dump, profile, and SSH |
| **Needs** | `qemu-system-aarch64`, which is in the package `qemu-system-arm` |
| **Tried** | On 2026-12-27: all seven steps passed, one run. CI does not start this board, because the Linux is not downloaded there |

!!! success "Next"
    Debug, or find out why firmware fails, with [Serial, GDB, and Crash Analysis](../development/serial-gdb-crash.md).
