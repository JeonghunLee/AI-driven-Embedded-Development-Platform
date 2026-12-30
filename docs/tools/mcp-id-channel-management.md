# MCP ID & Channel Management

<br/>

!!! abstract "MCP ID & Channel Management"
    **1.** An **ID** says **what** runs. **2.** A **channel** is a device that it needs, and its **phase** says whether this device is free. **3.** A **run** brings both together.
    [ID Structure](../id-structure.md) · [Main MCP](main-mcp.md) · [Sub MCP](sub-mcp.md) · [Queue Management](queue-management.md) · [All tools](overview.md#list-of-mcp-tools)

## ID Hierarchy

<br/>

Only IDs are in this section. The **`RUN_ID`** is at the top: every start makes a new one.

### ID Definitions

An ID is a **name that never changes**: of a job, a board, a design, or a record. The first two letters say what it is. All abbreviations are in [What the Letters Stand For](../id-structure.md#what-the-letters-stand-for):

| ID | Short for | What it is | Where it is used |
|---|---|---|---|
| **RUN_ID** | - (begins with its time) | **One start**, at the top of all others | Every status, every result, `get_job_log`, and the folder of the job |
| **PIPELINE_ID** (`PL-`) | <b>P</b>ipe<b>l</b>ine | Several steps in a fixed order: build, flash, test | Pipeline Runner, `lnxdev-cli run`, the form PL Request, [Pipeline Results](../tests/pipeline-results.md) |
| **CI_ID** (`CI-`) | <b>C</b>ontinuous <b>I</b>ntegration | Builds and verifies one source | Build MCP, Docker MCP, steps of a pipeline, [CI/CD Results](../tests/ci-cd-results.md) |
| **CD_ID** (`CD-`) | <b>C</b>ontinuous <b>D</b>eployment | Brings the build of a `CI_ID` onto one board | Pipeline Runner, steps of a pipeline, [CI/CD Results](../tests/ci-cd-results.md) |
| **CT_ID** (`CT-`) | <b>C</b>ontinuous <b>T</b>esting | One test of a whole board, `mock` or `hil` | Target Board MCP, steps of a pipeline, the form CT Request, [CT Results](../tests/ct-results.md) |
| **DV_ID** (`DV-`) | <b>D</b>esign <b>V</b>erification | One check of a design, without a board | The same tools as a `CT_ID`, [Hardware Results](../tests/hardware-results.md) |
| **BOARD_ID** (`BD-`) | <b>B</b>oar<b>d</b> | One whole board, real or virtual | `target_boards.toml`, the locks, the Target Board MCP, and the folder `result/<BOARD_ID>/` |
| **HW_ID** (`HW-`) | <b>H</b>ard<b>w</b>are design | One version of a design in a board | `hw_ids.toml`, the form HW Request, `result/<BOARD_ID>/hw/` |
| **BUG_ID** (`BG-`) | <b>B</b>u<b>g</b> | One problem, after its analysis | Patch MCP, the form PT Request, [Bug Management](../code-modification/bug-management.md) |
| **PATCH_ID** (`PT-`) | <b>P</b>a<b>t</b>ch | One change that repairs a `BUG_ID` | Patch MCP, the form PT Request, the commit message, [Patch Results](../tests/patch-results.md) |
| **ISSUE_ID** | - (the number of GitHub) | The number of a GitHub issue | GitHub MCP, and the result of the job that it has asked for |

**All of them belong to a `RUN_ID`:**

```mermaid
---
config:
  class:
    hideEmptyMembersBox: true
---
classDiagram
    direction LR
    class RUN_ID {
        time of the start
        what ran
        folder with the result
    }
    class PIPELINE_ID {
        PL- all steps
    }
    class CI_ID {
        CI- build
    }
    class CD_ID {
        CD- flash
    }
    class CT_ID {
        CT- test of a board
    }
    class BOARD_ID {
        BD- the whole board
    }
    class HW_ID {
        HW- one design
    }
    class DV_ID {
        DV- check of a design
    }
    class BUG_ID {
        BG- a problem
    }
    class PATCH_ID {
        PT- a change
    }
    ISSUE_ID --> RUN_ID : asks for
    RUN_ID --> PIPELINE_ID : runs
    RUN_ID --> CI_ID : runs
    RUN_ID --> CD_ID : runs
    RUN_ID --> CT_ID : runs
    RUN_ID --> BOARD_ID : on
    PIPELINE_ID --> CI_ID : contains
    PIPELINE_ID --> CD_ID : contains
    PIPELINE_ID --> CT_ID : contains
    BOARD_ID --> HW_ID : contains
    HW_ID --> DV_ID : contains
    RUN_ID --> BUG_ID : has found
    BUG_ID --> PATCH_ID : is repaired by

    classDef default fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    style RUN_ID fill:#f08c0066,stroke:#f08c00,stroke-width:4px
```

**Read along the arrows:** a `RUN_ID` runs a pipeline or one of its parts alone. A pipeline contains `CI_ID`, `CD_ID`, and `CT_ID`, and a board contains its designs.

#### Which Tool Takes Which ID

!!! info "Device field: instruments use it, but only boards have a `BOARD_ID`"
    Instruments such as an oscilloscope have a name in the settings too, and tools take it in the same field `device`. Only boards have a `BOARD_ID`, with their own folder in `result/`.

??? info "Tool IDs: which MCP uses which ID"
    ```mermaid
    ---
    config:
      layout: elk
      flowchart:
        curve: step
    ---
    flowchart LR
        A["AI Agent"] --> SSH["SSH <br/> to the server"]
        subgraph MM["MAIN MCP"]
            S["lnxdev-agent_mcp <br/> all tools"] -->|local <br/> socket| M["lnxdev-main_mcp <br/> PIPELINE_ID, BOARD_ID, HW_ID, <br/> RUN_ID, ISSUE_ID"]
        end
        SSH -->|STDIO| S
        M --> BU["Build MCP <br/> CI_ID"]
        M --> TB["Target Board MCP <br/> BOARD_ID, <br/> CT_ID, DV_ID"]
        M --> PR["Pipeline Runner <br/> PIPELINE_ID, CI_ID, CD_ID"]
        M --> PA["Patch MCP <br/> BUG_ID, PATCH_ID, CI_ID"]
        M --> DE["Debug MCP, Profiling MCP <br/> BOARD_ID"]
        M --> DO["Docker MCP <br/> RUN_ID of each container"]
        M --> MO["Monitor MCP <br/> RUN_ID"]
        M --> CL["CLI MCP <br/> PIPELINE_ID, RUN_ID"]
        M --> EQ["Equipment MCP <br/> name of the instrument"]
        M --> LL["Local LLM MCP <br/> PIPELINE_ID, CI_ID, CD_ID"]
        G["GitHub MCP <br/> ISSUE_ID, no board needed"]
        SSH -->|"STDIO, only the <br/> text of issues"| G
        I["lnxdev-mcp-issues <br/> program, started by cron"] -->|reads and answers <br/> ISSUE_ID| G
        I -->|request| M

        classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
        classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
        classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
        class A,SSH,S,I entry
        class BU,TB,PR,PA,DE,DO,MO,CL,EQ,LL,G mcp
        class M focus
        style MM fill:#f08c0011,stroke:#f08c00,stroke-width:3px
    ```

    !!! info "What the picture shows"
        | In the picture | Meaning |
        |---|---|
        | **Main MCP** | Knows every board (`BOARD_ID`) with its designs (`HW_ID`) and who uses it, what each pipeline (`PIPELINE_ID`) needs, the results of all jobs (`RUN_ID`), and which issue has asked for a job (`ISSUE_ID`) |
        | **SSH**, then **STDIO** | The agent runs on another PC. It starts `ssh`, which starts the program on the server and passes its input and output on. |
        | `lnxdev-agent_mcp` | The part of the Main MCP that speaks STDIO, one for each agent. It has all tools |
        | `lnxdev-main_mcp` | The part that all agents share, so everybody sees the same status |
        | **The others** | Each one works only with the IDs of its own job |
        | **GitHub MCP** | Works **without the Main MCP**: a second connection of the agent, through the same SSH. It uses no board |
        | `lnxdev-mcp-issues` | Turns an `ISSUE_ID` into a test: it reads the issue with the GitHub MCP, and brings it to the Main MCP as a **request**. The Main MCP registers it, gives the board, and keeps the answer until GitHub has it |

Find the ID in the first column, and the tool that takes it beside it:

| ID | Short for | MCP | Give it to | In the field | You find it with |
|---|---|---|---|---|---|
| **PIPELINE_ID** (`PL-`) | <b>P</b>ipe<b>l</b>ine | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work` | `pipeline` | `get_pipelines` |
| **BOARD_ID** (`BD-`) | <b>B</b>oar<b>d</b> | Main, Target Board, Debug, Profiling | `lock_device`, `unlock_device`, `flash_firmware`, `reset_target`, `read_uart_log`, `write_uart`, `run_gdb`, `read_register`, `get_crash_dump`, `profile_firmware`, `get_kernel_log`, `get_kernel_state` | `device` | `get_devices` |
| |  | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work`: another board than the one of the pipeline | `board` | `get_devices` |
| **CI_ID** (`CI-`) | <b>C</b>ontinuous <b>I</b>ntegration | Build | `build_project` | `pipeline` | `get_pipelines` |
| |  | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work` | `pipeline` | `get_pipelines` |
| **CD_ID** (`CD-`) | <b>C</b>ontinuous <b>D</b>eployment | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work` | `pipeline` | `get_pipelines` |
| **CT_ID** (`CT-`), **DV_ID** (`DV-`) | <b>C</b>ontinuous <b>T</b>esting; <b>D</b>esign <b>V</b>erification | Target Board | `run_test` | `test_id` | `get_test_list` |
| |  | Patch | `get_bugs`, `report_bug` | `test_id`, `test_ids` | `get_test_list` |
| **RUN_ID** | - (begins with its time) | All that start work | `get_test_result`, `get_pipeline_result`, ..., `report_bug`, `update_patch` | `run_id` | The start returns it; later `get_job_results`, which lists the latest jobs. `get_job_log` reads the files of one job |
| **BUG_ID** (`BG-`) | <b>B</b>u<b>g</b> | Patch | `propose_patch` | `bug_id` | `get_bugs` |
| **PATCH_ID** (`PT-`) | <b>P</b>a<b>t</b>ch | Patch | `apply_patch`, `update_patch` | `patch_id` | `get_bugs` |
| **ISSUE_ID** | - (the number of GitHub) | GitHub MCP | Its own tools | Number of the issue | `list_issues` |
| |  | Main | `lock_device`, `unlock_device`: reserve an issue before you analyze it, as `issue-104` | `device` | `get_job_results`: `issue` |
| |  | Patch | `report_bug`: the issue that has asked for the test | `issue` | GitHub |
| **HW_ID** (`HW-`) | <b>H</b>ard<b>w</b>are design | Target Board | `run_test`: all `DV_ID`s of this design. Else the server finds it from the `DV_ID`, or from the board | `test_id` | `get_devices`: `hw_ids` |

### ID Relationships

**What a `RUN_ID` can contain:**

--8<-- "docs/id-structure.md:run-id-structure"

#### From the Board to Its Checks

A **board** contains one or several **designs**, and each design has its own **checks**. The names in the picture exist in this project:

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    subgraph L1["BOARD_ID: the whole board"]
        B1["BD-FPGA"]
        B2["BD-AM62A7"]
        B3["BD-ESP32"]
    end
    subgraph L2["HW_ID: one design in the board"]
        H1["HW-RTL-PWM-001 <br/> FPGA logic"]
        H2["HW-RTL-FIFO-001 <br/> FPGA logic"]
        H3["HW-PCB-AM62A7-001 <br/> PCB"]
    end
    subgraph L3["DV_ID: one check of this design, reads only files"]
        D1["DV-RTL-001"]
        D2["DV-RTL-002 to 005"]
        D3["DV-ERC-002 <br/> circuit diagram"]
        D4["DV-DRC-006, 008 <br/> layout"]
        D5["DV-SIM-010, 011 <br/> simulation"]
    end
    subgraph L4["CT_ID: one test of the whole board"]
        C1["CT-UART-002 <br/> CT-JTAG-001"]
    end
    B1 --> H1 & H2
    B2 --> H3
    H1 --> D1
    H2 --> D2
    H3 --> D3 & D4 & D5
    B3 -->|"firmware runs"| C1

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class B1,B2,B3 entry
    class H1,H2,H3 focus
    class D1,D2,D3,D4,D5 mcp
    class C1 result
    style L1 fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style L2 fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style L3 fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style L4 fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | ID | Stands for | An MCP tool takes it |
    |---|---|---|
    | **BOARD_ID** (`BD-`) | The **whole board** | `lock_device`, `flash_firmware`, ... |
    | **HW_ID** (`HW-`) | **One design** in the board: a PCB, a module, or the logic of an FPGA. The number is its version | None: it follows from the `DV_ID` |
    | **DV_ID** (`DV-`) | One **check of a design**. It reads files, so the board does not have to exist | `run_test("DV-RTL-001")` |
    | **CT_ID** (`CT-`) | One **test of the whole board**, with firmware | `run_test("CT-UART-002")` |

    An `HW_ID` is **never the board itself**: its name says which kind of design it is, `HW-PCB-` or `HW-RTL-`. `BD-FPGA` has two designs, so it has two `HW_ID`s. `BD-AM62A7` has only one, its PCB. All of them are in [Hardware Verification](../hardware/overview.md#hw_id-versions-of-a-design).

#### Design Test and Board Test

--8<-- "docs/hardware/overview.md:two-hardware-tests"

## Status, Channel & Phase

<br/>

**Which ID needs a channel?** A channel is a device, so only an ID that works on a device needs one:

| ID | Channel | Setting that it needs | Two at the same time? |
|---|---|---|---|
| **`CI_ID`** | **None**: it is the ID of a target project, and only builds files | None for a device | **Yes**, different `CI_ID`s run in parallel |
| **`CD_ID`** | **Has to get and check** those of its board | Board in `ci_cd_ids.toml`, and its connections in `target_boards.toml` | Only on different boards |
| **`CT_ID`**, `hil` | **Has to get and check** those of its board and instruments | The same, and its instruments | Only with different channels |
| `CT_ID`, `mock` | A simulated one of its own | None | Yes, but the same test only once at a time |

The details and an example of the settings are in [Channel & Phase](#channel-phase).

A **status** belongs to an **MCP**, a **phase** to a **channel**:

--8<-- "docs/tools/sub-mcp.md:three-words"

### Status

**Each Sub MCP has a status, and the Main MCP has one from all of them:**

| | Its status comes from |
|---|---|
| **Sub MCP** | The phases of **its own** channels, and whether its programs are there |
| **Main MCP** | **All channels** of the server. So it is `used` while one board works and another one is free |

--8<-- "docs/tools/sub-mcp.md:sub-status"

The status of the Main MCP in detail, and all reasons of an `error`: [Main MCP](main-mcp.md#status-channel-and-phase). A picture with real channels: [Sub MCP](sub-mcp.md#status-channel-and-phase).

### Channel & Phase

!!! danger "Channels of a `CD_ID` and a `CT_ID`: checked before they start"
    Both work on real devices, so the server knows **which channels each one uses**, and looks at their phase:

    | ID | Channels that it checks |
    |---|---|
    | **`CD_ID`** | Those of its board, e.g. `CD-ESP32-001`: `IF-TA-JTAG-ESP32`, `IF-TA-UART-ESP32` |
    | **`CT_ID`**, `hil` | Those of the [board that you choose](#board_id-of-a-test-and-a-pipeline), with its instruments: `IF-TA-*`, `IF-EQ-*` |
    | `CT_ID`, `mock` | None of a real device: it gets its own simulated `IF-MO-*` |
    | `CI_ID` | **None**, see below |

    | Phase | The `CD_ID` or `CT_ID` |
    |---|---|
    | All `idle` | Starts, and has all of them until its end |
    | One is `busy` | Waits in the [queue](queue-management.md#queue-of-the-main-mcp) |
    | One is `new` | Waits for about 2 seconds |
    | One is `missing` | Gets an [`error`](main-mcp.md#errors-before-the-start) at once, with the reason |

    **See it before the start:** `channels`, `busy` (who has them now), and `error` in `get_pipelines` for a `CD_ID` and in `get_test_list` for a `CT_ID`, or `lnxdev-cli list`.

??? success "Channels of a `CI_ID`: none, so builds run in parallel"
    **A `CI_ID` is the ID of a target project**: one source in `target_projects/`, built for one target board. It works only with files on the server and touches no device, so there is no channel that two builds could fight for.

    | Two builds | At the same time? |
    |---|---|
    | Different `CI_ID`s, different projects | **Yes** |
    | Different `CI_ID`s, same project, each with its own [`build_folder`](../pipeline/ci-cd-ct.md#define-a-ci_id) | **Yes**, e.g. `CI-ESP32-001`, `CI-ESP32-002`, and `CI-ESP32S3-001` |
    | Different `CI_ID`s, same project, without `build_folder` | No, the second one waits: both would write into the same files |
    | The same `CI_ID` twice | No, never |

    In Docker, one build runs for every 4 processors of the server.

**A channel is a device, or a part of it, that only one job can use at a time:**

--8<-- "docs/tools/sub-mcp.md:channel-kinds"

**A phase is the state of a channel now:**

--8<-- "docs/tools/sub-mcp.md:phases"

### BOARD_ID of a Test and a Pipeline

**Every `CT_ID` and every `PIPELINE_ID` runs on a `BOARD_ID`.** Without a board it is **`NoBoard`**, for `mock` and for instruments that are connected to no board. The server never guesses a board:

| You start | Where you name the board | Without it |
|---|---|---|
| **A `CT_ID`** as an AI agent | `run_test("CT-UART-002", fixture_mode="hil", board="BD-ESP32")` | `NoBoard` |
| A `CT_ID` in a terminal | `lnxdev-cli run CT-UART-002 -m hil -b BD-ESP32` | `NoBoard` |
| A `CT_ID` with `pytest` | `lnxdev-pytest --fixture-mode hil --board BD-ESP32` | `NoBoard` |
| **A `PIPELINE_ID`** | `device = "BD-ESP32"` in `PL-<name>.toml`. Another board is possible only if `boards` has it | `NoBoard` |
| A GitHub issue | The choice `BOARD_ID` in the CT Request and in the PL Request | `NoBoard` for a test, and for a pipeline its own board |
| A `DV_ID` or `HW_ID` | Nowhere: it reads only files | - |

**Does the test fit the board?** `mcp/pytest/tests.toml` says what a test needs, and names no board. The server compares this with the channels of the board **before the start**:

| Table in `tests.toml` | Meaning | Example |
|---|---|---|
| `[needs_channels]` | The board has a channel that begins so | `"CT-UART-*" = ["IF-TA-UART"]` |
| `[needs_equipments]` | The board has one of these files in `equipments` | `"CT-DIGILENT-*" = ["test_equipments.digilent.toml"]` |
| `[needs_second_board]` | One other board has this, and is reserved too | `"CT-SNIFFER-*" = ["IF-EQ-USB-CDC-WIFI-SNIFFER"]` |

If it does not fit, nothing starts, and the message says which board does:

```text
CT-UART-002 cannot run on NoBoard: NoBoard has no channel IF-TA-UART. Choose the board BD-ESP32.
```

`get_test_list` has the boards that fit in `boards`, and `lnxdev-cli list` shows them too.

**How does a `CD_ID` or a `CT_ID` know its channels? The board has them:**

```mermaid
flowchart LR
    subgraph ID["1. ID with a BOARD_ID"]
        CD["CD-ESP32-001"]
        CT["CT-UART-* with hil <br/> and board BD-ESP32"]
        CT2["CT-DIGILENT-* with hil <br/> and NoBoard"]
    end
    subgraph DEV["2. DEVICE has connections"]
        BD["BD-ESP32 <br/> board"]
        FT["ft2232 <br/> debug probe <br/> of this board"]
        NB["NoBoard <br/> only instruments"]
        DG["digilent <br/> instrument"]
    end
    subgraph CH["3. CHANNELS, made by the server"]
        U["IF-TA-UART-ESP32-..."]
        J["IF-TA-JTAG-ESP32-..."]
        EQ["IF-EQ-SCOPE-DIGILENT-1-... <br/> and 11 more"]
    end
    CD -->|cd_ids| BD
    CT -->|board| BD
    CT2 -->|board| NB
    BD -->|equipments| FT
    NB -->|equipments| DG
    BD ==>|serial| U
    BD ==>|openocd| J
    DG ==>|add_channels| EQ

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class CD,CT,CT2 entry
    class BD,FT,DG,NB target
    class U,J,EQ focus
    style ID fill:#1c7ed611,stroke:#1c7ed6,stroke-width:2px
    style DEV fill:#e6498011,stroke:#e64980,stroke-width:2px
    style CH fill:#f08c0011,stroke:#f08c00,stroke-width:2px
```

!!! info "How to read the picture"
    The text on each line is the setting that leads to the next box:

    | Step | Setting | File |
    |---|---|---|
    | **1. ID to board** | `cd_ids` of a board | `mcp/configs/target_boards.toml` |
    | | The `BOARD_ID` of a `CT_ID` | None: you name it at the start |
    | **2. Device to connection** | `serial`, `openocd`, and `equipments` of a board | `mcp/configs/target_boards.toml` |
    | | `add_channels` and `usb_id` of an instrument | `mcp/configs/test_equipments.<name>.toml` |
    | **3. Connection to channel** | None: the server makes the name, with the USB ID that Linux knows | - |

    Then the Main MCP looks at the phase of these channels, which comes from the [Monitor MCP](monitor.md#monitor-mcp). See also [Channels of CD_ID and CT_ID](../workspace-structure.md#channels-of-cd_id-and-ct_id).

!!! success "In short: `mcp/configs/` knows the channels"
    ```text
    ID  ->  board or instrument  ->  mcp/configs/  ->  channel
    ```

    | Question | The answer is in |
    |---|---|
    | Which board does this `CD_ID` use? | `cd_ids` in `mcp/configs/target_boards.toml` |
    | What does this `CT_ID` need? | `mcp/pytest/tests.toml` |
    | **Which channels does this board have?** | **`mcp/configs/target_boards.toml`** |
    | **Which channel does this instrument have?** | **`mcp/configs/test_equipments.<name>.toml`** |

    So a `CD_ID` and a `CT_ID` never name a channel. **When a cable changes, correct only `mcp/configs/`:** the IDs stay as they are, and get the new channels by themselves.

    **Two IDs can lead to the same channel.** `CD-ESP32-001` belongs to `BD-ESP32`, and you start `CT-UART-*` on `BD-ESP32`: both need its UART and its JTAG. So the test waits until the board is flashed.

!!! warning "`CD_ID` and `CT_ID`: need channel settings"
    A `CD_ID` and a `CT_ID` work on a real device. So the server has to get two things for them:

    | What | Why | Example |
    |---|---|---|
    | **1. The connection** | How does the server reach the board? | UART at `/dev/ttyUSB1`, JTAG through `ft2232` |
    | **2. The channel** | Does another job use it now? | `IF-TA-UART-ESP32-0403:6010-B`: `idle` or `busy` |

    You write the connection, and the server makes the channel from it. Without the connection, there is no channel to check:

    | ID | Needed setting | File |
    |---|---|---|
    | **`CD_ID`** | Its board: `cd_ids` | `mcp/configs/target_boards.toml` |
    | **`CT_ID`**, `hil` | What it needs: `[needs_channels]`, `[needs_equipments]`, `[needs_second_board]` | `mcp/pytest/tests.toml` |
    | **Both** | The connections of this board: `serial` (UART), `openocd` (JTAG), `ssh` | `mcp/configs/target_boards.toml` |
    | Both, only with JTAG | The file for OpenOCD | `mcp/configs/BD-<name>.cfg` |

**Example for `BD-ESP32`**, see also [Channels of CD_ID and CT_ID](../workspace-structure.md#channels-of-cd_id-and-ct_id):

--8<-- "docs/workspace-structure.md:channel-settings"

**Where the channels of a run are kept:**

| When | Where | What |
|---|---|---|
| While it runs | The state of the Main MCP, also after its restart | Which `RUN_ID` has which channel |
| **After the end** | `report.json` of the `RUN_ID`: `Channels` in [`environment`](../specification/result-data-format.md) | The channels that this run has used |

**How the phase changes:**

```mermaid
---
config:
  flowchart:
    curve: basis
---
flowchart LR
    R["Registered <br/> in the settings"] ==> N["new"]
    N ==>|"Sub MCP has taken it, <br/> about 2 s"| I["idle"]
    I ==>|"a job starts"| B["busy"]
    B ==>|"the job has ended"| I
    I -->|"USB is gone"| M["missing"]
    B -->|"USB is gone: <br/> the run fails"| M
    M -->|"USB is back"| N

    classDef entry fill:#868e9622,stroke:#868e96,stroke-width:2px
    classDef idle fill:#2f9e4433,stroke:#2f9e44,stroke-width:4px,font-weight:bold
    classDef busy fill:#e6498033,stroke:#e64980,stroke-width:2px
    classDef new fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef missing fill:#e0313155,stroke:#e03131,stroke-width:3px,stroke-dasharray:5 5
    class R entry
    class I idle
    class B busy
    class N new
    class M missing
```

Only `idle` lets a job start. The usual causes of `missing`, and what to do: [New and Missing](main-mcp.md#new-and-missing).

--8<-- "docs/tools/sub-mcp.md:ci-cd-no-channel"

#### HIL and MOCK Channels

**A real device is `HIL`, a simulated one is `MOCK`.** They are never the same channel, so both run at the same time:

| | **HIL** | **MOCK** |
|---|---|---|
| **What it is** | A real board or instrument | A virtual board, or a test with `mock` |
| **Beginning of the name** | `IF-TA-`, `IF-EQ-` | `IF-MO-` |
| **Can it be `missing`?** | Yes, mostly the USB | Only if the virtual board cannot start, such as without QEMU: it has no cable |
| **How many jobs** | One for each board or instrument | One for each processor of the server |

#### Several Channels in One Device

**The Analog Discovery 2 is many instruments in one.** What works at the same time:

--8<-- "docs/tools/sub-mcp.md:instrument-functions"

### Channel Naming

The name tells what the device is, and whether it is real.

#### Channel Naming Rules

The server makes the name by itself, from the settings and the USB. Nobody has to write it down:

```text
IF - TA - UART - ESP32 - 0403:6010 - B
|    |    |      |       |           |
|    |    |      |       |           6. letter, only if the chip has several channels
|    |    |      |       5. USB ID; for a network its name in ifconfig, such as eth0
|    |    |      4. board without BD-, or the instrument
|    |    3. kind
|    2. HIL or MOCK, and who it belongs to
1. IF: an interface
```

**The second part tells HIL and MOCK apart:**

| Beginning | Mode | Belongs to |
|---|---|---|
| **`IF-TA-`** | **HIL**: real | <b>Ta</b>rget board |
| **`IF-EQ-`** | **HIL**: real | <b>Eq</b>uipment, such as an oscilloscope |
| **`IF-MO-`** | **MOCK**: simulated | <b>Mo</b>ck: a virtual board, or a test with `mock` |

So a HIL and a MOCK job never have an interface in common, and they run at the same time. `lnxdev-cli status` also writes `HIL` or `MOCK` behind each name.

| Part | Values |
|---|---|
| **1. Beginning** | **`IF`**: <b>I</b>nter<b>f</b>ace. CI has no channel, and CD uses those of its board, so there is no other name for them |
| **2. HIL or MOCK** | **`TA`**: <b>Ta</b>rget board. **`EQ`**: <b>Eq</b>uipment. **`MO`**: <b>Mo</b>ck. |
| **3. Kind** | `UART`, `JTAG`, `MAC` (<b>M</b>edia <b>A</b>ccess <b>C</b>ontrol: the network), `USB`, `SPI`, `I2C`, `FIFO`; `FTDI` for a channel that can do several. Only simulated: `MDIO`, `GPIO`, `NETWORK` |
| **4. Name** | Of the board without `BD-`, of the instrument, or the `CT_ID` of a test with `mock` |
| **5. USB ID** | Only of a real one. While its cable is gone, it is missing in the name too |
| **6. Letter** | `A` to `D`, only if the chip has several channels, such as an FT2232 |

**You can leave out the USB ID:** `lnxdev-cli use IF-TA-UART-ESP32 <command>` finds the same channel. If two channels have this name, the error shows the full names. A new kind of channel gets its rule in this section first.

#### Channel Naming Examples

--8<-- "docs/tools/sub-mcp.md:channel-names"

## Run Lifecycle

<br/>

**From the request to the stored result.** Here the IDs and the channels meet:

```mermaid
flowchart LR
    A["1. REQUEST <br/> AI agent, issue, <br/> or command"] ==> B["2. RUN_ID <br/> new with <br/> each start"]
    B ==> C{"3. CHANNELS <br/> all idle?"}
    C -->|"one is missing"| E["ERROR <br/> with the reason"]
    C -->|"one is busy"| Q["QUEUE <br/> with the <br/> predicted start"]
    Q --> C
    C ==>|yes| D["4. RUNS <br/> channels: busy"]
    D ==> F[("5. RESULT <br/> channels: idle")]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef wrong fill:#e0313133,stroke:#e03131,stroke-width:2px
    class A entry
    class B,D focus
    class C,Q mcp
    class F result
    class E wrong
```

Steps 1 and 2 are in [Request and RUN_ID](#request-and-run_id), 3 in [Channel Check](#channel-check-queue-and-lock), 4 in [Execution](#execution-and-status), and 5 in [Result](#store-and-query-the-result).

#### RUN_ID: From the Start to the Result

**The `RUN_ID` connects all other IDs.** Each start makes a new one, and it keeps what ran, on which board, who asked, and what came out:

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    subgraph ASK["WHO ASKS"]
        I["ISSUE_ID"]
        A["AI agent, <br/> or a command"]
    end
    subgraph WHAT["WHAT RUNS"]
        P["PIPELINE_ID"]
        C["CI_ID, CD_ID"]
        T["CT_ID, DV_ID"]
    end
    subgraph WHERE["WHERE"]
        B["BOARD_ID <br/> with its HW_ID"]
    end
    R["RUN_ID <br/> 20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Debug-001 <br/> new with each start"]
    I & A --> R
    P & C & T --> R
    B --> R
    R ==> F[("Folder of the job <br/> report, logs, <br/> commit of each CI_ID")]
    F -->|"failed, analyzed"| G["BUG_ID"] --> X["PATCH_ID"]
    X -->|"the same test again"| N["Next RUN_ID <br/> proves the patch"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class I,A entry
    class P,C,T,B mcp
    class R,N focus
    class F,G,X result
    style ASK fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style WHAT fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style WHERE fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **RUN_ID** | One start. All repetitions belong to it, and a pipeline has one for all its `CI_ID`s, `CD_ID`s, and `CT_ID`s |
    | Left | Is defined once, and named by the run |
    | **Right** | Comes from the run: a `BUG_ID` names the `RUN_ID` in which it was found, and a `PATCH_ID` the one that has proved it |

#### Four Concurrent Runs

A run **occupies its channels** from its start to its end. The time goes to the right, and the color is the run:

![Four runs above, and below them which run uses each channel over the time](../imgs/timing_channels.svg)

!!! note "Planned: two runs share one Digilent"
    Each function of the Analog Discovery 2 has its own channel, but a second run still waits for the whole instrument, because only one program can open it. **Planned:** the Equipment MCP opens it for all. Then one run can use the wave generator while another one uses the logic analyzer.

| What you see | Why |
|---|---|
| **Three runs at the same time** | `PL-ESP32-CI-CD-CT-MULTI-Full-001`, `PL-Sim_Linux-CD-CT-UART-Boot-001`, and `CT-DIGILENT-005` have **no channel and no build folder in common** |
| **Two functions at the same time** | `CT-DIGILENT-005` makes a signal with the wave generator, and measures it with the oscilloscope. They are two channels of **one instrument**, `IF-EQ-WAVE-DIGILENT-1` and `IF-EQ-SCOPE-DIGILENT-1`, and one job has the whole instrument: see above |
| **`PL-ESP32-CT-MULTI-Check-001` waits** | It needs `IF-TA-UART-ESP32` and `IF-TA-JTAG-ESP32`, which `PL-ESP32-CI-CD-CT-MULTI-Full-001` uses. It has its `RUN_ID` already, and starts by itself when both are `idle` |
| CI and CD are not in the lower part | CI has no channel, and CD takes those of its board: the ID itself is reserved, with the source and the board. The board stays reserved for the whole run |

#### Request and RUN_ID

**Everybody asks the Main MCP**, and gets the `RUN_ID` at once:

| Who asks | How | Turn |
|---|---|---|
| **AI agent** | `run_pipeline`, `run_test`, `build_project`, `delegate_work` | First come, first served |
| **GitHub issue** | `lnxdev-mcp-issues` brings it | First come, first served |
| **Command** | `lnxdev-cli run` | [Last](device-locks.md#commands-come-last) |

#### Channel Check, Queue, and Lock

The Main MCP knows all channels of the job **before** it starts, and looks at their phases:

| Phase of its channels | What the Main MCP does |
|---|---|
| **All `idle`** | Reserves **all of them in one step**, so two jobs never get the same one: that is the [lock](device-locks.md) |
| **One is `busy`** | The job waits in the [queue](queue-management.md#queue-of-the-main-mcp), with its predicted start |
| **One is `new`** | The job waits a moment |
| **One is `missing`** | [`error: <job> cannot start. Reason: ...`](main-mcp.md#errors-before-the-start) |

#### Execution and Status

1. The phase of its channels is **`busy`**, and the Sub MCPs report it to the Main MCP.
2. The steps run one after another. `get_mcp_status` and `lnxdev-cli status` show the `RUN_ID`, the step, and the probable end.
3. At the end all channels are **`idle`** again, also after a failure, and the next job in the queue starts.

#### Store and Query the Result

!!! info "`RUN_ID`: names the tools and result folder"
    `RUN_ID` is also the name of the folder in `result/`, for example `20260115-100000-CT-UART-001`. So `report_bug` and `update_patch` take it too. Only `ask_local_llm` and `collect_logs` have no folder, because they run no test: their report is `result/<BOARD_ID>/reports/<RUN_ID>.txt`.

!!! warning "Test results: only the starting agent can ask with a tool"
    `get_test_result` and the others know the jobs of their own connection. After a new connection, or for the job of another agent, look with `get_job_results`, or into the folder.

A tool that starts work returns its **`RUN_ID`** at once. Use the same one everywhere:

| Start it with | Ask with this `run_id` | Stop it with |
|---|---|---|
| `run_test` | `get_test_result` | `stop_test` |
| `run_pipeline` | `get_pipeline_result` | `stop_pipeline` |
| `build_project` | `get_build_status` | - |
| `delegate_work` | `get_delegated_work`, `get_local_llm_report` | - |
| `ask_local_llm`, `collect_logs` | `get_local_llm_result`, `get_local_llm_report` | - |

??? example "Failed test: follow its patch with all IDs"
    | Step | Call | IDs |
    |---|---|---|
    | 1. Test the board | `run_test(test_id="CT-UART-001")` | `CT_ID`, then a new `RUN_ID` |
    | 2. Has it failed? | `get_test_result(run_id="<RUN_ID>")` | `RUN_ID` |
    | 3. Is it known? | `get_bugs(test_id="CT-UART-001")` | `CT_ID`, `BUG_ID` |
    | 4. Record the problem after the analysis | `report_bug(run_id="<RUN_ID>", test_ids=["CT-UART-001"], ...)` | `RUN_ID`, then a new `BUG_ID` |
    | 5. Recommend a change | `propose_patch(bug_id="<BUG_ID>", ...)` | `BUG_ID`, then a new `PATCH_ID` |
    | 6. After [your approval](../code-modification/patch-management.md#approve-a-patch): apply it | `apply_patch(patch_id="<PATCH_ID>")` | `PATCH_ID` |
    | 7. Build, flash, and test again | `run_pipeline(pipeline="<PIPELINE_ID>")` | `PIPELINE_ID`, then a new `RUN_ID` |
    | 8. The test has passed | `update_patch(patch_id="<PATCH_ID>", state="verified", run_id="<RUN_ID>")` | `PATCH_ID`, `RUN_ID` |

!!! success "Next"
    How the name of an ID is built: [ID Structure](../id-structure.md). Who waits, and how long: [Queue Management](queue-management.md).
