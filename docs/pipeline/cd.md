# Continuous Deployment (CD)

<br/>

!!! abstract "Continuous Deployment (CD)"
    Brings the build of [CI](ci.md) onto the board and makes sure that it starts. Its name is a [`CD_ID`](overview.md#four-ids).
    [Overview](overview.md) · [CT](ct.md) · [Target Boards](../target-board.md)

```mermaid
flowchart LR
    B["Build <br/> of CI"] --> L["Reserve <br/> the board"]
    L --> F["DEPLOY <br/> AND FLASH"]
    F --> S["Board starts"]
    S --> CT["CT"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class B entry
    class L,S build
    class F focus
    class CT result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Reserve the board** | The run does it itself, so nobody else uses the board until the end of CT |
    | **Deploy and flash** | *Deploy* copies files to a board with Linux; *flash* writes firmware into the memory of the board |
    | Board starts | A text on the UART shows it |

## Ways to the Board

<br/>

| Board | Way | Step |
|---|---|---|
| **Virtual** | QEMU loads the firmware | `step flash` |
| **Real, with a debug probe** | OpenOCD writes the flash through JTAG | `step flash` |
| **Real, with Linux** | SSH copies the files | `step deploy scp app root@board.example:/usr/bin/` |

Then `step boot --expect "boot" --timeout 30` waits until the board has started.

## Define a CD_ID

<br/>

**Planned.** A `CD_ID` names a board and the `CI_ID` whose build it gets:

| CD_ID | Build of | Board | Way |
|---|---|---|---|
| `CD-ESP32-001` | `CI-ESP32-001` | `Board-ESP32` | JTAG |
| `CD-ESP32-002` | `CI-ESP32-002` | `Sim-ESP32` | QEMU |
| `CD-HELLO-001` | `CI-HELLO-001` | `sim-1` | QEMU |

| Advantage | Example |
|---|---|
| **Nothing is built again** | The board gets exactly the firmware that CI has verified |
| **Go back at once** | The new firmware is bad: `CD-ESP32-001@6a48ae7` deploys the build of an older commit |
| **The same build on several boards** | One `CI_ID`, and a `CD_ID` for each board |

If CI has no passed build, the run is refused before anything is written.

## Is the Right Build on the Board

<br/>

| Question | Today | With the `CD_ID`, **Planned** |
|---|---|---|
| **Does the source still fit?** | With `--continuous`, a change of the source or of the toolchain builds and flashes again | CI builds the new commit, and CD deploys it |
| **Does the board have this firmware?** | The checksum of an ESP32 is compared; another firmware is flashed again | The report names the `CI_ID` and the commit on the board |

!!! danger "Flashing changes a real board"
    An AI agent asks the user first. In a terminal, `--approved` is only for a run that the user has approved. Virtual boards need no approval.

!!! success "Next"
    Test the board: [Continuous Testing (CT)](ct.md).
