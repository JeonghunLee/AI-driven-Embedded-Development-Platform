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
| **[Status of all Sub MCPs](#the-main-mcp-knows-every-sub-mcp)** | Who uses them, who waits, and what is missing | Is the process alive, which single job runs, and Git |
| **[Waiting line](#who-gets-a-device)** | Pipelines, tests, and the Sub Agent wait for a device in the order in which they came; the start of the next one is estimated | - |
| [Queue for the devices](#queue-for-the-devices) | Not needed yet: the status and the waiting line are enough | **Yes**, when there are many jobs |
| [Time estimate](#time-estimates) | How long a run already lasts, and how long it still takes, from at least 5 earlier runs | - |
| Local LLM | The only [queue for jobs](local-llm.md), `fifo` or `priority` | - |
| [One agent for each project](#one-agent-for-each-project) | A rule for the agents | Checked by the Main MCP |
| [Monitor MCP](#monitor-mcp) | The Main MCP starts dead Sub MCPs again; missing tools and cables are shown | A Sub MCP of its own |

!!! abstract "Status, waiting line, and queue"
    | Term | Meaning |
    |---|---|
    | **Status** | Who uses a device now: `idle`, `pipeline`, `busy`, or `error` |
    | **Waiting line** | The jobs that wait until the status of a device is `idle` again |
    | **Queue** | Jobs that all go to the same worker, one after another. Only the local LLM has one |

!!! question "Why is there no queue for every Sub MCP?"
    A single job, such as reading a register, takes a moment, so nobody has to stand in line for it. What takes long is a pipeline or a repeated test, and it does not wait for a Sub MCP but for a **board**. So the line is at the device. The local LLM is different: one answer can take a minute, and all agents share one model.

    With many jobs, the line is no longer enough. Then a [queue for the devices](#queue-for-the-devices) is **planned**.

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
    MAIN -.-|planned| G["Git MCP"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef planned fill:#86868633,stroke:#868686,stroke-width:2px,stroke-dasharray:5 5
    class AG entry
    class MAIN focus
    class B,P,T,D,E,L mcp
    class G planned
```

| What the Main MCP should know | Today | Planned |
|---|---|---|
| **Who uses it** | **Yes**: the pipeline with its run and step, or the agent that has reserved the board or the instrument | - |
| **Who waits, and for how long** | **Yes**, for boards and instruments | - |
| **Is a tool or a cable missing?** | **Yes**, as `error`. It is checked when somebody asks | Checked all the time, by the [Monitor MCP](#monitor-mcp) |
| Is its process alive? | It is started again after a crash, or after 30 seconds without a sign of life. The status does not show this, only the log | Shown in the status |
| Which single job runs in it? | Only that the board is `busy`, or the number of jobs. A single `run_gdb` shows the board as `busy`, but not the Debug MCP | Each Sub MCP reports its job itself |
| Git MCP | No, the local LLM does its work | With a status of its own |

!!! warning "`idle` does not mean that the board answers"
    It means that nobody uses it, and that nothing is known to be missing. Only a test tells whether the firmware runs.

The [GitHub MCP](github-mcp.md) is not in this list: it is a server of GitHub, and the agent uses it directly.

### One Place for Every Status

--8<-- "README.md:status-place"

### What Agents See

--8<-- "README.md:agents-sub-status"

### Who Gets a Device

--8<-- "README.md:scheduler"

### Queue for the Devices

**Planned.** Today, the status and the waiting line are enough, because few jobs wait at the same time. When there is more work, for example with many boards, agents, and tests at night, the Main MCP gets a queue:

```mermaid
flowchart LR
    J["Many jobs <br/> agents, cron, <br/> GitHub issues"] --> Q["QUEUE, planned <br/> saves the jobs, <br/> with priority"]
    Q -->|next job| ST["STATUS <br/> of the device <br/> idle?"]
    ST -->|yes| RUN["Pipeline or test"]
    ST -.->|no: stays in the queue| Q
    RUN -->|status idle again| ST

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef planned fill:#7048e833,stroke:#7048e8,stroke-width:2px,stroke-dasharray:5 5
    class J entry
    class Q planned
    class ST focus
    class RUN result
```

| | Waiting line, today | Queue, planned |
|---|---|---|
| **Who waits** | The program itself: it must keep running | The job is saved, and the agent can disconnect |
| **After a restart of the server** | The waiting jobs are lost | The jobs are still there |
| Order | First come, first served | Also with priority, for example a short test before a long one |
| Time limit | It gives up after `--wait`, or one hour with `delegate_work` | It waits until it is its turn |
| Who starts the job | The program that waits | The Main MCP |

!!! example "The local LLM already works like this"
    The [local LLM](local-llm.md) is the model for this plan. All agents share **one** Ollama, and one answer takes long, so it has had a queue from the start. A board that many jobs want is the same case:

    | | Local LLM, today | Boards and instruments, planned |
    |---|---|---|
    | **What is shared** | One model | One board |
    | **Order** | `queue = "fifo"` or `"priority"`: high, normal, low | The same |
    | **Too many jobs** | `queue_limit = 3`: a new job is refused, and the agent does the work itself | A limit as well, but nobody else can do the work of a board |
    | **Agent meanwhile** | Gets a job number at once, works on, and collects the answer later | The same |
    | See the jobs | `get_local_llm_jobs` | In `lnxdev-main_mcp status` |
    | When the agent disconnects | Its jobs end | **New:** the jobs are saved and go on |

!!! info "The queue does not replace the status"
    A queue only knows the **order** of the jobs. Whether the board is free is still decided by the status. So the status comes first, and the queue is built on it.

!!! question "When is it time for the queue?"
    - Jobs often end because their waiting time is over.
    - Several jobs wait for the same board most of the time; `lnxdev-main_mcp status` shows them as `waiting 1.`, `waiting 2.`
    - Agents have to stay connected only to wait.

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
    MON["MONITOR MCP <br/> a Sub MCP, planned"]
    subgraph Checked["Checked"]
        SUB["Other Sub MCPs"]
        RUN["Pipeline runs"]
        DEV["Devices, cables"]
    end
    WD -->|restart when dead| MAIN & MON
    MON -->|check| RUN & DEV
    MON -->|check, restart| SUB
    MON -->|status| MAIN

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
