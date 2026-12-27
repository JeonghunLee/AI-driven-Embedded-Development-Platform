# IDs in the MCP

<br/>

!!! abstract "IDs in the MCP"
    Which MCP works with which ID, which tool takes it, and which tool returns it. What each ID means and how its name is built is in [ID Structure](../ids.md).
    [All tools](overview.md#list-of-mcp-tools) · [Sub MCPs](sub-mcp.md) · [Pipeline Runner](pipeline.md)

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
        S["lnxdev-agent_mcp <br/> all tools"] -->|local <br/> socket| M["lnxdev-main_mcp <br/> BOARD_ID, JOB_ID"]
    end
    SSH -->|STDIO| S
    M --> BU["Build MCP <br/> CI_ID"]
    M --> TB["Target Board MCP <br/> BOARD_ID, CT_ID, DV_ID"]
    M --> PR["Pipeline Runner <br/> PIPELINE_ID, CI_ID, CD_ID, <br/> BUG_ID, PATCH_ID"]
    M --> DE["Debug, Profiling MCP <br/> BOARD_ID"]
    M --> LL["Local LLM MCP <br/> PIPELINE_ID"]
    SSH -->|STDIO| G["GitHub MCP <br/> ISSUE_ID"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class A,SSH,S entry
    class BU,TB,PR,DE,LL,G mcp
    class M focus
    style MM fill:#f08c0011,stroke:#f08c00,stroke-width:3px
```

!!! info "What the picture shows"
    | In the picture | Meaning |
    |---|---|
    | **Main MCP** | Knows every board (`BOARD_ID`) and who uses it, and the results of all jobs (`JOB_ID`) |
    | **SSH**, then **STDIO** | The agent runs on another PC. It starts `ssh`, which starts the program on the server and passes its input and output on. An agent on the server itself needs no SSH |
    | `lnxdev-agent_mcp` | The part of the Main MCP that speaks STDIO, one for each agent. It has all tools |
    | `lnxdev-main_mcp` | The part that all agents share, so everybody sees the same status |
    | **The others** | Each one works only with the IDs of its own job |
    | **GitHub MCP** | A second connection of the agent, so the Main MCP does not see its calls |

## Which Tool Takes Which ID

<br/>

| ID | MCP | Give it to | In the field | You find it with |
|---|---|---|---|---|
| **BOARD_ID** | Main, Target Board, Debug, Profiling | `lock_device`, `unlock_device`, `flash_firmware`, `reset_target`, `read_uart_log`, `write_uart`, `run_gdb`, `get_kernel_log`, ... | `device` | `get_devices` |
| | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work`: another board than the one of the pipeline | `board` | `get_devices` |
| **CI_ID** | Build | `build_project` | `pipeline` | `get_pipelines` |
| **CI_ID**, **CD_ID**, **PIPELINE_ID** | Pipeline Runner, Local LLM | `run_pipeline`, `delegate_work` | `pipeline` | `get_pipelines` |
| **CT_ID**, **DV_ID** | Target Board | `run_test` | `test_id` | `get_test_list` |
| | Pipeline Runner | `get_bugs`, `report_bug` | `test_id`, `test_ids` | `get_test_list` |
| **JOB_ID** | Pipeline Runner | `report_bug`, `update_patch` | `job_id` | `get_job_results` |
| **BUG_ID** | Pipeline Runner | `propose_patch` | `bug_id` | `get_bugs` |
| **PATCH_ID** | Pipeline Runner | `update_patch` | `patch_id` | `get_bugs` |
| **ISSUE_ID** | GitHub MCP | Its own tools | Number of the issue | `list_issues` |
| | Pipeline Runner | `report_bug`: the issue that has asked for the test | `issue` | GitHub |
| **HW_ID** | Main | No tool takes it. The server finds it from the `DV_ID`, or from the board | - | `get_devices`: `hw_ids` |

!!! info "An instrument is no BOARD_ID"
    Instruments such as an oscilloscope have a name in the settings too, and tools take it in the same field `device`. Only boards have a `BOARD_ID`, with their own folder in `result/`.

## Numbers That Are No JOB_ID

<br/>

A tool that starts work in the background returns a **short number**, so that the agent can ask for the result. It is only valid in this connection:

| Started with | Number | Ask with |
|---|---|---|
| `run_test` | `job_id`: 1, 2, ... | `get_test_result`, `stop_test` |
| `run_pipeline` | `run_id`: 1, 2, ... | `get_pipeline_result`, `stop_pipeline` |
| `build_project` | `build_id`: 1, 2, ... | `get_build_status` |
| `delegate_work` | `job_id`: 1, 2, ... | `get_delegated_work` |
| `ask_local_llm`, `collect_logs` | `job_id`: 1, 2, ... | `get_local_llm_result` |

!!! warning "Do not give this number to report_bug"
    | | Short number | JOB_ID |
    |---|---|---|
    | Example | `1` | `20260115-100000-hello` |
    | **Valid** | Until the agent disconnects | As long as the results are kept |
    | Valid for | This agent | All agents and people |
    | **Use it for** | The result of work that you have just started | `report_bug`, `update_patch`, and the folder in `result/` |

    `get_job_results` shows the `JOB_ID` of every finished job. It is also the name of the result folder.

## An Example

<br/>

| Step | Call | IDs |
|---|---|---|
| 1. Test the board | `run_test(test_id="CT-UART-001")` | `CT_ID` |
| 2. It has failed: find the job | `get_job_results()` | `JOB_ID`, `BOARD_ID` |
| 3. Is it known? | `get_bugs(test_id="CT-UART-001")` | `CT_ID`, `BUG_ID` |
| 4. Record the problem after the analysis | `report_bug(job_id="<JOB_ID>", test_ids=["CT-UART-001"], ...)` | `JOB_ID`, then a new `BUG_ID` |
| 5. Recommend a change | `propose_patch(bug_id="<BUG_ID>", ...)` | `BUG_ID`, then a new `PATCH_ID` |
| 6. After the approval: build, flash, and test again | `run_pipeline(pipeline="<PIPELINE_ID>")` | `PIPELINE_ID`, then a new `JOB_ID` |
| 7. The test has passed | `update_patch(patch_id="<PATCH_ID>", state="verified", job_id="<JOB_ID>")` | `PATCH_ID`, `JOB_ID` |

!!! success "Next"
    Read what each ID means in [ID Structure](../ids.md), or how a problem becomes a [bug](../code-modification/bug.md) and a [patch](../code-modification/patch.md).
