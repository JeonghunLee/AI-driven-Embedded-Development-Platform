# Main MCP

<br/>

!!! abstract "Main MCP"
    The **Master**: it knows the status of every board and instrument, and gives each one to only one job at a time. It always runs, also while no agent is connected.
    [Queue Management](queue-management.md) · [Device Locks](device-locks.md) · [Monitor](monitor.md) · [Sub MCP](sub-mcp.md) · [System Architecture](../index.md#main-mcp)

## What Is the Main MCP

<br/>

The Main MCP is the **control center** of the server. It knows which boards and instruments are in use and what runs now, and it decides who may start. It does not build, flash, or test: the [Pipeline Runner](pipeline-runner.md) and the [Sub MCPs](sub-mcp.md) do that.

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
        STATUS["STATUS of each Sub MCP <br/> CHANNEL: IF- <br/> PHASE: idle, busy, <br/> new, missing"]
        LINE@{ shape: das, label: "WAITING LINE <br/> first come, first served" }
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

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Status** | The center of everything: it knows who uses which board and instrument |
    | Waiting line | Who comes while the board is in use waits here |
    | **1. Pipeline Runner**, 2. Sub MCP | The two ways to work with a free board |
    | Latest results | From earlier runs, it estimates how long the present one still takes |

??? question "Main MCP: why use one"
    | Reason | Without it |
    |---|---|
    | **One user for each board** | Two agents flash the same board, and both results are wrong |
    | **One place for the status** | Every agent has to ask every part what is free |
    | No duplicate runs | The same pipeline runs twice at the same time |
    | Time estimate | Nobody knows when a run ends |
    | Always on | What is in use is forgotten when an agent disconnects |

#### Available Now

??? question "Main MCP queue: why one is enough for all Sub MCPs"
    A single job, such as reading a register, takes a moment, so nobody has to stand in line for it. What takes long is a pipeline or a repeated test, and it does not wait for a Sub MCP but for a **board**. So one line in the Main MCP is enough for all devices. The local LLM is different: one answer can take a minute, and all agents share one model.

    A board gets a queue of its own only if it is needed, see [Which MCP Has a Queue](queue-management.md#which-mcp-has-a-queue).

What works today:

| Part | Today |
|---|---|
| **Service** | `lnxdev-main_mcp` always runs; `systemd` is its watchdog |
| **[Status](#status-and-waiting-line)** | Every board, instrument, pipeline, and test in use; it survives a restart |
| **[Status of all Sub MCPs](#the-main-mcp-knows-every-sub-mcp)** | Who uses them, who waits, what is missing, is the process alive, and which single job runs |
| **[Everything a job needs](queue-management.md#everything-a-job-needs)** | Known before the start: the board, the instruments, and the project are given together, or not at all |
| **[Errors before the start](#errors-before-the-start)** | A job whose cable or compiler is missing is refused at once, with the name of the missing channel or compiler |
| **[Waiting line](queue-management.md#who-gets-a-device)** | Pipelines, tests, and the Sub Agent wait for a device in the order in which they came; the start of **each** one is [predicted](queue-management.md#how-the-start-is-predicted) |
| [Time estimate](queue-management.md#time-estimates) | How long a run already lasts, and how long it still takes, from at least 5 earlier runs |
| Local LLM | A [queue of its own](local-llm.md#queue-and-reports) for the model, `fifo` or `priority` |
| [One job for each project](device-locks.md#three-ways-in-one-lock) | Reserved like a board while it is built and flashed, for agents, commands, and GitHub issues alike |
| **[Monitor MCP](monitor.md#monitor-mcp)** | Checks the Sub MCPs, tools, cables, and runs all the time |
| **[Docker MCP](sub-mcp.md#docker-mcp)** | Reports whether Docker runs, who builds in it, and the options when it stops |
| **[CLI MCP](device-locks.md#commands-come-last)** | Commands in a terminal come last, and stop when an agent or an issue needs their device |

!!! abstract "Status, channel, phase, and queue"
    | Term | Meaning |
    |---|---|
    | **[Status](#status-channel-and-phase)** | The state of a Sub MCP: `idle`, `used`, `busy`, or `error` |
    | **[Channel](#status-channel-and-phase)** | A resource that only one job can use at a time: a device or a part of it, e.g. a USB channel with a UART or a JTAG |
    | **[Phase](#status-channel-and-phase)** | The state of a channel: `idle`, `busy`, `new`, or `missing` |
    | **Waiting line** | The [queue of the Main MCP](queue-management.md#queue-of-the-main-mcp): one line for all jobs that wait for a channel, each with its `RUN_ID`, its IDs, its channels, and its predicted start |
    | **Queue of the local LLM** | Texts for the model, one after another, see [Queue of the Local LLM](queue-management.md#queue-of-the-local-llm) |

#### Errors Before the Start

**The Main MCP knows in advance what a job needs, so it also knows in advance that it cannot work.** A pipeline, a `CI_ID`, a `CD_ID`, and a test then get an **error** at once, instead of failing after some minutes:

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    J["JOB <br/> PL, CD, CT: channels <br/> CI: only its ID and source"] --> M{"MAIN MCP <br/> compares them"}
    S["SUB MCPs <br/> report the phase <br/> of each channel"] --> M
    M -->|"one is missing"| E["ERROR <br/> not started"]
    M -->|"one is busy"| W["WAITS <br/> in line"]
    M ==>|"all are idle"| R["STARTS"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef wrong fill:#e0313133,stroke:#e03131,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class J entry
    class S mcp
    class M focus
    class E wrong
    class W,R result
```

| Job | It gets an error when this is missing |
|---|---|
| **Pipeline** (`PL-*`) | Anything of its `CI_ID`s, its board, or its instruments |
| **CI** (`CI-*`) | Its compiler: Docker does not run, and the programs are not installed either |
| **CD** (`CD-*`) | The UART or JTAG of its board |
| **CT** (`CT-*`) | With `hil`, its board or instrument. With `mock`, it needs none |

**Where you see it:**

| Before the start | At the start |
|---|---|
| `error` in `get_pipelines`, and in `lnxdev-cli list` | The agent and the command get the reason at once |
| The channel is `missing` in `get_mcp_status` | A GitHub issue gets the label `test:error`, with the reason |

??? note "Missing board: checked again for 5 seconds before refusal"
    A reset can take a board away from the USB. So the server looks again for 5 seconds before it refuses a job. A cable that is lost **during** a run is a failure of this run, and the next repetition tries again.

```console
$ lnxdev-cli run PL-ESP32-CI-CD-CT-MULTI-Full-001
error: PL-ESP32-CI-CD-CT-MULTI-Full-001 cannot start. Reason: IF-TA-UART-ESP32, IF-TA-JTAG-ESP32 missing: /dev/ttyUSB0 does not exist. Is the cable connected?
```

## Tools

<br/>

| Tool | Purpose |
|---|---|
| **`get_mcp_status`** | Status of each Sub MCP (`idle`, `used`, `busy`, `error`), the phase of its channels, who uses it, and who waits |
| **`get_job_status`** | What runs now: the current step, how long already, and how long it still takes |
| **`get_job_results`** | The latest results of all pipelines, no matter who started them |
| **`get_job_log`** | The complete stored logs of one job, see [Read a Stored Log](#read-a-stored-log) |
| `get_devices` | The devices and who uses them |
| `get_usb_adapters` | What is connected to the USB: FTDI chips, Digilent devices, and UART adapters. It opens nothing |
| `lock_device`, `unlock_device` | Reserve a device, a project, or an issue for your own work, and say what for (`purpose`). The lock ends by itself after `timeout_seconds`, default `1800`, at most `86400`, see [Device Locks](device-locks.md) |
| `get_system_info` | OS, kernel, CPU, memory, disk, and uptime of the server |

!!! abstract "Status during a pipeline"
    When a pipeline starts, **every Sub MCP that it uses becomes `used` or `busy`** and names the pipeline, the run, and the step, until the run ends. This includes the adapter that the board is connected through, because it is the same hardware. All others keep their status.
    A **test** does the same with `hil`: its board and instruments are `busy`. With `mock`, it uses no device: it is below `Mock tests`, with a simulated channel of its own.

The first line is the **status** of the Sub MCP. Below it is who uses it, and for a board or an instrument one line for **each channel** with its **phase**: busy, idle, new, or missing. The first two lines have the status of the Main MCP, and the **number of all channels in each phase**; an agent gets it as the entry `Main MCP` of `get_mcp_status`:

```text
Main MCP: used
Channels: 8 in all: 4 idle, 3 busy, 1 missing. UART 2 HIL (1 busy), 3 MOCK (1 busy); JTAG 1 HIL (1 busy); USB 2 HIL (1 missing)

Sub MCPs:
  used      Build MCP
            job       pipeline/PL-ESP32-CI-CD-CT-MULTI-Debug-001 in ~/workspace/target_projects/esp32-test-firmware
            RUN_ID    20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Debug-001
            step      run-001 of 3, build.CI-ESP32-001.build
            time      running for 40 s, usually 1 min 40 s, about 1 min left, all runs about 4 min 20 s
            CI        CI-ESP32-001 for BD-ESP32
  busy      Target Board MCP BD-ESP32 (same hardware as ft2232)
            job       pipeline/PL-ESP32-CI-CD-CT-MULTI-Debug-001 in ~/workspace/target_projects/esp32-test-firmware
            RUN_ID    20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Debug-001
            step      run-001 of 3, build.CI-ESP32-001.build
            time      running for 40 s, usually 1 min 40 s, about 1 min left, all runs about 4 min 20 s
            - busy:    IF-TA-UART-ESP32-0403:6010-B      HIL   USB 1-1:1.1, 0403:6010, ttyUSB0
            - busy:    IF-TA-JTAG-ESP32-0403:6010-A      HIL   USB 1-1:1.0, 0403:6010
  idle      Target Board MCP BD-ESP32_S3 (same hardware as wifi-sniffer)
            - idle:    IF-TA-UART-ESP32_S3-10c4:ea60     HIL   USB 1-3:1.0, 10c4:ea60, ttyUSB2
  idle      Target Board MCP BD-Sim_1
            - idle:    IF-MO-UART-Sim_1                  MOCK  qemu-mps2-an385
  idle      Equipment MCP digilent
            - idle:    IF-EQ-SCOPE-DIGILENT-1-0403:6014  HIL   USB 1-2:1.0, 0403:6014
            - idle:    IF-EQ-LOGIC-DIGILENT-0403:6014    HIL   USB 1-2:1.0, 0403:6014
            ...
  error     Equipment MCP wifi-sniffer (same hardware as BD-ESP32_S3)
            reason    No device with the USB ID 303a:4001 is connected to the server.
            - missing: IF-EQ-USB-CDC-WIFI-SNIFFER-303a:4001  HIL   was at USB 1-4:1.0, 303a:4001, ttyACM0
  busy      Equipment MCP ft2232 (same hardware as BD-ESP32)
            capacity  2 in all, 0 free: A IF-TA-JTAG-ESP32, B IF-TA-UART-ESP32
  used      Mock tests
            capacity  12 at the same time, 11 free
            job       test/test in ~/workspace/mcp/pytest, CT-UART-002 mock
            RUN_ID    20260115-100010-CT-UART-002
            - busy:    IF-MO-UART-CT-UART-002            MOCK  simulated
```

| Item | Meaning |
|---|---|
| **`job`** | The pipeline, the test, or the agent that uses it |
| **`RUN_ID`** | Which run it is: the name of its folder in `result/`, for `get_job_log` |
| `step` | The repetition, and the step that runs now |
| **`time`** | The rest of this run, and of all runs. It is shown only after 5 earlier runs that passed, see [Time Estimates](queue-management.md#time-estimates) |
| **`- busy:`**, `- idle:`, `- new:`, `- missing:` | **Phase** of one [channel](device-locks.md#channels) with its name, `HIL` or `MOCK`, and its place. |
| **`CI`**, `CD` | The `CI_ID` or `CD_ID` that runs now, and its target board. It has [no channel](sub-mcp.md#status-channel-and-phase): its ID itself is reserved |
| **`capacity`** | How many channels there are, and how many are free: of an FTDI chip, and of tests with `mock` |
| **`reason`** | Why a Sub MCP has the status `error`: what is missing |
| `waiting` | Who comes next, with a number |
| **`Queue`** | At the top: all waiting jobs with their IDs, their channels, and their predicted start, see [What the Queue Knows](queue-management.md#what-the-queue-knows) |
| `event` | What has died, and when, see [Monitor MCP](monitor.md#monitor-mcp) |

In a terminal, `lnxdev-cli status` shows the same status, and [`lnxdev-cli use`](device-locks.md#use-from-a-terminal) reserves a device or a project for a command. How to find all programs and read their status is in [Find Them](../environment-verification.md#check-the-status).

#### Read a Stored Log

The report names the errors. `get_job_log` shows everything that was stored, also to an agent without a shell:

| Step | Call | Answer |
|---|---|---|
| **1. Find the job** | `get_job_results` | The latest jobs with their `run_id` |
| **2. List its files** | `get_job_log(run_id)` | All files, with their size |
| **3. Search** | `get_job_log(run_id, file="run-003-log-uart.log", search="error\|panic")` | Each line that fits, with its number |
| **4. Read around it** | `get_job_log(run_id, file=..., start_line=480)` | 200 lines from there, up to 1000 with `most_lines` |
| 5. Go on | `start_line` = `next_line` of the answer | The next part. Without `next_line`, nothing is left |

| About | Details |
|---|---|
| **Whose jobs** | All of them, also those of another agent, a terminal, or a GitHub issue |
| Which files | Text: `.log`, `.json`, `.md`, `.sh`, `.txt`, `.csv`, `.xml`. Only inside the folder of the job |
| One answer | At most about 32 KiB, so a large log comes in parts |
| Nothing changes | It only reads, and needs no lock |

!!! example "UART log prompt: compare failed and passed runs"
    Job 20260115-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001 failed in run 3. Read the UART log of run-003 and of run-002, which has passed, and tell me the first difference.

## Status and Waiting Line

<br/>

??? tip "VS Code Task: CLI: Status"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `CLI: Status`** |
    | **What it does** | Shows the state of the server. It changes nothing |
    | **It asks for** | Nothing |
    | **Then you see** | What is in use, by whom, who waits, the latest results, and each Sub MCP |
    | In a terminal | `lnxdev-cli status` |

??? tip "VS Code Task: Main MCP: Restart"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Main MCP: Restart`** |
    | **What it does** | Restarts the Main MCP, such as after a change of `lock_dir`. It refuses while a job uses something |
    | **It asks for** | Nothing |
    | **Then you see** | That it runs again, or which job is in the way |
    | In a terminal | `lnxdev-cli server restart` |

??? tip "VS Code Task: Main MCP: Log"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Main MCP: Log`** |
    | **What it does** | Shows its last 50 messages. It starts nothing |
    | **It asks for** | Nothing |
    | **Then you see** | The messages, such as why the Main MCP has stopped |
    | In a terminal | `lnxdev-cli server log` |

!!! warning "Main MCP status: other features depend on it"
    Everything else depends on it. If the status is wrong, two jobs use the same board, and nobody can trust the results:

    | The status is used for | Without a correct status |
    |---|---|
    | **Give a device to one job** | Two jobs flash the same board. A test then fails although the firmware is good |
    | **Plan the work** | An agent waits for a busy board, although another one is free |
    | **Order of the waiting jobs** | Nobody knows who is next |
    | Time estimate | Nobody knows when the board is free |
    | Find a missing cable or tool | It looks like an error of the firmware |

    So every job must register at the Main MCP **before** it touches a device, also a command in a terminal: `lnxdev-cli use`.

### Status, Channel, and Phase

**With these three words the Main MCP knows what is free, and who may start.** The Sub MCPs report them; the Main MCP keeps all of them in one place and counts them:

--8<-- "docs/tools/sub-mcp.md:three-words"

```mermaid
---
config:
  flowchart:
    wrappingWidth: 320
    nodeSpacing: 18
    rankSpacing: 30
    padding: 8
    subGraphTitleMargin:
      top: 4
      bottom: 6
---
flowchart RL
    subgraph MAIN["MAIN MCP, Status: used"]
        subgraph T1["Target Board MCP BD-ESP32, Status: busy"]
            direction LR
            A1["1#46; Channel: IF-TA-UART-ESP32 <br/> - Phase: busy"]
            A2["2#46; Channel: IF-TA-JTAG-ESP32 <br/> - Phase: busy"]
            A1 ~~~ A2
        end
        subgraph T3["Target Board MCP BD-ESP32_S3, Status: idle"]
            direction LR
            A3["1#46; Channel: IF-TA-UART-ESP32_S3 <br/> - Phase: new"]
        end
        subgraph E1["Equipment MCP digilent, Status: idle"]
            direction LR
            E4["1#46; Channel: IF-EQ-SCOPE-DIGILENT-1 <br/> - Phase: idle"]
        end
        subgraph E2["Equipment MCP wifi-sniffer, Status: error, Reason: no USB device"]
            direction LR
            E3["1#46; Channel: IF-EQ-USB-CDC-WIFI-SNIFFER <br/> - Phase: missing"]
        end
        subgraph B["Build MCP, Status: used"]
            direction LR
            W1["No channel <br/> runs CI-ESP32-001 <br/> for BD-ESP32"]
        end
    end
    subgraph SUB["SUB MCP"]
        ST1["Target Board MCP <br/> BD-ESP32"]
        ST3["Target Board MCP <br/> BD-ESP32_S3"]
        SE1["Equipment MCP <br/> digilent"]
        SE2["Equipment MCP <br/> wifi-sniffer"]
        SB["Build MCP"]
    end
    ST1 ==>|report| T1
    ST3 ==>|report| T3
    SE1 ==>|report| E1
    SE2 ==>|report| E2
    SB ==>|report| B

    classDef idle fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef busy fill:#e6498033,stroke:#e64980,stroke-width:2px
    classDef new fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef missing fill:#e0313155,stroke:#e03131,stroke-width:3px,stroke-dasharray:5 5
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class E4 idle
    class A1,A2 busy
    class A3 new
    class E3 missing
    class ST1,ST3,SE1,SE2,SB mcp
    style MAIN fill:#f08c0022,stroke:#f08c00,stroke-width:4px
    style SUB fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style T1 fill:#868e9611,stroke:#868e96,stroke-dasharray:5 5
    style T3 fill:#868e9611,stroke:#868e96,stroke-dasharray:5 5
    style E1 fill:#868e9611,stroke:#868e96,stroke-dasharray:5 5
    style E2 fill:#868e9611,stroke:#868e96,stroke-dasharray:5 5
    style B fill:#868e9611,stroke:#868e96,stroke-dasharray:5 5
```

**The Main MCP has a copy of everything that the Sub MCPs report:** green `idle`, pink `busy`, blue `new`, red `missing`. Some channels are still `idle`, so the status of the Main MCP is `used`, and other jobs start in parallel.

The job always asks for its channels, never for a whole Sub MCP. The channels belong to the Sub MCPs: what each one has, their names, and what each phase means there is in [Sub MCP](sub-mcp.md#status-channel-and-phase).

**Phase: what the Main MCP does with a channel**

| Phase | Meaning | A job that needs it |
|---|---|---|
| **`idle`** | Free | Starts, if its other channels are `idle` too |
| **`busy`** | A job uses it, so nobody else can; the `RUN_ID` is known | Waits in the [queue](queue-management.md#queue-of-the-main-mcp), with the predicted start |
| **`new`** | Just registered, or connected again; its Sub MCP takes it | Waits for a moment, about 2 seconds |
| **`missing`** | Its cable or its board is gone | [Gets an error at once](#errors-before-the-start) |

With `new` and `missing`, nobody can use the channel. Both come mostly from the USB: see [New and Missing](#new-and-missing).

!!! tip "Channel status: `used` does not mean wait"
    The Main MCP knows **every channel and its phase**. So while `PL-ESP32-CI-CD-CT-MULTI-Full-001` uses `BD-ESP32`, a test with the oscilloscope starts at the same time: they have no channel in common. One missing channel is no error of the Main MCP either: only the jobs that need it are refused.

**Status of the Main MCP: from all channels of the server.** That of [one Sub MCP](sub-mcp.md#status-channel-and-phase) comes only from its own:

| Status of the Main MCP | All channels | Another job |
|---|---|---|
| **`idle`** | None is `busy` | Starts at once |
| **`used`** | **Some** are `busy`, others are `idle` | **Runs in parallel**, if its own channels are `idle` |
| **`busy`** | No channel is `idle` any more | Waits in the queue |
| **`error`** | Every channel is `missing`, with the reason | Is refused |

**Error: always with its reason**

| What is missing | Phase of the channel | Status of the Sub MCP | Example of the reason |
|---|---|---|---|
| **UART** of a board | `missing` | `error` | `/dev/ttyUSB0 does not exist. Is the cable connected?` |
| **USB** of an instrument | `missing` | `error` | `No device with the USB ID 303a:4001 is connected to the server.` |
| **Program**, such as GDB | - | `error` | `gdb-multiarch is not installed.` |
| **Docker** | - | `error` | `Docker is installed, but does not run.` |

The agent, the command, and the GitHub issue that wanted to start a job all get the same words: `error: <job> cannot start. Reason: ...`

**The number of all channels** is at the top of `lnxdev-cli status`, sorted by kind, by `HIL` and `MOCK`, and by phase. So you see at once how many jobs can run in parallel:

```text
Main MCP: used
Channels: 8 in all: 4 idle, 3 busy, 1 missing. UART 2 HIL (1 busy), 3 MOCK (1 busy); JTAG 1 HIL (1 busy); USB 2 HIL (1 missing)
```

Each part of a name is explained in [Rules for the Name of a Channel](mcp-id-channel-management.md#channel-naming), and which Sub MCP has which channels in [All Sub MCPs](sub-mcp.md#the-sub-mcps).

#### New and Missing

**Both are phases of a channel, and nobody can use it in both.** `new`: its Sub MCP takes it, only for a moment. `missing`: its hardware is gone.

```mermaid
---
config:
  flowchart:
    curve: step
---
flowchart LR
    R["REGISTERED <br/> in the settings, <br/> USB connected"] ==> N["new <br/> its Sub MCP <br/> takes it"]
    N ==>|"about 2 s"| I["idle or busy <br/> jobs run"]
    I ==>|"USB is gone"| M["missing <br/> with its reason"]
    M -->|"USB is back"| N

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef wrong fill:#e0313133,stroke:#e03131,stroke-width:2px
    classDef idle fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class R entry
    class N focus
    class I idle
    class M wrong
```

| | Phase **`new`** | Phase **`missing`** |
|---|---|---|
| **Meaning** | The channel was just registered, or its USB is back | The channel is registered, but its hardware is gone |
| **How long** | About 2 seconds, then by itself `idle`, or `busy` if a job has its board | Until the USB is back |
| **Why nobody can use it** | Its Sub MCP takes it, and Linux still gives the port its rights | There is nothing to open |
| **A job that needs it** | **Waits** for this moment, then starts | Gets an [error at once](#errors-before-the-start) with the `reason` |
| **Where you see it** | `- new:` with its place, and an `event`: `is new`, or `is back` | `- missing:` with its last place, `error` with the `reason`, and an `event`: `has died` |
| **What to do** | Nothing | Connect it again, see the causes below |

**A port that is not in the settings has no phase**, because it is no channel yet. `lnxdev-cli config` shows it as `Connected, but new`: add it to `target_boards.toml`, or to the settings of an instrument, see [Channels](device-locks.md#channels). Then it is `new`, and after a moment `idle`.

!!! info "USB status: Linux detects devices and Monitor MCP checks each second"
    Linux notices at once when a USB device is connected or gone, and the [Monitor MCP](monitor.md#monitor-mcp) looks at this list each second.

**Missing on the USB is the most frequent case.** The other channels go on:

| When it is lost | What the Main MCP does |
|---|---|
| **Before a job** | Looks again for 5 seconds, because a reset takes a board away for a moment. Then: `error`, with the reason |
| **During a job** | This run fails. With `repeat`, the next repetition tries again |
| **When it is back** | The phase is `new` for a moment, then `idle`. The event says `is back` with its place |

| Usual cause | How you see it | What to do |
|---|---|---|
| **Cable or hub** | `lsusb` on the server does not show the device | Connect it directly, with another cable |
| **Too little power** | It is lost when the board starts its radio or a motor | A hub with its own power supply |
| **The server is a virtual machine or WSL** | It is gone after a restart, or after the board was connected again | Hand the USB device to it again, for WSL with `usbipd attach` |
| **The firmware is the USB device**, such as on an ESP32-S3 | It is gone after a flash or a crash, or has another USB ID | Flash a firmware with USB again, through the UART |
| Another port number | `ttyUSB0` has become `ttyUSB1` | Use the path in `/dev/serial/by-id/` in the settings: it stays the same |
| Two devices with the same USB ID | The reason says `Set serial_number` | Write its serial number into the settings of the server |

`sudo dmesg` on the server, or the tool `get_kernel_log`, tells the time of each disconnect. If several devices are lost at the same second, the cause is their hub or the computer, not a board.

### The Main MCP Knows Every Sub MCP

**The Main MCP must know the status of all Sub MCPs.** An agent asks only the Main MCP, never a Sub MCP. What the Main MCP does not know, nobody sees:

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    AG["AI Agent"] -->|"one question: <br/> get_mcp_status"| SSH["SSH <br/> to the server"] -->|STDIO| MAIN["MAIN MCP <br/> status, channels, <br/> and phases <br/> of all Sub MCPs"]
    subgraph Sub["SUB MCP: Slaves"]
        B["Build MCP"]
        P["Profiling MCP"]
        T["Target Board MCP <br/> one for each board"]
        D["Debug MCP"]
        E["Equipment MCP <br/> one for each instrument"]
        L["Local LLM MCP"]
        X["Patch MCP <br/> bugs, patches"]
        G["Monitor MCP <br/> checks the others"]
        K["Docker MCP <br/> images for the builds"]
        C["CLI MCP <br/> commands in a terminal"]
    end
    H["GitHub MCP <br/> reads the issues"] -->|issue| I["lnxdev-mcp-issues <br/> started by cron"] -->|request| MAIN
    MAIN --- B & P & T & D & E & L & X & G & K & C

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class AG,SSH,I entry
    class MAIN focus
    class B,P,T,D,E,L,X,G,K,C,H mcp
    style Sub fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

!!! info "Sub MCP status: `not started` is normal"
    A Sub MCP starts with its first job, and the one of a board when the board is reserved. Without work there is no process. Only the name of a job is shown, never its text or its files.

!!! warning "Board status: `idle` does not mean it answers"
    It means that nobody uses it, and that nothing is known to be missing. Only a test tells whether the firmware runs.

| What the Main MCP should know | Today |
|---|---|
| **Who uses it** | **Yes**: the pipeline with its `RUN_ID`, repetition, and step, or the agent that has reserved the board or the instrument |
| **Who waits, and for how long** | **Yes**, for boards and instruments |
| **Is a tool or a cable missing?** | **Yes**, as `error`. The [Monitor MCP](monitor.md#monitor-mcp) also checks it all the time and writes down when it was missing |
| **Is its process alive?** | **Yes**, as `process`: `not started`, `running for 3 min`, or `no sign of life for 8 s`, and how often it was started again. After a crash, or after 30 seconds without a sign of life, the Main MCP starts it again. A request that was interrupted is done once more if that is safe, else it ends with an error |
| **Which single job runs in it?** | **Yes**, as `jobs`, for example `gdb, running for 3 s`. It runs in the process of the board, but the Debug MCP is `used` too |
| **Does a run make no progress?** | **Yes**, as `stalled`, from the [Monitor MCP](monitor.md#monitor-mcp) |

**A GitHub issue asks the Main MCP as well.** `lnxdev-mcp-issues` reads the issue through the [GitHub MCP](sub-mcp.md#github-mcp), and requests its test from the Main MCP. So an issue waits, starts, or gets an `error` like the job of an agent.

??? question "GitHub MCP: why it is on the left"
    It is also a Sub MCP, but it brings requests and does no job for the Main MCP, which has no status of it. An agent uses it directly only to read and write the **text** of issues: this needs no channel.

??? question "Status location: where it is kept"
    --8<-- "README.md:status-place"

??? question "Agent status: what an agent sees"
    --8<-- "README.md:agents-sub-status"

??? question "Device lock: what it is"
    --8<-- "README.md:no-device-lock"

## Pipelines and Single Jobs

<br/>

??? question "Pipeline: what it is"
    --8<-- "README.md:pipeline-macro"

--8<-- "README.md:two-ways"

## Remote Access

<br/>

--8<-- "docs/index.md:diagram-remote-access"

??? question "Agent connection: how agents connect"
    --8<-- "README.md:agents-connect"

--8<-- "README.md:transport"

#### One Agent for Each Project

--8<-- "README.md:one-agent"

!!! success "Next"
    See who does the single jobs in [Sub MCP](sub-mcp.md), and where the results are in [Folder of a Job](../specification/result-data-format.md#folder-of-a-job).
