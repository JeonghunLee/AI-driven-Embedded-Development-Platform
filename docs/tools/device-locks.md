# Device Locks

<br/>

!!! abstract "Device Locks"
    A lock gives **one job at a time** exclusive use of a board or instrument. The Sub Agent locks the device for the work that it gets.
    An agent locks it only to work on the device itself. The **Main MCP**, which always runs, gives each device to one process at a time.

??? question "Device lock: is it something else than the status?"
    **No. A locked device is `busy` in the Main MCP: the phase of its channels, and the status of its Sub MCP.** There is no second lock that could disagree with it:

    | Who uses the device | Status in [`get_mcp_status`](main-mcp.md#tools) | Who may start |
    |---|---|---|
    | Nobody | `idle` | The first one who asks |
    | A pipeline, an agent with `lock_device`, `lnxdev-cli use`, [VS Code Debugging](../vs-code-debugging.md), or a test with `hil` | `busy` | Nobody else |
    | Nobody, but a tool or a cable is missing | `error` | No job: a pipeline, a `CI_ID`, a `CD_ID`, or a test that needs it is [refused at once](main-mcp.md#errors-before-the-start), with the reason. An agent can still reserve it, to look for the mistake |

    **So a correct status is what matters most**, see [Status and Waiting Line](main-mcp.md#status-and-waiting-line). Who has to wait stands in the [queue of the Main MCP](queue-management.md#queue-of-the-main-mcp), one line for all devices. A single device has [no queue of its own](queue-management.md#which-mcp-has-a-queue).

    An agent reads the status to **plan** its work. It never decides by itself that a device is free: only the Main MCP does, when it looks and reserves in one step.

## Three Ways In, One Lock

<br/>

A request comes from a **GitHub issue**, an **AI agent**, or a **command** in a terminal. All three ask the Main MCP before they use anything, and it gives each resource to one job at a time:

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    I["GitHub Issue"] & A["AI Agent"] ==> M
    C["Command <br/> lnxdev-..."] --> CLI["CLI MCP <br/> comes last"] --> M
    subgraph Main["MAIN MCP: look and reserve in one step"]
        M{"Phase of each <br/> channel of the job: <br/> all idle?"}
    end
    M -->|yes| R["Its channels <br/> phase: busy <br/> their Sub MCP <br/> status: busy"] --> F["Released at its end <br/> phase: idle"]
    M -->|no| W["Told who uses it: <br/> wait, or end"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class I,A,C entry
    class M focus
    class R target
    class W,F result
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    class CLI mcp
    style Main fill:#f08c0011,stroke:#f08c00,stroke-width:3px
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **CLI MCP** | Every command registers through it, so the Main MCP also knows the work of a terminal, and [puts it last](#commands-come-last) |
    | **Look and reserve in one step** | Two requests at the same moment never both get the board |
    | **Board, instruments, and project** | The job gets all of them, or it does not start |
    | **Told who uses it** | The answer names the job that uses it, so the reason is never a riddle |

#### What Is Reserved

??? question "Project lock: why the project as well?"
    Two builds in one folder overwrite each other's files. Then a board can get the firmware of **another** request, and its test says nothing. This can happen although the boards are different.

A job reserves only what it needs, and only as long as it needs it:

| Resource | From | Until |
|---|---|---|
| **Board**, its UART and JTAG, and instruments | Start of the job | End of the last run |
| **Project**: the source that is built, a folder in `target_projects/` such as `hello` | Start of the run, before the build | The build that CI has kept is on the board. Without a `CI_ID` and `CD_ID`, the end of the run, because its tests use files of the project |

Everywhere that two jobs could meet:

| Place | Can two jobs disturb each other? | What the server does |
|---|---|---|
| **[Target board](../target-boards.md)** | **Yes** | One job at a time, for all its runs |
| **[Test equipment](../test-framework/test-equipment.md)** | **Yes**: one connection and one setting | One job at a time. A board and an instrument that are the same hardware count as one |
| **[Test interfaces](../test-framework/test-interfaces.md)**: UART, USB, JTAG | **Yes**, they belong to the board | Reserved with the board or the adapter. In `mock`, nothing is reserved |
| **[Test tools](../test-framework/test-tools.md)** | No: each job has its own process, files, and ports | Nothing |
| **[Profilers](../test-framework/profilers.md)** | **Only `ftrace`**: the kernel has one buffer, so a second recording is empty and cuts off the first one | One step at a time; another one waits up to 10 minutes. Other profilers run side by side, but a busy server makes their times longer |
| **Source of the target board** | Only while it is **built**. It is changed only with [patches](../code-modification/patch-management.md) | The project is reserved for the build |

A job that only tests does not reserve the project. A `CD_ID` alone does not either: it takes a [build that CI has kept](../pipeline/ci-cd-ct.md#continuous-deployment-cd).

#### If It Is in Use

What happens then depends on who asks:

| Request | What happens |
|---|---|
| **GitHub Issue** | A [waiting message](github-issue-driven-workflow.md#the-server-is-busy) in the issue tells what it waits for. It starts by itself later |
| **AI Agent** | `lock_device`, `run_pipeline`, and `build_project` end at once and name the user. `delegate_work` and `run_test` wait in line, for the board, the project, and the instruments |
| **Command** | It ends at once and names the user. With `--wait 600` it waits, behind all agents and issues |

What a second job does while the first one runs:

| The second job | Result |
|---|---|
| The same pipeline again | Refused, or waits with `--wait` |
| Another pipeline, same board | Refused, or waits with `--wait` |
| Another board, but it builds in the same project | **Both run** when each `CI_ID` has [its own `build_folder`](../pipeline/ci-cd-ct.md#define-a-ci_id). Otherwise refused, or waits with `--wait` |
| Another board and another project | **Both run at the same time** |

!!! info "Main MCP: how it knows it is the same thing"
    From three sources, before a job starts:

    | Source | Example |
    |---|---|
    | **The USB itself** | Two names lead to the port `1-3`, so they are one device, also when the settings do not say it |
    | `equipments` in the settings | `BD-ESP32` is connected through `ft2232`, so both are taken together |
    | **Programs that have it open** | `openocd` or `minicom` in a terminal, without the Main MCP: the device is `busy` |

    `lnxdev-cli status` shows the place on the USB for each board and instrument, such as `USB 1-3:1.0, 10c4:ea60, ttyUSB2`.

**Only the same thing waits.** Tests and tools that share nothing always run at the same time:

| Jobs | At the same time? |
|---|---|
| Two boards, each with its own UART and JTAG, and a Digilent device | **Yes**, all three |
| Tests with `mock`, also while a board is used for `hil` | **Yes**: a mock uses no device |
| Checks of a circuit board or of an FPGA (`DV-*`), [KiCad and ngspice](../toolchains.md#host-tools-in-docker) | **Yes** |
| The same test twice | No, one after another |
| UART and JTAG of **the same** board | No: JTAG stops the processor, so the UART would be silent and a good board would fail |
| Two builds in Docker | **Yes**, [one for every 4 processors](../toolchains.md#build-in-docker); the next one waits |

#### Channels

**Each UART, JTAG, and other connection is a [channel](sub-mcp.md#status-channel-and-phase) with a name of its own**, and the Main MCP counts them, real ones (`HIL`) and those of virtual boards (`MOCK`) apart. `lnxdev-cli status`:

```text
Channels: 8 in all: 6 idle, 2 busy. UART 2 HIL (1 busy), 3 MOCK; JTAG 1 HIL (1 busy); USB 2 HIL

Sub MCPs:
  busy      Target Board MCP BD-ESP32 (same hardware as ft2232)
            RUN_ID    20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Debug-001
            - busy:    IF-TA-UART-ESP32-0403:6010-B      HIL   USB 1-1:1.1, 0403:6010, ttyUSB0
            - busy:    IF-TA-JTAG-ESP32-0403:6010-A      HIL   USB 1-1:1.0, 0403:6010
  idle      Target Board MCP BD-Sim_1
            - idle:    IF-MO-UART-Sim_1                  MOCK  qemu-mps2-an385
  idle      Equipment MCP digilent
            - idle:    IF-EQ-SCOPE-DIGILENT-1-0403:6014  HIL   USB 1-2:1.0, 0403:6014
            - idle:    IF-EQ-LOGIC-DIGILENT-0403:6014    HIL   USB 1-2:1.0, 0403:6014
            ...
```

The Main MCP does not look itself. **The Sub MCPs report to it**, and it decides from these numbers what can run at the same time:

| Who | Reports | When |
|---|---|---|
| **Monitor MCP** | Every UART, JTAG, and USB channel, real and virtual; **which USB channel has died, and where it was** | Always, each second |
| **Target Board MCP** | Its board and the job that uses it | While the board is used |
| **Equipment MCP** | Its instrument and the job that uses it | While the instrument is used |

??? info "ID ending: what is at the end of an ID?"
    | Kind | End of the ID | See it with |
    |---|---|---|
    | UART, JTAG, SPI, I2C, FIFO, USB | USB ID, `0403:6010` | `lsusb` |
    | A channel of an FTDI chip | USB ID and its letter, `0403:6010-B` | |
    | MAC, a network | Name of the network interface, `eth0` | `ifconfig` |
    | Mock | Nothing | |

    Two adapters with the same USB ID do not get mixed up: the board or the instrument is in the ID too.

!!! warning "Same channel: the Main MCP never gives it to two jobs"
    The Main MCP never gives it to two jobs. `lnxdev-cli status` and `lnxdev-cli config --check` name **the file and the line to correct**. Nothing is changed by itself: only the wiring tells which one is right.

    | Conflict | Correct |
    |---|---|
    | Two boards have the same UART | `serial` of one of them in `target_boards.toml`. The ports that are still free are shown |
    | The UART of a board is a channel of an instrument | `equipments = ["ft2232"]` below the board in `target_boards.toml`. It is then shown at the board, and no longer at the instrument |
    | A channel of an FTDI chip got another use | `channels` in `test_equipments.ft2232.toml` |

| | |
|---|---|
| **`phase`** | The state of a channel: `idle`, `busy`, `new` while its Sub MCP takes it, or `missing` when its cable or its board is gone |
| **The name** | The server makes it itself, see [the rules](sub-mcp.md#status-channel-and-phase). The end can be left out: `IF-TA-UART-ESP32` |
| **USB channel** | `1-1:1.0` is channel 0 (A) of the device at port `1-1`. An FT2232 has two channels, each a UART or JTAG of its own |
| **Not in the settings** | A port that is only connected is no channel yet. `get_usb_adapters` and `lnxdev-cli config` show it, so that you can add it to the settings. Then its phase is [`new`](main-mcp.md#new-and-missing) for a moment |
| **Reserve it** | With or without the USB ID: `lock_device("IF-TA-UART-ESP32")`, or `lnxdev-cli use IF-TA-UART-ESP32 <command>`. This takes **its whole board**, so also `IF-TA-JTAG-ESP32`; other boards stay free |
| **Who uses it** | The job with its `RUN_ID`, above the channels of the board |
| **How many at most** | An FT2232 has 2 channels, an FT4232 has 4, and a CP210x has 1: `capacity` shows them, and which are free. **HIL**: one job for each board or instrument. **MOCK**: no USB is needed, so one test for each processor of the server; more only make each other slower |
| **A test with `mock`** | Has a simulated channel while it runs, such as `IF-MO-UART-CT-UART-002`, below `Mock tests` |
| **A pipeline, a CD_ID, or a test** | Its channels are known **before it starts**: `lnxdev-cli list`, `channels` in `get_pipelines`, and `Channels` in its report. Without a common channel or build folder, pipelines run at the same time. Otherwise the later one waits, and starts by itself |
| **CI and CD** | They have **no channel**. The ID itself is reserved, with its target board and number, so the same one never runs twice at the same time. CI checks no channel and reserves its build folder, or its whole source. CD checks and reserves the channels of its board |
| **For AI agents** | `channels`, each with its `phase`, and `capacity` in `get_mcp_status` |
| **When one dies** | `missing`, and `was at USB 1-3:1.0`. Its ID stays the same. A job that needs it is not started; all others go on |
| **An instrument on the USB** | A channel for each function, such as `IF-EQ-SCOPE-DIGILENT-1-0403:6014`. One job gets all of them |

??? question "USB device: a reset for one channel disconnects the other"
    It is one USB device: a reset for one channel also disconnects the other one, and the tests `CT-FTDI-*` use both. So while a job uses the JTAG of a board, channel B is busy too.

**An FTDI chip can be both.** What a channel is used for decides, not the chip:

| Use of the channel | Belongs to | Setting |
|---|---|---|
| **JTAG** or UART console of a board | **Target Board MCP** | `openocd` or `serial` of the board, with `equipments = ["ft2232"]` |
| **SPI, I2C, GPIO**, to test something | **Equipment MCP** | `channels`, such as `B = ["spi"]` |
| **FIFO** to an FPGA | **Equipment MCP** | `channels`, such as `A = ["fifo"]` |

#### Commands Come Last

!!! warning "Terminal command: use only for a quick try or cron"
    Use an **AI agent** or a **GitHub issue**. `lnxdev-cli run` is only for a quick try in a terminal and for `cron`.

The **CLI MCP** is the Sub MCP of these commands. An agent or an issue never has to wait until a long command is finished:

| Step | What happens |
|---|---|
| **1. Needed** | An agent or an issue needs the board, an instrument, or the project of a running command |
| **2. Told** | The Main MCP tells the CLI MCP, and the command says in the terminal who needs it |
| **3. Stopped** | A build stops at once. **A flash is finished first**, because a flash that is cut off leaves a broken board. A test first gets up to 20 seconds to clean up, for example to let a halted processor go on |
| **4. Given** | The agent or issue gets it by itself. It waits up to 45 seconds for this |
| **5. Afterwards** | With `--wait 600`, the command waits, then repeats the stopped run from its first step. Without it, the command ends with the exit code `2` |

The stopped run does not count in the statistics.

| Command | An agent or an issue needs its device |
|---|---|
| `lnxdev-cli run` | It stops, as above |
| `lnxdev-cli use` | **It is not stopped**, because nobody knows whether its program is just writing the flash. The agent is told who uses the device |
| [VS Code Debugging](../vs-code-debugging.md) | **It is not stopped**, because a person looks at the board. The status says `debug in VS Code` |

**A command that cannot start says exactly why**, from what the Main MCP knows. `lnxdev-cli run`:

```text
IN USE BY ANOTHER JOB: nothing more was started
  In use   BD-ESP32
  Used by  codex
  For      PL-ESP32-CI-CD-CT-MULTI-Full-001
  Since    2026-01-15 10:00:00
  Channel  IF-TA-UART-ESP32-0403:6010-B, used by RUN_ID 20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Full-001
  Free     in about 6 min
  To wait  add --wait 600, in seconds
  See all  lnxdev-cli status
```

If a cable or a compiler is missing, it gives an [error before the start](main-mcp.md#errors-before-the-start) instead.

`get_mcp_status` shows the running and the waiting commands as `CLI MCP`. It has no process of its own: the command itself does the work, so its output and ++ctrl+c++ stay in the terminal.

#### Commands That Do Not Ask

!!! warning "Port checks: only run when a job or status needs them"
    The Main MCP looks at the ports only when a job wants the board and when somebody reads the status. It does not see the programs of another Linux account, such as `root`, and it cannot stop a program that starts in the middle of a job.

A command that starts with `lnxdev-` asks the Main MCP. `make` or `openocd` does not. Start it with [`lnxdev-cli use`](#use-from-a-terminal), then it does:

| Typed directly | What the Main MCP can do |
|---|---|
| A program that opens the board: `openocd`, `minicom`, `idf.py flash` | It sees in Linux that the port is open, shows `busy` with the name of the program, and gives the board to nobody |
| A build: `make`, `idf.py build` | **Nothing.** A build opens no port, so nobody can see that it runs. Always use `lnxdev-cli use hello make` |

## What Needs a Lock

<br/>

**Hardware** needs a lock: mostly the **target board**, and the instruments. A **project** needs one while it is built and flashed. Everything else can run side by side, and a pipeline locks by itself.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    A["AI Agent"]
    subgraph Own["LOCK: you work on the hardware yourself"]
        L["lock_device"] --> B["Target Board MCP <br/> Debug MCP <br/> Equipment MCP"] --> U["unlock_device"]
    end
    subgraph Auto["NO LOCK BY YOU: the pipeline does it"]
        P["Pipeline, delegate_work, <br/> build_project"] --> S["Board, instruments, project <br/> status: busy"] --> E["Free after the last run"]
    end
    subgraph Queue["NO LOCK: no device is used"]
        Q["Profiling MCP"]
        M["Local LLM MCP <br/> with a job queue"]
    end
    A ==>|"debug a board"| L
    A -->|"known steps, builds"| P
    A -->|"single job"| Q & M

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class A entry
    class L focus
    class P,Q,M mcp
    class B,S target
    class U,E result
    style Own fill:#e6498011,stroke:#e64980,stroke-width:3px
    style Auto fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style Queue fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! warning "One exception: the tool run_pipeline"
    `delegate_work` and `run_test` lock the devices themselves. If an agent starts a pipeline with the MCP tool `run_pipeline`, it has to lock the board first.

| Sub MCP | Lock it yourself? | Why |
|---|---|---|
| **[Target Board MCP](sub-mcp.md#target-board-mcp)**, Debug MCP | **Yes**, for single tools such as `flash_firmware`, `read_uart_log`, or `run_gdb` | Several calls belong together, and nobody may flash the board between them |
| Equipment MCP | **Yes**, for single measurements | An instrument has one connection and one setting at a time |
| Build MCP | No | `build_project` reserves the project itself |
| Profiling MCP, Local LLM MCP | No | Each job is complete in itself, and no other one can disturb it |
| Git, GitHub MCP | No | They use no hardware |
| **Any of them in a pipeline** | **No**, except for an AI agent with [`run_pipeline`](#who-locks): the board | The run locks its board and instruments, and `get_mcp_status` shows `busy` with the name of the run |

`profile_firmware` belongs to the Profiling MCP but runs on a board, so it needs the lock of the board.

??? question "Board access: why a waiting line is not enough"
    A queue only puts **single calls** in order. To debug, an agent flashes the board, sets a breakpoint, and reads a register: three calls, with time to think in between. With only a queue, the flash of another agent could come between them, and the register would belong to other firmware. The lock keeps the board for the whole time.

??? question "Pipeline status: shows the board, instruments, and current step"
    While a pipeline runs, its board and instruments are `busy`, and the lines below name the pipeline, its `RUN_ID`, and the step. So everyone sees that the board is in use and by which run. The status **shows** it; the lock behind it **prevents** that somebody else gets the board. A `lock_device` meanwhile fails at once and names the run.

    Both are one entry in the Main MCP: it looks whether the status is `idle` and changes it in **one step**, so two jobs never get the same board. See [Who Gets a Device](queue-management.md#who-gets-a-device).

## How a Device Is Given Out

<br/>

```mermaid
flowchart LR
    A["AI Agent <br/> delegates work"] -->|delegate_work| S["Sub Agent, <br/> pipeline"]
    B["AI Agent <br/> debugs itself"] -->|lock_device| L{"Status <br/> of the board <br/> idle?"}
    S -->|locks it| L
    L -->|yes| H["Uses the board"]
    L -->|"no, may wait"| W@{ shape: das, label: "WAITING LINE <br/> first come, first served" }
    L -->|"no, lock_device"| F["Fails at once <br/> and names the holder"]
    W --> L
    H --> R["Released"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class A,B entry
    class S,W,F,R result
    class H,L focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Delegates work** | The pipeline locks the board itself, and can wait for it |
    | **Debugs itself** | The agent calls `lock_device`. If the board is in use, it fails at once and says who has it. A command `lnxdev-cli run` makes room first, within 45 seconds |
    | Waiting line | First come, first served |
    | Released | Also after a failure, and when the connection ends |

#### Who Locks

<br/>

| Work | Who locks | If the device is in use | Release |
|---|---|---|---|
| **`delegate_work`** | The Sub Agent | It waits in line for up to one hour; the report says for whom | After the last run |
| `run_test` | The test itself | It waits in the queue. A repeated test lets others go first between two runs | After each run |
| `lnxdev-mcp-issues` | The test or pipeline itself | It waits in line for up to 10 minutes, then the issue is tried again at the next start | After the last run |
| `collect_logs` with a serial port | The Sub Agent | It waits, as above | After listening for `uart_seconds` |
| `run_pipeline`, `run_gdb`, and other device tools | The AI Agent, with `lock_device` | `lock_device` fails at once | `unlock_device` |
| `lnxdev-cli run`, `lnxdev-cli use` | The command itself, also the instruments | It ends at once, or waits with `--wait`, [behind all others](#commands-come-last) | After the last run, or when an agent or issue needs it |
| [VS Code Debugging](../vs-code-debugging.md) | `lnxdev-cli debug`, which VS Code starts | It waits 10 seconds, then it ends | When you stop debugging, or close VS Code |

A pipeline locks its **instruments** itself in all three cases: with the command, `delegate_work`, and `run_pipeline`.

!!! tip "Board lock: keep it after a failure for debugging"
    A virtual board stops when its lock is released. To debug it afterwards, call `lock_device` before or during the delegated work: the agent then keeps the lock. If its time ends earlier, or with `unlock_device`, the lock goes back to the work that still runs.

#### Lock Rules

<br/>

!!! danger "Unregistered programs: detected only when they open a board port"
    A program that nobody has registered is seen only if it has the port of a board open, see [Commands That Do Not Ask](#commands-that-do-not-ask). Start such programs as below.

| Rule | Behavior |
|---|---|
| One holder | Other requests of `lock_device` fail at once and report who holds the device, why, and until when |
| **Waiting line** | First come, first served. When the device becomes free, the first one in line gets it. Only a job that still waits for something else lets the next one go first. Only [commands](#commands-come-last) are always behind agents and issues |
| **Everything at once** | `delegate_work`, `lnxdev-cli run`, and a GitHub issue tell the Main MCP before the start what they need: the board, its instruments, and the project. They get the board only when all of it is free, so nobody keeps a board while waiting for something else. See [Everything a Job Needs](queue-management.md#everything-a-job-needs) |
| **Each job counts** | Two jobs of the same agent wait for each other like two agents, also when the hardware has two names, such as a board and its debug probe. Only a job on a board that the agent has locked itself can use it at once |
| Repeated tests | Between two runs, others go first; then the test waits up to 10 minutes for its next turn |
| Owner only | Only the connection that locked a device can unlock it |
| Timeout | For `lock_device`: 30 minutes by default, 24 hours at most; call `lock_device` again to extend it |
| Disconnect | The lock ends when the agent's connection closes, also after a crash |
| **Short interruption** | A process that still runs keeps its devices when only its connection to the Main MCP is lost, and connects again by itself |
| Main MCP restarts | Processes that are still running keep their devices; nobody else can take them meanwhile. The [Target Board MCPs](../target-boards.md) start again, so a virtual board has to be flashed again |
| Same pipeline | It runs only once at a time in the same directory, also without a board |

## Register Devices

<br/>

!!! info "Board names: use `BD-<name>` with letters, digits, and `_`"
    Name your boards `BD-<name>`, for example after the processor. The name may contain letters, digits, and `_` between words, such as `BD-ESP32_S3`, and can be used only once on a server. Everything that belongs to a board has the same name, see [Environment Verification](../environment-verification.md).

**Every server is different**: it has other boards, other instruments, and other serial ports. So each server has its own settings, and nothing on this page can be copied without a look at your own devices.

| | Server A | Server B | Server C |
|---|---|---|---|
| **Boards** | `BD-ESP32` | `BD-Linux` | Only the virtual board `BD-Sim_1` |
| **Connected through** | FTDI adapter: JTAG and UART | UART and SSH | Nothing |
| **Instruments** | FTDI adapter, Digilent | Power supply with a network address | None |
| **Files with entries** | `target_boards.toml`, `...ft2232.toml`, `...digilent.toml` | `target_boards.toml`, `...power_supply.toml` | `target_boards.toml` |

#### Where the Settings Are

!!! warning "Private settings: do not commit the real files"
    They describe internal equipment, so do not commit them. An update of the server never changes them. Set `LNXDEV_MCP_CONFIG` to use another path.

All of them are on the server in `~/workspace/mcp/configs/`. The [installation](../linux-server-setup.md#install-from-the-repository) has created the files:

| File | Content |
|---|---|
| **`target_boards.toml`** | Boards; it grows with every board |
| **`BD-<name>.cfg`** | OpenOCD: the debug probe and the processor of one board. Only for boards with JTAG or SWD |
| **`test_equipments.<name>.toml`** | Instruments, one file for each kind: `ft2232`, `ft4232`, `ft232h`, `cp210x`, `digilent`, `saleae`, `power_supply`, `multimeter`, `wifi_sniffer`, and `mock` |
| `server.toml` | Everything else: the [names of the folders](../specification/configuration.md#folders), the [local LLM](local-llm.md), and [repeated tests](github-issue-driven-workflow.md) |

#### Step 1: See What Is Connected

!!! tip "Serial device name: use the name in `/dev/serial/by-id/`"
    `/dev/ttyUSB0` can become `/dev/ttyUSB1` after a restart or when another cable is connected. Then the server talks to the **wrong board**. The long name belongs to the adapter and stays.

Connect the devices, and ask the server. This only looks and writes nothing:

```bash
lnxdev-cli config                    # USB adapters and instruments, and the entries for them
ls -l /dev/serial/by-id/         # serial ports, with names that stay the same
lsusb                            # vendor:product of each USB device, for usb_id
```

#### Step 2: Write the Entries

Take the way that fits your server:

| Your server | Way |
|---|---|
| It is like one of the examples | `lnxdev-cli config --example`, then change the values that it names |
| USB adapters and instruments are connected | `lnxdev-cli config --write` finds them and adds their entries |
| Anything else | Write the entry by hand, with the tabs below |

```bash
lnxdev-cli config --example                                    # list: BD-ESP32, BD-Linux, BD-Bench, ...
lnxdev-cli config --example BD-ESP32                           # only show
lnxdev-cli config --example BD-ESP32 --write                   # add it
lnxdev-cli config --write --board BD-ESP32=/dev/ttyUSB1        # add a board with its UART
lnxdev-cli config --supported                                  # which boards, chips, and instruments are known
lnxdev-cli config --product ft2232=ESP-Prog                    # say what a new FTDI chip is built into
```

None of them changes an entry that exists. An example also adds its pipeline in `mcp/pipeline_runner/`.

=== "UART only"

    The smallest entry: the server can read and write the console of the board.

    ```toml
    # target_boards.toml
    [target.BD-Example]   # choose the name
    description = "What it is, for people"
    serial = "/dev/serial/by-id/usb-..."
    baudrate = 115200
    ```

=== "Microcontroller with JTAG"

    With a debug probe, the server can also flash, reset, read registers, and use GDB. It starts OpenOCD itself, with the file `BD-ESP32.cfg` for the probe and the processor, see [OpenOCD](../development/serial-gdb-crash.md#openocd).

    Here the probe is an FTDI adapter, which is an instrument with an entry of its own. `equipments` makes both **one hardware**: who locks one of them also has the other.

    ```toml
    # target_boards.toml
    [target.BD-ESP32]
    description = "ESP32 at the ESP-Prog"
    serial = "/dev/serial/by-id/usb-FTDI_...-if01-port0"
    openocd = "BD-ESP32.cfg"
    equipments = ["test_equipments.ft2232.toml"]
    ci_ids = ["CI-ESP32-001"]
    cd_ids = ["CD-ESP32-001"]
    channels = ["IF-TA-JTAG-ESP32", "IF-TA-UART-ESP32"]   # openocd gives JTAG, serial gives UART
    ```

    ```toml
    # test_equipments.ft2232.toml
    [equipment.ft2232]
    description = "FT2232H"
    usb_id = "0403:6010"
    board = "ESP-Prog"

    [equipment.ft2232.channels]
    A = ["jtag"]
    B = ["uart"]

    [equipment.ft2232.input_only_pins]
    ADBUS2 = "The TDO buffer of the ESP-Prog drives this pin"
    ```

=== "Board with Linux"

    SSH must work **without a password**; try `ssh root@board.example` first. The power supply can switch the board off and on.

    ```toml
    # target_boards.toml
    [target.BD-Linux]
    description = "Board with Linux"
    serial = "/dev/ttyUSB0"
    ssh = "root@board.example"
    power = { supply = "psu-1", channel = 1, max_current = 1.5 }
    ```

    ```toml
    # test_equipments.power_supply.toml
    [equipment.psu-1]
    description = "Power supply"
    scpi = "psu.example:5025"
    ```

=== "Board on a bench"

    Instruments measure the board, and `limits` says what is right. A test without a limit is left out.

    ```toml
    # target_boards.toml
    [target.BD-Bench]
    description = "Board on the bench"
    serial = "/dev/ttyUSB0"
    equipments = ["test_equipments.digilent.toml", "test_equipments.saleae.toml", "test_equipments.power_supply.toml"]
    power = { supply = "psu-1", channel = 1, max_current = 0.5 }

    [limits.BD-Bench]
    voltage = { min = 3.2, max = 3.4, channel = "IF-EQ-SUPPLY-PSU-1" }   # channel: what measures it
    current = { max = 0.3, channel = "IF-EQ-SUPPLY-PSU-1" }
    ```

    The instruments `digilent`, `saleae`, and `psu-1` need entries in their own files, see [Settings of an Instrument](#settings-of-an-instrument).

=== "Only instruments"

    An instrument that is connected to no board belongs to `NoBoard`. It is no board: nothing is built for it or flashed. The `BOARD_ID` of its tests is `NoBoard`.

    ```toml
    # target_boards.toml
    [target.NoBoard]
    description = "Instruments without a board"
    equipments = ["test_equipments.digilent.toml"]
    ```

    An instrument is either here or at a board, never at both.

=== "No hardware"

    A virtual board runs in QEMU and needs no approval. `BD-Sim_1` is there after the installation.

    ```toml
    # target_boards.toml
    [target.BD-Sim_1]
    description = "QEMU Cortex-M3 board"
    target = "qemu-mps2-an385"
    ```

#### Step 3: Check

```bash
lnxdev-cli config --check            # read the list: is each board and instrument connected?
lnxdev-cli status           # is it free, and is something missing?
```

!!! warning "Setting name: a wrong name is ignored without error"
    `serail = "/dev/ttyUSB0"` gives **no error**: the board then simply has no UART. If something is missing in `get_devices`, compare the names with the tables below.

Changes apply to the next call; nothing has to be restarted. An agent sees the same with `get_devices` and `get_mcp_status`.

| Message | What to do |
|---|---|
| `Not connected` | Check the cable and the power. In WSL, attach the USB device again after each restart |
| `serial ... must be an absolute path such as /dev/ttyUSB0` | `COM3` is a name of Windows. Take the port from step 1 |
| `equipments ... has ft2232, which is in no test_equipments.*.toml` | Add the entry of the adapter, or correct its name |
| `has openocd, which already gives it flash, reset, and GDB` | Remove `gdb` and `target` |
| `has esptool, which needs serial, and no target or openocd` | Add `serial`, and keep only one of them. With a debug probe, use `openocd` |

#### Settings of a Board

All are optional. Write only what is really connected:

<!-- --8<-- [start:board-settings] -->
| Setting | Example | What it gives |
|---|---|---|
| `description` | `"ESP32 at the ESP-Prog"` | Text for people and agents |
| **`serial`** | `"/dev/ttyUSB0"` | UART: read and write the console |
| `baudrate` | `115200` | Speed of the UART |
| **`openocd`** | `"BD-ESP32.cfg"` | Flash, reset, registers, and GDB through a debug probe |
| **`esptool`** | `"esp32s3"` | An ESP32 without a debug probe: flash and reset through `serial`. The value is the chip: `esp32`, `esp32s2`, or `esp32s3`. No registers and no GDB |
| `gdb` | `"localhost:3333"` | Instead of `openocd`: a GDB server that you start yourself. Only GDB |
| **`ssh`** | `"root@board.example"` | Commands on a board with Linux. Keys and ports come from `~/.ssh/config` |
| **`console`** | `"linux"` | Tells that a shell of Linux is open on `serial`. The kernel is then asked [there first](../linux-analysis.md#console-first), and through `ssh` only if it does not answer |
| `console_login` | `{ user = "root", password_file = "~/.config/lnxdev-mcp/BD-Linux.password" }` | Only with `console`, if it asks for a login. The password is in a file of its own, see [Console First](../linux-analysis.md#console-first) |
| `hw_ids` | `["HW-APP-001"]` | The [designs in this board](../hardware/overview.md), each with its version: the PCB, modules, and the logic of an FPGA. Its results name them |
| **`equipments`** | `["test_equipments.ft2232.toml"]` | Instruments that belong to the board, by their file; with `:<name>` behind it if the file has several. They are locked together, and `board_changes` in their file changes the board. A board can have only this, if it [measures others](../target-boards.md#boards-in-use) |
| **`ci_ids`**, **`cd_ids`** | `["CI-ESP32-001"]`, `["CD-ESP32-001"]` | Its builds, and what brings them onto it. A `CD_ID` belongs to exactly one board |
| **`channels`** | `["IF-TA-JTAG-ESP32"]` | Its own [channels](../tools/mcp-id-channel-management.md), without the USB ID. Those of its instruments come from their files |
| `power` | `{ supply = "psu-1", channel = 1, max_current = 0.5 }` | Switches the board on and off. `channel` can be left out; `max_current` is needed. Above `max_current` in ampere, two times one after another, a pipeline switches it off |
| `limits`, a table of its own: `[limits.<BOARD_ID>]` | `voltage = { min = 3.2, max = 3.4, channel = "IF-EQ-SUPPLY-PSU-1" }` | `channel`: what measures it. What the tests `CT-BENCH-*` accept: `min`, `max`, or both, see [Bench](../test-framework/test-equipment.md#bench) |
| `drive` | `{ DIO0 = [0, 1] }` | Levels, `0` or `1`, that a Digilent gives to pins of the board, one after another. Pins: `DIO0` to `DIO15` |
| `target` | `"qemu-mps2-an385"`, `"qemu-esp32"`, `"qemu-arm64-linux"` | A virtual board. It has its own UART and GDB |
<!-- --8<-- [end:board-settings] -->

#### Settings of an Instrument

An instrument is `[equipment.<name>]` in the file of its kind:

<!-- --8<-- [start:instrument-settings] -->
| Setting | Example | For | What it gives |
|---|---|---|---|
| `description` | `"Analog Discovery 2"` | All | Text for people and agents |
| **`usb_id`** | `"0403:6010"` | USB | Tells in the status whether it is connected. In small letters, as `lsusb` shows it |
| `serial_number` | `"..."` | USB | Only if several have the same `usb_id` |
| `usb_port` | `"1-3"` | USB | The place on the USB, only if several have the same `usb_id` and no serial number |
| `board` | `"ESP-Prog"` | All | The product that it is built into |
| **`scpi`** | `"psu.example:5025"`, `"/dev/ttyUSB1"` | Power supply, multimeter | Network address or serial port |
| `query` | `"MEAS:VOLT:DC?"` | Multimeter | What it measures |
| **`digilent`** | `"auto"` | Digilent | With several, the serial number instead of `auto` |
| **`logic2`** | `"127.0.0.1:10430"` | Saleae | The program Logic 2, with its automation server on |
| `sample_rate`, `analog_sample_rate`, `capture_seconds` | `10000000`, `625000`, `1.0` | Saleae | Samples in a second, and how long it records: up to 600 seconds |
| `channels` | `{ A = ["jtag"], B = ["uart"] }` | FTDI | What each channel is used for |
| `input_only_pins` | `{ ADBUS2 = "why" }` | FTDI | Pins that the board drives. They must never be outputs |
| `allow_outputs` | `false` | FTDI, Digilent | `true` lets tests drive its pins |
| `mock` | `true` | Simulated | An instrument of a [virtual board](../tools/virtual-board.md). It has only `description` and `board_changes` |
<!-- --8<-- [end:instrument-settings] -->

!!! danger "Instrument outputs: check connections before `allow_outputs = true`"
    Look at what is connected on **this** server. Two outputs on one pin can damage the board and the instrument.

**What the instrument changes at the board** is in `[equipment.<name>.board_changes]`:

<!-- --8<-- [start:instrument-changes] -->
| Setting | Example | What it does |
|---|---|---|
| **`add_channels`** | `["IF-EQ-SCOPE-DIGILENT-1"]` | The board gets these channels. `[]` for a debug probe: its channels are those of the board |
| `remove_channels` | `["IF-TA-JTAG-ESP32_S3"]` | The board no longer has these channels: the port is now used by the instrument |
| `only_ct` | `["CT-SNIFFER-*"]` | Only these tests fit the firmware that the board has with this instrument |
| `esptool` | `"esp32s3"` | The board is flashed through `serial`, and no more through JTAG |
<!-- --8<-- [end:instrument-changes] -->

An adapter that is only the UART of a board needs no entry of its own: `serial` of the board is enough. Instruments in `target_boards.toml`, as in older versions, still work.

## Use from a Terminal

<br/>

`lnxdev-cli use` reserves a device or a project, runs a command, and releases it when the command has ended:

```bash
lnxdev-cli use --wait 600 BD-ESP32 python -m pytest tests/hil
lnxdev-cli use --wait 600 hello make
```

!!! warning "Device lock: `lnxdev-cli use` waits or is refused"
    While an agent holds the lock through MCP, `lnxdev-cli use` for the same device waits or is refused.

!!! warning "Main MCP: must run to lock devices or start pipelines"
    Without it no device can be locked and no pipeline starts. The error message names the command that starts it.

!!! note "Linux accounts: all users of one `lock_dir` need access"
    One Main MCP serves all accounts that use the same `lock_dir`. All of them must be able to open this directory.

| Goal | Command |
|---|---|
| **See what is in use, by whom, who waits, and which Sub MCPs are free** | `lnxdev-cli status` |
| Reserve a device for one command | `lnxdev-cli use BD-ESP32 openocd -f BD-ESP32.cfg` |
| Reserve a project for one build | `lnxdev-cli use hello make` |
| Check the service, restart it, or read its log | `lnxdev-cli server state`, `restart`, `log` |
| Run it without `systemd` | `lnxdev-main_mcp serve` |
| Run it with another directory than `lock_dir` in `server.toml`, for example to try it out | `lnxdev-main_mcp serve --dir /tmp/try` |

!!! success "Next"
    Try the lock without hardware on the [Virtual Board](virtual-board.md).
