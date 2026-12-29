# IDs in the MCP

<br/>

!!! abstract "IDs in the MCP"
    What each **ID** means, where it is used, and which tool takes it. How the name of an ID is built is in [ID Structure](../id-structure.md).
    [All tools](overview.md#list-of-mcp-tools) · [Sub MCPs](sub-mcp.md) · [Pipeline Runner](pipeline-runner.md)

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

## Each ID and Where It Is Used

<br/>

The first two letters say what it is. All abbreviations are in [What the Letters Stand For](../id-structure.md#what-the-letters-stand-for):

| ID | Short for | What it is | Where it is used |
|---|---|---|---|
| **PIPELINE_ID** (`PL-`) | **P**ipe**l**ine | Several steps in a fixed order: build, flash, test | Pipeline Runner, `lnxdev-cli run`, the form PL Request, [Pipeline Results](../tests/pipeline-results.md) |
| **CI_ID** (`CI-`) | **C**ontinuous **I**ntegration | Builds and verifies one source | Build MCP, Docker MCP, steps of a pipeline, [CI/CD Results](../tests/ci-cd-results.md) |
| **CD_ID** (`CD-`) | **C**ontinuous **D**eployment | Brings the build of a `CI_ID` onto one board | Pipeline Runner, steps of a pipeline, [CI/CD Results](../tests/ci-cd-results.md) |
| **CT_ID** (`CT-`) | **C**ontinuous **T**esting | One test of a whole board, `mock` or `hil` | Target Board MCP, steps of a pipeline, the form CT Request, [CT Results](../tests/ct-results.md) |
| **DV_ID** (`DV-`) | **D**esign **V**erification | One check of a design, without a board | The same tools as a `CT_ID`, [Hardware Results](../tests/hardware-results.md) |
| **BOARD_ID** (`BD-`) | **B**oar**d** | One whole board, real or virtual | `devices.toml`, the locks, the Target Board MCP, and the folder `result/<BOARD_ID>/` |
| **HW_ID** (`HW-`) | **H**ard**w**are design | One version of a design in a board | `hw_ids.toml`, the form HW Request, `result/<BOARD_ID>/hw/` |
| **RUN_ID** | - (begins with its time) | One job that was started. It begins with its time | Every status, every result, `get_job_log`, and the folder of the job |
| **BUG_ID** (`BG-`) | **B**u**g** | One problem, after its analysis | Patch MCP, the form PT Request, [Bug Management](../code-modification/bug-management.md) |
| **PATCH_ID** (`PT-`) | **P**a**t**ch | One change that repairs a `BUG_ID` | Patch MCP, the form PT Request, the commit message, [Patch Results](../tests/patch-results.md) |
| **ISSUE_ID** | - (the number of GitHub) | The number of a GitHub issue | GitHub MCP, and the result of the job that it has asked for |

!!! info "Is a job free to start?"
    An ID never tells that. It depends on the devices that the job needs, see [Status, Channel, and Phase](sub-mcp.md#status-channel-and-phase).

## Which Tool Takes Which ID

<br/>

### From the Board to Its Checks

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

### All IDs and Their Tools

Find the ID in the first column, and the tool that takes it beside it:

| ID | Short for | MCP | Give it to | In the field | You find it with |
|---|---|---|---|---|---|
| **PIPELINE_ID** (`PL-`) | **P**ipe**l**ine | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work` | `pipeline` | `get_pipelines` |
| **BOARD_ID** (`BD-`) | **B**oar**d** | Main, Target Board, Debug, Profiling | `lock_device`, `unlock_device`, `flash_firmware`, `reset_target`, `read_uart_log`, `write_uart`, `run_gdb`, `get_kernel_log`, ... | `device` | `get_devices` |
| |  | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work`: another board than the one of the pipeline | `board` | `get_devices` |
| **CI_ID** (`CI-`) | **C**ontinuous **I**ntegration | Build | `build_project` | `pipeline` | `get_pipelines` |
| |  | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work` | `pipeline` | `get_pipelines` |
| **CD_ID** (`CD-`) | **C**ontinuous **D**eployment | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work` | `pipeline` | `get_pipelines` |
| **CT_ID** (`CT-`), **DV_ID** (`DV-`) | **C**ontinuous **T**esting; **D**esign **V**erification | Target Board | `run_test` | `test_id` | `get_test_list` |
| |  | Patch | `get_bugs`, `report_bug` | `test_id`, `test_ids` | `get_test_list` |
| **RUN_ID** | - (begins with its time) | All that start work | `get_test_result`, `get_pipeline_result`, ..., `report_bug`, `update_patch` | `run_id` | The start returns it; later `get_job_results`. `get_job_log` reads the files of the job |
| **BUG_ID** (`BG-`) | **B**u**g** | Patch | `propose_patch` | `bug_id` | `get_bugs` |
| **PATCH_ID** (`PT-`) | **P**a**t**ch | Patch | `apply_patch`, `update_patch` | `patch_id` | `get_bugs` |
| **ISSUE_ID** | - (the number of GitHub) | GitHub MCP | Its own tools | Number of the issue | `list_issues` |
| |  | Main | `lock_device`, `unlock_device`: reserve an issue before you analyze it, as `issue-104` | `device` | `get_job_results`: `issue` |
| |  | Patch | `report_bug`: the issue that has asked for the test | `issue` | GitHub |
| **HW_ID** (`HW-`) | **H**ard**w**are design | Target Board | `run_test`: all `DV_ID`s of this design. Else the server finds it from the `DV_ID`, or from the board | `test_id` | `get_devices`: `hw_ids` |

!!! info "An instrument is no BOARD_ID"
    Instruments such as an oscilloscope have a name in the settings too, and tools take it in the same field `device`. Only boards have a `BOARD_ID`, with their own folder in `result/`.

## RUN_ID: From the Start to the Result

<br/>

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
    R["RUN_ID <br/> 20260115-100000-PL-ESP32 <br/> new with each start"]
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

### Ask With the RUN_ID

A tool that starts work returns its **`RUN_ID`** at once. Use the same one everywhere:

| Start it with | Ask with this `run_id` | Stop it with |
|---|---|---|
| `run_test` | `get_test_result` | `stop_test` |
| `run_pipeline` | `get_pipeline_result` | `stop_pipeline` |
| `build_project` | `get_build_status` | - |
| `delegate_work` | `get_delegated_work`, `get_local_llm_report` | - |
| `ask_local_llm`, `collect_logs` | `get_local_llm_result`, `get_local_llm_report` | - |

!!! info "One ID for the tools and the folder"
    `RUN_ID` is also the name of the folder in `result/`, for example `20260115-100000-CT-UART-001`. So `report_bug` and `update_patch` take it too. Only `ask_local_llm` and `collect_logs` have no folder, because they run no test: their report is `result/<BOARD_ID>/reports/<RUN_ID>.txt`.

!!! warning "Only the agent that has started it can ask with a tool"
    `get_test_result` and the others know the jobs of their own connection. After a new connection, or for the job of another agent, look with `get_job_results`, or into the folder.

## An Example

<br/>

| Step | Call | IDs |
|---|---|---|
| 1. Test the board | `run_test(test_id="CT-UART-001")` | `CT_ID`, then a new `RUN_ID` |
| 2. Has it failed? | `get_test_result(run_id="<RUN_ID>")` | `RUN_ID` |
| 3. Is it known? | `get_bugs(test_id="CT-UART-001")` | `CT_ID`, `BUG_ID` |
| 4. Record the problem after the analysis | `report_bug(run_id="<RUN_ID>", test_ids=["CT-UART-001"], ...)` | `RUN_ID`, then a new `BUG_ID` |
| 5. Recommend a change | `propose_patch(bug_id="<BUG_ID>", ...)` | `BUG_ID`, then a new `PATCH_ID` |
| 6. After your approval with `lnxdev-cli patch approve`: apply it | `apply_patch(patch_id="<PATCH_ID>")` | `PATCH_ID` |
| 7. Build, flash, and test again | `run_pipeline(pipeline="<PIPELINE_ID>")` | `PIPELINE_ID`, then a new `RUN_ID` |
| 8. The test has passed | `update_patch(patch_id="<PATCH_ID>", state="verified", run_id="<RUN_ID>")` | `PATCH_ID`, `RUN_ID` |

!!! success "Next"
    Read what each ID means in [ID Structure](../id-structure.md), or how a problem becomes a [bug](../code-modification/bug-management.md) and a [patch](../code-modification/patch-management.md).
