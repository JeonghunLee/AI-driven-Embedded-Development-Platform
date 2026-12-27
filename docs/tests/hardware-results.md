# Hardware Results

<br/>

!!! abstract "Hardware Results"
    The checks of each design, by `HW_ID`. The number is the version, so two rows of the same design show whether the newer one is better.
    Go Back to the [Execution Results](index.md) · [Hardware Verification](../hardware/overview.md) · [All IDs](../ids.md)

    | Section | What it shows |
    |---|---|
    | **[State Today](#state-today)** | One row for each version of a design |
    | **[Recent Jobs](#recent-jobs)** | The latest 30 jobs |

```mermaid
flowchart LR
    D["HW_ID <br/> version of a design"] --> DV["DV tests <br/> ERC, DRC, SIM, RTL"]
    D -->|is part of| B["Real board <br/> with hw_ids"]
    B --> CT["CT tests <br/> hil"]
    DV --> R["Hardware Results <br/> this page"]
    CT --> R

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class DV,CT entry
    class D,B focus
    class R result
```

!!! info "What the picture shows"
    A design is checked twice: first as files, later as a part of a real board. Both results are in the row of the same `HW_ID`, so you see whether a mistake was already in the design.

!!! info "Terms"
    | Column | Meaning |
    |---|---|
    | **ERC** | Electrical Rule Check of the circuit diagram, `DV-ERC-*` |
    | **DRC** | Design Rule Check of the layout and of the files for the factory, `DV-DRC-*` |
    | **Simulation** | The circuit and its tracks, `DV-SIM-*` |
    | **RTL** | The logic of an FPGA, `DV-RTL-*` |
    | **Real Board (HIL)** | Tests with `hil` on a board that names this version in `hw_ids` of `devices.toml`. They count for every design in the board |
    | `-` | There is no such test for this design, or it has not run yet |

## State Today

<br/>

The newest result of each test counts. A failed cell leads to the job that has failed.

<!-- hw-table -->

## Recent Jobs

<br/>

The newest first. A job that has checked several designs has one row for each. Jobs that were started on the server are here when they were started with `--publish`:

```bash
lnxdev-board-test run "DV-*" --publish
```

Calculations that belong to no design are only in the [Pytest Results](pytest-results.md). Results with the [former names](../hardware/overview.md#former-names) are there as well.

<!-- hw-recent -->
