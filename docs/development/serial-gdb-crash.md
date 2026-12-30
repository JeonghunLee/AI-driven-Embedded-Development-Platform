# Serial, GDB, and Crash Analysis

<br/>

!!! abstract "Serial, GDB, and Crash Analysis"
    Talk to a board over its **serial port**, stop it with **OpenOCD** and **GDB**, and find out **why its firmware crashed**.
    The same tools work on real boards and on the [Virtual Board](../tools/virtual-board.md).

## Overview

<br/>

```mermaid
flowchart LR
    AGENT["AI Agent"] -->|write_uart <br/> read_uart_log| UART["Serial port"]
    AGENT -->|flash_firmware, reset_target <br/> read_register, run_gdb| GDB["OpenOCD <br/> with a debug probe"]
    UART -->|pyserial| BOARD["Board"]
    GDB -->|JTAG / SWD| BOARD
    AGENT -->|"get_crash_dump <br/> after a fault"| GDB
    AGENT -->|flash_firmware <br/> reset_target| ESP["esptool <br/> ESP32 without a debug probe"]
    ESP -->|the same serial port| BOARD

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class AGENT entry
    class UART,GDB,ESP result
    class BOARD focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Serial port** | Text of the firmware. The processor goes on |
    | **OpenOCD** | Looks into the processor, and can stop it. It needs a debug probe |
    | **esptool** | Writes the flash of an ESP32 and restarts it. No registers and no GDB |

**Start with what does not stop the board**, and go on only if it does not answer the question:

| | You want to know | Use | Does the board stop? |
|---|---|---|---|
| **1** | What the firmware prints | [Serial Port](#serial-port) | No |
| **2** | One register or address | `read_register`, see [OpenOCD](#openocd) | For a moment |
| **3** | Why it has crashed | `get_crash_dump`, see [Crash Analysis](#crash-analysis) | It stands already |
| **4** | What happens at one line of the source | `run_gdb`, see [GDB](#gdb) | **Yes** |

## Real Board Setup

<br/>

!!! note "Virtual boards: they need no settings"
    Their UART and GDB connections are built in.

1. Install GDB and allow your account to open serial ports. Log in again afterwards.

    ```bash
    sudo apt install gdb-multiarch openocd
    sudo usermod -aG dialout "$USER"
    ```

2. Add the connections to `~/workspace/mcp/configs/target_boards.toml`. All of them are optional.

    ```toml
    [target.BD-A]
    description = "Example target board"
    serial = "/dev/ttyUSB0"
    baudrate = 115200
    openocd = "BD-A.cfg"
    ```

3. For `openocd`, write the configuration of your probe and processor, see [OpenOCD](#openocd).

    An ESP32 without a debug probe needs `esptool` with the name of its chip instead, such as `esptool = "esp32s3"`: flash and reset then go through `serial`. See [An ESP32-S3 without a Debug Probe](../tools/esp32.md#an-esp32-s3-without-a-debug-probe).

### Which Adapter Is It

`get_usb_adapters` lists the FTDI chips and other USB adapters of the server. It only reads what Linux already knows, so it **opens nothing** and does not disturb a running test.

| What it shows | Tells apart | Not enough when |
|---|---|---|
| **`id`**, for example `0403:6014` | Chips: FT232R, FT2232, FT4232H, FT232H | Two devices have the same chip: an Analog Discovery 2 and an FT232H adapter are both `0403:6014` |
| **`maker`**, `product` | A Digilent device from an FTDI adapter | Two adapters are of the same model |
| **`serial_number`** | Two adapters of the same model | It is missing or used twice, as with some cheap adapters; then `unique` is `false` |
| `ports` | The channels of one chip, in their order | - |

Copy the entry of `ports` to `serial` in `target_boards.toml`. If an adapter is not `unique`, a name in `/dev/serial/by-path/` stays the same as long as it is in the same USB socket.

!!! warning "Digilent devices: they also have an FTDI chip"
    Never use a device of the kind `digilent` as an FTDI adapter. It belongs to the [Equipment MCP](../tools/sub-mcp.md#equipment-mcp).

## Serial Port

<br/>

| Step | Behavior |
|---|---|
| `lock_device` | Opens the port and starts to log; fails if another program uses the port |
| `write_uart` | Sends the text as is, so end a command with `\n` or `\r` |
| `read_uart_log` | Returns the last 32 KiB; `wait_for` waits for a text such as a prompt |
| `unlock_device` | Closes the port and drops the log |

!!! example "UART prompt: send a version request"
    Lock BD-A, send "version" over UART, and show the reply.

### Watch It Yourself

!!! note "UART output: where it is saved"
    `read_uart_log` keeps it only in memory, until `unlock_device`. A pipeline saves it in `result/<BOARD_ID>/<RUN_ID>/`, so do not run one on a board whose output must not be kept. Opening the port can reset boards such as the ESP32.

!!! info "Blog, in Korean: Serial port over USB"
    | Post | Topic |
    |---|---|
    | [Ubuntu에서 USB-Serial을 설정](https://ahyuo79.blogspot.com/2017/08/ubuntu-usb-serial.html) | USB serial adapters in Ubuntu, in a virtual machine |
    | [USB Driver의 기본구조 및 Linux 관련 Driver](https://ahyuo79.blogspot.com/2014/11/usb-driver.html) | USB drivers of Linux, such as CDC-ACM |

    All posts: [IF-USB-CDC](https://ahyuo79.blogspot.com/search/label/IF-USB-CDC) · [IF-USB-ACM](https://ahyuo79.blogspot.com/search/label/IF-USB-ACM)

To see the output live in your own terminal, without an agent and without saving it, reserve the board and start the terminal of pyserial. Leave it with `Ctrl+]`.

```bash
lnxdev-cli use BD-A ~/.local/share/lnxdev-mcp/bin/python -m serial.tools.miniterm --rts 0 --dtr 0 /dev/ttyUSB0 115200
```

## OpenOCD

<br/>

OpenOCD connects a debug probe, such as an ESP-Prog or a J-Link, with the JTAG or SWD pins of the board. The server **starts it for each job** and ends it afterwards, so you do not start anything yourself.

1. Save the configuration as `~/workspace/mcp/configs/BD-A.cfg`, with the name of the board. OpenOCD has files for most probes and processors; this is the important part of `BD-ESP32.cfg`, for an ESP32 at an ESP-Prog. The whole file is already there:

    ```tcl
    adapter driver ftdi              # the debug probe
    ftdi vid_pid 0x0403 0x6010
    transport select jtag
    source [find target/esp32.cfg]   # the processor
    ```

2. Name it in `target_boards.toml` with `openocd = "BD-A.cfg"`. If the probe is in a `test_equipments.<name>.toml`, add `equipments = ["ft2232"]`, so that both are locked together.

3. Lock the board, then try `read_register` with `pc`.

| Tool | What OpenOCD does |
|---|---|
| **`flash_firmware`**, `step flash` | Writes the ELF file, reads it back to check it, and starts it |
| `reset_target` | Resets the board and starts a new UART log |
| `read_register` | Pauses the processor for a moment, reads one register or address, and goes on |
| `get_crash_dump` | Explains a fault, only for a Cortex-M. A pipeline does this by itself after a failed test |
| `run_gdb` | GDB starts OpenOCD by itself; the firmware goes on when GDB leaves |

`BD-ESP32.cfg` for an ESP32 at an ESP-Prog is already there.

!!! warning "OpenOCD USB ID: name the probe's USB ID"
    Some files of OpenOCD open several USB IDs. `interface/ftdi/esp_ftdi.cfg` also takes `0403:6014`, so without the ESP-Prog it would send JTAG signals to an **Analog Discovery 2**. So write the adapter into your own file with only `ftdi vid_pid 0x0403 0x6010`, as in `BD-ESP32.cfg`.

!!! tip "JTAG scan chain: why it fails"
    Check the power of the board first. The ESP-Prog opens without it, but every bit that it reads is 0.

!!! warning "ESP32 flash: Ubuntu OpenOCD has no flash driver"
    OpenOCD 0.12 of Ubuntu can debug an ESP32, but it has no driver for its flash. The server uses the OpenOCD of Espressif for it, which `lnxdev-cli install esp-idf` installs, see [ESP32 with ESP-IDF](../tools/esp32.md#tools).

!!! info "OpenOCD ports: no port is open"
    OpenOCD normally opens network ports that every account of the server can use. Here it opens none: commands go through a pipe.

!!! note "OpenOCD: what was tested"
    With a **real ESP32** at an FT2232H: flash, reset, stop, read registers, a breakpoint with GDB, and `profile_firmware`; UART at 115200 also works. A board without power is reported as an error of the JTAG scan chain. Crash dumps and the flash of a **Cortex-M** were only tried with a program that plays OpenOCD, or a virtual board in its place.

!!! tip "GDB server: use a server of your own"
    With `gdb = "localhost:3333"` instead of `openocd`, `run_gdb` uses a server that you have started. Flash and reset then need a command in a pipeline.

## GDB

<br/>

`run_gdb` attaches, runs a list of commands, removes its breakpoints, and lets the firmware continue.

!!! tip "VS Code Remote: debug it yourself"
    In VS Code Remote (Linux server), ++f5++ stops a board at a line of its source: [VS Code Debugging](../vs-code-debugging.md).

!!! example "GDB prompt: stop `hello.elf` and show registers"
    On BD-Sim_1, stop hello.elf in the function print and show the backtrace and registers.

| Group | Allowed commands |
|---|---|
| Inspect | `backtrace`, `frame`, `up`, `down`, `info`, `list`, `disassemble`, `x`, `print`, `ptype`, `whatis` |
| Breakpoints | `break`, `tbreak`, `hbreak`, `watch`, `rwatch`, `awatch`, `delete` |
| Run | `continue`, `step`, `next`, `stepi`, `nexti`, `finish`, `until`, `advance` |

The short forms work as well, such as `bt`, `f`, `l`, `p`, `b`, `c`, `s`, and `n`.

| Limit | Value |
|---|---|
| `firmware` | Absolute path of the ELF file that is running, for its symbols |
| `commands` | 1 to 50 |
| `timeout_seconds` | Up to 60, `10` if not set. Then GDB is interrupted, and the answer says so |

Other commands are refused, because GDB can also run programs and write files on the server.

!!! danger "GDB: it can change a device"
    The board stops while GDB is attached, and `print` can write to memory.
    On real hardware, agents must ask for approval first.

!!! info "Blog, in Korean: OpenOCD and GDB"
    | Post | Topic |
    |---|---|
    | [FTDI기반의 OpenOCD 설정 (FT2232)](https://ahyuo79.blogspot.com/2020/02/openocd-ftdi-jtag.html) | OpenOCD with an FT2232 |
    | [ESP32 OpenOCD 와 GDB 사용](https://ahyuo79.blogspot.com/2021/04/esp32-openocd.html) | OpenOCD and GDB with an ESP32 |
    | [Raspberry-Pi3 관련프로젝트 및 OpenOCD 자료수집](https://ahyuo79.blogspot.com/2018/04/raspberry-pi3-test.html) | OpenOCD with a Raspberry Pi 3 |
    | [VS Code 설정 및 Debug](https://ahyuo79.blogspot.com/2020/06/vs-code-debug.html) | Debug in VS Code |

    All posts: [OpenOCD](https://ahyuo79.blogspot.com/search/label/OpenOCD) · [Debug-GDB](https://ahyuo79.blogspot.com/search/label/Debug-GDB) · [JTAG/SWD](https://ahyuo79.blogspot.com/search/label/JTAG%2FSWD)

**Every use of GDB is logged:**

| Started by | Log |
|---|---|
| A pipeline, `step --gdb` | `run-001-debug-<step>.log` in the folder of the run, also on its [result page](../tests/index.md) |
| An AI agent, `run_gdb` | `~/workspace/mcp/sub_mcp/boards/<BOARD_ID>/gdb.txt`: when, who, the commands, and the output. Only on the server |
| You, [in VS Code](../vs-code-debugging.md) | The debug console of VS Code |

## Crash Analysis

<br/>

`get_crash_dump` explains why firmware stopped: the **fault type**, its **cause**, and the **instruction** that failed. It works on the virtual board, and on a real Cortex-M board with [OpenOCD](#openocd), which was not tried with real hardware yet. For an ESP32, see [Tests Inside the Firmware](../tools/esp32.md#tests-inside-the-firmware).

```mermaid
flowchart LR
    CRASH["Firmware fault"] --> DUMP["get_crash_dump"]
    DUMP --> PC["Failing pc"]
    PC -->|addr2line| SRC["Source line"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class CRASH entry
    class PC,SRC result
    class DUMP focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **pc** | The address of the instruction that failed |
    | addr2line | Finds the line of the source for this address. It needs the ELF file of exactly this build |

### Try It

`crash.elf` reads an unmapped address after its first `tick`.

!!! example "Flash prompt: explain why the program crashes"
    Flash /home/me/workspace/target_projects/hello/crash.elf on BD-Sim_1 and explain why it crashes.

Then find the instruction in the source or symbol table, using the reported `pc`:

```bash
arm-none-eabi-addr2line -f -e ~/workspace/target_projects/hello/crash.elf 0x00000056
```

### Read the Result

!!! warning "Incomplete result: what happens on a lockup"
    - **Lockup:** if the fault handler faults too, the virtual board stops and only the registers are available.
    - **Process stack:** for code such as RTOS tasks, the cause is reported but not the `pc`.

!!! info "Blog, in Korean: Find the place of a crash"
    | Post | Topic |
    |---|---|
    | [ESP32 Backtrace 와 addr2line](https://ahyuo79.blogspot.com/2021/05/esp32-backtrace-addr2line.html) | From a backtrace of an ESP32 to the line of the source |
    | [GNU binutils 관련 정리](https://ahyuo79.blogspot.com/2014/12/readelf-s.html) | GNU binutils: `addr2line`, `readelf`, `objdump` |
    | [Linker script](https://ahyuo79.blogspot.com/2018/04/link-script.html) | Linker script: which address belongs to what |

    All posts: [Debug-Trace](https://ahyuo79.blogspot.com/search/label/Debug-Trace) · [Debug-Binutils](https://ahyuo79.blogspot.com/search/label/Debug-Binutils) · [Lang-LinkerScript](https://ahyuo79.blogspot.com/search/label/Lang-LinkerScript)

The answer has these fields:

| Field | Meaning |
|---|---|
| **`summary`** | The fault and the address of the failing instruction. Or: no fault is active, or the address is not known, because the fault frame was not found or is on the process stack |
| `fault_flags` | Causes reported by the processor, such as `PRECISERR` or `DIVBYZERO` |
| `fault_address` | The address whose access failed, if known |
| `fault_frame` | Registers at the moment of the fault |
| `registers` | Registers now, usually inside the fault handler |
| `stack` | 16 words from `sp` upwards |

!!! success "Next"
    See where the time goes with [Profilers](../test-framework/profilers.md), or read [Firmware Analysis](../analysis/firmware-analysis.md).
