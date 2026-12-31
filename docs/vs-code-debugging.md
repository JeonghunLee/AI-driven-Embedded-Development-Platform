# VS Code Debugging

<br/>

!!! abstract "VS Code Debugging"
    Open `~/workspace` of the server in VS Code, press **F5**, and stop a board or a test at a line of its source.
    [Extensions](#extensions) · [The Menu](#the-menu) · [Debug a Board](#debug-a-board) · [Debug a Test](#debug-a-test) · [Your Own Project](#your-own-project)
    Before: [Linux Server Setup](linux-server-setup.md). An AI agent needs nothing of this page: it debugs with [`run_gdb`](development/serial-gdb-crash.md#gdb).

```mermaid
flowchart LR
    subgraph PC["YOUR PC (HOST)"]
        VS["VS Code <br/> F5"]
    end
    subgraph SRV["LINUX SERVER"]
        GDB["GDB"] --> CLI["LNXDEV-CLI DEBUG <br/> reserves the board"]
        CLI --> OCD["OpenOCD"]
        CLI --> QEMU["QEMU"]
    end
    VS -->|Remote-SSH| GDB
    OCD -->|JTAG / SWD| REAL["Real board <br/> BD-ESP32"]
    QEMU --> SIM["Virtual boards <br/> BD-Sim_1, BD-Sim_ESP32"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class VS entry
    class CLI focus
    class GDB,OCD,QEMU mcp
    class REAL,SIM result
    style PC fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style SRV fill:#7048e811,stroke:#7048e8,stroke-width:2px
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **VS Code** | Only the window is on your PC. The source, GDB, and the board are on the server |
    | **GDB** | The debugger: it stops the program, and shows variables and registers |
    | **`lnxdev-cli debug`** | Asks the Main MCP for the board first, then connects it with GDB. VS Code starts it, you never type it |
    | OpenOCD, QEMU | OpenOCD talks to a real board through its debug probe. QEMU is the virtual board |

??? question "VS Code debugger: why is this important?"
    A log shows what the firmware has said. With a debugger you see **where it is** and what is in each variable, without another build. And because the board is reserved, no AI agent and no GitHub issue flashes it while you look.

## Extensions

<br/>

!!! warning "VS Code Remote: server extensions run in its window"
    An extension that is installed only on your PC does not work in VS Code Remote (Linux server). There, its button says **Install in SSH: dev-server**.

VS Code needs an **extension** for each language and kind of debugging. The installation writes the list into `~/workspace/.vscode/extensions.json`, so **VS Code offers to install them** when you open the folder: select **Install**. To see them later, type `@recommended` in the **Extensions** view.

| Extension | ID | Install it | What it is for |
|---|---|---|---|
| **Remote - SSH** | `ms-vscode-remote.remote-ssh` | **On your PC (Host)** | Opens VS Code Remote (Linux server), see [Check VS Code](environment-verification.md#check-vs-code) |
| **C/C++** | `ms-vscode.cpptools` | On the server | [Debug a board](#debug-a-board) with GDB |
| **Python** | `ms-python.python` | On the server | Shows the tests in the [Testing view](vs-code-tasks.md#tests-in-the-testing-view) |
| **Python Debugger** | `ms-python.debugpy` | On the server | [Debug a test](#debug-a-test) |

### More Extensions for the Tools

<br/>

!!! warning "Few people use these: look at them before you install one"
    An extension runs with **your rights on the server**. The number is that of its installations on 2026-12-29.

    | Tool | Extension | ID | Installations |
    |---|---|---|---|
    | `tcpdump`, `tshark` | vsc-webshark | `mbehr1.vsc-webshark` | 38,000 |
    | `uftrace` | Perfetto Trace | `drain99.perfetto-trace` | 6,900 |
    | `perf` | Speedscope in VSCode | `sransara.speedscope-in-vscode` | 4,600 |
    | `lttng` | Trace Viewer for VSCode | `eclipse-cdt.vscode-trace-extension` | 3,300 |
    | `kicad-cli` | KiCad Viewer | `LukasLang.kicad-viewer` | 1,000 |

    The programs in [See It as a Graph](tool-installation.md#see-it-as-a-graph) open the same files without an extension.

!!! danger "Board access: these extensions take a board without asking the Main MCP"
    They open the serial port or the debug probe themselves. An AI agent or a GitHub issue can then flash the board meanwhile, and both fail.

    | Extension | ID | Use instead |
    |---|---|---|
    | Serial Monitor | `ms-vscode.vscode-serial-monitor` | [`lnxdev-cli use`](tools/device-locks.md#use-from-a-terminal), or the UART log in `result/` |
    | ESP-IDF, its buttons for flash, monitor, and debug | `espressif.esp-idf-extension` | `Build: BD-ESP32`, then `CD-ESP32-001` and `Board: BD-ESP32` |
    | Cortex-Debug | `marus25.cortex-debug` | The entries in [The Menu](#the-menu): they reserve the board |

None of these is necessary, and the installation does not offer them. Install only what you use, **in VS Code Remote (Linux server)**. All were found in the Marketplace on 2026-12-29, and all are free. They were **not tried** with this server.

| Tool of the [checklist](tool-installation.md#the-checklist) | Extension | ID | What it adds |
|---|---|---|---|
| **`gdb-multiarch`, `openocd`** | **Peripheral Viewer** | `mcu-debug.peripheral-viewer` | The registers of the peripherals by their names, from the `.svd` file of the processor |
|  | **MemoryView** | `mcu-debug.memory-view` | The memory of the board while it is stopped |
|  | **RTOS Views** | `mcu-debug.rtos-views` | The tasks of FreeRTOS and others |
| `arm-none-eabi-as` | Arm Assembly | `dan-c-underwood.arm` | Colors in `.s` files, such as `hello.s` |
| `gcc`, `make`, `cmake` | clangd | `llvm-vs-code-extensions.vscode-clangd` | Finds mistakes in C while you write. Switch off IntelliSense of C/C++ then |
|  | CMake Tools, Makefile Tools | `ms-vscode.cmake-tools`, `ms-vscode.makefile-tools` | Targets of the project in a list |
|  | GNU Linker Map files | `trond-snekvik.gnu-mapfiles` | Colors and links in `.map` files |
| `iverilog`, `cocotb` | Verilog-HDL/SystemVerilog | `mshr-h.VerilogHDL` | Colors, and mistakes in Verilog |
| **`gtkwave`** | **VaporView** | `lramseyer.vaporview` | Waveforms: `.vcd`, `.fst`, `.ghw` |
|  | surfer | `surfer-project.surfer` | The same, another program |
| `ngspice`, `Xyce` | SPICE | `xuanli.spice` | Colors and links in netlists |
| **`git`** | **GitLens** | `eamodio.gitlens` | Who has changed a line, and when. A part of it costs money |
| `gh` | GitHub Actions | `GitHub.vscode-github-actions` | The runs of the CI. For a folder on a server, its page says that it is not supported: use it in VS Code Host (your PC) |
| `nsys`, `ncu` | Nsight Visual Studio Code Edition | `nvidia.nsight-vscode-edition` | Stops a CUDA program at a line. It does not measure |
| Results | Rainbow CSV | `mechatroner.rainbow-csv` | `.csv` files of the instruments |
|  | Hex Editor | `ms-vscode.hexeditor` | `.bin` files of a firmware |
|  | SVG | `jock.svg` | `.svg` pictures of the tests |
|  | vscode-pdf | `tomoki1207.pdf` | `.pdf` files, such as a circuit or a data sheet |

## The Menu

<br/>

Open **Run and Debug** with ++ctrl+shift+d++, select a line of the list at the top, and press ++f5++:

| Entry | What it does | Hardware |
|---|---|---|
| **[`Test: CT_ID`](pytest-framework.md#run-a-test)** | Asks for a `CT_ID` or `DV_ID` (the `CLI: List` task shows all), runs this test, and stops at your breakpoints in its Python file. It does not matter which file is open | None, `mock` |
| **[`Board: BD-Sim_1, hello`](tools/virtual-board.md#run-firmware)** | Builds `target_projects/hello`, starts it on the virtual board, and stops at its first line | None |
| **[`Board: BD-Sim_ESP32`](tools/virtual-board.md#run-firmware)** | Builds the test firmware and starts it on the virtual ESP32 | None |
| **[`Board: BD-ESP32`](tools/esp32.md#run-it)** | Builds the ELF file, then restarts the real ESP32 and debugs the firmware in its flash | ESP32 with JTAG |
| **[`Board: BD-ESP32_S3`](tools/esp32.md#run-it)** | The same for the real ESP32-S3. **Not tried yet** | ESP32-S3 with its own JTAG |

They are in `~/workspace/.vscode/launch.json`. Each installation of the server replaces this file. If you have changed it, yours is then `launch.json.before-update`.

| Key | Action |
|---|---|
| ++f9++ | Set or remove a breakpoint in this line |
| ++f5++ | Start, or go on |
| ++f6++ | Stop where it is |
| ++f10++, ++f11++ | Next line; into the function |
| ++shift+f5++ | **Stop, and give the board back** |

## Debug a Board

<br/>

Try it with the virtual board first:

| Step | What you do | You see |
|---|---|---|
| 1 | Open `target_projects/hello/hello.s`, and set a breakpoint in the line `bl print` below `loop:` | A red point |
| 2 | Select `Board: BD-Sim_1, hello`, and press ++f5++ | It is built, starts, and stops at its first line, in `reset` |
| 3 | Press ++f5++ again | It stops at your breakpoint |
| 4 | Look at the [three views](#what-you-see-when-it-stops) | `r0` has the address of the text |
| 5 | Press ++f5++ again | The next round. `mcp/sub_mcp/boards/BD-Sim_1/uart.txt` shows what the UART has sent: `boot`, then `tick` |
| 6 | Press ++shift+f5++ | The board is free again |

**For firmware in C**, take the virtual ESP32:

| Step | What you do | You see |
|---|---|---|
| 1 | Set a breakpoint in the function `tick` of `target_projects/esp32-test-firmware/main/main.c` | A red point |
| 2 | Select `Board: BD-Sim_ESP32`, and press ++f5++ | VS Code builds the firmware. The virtual ESP32 starts and stops in `tick` |
| 3 | Add `tick_count` in **Watch**, and press ++f5++ a few times | The number grows by one each time |
| 4 | Press ++shift+f5++ | The board is free again |

### What You See When It Stops

<br/>

!!! warning "Debugger views: the three views are empty while firmware runs"
    Then nobody knows the values. If nothing seems to happen after ++f5++, it runs and no breakpoint was reached: press ++f6++ to stop it where it is, or set a breakpoint.

| View | Shows | Example of the virtual ESP32 |
|---|---|---|
| **Call Stack** | Which function is running, and who has called it | `tick` line 58, from `app_main` line 328 |
| **Variables** | The variables of this function, and the registers | `pc = 0x400dd317` |
| **Watch** | What you type there: a variable, or an expression | `tick_count = 1`, `tick_count+100 = 101` |

!!! warning "Debug session: the board is yours while you debug"
    AI agents and GitHub issues **wait** until you press ++shift+f5++. `lnxdev-cli status` shows `debug in VS Code` for them. If you close VS Code, or if it crashes, the board becomes free by itself, and the firmware goes on.

**For the real ESP32**, the firmware in its flash and the ELF file must come from the same build. Repeat the first step after you change the firmware.

| Step | What you do |
|---|---|
| 1 | Run the task `Build: BD-ESP32`. Then use `CLI: Run` with `CD-ESP32-001` to write that build to flash |
| 2 | Set a breakpoint in the function `tick` of `target_projects/esp32-test-firmware/main/main.c`. The ESP32 can have only **two breakpoints** in code in its flash |
| 3 | Select `Board: BD-ESP32`, and press ++f5++. VS Code builds the firmware before the board restarts |

| You see | Cause | What to do |
|---|---|---|
| `Remote communication error` | Somebody has the board: an agent, an issue, or **your own session that still runs** | Press ++shift+f5++, then ++f5++. If it comes again, `CLI: Status` shows who has the board |
| The same with an ESP32, each time | Until v0.30.0, the GDB of the ESP32 stopped `lnxdev-cli debug` with its own Python settings | Update the server; it replaces `launch.json` |
| Call Stack, Variables, and Watch are empty | The firmware runs | Set a breakpoint, or press ++f6++ |
| The breakpoint is grey | The ELF file may be missing or may come from other source | Check that the build passed and that the source matches the ELF file |
| `unrecognized arguments: --fixture-mode` | Until v0.30.0, the entry `Test: This File` ran the open file, and this was not a test | Update the server, and use `Test: CT_ID` |
| `Cannot insert hardware breakpoint` | More than two breakpoints on the ESP32 | Remove one |
| `openocd-esp32 is not installed` | ESP-IDF is missing | `Remote Setup-2: Install Missing Tools` |

## Debug a Test

<br/>

| Way | What you do |
|---|---|
| **Testing view** | Right-click the test, then **Debug Test** |
| **Run and Debug** | Set a breakpoint in the file of the test, select `Test: CT_ID`, press ++f5++, and type its `CT_ID` |

Both run it as `mock`, so no board is touched.

## Your Own Project

<br/>

Copy an entry in `~/workspace/.vscode/launch.json` and change the project and the board. Add a task in `~/workspace/.vscode/tasks.json` that builds your ELF file. Use its label in `preLaunchTask`. To keep both after an update, put them into `scripts/vscode_server/` of your copy of this repository: the installation copies these files.

```json
{
    "name": "Board: BD-A, my-board",
    "type": "cppdbg",
    "request": "launch",
    "program": "${workspaceFolder}/target_projects/my-board/build/app.elf",
    "cwd": "${workspaceFolder}/target_projects/my-board",
    "preLaunchTask": "Build: BD-A",
    "targetArchitecture": "arm",
    "MIMode": "gdb",
    "miDebuggerPath": "/usr/bin/gdb-multiarch",
    "miDebuggerServerAddress": "| env -u PYTHONHOME -u PYTHONPATH ${userHome}/.local/bin/lnxdev-cli debug BD-A",
    "setupCommands": [{ "text": "set remotetimeout 20" }],
    "postRemoteConnectCommands": [{ "text": "monitor reset halt" }]
}
```

!!! note "Debugging limits: what cannot be debugged here"
    The virtual board with Linux, and a board without a debug probe. On an ESP32, you see the task that runs, not all tasks of FreeRTOS.

!!! success "Debugger test: tried on 2026-12-29"
    With the debug engine of the extension C/C++ on the server, started by a program instead of the window: `BD-Sim_1` and the **real** `BD-ESP32` stopped twice at a breakpoint, `lnxdev-cli status` showed the board as in use, and after the end it was free and the firmware went on. `BD-Sim_ESP32` stopped twice in `tick`, with the values above. ++shift+f5++ while the firmware runs, and ++f5++ at once, worked three times one after another with `BD-Sim_ESP32`. ++f6++ was not tried.

!!! info "Blog, in Korean: Debug with VS Code"
    | Post | Topic |
    |---|---|
    | [VS Code 설정 및 Debug](https://ahyuo79.blogspot.com/2020/06/vs-code-debug.html) | Debug a C program |
    | [VS Code Extension](https://ahyuo79.blogspot.com/2022/09/vs-code-extension.html) | Extensions |

    All posts: [IDE-VS Code](https://ahyuo79.blogspot.com/search/label/IDE-VS%20Code)

| Line | Meaning |
|---|---|
| `program` | The ELF file, built with debug information (`-g`) |
| `preLaunchTask` | The task that builds the ELF file before GDB starts |
| `miDebuggerPath` | The GDB for its processor: `gdb-multiarch` for ARM, that of ESP-IDF for an ESP32 |
| **`lnxdev-cli debug BD-A`** | The board of [`target_boards.toml`](workspace-structure.md#automate-a-board). It needs [`openocd`](development/serial-gdb-crash.md#openocd) there. A virtual board also needs the ELF file as the second word |
| `monitor reset halt` | Restarts the board and stops it at the beginning |

!!! success "Next"
    Let the AI agent look for the cause: [Serial, GDB, and Crash Analysis](development/serial-gdb-crash.md).
