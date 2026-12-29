# Queue Management

<br/>

!!! abstract "Queue Management"
    How jobs wait: for a **board or an instrument** in a waiting line, and for the **local LLM** in a queue. The Main MCP keeps both.
    [Role and Status](main-mcp.md) · [Device Locks](device-locks.md) · [Local LLM](local-llm.md#queue-and-reports)

```mermaid
flowchart LR
    JOB["New job"] --> Q{"What does <br/> it need?"}
    Q -->|a device| W["WAITING LINE <br/> of this device"]
    Q -->|the local LLM| L["QUEUE <br/> fifo or priority"]
    Q -->|neither| R["Starts at once"]
    W -->|free| R2["Starts"]
    L -->|its turn| R2

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class JOB,Q entry
    class W,L focus
    class R,R2 result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Waiting line** | The job itself waits until the device is free. It stays connected, and the order is first come, first served. Only [commands](device-locks.md#commands-come-last) are always behind agents and issues |
    | **Queue** | The job is handed over and gets a number. The agent does something else and asks for the result later |
    | Starts at once | A test with `mock` disturbs nobody. A build needs its [project](device-locks.md#what-is-reserved), which has the same waiting line as a device |

## Who Gets a Device

<br/>

--8<-- "README.md:scheduler"

[How a command makes room](device-locks.md#commands-come-last)

#### Everything a Job Needs

<br/>

--8<-- "README.md:job-needs"

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **List of the job** | Made from the settings of the pipeline or test. A project that only a script knows is reserved later, before its build |
    | **Is all of it free?** | Looking and giving are one step, so nobody comes in between |
    | **Keeps nothing** | A job in the line holds no board. If only a part is free, others can use this part meanwhile |
    | **Which RUN_ID** | The answer names the run that is in the way. Its logs are in the folder with this name |

## Queue Only If Needed

<br/>

**The boards and instruments have no queue, because they do not need one.** The status and the waiting line are enough. A queue is added only when there is so much work that they are not enough any more. Without this need, it is not used.

| | Has a queue? | Why |
|---|---|---|
| **[Local LLM](local-llm.md)** | **Yes** | All agents share one model, and one answer takes long. So many jobs really wait |
| Boards and instruments | No | Few jobs wait at the same time, and the waiting line keeps their order |
| Other Sub MCPs | No | A single job takes only a moment |

??? question "When would a board need one?"
    - Jobs often end because their waiting time is over.
    - Several jobs wait for the same board most of the time; `lnxdev-cli status` shows them as `waiting 1.`, `waiting 2.`
    - Agents have to stay connected only to wait.

    Then the queue of the local LLM is the example: an order (`fifo` or `priority`), a limit, and a `RUN_ID`, so that the agent can go on with other work. The status still decides whether the board is free.

## No Deadlock

<br/>

--8<-- "README.md:no-deadlock"

## Time Estimates

<br/>

--8<-- "README.md:time-estimates"

!!! success "Next"
    See what a lock covers in [Device Locks](device-locks.md), and who checks the jobs in [Monitor](monitor.md).
