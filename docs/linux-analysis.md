# Linux Analysis

<br/>

!!! abstract "Linux Analysis"
    Find the cause of a problem on a Linux board or on this server. The **kernel** and the **application** are analyzed apart, with different tools.
    [Kernel Analysis](#kernel-analysis) · [App Analysis](#app-analysis)
    For other problems: [Firmware](analysis/firmware-analysis.md) · [Performance](analysis/performance-analysis.md) · [Network](analysis/network-analysis.md) · [Hardware](analysis/hardware-analysis.md)

!!! danger "UART console: most bugs are found here"
    **Always look at the console first.** It works from the first text of the start, also without a network, and often still when the system has crashed.

    | On the console | What it tells | Look at |
    |---|---|---|
    | **`Oops`, `panic`** | The kernel or a driver has crashed, with the function | [`dmesg`](#dmesg) |
    | **A driver reports an error** | A device is missing, or does not answer | [`dmesg`](#dmesg) |
    | **`Out of memory`** | The kernel has stopped a program | [`/proc` and `/sys`](#proc-and-sys) |
    | **The text is wrong, or patterns do not come back** | The UART itself: baud rate, buffer, or cable | [`CT-UART-002`](test-framework/test-interfaces.md#usb-uart-of-the-target-board) |
    | **Text is missing or late** | A lost interrupt, a full buffer, or a task that hangs | [`CT-UART-003`](test-framework/test-interfaces.md#usb-uart-of-the-target-board) |
    | **No start text after a reset** | The board does not start | [`CT-UART-004`](test-framework/test-interfaces.md#usb-uart-of-the-target-board) |

    **A `CT-UART` test that fails comes first, before all other bugs.** Without a working console, nobody sees the others. It becomes a [`BG-UART-<NNN>`](code-modification/bug-management.md), and its fix a [`PT-UART-<NNN>`](code-modification/patch-management.md). A message that is found after another failed test belongs to the `BUG_ID` of that test.

```mermaid
flowchart TB
    P["Something fails"] --> C["UART CONSOLE <br/> dmesg, then /proc and /sys"]
    C --> Q{"Does the kernel <br/> report a problem?"}
    Q -->|yes| K["KERNEL ANALYSIS <br/> driver, memory, heat, <br/> interrupts, scheduler"]
    Q -->|no| A["APP ANALYSIS <br/> crash, memory, <br/> threads, slow functions"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef kernel fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class P,Q entry
    class C focus
    class K kernel
    class A result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **UART console** | Always the first look. Most problems are already explained there |
    | Kernel analysis | The kernel or a driver is the cause: every program on the board can suffer |
    | App analysis | The kernel is fine, so the mistake is in one program |

!!! info "Linux analysis: two goals"
    | Goal | Question | Begin with |
    |---|---|---|
    | **A stable system** | Does it run for days without a crash, a lost device, or full memory? | [`dmesg`, `/proc`, and `/sys`](#kernel-analysis) on the console; for a program [memcheck](test-framework/test-tools.md#memcheck) and [helgrind](test-framework/test-tools.md#helgrind) |
    | **Performance** | Is it fast enough, and what is slow? | The [Profilers](test-framework/profilers.md), such as [perf](test-framework/profilers.md#perf) |

    Make it stable first: times of a system with errors tell little.

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Kernel** | The core of Linux: drivers, memory, network, and which program runs when |
    | **App** | A program that runs on top of the kernel, such as your own application |
    | **UART console** | The serial line on which a board prints its start, and on which a shell takes commands |
    | **`dmesg`** | Shows the messages of the kernel, for example of a driver that has failed |
    | **`/proc`, `/sys`** | Files that the kernel makes up when they are read: memory, load, temperature, devices |
    | **Trace** | A list of events with exact times, such as each interrupt |

??? question "Kernel analysis: why the kernel is analyzed apart"
    | Reason | Example |
    |---|---|
    | **The tools are different** | `gdb` and `valgrind` look into one program, and see nothing of a driver |
    | **The permissions are different** | A program can be examined by its user; most of the kernel only by an administrator |
    | **An app can look guilty** | A program stops with a read error, but the memory card is broken. Only `dmesg` tells it |

## Kernel Analysis

<br/>

Go from the top to the bottom, and stop as soon as the cause is found. **Most of the time, the first two steps on the console are enough.**

| Order | Tool | Question | Needs | How |
|---|---|---|---|---|
| **1** | **`dmesg`** | **What has the kernel reported?** | Console or SSH | [get_kernel_log](#dmesg), and automatically after a failure |
| **2** | **`/proc`, `/sys`** | **How are memory, load, heat, network, and USB now?** | Console or SSH | [get_kernel_state](#proc-and-sys), and automatically after a failure |
| 3 | `ftrace` | Which program ran when, and which interrupts came? | `root` | [`--with ftrace`](test-framework/profilers.md#ftrace) |
| 4 | eBPF | How long did each program wait for a processor? | `root` | [`--with bpftrace`](test-framework/profilers.md#bpftrace-ebpf) |
| 5 | LTTng | The same over a longer time, together with events of your app | Session daemon | [`--with lttng`](test-framework/profilers.md#lttng) |

### Console First

The server asks a board in this order:

```mermaid
flowchart LR
    Q["get_kernel_log, <br/> or a failed run"] --> U["1. UART CONSOLE"]
    U -->|answers| R["Messages <br/> and state"]
    U -->|no answer| S["2. SSH"]
    S --> R

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class Q,S entry
    class U focus
    class R result
```

??? question "UART console: why the console comes before SSH"
    | | UART console | SSH |
    |---|---|---|
    | **Works without a network** | **Yes** | No |
    | **Works while the board starts** | **Yes** | Only after the login service has started |
    | **Shows the last words of a kernel that stops** | **Yes** | No, the connection is lost |
    | Speed | About 11 KB in a second, so the newest 300 messages are read | Fast, all messages |

!!! warning "Linux board: only for a board with Linux"
    The server types commands on this port. Leave `console` out for a board without Linux, such as an ESP32: its firmware would receive the text.

Tell the server that a shell of Linux is open on the serial port:

```toml
# target_boards.toml
[target.BD-Linux]
serial = "/dev/ttyUSB0"
console = "linux"            # Linux answers on this port
console_login = { user = "root", password_file = "~/.config/lnxdev-mcp/BD-Linux.password" }   # optional: if it asks for a login
ssh = "root@board.example"   # optional: used if the console does not answer
```

If the board shows `login:`, write its password into a file on the server that only your account can read:

```bash
(umask 077; read -rsp "Password: " word; printf '%s\n' "$word" > ~/.config/lnxdev-mcp/BD-Linux.password)
```

!!! danger "Console password: the password stays in this file"
    It is never written into `target_boards.toml`, a log, a result, or the saved settings, and an AI agent does not see it. A file that other accounts can read is refused. A login that fails is not tried again by itself, so that the account does not get locked.

!!! tip "Virtual Linux board: try it without a board"
    [`BD-Sim_Linux`](tools/virtual-board.md#virtual-board-with-linux) is a virtual ARM64 board whose Linux answers on the console.

| `console_login` | Default | Meaning |
|---|---|---|
| `user` | Needed | The account on the board |
| `password_file` | None | The file with the password in one line. Leave it out if the account has none |

### dmesg

!!! note "`qemu-system-arm: potentially unexpected fatal signal 6`"
    The firmware of a **virtual board** has locked up, and QEMU ends with an abort. The server is not broken. The unit tests of this project do it once on purpose; otherwise read `get_crash_dump` of the virtual board.

!!! warning "Kernel messages: this user may not read them"
    Ubuntu shows them only to administrators, because they can help an attacker. WSL shows them to everybody. To allow it on the server, also after a restart, an administrator runs:

    ```bash
    echo "kernel.dmesg_restrict = 0" | sudo tee /etc/sysctl.d/60-lnxdev.conf
    sudo sysctl --system
    ```

    Then **every** user of the server can read them. Without it, everything else still works, only `get_kernel_log` and `diagnose.dmesg` of the server do not. A board is not affected.

Shows what the kernel and its drivers have reported.

| About | Details |
|---|---|
| **AI agent** | `get_kernel_log()` for this server, `get_kernel_log("BD-Linux")` for a board that is locked |
| `level` | `err`, `warn` (default), or `info` |
| `limit` | The newest 100 messages, up to 1000. **`older_not_shown`** in the answer says how many more there are |
| Always shown | A lost USB device, a program that crashed, full memory, and a disk error, also if the kernel gives them a low level |
| **In a pipeline** | Automatically after a failure: `diagnose.dmesg` for the server, `diagnose.dmesg-board` for the board. The report shows the errors and warnings, and the files `run-001-log-dmesg.log` and `run-001-log-dmesg-board.log` have every message of the run |
| Left out with `warn` | What `usbipd` writes for each ended read, such as `vhci_hcd: unlink->seqnum`. In WSL there are thousands, and they hid the real warnings |
| Always left out | Two messages that WSL repeats all the time: `CheckConnection`, and `dxgkio_...: Ioctl failed` of its graphics driver |

!!! example "Kernel log: a prompt for the agent"
    The test on BD-Linux failed. Read its kernel log first, and tell me whether a driver is the cause.

??? tip "VS Code Task: Remote: Kernel Log"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Remote: Kernel Log`** |
    | **What it does** | Shows warnings and errors of the kernel of this server |
    | **Then you see** | Time, level, and text of each message |
    | A board with Linux | In a terminal: `lnxdev-cli kernel <BOARD>` |

### /proc and /sys

Shows how the kernel is doing at this moment.

| About | Details |
|---|---|
| **AI agent** | `get_kernel_state()`, or `get_kernel_state("BD-Linux")` |
| **In a pipeline** | Automatically after a failure. The files are `run-001-log-dmesg.log` and `run-001-log-proc-sys.log`; the report names only what is unusual |
| Other files of `/proc` and `/sys` | [`collect_logs`](tools/local-llm.md), or `step info --uart "cat /proc/interrupts"` |

`warnings` has only what is unusual:

| Warning | When | Often the reason for |
|---|---|---|
| **Memory** | Less than 5% is free | Programs that disappear |
| **Disk** | More than 95% is used | Logs and results that are missing |
| **Heat** | Above 90 °C | A processor that slows down or switches off |
| **Waiting** | Programs waited more than 40% of the last 10 seconds for the processor, memory, or disk | Tests that are too late |
| **Network errors** | The counter of a connection is not 0 | Lost packets, a bad cable |

??? tip "VS Code Task: Remote: Kernel State"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Remote: Kernel State`** |
    | **What it does** | Shows memory, load, temperature, network errors, disk, and USB of this server |
    | **Then you see** | One value for each line, and a warning if one is bad |
    | A board with Linux | In a terminal: `lnxdev-cli kernel <BOARD> --state` |

### Trace the Kernel

!!! warning "Kernel tracing: it needs permissions"
    `ftrace`, `bpftrace`, and LTTng need permissions that the server does not give to its own programs. LTTng can record the events of a program without them. They were tried there by hand: `ftrace` and `bpftrace` as `root`, LTTng with the events of a program, but not with those of the kernel. On a board, run them through SSH.

Use a trace only if `dmesg`, `/proc`, and `/sys` have not shown the cause, for example when a program is sometimes a few milliseconds late:

```bash
step late --with ftrace   ./app     # which program ran instead, and which interrupts came
step wait --with bpftrace ./app     # how long each program waited, added up in the kernel
step long --with lttng    ./app     # a trace over a longer time
```

## App Analysis

<br/>

!!! tip "strace: the border"
    `strace` shows each call from an app to the kernel. If such a call returns an error or takes very long, continue with the [Kernel Analysis](#kernel-analysis).

The kernel is fine, but one program is wrong or slow. These tools need no administrator, except for `tcpdump`:

| Question | Tool | Kind |
|---|---|---|
| **Where did it crash?** | [gdb](test-framework/test-tools.md#gdb) | Mistake |
| **Is memory used wrongly?** | [memcheck](test-framework/test-tools.md#memcheck) | Mistake |
| **Do threads disturb each other?** | [helgrind](test-framework/test-tools.md#helgrind) | Mistake |
| **What does it ask the kernel for, and where does it wait?** | [strace](test-framework/test-tools.md#strace) | Mistake |
| Which library functions does it call? | [ltrace](test-framework/test-tools.md#ltrace) | Mistake |
| Which packets does it send? | [tcpdump](test-framework/test-tools.md#tcpdump) | Mistake |
| **Which function needs the time?** | [perf](test-framework/profilers.md#perf), [gprof](test-framework/profilers.md#gprof), [uftrace](test-framework/profilers.md#uftrace) | Slow |
| **How much of the processor and disk does it use, second by second?** | [pidstat](test-framework/profilers.md#pidstat) | Slow |
| Who asks for the memory? | [massif](test-framework/profilers.md#massif) | Slow |

!!! success "Next"
    Every tool has its own section in [Test Tools](test-framework/test-tools.md) and [Profilers](test-framework/profilers.md). How the automatic check after a failure appears in a report is in [Pipeline Runner](tools/pipeline-runner.md#run-with-mcp).
