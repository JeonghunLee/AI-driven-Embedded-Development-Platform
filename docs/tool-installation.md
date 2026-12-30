# Tool Installation

<br/>

!!! abstract "Tool Installation"
    The programs that the tests need on the server: see what is missing with the checklist, then install it.
    Before: [Linux Server Setup](linux-server-setup.md) · Next: [AI Agent Setup](ai-agent-setup.md)

The tests need programs on the server: debuggers, simulators, KiCad, drivers. **`Host Setup-2: Install on Server` already asks for the missing ones** at its end. Later, do it with the two [Remote Tasks](#the-checklist). A few programs must be **downloaded by hand**, because their makers allow it only to people.

```mermaid
flowchart LR
    CHECK["CHECKLIST <br/> what is missing?"] --> AUTO["1. Automatic <br/> Ubuntu, KiCad, <br/> ESP32 and PCB tools"]
    CHECK --> HAND["2. Download by hand <br/> Digilent"]
    CHECK --> OWN["3. A way of its own <br/> Ollama"]
    CHECK --> PERM["4. Permission <br/> UART, tcpdump, perf"]
    HAND -->|file in Downloads| TASK["Remote Setup-2: Install <br/> Missing Tools"]
    AUTO --> TASK
    TASK --> OK["Ready"]
    OWN & PERM -->|you type it| OK

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class CHECK focus
    class AUTO,TASK mcp
    class HAND,OWN,PERM entry
    class OK result
```

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Package** | A program that Ubuntu installs and updates itself |
    | **Repository** | A place where Ubuntu finds packages. KiCad has one of its own, because that of Ubuntu is too old |
    | **`.deb` file** | A package that you download as a file |

??? question "Tool installation: why it is important"
    A test needs its programs. If one is missing, the test fails or is skipped, and this looks like a problem of the board. The checklist shows it **before** you search in the wrong place.

## The Checklist

<br/>

!!! danger "VS Code Tasks: Host or Remote?"
    VS Code has **two windows with two different `tasks.json`**. The first word of a Setup Task says where it belongs:

    | | **VS Code Host** | **VS Code Remote** |
    |---|---|---|
    | **Runs on** | Your PC, Windows or Linux | The Linux server |
    | **Open in VS Code** | This repository | `~/workspace`, with Remote-SSH |
    | **Bottom left of the window** | No server name | `SSH: dev-server` |
    | **File with the tasks** | `.vscode/tasks.json` of this repository | `~/workspace/.vscode/tasks.json` |
    | **Tasks** | `Host Setup-1`, `Host Setup-2` | **`Remote Setup-1`, `Remote Setup-2`** |
    | **When** | First: [Linux Server Setup](linux-server-setup.md#vs-code-host-tasks) | **This page** |

!!! tip "Remote task: start it"
    1. Press ++f1++, select **Remote-SSH: Connect to Host**, then `dev-server`, and open the folder `~/workspace`. Here VS Code itself says "Host" for the server.
    2. Select **Terminal → Run Task**, then the task. If it is not in the list, you are in VS Code Host (your PC).
    3. Answer in the terminal below: `Remote Setup-2` asks what to install, and for your password on the server.

    All tasks of both windows are in [VS Code Tasks](vs-code-tasks.md).

Use the **Remote Tasks** in this order. The command in the last column does the same in a terminal of the server:

| Order | Task | What it does | Terminal |
|---|---|---|---|
| **1** | **`Remote Setup-1: Checklist`** | Shows what is there and what is missing: programs, permissions, and [the devices in the settings](#settings-and-devices). It changes nothing | `lnxdev-cli config --check` |
| **2** | Your browser | [Download](#download-by-hand) the files that the checklist names, with their links; only with a Digilent device | - |
| **3** | **`Remote Setup-2: Install Missing Tools`** | **Asks what to install**, and installs it: packages, downloaded files, ESP32 tools (with Docker only OpenOCD, GDB, QEMU, and esptool, because Docker builds the firmware), PCB tools, Pandoc, and [permissions](#permissions). Packages, files, and permissions need your password | `lnxdev-cli config --check --install` |
| **4** | `Remote Setup-1: Checklist` again | Shows what is left, such as [a way of its own](#a-way-of-its-own) | `lnxdev-cli config --check` |

!!! example "Screen: the checklist of a server"
    The programs, designs, and permissions of a server in WSL. Everything is installed. `usbmon` is not possible in WSL, `nsys` and `ncu` need an NVIDIA GPU that Linux can see, `cyclictest` waits for your [permission](#permissions), and `trace-cmd` and `bpftrace` work only for root. The colors were added for this page. The list goes on with [the devices](#settings-and-devices).

    ![Checklist with 61 entries in 17 groups: cyclictest, trace-cmd, and bpftrace have no permission, usbmon and the two for an NVIDIA GPU are not possible, all others are OK](imgs/setup_checklist.png)

    | On the screen | Meaning |
    |---|---|
    | First column | `[x]` ready, `[ ]` something to do, `[-]` not needed or not possible here |
    | **Name** | The program or permission. A name with `design`, such as `ESP32-S3 design`, means the files of a reference board. Without them, the tests of this board are skipped |
    | **State** | See the table below |
    | Last column | What you need it for. If you do not need this, you can leave it out |
    | **Below the list** | What is missing, divided into the same four kinds as this page |

??? example "Missing tools: the end of the checklist"
    An example of a new server. Each part tells you what to do:

    ```text
    56 of 63 are ready or not needed.

    Automatic: the task "Remote Setup-2: Install Missing Tools" in VS Code Remote (Linux server), or lnxdev-cli config --check --install
      gdb ngspice kicad
      lnxdev-cli install esp-idf

    Download by hand in a browser, then start the same task:
      Adept Runtime     digilent.adept.runtime_*amd64.deb
                        https://digilent.com/reference/software/adept/runtime-previous-versions
      WaveForms SDK     digilent.waveforms_*amd64.deb
                        https://digilent.com/reference/software/waveforms/waveforms-3/previous-versions

    With a way of its own:
      ollama            See the page Local LLM of the documentation

    Permissions, which only you decide; the same task offers those with a command:
      tcpdump           sudo setcap cap_net_raw,cap_net_admin=eip "$(command -v tcpdump)"     # every user can then see all packets
    ```

### Settings and Devices

The second part of the list compares the settings in `mcp/configs` with what is really connected, and looks whether the [cross compilers](toolchains.md) of each project are there. It opens no device.

!!! info "`BD-ESP32`: it is only an example"
    Every board in your settings is checked in the same way. Its name is `BD-<name>`. You choose it in `mcp/configs/target_boards.toml`, see [where the name is set](workspace-structure.md#automate-a-board):

    | Name | Meaning |
    |---|---|
    | **`BD-<name>`** | Any real board with UART, SSH, JTAG, or SWD, such as `BD-ESP32` or `BD-Linux` |
    | `BD-Sim_<name>` | A virtual board in QEMU, such as `BD-Sim_1` |

    Each connection of a board has its own line. To add your board, see [Example Settings](workspace-structure.md#example-settings).

The screens of this page come from a server with an ESP32:

```text
Instruments in the settings
  [x] digilent          Connected            Analog Discovery 2, 0403:6014
  [x] ft2232            Connected            FT2232H on ESP-Prog, 0403:6010
  [x] wifi-sniffer      Connected            ESP32-S3 that listens to the Wi-Fi of the board on ESP32-S3-DevKitC-1, 303a:4001

Boards in the settings
  [x] BD-Sim_1          No hardware needed   Virtual UART and GDB, QEMU
  [x] BD-ESP32          Connected            USB-UART, ft2232
  [x] BD-ESP32          Connected            USB-JTAG or SWD, ft2232
```

!!! example "Screen: the devices of a server"
    The end of the same list. Everything in the settings is connected, so tests with real hardware can start. One more USB device is connected, but not in the settings.

    ![Three instruments and the two real boards are connected, the three virtual boards need no hardware, and a CP2102N is not in the settings](imgs/setup_checklist_devices.png)

    | On the screen | Meaning |
    |---|---|
    | **Instruments in the settings** | The three USB devices are in the settings, and Linux sees them |
    | **Boards in the settings** | One line for each connection of each `BD-<name>`. Here `BD-ESP32` has a UART and a JTAG. Both use the `ft2232`, so without it both are `Not connected` |
    | `No hardware needed` | The virtual boards `BD-Sim_1`, `BD-Sim_ESP32`, and `BD-Sim_Linux` can be tested at once |
    | `Used as an instrument` | The `BD-ESP32_S3` is not tested: it is the `wifi-sniffer` |
    | **Connected, but new** | Linux sees a USB device that nobody has described. Here it is the second USB port of the ESP32-S3 board, with the chip CP2102N. The tests do not need it, so it can stay like this. If the ESP32-S3 is a board with JTAG, `303a:1001` is here instead: it is the JTAG inside the chip, and needs no entry either |
    | **Below the list** | What to do. If something is `Not connected`, also the commands for Windows that attach a device to WSL again |

| State | Meaning | What to do |
|---|---|---|
| `Connected` | It is in the settings, and Linux sees it | Nothing |
| `No hardware needed` | A virtual board | Nothing |
| `Found` | The folder of a [cross compiler](toolchains.md) that `target_tools/<PROJECT>.toml` names is there | Nothing |
| `Not installed` | The project `esp32-test-firmware` is there, but not its tools, or another compiler that belongs into `target_tools` | Nothing, if you do not build this project. Otherwise install it, such as with `lnxdev-cli install esp-idf` |
| **`Not connected`** | It is in the settings, but Linux does not see it | Check cable and power. In WSL, attach it again with `usbipd` |
| **`Not in the settings`** | It is connected, but nobody has described it | `lnxdev-cli config --write` |
| **`Wrong`** | A pipeline or an ID has a mistake, or the folder of a cross compiler does not exist | Correct the file that is named in the line |
| `Not checked` | Only a test can tell, such as a board with `ssh` | Run a test |

### States of the Programs

<br/>

!!! warning "Program permissions: never set automatically"
    Some of them let every user of the server see all network packets or USB transfers. So `Remote Setup-2: Install Missing Tools` gives a permission only if you choose its number. Enter alone never does.

!!! danger "`usbmon`: it does not work in WSL"
    The kernel of WSL is built without it, and no installation changes this. The checklist shows `[-]` and `not possible`. To record USB transfers, use a computer with only Linux. All other tools of this page also work in WSL. See all [limits of WSL](why-linux.md#limits-of-wsl).

| State | Meaning | What to do |
|---|---|---|
| `OK` | It is there, and this account may use it, also if no device in the settings needs it yet | Nothing |
| **`MISSING`** | It is not installed | See below the list how to get it |
| **`NO PERMISSION`** | It is installed, but this account may not use it | Decide yourself: choose it by its number in `Remote Setup-2: Install Missing Tools`, or type the command at the end of the list |
| `not needed` | It is not installed, and nothing in the settings uses it | Nothing. For the Digilent programs, the links are below the list |
| `not possible` | This server does not have what it needs, such as `usbmon` in the kernel of WSL, or an NVIDIA GPU for `nsys` | For `usbmon`, use a server with Linux and without WSL. For `nsys`, see [NVIDIA GPU Profilers](test-framework/profilers.md#nvidia-gpu-profilers) |

## Install

<br/>

There are four ways, the same as in the picture above. The checklist says which one a program needs:

### Automatic

<br/>

??? tip "VS Code Task: Remote Setup-1: Checklist"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Remote Setup-1: Checklist`** |
    | **What it does** | Compares the server with the checklist. It installs nothing |
    | **It asks for** | Nothing |
    | **Then you see** | Each program with `[x]` or `MISSING`, then the devices of the settings |
    | In a terminal | `lnxdev-cli config --check` |

??? tip "VS Code Task: Remote Setup-2: Install Missing Tools"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Remote Setup-2: Install Missing Tools`** |
    | **What it does** | Installs what is missing, only what you choose |
    | **It asks for** | The numbers of the programs, then your password on the server |
    | **Then you see** | The same list again, with fewer `MISSING` |
    | In a terminal | `lnxdev-cli config --check --install` |

`Remote Setup-2: Install Missing Tools` installs all of these.

<!-- tools:automatic -->

| Group | Program | What you need it for | Package |
|---|---|---|---|
| **Linux Server** | `python3-venv` | Install this server and the PCB tools | `python3-venv` |
|  | `ssh` | Connection of the AI agents and to boards with Linux | `openssh-client` |
| **Source Control** | `git` | Versions of your source; in VS Code: Source Control | `git` |
| **GitHub** | `gh` | [Pull requests, and the state of the CI](github-docker-setup.md#gh) | `gh` |
|  | `crontab` | [Look for new GitHub issues every 10 minutes](github-docker-setup.md#github-issues) | `cron` |
| **Toolchains** | `gcc` | Build programs of the server | `gcc` |
|  | `g++` | Build FastCap, a PCB tool | `g++` |
|  | `cmake` | Build FastCap, a PCB tool | `cmake` |
|  | `make` | Build the source of a project | `make` |
|  | `arm-none-eabi-as` | Build the example firmware of the virtual board | `binutils-arm-none-eabi` |
| **Target Boards - Virtual Board** | `qemu-system-arm` | Virtual Cortex-M3 board | `qemu-system-arm` |
| **Hardware Verification - PCB** | `kicad-cli` | Check a design, and make the files for the factory | `kicad` from `ppa:kicad/kicad-10.0-releases` |
|  | `gerbv` | Check the files for the factory | `gerbv` |
|  | `ngspice` | Simulate an analog circuit | `ngspice` |
| **Hardware Verification - RTL and Waveform** | `iverilog` | Simulate the logic of an FPGA; its waveform opens in GTKWave | `iverilog` |
|  | `gtkwave` | Waveforms (.vcd) as a graph; in VS Code: VaporView | `gtkwave` |
| **Test Interfaces** | `lsusb` | Is the USB device connected? | `usbutils` |
|  | `setfacl` | Allow one user to use a device | `acl` |
| **Test Tools - Debug** | `openocd` | Flash and debug through JTAG or SWD; in VS Code: Run and Debug | `openocd` |
|  | `gdb-multiarch` | Debug a board; in VS Code: Run and Debug | `gdb-multiarch` |
|  | `gdb` | Crash of a program | `gdb` |
| **Test Tools - Tools** | `strace` | Calls of the kernel | `strace` |
|  | `ltrace` | Calls of libraries | `ltrace` |
|  | `valgrind` | memcheck, helgrind, massif, and callgrind; callgrind as a graph: KCachegrind | `valgrind` |
|  | `tcpdump` | Record network packets; the file opens in Wireshark | `tcpdump` |
|  | `tshark` | What is in the recorded packets; Wireshark without a window | `tshark` |
| **Profilers - System** | `perf` | Functions that need the CPU; as a graph: speedscope | `linux-tools-generic` |
|  | `time` | Time and memory of a program | `time` |
|  | `gprof` | Time and calls of each function | `binutils` |
|  | `uftrace` | Exact time of each call of a function; as a graph: Perfetto | `uftrace` |
|  | `vmstat` | Load of the server | `procps` |
|  | `pidstat` | Which process loads the processor, and which the disk; also iostat | `sysstat` |
|  | `fio` | Speed of the disk | `fio` |
|  | `iperf3` | Speed of the network | `iperf3` |
|  | `systemd-analyze` | What was slow when the server started; draws a picture | `systemd` |
| **Profilers - Kernel** | `cyclictest` | How late Linux reacts; the test draws a picture | `rt-tests` |
|  | `trace-cmd` | What happens inside the kernel (ftrace), only for root; as a graph: KernelShark | `trace-cmd` |
|  | `bpftrace` | Small programs inside the kernel (eBPF); works only for root | `bpftrace` |
|  | `lttng` | Events that programs send (LTTng); as a graph: Trace Compass | `lttng-tools` |
|  | `babeltrace2` | Read the events of LTTng | `babeltrace2` |

<!-- /tools:automatic -->

### Download by Hand

<br/>

!!! warning "Tool downloads: no program may download these"
    Digilent lets only people download them, and nobody else may publish them. `apt` does not have them either. So you get them in a browser: if they are not installed, the checklist shows both links, also without such a device in the settings. The task then finds them in your folder **Downloads** and installs them.

<!-- tools:download -->

| Group | Program | What you need it for | Download page and file |
|---|---|---|---|
| **Test Equipment** | `Adept Runtime` | USB connection to a Digilent device | [Open](https://digilent.com/reference/software/adept/runtime-previous-versions), `digilent.adept.runtime_*amd64.deb` |
|  | `WaveForms SDK` | Measure with a Digilent device; its waveform opens in GTKWave | [Open](https://digilent.com/reference/software/waveforms/waveforms-3/previous-versions), `digilent.waveforms_*amd64.deb` |

<!-- /tools:download -->

1. Open both pages, and take the files for **Linux 64-bit** that end with `amd64.deb`. Which entry is the right one is explained in [Download the Digilent packages](tools/sub-mcp.md#download-the-digilent-packages).
2. Leave them in **Downloads**: `~/Downloads` on the server, or the folder Downloads of Windows with WSL. For another server, copy them there: `scp digilent.*.deb dev-server:Downloads/`.
3. Run `Remote Setup-2: Install Missing Tools`. It checks that the files are really these packages, and installs both. Without a Digilent device in the settings, choose their number in the list; Enter alone does not install them.

### A Way of Its Own

<br/>

**`Remote Setup-2: Install Missing Tools` also installs these tools.** It shows a numbered list, and you choose:

```text
What shall be installed?

   1  Packages: gtkwave fio (asks for your password)
   2  fasthenry, fastcap, pcb-python: lnxdev-cli install copper (230 MB)
   3  Linux for ARM64: lnxdev-cli install linux-board (15 MB)  (only if you want it)
   4  ESP32 tools: lnxdev-cli install esp-idf (0.3 GB with Docker, else 6 GB)  (only if you want it)
   5  wifisniffer: lnxdev-cli install wifi-sniffer (20 MB, only the source)  (only if you want it)

Numbers such as "1 3", Enter for 1 to 2, 0 for nothing:
```

**Enter** installs everything that is missing, without the tools that your settings do not need. In a script, without a terminal, it does the same. **0** installs nothing, and you can do it later. To leave out the question in `Host Setup-2: Install on Server`, type `python scripts/install_server.py <server> --no-tools`.

| Only if you want it | It becomes `MISSING`, and Enter installs it too |
|---|---|
| Linux for ARM64 | When a virtual board with Linux is in your settings, such as `BD-Sim_Linux` |
| ESP32 tools | When an ESP32 is in your [settings](workspace-structure.md#automate-a-board), also a virtual one |
| Wi-Fi sniffer, GNU Radio, openEMS, Xyce | Never: choose its number |

`nsys` and `ncu` are only for an NVIDIA GPU. The checklist looks for the GPU: without one that Linux can see, they are `not possible`. With one, they are `MISSING` until you install them from the page of NVIDIA, see [NVIDIA GPU Profilers](test-framework/profilers.md#nvidia-gpu-profilers).

The Wi-Fi sniffer brings only the source of its firmware, [wifisniffer](https://github.com/JeonghunLee/wifisniffer).

!!! warning "Wi-Fi sniffer: it replaces the firmware of the ESP32-S3"
    The installation does not write it. You do that yourself, when you do not need the firmware on this board any more.

<!-- tools:own -->

| Group | Program | What you need it for | How |
|---|---|---|---|
| **Linux Server** | `pandoc` | Reports as Word and other files | `lnxdev-cli report install` |
| **Local LLM** | `ollama` | Easy work of the agents | See the page Local LLM of the documentation |
| **Toolchains** | `docker` | Build a project in a container | `lnxdev-cli install docker` |
| **Target Boards - Virtual Board** | `Linux for ARM64` | Virtual board with Linux, for PL-Sim_Linux-CD-CT-UART-Boot-001 | `lnxdev-cli install linux-board` |
| **Target Boards - ESP32** | `ESP32 tools` | Flash and debug an ESP32, also the virtual one; without Docker, also build | `lnxdev-cli install esp-idf` |
| **Hardware Verification - PCB** | `host tools` | KiCad, ngspice, and Gerbv in Docker | `lnxdev-cli install host-tools` |
|  | `KiCad libraries` | Symbols and footprints, to draw your own circuits | `lnxdev-cli install libraries` |
|  | `fasthenry` | Resistance and inductance of a track | `lnxdev-cli install copper` |
|  | `fastcap` | Capacitance between tracks | `lnxdev-cli install copper` |
|  | `pcb-python` | Impedance of a track from the layers of the board | `lnxdev-cli install copper` |
|  | `gnuradio-python` | Frequencies of a signal, with GNU Radio (2.4 GB) | `lnxdev-cli install gnuradio` |
|  | `openems-python` | Fields of fast signals, with openEMS (3 GB) | `lnxdev-cli install openems` |
|  | `Xyce` | Simulate a very large circuit | `lnxdev-cli install xyce` |
| **Hardware Verification - RTL and Waveform** | `cocotb` | Python part of the same simulation | It comes with the server, by the task Host Setup-2: Install on Server |
| **Target Reference Boards** | `AM62A7 design` | Board of TI to start an own one from, for the tests of PL-AM62A7_Custom-DV-MULTI-Design-001 | `lnxdev-cli install boards` |
|  | `ESP32-S3 design` | Board of Espressif to start an own one from, for the tests of PL-ESP32_S3_Custom-DV-MULTI-Design-001 | `lnxdev-cli install boards` |
| **Test Equipment** | `wifisniffer` | Record the Wi-Fi of a board with an ESP32-S3; the file opens in Wireshark | `lnxdev-cli install wifi-sniffer` |
| **Test Tools - Tools** | `usbmon` | Record USB transfers, the kernel must have it; the file opens in Wireshark | `sudo modprobe usbmon` |
| **Profilers - NVIDIA GPU** | `nsys` | Nsight Systems, only for NVIDIA: when the CPU and the GPU work; draws a time line | Download: https://developer.nvidia.com/nsight-systems/get-started |
|  | `ncu` | Nsight Compute, only for NVIDIA: why one CUDA kernel is slow; as a graph: its window | Download: https://developer.nvidia.com/tools-overview/nsight-compute/get-started |

<!-- /tools:own -->

!!! danger "`usbmon`: not in WSL"
    `usbmon` needs a computer with only Linux. In WSL, `sudo modprobe usbmon` fails.

See [ESP32](tools/esp32.md) and [Local LLM MCP](tools/local-llm.md). The ESP32 tools have an OpenOCD of their own, and the virtual ESP32.

### Permissions

<br/>

!!! warning "Tool permissions: never set automatically"
    Some of them let every user of the server see all network packets or USB transfers. So `Remote Setup-2: Install Missing Tools` shows each one with its command, and gives it only if you choose its number. Enter alone never does.

!!! info "Tool permissions: when they begin to work"
    `serial ports` and `cyclictest` need a restart of the server, because the Main MCP keeps the old rights until then. In WSL, that is `wsl --shutdown` on Windows. `trace-cmd` and `bpftrace` are only for root, so they are not offered.

<!-- tools:permission -->

| Group | Program | What you need it for | Command |
|---|---|---|---|
| **Test Interfaces** | `serial ports` | Read and write the UART | `sudo usermod -aG dialout "$USER"` |
| **Test Tools - Tools** | `tcpdump` | Record network packets; the file opens in Wireshark | `sudo setcap cap_net_raw,cap_net_admin=eip "$(command -v tcpdump)"` |
|  | `usbmon` | Record USB transfers, the kernel must have it; the file opens in Wireshark | `sudo setfacl -m "u:$USER:r" /dev/usbmon*` |
| **Profilers - System** | `perf` | Functions that need the CPU; as a graph: speedscope | `sudo sysctl kernel.perf_event_paranoid=2` |
| **Profilers - Kernel** | `cyclictest` | How late Linux reacts; the test draws a picture | `echo "$USER - rtprio 80" | sudo tee /etc/security/limits.d/lnxdev.conf` |
|  | `trace-cmd` | What happens inside the kernel (ftrace), only for root; as a graph: KernelShark | `Only root can use it: run it on a board through SSH, or by hand with sudo` |
|  | `bpftrace` | Small programs inside the kernel (eBPF); works only for root | `Only root can use it: run it on a board through SSH, or by hand with sudo` |

<!-- /tools:permission -->

## Lists of Packages

<br/>

!!! info "Package lists: why several files"
    Each one belongs to an environment of its own. An update of the PCB tools can then not break the server, and nothing is installed into the Python of the system.

!!! tip "Package: add it"
    | Package | Where to add it |
    |---|---|
    | **Ubuntu** | `mcp/main_mcp/checklist.py`, then `python scripts/list_tests.py`. It writes `requirements-apt.txt` and the table [Automatic](#automatic) |
    | **Python** | The file of its environment, with a range of versions such as `>=5,<7` |

Every package is in one of these files, so a new server gets the same ones:

| File | What is in it | Installed by | Where |
|---|---|---|---|
| **`requirements-apt.txt`** | All [packages of Ubuntu](#automatic) | `lnxdev-cli config --check --install` | The system, with `sudo` |
| **`pyproject.toml`** | Python packages of the server, and of the tests of boards | `Host Setup-2: Install on Server` | `~/.local/share/lnxdev-mcp` |
| **`requirements.txt`** | The same, and those to change the server: tests and MkDocs | `Host Setup: Install venv on this` | `.venv` of this repository |
| **`requirements-pcb.txt`** | Python packages of the PCB tools | `lnxdev-cli install copper` | `~/workspace/mcp/tools/pcb-calculation` |

## On Your PC (Host)

<br/>

The checklist looks only at the **server (Remote)**. These programs belong on the **Host**, the PC in front of you:

| Program | What you need it for | How |
|---|---|---|
| **VS Code** with the extension [Remote - SSH](environment-verification.md#check-vs-code) | The tasks, and VS Code Remote | [VS Code Host Tasks](linux-server-setup.md#vs-code-host-tasks) |
| `usbipd` | Only with WSL: gives a USB device to the server | [Download](https://github.com/dorssel/usbipd-win/releases), then its [commands](why-linux.md#commands-that-only-wsl-needs) |
| GTKWave | Look at the waveforms of a simulation | `sudo apt install gtkwave`, or [Download](https://gtkwave.sourceforge.net/) |

## See It as a Graph

<br/>

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **VaporView** | Extension of VS Code, `lramseyer.vaporview`. It shows waveforms next to your source, without copying the file to your PC |
    | **speedscope** | Shows which function needs the time as a flame graph: the wider, the longer |
    | **Perfetto** | Shows each call of a function on a time line |

!!! note "Graph files: what was checked"
    On 2026-12-29 `perf`, `uftrace`, `callgrind`, and `systemd-analyze` wrote these files on Server-JH. The windows of VaporView, speedscope, Perfetto, KCachegrind, KernelShark, Trace Compass, and Nsight were not opened.

The report says in words what was found. To look at everything yourself, open the file of the job in one of these programs. The checklist names them at the end of a line.

| Recorded with | Open it with | How |
|---|---|---|
| `iverilog`, Digilent, Saleae | **GTKWave**, or **VaporView** in VS Code | Open the `.vcd` file, see [Signal & Waveform Analysis](hardware/signal-waveform-analysis.md) |
| `tcpdump`, `usbmon`, `wifisniffer` | **Wireshark** | Open the `.pcap` file, see [Wireshark](test-framework/test-tools.md#wireshark) |
| `perf` | **[speedscope](https://www.speedscope.app/)**, in the browser | `perf script -i speed.perf > speed.txt`, then open `speed.txt` |
| `uftrace` | **[Perfetto](https://ui.perfetto.dev/)**, in the browser | `uftrace dump -d <folder> --chrome > calls.json`, then open `calls.json` |
| `callgrind` | **KCachegrind** | Open the file of the job |
| `ftrace` | **KernelShark** | Open the file of the job |
| `lttng` | **Trace Compass** | Open the folder of the recording |
| `nsys`, `ncu` | **Nsight Systems**, **Nsight Compute** | Open the `.nsys-rep` or `.ncu-rep` file on your PC, see [NVIDIA GPU Profilers](test-framework/profilers.md#nvidia-gpu-profilers) |
| `systemd-analyze`, `cyclictest` | VS Code or a browser | The tests save an `.svg` picture |
| `gdb-multiarch`, `openocd` | **Run and Debug** in VS Code | Press ++f5++, see [VS Code Debugging](vs-code-debugging.md#debug-a-board) |
| `git` | **Source Control** in VS Code | Press ++ctrl+shift+g++ |

More extensions, sorted by tool, are in [More Extensions for the Tools](vs-code-debugging.md#more-extensions-for-the-tools).

!!! warning "Serial port: do not open it in VS Code"
    An extension such as Serial Monitor opens the port without asking the Main MCP. Another job could then lose data. Use [`lnxdev-cli use`](tools/device-locks.md) for it.

!!! success "Next"
    [Environment Verification](environment-verification.md): whether everything runs, then connect your boards.
