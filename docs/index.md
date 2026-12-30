# System Architecture

<br/>

!!! abstract "System Architecture"
    An introduction, the whole system in one picture, and then each area in a picture of its own.
    [Development Workflow](development-workflow.md) · [Main MCP](tools/main-mcp.md) · [Sub MCP](tools/sub-mcp.md) · [Pipeline Plan](pipeline-plan.md)

## Introduction

<br/>

!!! tip "Project: its purpose"
    **AI agents develop embedded systems on a remote Linux server, through SSH.**

    | Where | What is there |
    |---|---|
    | **Your PC (Host)** | The AI agent, Claude Code or Codex, and VS Code |
    | **SSH** | The only way to the server, so it can be next to you or far away |
    | **The Linux server** | Boards, instruments, Linux tools, the source of the board, and all results |

    WSL on the same PC is only a stand-in for a server, to try and to develop this project. The agents use SSH there too.

The **AI-driven Embedded Development Platform** is a Linux server that gives AI agents boards, instruments, and pipelines over [MCP](tools/overview.md). It is the **upgrade of AI-driven-CI-CT**: the same tests, now on a server that several AI agents share.

??? note "Project name: the earlier name"
    Until v0.18.0 this project was called *MCP-based Linux Development Server*. Links to its repository, its files, and its releases still work. Links to a single issue and to the old site do not: put the new name into the address.

#### First: AI-driven-CI-CT

<br/>

[AI-driven-CI-CT](https://jeonghunlee.github.io/AI-driven-CI-CT/) is a **test framework for embedded software**. Every test has a **[CT_ID](id-structure.md)**, such as `CT-UART-001`, and runs in one of two modes: `mock` without hardware, or `hil` with real hardware.

```mermaid
flowchart LR
    VS["VS Code"] --> RUN["Tests with a CT_ID <br/> mock or hil"]
    AI["AI Agent <br/> local MCP"] --> RUN
    GH["GitHub <br/> issue, self-hosted runner"] --> RUN
    RUN --> RES["Report <br/> with MkDocs"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class VS,AI,GH entry
    class RES result
    class RUN focus
```

It tells **whether** a test passes. Two needs were left open: many agents that share the same boards, and the search for the **cause** of a failure.

#### The Upgrade: This Project

<br/>

This server takes over the tests, with the same names, and adds what is around them:

| | AI-driven-CI-CT | This project |
|---|---|---|
| **What it is** | The tests and their framework | The server that runs them for AI agents |
| Runs on | A PC with Windows, Linux, or macOS, or a runner | One Linux development server, always on |
| Used by | A person, an agent, or a GitHub workflow | Several agents at the same time, which share boards: the [status](tools/device-locks.md) says who uses one, and the others wait in line |
| Steps | Tests | Build, deploy, flash, tests, and checks after a failure, in a [pipeline](tools/pipeline-runner.md) |
| **Who corrects the code** | A person, or an agent on the same PC | **The AI agent, with the approval of the user**: a failure becomes a `BUG_ID`, and its fix a `PATCH_ID`. After the change, CI/CD/CT runs again. The [settings](code-modification/patch-management.md#options) can allow patches without a question |
| **Start from outside** | A GitHub issue, on a self-hosted runner | **A [GitHub issue](tools/github-issue-driven-workflow.md) starts the work on this server**: a test, a pipeline, CI/CD, the checks of a design, or the test of a patch, also many times, and the result comes back as a comment |
| Tools | Interfaces, instruments, and fixtures | The same, and [Test Tools](test-framework/test-tools.md) such as GDB and `tcpdump`, and [Profilers](test-framework/profilers.md) |
| Result | Pass or fail, with a report | Also how likely a failure is, and what points to its cause |

See [Pytest](pytest-framework.md) for all tests that came from there.

Two ways lead to the same tests.

**1. Change the source, then CI/CD/CT**

```mermaid
flowchart LR
    PLAN["AI Agent <br/> proposes a change"] --> ASK["USER <br/> APPROVES"] --> EDIT["AI Agent <br/> changes the source"] --> CT["CI / CD / CT <br/> build, flash, test"] -->|passed| DONE["Review, <br/> merge"]
    CT -.->|"failed: next change"| PLAN

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class PLAN,EDIT,CT entry
    class DONE result
    class ASK focus
```

!!! info "Agent changes: what the picture shows"
    The AI agent proposes a change and waits for the **approval of the user**. Then it changes the source, and the [pipeline](tools/pipeline-runner.md) builds it (CI), flashes it (CD), and tests it (CT).
    After a failure, the agent reads the errors and warnings and proposes the next change, which needs a new approval. For a failure, the change is a `PATCH_ID`, see [Code Modification](code-modification.md).

**2. A request from outside, with a GitHub issue**

```mermaid
flowchart LR
    ISSUE["GITHUB ISSUE <br/> from anywhere"] --> LABEL["OWNER: by itself <br/> others: maintainer <br/> label test:start"] --> SERVER["This server <br/> finds the label"] --> RUN["CT, CI/CD, or pipeline <br/> once or many times"] --> COMMENT["Result <br/> in the issue"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class LABEL,SERVER,RUN entry
    class COMMENT result
    class ISSUE focus
```

!!! info "GitHub issues: what the picture shows"
    Nobody has to log in to the server. Fill in one of the [five forms](tools/github-issue-driven-workflow.md#five-forms) of a GitHub issue. A request of the owner starts by itself; for all others, a maintainer adds the label `test:start`. Then the server runs it and answers in the same issue. The source is not changed.

!!! warning "User approval: the user decides"
    **Source:** an agent changes the source of the project only after the user has approved this change. One approval is for one change, not for the next one. For patches (`PATCH_ID`), the [settings](code-modification/patch-management.md#options) can allow it without a question.

    **Real hardware:** an agent asks the user before it changes a real board. An issue can use real hardware only if `hil` is allowed in the settings of the server.

Give AI agents such as **Claude Code** and **Codex** controlled access to a Linux development server over **MCP**. The agents give commands and analyze; a **Sub Agent**, the local LLM Ollama, does the easy work. A **virtual QEMU board** makes all of this work without hardware.

```mermaid
flowchart LR
    AGENT["AI Agent <br/> Claude Code / Codex"] -->|command| SSH["SSH <br/> to the server"] -->|STDIO| MCP["MAIN MCP"]
    MCP --> LLM["Sub Agent <br/> Local LLM, queue"]
    LLM --> CI["CI / CD / CT <br/> build, flash, test"]
    LLM --> GIT["Git <br/> commit, push"]
    LLM --> LOGS["Logs <br/> UART, /proc, /sys"]
    CI & GIT & LOGS --> REPORT["Report"]
    REPORT -.->|through SSH, <br/> analysis| AGENT

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class AGENT,SSH entry
    class LLM,CI,GIT,LOGS result
    class MCP,REPORT focus
```

!!! note "Real boards: current state"
    Real boards support locks, UART, and SSH, and with [OpenOCD](development/serial-gdb-crash.md#openocd) also flash, reset, registers, GDB, and the crash dump of a Cortex-M. An ESP32 [without a debug probe](tools/esp32.md#an-esp32-s3-without-a-debug-probe) is flashed and reset through its UART. With a [real ESP32](tools/esp32.md#status), flash, reset, registers, a breakpoint with GDB, and firmware profiling passed. The crash dump was not tried with a real Cortex-M yet.

| Area | Role |
|---|---|
| MCP server | Runs on Linux and serves the agents with STDIO, through SSH |
| Device locks | Give one agent at a time exclusive use of a board or instrument |
| Virtual board | Runs firmware for a Cortex-M3 or an ESP32, or a small ARM64 Linux, in QEMU, with flash, reset, and UART |
| Crash analysis | Reports the fault type, its cause, and the instruction that failed |
| Serial and GDB | Connect to real and virtual boards |
| Profiling | Shows where firmware and Linux processes spend their time |
| Pipeline | Builds, deploys, flashes, and tests one step after another, with or without MCP, and reports errors and warnings |
| Local LLM | Runs pipelines, collects logs, commits, and writes pull requests on command of an agent |

#### More Than a Self-Hosted Runner

<br/>

A self-hosted runner of GitHub Actions runs fixed steps on a computer with boards and reports pass or fail. This server is made for what comes after that: **finding out why**.

| | Self-hosted runner | This server |
|---|---|---|
| Result | Pass or fail, and a log | Also the cause: errors and warnings, crash analysis, profiles |
| After a failure | The job ends | `on_failure` measures at once, and the agent can keep the board and debug it with GDB |
| Next step | Fixed in the workflow | The agent decides from the result |
| Rare failures | One run for each start | Repeats only the tests, and tells how likely the failure is |
| Linux tools | What the workflow has written down | `perf`, Valgrind, `strace`, GDB, `tcpdump`, `/proc`, see [Test Tools](test-framework/test-tools.md) and [Profilers](test-framework/profilers.md) |
| Boards | One job for each runner | Several agents and commands share them with [locks](tools/device-locks.md) |

#### Where to Start

<br/>

| Goal | Documentation |
|---|---|
| Install Claude Code or Codex | [AI Agent Setup](ai-agent-setup.md) |
| **Install the server and connect an agent** | [Linux Server Setup](linux-server-setup.md) |
| Install the programs of the tests | [Tool Installation](tool-installation.md) |
| Let the server work with GitHub issues, results, and Docker Hub | [GitHub and Docker Setup](github-docker-setup.md) |
| Give each AI agent a role | [Roles of the AI Agents](ai-agent-setup.md#roles-of-the-ai-agents) |
| Create the folders for projects, tools, and results | [Workspace Structure](workspace-structure.md), then [Environment Verification](environment-verification.md) |
| Find your way in the source code | [Source Structure](source-structure.md) |
| See every tool | [MCP Overview](tools/overview.md) |
| See which tool takes which ID | [MCP ID & Channel Management](tools/mcp-id-channel-management.md) |
| Share boards between agents | [Device Locks](tools/device-locks.md) |
| Run firmware without hardware | [Virtual Board](tools/virtual-board.md) |
| Use a serial port or GDB | [Serial, GDB, and Crash Analysis](development/serial-gdb-crash.md) |
| Stop a board at a line of its source, yourself | [VS Code Debugging](vs-code-debugging.md) |
| **Test a board, and find out why a test fails** | [Test Automation](test-automation.md) |
| Find out why firmware crashed | [Crash Analysis](development/serial-gdb-crash.md#crash-analysis) |
| Find slow code | [Profilers](test-framework/profilers.md) |
| Build, flash, and test in one go | [Pipeline Runner](tools/pipeline-runner.md) |
| Repeat tests from a GitHub issue | [GitHub Issue-driven Workflow](tools/github-issue-driven-workflow.md) |
| **See how work reaches the board** | [Target Board](target-boards.md) |
| Hand work to a local LLM | [Local LLM MCP](tools/local-llm.md) |
| Know what works today, and what comes next | [Development](development/overview.md) |
| Understand the parts | [Main MCP](tools/main-mcp.md), [Sub MCP](tools/sub-mcp.md), [Pipeline Plan](pipeline-plan.md) |


## Overall Architecture

<br/>

The local LLM and all MCP servers run on the **Linux development server**; the AI agents are remote and reach it **only through SSH**. The **Main MCP** (Master) decides what runs. Most of the work is a **pipeline**, which runs without MCP. Single jobs go to the **Sub MCPs** (Slaves).

!!! info "System limits: the whole system"
    What works today, with its limits, is listed in [Main MCP](tools/main-mcp.md#available-now) and [Sub MCP](tools/sub-mcp.md#the-sub-mcps).

--8<-- "README.md:architecture"

| Color | Area |
|---|---|
| Blue | [AI agents](#remote-access) and the [local LLM](#local-llm) |
| **Orange** | [Main MCP](#main-mcp), [Pipeline Runner](#pipeline-runner), [Sub MCPs](#sub-mcp), and [monitoring](#monitoring) |
| Teal | Linux native tools |
| Purple | [Test interface and test equipment](#target-and-test-equipment) |
| Pink | [Boards](#target-and-test-equipment), virtual and real |
| Green | [Results](#results) |

## Architecture by Area

The same system, one area at a time.

### Remote Access

<br/>

<!-- --8<-- [start:diagram-remote-access] -->
```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    subgraph Agent["Remote AI Agent"]
        A1["Claude Code"]
        A2["Codex"]
    end
    W1["SSH"]
    subgraph MM["MAIN MCP: Master"]
        CON["lnxdev-agent_mcp <br/> STDIO, one for each agent"]
        MAIN["lnxdev-main_mcp <br/> status, channels, <br/> and phases"]
    end
    A1 & A2 --> W1
    W1 <-->|STDIO| CON
    CON <-->|what is free, <br/> what is in use| MAIN

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class A1,A2 entry
    class W1,CON native
    class MAIN focus
    style MM fill:#f08c0011,stroke:#f08c00,stroke-width:3px
    style Agent fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
```
<!-- --8<-- [end:diagram-remote-access] -->

| Rule | Detail |
|---|---|
| **One way in** | Agents connect only through SSH. Their MCP requests go to the Main MCP, never to a Sub MCP. Only the GitHub MCP, for issues, is asked directly |
| **Status** | All connections see the same one, so a board is given to one job at a time |
| One agent for each project | A rule for the agents |

### Main MCP

<br/>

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
        STATUS["STATUS of each Sub MCP <br/> CHANNEL: IF-, CI-, CD- <br/> PHASE: idle, busy, <br/> new, missing"]
        LINE@{ shape: das, label: "QUEUE: WAITING LINE <br/> channels and predicted <br/> start of each job" }
        STAT["LATEST RESULTS <br/> time estimate"]
    end
    PR["PIPELINE RUNNER"]
    SUB["SUB MCP <br/> single job"]
    IN --> STATUS
    STATUS -->|busy| LINE
    LINE -->|idle: the first one| STATUS
    STATUS ==>|1. all idle: go| PR
    STATUS -->|2. idle: single job| SUB
    STAT -->|time left| STATUS

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    class IN entry
    class STATUS,LINE,PR focus
    class STAT,SUB mcp
    style Main fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

The **Main MCP** is the only part that decides. It knows every job, every device in use, and the status of every Sub MCP. Details: [Main MCP](tools/main-mcp.md).

### Pipeline Runner

<br/>

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    START["AI Agent or <br/> GitHub Issue <br/> PL-Sim_1-CI-CD-CT-MULTI-Hello-001"]
    REG["Main MCP registers it <br/> its channels: <br/> phase busy"]
    subgraph Steps["Pipeline: strictly one after another"]
        S1["CI <br/> build"] --> S2["CD <br/> deploy, flash"] --> S3["CT <br/> UART, SSH, GDB <br/> equipment"]
    end
    REP["Report <br/> failure rate"]
    CHECK["Checks <br/> find the cause"]
    START --> REG --> S1
    S3 -->|passed| REP
    S3 -->|failed| CHECK --> REP
    S3 -->|"--continuous: only CT again"| S3

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    class START entry
    class REG,CHECK mcp
    class S1,S2,S3 focus
    class REP result
    style Steps fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

A pipeline is a macro that repeats fast. Its steps go through **no MCP**, and it goes before single jobs. Details: [Why Use a Pipeline](tools/pipeline-runner.md#why-use-a-pipeline), [Pipeline Runner](tools/pipeline-runner.md), and [Pipeline Plan](pipeline-plan.md).

### Sub MCP

<br/>

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    AGENT["AI Agent"] ==> SSH["SSH <br/> to the server"]
    subgraph MM["MAIN MCP: Master"]
        CON["lnxdev-agent_mcp <br/> STDIO, one for each agent"] ==>|local socket| MAIN["lnxdev-main_mcp <br/> status, channels, <br/> and phases, <br/> one for all agents"]
    end
    SSH ==>|STDIO| CON
    subgraph Sub["SUB MCP: Slaves"]
        M1["Build MCP"]
        M2["Profiling MCP"]
        M3["Target Board MCP <br/> one for each board"]
        M4["Debug MCP"]
        M5["Equipment MCP <br/> one for each instrument"]
        M7["Local LLM MCP"]
        M9["Docker MCP <br/> images for the builds"]
        M12["Patch MCP <br/> bugs, patches"]
        M10["Monitor MCP <br/> checks the others, USB, runs"]
        M11["CLI MCP <br/> commands, last in line"]
        M8["GitHub MCP, official <br/> issues, no board needed"]
    end
    subgraph Native["Linux native tools"]
        N1["make, gcc, pytest"]
        N2["perf, valgrind, strace, tcpdump"]
        N3["ssh, openocd, pyserial, QEMU"]
        N4["gdb-multiarch, openocd"]
        N5["SCPI, WaveForms SDK, Logic 2 API"]
        N6["git"]
        N7["ollama"]
        N8["github-mcp-server"]
        N9["docker"]
        N10["/proc, /sys"]
        N11["terminal, cron"]
    end
    MAIN --> M1 & M2 & M3 & M4 & M5 & M7 & M9 & M10 & M11 & M12
    M1 --> N1
    M2 --> N2
    M3 --> N3
    M4 --> N4
    M5 --> N5
    M12 --> N6
    M7 --> N7
    M9 --> N9
    M10 --> N10
    M11 --> N11
    SSH -->|"STDIO, only the <br/> text of issues"| M8 --> N8
    ISS["lnxdev-mcp-issues <br/> tests from issues"] ==>|request| MAIN

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    class MAIN focus
    class CON,M1,M2,M3,M4,M5,M7,M8,M9,M10,M11,M12 mcp
    class N1,N2,N3,N4,N5,N6,N7,N8,N9,N10,N11 native
    class AGENT,SSH,ISS entry
    style MM fill:#f08c0011,stroke:#f08c00,stroke-width:3px
    style Sub fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style Native fill:#0c859911,stroke:#0c8599,stroke-dasharray:5 5
```

Each **Sub MCP** does the single jobs of one area with the Linux native tools and keeps its own status. While a pipeline uses its area, its status is `used` or `busy`, and names the run. Two always run and report by themselves: the [Docker MCP](tools/sub-mcp.md#docker-mcp) knows whether Docker works and who builds in which image, and the [Monitor MCP](tools/monitor.md) finds what has died, such as a USB channel. The [GitHub MCP](tools/sub-mcp.md#github-mcp) is the official one of GitHub. It is the only one that the agent uses directly, because it needs no board. Details: [Sub MCP](tools/sub-mcp.md).

### Monitoring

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

A part that is dead cannot report it itself, so another one checks it. Both work today: the watchdog starts the Main MCP again, and the Monitor MCP finds dead Sub MCPs, missing cables, and runs without progress. `get_mcp_status` shows what they have found.

### Local LLM

<br/>

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    AGENT["AI Agent"]
    MAIN["MAIN MCP <br/> status, channels, <br/> and phases <br/> of the server"]
    subgraph Link["Local LLM MCP"]
        RQ["REQUEST QUEUE <br/> FIFO or Priority"]
        RS["RESPONSE QUEUE <br/> FIFO"]
        ST["STATUS <br/> idle, busy, error <br/> channels of its job"]
    end
    LLM["LOCAL LLM: Sub Agent <br/> sorts failures <br/> writes summaries"]
    PIPE["1. PIPELINE RUNNER <br/> CI / CD / CT <br/> repeated tests"]
    SUB["2. SUB MCP <br/> single jobs, <br/> such as UART logs"]
    TOOLS["Linux native tools"]
    AGENT -->|request| SSH["SSH <br/> to the server"] -->|STDIO| MAIN
    AGENT a1@<-->|response, status| SSH
    SSH a2@<--> MAIN
    MAIN -->|request| RQ --> LLM
    %% Drawn from left to right for the layout, with only the left arrowhead
    MAIN b1@<-->|report| RS
    RS b2@<--> LLM
    MAIN b3@<-->|status| ST
    ST b4@<--> LLM
    MAIN <-->|registered job| PIPE & SUB
    PIPE & SUB <--> TOOLS

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef back marker-end:none
    class AGENT,SSH,LLM entry
    class MAIN,PIPE,SUB focus
    class RQ,RS,ST mcp
    class TOOLS native
    class a1,a2,b1,b2,b3,b4 back
    style Link fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

The local LLM takes a **request** and reports back a **response** and its **status**. Its main work is repeated tests. It never uses the native tools itself: it goes **1. through a pipeline** or **2. through a Sub MCP**. Details: [Queue](tools/local-llm.md#queue) and [Local LLM MCP](tools/local-llm.md).

### Target and Test Equipment

<br/>

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    WHO["Pipeline Runner <br/> or Sub MCP"]
    subgraph Interface["Test Interface"]
        I1["UART / Ethernet"]
        I2["JTAG / SWD"]
        I3["SPI / I2C / MDIO <br/> GPIO / FIFO <br/> FTDI"]
        I4["SCPI <br/> Digilent, Saleae SDK"]
    end
    subgraph Mock["MOCK: virtual board"]
        T0["QEMU"]
    end
    subgraph Hil["HIL: real board"]
        T1["SoC / MCU / FPGA"]
    end
    subgraph Equipment["Test Equipment"]
        E1["Power Supply <br/> Multimeter"]
        E2["Oscilloscope <br/> Logic Analyzer"]
    end
    WHO --> T0
    WHO --> I1 & I2 & I3 & I4
    I1 & I2 & I3 --> T1
    I4 --> E1 & E2
    E1 & E2 -.->|power, measure| T1

    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef testing fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class WHO focus
    class I1,I2,I3,I4,E1,E2 testing
    class T0,T1 target
    style Interface fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style Equipment fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style Mock fill:#e6498011,stroke:#e64980,stroke-dasharray:5 5
    style Hil fill:#e6498011,stroke:#e64980,stroke-dasharray:5 5
```

Results of **MOCK** and **HIL** are always reported apart.

--8<-- "README.md:interfaces"

### Results

<br/>

<!-- --8<-- [start:diagram-results] -->
```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    RUN["Pipeline run"]
    subgraph Store["result / BOARD_ID / RUN_ID"]
        R1["report.json <br/> statistics"]
        R2["report.md <br/> MOCK or HIL"]
        R3["Logs, unchanged"]
    end
    subgraph People["For people"]
        P1["Markdown, <br/> HTML, Word"]
        P2["GitHub Issue"]
        P3["MkDocs pages <br/> Execution Results"]
    end
    AI["AI Agent <br/> analysis"]
    RUN --> R1 & R2 & R3
    R2 --> P1 & P2 & P3
    R1 & R3 --> AI

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class RUN focus
    class R1,R2,R3 result
    class P1,P2,P3,AI entry
    style Store fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
    style People fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
```
<!-- --8<-- [end:diagram-results] -->

Everything about one job is in one folder. A summary never replaces its log. Details: [Workspace Structure](workspace-structure.md) and [Result Data Format](specification/result-data-format.md).

## Component Roles

<br/>

--8<-- "README.md:roles"

!!! success "Next"
    [AI Agent Setup](ai-agent-setup.md), then [Linux Server Setup](linux-server-setup.md)
