# Continuous Deployment (CD)

<br/>

!!! abstract "Continuous Deployment (CD)"
    Brings the build of [CI](ci.md) onto the board and makes sure that it starts. Its name is a [`CD_ID`](../id-structure.md#all-ids).
    [Overview](overview.md) · [CT](ct.md) · [Target Boards](../target-boards.md)

```mermaid
flowchart LR
    subgraph REQ["REQUEST: one of these"]
        RA["AI Agent <br/> through SSH"]
        RG["GitHub Issue <br/> label CD_ID:CD-ESP32-001"]
        RP["Command, comes last <br/> lnxdev-cli run <br/> CD-ESP32-001"]
    end
    RA & RG & RP --> MAIN["MAIN MCP <br/> registers the job, <br/> RESERVES THE BOARD"]
    MAIN -.- SUB["Sub MCPs <br/> left out here"]
    MAIN ==>|board is reserved| F["DEPLOY <br/> AND FLASH"]
    B["Build <br/> of CI"] --> F
    F --> S["Board starts"]
    S --> CT["CT"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef skip fill:none,stroke:#868e96,stroke-dasharray:5 5
    class SUB skip
    class B,RA,RG,RP entry
    class F,S build
    class MAIN focus
    class CT result
    style REQ fill:#1c7ed611,stroke:#1c7ed6,stroke-width:2px
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Request** | An agent asks with `run_pipeline`, an issue with its label, and you with the command. A real board needs your approval |
    | **Main MCP** | Takes every request, no matter who asks. It registers the job and lets it start when nothing that it needs is in use; otherwise the request waits or is refused |
    | Sub MCPs, dotted | Left out: a pipeline runs its steps itself. The Sub MCPs of its area only show the status `pipeline` |
    | **Reserve the board** | The run asks the Main MCP for it by itself, so nobody else uses the board until the end of CT |
    | **Deploy and flash** | *Deploy* copies files to a board with Linux; *flash* writes firmware into the memory of the board |
    | Board starts | A text on the UART shows it |

## Ways to the Board

<br/>

| Board | Way | Step |
|---|---|---|
| **Virtual** | QEMU loads the firmware | `step flash` |
| **Real, with a debug probe** | OpenOCD writes the flash through JTAG | `step flash` |
| **Real ESP32, without a debug probe** | `esptool` writes the flash through USB-UART | `step flash` |
| **Real, with Linux** | SSH copies the files | `step deploy scp app root@board.example:/usr/bin/` |

Then `step boot --expect "boot" --timeout 30` waits until the board has started.

## Define a CD_ID

<br/>

A `CD_ID` names a board and the `CI_ID` whose build it gets. These are ready:

<!-- ids -->

| CD_ID | What it does | Build of | Board |
|---|---|---|---|
| `CD-ESP32-001` | Firmware onto the real ESP32, through JTAG | CI-ESP32-001 | **BD-ESP32** (real) |
| `CD-ESP32-002` | Firmware onto the virtual ESP32 | CI-ESP32-002 | BD-Sim-ESP32 (virtual) |
| `CD-ESP32S3-001` | Firmware onto the real ESP32-S3, through USB-UART | CI-ESP32S3-001 | **BD-ESP32-S3** (real) |
| `CD-HELLO-001` | Example firmware onto the virtual board | CI-HELLO-001 | BD-Sim-1 (virtual) |

<!-- /ids -->

They are in the same file as the `CI_ID`s, `mcp/pipeline_runner/ci_cd_ids.toml`:

```toml
[CD-HELLO-001]
description = "Example firmware onto the virtual board"
build = "CI-HELLO-001"
board = "BD-Sim-1"
steps = ["boot --expect tick"]
```

| Setting | Meaning | Default |
|---|---|---|
| **`build`** | The `CI_ID` | Needed |
| **`board`** | A name of `devices.toml` | Needed |
| `steps` | What follows after the flash, such as waiting for the start | None |
| `description` | For lists and forms | Empty |
| `flash` | How the firmware is written, [see below](#flash-settings-of-a-cd_id) | As the board is set in `devices.toml` |

| The AI agent calls | Brings onto the board |
|---|---|
| `run_pipeline("CD-HELLO-001")` | The newest build that has passed |
| `run_pipeline("CD-HELLO-001@6a48ae7")` | The build of this commit |

!!! example "A board with Linux"
    Without `firmware` in the `CI_ID`, nothing is flashed. The commands in `steps` run in the folder of the kept build, so they only copy:

    ```toml
    [CD-APP-001]
    build = "CI-APP-001"
    board = "BD-Linux"
    steps = ["copy scp build/app root@board.example:/usr/bin/"]
    ```

| Advantage | Example |
|---|---|
| **Nothing is built again** | The board gets exactly the firmware that CI has verified |
| **Go back at once** | The new firmware is bad: `CD-ESP32-001@6a48ae7` deploys the build of an older commit |
| **The same build on several boards** | One `CI_ID`, and a `CD_ID` for each board |

If CI has no passed build, the run is refused before anything is written.

## Flash Settings of a CD_ID

<br/>

A wrong setting can write the wrong firmware onto a board. Each `CD_ID` therefore says how it writes:

```toml
[CD-ESP32-001.flash]
method = "openocd"
chip = "esp32"
config = "BD-ESP32.cfg"
speed_khz = 1000
```

| Setting | Meaning | Default |
|---|---|---|
| `method` | `openocd`: a real board through JTAG. `esptool`: a real ESP32 through its USB-UART, without a debug probe. `qemu`: a virtual board. `copy`: a board with Linux, nothing is flashed | Not compared |
| `chip` | The chip that the build must be for. Compared with a build of ESP-IDF, with a virtual board, and with `esptool` of the board | Not compared |
| `config` | Name of the OpenOCD file that the board must have. Only for `openocd` | Not compared |
| `speed_khz` | Speed of JTAG while it writes. Lower it if the cable is long and writing fails. Only for `openocd` | That of the OpenOCD file |

`method`, `chip`, and `config` are compared **before** anything is written. If one does not fit, the run ends and the board keeps its firmware.

| Other information | Where it is |
|---|---|
| **Addresses in the flash**, size, and mode | In the build: `flasher_args.json` of ESP-IDF, or the ELF file. The log of the flash shows those of ESP-IDF |
| **Check after writing** | Always done: OpenOCD compares the flash, and `esptool` the checksum of each file. So there is no setting |
| **Serial port, serial number, and address** of the board | `devices.toml` on the server, because `ci_cd_ids.toml` is public |

## Is the Right Build on the Board

<br/>

| Question | Without a `CD_ID` | With a `CD_ID` |
|---|---|---|
| **Does the source still fit?** | With `--continuous`, a change of the source or of the toolchain builds and flashes again | The same, and the report shows the commit |
| **Does the board have this firmware?** | The checksum of an ESP32 is compared; another firmware is flashed again | The report names the `CI_ID` and the commit on the board |

!!! danger "Flashing changes a real board"
    An AI agent asks the user first. In a terminal, `--approved` is only for a run that the user has approved. Virtual boards need no approval.

!!! success "Next"
    Test the board: [Continuous Testing (CT)](ct.md).
