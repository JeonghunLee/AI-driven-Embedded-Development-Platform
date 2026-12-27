# Main MCP

<br/>

!!! abstract "Main MCP"
    The **Master**: it knows the status of every board and instrument, and gives each one to only one job at a time. It always runs, also while no agent is connected.
    [Sub MCP](sub-mcp.md) · [System Architecture](../index.md#main-mcp)

## What Is the Main MCP

<br/>

The Main MCP is the **control center** of the server. It knows which boards and instruments are in use and what runs now, and it decides who may start. It does not build, flash, or test: the [Pipeline Runner](pipeline.md) and the [Sub MCPs](sub-mcp.md) do that.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    IN["Pipeline, test, <br/> or AI agent"]
    subgraph Main["MAIN MCP: Master"]
        STATUS["STATUS <br/> who uses which board <br/> and instrument"]
        LINE@{ shape: das, label: "WAITING LINE <br/> first come, first served" }
        STAT["LATEST RESULTS <br/> time estimate"]
    end
    PR["PIPELINE RUNNER"]
    SUB["SUB MCP <br/> single job"]
    IN --> STATUS
    STATUS -->|in use| LINE
    LINE -->|free: the first one| STATUS
    STATUS ==>|1. free: go| PR
    STATUS -->|2. free: single job| SUB
    STAT -->|time left| STATUS

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    class IN entry
    class STATUS,LINE,PR focus
    class STAT,SUB mcp
    style Main fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

### Why Use a Main MCP

<br/>

| Reason | Without it |
|---|---|
| **One user for each board** | Two agents flash the same board, and both results are wrong |
| **One place for the status** | Every agent has to ask every part what is free |
| No duplicate runs | The same pipeline runs twice at the same time |
| Time estimate | Nobody knows when a run ends |
| Always on | What is in use is forgotten when an agent disconnects |

### Tools

<br/>

| Tool | Purpose |
|---|---|
| **`get_mcp_status`** | Which Sub MCPs are free, used by a pipeline, or have an error, and who waits for them |
| **`get_job_status`** | What runs now: the current step, how long already, and how long it still takes |
| **`get_job_results`** | The latest results of all pipelines, no matter who started them |
| `get_devices` | The devices and who uses them |
| `get_usb_adapters` | What is connected to the USB: FTDI chips, Digilent devices, and UART adapters. It opens nothing |
| `lock_device`, `unlock_device` | Reserve a device for your own work, see [Device Locks](device-locks.md) |
| `get_system_info` | OS, CPU, memory, and disk of the server |

!!! abstract "Status `pipeline`"
    When a pipeline starts, **every Sub MCP that it uses gets the status `pipeline`** and names the pipeline, the run, and the step, until the run ends. This includes the adapter that the board is connected through, because it is the same hardware. All others stay `idle`.
    A **test** is not a pipeline: with `hil`, its board and instruments show `busy`. With `mock`, it uses no device, so it is only in the first lines of the output.

!!! example "The pipeline `hello` on the virtual board `sim-1`"
    A part of the output of `lnxdev-main_mcp status`:

    ```text
    Sub MCPs:
      pipeline  Build MCP
                used by pipeline/hello in ~/workspace/project-main, run-001 of 3, test.print, running for 5 s, usually 8 s, about 3 s left, all runs about 18 s
      pipeline  Target Board MCP sim-1
                used by pipeline/hello in ~/workspace/project-main, run-001 of 3, test.print, running for 5 s, usually 8 s, about 3 s left, all runs about 18 s
      idle      Target Board MCP Sim-ESP32
      idle      Local LLM MCP
    ```

    | On the screen | Meaning |
    |---|---|
    | **`pipeline`** | The status of this Sub MCP |
    | `pipeline/hello in ...` | Which pipeline, and the folder of its project |
    | `run-001 of 3`, `test.print` | The run, and the step that runs now |
    | **`about 3 s left`** | The rest of this run. It is shown only after 5 earlier runs that passed, see [Time Estimates](#time-estimates) |
    | `all runs about 18 s` | The rest of all runs that were started together |

In a terminal, `lnxdev-main_mcp status` shows the same status, and [`lnxdev-main_mcp use`](device-locks.md#use-from-a-terminal) reserves a device for a command. How to find all programs and read their status is in [Find Them](../workspace.md#find-them).

### Available Now

<br/>

| Part | Today | Planned |
|---|---|---|
| **Service** | `lnxdev-main_mcp` always runs; `systemd` is its watchdog | - |
| **[Status](#one-place-for-every-status)** | Every board, instrument, pipeline, and test in use; it survives a restart | - |
| **[Status of all Sub MCPs](#the-main-mcp-knows-every-sub-mcp)** | Who uses them, who waits, what is missing, is the process alive, and which single job runs | - |
| **[Waiting line](#who-gets-a-device)** | Pipelines, tests, and the Sub Agent wait for a device in the order in which they came; the start of the next one is estimated | - |
| [Time estimate](#time-estimates) | How long a run already lasts, and how long it still takes, from at least 5 earlier runs | - |
| Local LLM | The only [queue for jobs](local-llm.md), `fifo` or `priority` | - |
| [One agent for each project](#one-agent-for-each-project) | A rule for the agents | Checked by the Main MCP |
| **[Monitor MCP](#monitor-mcp)** | Checks the Sub MCPs, tools, cables, and runs all the time | - |

!!! abstract "Status, waiting line, and queue"
    | Term | Meaning |
    |---|---|
    | **Status** | Who uses a device now: `idle`, `pipeline`, `busy`, or `error` |
    | **Waiting line** | The jobs that wait until the status of a device is `idle` again |
    | **Queue** | Jobs that all go to the same worker, one after another. Only the local LLM has one |

!!! question "Why is there no queue for every Sub MCP?"
    A single job, such as reading a register, takes a moment, so nobody has to stand in line for it. What takes long is a pipeline or a repeated test, and it does not wait for a Sub MCP but for a **board**. So the line is at the device. The local LLM is different: one answer can take a minute, and all agents share one model.

    A board gets a queue [only if it is needed](#queue-only-if-needed).

## Remote Access

<br/>

--8<-- "docs/index.md:diagram-remote-access"

--8<-- "README.md:transport"

### How Agents Connect

--8<-- "README.md:agents-connect"

### One Agent for Each Project

--8<-- "README.md:one-agent"

## Status and Waiting Line

<br/>

!!! warning "The status is the most important part"
    Everything else depends on it. If the status is wrong, two jobs use the same board, and nobody can trust the results:

    | The status is used for | Without a correct status |
    |---|---|
    | **Give a device to one job** | Two jobs flash the same board. A test then fails although the firmware is good |
    | **Plan the work** | An agent waits for a busy board, although another one is free |
    | **Order of the waiting jobs** | Nobody knows who is next |
    | Time estimate | Nobody knows when the board is free |
    | Find a missing cable or tool | It looks like an error of the firmware |

    So every job must register at the Main MCP **before** it touches a device, also a command in a terminal: `lnxdev-main_mcp use`.

### The Main MCP Knows Every Sub MCP

**The Main MCP must know the status of all Sub MCPs.** An agent asks only the Main MCP, never a Sub MCP. What the Main MCP does not know, nobody sees:

```mermaid
flowchart LR
    AG["AI Agent"] -->|"one question: <br/> get_mcp_status"| MAIN["MAIN MCP <br/> status of <br/> all Sub MCPs"]
    MAIN --- B["Build MCP"]
    MAIN --- P["Profiling MCP"]
    MAIN --- T["Target Board MCP <br/> one for each board"]
    MAIN --- D["Debug MCP"]
    MAIN --- E["Equipment MCP <br/> one for each instrument"]
    MAIN --- L["Local LLM MCP"]
    MAIN --- G["Monitor MCP <br/> checks the others"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class AG entry
    class MAIN focus
    class B,P,T,D,E,L,G mcp
```

| What the Main MCP should know | Today | Planned |
|---|---|---|
| **Who uses it** | **Yes**: the pipeline with its run and step, or the agent that has reserved the board or the instrument | - |
| **Who waits, and for how long** | **Yes**, for boards and instruments | - |
| **Is a tool or a cable missing?** | **Yes**, as `error`. The [Monitor MCP](#monitor-mcp) also checks it all the time and writes down when it was missing | - |
| **Is its process alive?** | **Yes**, as `process`: `not started`, `running for 3 min`, or `no sign of life for 8 s`, and how often it was started again. After a crash, or after 30 seconds without a sign of life, the Main MCP starts it again | - |
| **Which single job runs in it?** | **Yes**, as `jobs`, for example `gdb, running for 3 s`. It runs in the process of the board, but the Debug MCP is `busy` too | - |
| **Does a run make no progress?** | **Yes**, as `stalled`, from the [Monitor MCP](#monitor-mcp) | - |

!!! info "`not started` is normal"
    A Sub MCP starts with its first job, and the one of a board when the board is reserved. Without work there is no process. Only the name of a job is shown, never its text or its files.

!!! warning "`idle` does not mean that the board answers"
    It means that nobody uses it, and that nothing is known to be missing. Only a test tells whether the firmware runs.

The [GitHub MCP](github-mcp.md) is not in this list: it is a server of GitHub, and the agent uses it directly.

### One Place for Every Status

--8<-- "README.md:status-place"

### What Agents See

--8<-- "README.md:agents-sub-status"

### Who Gets a Device

--8<-- "README.md:scheduler"

### Queue Only If Needed

**The boards and instruments have no queue, because they do not need one.** The status and the waiting line are enough. A queue is added only when there is so much work that they are not enough any more. Without this need, it is not used.

| | Has a queue? | Why |
|---|---|---|
| **[Local LLM](local-llm.md)** | **Yes** | All agents share one model, and one answer takes long. So many jobs really wait |
| Boards and instruments | No | Few jobs wait at the same time, and the waiting line keeps their order |
| Other Sub MCPs | No | A single job takes only a moment |

!!! question "When would a board need one?"
    - Jobs often end because their waiting time is over.
    - Several jobs wait for the same board most of the time; `lnxdev-main_mcp status` shows them as `waiting 1.`, `waiting 2.`
    - Agents have to stay connected only to wait.

    Then the queue of the local LLM is the example: an order (`fifo` or `priority`), a limit, and a job number, so that the agent can go on with other work. The status still decides whether the board is free.

### What a Lock Is

--8<-- "README.md:no-device-lock"

### No Deadlock

--8<-- "README.md:no-deadlock"

### Time Estimates

--8<-- "README.md:time-estimates"

## Pipelines and Single Jobs

<br/>

### Two Ways of Working

--8<-- "README.md:two-ways"

### What a Pipeline Is

--8<-- "README.md:pipeline-macro"

## Monitor and Watchdog

<br/>

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    WD["WATCHDOG <br/> systemd"]
    MAIN["MAIN MCP"]
    MON["MONITOR MCP <br/> a Sub MCP"]
    subgraph Checked["Checked"]
        SUB["Other Sub MCPs"]
        RUN["Pipeline runs"]
        DEV["Devices, cables"]
    end
    WD -->|restart when dead| MAIN
    MAIN -->|start, restart| MON
    MAIN -->|restart when dead| SUB
    MON -->|check| RUN & DEV
    MON -->|check| SUB
    MON -->|report| MAIN

    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class WD,MON focus
    class MAIN,SUB,RUN mcp
    class DEV target
    style Checked fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

### Monitor MCP

--8<-- "README.md:monitor-mcp"

!!! example "Screen: a serial port was missing for 10 seconds"
    A part of `lnxdev-main_mcp status`, after the port is back. It was tried with a pretended port, not with a real cable:

    ```text
    Sub MCPs:
      idle      Target Board MCP Board-X
                event 2026-12-27 09:12:37 /dev/ttyUSB0 does not exist. Is the cable connected?
                event 2026-12-27 09:12:47 works again
      idle      Monitor MCP
                process running for 27 s
    ```

    | On the screen | Meaning |
    |---|---|
    | **`idle`** | Now all is well |
    | **`event`** | What happened before. Without the Monitor MCP, nobody would know why a test has failed at this time |
    | `process running for ...` | The Monitor MCP is alive |

    All events are also in `~/workspace/mcp/sub_mcp/monitor/log.txt`.

### Watchdog

--8<-- "README.md:watchdog"

## Results

<br/>

--8<-- "docs/index.md:diagram-results"

### Folder of a Job

--8<-- "README.md:result-folder"

### What People Read

--8<-- "README.md:result-forms"

### What Is Never Published

--8<-- "README.md:result-safety"

!!! success "Next"
    See who does the single jobs in [Sub MCP](sub-mcp.md).
