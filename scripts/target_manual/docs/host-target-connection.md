# Host and Target Connection

!!! abstract "Host and Target Connection"
    The host is the Linux server. Match its devices and channels to the pins on {TARGET_NAME}.
    [Target Environment](target-environment.md) · [Test Configuration](test-configuration.md)

## Wiring

!!! danger "Power on: check voltage and wiring first"
    With power off, check supply voltage, polarity, ground, and signal levels against the board schematic. Get approval before changing the state of a real board.

!!! info "How to read the picture"
    Each line shows one path between the host and target. The dotted line shows the power path.

    ```mermaid
    ---
    config:
      layout: elk
      flowchart:
        curve: step
    ---
    flowchart TD
        HOST["Linux host"]
        BOARD["Target board"]
        subgraph PATHS["Connections"]
            UART["USB-UART"]
            JTAG["JTAG"]
            NET["Network"]
            POWER["Power supply"]
            INST["Instruments"]
        end
        HOST <--> UART & JTAG & NET & INST
        UART & JTAG & NET & INST <--> BOARD
        HOST <--> POWER
        POWER -.-> BOARD

        classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
        classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
        classDef testing fill:#7048e833,stroke:#7048e8,stroke-width:2px
        class HOST entry
        class BOARD focus
        class UART,JTAG,NET,POWER,INST testing
        style PATHS fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    ```

| Interface | Device on host | Target pins or port | Voltage | Used for | `IF-` channel |
|---|---|---|---|---|---|
| USB-UART | `{VALUE}` | `{VALUE}` | `{VALUE}` | Console | `{VALUE}` |
| JTAG | `{VALUE}` | `{VALUE}` | `{VALUE}` | Flash and debug | `{VALUE}` |
| Network | `{VALUE}` | `{VALUE}` | `{VALUE}` | Network tests or SSH | `{VALUE}` |
| Power | `{VALUE}` | `{VALUE}` | `{VALUE}` | Supply power | `{VALUE}` |
| Instruments | `{VALUE}` | `{VALUE}` | `{VALUE}` | Measure or drive signals | `{VALUE}` |

## Board Settings

Use `mcp/configs/target_boards.toml` on the server. Never put device serial numbers, internal addresses, or account names in a public manual.

| Key | What it selects | Example |
|---|---|---|
| `serial`, `baudrate` | UART device and speed | `/dev/ttyUSB0`, `115200` (example) |
| `openocd` | JTAG configuration | `BD-ESP32.cfg` (example) |
| `equipments` | Instrument settings files | `test_equipments.ft2232.toml` (example) |
| `ci_ids`, `cd_ids` | Build and flash IDs | `CI-ESP32-001`, `CD-ESP32-001` (example) |
| `channels` | Board channels | `IF-TA-UART-ESP32` (example) |

??? example "ESP32 settings: USB-UART and JTAG"
    ```toml
    [target.BD-ESP32]
    description = "ESP32 at the ESP-Prog"
    serial = "/dev/ttyUSB0"
    baudrate = 115200
    openocd = "BD-ESP32.cfg"
    equipments = ["test_equipments.ft2232.toml"]
    ci_ids = ["CI-ESP32-001"]
    cd_ids = ["CD-ESP32-001"]
    channels = ["IF-TA-JTAG-ESP32", "IF-TA-UART-ESP32"]
    ```

## Check the Connection

Run `CLI: Status` in VS Code Remote or enter the command below. Check that the board is present, free, and has no reported error. Match the configured ports and channels to the wiring above.

```bash
lnxdev-cli status
```

[Next: Test Configuration](test-configuration.md)
