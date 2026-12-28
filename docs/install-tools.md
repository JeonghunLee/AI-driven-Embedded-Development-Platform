# Install Tools

<br/>

!!! abstract "Install Tools"
    The tests need programs on the server: debuggers, simulators, KiCad, drivers. Most of them are installed by **one task**. A few must be **downloaded by hand**, because their makers allow it only to people.
    First [Install and Connect](mcp-server.md) the server.

```mermaid
flowchart LR
    CHECK["CHECKLIST <br/> what is missing?"] --> AUTO["1. Automatic <br/> Ubuntu, KiCad, <br/> ESP-IDF, PCB tools"]
    CHECK --> HAND["2. Download by hand <br/> Digilent"]
    CHECK --> OWN["3. A way of its own <br/> Ollama"]
    CHECK --> PERM["4. Permission <br/> UART, tcpdump, perf"]
    HAND -->|file in Downloads| TASK["Setup-2: Install <br/> Missing Tools"]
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
    | **Task** | An entry of the VS Code menu **Terminal → Run Task**. Each window shows only its own tasks: those of the server are in the window in which `~/workspace` of the server is open |
    | **Package** | A program that Ubuntu installs and updates itself |
    | **Repository** | A place where Ubuntu finds packages. KiCad has one of its own, because that of Ubuntu is too old |
    | **`.deb` file** | A package that you download as a file |

!!! question "Why is this important"
    A test needs its programs. If one is missing, the test fails or is skipped, and this looks like a problem of the board. The checklist shows it **before** you search in the wrong place.

## Setup Tasks

<br/>

Run them in the VS Code window **on the server**, in which `~/workspace` is open:

| Order | Task | What it does | Terminal |
|---|---|---|---|
| **1** | **`Setup-1: Checklist`** | Shows what is there and what is missing: programs, permissions, and [the devices in the settings](#settings-and-devices). It changes nothing | `lnxdev-cli config --check` |
| **2** | Your browser | [Download](#download-by-hand) the files that the checklist names, with their links; only with a Digilent device | - |
| **3** | **`Setup-2: Install Missing Tools`** | **Asks what to install**, and installs it: packages, downloaded files, ESP-IDF, PCB tools, Pandoc, and [permissions](#permissions). Packages, files, and permissions need your password | `lnxdev-cli config --check --install` |
| **4** | `Setup-1: Checklist` again | Shows what is left, such as [a way of its own](#a-way-of-its-own) | `lnxdev-cli config --check` |

!!! example "Screen: the checklist of a server"
    The programs, designs, and permissions of a server in WSL. Five programs are missing, and the end of the list tells how to get them. Two others are only for root. The colors were added for this page. The list goes on with [the devices](#settings-and-devices).

    ![Checklist with 56 entries in 10 groups: gh, gtkwave, pidstat, fio, and cyclictest are missing, trace-cmd and bpftrace have no permission, usbmon is not possible, all others are OK](imgs/setup_checklist.png)

    | On the screen | Meaning |
    |---|---|
    | First column | `[x]` ready, `[ ]` something to do, `[-]` not needed or not possible here |
    | **Name** | The program or permission. A name with `design`, such as `ESP32-S3 design`, means the files of a reference board. Without them, the tests of this board are skipped |
    | **State** | See the table below |
    | Last column | What you need it for. If you do not need this, you can leave it out |
    | **Below the list** | What is missing, divided into the same four kinds as this page |

!!! example "The end of the list, if something is missing"
    An example of a new server. Each part tells you what to do:

    ```text
    49 of 56 are ready or not needed.

    Automatic: the task "Setup-2: Install Missing Tools" in the window on the server, or lnxdev-cli config --check --install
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

The second part of the list compares the settings in `mcp/configs` with what is really connected. It opens no device.

!!! info "`BD-ESP32` is only an example"
    Every board in your settings is checked in the same way. Its name is `BD-<name>`. You choose it in `mcp/configs/devices.toml`, see [where the name is set](workspace.md#automate-a-board):

    | Name | Meaning |
    |---|---|
    | **`BD-<name>`** | Any real board with UART, SSH, JTAG, or SWD, such as `BD-ESP32` or `BD-Linux` |
    | `BD-Sim-<name>` | A virtual board in QEMU, such as `BD-Sim-1` |

    Each connection of a board has its own line. To add your board, see [Check Workspace](workspace.md#example-settings).

The screens of this page come from a server with an ESP32:

```text
Instruments in the settings
  [x] digilent          Connected            Analog Discovery 2, 0403:6014
  [x] ft2232            Connected            FT2232H on ESP-Prog, 0403:6010
  [x] wifi-sniffer      Connected            ESP32-S3 that listens to the Wi-Fi of the board on ESP32-S3-DevKitC-1, 303a:4001

Boards in the settings
  [x] BD-Sim-1          No hardware needed   Virtual UART and GDB, QEMU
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
    | `No hardware needed` | The virtual boards `BD-Sim-1`, `BD-Sim-ESP32`, and `BD-Sim-Linux` can be tested at once |
    | `Used as an instrument` | The `BD-ESP32-S3` is not tested: it is the `wifi-sniffer` |
    | **Connected, but new** | Linux sees a USB device that nobody has described. Here it is the second USB port of the ESP32-S3 board, with the chip CP2102N. The tests do not need it, so it can stay like this |
    | **Below the list** | What to do. If something is `Not connected`, also the commands for Windows that attach a device to WSL again |

| State | Meaning | What to do |
|---|---|---|
| `Connected` | It is in the settings, and Linux sees it | Nothing |
| `No hardware needed` | A virtual board | Nothing |
| **`Not connected`** | It is in the settings, but Linux does not see it | Check cable and power. In WSL, attach it again with `usbipd` |
| **`Not in the settings`** | It is connected, but nobody has described it | `lnxdev-cli config --write` |
| **`Wrong`** | The settings of a pipeline have a mistake | Correct the file that is named |
| `Not checked` | Only a test can tell, such as a board with `ssh` | Run a test |

### States of the Programs

<br/>

| State | Meaning | What to do |
|---|---|---|
| `OK` | It is there, and this account may use it, also if no device in the settings needs it yet | Nothing |
| **`MISSING`** | It is not installed | See below the list how to get it |
| **`NO PERMISSION`** | It is installed, but this account may not use it | Decide yourself: choose it by its number in `Setup-2: Install Missing Tools`, or type the command at the end of the list |
| `not needed` | It is not installed, and nothing in the settings uses it | Nothing. For the Digilent programs, the links are below the list |
| `not possible` | The kernel of this server does not have it, such as `usbmon` in WSL | Use a server with Linux and without WSL |

!!! warning "Permissions are never set automatically"
    Some of them let every user of the server see all network packets or USB transfers. So `Setup-2: Install Missing Tools` gives a permission only if you choose its number. Enter alone never does.

!!! danger "`usbmon` does not work in WSL"
    The kernel of WSL is built without it, and no installation changes this. The checklist shows `[-]` and `not possible`. To record USB transfers, use a computer with only Linux. All other tools of this page also work in WSL. See all [limits of WSL](why-linux.md#limits-of-wsl).

## Lists of Packages

<br/>

Every package is in one of these files, so a new server gets the same ones:

| File | What is in it | Installed by | Where |
|---|---|---|---|
| **`requirements-apt.txt`** | All [packages of Ubuntu](#automatic) | `lnxdev-cli config --check --install` | The system, with `sudo` |
| **`pyproject.toml`** | Python packages of the server, and of the tests of boards | `Setup-2: Install on Server` | `~/.local/share/lnxdev-mcp` |
| **`requirements.txt`** | The same, and those to change the server: tests and MkDocs | `Setup: Install venv on this` | `.venv` of this repository |
| **`requirements-pcb.txt`** | Python packages of the PCB tools | `lnxdev-cli install copper` | `~/workspace/mcp/tools/pcb-calculation` |

!!! info "Why several files"
    Each one belongs to an environment of its own. An update of the PCB tools can then not break the server, and nothing is installed into the Python of the system.

!!! tip "Add a package"
    | Package | Where to add it |
    |---|---|
    | **Ubuntu** | `mcp/main_mcp/checklist.py`, then `python scripts/list_tests.py`. It writes `requirements-apt.txt` and the table below |
    | **Python** | The file of its environment, with a range of versions such as `>=5,<7` |

## Automatic

<br/>

`Setup-2: Install Missing Tools` installs all of these.

<!-- tools:automatic -->

| Group | Program | What you need it for | Package |
|---|---|---|---|
| **Base** | `python3-venv` | Install this server and the PCB tools | `python3-venv` |
|  | `git` | Versions of the projects | `git` |
|  | `ssh` | Connection to other computers and boards | `openssh-client` |
|  | `gh` | Pull requests, and the state of the CI | `gh` |
|  | `crontab` | Look for new GitHub issues every 10 minutes | `cron` |
|  | `gcc` | Build programs of the server | `gcc` |
|  | `g++` | Build FastCap, a PCB tool | `g++` |
|  | `cmake` | Build FastCap, a PCB tool | `cmake` |
|  | `make` | Build the example firmware | `make` |
| **Virtual board** | `qemu-system-arm` | Virtual Cortex-M3 board | `qemu-system-arm` |
|  | `arm-none-eabi-as` | Its example firmware | `binutils-arm-none-eabi` |
| **Real board** | `openocd` | Flash and debug through JTAG or SWD | `openocd` |
|  | `lsusb` | Is the USB device connected? | `usbutils` |
|  | `setfacl` | Allow one user to use a device | `acl` |
| **Test tools** | `gdb` | Crash of a program | `gdb` |
|  | `gdb-multiarch` | Debug a board | `gdb-multiarch` |
|  | `strace` | Calls of the kernel | `strace` |
|  | `ltrace` | Calls of libraries | `ltrace` |
|  | `valgrind` | memcheck, helgrind, massif, and callgrind | `valgrind` |
|  | `tcpdump` | Network packets | `tcpdump` |
|  | `tshark` | What is in the recorded packets | `tshark` |
|  | `gtkwave` | Window for recorded signals (.vcd) | `gtkwave` |
| **FPGA tools** | `iverilog` | Simulate the logic of an FPGA | `iverilog` |
| **PCB tools** | `ngspice` | Simulate an analog circuit | `ngspice` |
|  | `gerbv` | Check the files for the factory | `gerbv` |
|  | `kicad-cli` | Check a design, and make the files for the factory | `kicad` from `ppa:kicad/kicad-10.0-releases` |
| **Profilers** | `perf` | Functions that need the CPU | `linux-tools-generic` |
|  | `time` | Time and memory of a program | `time` |
|  | `vmstat` | Load of the server | `procps` |
|  | `gprof` | Time and calls of each function | `binutils` |
|  | `uftrace` | Exact time of each call of a function | `uftrace` |
|  | `systemd-analyze` | What was slow when the server started | `systemd` |
|  | `iperf3` | Speed of the network | `iperf3` |
|  | `pidstat` | Which process loads the processor, and which the disk; also iostat | `sysstat` |
|  | `fio` | Speed of the disk | `fio` |
|  | `cyclictest` | How late Linux reacts | `rt-tests` |
|  | `trace-cmd` | What happens inside the kernel (ftrace); works only for root | `trace-cmd` |
|  | `bpftrace` | Small programs inside the kernel (eBPF); works only for root | `bpftrace` |
|  | `lttng` | Events that programs send (LTTng) | `lttng-tools` |
|  | `babeltrace2` | Read the events of LTTng | `babeltrace2` |

<!-- /tools:automatic -->

## Download by Hand

<br/>

!!! warning "No program may download these"
    Digilent lets only people download them, and nobody else may publish them. `apt` does not have them either. So you get them in a browser: if they are not installed, the checklist shows both links, also without such a device in the settings. The task then finds them in your folder **Downloads** and installs them.

<!-- tools:download -->

| Group | Program | What you need it for | Download page and file |
|---|---|---|---|
| **Equipment** | `Adept Runtime` | USB connection to a Digilent device | [Open](https://digilent.com/reference/software/adept/runtime-previous-versions), `digilent.adept.runtime_*amd64.deb` |
|  | `WaveForms SDK` | Measure with a Digilent device | [Open](https://digilent.com/reference/software/waveforms/waveforms-3/previous-versions), `digilent.waveforms_*amd64.deb` |

<!-- /tools:download -->

1. Open both pages, and take the files for **Linux 64-bit** that end with `amd64.deb`. Which entry is the right one is explained in [Download the Digilent packages](tools/sub-mcp.md#download-the-digilent-packages).
2. Leave them in **Downloads**: `~/Downloads` on the server, or the folder Downloads of Windows with WSL. For another server, copy them there: `scp digilent.*.deb dev-server:Downloads/`.
3. Run `Setup-2: Install Missing Tools`. It checks that the files are really these packages, and installs both. Without a Digilent device in the settings, choose their number in the list; Enter alone does not install them.

## A Way of Its Own

<br/>

**`Setup-2: Install Missing Tools` also installs these tools.** It shows a numbered list, and you choose:

```text
What shall be installed?

   1  Packages: gtkwave fio (asks for your password)
   2  fasthenry, fastcap, pcb-python: lnxdev-cli install copper (230 MB)
   3  idf.py: lnxdev-cli install esp-idf (5 GB, about 4 minutes)  (only if you want it)
   4  wifisniffer: lnxdev-cli install wifi-sniffer (20 MB, only the source)  (only if you want it)

Numbers such as "1 3", Enter for 1 to 2, 0 for nothing:
```

**Enter** installs everything that is missing, without the tools that your settings do not need. In a script, without a terminal, it does the same.

| Only if you want it | It becomes `MISSING`, and Enter installs it too |
|---|---|
| ESP-IDF | When an ESP32 is in your [settings](workspace.md#automate-a-board), also a virtual one |
| Wi-Fi sniffer, GNU Radio, openEMS, Xyce | Never: choose its number |

The Wi-Fi sniffer brings only the source of its firmware. Writing it to the ESP32-S3 replaces the firmware there, so you do that yourself.

<!-- tools:own -->

| Group | Program | What you need it for | How |
|---|---|---|---|
| **Base** | `pandoc` | Reports as Word and other files | `lnxdev-cli report install` |
| **ESP32** | `idf.py` | Build, flash, and debug an ESP32, also the virtual one | `lnxdev-cli install esp-idf` |
|  | `wifisniffer` | Firmware for an ESP32-S3 that listens to the Wi-Fi of a board | `lnxdev-cli install wifi-sniffer` |
| **Test tools** | `usbmon` | USB transfers; the kernel must have it | `sudo modprobe usbmon` |
| **FPGA tools** | `cocotb` | Python part of the same simulation | It comes with the server, by the task Setup-2: Install on Server |
| **PCB tools** | `fasthenry` | Resistance and inductance of a track | `lnxdev-cli install copper` |
|  | `fastcap` | Capacitance between tracks | `lnxdev-cli install copper` |
|  | `pcb-python` | Impedance of a track from the layers of the board | `lnxdev-cli install copper` |
|  | `AM62A7 design` | Reference board of TI, for the tests of PL-PCB-AM62A7 | `lnxdev-cli install boards` |
|  | `ESP32-S3 design` | Reference board of Espressif, for the tests of PL-PCB-ESP32S3 | `lnxdev-cli install boards` |
|  | `KiCad libraries` | Symbols and footprints, to draw your own circuits | `lnxdev-cli install libraries` |
|  | `gnuradio-python` | Frequencies of a signal, with GNU Radio (2.3 GB) | `lnxdev-cli install gnuradio` |
|  | `openems-python` | Fields of fast signals, with openEMS (2.6 GB) | `lnxdev-cli install openems` |
|  | `Xyce` | Simulate a very large circuit | `lnxdev-cli install xyce` |
| **Local LLM** | `ollama` | Easy work of the agents | See the page Local LLM of the documentation |

<!-- /tools:own -->

!!! danger "Not in WSL"
    `usbmon` needs a computer with only Linux. In WSL, `sudo modprobe usbmon` fails.

See [ESP32](tools/esp32.md) and [Local LLM](tools/local-llm.md). ESP-IDF also contains its own OpenOCD and the virtual ESP32.

## Permissions

<br/>

!!! warning "Permissions are never set automatically"
    Some of them let every user of the server see all network packets or USB transfers. So `Setup-2: Install Missing Tools` shows each one with its command, and gives it only if you choose its number. Enter alone never does.

!!! info "When it begins to work"
    `serial ports` and `cyclictest` need a restart of the server, because the Main MCP keeps the old rights until then. In WSL, that is `wsl --shutdown` on Windows. `trace-cmd` and `bpftrace` are only for root, so they are not offered.

<!-- tools:permission -->

| Group | Program | What you need it for | Command |
|---|---|---|---|
| **Real board** | `serial ports` | Read and write the UART | `sudo usermod -aG dialout "$USER"` |
| **Test tools** | `tcpdump` | Network packets | `sudo setcap cap_net_raw,cap_net_admin=eip "$(command -v tcpdump)"` |
|  | `usbmon` | USB transfers; the kernel must have it | `sudo setfacl -m "u:$USER:r" /dev/usbmon*` |
| **Profilers** | `perf` | Functions that need the CPU | `sudo sysctl kernel.perf_event_paranoid=2` |
|  | `cyclictest` | How late Linux reacts | `echo "$USER - rtprio 80" | sudo tee /etc/security/limits.d/lnxdev.conf` |
|  | `trace-cmd` | What happens inside the kernel (ftrace); works only for root | `Only root can use it: run it on a board through SSH, or by hand with sudo` |
|  | `bpftrace` | Small programs inside the kernel (eBPF); works only for root | `Only root can use it: run it on a board through SSH, or by hand with sudo` |

<!-- /tools:permission -->

## On Your PC

<br/>

The checklist looks only at the server. These programs belong to the PC in front of you:

| Program | What you need it for | How |
|---|---|---|
| **VS Code** with Remote-SSH or WSL | The tasks | [Install and Connect](mcp-server.md) |
| `usbipd` | Only with WSL: gives a USB device to the server | [Download](https://github.com/dorssel/usbipd-win/releases), then its [commands](why-linux.md#commands-that-only-wsl-needs) |
| GTKWave | Look at the waveforms of a simulation | `sudo apt install gtkwave`, or [Download](https://gtkwave.sourceforge.net/) |

!!! success "Next"
    [Check the workspace](workspace.md), then run a test of the [Test Tools](test-framework/test-tools.md).
