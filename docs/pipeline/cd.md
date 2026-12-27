# Continuous Deployment (CD)

<br/>

!!! abstract "Continuous Deployment (CD)"
    Brings the build of [CI](ci.md) onto the board and makes sure that it starts.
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

## Only the BUILD ID

<br/>

**Planned.** CD takes a build that CI has kept, so it needs nothing but its [BUILD ID](overview.md#build-id):

```bash
lnxdev-pipeline run Board-ESP32 --build-id BUILD-Board-ESP32-6a48ae7    # skips CI
```

| Advantage | Example |
|---|---|
| **Nothing is built again** | The board gets exactly the firmware that CI has checked |
| **Go back at once** | The new firmware is bad: deploy the BUILD ID of last week |
| **The same build on several boards** | CI once, then CD for each board |

If the BUILD ID is unknown, or belongs to another board, the run is refused before anything is written.

## Is the Right Build on the Board

<br/>

| Question | Today | With the [BUILD ID](overview.md#build-id), **Planned** |
|---|---|---|
| **Does the source still fit?** | With `--continuous`, a change of the source or of the toolchain builds and flashes again | The BUILD ID is another one |
| **Does the board have this firmware?** | The checksum of an ESP32 is compared; another firmware is flashed again | The report names the build on the board |

!!! danger "Flashing changes a real board"
    An AI agent asks the user first. In a terminal, `--approved` is only for a run that the user has approved. Virtual boards need no approval.

!!! success "Next"
    Test the board: [Continuous Testing (CT)](ct.md).
