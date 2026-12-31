# Target Information

!!! abstract "Target Information"
    Identify the board revision and find its parts, pins, and design documents.
    [Getting Started](index.md) · [Target Environment](target-environment.md)

## Board Identity

Read the revision from the board and match it to the design records.

| Item | This board | Example |
|---|---|---|
| Name | {TARGET_NAME} | ESP32 (example) |
| `BOARD_ID` | `{BOARD_ID}` | `BD-ESP32` (example) |
| Board revision | `{VERSION}` | |
| `HW_ID` | `{HW_ID}` | |

## Main Parts

Use part numbers from the schematic for this revision.

| Part | Name or part number | What it does |
|---|---|---|
| SoC | `{SOC}` | Runs the firmware |
| Memory | `{VALUE}` | Holds data while the board runs |
| Storage | `{VALUE}` | Keeps firmware or data |
| Radio | `{VALUE}` | Sends and receives radio signals |
| Power | `{VALUE}` | Supplies power to the board |

!!! info "How to read the picture"
    The SoC uses memory, storage, and the radio. The power block supplies the board.

    ```mermaid
    ---
    config:
      layout: elk
      flowchart:
        curve: step
    ---
    flowchart TD
        POWER["Power"]
        subgraph BOARD["Board electronics"]
            SOC["SoC"] <--> MEM["Memory"]
            SOC <--> STORE["Storage"]
            SOC <--> RADIO["Radio"]
        end
        POWER -.-> BOARD

        classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
        classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
        classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
        class POWER entry
        class SOC focus
        class MEM,STORE,RADIO target
        style BOARD fill:#e6498011,stroke:#e64980,stroke-dasharray:5 5
    ```

## Pins and Headers

Use the header labels and pin numbers marked on this revision.

| Header | Pin | Signal | Direction | Voltage |
|---|---|---|---|---|
| `{VALUE}` | `{VALUE}` | `{VALUE}` | `{VALUE}` | `{VALUE}` |

## Design Documents

!!! warning "Third-party designs: check publication rights"
    Keep the original source link and version. Do not copy files that must not be published.

| Document | Revision | Source | Public link |
|---|---|---|---|
| SoC datasheet | `{VERSION}` | {VALUE} | `{LINK}` |
| Board schematic | `{VERSION}` | {VALUE} | `{LINK}` |
| Reference board | `{VERSION}` | {VALUE} | `{LINK}` |

!!! success "Next"
    Find the tools for this board in [Target Environment](target-environment.md).
