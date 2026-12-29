---
name: make-configs
description: "How to make the settings files of the Linux development server in mcp/configs. Use it to connect a new board, debug probe, or instrument, or to set up the server: devices.toml, BD-<name>.cfg for OpenOCD, pytest.test_equipments.<name>.toml, and server.toml."
---

# Make the Settings Files

## Which file

| You want to | Make or change |
| :--- | :--- |
| Connect a board | [`devices.toml`](#1-a-board-devicestoml) |
| Flash and debug it with JTAG or SWD | [`BD-<name>.cfg`](#2-a-debug-probe-bd-namecfg), for OpenOCD |
| Connect an instrument or an adapter | [`pytest.test_equipments.<name>.toml`](#3-an-instrument-pytesttest_equipmentsnametoml) |
| Set folders, the local LLM, patches, GitHub issues, or published results | [`server.toml`](#4-the-server-servertoml) |
| Build, flash, and test automatically | Not here: `mcp/pipeline_runner/PL-<name>/`, see `mcp/pipeline_runner/README.md` |

Never edit `supported_list.txt`: every update replaces it.

## Steps

1. **Work on the server**, in `~/workspace/mcp/configs/`. The same files in the repository are public defaults for all
   servers: never write your own board into them.
2. **Look at what is there.**

   ```bash
   lnxdev-cli config                  # connected USB devices, and the entries that it would write
   lnxdev-cli config --supported      # supported boards, chips, and instruments
   lnxdev-cli config --example        # complete settings of typical servers
   ```

3. **Let the server write the entry**, if it can. It adds only what is missing and never changes an entry that exists.
   Without `--write`, it only shows the entry.

   ```bash
   lnxdev-cli config --example BD-ESP32 --write         # a typical server
   lnxdev-cli config --write --board BD-A=/dev/ttyUSB1  # a board and its UART
   lnxdev-cli config --write --product ft2232=ESP-Prog  # an FTDI adapter, and what it is built into
   ```

4. **Write the rest by hand**, with the templates below. Ask the user for what you cannot find out, such as the wiring or
   the highest current of a board. Never guess it.
5. **Check it.** It shows wrong entries, missing programs, and devices that are not connected.

   ```bash
   lnxdev-cli config --check
   ```

6. **Tell the user** what you have written, and which values are still missing.

A change applies to the next call. Only after a change of `lock_dir`, the Main MCP needs a restart, which the user does.

### Examples to start with

| Example | Boards | Instruments | Tried with real hardware |
| :--- | :--- | :--- | :--- |
| `Sim-Boards` | `BD-Sim-1`, `BD-Sim-ESP32`, `BD-Sim-Linux` | - | Needs none |
| `BD-ESP32` | ESP32 with USB-UART and USB-JTAG | ESP-Prog (FT2232H) | Yes |
| `Server-JH` | `BD-Sim-1`, `BD-Sim-ESP32`, `BD-ESP32`, `BD-ESP32-S3` | ESP-Prog, Analog Discovery 2, Wi-Fi sniffer | Yes |
| `BD-Linux` | Board with Linux: UART, SSH, power | Power supply | No |
| `BD-Bench` | Board that is measured | Power supply, multimeter, Digilent, Saleae | No |

They are in `examples/`. For one of your own, make a folder there on the server.

## 1. A board: `devices.toml`

One table for each board. All connections are optional: write only what is really connected.

```toml
[devices.BD-A]
description = "Example target board"
serial = "/dev/ttyUSB0"
baudrate = 115200
openocd = "BD-A.cfg"
equipments = ["ft2232"]
ssh = "root@board.example"
console = "linux"
power = { supply = "psu-1", channel = 1, max_current = 0.5 }
```

| Setting | Meaning | How to find the value |
| :--- | :--- | :--- |
| `[devices.BD-<name>]` | The `BOARD_ID`. The `.cfg` file and the results use the same name, and its pipelines begin with `PL-<name>` | Choose the name after `BD-`, such as `BD-ESP32`; a virtual board is `BD-Sim-<name>` |
| `serial`, `baudrate` | The UART. `baudrate` is `115200` if you leave it out | `lnxdev-cli config`. Prefer a name in `/dev/serial/by-id/`: it stays the same after connecting again |
| `openocd` | File for the debug probe, in this folder | [Make it](#2-a-debug-probe-bd-namecfg) |
| `esptool` | The chip of an ESP32 without a debug probe: flash and reset go through `serial` | `esp32`, `esp32s2`, or `esp32s3`; not together with `openocd` |
| `equipments` | Adapters and instruments that the board is connected through. They are locked together with it | Their names in `[equipment.<name>]` |
| `ssh` | A board with Linux. The login must work without a password | Ask the user |
| `console` | `"linux"`, if a shell of Linux answers on `serial` | - |
| `power` | The supply, its channel, and the current in ampere above which it is switched off | Ask the user |
| `gdb` | A GDB server that is running already, such as `localhost:3333`; not together with `openocd` | Ask the user |
| `target` | Only for a virtual board, instead of all connections | `qemu-mps2-an385`, `qemu-esp32`, or `qemu-arm64-linux` |

The file has comments for more settings, such as `hw_ids`, `console_login`, `limits`, and `drive`. A name has only letters, digits, `.`, `_`, and `-`.

## 2. A debug probe: `BD-<name>.cfg`

1. Copy `BD-ESP32.cfg` to `BD-<name>.cfg`, with the name of the board.
2. Change the adapter: `ftdi vid_pid` is the USB ID from `lsusb`, and `ftdi channel` the channel with JTAG. Always keep
   the USB ID: without it, OpenOCD can open another device with an FTDI chip.
   For a probe without an FTDI chip, such as an ST-Link or a J-Link, replace all lines of the adapter by its file:
   `source [find interface/<probe>.cfg]`.
3. Change the processor: `source [find target/<chip>.cfg]`. The files are in the folder of OpenOCD.
4. Start with a slow `adapter speed`, such as 1000 kHz, and raise it later.
5. Name the file in `devices.toml`: `openocd = "BD-<name>.cfg"`.

## 3. An instrument: `pytest.test_equipments.<name>.toml`

The name of the file is the path of its tests, with dots: `pytest.test_equipments.saleae.toml` belongs to
`mcp/pytest/test_equipments/saleae/`. For another kind of instrument, add a file with its name; it is found by itself.

| Instrument | File | It needs |
| :--- | :--- | :--- |
| FTDI adapter | `pytest.test_equipments.ftdi.toml` | `usb_id`, and `channels` |
| Digilent, such as the Analog Discovery 2 | `pytest.test_equipments.digilent.toml` | `digilent = "auto"` |
| Saleae logic analyzer | `pytest.test_equipments.saleae.toml` | `usb_id`; `logic2` to record. Also `sample_rate`, `analog_sample_rate`, and `capture_seconds` |
| Power supply or multimeter with SCPI | `pytest.test_equipments.power_supply.toml` | `scpi`; `query` for a multimeter |
| Wi-Fi sniffer (ESP32-S3) | `pytest.test_equipments.wifi_sniffer.toml` | `usb_id` |

`lnxdev-cli config` writes all that a channel of the chip can do. Change it to what is wired: exactly one of `uart`, `jtag`, `spi`,
`i2c`, `mdio`, `gpio`, and `fifo`. For a board this is also the permission to use the pins of the channel, so ask the user first.

```toml
[equipment.ft2232]
description = "FT2232H"
usb_id = "0403:6010"
board = "ESP-Prog"

[equipment.ft2232.channels]
A = ["jtag"]
B = ["uart"]

[equipment.ft2232.input_only_pins]
ADBUS2 = "The TDO buffer of the ESP-Prog drives this pin"

[equipment.psu-1]
description = "Power supply of BD-A"
scpi = "psu.example:5025"
```

- `usb_id` is `vendor:product`, as `lsusb` shows it. Only if several instruments have the same one, add `serial_number`.
- **`allow_outputs` stays away.** With `true`, tests drive pins and supplies. Only the user decides this, after a look at
  the wiring.
- `input_only_pins` are pins that the board drives. Two outputs on one pin can be damaged.
- What a chip can do:

  | Chip | Channels for UART, SPI, I2C, or JTAG | Channels only for UART |
  | :--- | :--- | :--- |
  | FT232R, FT-X | - | A; it is not an instrument, only the `serial` of a board |
  | FT2232D | A | B |
  | FT2232H | A, B | - |
  | FT4232H | A, B | C, D |
  | FT232H | A | - |

- **One adapter, one entry.** An ESP-Prog is the way to a board and an instrument: describe it here once, and name it in
  `equipments` of the board. If the status shows a port of an adapter without this, it says which line to add.
- An Analog Discovery 2 has the USB ID of an ordinary FT232H adapter (`0403:6014`). Describe it only as Digilent.

## 4. The server: `server.toml`

The installation makes this file, and it works as it is. Remove the `#` in front of a table that you need. Each line has
a comment in the file.

| Table | Set it to |
| :--- | :--- |
| `[folders]` | Name the folder with all projects (`target_projects`), and the project that is built by default (`project`) |
| `[local_llm]` | Choose the model of Ollama, and the queue |
| `[github]` | Allow more of the GitHub MCP than issues |
| `[db_branch]` | Publish the results. Use no real host name for `server` |
| `[issues]` | Start tests from GitHub issues. **Ask the user first**: pipelines in this list run without approval |
| `[patches]` | Decide about patches. **Only the user changes it** |

```toml
[db_branch]
repository = "owner/name"
server = "server-a"
```

Cross compilers are not in this file: `~/workspace/target_tools/<PROJECT>.toml` has a name and a path for each that the
project uses, such as `gcc-arm = "/opt/gcc-arm-14.2/bin"`.

## Rules

- A name is used only once, for boards and instruments together.
- Ask the user before you change an entry that exists.
- Never write tokens or passwords into these files. The GitHub token has its own file,
  `~/.config/lnxdev-mcp/github-token`, and the password of a console the file in `console_login`.
- Copy the names of the settings from here or from the comments. In most tables of `server.toml` a wrong name is an error, but a wrong
  name in the entry of a board or an instrument is ignored without a message.
