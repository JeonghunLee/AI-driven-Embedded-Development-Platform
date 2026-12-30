# Monitor

<br/>

!!! abstract "Monitor"
    Two parts look after the server all the time: the **Monitor MCP**, a [Sub MCP](sub-mcp.md), finds other Sub MCPs that are dead, missing cables, and runs that make no progress; the **watchdog** starts the Main MCP again.
    [Role and Status](main-mcp.md) · [Queue Management](queue-management.md) · [Sub MCP](sub-mcp.md)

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
        DEV["Channels: <br/> USB, cables"]
    end
    WD -->|restart when dead| MAIN
    MAIN -->|start, restart| MON
    MAIN -->|restart when dead| SUB
    MON -->|check| RUN & DEV
    MON -->|check| SUB
    MON -->|"channels, phases, <br/> events"| MAIN

    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class WD,MON focus
    class MAIN,SUB,RUN mcp
    class DEV target
    style Checked fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Watchdog** | `systemd` of Linux. It starts the Main MCP again if it is dead |
    | **Monitor MCP** | A Sub MCP that only looks and reports. It never opens a UART or an instrument, and never ends a run |
    | Checked | Each Sub MCP and each channel (cable) every second, tools and runs every 10 seconds, and the local LLM every minute ([you can change it](#change-the-times)): does Ollama answer, is the model installed, and [does the GPU calculate it](local-llm.md#check-gpu) |

## Monitor MCP

<br/>

!!! info "Monitor MCP: is a Sub MCP"
    | | Monitor MCP | Other Sub MCPs |
    |---|---|---|
    | **Started by** | The Main MCP, together with itself | The Main MCP, with their first job |
    | **Runs** | Always, as the process `lnxdev-sub_mcp_monitor` | While they are used. The Docker MCP also runs always |
    | **Does** | Checks the others and reports to the Main MCP | Jobs, such as a build or a measurement |
    | Takes jobs of an agent | No | Yes |

--8<-- "README.md:monitor-mcp"

### Change the Times

!!! note "Times of the Monitor MCP: two are fixed"
    Each Sub MCP is checked **every second**, and is dead after **30 seconds** without a sign of life.

In `~/workspace/mcp/configs/server.toml`. A missing line uses the default, and a change needs no restart:

<!-- --8<-- [start:monitor-settings] -->
| Key | Default | Allowed | Meaning |
|---|---|---|---|
| `check_seconds` | `10` | 1 to 60 | Between two checks of tools and runs |
| `llm_seconds` | `60` | 10 to 3600 | Between two checks of the local LLM |
| `output_seconds` | `10` | 1 to 600 | How often a step reports when it has last printed something |
| **`stalled_seconds`** | `1800` | 60 to 86400 | So long in one step is `stalled`, when the usual time is not known: fewer than 5 earlier runs |
| `shortest_stalled_seconds` | `60` | 10 to 86400 | A run is never called `stalled` before |
<!-- --8<-- [end:monitor-settings] -->

!!! info "Dead Sub MCP: what happens to its programs"
    | Program | What the Main MCP does |
    |---|---|
    | **Builds, simulations, and profilers** that it has started | Ends them, also what they have started themselves. Nothing keeps a device or writes into a folder any more |
    | **OpenOCD** | Leaves it alone: it finishes what it writes and then ends by itself. Half a firmware would stop the board |
    | Its request | Is not repeated if it can change a board, an instrument, or a build: the agent gets an error. Only a question to the local LLM is asked once more |
    | The lock | Stays with the agent that has it |

    The same is true if the **Main MCP** itself ends: a job that it can have started is not done twice. Look at the state of the board, and start the job again yourself.

```toml
[monitor]
stalled_seconds = 600   # for new tests, with fewer than 5 earlier runs: tell me after 10 minutes, not 30
```

??? example "Screen: a serial port was missing for 10 seconds"
    A part of `lnxdev-cli status`, after the port is back. It was tried with a pretended port, not with a real cable:

    ```text
    Sub MCPs:
      idle      Target Board MCP BD-X
                event     2026-12-27 09:12:37 /dev/ttyUSB0 does not exist. Is the cable connected?
                event     2026-12-27 09:12:47 works again
      idle      Monitor MCP
                process   running for 27 s
    ```

    | On the screen | Meaning |
    |---|---|
    | **`idle`** | Now all is well |
    | **`event`** | What happened before. Without the Monitor MCP, nobody would know why a test has failed at this time |
    | `process running for ...` | The Monitor MCP is alive |

    The events are also in `~/workspace/mcp/sub_mcp/monitor/log.txt`. Above 1 MB it becomes `log.old.txt`, so only the latest 2 MB are kept.

## Watchdog

<br/>

--8<-- "README.md:watchdog"

!!! success "Next"
    How a finding appears in the status: [The Main MCP Knows Every Sub MCP](main-mcp.md#the-main-mcp-knows-every-sub-mcp).
