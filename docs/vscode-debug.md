# Debug in VS Code

<br/>

!!! abstract "Debug in VS Code"
    Open `~/workspace` of the server in VS Code, press **F5**, and stop a board or a test at a line of its source.
    [Extensions](#extensions) · [The Menu](#the-menu) · [Debug a Board](#debug-a-board) · [Debug a Test](#debug-a-test) · [Your Own Project](#your-own-project)
    Before: [Setup Linux Server](mcp-server.md). An AI agent needs nothing of this page: it debugs with [`run_gdb`](tools/serial-and-gdb.md#gdb).

```mermaid
flowchart LR
    subgraph PC["YOUR PC"]
        VS["VS Code <br/> F5"]
    end
    subgraph SRV["LINUX SERVER"]
        GDB["GDB"] --> CLI["LNXDEV-CLI DEBUG <br/> reserves the board"]
        CLI --> OCD["OpenOCD"]
        CLI --> QEMU["QEMU"]
    end
    VS -->|Remote-SSH| GDB
    OCD -->|JTAG / SWD| REAL["Real board <br/> BD-ESP32"]
    QEMU --> SIM["Virtual board <br/> BD-Sim-1"]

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

!!! question "Why is this important"
    A log shows what the firmware has said. With a debugger you see **where it is** and what is in each variable, without another build. And because the board is reserved, no AI agent and no GitHub issue flashes it while you look.

## Extensions

<br/>

VS Code needs an **extension** for each language and kind of debugging. The installation writes the list into `~/workspace/.vscode/extensions.json`, so **VS Code offers to install them** when you open the folder: select **Install**. To see them later, type `@recommended` in the **Extensions** view.

| Extension | ID | Install it | What it is for |
|---|---|---|---|
| **Remote - SSH** | `ms-vscode-remote.remote-ssh` | **On your PC** | Opens the window on the server |
| **C/C++** | `ms-vscode.cpptools` | On the server | [Debug a board](#debug-a-board) with GDB |
| **Python** | `ms-python.python` | On the server | Shows the tests in the [Testing view](mcp-server.md#tests-in-the-testing-view) |
| **Python Debugger** | `ms-python.debugpy` | On the server | [Debug a test](#debug-a-test) |

!!! warning "On the server means in its window"
    An extension that is installed only on your PC does not work in the window of the server. There, its button says **Install in SSH: dev-server**.

## The Menu

<br/>

Open **Run and Debug** with ++ctrl+shift+d++, select a line of the list at the top, and press ++f5++:

| Entry | What it does | Hardware |
|---|---|---|
| **`Test: This File`** | Runs the open file of `mcp/pytest/test_cases`, and stops at your breakpoints | None, `mock` |
| **`Board: BD-Sim-1, hello`** | Builds `target_projects/hello`, and starts it on the virtual board | None |
| **`Board: BD-ESP32`** | Restarts the real ESP32, and debugs the firmware that is on it | ESP32 with JTAG |

They are in `~/workspace/.vscode/launch.json`. An update of the server replaces this file until you change it yourself.

| Key | Action |
|---|---|
| ++f9++ | Set or remove a breakpoint in this line |
| ++f5++ | Start, or go on |
| ++f10++, ++f11++ | Next line; into the function |
| ++shift+f5++ | **Stop, and give the board back** |

## Debug a Board

<br/>

Try it with the virtual board first:

| Step | What you do | You see |
|---|---|---|
| 1 | Open `target_projects/hello/hello.s`, and set a breakpoint in the line `bl print` below `loop:` | A red point |
| 2 | Select `Board: BD-Sim-1, hello`, and press ++f5++ | It is built, starts, and stops in this line |
| 3 | Look at **Variables → Registers** and **Call Stack** | `r0` has the address of the text |
| 4 | Press ++f5++ again | The next round. `mcp/sub_mcp/boards/BD-Sim-1/uart.txt` shows what the UART has sent: `boot`, then `tick` |
| 5 | Press ++shift+f5++ | The board is free again |

**For the real ESP32**, its flash and the ELF file must be the same build, or the lines are wrong:

| Step | What you do |
|---|---|
| 1 | Ask the AI agent to run `CI-ESP32-001` and `CD-ESP32-001`, or do it with the task `CLI: Run` |
| 2 | Set a breakpoint in the function `tick` of `target_projects/esp32/main/main.c`. The ESP32 has only **two** for code in its flash |
| 3 | Select `Board: BD-ESP32`, and press ++f5++. The board restarts |

!!! warning "While you debug, the board is yours"
    AI agents and GitHub issues **wait** until you press ++shift+f5++. `lnxdev-cli status` shows `debug in VS Code` for them. If you close VS Code, or if it crashes, the board becomes free by itself, and the firmware goes on.

| You see | Cause | What to do |
|---|---|---|
| `Remote communication error` | Usually an agent, an issue, or another window has the board | `CLI: Status` shows who has it, or what is missing |
| The breakpoint is grey | The ELF file is missing, or belongs to other source | Build it again |
| `Cannot insert hardware breakpoint` | More than two breakpoints on the ESP32 | Remove one |
| `openocd-esp32 is not installed` | ESP-IDF is missing | `Setup-2: Install Missing Tools` |

## Debug a Test

<br/>

| Way | What you do |
|---|---|
| **Testing view** | Right-click the test, then **Debug Test** |
| **Run and Debug** | Open the file of the test, select `Test: This File`, and press ++f5++ |

Both run it as `mock`, so no board is touched.

## Your Own Project

<br/>

Copy an entry in `~/workspace/.vscode/launch.json`, and change the project and the board:

```json
{
    "name": "Board: BD-A, my-board",
    "type": "cppdbg",
    "request": "launch",
    "program": "${workspaceFolder}/target_projects/my-board/build/app.elf",
    "cwd": "${workspaceFolder}/target_projects/my-board",
    "targetArchitecture": "arm",
    "MIMode": "gdb",
    "miDebuggerPath": "/usr/bin/gdb-multiarch",
    "miDebuggerServerAddress": "| ${userHome}/.local/bin/lnxdev-cli debug BD-A",
    "setupCommands": [{ "text": "set remotetimeout 20" }],
    "postRemoteConnectCommands": [{ "text": "monitor reset halt" }]
}
```

| Line | Meaning |
|---|---|
| `program` | The ELF file, built with debug information (`-g`) |
| `miDebuggerPath` | The GDB for its processor: `gdb-multiarch` for ARM, that of ESP-IDF for an ESP32 |
| **`lnxdev-cli debug BD-A`** | The board of [`devices.toml`](workspace-structure.md#automate-a-board). It needs [`openocd`](tools/serial-and-gdb.md#openocd) there. The virtual board `BD-Sim-1` also needs the ELF file as the second word |
| `monitor reset halt` | Restarts the board and stops it at the beginning |

!!! note "What cannot be debugged here"
    The virtual ESP32, the virtual board with Linux, and a board without a debug probe. On an ESP32, you see the task that runs, not all tasks of FreeRTOS.

!!! success "Tried on 2026-12-29"
    With the debug engine of the extension C/C++ on the server, started by a program instead of the window: `BD-Sim-1` and the **real** `BD-ESP32` stopped twice at a breakpoint, `lnxdev-cli status` showed the board as in use, and after the end it was free and the firmware went on.

!!! success "Next"
    Let the AI agent look for the cause: [Serial and GDB](tools/serial-and-gdb.md), and [Crash Analysis](tools/crash-analysis.md).

!!! info "Blog, in Korean: Debug with VS Code"
    | Post | Topic |
    |---|---|
    | [VS Code 설정 및 Debug](https://ahyuo79.blogspot.com/2020/06/vs-code-debug.html) | Debug a C program |
    | [VS Code Extension](https://ahyuo79.blogspot.com/2022/09/vs-code-extension.html) | Extensions |

    All posts: [IDE-VS Code](https://ahyuo79.blogspot.com/search/label/IDE-VS%20Code)
