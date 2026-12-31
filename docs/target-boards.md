# Target Boards

<br/>

!!! abstract "Target Boards"
    How work really reaches the board. There are **two ways**, and both start at the [Main MCP](tools/main-mcp.md): **1. Main MCP → [Pipeline Runner](tools/pipeline-runner.md)** and **2. Main MCP → [Sub MCP](tools/sub-mcp.md)**.
    Claude Code, Codex, and the [Local LLM](tools/local-llm.md) all use the same two ways.

## What Is the Target Board

<br/>

The target board is the hardware that runs your firmware or Linux. A **real board (HIL)** is connected with cables, and a **virtual board (MOCK)** runs in [QEMU](tools/virtual-board.md). Both are used in the same way, and their results are reported apart.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    AGENT["AI Agent"]
    SSH["SSH <br/> to the server"]
    LLM["Local LLM <br/> on the server"]
    MAIN["MAIN MCP <br/> channels of the board <br/> phase: idle or busy"]
    PIPE["1. PIPELINE RUNNER <br/> known steps, <br/> repeated"]
    SUB["2. SUB MCP <br/> one job <br/> at a time"]
    subgraph Tools["Linux native tools"]
        T1["pyserial: UART"]
        T2["ssh"]
        T3["openocd, gdb"]
        T4["QEMU"]
    end
    subgraph Boards["Target Board"]
        HIL["HIL <br/> real board"]
        MOCK["MOCK <br/> virtual board"]
    end
    AGENT <--> SSH
    SSH <-->|STDIO| MAIN
    LLM <--> MAIN
    MAIN <--> PIPE & SUB
    PIPE --> Tools
    SUB --> Tools
    T1 & T2 & T3 --> HIL
    T4 --> MOCK

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class AGENT,SSH,LLM entry
    class MAIN,PIPE,SUB focus
    class T1,T2,T3,T4 native
    class HIL,MOCK target
    style Tools fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
    style Boards fill:#e6498011,stroke:#e64980,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **SSH** | The only way of an AI agent to the server. The local LLM is already there |
    | **Main MCP** | Everybody asks it first, so two jobs never use one board at the same time |
    | **1. Pipeline Runner** | For steps that you know and repeat |
    | 2. Sub MCP | For a single new question |
    | Linux native tools | Both ways use the same programs |
    | HIL, MOCK | The real and the virtual board are used in the same way |

### Boards in Use

!!! info "ESP32-S3: it is a board and an instrument"
    It is a real board with its own firmware, and has a `BOARD_ID` as every board. Its firmware makes it the instrument `wifi-sniffer`, which belongs to it:

    ```toml
    [target.BD-ESP32_S3]
    description = "ESP32-S3-DevKitC-1 with the firmware wifisniffer"
    serial = "/dev/ttyUSB2"       # the left USB port
    openocd = "BD-ESP32_S3.cfg"   # its own JTAG: the default, without the sniffer
    equipments = ["test_equipments.cp210x.toml", "test_equipments.wifi_sniffer.toml"]
    ```

    With `test_equipments.wifi_sniffer.toml`, the board changes, see `board_changes` in this file: the right USB port is the sniffer and no JTAG any more, `esptool` flashes through the left port, and only `CT-SNIFFER-*` fits this firmware. Take the file out of `equipments` for all other tests of the board. Until then, `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` is refused **before** it flashes, so the sniffer is not deleted by mistake.

    Both are **one hardware**: who locks the board also has the sniffer. In a test with `CT-SNIFFER-*` it **measures**, so the ESP32 is the **Target Board** of the result.

!!! warning "Board firmware: only one firmware at a time"
    The test firmware of `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` replaces the sniffer, and `CT-SNIFFER-*` then fails until the sniffer is written again. While the sniffer is in `equipments`, there is no JTAG, so no registers and no GDB.

    The right USB port sends the Wi-Fi frames of **all devices around it**, so never enter it as `serial`: they would get into a log. Use the left port, see [USB Ports](test-framework/test-equipment.md#usb-ports-of-the-esp32-s3).

Every board `BD-<name>` in your settings is supported if it has UART, SSH, JTAG, or SWD, or if it is itself an instrument, as the ESP32-S3 below. `BD-ESP32` and `BD-ESP32_S3` are connected here. For others, such as `BD-Linux` and `BD-Bench`, there are [example settings](workspace-structure.md#example-settings), which are not tried with real hardware yet.

| Board | Real or virtual | What it does here | Connection |
|---|---|---|---|
| **ESP32** | Real | The board that is tested: `BD-ESP32` | USB-UART and USB-JTAG through an [FTDI adapter](test-framework/test-equipment.md#ftdi) |
| **ESP32-S3** (DevKitC-1) | Real | The second board, `BD-ESP32_S3`. With the firmware [wifisniffer](https://github.com/JeonghunLee/wifisniffer), it also works as the [Wi-Fi sniffer](test-framework/test-equipment.md#wi-fi-sniffer) and listens to the ESP32 | Left port: USB-UART, also for [esptool](tools/esp32.md#an-esp32-s3-without-a-debug-probe). Right port: JTAG, or the frames of the sniffer |
| **ESP32**, imitated | Virtual | The same firmware without hardware: `BD-Sim_ESP32` | QEMU |
| **ARM64 with Linux** | Virtual | Linux with a console and a network: [`BD-Sim_Linux`](tools/virtual-board.md#virtual-board-with-linux) | QEMU |
| **Cortex-M3** | Virtual | A small example: `BD-Sim_1` | QEMU |

## Main MCP to Pipeline

<br/>

For **known steps that repeat**. The board is reserved once, by the Main MCP or before `run_pipeline` with `lock_device`, and then the steps run without it and without any AI in between.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    A1["1. AI AGENT <br/> run_pipeline <br/> PL-Sim_1-CI-CD-CT-MULTI-Hello-001"]
    M1["2. MAIN MCP <br/> channels of the board <br/> phase: busy <br/> status: busy"]
    subgraph Run["PIPELINE RUNNER: no AI, no MCP in between"]
        CI["3. CI <br/> build"] --> CD["4. CD <br/> deploy, flash"] --> CT["5. CT <br/> UART, then <br/> GDB, profiler"]
    end
    M2["6. MAIN MCP <br/> channels of the board <br/> phase: idle <br/> status: idle"]
    A2["7. REPORT <br/> errors, warnings, <br/> failure rate"]
    B["Target Board"]
    A1 --> M1 --> CI
    CT -->|repeat| CT
    CT --> M2 --> A2
    CD --> B
    CT <-->|logs| B

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class A1 entry
    class M1,M2 mcp
    class CI,CD,CT focus
    class A2 result
    class B target
    style Run fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

| Step | What happens |
|---|---|
| **2** | Only one run can have the board. Another agent sees who uses it and when the run usually ends |
| **3, 4** | Only for a new build. With `continuous`, the same build is only tested again |
| 5 | The UART comes first, because it also works when the network does not. `get_job_status` shows the current run and step |
| 6 | The board is also released when the pipeline fails or is stopped. A lock from `lock_device` stays until `unlock_device` |
| **7** | The agent reads one report and analyzes only what failed |

## Main MCP to Sub MCP

<br/>

For **one new question**, for example why the board crashed. The agent looks at every answer and then decides on the next job.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    A1["1. AI AGENT <br/> lock_device"]
    M1["2. MAIN MCP <br/> channels of the board <br/> phase: busy <br/> status: busy"]
    S1["3. TARGET BOARD MCP <br/> read_uart_log"]
    A2["4. AI AGENT <br/> sees a fault, <br/> decides"]
    S2["5. DEBUG MCP <br/> get_crash_dump"]
    A3["6. AI AGENT <br/> finds the cause, <br/> unlock_device"]
    M2["7. MAIN MCP <br/> channels of the board <br/> phase: idle <br/> status: idle"]
    B["Target Board"]
    A1 --> M1 --> S1 --> A2 --> S2 --> A3 --> M2
    S1 <-->|log| B
    S2 <-->|registers| B

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class A1,A2,A3 entry
    class M1,M2 mcp
    class S1,S2 focus
    class B target
```

!!! info "Board processes: one process for each board"
    Every reserved board has a **Target Board MCP**, a process of its own. The Main MCP passes each job to it. Only one process can hold the connection to a board, so its GDB and firmware profiling jobs run there as well. The Debug MCP therefore has no process of its own.
    Boards of a Main MCP that runs in another Linux account are used directly by the server of the agent.

!!! warning "Interrupted job: a job that was cut off is never repeated"
    If the Target Board MCP ends during a job, the job fails with the reason, because it may already have changed the board. Check the state of the board first. A virtual board has to be flashed again; the log of a serial port starts again.

| Step | What happens |
|---|---|
| **1, 2** | The agent reserves the board for its own work. While it has the board, no pipeline can start on it |
| 3 | The **Target Board MCP** reads the boot log and returns it as its response |
| **4** | The difference to a pipeline: the agent looks at the answer and chooses the next job |
| 5 | The **Debug MCP** reads the registers and the stack of the same board. It explains only a Cortex-M. An ESP32 prints its own report on the UART; with a debug probe, `run_gdb` also works |
| 6, 7 | The process of the board ends, and the board is free again. This also happens at the time limit or when the connection closes |

## Which Way

<br/>

| | **1. Pipeline** | 2. Sub MCP |
|---|---|---|
| Question | Does it still work? How often does it fail? | Why does it fail? |
| Board reserved by | The pipeline itself | The agent, with `lock_device` |
| Who decides on the next step | Nobody: the order is fixed | The agent, after each answer |
| Runs at night | Yes | No |
| Result | One report with the failure rate | One answer for each job |

They belong together: the pipeline finds the failure, the agent finds the cause through the Sub MCPs, corrects the code, and starts the pipeline again.

!!! danger "Real boards: flashing, resets, and power switching change them"
    Flashing, resetting, and switching the power change a real board. The agent asks for approval first. A virtual board needs none.

## Manual of a Board

<br/>

Run **Target Project: Install Manual** in VS Code Remote or `lnxdev-cli project manual [BOARD_ID]`. It fills in the board and project settings in `manual/`, or `manual-<BOARD>/` for another board of the same project. Fill in the pins, voltages, parts, and results in your project. Running the task again keeps your edits.

Run **Target Project: Preview Manual** in the server workspace or **Manual: Preview** in the manual folder, then open <http://127.0.0.1:8000/>.

To make it by hand, copy the [MkDocs template](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/tree/main/scripts/target_manual) into the project as `manual/` and replace the names in braces, such as `{BOARD_ID}`.

| Menu | Pages |
|---|---|
| **Overview** | Getting Started, Target Information, Target Environment, Host and Target Connection |
| **Target Framework** | Overview: what rarely changes, written by an AI agent such as Codex. Source Structure: the files now, written by the local LLM. Add your own pages |
| **Test & Verification** | Test Configuration, Test Execution |
| **Test Results** | Summary, Test Reports: `CT_ID`, `BUG_ID`, and `PATCH_ID`. You fill them in, nothing does it by itself |

It also has the workflow for GitHub Pages, which starts only by hand. Your manual keeps your own license.

!!! success "Next"
    Connect a board in [Pipeline Runner](tools/pipeline-runner.md#connect-the-board), or try both ways without hardware on the [Virtual Board](tools/virtual-board.md).
