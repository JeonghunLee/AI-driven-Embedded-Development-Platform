# Tools

Programs for pipelines and MCPs that are not packages of the system. Programs directly in this folder are found by pipelines.
They are installed on the server and not in Git.

**Cross compilers are not here, but in `~/workspace/target_tools/`**, one folder for each version, such as `esp-idf/` or
`gcc-arm-14.2/`. Each project names those that it uses
in `~/workspace/target_tools/<PROJECT>.toml`, also those in `/opt`.

These come from Ubuntu with `sudo apt install <package>`. All packages of the server are in `requirements-apt.txt` of the repository:

| Package | Used by |
| :--- | :--- |
| `make`, `binutils-arm-none-eabi` | Example firmware |
| `qemu-system-arm` | Virtual board |
| `gdb-multiarch` | Debug MCP, GDB steps |
| `openocd` | Flash and debug a real board |
| `linux-tools-generic` | Profiling MCP (`perf`) |

## What Is in This Folder

**The commands below fill it, without `sudo`. Nobody edits the files by hand.** The task
`Remote Setup-2: Install Missing Tools` asks which of them you want. Only what you have installed is here;
`lnxdev-cli config --check` shows what is missing.

| Command | Makes | For | Size |
| :--- | :--- | :--- | ---: |
| `lnxdev-cli install host-tools` | `host-tool`, `kicad-cli`, `ngspice`, `gerbv` | KiCad, ngspice, and Gerbv in Docker, or the installed ones when it does not run | 0.7 GB, the image |
| `lnxdev-cli install copper` | `fasthenry`, `fastcap`, `cubegen`, `pcb-calculation/`, `pcb-python` | Resistance, inductance, capacitance, and impedance of tracks | 230 MB |
| `lnxdev-cli install libraries` | `kicad-libraries/` | Symbols and footprints of KiCad | 400 MB |
| `lnxdev-cli install gnuradio` | `gnuradio/`, `gnuradio-python` | Frequencies of a signal | 2.4 GB |
| `lnxdev-cli install openems` | `pcb/`, `openems-python` | Fields of fast signals | 3 GB |
| `lnxdev-cli install xyce` | `xyce/`, `Xyce`, and `pcb/` | Simulate a very large circuit | 180 MB, and `pcb/` |
| `lnxdev-cli report install` | `pandoc` | Reports as Word and HTML | 160 MB |
| `lnxdev-github-mcp install` | `github-mcp-server` | GitHub issues for AI agents | 30 MB |

- **Only tools are here.** `lnxdev-cli install wifi-sniffer` (20 MB) and `lnxdev-cli install linux-board` (15 MB) get what runs on a
  board, so they put it into `~/workspace/target_projects/`.
- `lnxdev-cli install boards` (90 MB) downloads the reference boards of TI and Espressif into `~/workspace/target_reference/`.
- `lnxdev-cli install esp-idf` (0.3 GB) makes in `target_tools/esp-idf-tools/bin/` the commands `esptool`, `openocd-esp32`, `qemu-system-xtensa`, and
  `xtensa-esp32-elf-gdb`: flash and debug an ESP32, also the virtual one. Without Docker also `idf.py` with ESP-IDF, to build (6 GB).
- **Small files such as `idf.py`, `Xyce`, or `pcb-python` only start the program** in the folder next to them. They contain
  its full path, so after moving the folder run the command again.
- **To remove a tool, delete its folder and its small files.** Keep `pcb/` as long as you use openEMS or Xyce: both need it.
- **`~/.cache/pcb-build` is only for the installation**: downloads and builds, up to 7 GB. Delete it when everything is installed. The tools do
  not need it; only the next installation takes longer.
- `openocd` with `openocd-0.12/`, or `ltrace`, can be here on a server without `sudo`. They were put here by hand and replace
  the package of Ubuntu. After `sudo apt install openocd ltrace` they are not needed.
