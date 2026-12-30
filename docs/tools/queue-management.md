# Queue Management

<br/>

!!! abstract "Queue Management"
    How jobs wait. There are **two queues**: the one of the **Main MCP** for boards, instruments, and all other channels, and the one of the **local LLM**.
    [Main MCP](main-mcp.md) · [Sub MCP](sub-mcp.md) · [MCP ID & Channel Management](mcp-id-channel-management.md) · [Device Locks](device-locks.md) · [Local LLM MCP](local-llm.md)

```mermaid
flowchart LR
    JOB["New job <br/> RUN_ID, IDs, channels"] --> X{"Is the phase of <br/> one missing?"}
    X -->|yes| E["ERROR <br/> not started"]
    X -->|no| Q{"Is the phase of <br/> one busy?"}
    Q -->|no| R["Starts"]
    Q -->|yes| W["QUEUE OF THE MAIN MCP <br/> the waiting line, <br/> with the predicted start"]
    W -->|all are idle| R
    JOB -->|a text for the model| L["QUEUE OF THE LOCAL LLM <br/> fifo or priority"]
    L -->|its turn| R2["The model works"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef wrong fill:#e0313133,stroke:#e03131,stroke-width:2px
    class JOB,X,Q entry
    class W,L focus
    class R,R2 result
    class E wrong
```

!!! info "How to read the picture"
    | In the picture | Meaning | More |
    |---|---|---|
    | **New job** | A pipeline, a `CI_ID`, a `CD_ID`, or a test. It says in advance what it needs | [Everything a Job Needs](#everything-a-job-needs) |
    | **Error** | A cable or a compiler is missing, so waiting would not help | [Errors Before the Start](main-mcp.md#errors-before-the-start) |
    | **Queue of the Main MCP** | The job waits until **all** its channels are free: first come, first served. Only [commands](device-locks.md#commands-come-last) are always behind agents and issues. `lock_device` does not wait, and `run_pipeline` needs its lock | [Queue of the Main MCP](#queue-of-the-main-mcp) |
    | **Queue of the local LLM** | The job is handed over and gets a number. The agent does something else, and asks for the result later | [Queue of the Local LLM](#queue-of-the-local-llm) |
    | Starts | It starts at once when all its channels are free. Two jobs [without a common channel](mcp-id-channel-management.md#four-concurrent-runs) run at the same time | [Who Gets a Device](#who-gets-a-device) |

## Queue of the Main MCP

<br/>

**The [Main MCP](main-mcp.md) has a queue of its own: its waiting line.** Every job that needs a [channel](sub-mcp.md#status-channel-and-phase) in use waits here, for a board, an instrument, a build, or a project. It is one line for the whole server, and **everybody asks the Main MCP**. There is no other way to a device:

```mermaid
flowchart LR
    A["AI AGENT <br/> Claude Code, Codex"]
    I["GITHUB ISSUE"]
    L["LOCAL LLM MCP <br/> work of delegate_work"]
    C["CLI MCP <br/> commands in a terminal"]
    M["MAIN MCP <br/> every status, channel, <br/> phase, and RUN_ID"]
    W["ITS QUEUE <br/> agents and issues first, <br/> commands last"]
    S["SUB MCPs <br/> Build, Target Board, <br/> Equipment, ..."]
    A & I & L & C ==>|"asks for its channels"| M
    M -->|in use| W -->|free| M
    M ==>|"gives them: used, busy"| S

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class A,I,L,C entry
    class M focus
    class W mcp
    class S target
```

| Who asks | How | Place in the queue |
|---|---|---|
| **AI agent** | The [MCP tools](main-mcp.md#tools), such as `run_pipeline` | First come, first served |
| **GitHub issue** | A [label](github-issue-driven-workflow.md) such as `PIPELINE_ID:PL-ESP32-CI-CD-CT-MULTI-Debug-001` | The same as an agent |
| **[Local LLM MCP](sub-mcp.md#local-llm-mcp)** | The work that an agent gave it with `delegate_work` | The same as an agent |
| **[CLI MCP](sub-mcp.md#cli-mcp)** | `lnxdev-cli run`, `lnxdev-cli use` | [Behind all others](device-locks.md#commands-come-last), and `run` stops when one of them needs its channels |

Each of them learns the exact reason from the Main MCP:

| | In use: **waiting** | Missing: **error** |
|---|---|---|
| **AI agent**, **Local LLM MCP** | `get_mcp_status`, field `queue` | The call fails at once, with the reason |
| **GitHub issue** | A [waiting message](github-issue-driven-workflow.md#the-server-is-busy) with the channel, the `RUN_ID`, and the start | An error message, and the label `test:error` |
| **CLI MCP** | A [table in the terminal](device-locks.md#commands-come-last) with the channel, the `RUN_ID`, and the start | The reason, and the exit code `2` |

In short:

| | Queue of the Main MCP |
|---|---|
| **Who waits** | Pipelines, a `CI_ID`, a `CD_ID`, tests, GitHub issues, and commands |
| **For what** | Until **all** channels of the job are free |
| **Order** | First come, first served; [commands last](device-locks.md#commands-come-last) |
| **What it knows** | The [`RUN_ID`, the IDs, the channels, and the start](#what-the-queue-knows) of each job |
| **Where to see it** | `get_mcp_status`, entry `Main MCP`, field `queue`; in a terminal `lnxdev-cli status` |

### Who Gets a Device

--8<-- "README.md:scheduler"

[How a command makes room](device-locks.md#commands-come-last)

### Everything a Job Needs

--8<-- "README.md:job-needs"

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **List of the job** | Made from the settings of the pipeline or test. A project that only a script knows is reserved later, before its build |
    | **Is all of it free?** | Looking and giving are one step, so nobody comes in between |
    | **Keeps nothing** | A job in the line holds no board. If only a part is free, others can use this part meanwhile |
    | **Which RUN_ID** | The answer names the run that is in the way. Its logs are in the folder with this name |

### What the Queue Knows

Each waiting job is one entry, with its `RUN_ID`, all IDs that it will use, and all channels that it needs. So the Main MCP can tell **when it starts**:

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    subgraph ENTRY["ONE ENTRY OF THE QUEUE"]
        R["RUN_ID <br/> which job"]
        I["IDs <br/> PL, CI, CD, CT, BD: <br/> what it runs, and where"]
        C["Channels <br/> IF-: <br/> what it needs"]
    end
    U["Phase: busy <br/> which RUN_ID has <br/> which channel"]
    T["Time estimate <br/> of each job"]
    M["MAIN MCP <br/> goes through <br/> the queue in order"]
    P["PREDICTION <br/> start and latency <br/> of each job"]
    R & I & C --> M
    U & T --> M
    M ==> P

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class R,I,C entry
    class U,T mcp
    class M focus
    class P result
    style ENTRY fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
```

An AI agent reads it as `queue` in the entry `Main MCP` of `get_mcp_status`. These are all fields:

| Field | What it says | Example |
|---|---|---|
| **`place`** | Its place in the line. 1 is the next one | `2` |
| **`run_id`** | The **[`RUN_ID`](mcp-id-channel-management.md#run_id-from-the-start-to-the-result)** of the job. It is empty for a command or an agent that has not started a run yet | `20260115-100006-PL-ESP32-CT-MULTI-Check-001` |
| **`ids`** | **All [IDs](mcp-id-channel-management.md#id-definitions) that it will use**: the `PIPELINE_ID`, `CI_ID`, `CD_ID`, or `CT_ID`, and the `BOARD_ID` | `PL-ESP32-CI-CD-CT-MULTI-Full-001`, `CI-ESP32-001`, `CD-ESP32-001`, `BD-ESP32` |
| **`channels`** | **All [channels](sub-mcp.md#status-channel-and-phase) that it needs**, also those that are free now. A `CI_ID` needs none; a `CD_ID` and a `CT_ID` need those of their board and instruments. How their names are made: [rules](mcp-id-channel-management.md#channel-naming) | `IF-TA-UART-ESP32-0403:6010-B` |
| **`waits_for`** | The channels that are in use, each with the `RUN_ID` that has it | `IF-TA-UART-ESP32-0403:6010-B, used by RUN_ID 20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Full-001` |
| `behind` | The jobs before it in the line that need one of its channels | `1. claude: PL-ESP32-CI-CD-CT-MULTI-Debug-001` |
| `job` | Who asks, and for what | `codex: PL-ESP32-CT-MULTI-Check-001` |
| `waited_seconds` | How long it waits already | `5` |
| **`starts_in_seconds`** | **When it probably starts** | `60` |
| **`latency_seconds`** | **From its request to its start**: the time that it has waited, and the time until it starts | `65` |
| `usual_seconds` | How long it usually runs then, see [Time Estimates](#time-estimates) | `100` |

### How the Start Is Predicted

The Main MCP goes through the line from the first to the last job:

| Step | What the Main MCP does |
|---|---|
| **1** | For each channel in use: how long does the job that has it still take? |
| **2** | The first job in the line starts when **the last one of its channels** is free |
| **3** | Its channels are then used for its usual time |
| **4** | The same for the next job. One without a common channel does not wait for the others |

!!! example "Board queue: two jobs wait for the same board"
    `PL-ESP32-CI-CD-CT-MULTI-Full-001` still takes 60 s. `PL-ESP32-CT-MULTI-Check-001` came 5 s ago, and usually takes 100 s. Then comes `PL-ESP32-CI-CD-CT-MULTI-Debug-001`.

    | Job | Starts in | Latency |
    |---|---|---|
    | 1. `PL-ESP32-CT-MULTI-Check-001` | 60 s | 5 + 60 = **65 s** |
    | 2. `PL-ESP32-CI-CD-CT-MULTI-Debug-001`, asked just now | 60 + 100 = 160 s | **160 s** |

!!! note "Time estimate: no guess with fewer than 5 passed runs"
    A job with fewer than 5 passed runs has no [time estimate](#time-estimates): its `usual_seconds` is `null`. Its own start can still be known, but not that of the jobs behind it: theirs is `null`, and the terminal says `not known`. When the job before takes longer than usual, the prediction is `0` seconds, and the text says `at any moment`. A waiting job that will repeat its run counts as one run, because the queue does not know how often.

The channels over the time, with a waiting job, are in [Four Runs at the Same Time](mcp-id-channel-management.md#four-concurrent-runs). In a terminal, `lnxdev-cli status` shows the same:

```text
Queue, the next job first:
  1. codex: PL-ESP32-CT-MULTI-Check-001, RUN_ID 20260115-100006-PL-ESP32-CT-MULTI-Check-001
     IDs        PL-ESP32-CT-MULTI-Check-001, BD-ESP32
     channels   IF-TA-JTAG-ESP32-0403:6010-A, IF-TA-UART-ESP32-0403:6010-B
     - waits for  IF-TA-JTAG-ESP32-0403:6010-A, used by RUN_ID 20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Full-001
     - waits for  IF-TA-UART-ESP32-0403:6010-B, used by RUN_ID 20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Full-001
     starts     in about 1 min, latency 1 min 5 s; waiting for 5 s
```

### No Deadlock

--8<-- "README.md:no-deadlock"

### Time Estimates

--8<-- "README.md:time-estimates"

## Queue of the Local LLM

<br/>

!!! note "Local LLM queue: a pipeline does not wait for the model"
    `delegate_work` runs a pipeline. The Local LLM MCP [asks the Main MCP for its channels](sub-mcp.md#local-llm-mcp), like every agent: it waits in the queue of the **Main MCP** for its channels. Only the text that the model writes about it waits in the queue of the **local LLM**.

**The [local LLM](local-llm.md) has a second queue, only for the model.** All agents share one model, and one answer can take a minute:

| | Queue of the local LLM |
|---|---|
| **Who waits** | Requests of the agents: summaries, analysis of logs, drafts |
| **For what** | Until the model has finished the request before |
| **Order** | `fifo` or `priority`, the setting [`queue`](local-llm.md#settings) |
| **When it is long** | With `queue_limit` jobs waiting, the call fails at once, and the agent does the task itself |
| **Where to see it** | `get_local_llm_jobs`, see [Queue and Reports](local-llm.md#queue-and-reports) |

## Which MCP Has a Queue

<br/>

??? question "Board queue: when would a board need its own queue?"
    - Jobs often end because their waiting time is over.
    - Several jobs wait for the same board most of the time; `lnxdev-cli status` shows them under `Queue`.
    - Agents have to stay connected only to wait.

    Then the queue of the local LLM is the example: an order, a limit, and a `RUN_ID`, so that the agent can go on with other work.

**Only two of them.** A single board, instrument, or Sub MCP has no queue of its own; the queue of the Main MCP is for all of them:

| | Queue | Order | A job in it |
|---|---|---|---|
| **[Main MCP](main-mcp.md#status-and-waiting-line)** | **One waiting line for all channels** | First come, first served; [commands last](device-locks.md#commands-come-last) | Stays connected until it starts |
| **[Local LLM MCP](local-llm.md#queue-and-reports)** | **One queue for the model** | `fifo` or `priority` | Is handed over; the agent goes on |
| [Target Board MCP](sub-mcp.md#target-board-mcp), [Equipment MCP](sub-mcp.md#equipment-mcp) | None | - | Waits in the line of the Main MCP |
| [Build MCP](sub-mcp.md#build-mcp), [Docker MCP](sub-mcp.md#docker-mcp) | None | - | Waits in the line of the Main MCP for its `CI_ID` and its project |
| [Other Sub MCPs](sub-mcp.md#the-sub-mcps) | None | - | A single job takes only a moment |

!!! abstract "Where to read more"
    | Question | Page |
    |---|---|
    | Which channels does my pipeline need? | [Channels of a Pipeline](pipeline-runner.md#channels-of-a-pipeline) |
    | Which channels has this server, and in which phase? | [Status and Waiting Line](main-mcp.md#status-and-waiting-line) |
    | What do status, channel, and phase mean? | [Status, Channel, and Phase](sub-mcp.md#status-channel-and-phase) |
    | What is reserved, and for how long? | [What Needs a Lock](device-locks.md#what-needs-a-lock) |

!!! success "Next"
    See what a lock covers in [Device Locks](device-locks.md), and who checks the jobs in [Monitor](monitor.md).
