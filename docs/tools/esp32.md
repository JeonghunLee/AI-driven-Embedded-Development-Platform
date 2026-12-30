# ESP32 (ESP-IDF)

<br/>

!!! abstract "ESP32 (ESP-IDF)"
    Build our own firmware with ESP-IDF, run it on a **virtual ESP32** (`BD-Sim_ESP32`) and on the **real board** (`BD-ESP32`), and test the board through **USB-JTAG** and **USB-UART**. The same source also runs on an [ESP32-S3 without a debug probe](#an-esp32-s3-without-a-debug-probe) (`BD-ESP32_S3`).
    [Boards](../target-boards.md) · [Pipeline Runner](pipeline-runner.md) · [Virtual Board](virtual-board.md)

!!! success "ESP32 pipelines: both passed on the virtual and real board"
    Both pipelines passed on 2026-12-26, on the virtual and on the real ESP32, and `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` on 2026-12-28. The [status](#status) shows each part.

```mermaid
flowchart LR
    SRC["ESP-IDF project"] -->|idf.py build| BIN["Firmware"]
    BIN --> SIM["BD-Sim_ESP32 <br/> QEMU"]
    BIN -->|flash through USB-JTAG| REAL["BD-ESP32 <br/> real ESP32"]
    BIN -->|flash through USB-UART| S3["BD-ESP32_S3 <br/> real ESP32-S3"]
    SIM --> REP["Report"]
    S3 -->|UART tests| REP
    REAL -->|JTAG tests| REP

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class SRC entry
    class BIN,REP result
    class SIM,REAL,S3 focus
```

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **ESP-IDF** | The official development kit for the ESP32: compiler, libraries, and `idf.py` |
    | **USB-JTAG** | JTAG through USB, here channel A of the FT2232H: four wires that control the processor from outside, stop it, read it, and write its flash |
    | **USB-UART** | The serial connection through USB, here channel B of the FT2232H: the firmware prints its log, and a test can send text to it |
    | **OpenOCD** | The program on the server that speaks JTAG through the FTDI adapter |
    | **QEMU** | A program that imitates the ESP32, so that firmware runs without a board |
    | **Flash** | The memory that keeps the firmware without power |

??? question "ESP32 importance: why it matters"
    | Reason | |
    |---|---|
    | **Our own firmware** | We know what it must do, so a test can tell right from wrong |
    | **The virtual board first** | A mistake in the firmware is found without touching the board, and needs no approval |
    | **JTAG** | It works even when the firmware hangs and prints nothing |

## Status

<br/>

| Part | Virtual: `BD-Sim_ESP32` | Real: `BD-ESP32` | Real: `BD-ESP32_S3` |
|---|---|---|---|
| Build with ESP-IDF | **Passed** | **Passed** | **Passed** |
| Flash | **Passed** | **Passed**, through USB-JTAG | **Passed**, through USB-UART |
| USB-UART: start, text, and echo | **Passed** | **Passed** | **Passed** |
| Breakpoint with GDB | **Passed** | **Passed** | **Passed**, through its own USB port |
| `CT-JTAG-001` to `CT-JTAG-004` | Only as `mock` | **Passed** | `002` to `004` **passed**, through its own USB port. `001` needs an FTDI adapter |
| [USB-UART tests](../test-framework/test-interfaces.md#usb-uart-of-the-target-board) `CT-UART-002` and `003` | [With the firmware in QEMU](../pipeline/ci-cd-ct.md#find-a-mistake-of-the-firmware-without-a-board) | **Passed** | **Passed** |
| `CT-UART-004` | Only as `mock` | **Passed** | Needs JTAG |
| [Tests inside the firmware](#tests-inside-the-firmware) `CT-ESP32-001` to `008` | Only as `mock` | **Passed** | **Passed** |
| [Profilers](../test-framework/profilers.md#on-a-real-board) | `profile_firmware` | **Passed**: 21% to 24% measured, 25% expected | Needs JTAG |

## Run It

<br/>

??? tip "VS Code Run and Debug: Board: BD-ESP32"
    | | |
    |---|---|
    | **Start** | VS Code Remote: ++ctrl+shift+d++, select **`Board: BD-ESP32`**, then ++f5++ |
    | **What it does** | Builds the ELF file, restarts the real ESP32, and debugs the firmware in its flash. **It does not flash**: bring the same build onto the board first, with `CD-ESP32-001` |
    | **It asks for** | Nothing. Set at most two breakpoints |
    | **Then you see** | It stops at your breakpoint, such as in `tick` |
    | **Hardware** | ESP32 with JTAG |
    | Stop | ++shift+f5++. The board is then free for others again |

    The keys, the views, and what to do after an error: [VS Code Debugging](../vs-code-debugging.md#debug-a-board).

??? tip "VS Code Run and Debug: Board: BD-ESP32_S3"
    | | |
    |---|---|
    | **Start** | VS Code Remote: ++ctrl+shift+d++, select **`Board: BD-ESP32_S3`**, then ++f5++ |
    | **What it does** | The same for the real ESP32-S3, first with `CD-ESP32S3-001`. **Not tried yet** |
    | **It asks for** | Nothing. Set a breakpoint in `main.c` before |
    | **Then you see** | It stops at your breakpoint |
    | **Hardware** | ESP32-S3 with its own JTAG in the USB connector |
    | Stop | ++shift+f5++. The board is then free for others again |

    The keys, the views, and what to do after an error: [VS Code Debugging](../vs-code-debugging.md#debug-a-board).

1. Install the tools once on the server. With [Docker](../toolchains.md#build-in-docker): 0.3 GB in 20 seconds. Without it: ESP-IDF as well, 6 GB in 4 minutes. No `sudo`.

    ```bash
    lnxdev-cli install esp-idf
    ```

2. Register the boards in `~/workspace/mcp/configs/target_boards.toml`. The examples are in [`target_boards.toml`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/mcp/configs/target_boards.toml).

    ```toml
    [target.BD-Sim_ESP32]
    description = "QEMU ESP32"
    target = "qemu-esp32"
    ```

3. Run the pipelines.

    | Goal | MCP tool of the AI agent |
    |---|---|
    | **Test without hardware** | `run_pipeline("PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001")` |
    | The same with IDs: `CI_ID`, `CD_ID`, `CT_ID` | `run_pipeline("PL-Sim_ESP32-CI-CD-CT-UART-Full-001")` |
    | Test the real board, after the approval of the user | `run_pipeline("PL-ESP32-CI-CD-CT-MULTI-Debug-001")` |
    | Only the JTAG tests, without a new firmware | `run_test("CT-JTAG-*", fixture_mode="hil", board="BD-ESP32")` |

The first build takes about a minute.

## An ESP32-S3 without a Debug Probe

<br/>

`BD-ESP32_S3` needs no JTAG adapter. Its firmware goes through the same USB cable as its log: **esptool** of Espressif talks to a small program that is always in the chip.

An AI agent runs CI, CD, and CT with `run_pipeline("PL-ESP32_S3-CI-CD-CT-MULTI-Full-001")`, after your approval.

| | `BD-ESP32` | `BD-ESP32_S3` |
|---|---|---|
| Setting in `target_boards.toml` | `openocd = "BD-ESP32.cfg"` | `esptool = "esp32s3"` and `serial` |
| Flash and reset | USB-JTAG | USB-UART |
| Checked after writing | OpenOCD compares the flash | The chip gives the checksum of each file |
| Registers, GDB, profiler | **Yes** | Only through its JTAG port, with `openocd` |
| Firmware | `CI-ESP32-001` | The same source, built as `CI-ESP32S3-001` |

!!! warning "From the sniffer to JTAG: UART first"
    The sniffer uses the port USB itself (`303a:4001`), so there is no JTAG yet. Flash the test firmware through UART once. The port then has another number, `303a:1001`. In WSL, share this one once as administrator: `usbipd bind --busid <id>`.

!!! success "ESP32-S3 pipeline: passed on the real board"
    `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` passed on 2026-12-28 and 2026-12-30 on `Server-JH`, through UART: CI, CD, and ten `CT_ID`s, among them a crash and a hang on purpose. See [Pipeline Results](../tests/pipeline-results.md).

    **Through its own JTAG** on 2026-12-30: `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001`, `CT-JTAG-002` to `CT-JTAG-004`, and `CT-UART-004`. The profiler of [`CT-JTAG-PROFILE-001`](../test-framework/profilers.md#profile_firmware) too: `busy` with 24.7%. `CT-JTAG-001` needs an FTDI chip.

!!! warning "WSL JTAG: a chip restart cuts the connection"
    The debug probe is inside the chip, so it leaves the USB when the chip starts again, for example after `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001`. A Linux server finds it again by itself. In WSL, attach it again: `usbipd attach --wsl --busid <id>`.

!!! info "Firmware log: the first line is captured"
    esptool needs the serial port for itself. The server closes it, writes, opens it again, and only then lets the chip start. So the first line of the firmware is in the log.

!!! danger "Firmware: flashing replaces the previous firmware"
    Here this is the [Wi-Fi sniffer](../test-framework/test-equipment.md#wi-fi-sniffer). Write it again before you use `CT-SNIFFER-*`: build it from its source, or keep a copy of the whole flash first and write it back. `P` is the left USB port of the board, and the example is for 8 MB:

    ```bash
    cd ~/backup
    lnxdev-cli use BD-ESP32_S3 ~/workspace/target_tools/esp-idf-tools/bin/esptool --port "$P" --baud 230400 read-flash 0 0x800000 sniffer.bin   # before
    lnxdev-cli use BD-ESP32_S3 ~/workspace/target_tools/esp-idf-tools/bin/esptool --port "$P" write-flash 0 sniffer.bin                         # afterwards
    ```

    If reading stops with `Corrupt data`, the serial line has lost bytes: read again, slower or in several parts. Never write the board before the copy is complete.

**The settings choose the way**, in `[target.BD-ESP32_S3]`:

| The board is | `equipments` | Flash | `channels` |
|---|---|---|---|
| **A Wi-Fi sniffer** | With `test_equipments.wifi_sniffer.toml` | `esptool`, by itself | Both. The sniffer file takes the JTAG away |
| **A target board, through UART** | Without it | `esptool = "esp32s3"` instead of `openocd` | `["IF-TA-UART-ESP32_S3"]` |
| **A target board, through its own JTAG** | Without it | `openocd = "BD-ESP32_S3.cfg"` | Both |

## Names and Tools

<br/>

What the board and its files are called, and what they need:

### Names

<br/>

Everything that belongs to a board has the same name after its [two letters](../id-structure.md#all-ids).

| | Virtual | Real |
|---|---|---|
| Board in `target_boards.toml` | `BD-Sim_ESP32` | `BD-ESP32` |
| Pipeline | `run_pipeline("PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001")` | `run_pipeline("PL-ESP32-CI-CD-CT-MULTI-Debug-001")` |
| OpenOCD | - | `mcp/configs/BD-ESP32.cfg` |
| Approval | Not needed | Needed before every job that flashes or resets |

### Tools

<br/>

!!! info "Blog, in Korean: ESP32 and ESP-IDF"
    | Post | Topic |
    |---|---|
    | [ESP32 관련구성 및 VSCode](https://ahyuo79.blogspot.com/2021/03/esp32-vscode.html) | ESP32 boards and ESP-IDF |
    | [Cmake 와 Kconfig](https://ahyuo79.blogspot.com/2022/10/cmake-kconfig.html) | CMake and Kconfig, as ESP-IDF uses them |
    | [ESP32 와 FreeRTOS](https://ahyuo79.blogspot.com/2021/10/esp32-freertos.html) | FreeRTOS on an ESP32 |

    All posts: [MCU-ESP32](https://ahyuo79.blogspot.com/search/label/MCU-ESP32) · [MCU-ESP32S3](https://ahyuo79.blogspot.com/search/label/MCU-ESP32S3) · [MCU-ESP32-Env](https://ahyuo79.blogspot.com/search/label/MCU-ESP32-Env)

They are in `~/workspace/target_tools/esp-idf-tools/bin/`, so nothing is installed into the system. **With [Docker](../toolchains.md#build-in-docker), ESP-IDF is only in the image**, and the other four are here.

| Tool | Used for | Why this one |
|---|---|---|
| ESP-IDF v6.1.1, in the image `esp32-build` | `idf.py build` | Has the compiler for the ESP32 |
| `qemu-system-xtensa` of Espressif | `BD-Sim_ESP32` | The QEMU of Ubuntu has no ESP32 |
| `esptool` of Espressif | Flash `BD-ESP32_S3` through its UART | Part of ESP-IDF, and needs no debug probe |
| `openocd-esp32` of Espressif | Flash and debug `BD-ESP32` | The OpenOCD 0.12 of Ubuntu can stop an ESP32, but cannot write its flash |
| `xtensa-esp32-elf-gdb` | Breakpoints and variables, also [in VS Code](../vs-code-debugging.md) | Part of ESP-IDF |

## Pipelines

<br/>

| Stage | `PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001` | `PL-ESP32-CI-CD-CT-MULTI-Debug-001` |
|---|---|---|
| CI | Build | Build |
| CD | Make the flash image, start QEMU | Write the flash through JTAG and check it |
| CT | The firmware starts and prints its text on the UART | The same text on the UART, then the JTAG tests |

??? example "Screen: all steps on the real board"
    What `lnxdev-cli run PL-ESP32-CI-CD-CT-MULTI-Debug-001` prints. The colors were added for this page.

    ![Nine steps from build to after-debug, all passed, with their seconds and the total time](../imgs/esp32_pipeline.png)

    | Step | What it proves |
    |---|---|
    | **`build.build`** | The source can be built |
    | **`deploy.flash`** | The firmware is in the flash, and was compared after writing |
    | `test.boot`, `test.tick` | The firmware starts, and keeps running |
    | `test.echo` | The board also receives: it sends back the character `#` |
    | `test.breakpoint` | GDB can stop the firmware in the function `tick` |
    | `test.jtag` | The four JTAG tests below |
    | `test.hot-spots` | The [Profilers](../test-framework/profilers.md#on-a-real-board) can measure the firmware |
    | **`test.after-debug`** | The board still works after all of this |
    | **`total`**, **Total time** | All steps of one run, and the whole job with its start and end |

    `0` seconds means that the text was already there. The first step that fails is where you look for the cause.

### Quick Check

`PL-ESP32-CT-MULTI-Check-001` is only CT: it tests the board without building and **without writing the flash**. One run takes about 10 seconds, so it can repeat often.

| Goal | How |
|---|---|
| Once | The AI agent: `run_pipeline("PL-ESP32-CT-MULTI-Check-001")` |
| **Find a rare failure** | The AI agent: `delegate_work("PL-ESP32-CT-MULTI-Check-001", repeat=20)`, or a [GitHub issue](github-issue-driven-workflow.md) with `runs:100` |

!!! note "Test firmware: run the pipeline once before the first check"
    The board needs our test firmware. Run the pipeline `PL-ESP32-CI-CD-CT-MULTI-Debug-001` once.

| Step | Pause before | What it proves |
|---|---|---|
| **`test.alive`** | - | The firmware runs |
| `test.echo` | 1 s | USB-UART works in both directions |
| `test.memory` | 1 s | The firmware answers a command with its free memory |
| `test.jtag` | 2 s | USB-JTAG reads the chip number, stops and continues the processor, and writes the RAM: `CT-JTAG-001`, `002`, and `004` |
| **`test.after-jtag`** | 2 s | The firmware goes on afterwards |

## Tests

<br/>

Through JTAG from outside, and inside the firmware:

### JTAG Tests

<br/>

Only the first test leaves the board alone. The others stop or restart the processor, so use them only on a board that is free for tests.

| CT_ID | Checks | Changes the board |
|---|---|---|
| **`CT-JTAG-001`** | The chip number is always the same | No |
| `CT-JTAG-002` | Stop and continue the processor | Stops it for a moment |
| `CT-JTAG-003` | After a reset, the firmware starts at its beginning | Restarts it |
| `CT-JTAG-004` | A value written to the RAM is read back | Writes the RAM |

Two more checks are steps of the pipeline `PL-ESP32-CI-CD-CT-MULTI-Debug-001`, because they need the firmware that was just built: a **breakpoint** in `tick()`, and the **content of the flash**, which is compared after writing.

!!! bug "JTAG test: found one old byte after OpenOCD"
    `CT-JTAG-001` failed each time directly after OpenOCD had used the adapter: one old byte was left in the FT2232H. The test now discards it first.

!!! info "Blog, in Korean: JTAG with an ESP32"
    | Post | Topic |
    |---|---|
    | [ESP32 OpenOCD 와 GDB 사용](https://ahyuo79.blogspot.com/2021/04/esp32-openocd.html) | OpenOCD and GDB |
    | [ESP32 OpenOCD 설정 과 VS Code 설정](https://ahyuo79.blogspot.com/2021/08/esp32-openocd-gdb-on-window.html) | OpenOCD on Windows, and VS Code |
    | [ESP32 OpenOCD 및 Python 관리](https://ahyuo79.blogspot.com/2021/05/esp32-openocd-python.html) | OpenOCD, `gdbgui`, and versions of Python |

    All posts: [OpenOCD](https://ahyuo79.blogspot.com/search/label/OpenOCD) · [MCU-ESP32-Env](https://ahyuo79.blogspot.com/search/label/MCU-ESP32-Env)

### Tests Inside the Firmware

<br/>

Some things only the chip itself can test. So the test starts them with a text on the UART, such as `!test wifi`, and reads the result. They need no wires except those of USB-JTAG and USB-UART.

!!! info "Pin test: how to test a pin without a wire"
    Inside the ESP32, a pin can be an output of one part and an input of another part at the same time. So the signal leaves the first part, goes through the pin, and comes back into the second part.

    | Test | Pins of the ESP32 | Sends | Receives |
    |---|---|---|---|
    | `CT-ESP32-007` | `GPIO 4` | The PWM generator (LEDC) | The pulse counter (PCNT), and the level of the pin |
    | `CT-ESP32-008` | `GPIO 18` clock, `19` MISO, `21` chip select, `23` MOSI | Controller `SPI2` as master | Controller `SPI3` as the chip that answers |

    On an ESP32-S3, the pins of `CT-ESP32-008` are `GPIO 12` clock, `13` MISO, `10` chip select, and `11` MOSI.

    **Leave these pins open.** They are outputs during the tests, and `GPIO 4` stays one until the next restart.

    What they do not show: both sides have the same clock, so a wrong crystal is not seen. For that, an instrument has to measure the pin, see [Wires for the Next Tests](#wires-for-the-next-tests). I2C cannot be tested in this way: both sides drive the same line, and a pin takes only one output.

An AI agent runs them with `run_test("CT-ESP32-*", fixture_mode="hil", board="BD-ESP32")`, after your approval.

| CT_ID | Checks | Result on 2026-12-26, if no other date is named |
|---|---|---|
| `CT-ESP32-001` | Free memory, and that nothing is lost in 10 requests | 266 kB free, 0 lost |
| **`CT-ESP32-002`** | The radio receives Wi-Fi networks | 5 to 7 networks |
| **`CT-ESP32-003`** | After a crash, the report names the function | `crash_here`, called by `run_test` |
| `CT-ESP32-004` | When the firmware hangs, the watchdog restarts the board and the report names the function | `hang_here`, called by `run_test` |
| `CT-ESP32-005` | FreeRTOS measures the time of each task: `work` needs a quarter of one processor | `work` 25.0%, `IDLE0` 99.9%, `IDLE1` 74.5% |
| `CT-ESP32-006` | A command that arrives letter by letter, as from a very busy computer, still runs | 0 of 10 runs failed, with 5, 30, and 100 ms between two letters |
| **`CT-ESP32-007`** | A pin switches 1000 times a second, and the chip measures the same pin | 0 of 10 runs failed on 2026-12-28: 1000 Hz, and high for 25% of the time, within the limits of 5 Hz and 1% |
| **`CT-ESP32-008`** | One SPI controller sends to another one through the pins, in both directions, at 0.1, 1, and 4 MHz | 0 of 10 runs failed on 2026-12-28: 60 transfers each, none with wrong data |
| [`CT-SNIFFER-*`](../test-framework/test-equipment.md#wi-fi-sniffer) | `!test radio`: the board sends 200 frames, and a second device listens | All 200 were sent |

#### Wires for the Next Tests

Connect them while the board has **no power**, and always connect the ground first. In these two tests the Analog Discovery 2 only listens.

!!! danger "Digilent outputs: check `allow_outputs` first"
    It must be `false` for the Digilent, or not be there, in `~/workspace/mcp/configs/test_equipments.digilent.toml`. With `true`, tests such as `CT-DIGILENT-004` drive `DIO 0`, and two outputs would work against each other.

| From the ESP32 | To the Analog Discovery 2 | For |
|---|---|---|
| `GND` | `GND` | Always |
| `GPIO 4` | `DIO 0` | The 1 kHz signal, measured from outside |
| `TX0` (`GPIO 1`) | `DIO 1` | The bits of the UART, `CT-UART-005` |

Between pins of the ESP32 itself, for I2C: `GPIO 25` to `GPIO 26` (data), and `GPIO 27` to `GPIO 32` (clock). The firmware for it is not written yet.

!!! bug "Found by `CT-ESP32-008`"
    The first version of the SPI test had wrong data at two of three speeds. Both causes are worth knowing when an ESP32 is the chip that answers:

    | Speed | What was wrong | Cause | Solution |
    |---|---|---|---|
    | 4 MHz | Only the first bit of the answer | The clock began together with chip select, too early for the chip | `cs_ena_pretrans = 1`: chip select one clock earlier |
    | 0.1 MHz | The last bytes that the chip received | It reports the end with the last clock, before these bytes are in the memory | A receive buffer that is 4 bytes longer than the transfer, so that chip select ends it |

!!! info "Wi-Fi scan: listens without joining a network"
    The board only listens. It joins no network, and the result has only the number of networks and the strength of the strongest one, not the names.

!!! warning "ESP32 watchdogs: OpenOCD switches them off"
    After a debug session, a hanging ESP32 stays silent for ever. A reset by OpenOCD does not help, so these tests restart the board with the reset line of its adapter first.

!!! danger "Board firmware: the first flash deletes it"
    Without a copy of the whole flash, it cannot be restored afterwards. So flash a board only when its firmware is not needed any more.

!!! note "USB-JTAG and USB-UART: both at the same time"
    The FT2232H has two channels: **USB-JTAG** on channel A and the **USB-UART** on channel B. So a test can stop the processor and read the log in the same run.

!!! success "Next"
    Repeat a test and compare speeds in [Speed of the Repetition](../pytest-framework.md#speed-of-the-repetition).

!!! info "Blog, in Korean: Memory, crash, and Wi-Fi of an ESP32"
    | Post | Topic |
    |---|---|
    | [ESP32 의 Memory 구성-1 (Address Map)](https://ahyuo79.blogspot.com/2021/12/esp32-memory.html) | Memory 1: address map |
    | [ESP32 의 Memory 구성-2 (Internal Memory)](https://ahyuo79.blogspot.com/2022/01/esp32-memory-2-internal-memory.html) | Memory 2: internal memory |
    | [ESP32 의 Memory 구성-3 (External Memory-1)](https://ahyuo79.blogspot.com/2022/02/esp32-memory-3-external-memory-1.html) | Memory 3: external memory |
    | [ESP32 의 Memory 구성-4 (External Memory-2)](https://ahyuo79.blogspot.com/2022/02/esp32-memory-4-external-memory-2.html) | Memory 4: external memory, continued |
    | [ESP32 의 Memory 구성-5 (Software 분석 )](https://ahyuo79.blogspot.com/2022/04/esp32-memory-5-software.html) | Memory 5: the software side |
    | [ESP32 Backtrace 와 addr2line](https://ahyuo79.blogspot.com/2021/05/esp32-backtrace-addr2line.html) | Backtrace after a crash |
    | [ESP32 WIFI 관련자료 정리](https://ahyuo79.blogspot.com/2022/02/esp32-wifi.html) | Wi-Fi of an ESP32, and its problems |

    All posts: [MCU-ESP32-MEM](https://ahyuo79.blogspot.com/search/label/MCU-ESP32-MEM) · [MCU-ESP32-WIFI](https://ahyuo79.blogspot.com/search/label/MCU-ESP32-WIFI)
