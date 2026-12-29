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

3. Add a virtual board to `~/workspace/mcp/configs/devices.toml`.

    ```toml
    [devices.BD-Sim-1]
    description = "QEMU Cortex-M3 board"
    target = "qemu-mps2-an385"
    ```

## Run Firmware

<br/>

Ask the agent, for example:

!!! example "Prompt"
    Lock BD-Sim-1, flash /home/me/workspace/target_projects/hello/hello.elf, and show the UART log until "tick" appears.

| Behavior | Detail |
|---|---|
| Firmware file | An absolute path to a 32-bit ARM ELF file on the Linux development server |
| UART log | Keeps the last 2 MiB, of which `read_uart_log` returns the last 32 KiB, and starts again at every flash or reset |
| UART input | `hello.elf` echoes what `write_uart` sends |
| End of the lock | Stops the board; its firmware and log are gone |

!!! note "Limits of emulation"
    QEMU does not reproduce exact timing, power behavior, or board-specific peripherals.

## Virtual Board With Linux

<br/>

`BD-Sim-Linux` is an ARM64 board that runs a small Linux in QEMU. It answers on its **UART console**, so the [Linux Analysis](../linux-analysis.md) can be tried without a real board.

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

2. Add the board to `devices.toml`.

    ```toml
    [devices.BD-Sim-Linux]
    description = "QEMU ARM64 board with Linux"
    target = "qemu-arm64-linux"
    ```

3. Run its pipeline: start, memory, kernel messages, network, and `iperf3`.

    The AI agent does it with `run_pipeline("PL-Sim-Linux")`.

| | `BD-Sim-Linux` |
|---|---|
| **Works** | `flash_firmware`, `reset_target`, `read_uart_log`, `get_kernel_log`, `step --uart` |
| **Not tried** | `run_gdb`: QEMU offers it, but nobody has debugged this Linux yet |
| **Does not work** | Registers, crash dump, profile, and SSH |
| **Needs** | `qemu-system-aarch64`, which is in the package `qemu-system-arm` |
| **Tried** | On 2026-12-27: all seven steps passed, one run. CI does not start this board, because the Linux is not downloaded there |

!!! warning "Not a measurement of a real board"
    QEMU calculates every ARM instruction on this computer. So the speed of the network and of programs says nothing about your board.

!!! success "Next"
    Debug with [Serial and GDB](../development/serial-gdb-crash.md), or find out why firmware fails with [Crash Analysis](../development/serial-gdb-crash.md#crash-analysis).
