# Hardware Results

<br/>

!!! abstract "Hardware Results"
    The checks of each design, by `HW_ID`. The number is the version, so two rows of the same design show whether the newer one is better.
    Go Back to the [Execution Results](index.md) · [Hardware Verification](../hardware/overview.md) · [All IDs](../ids.md)

    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local Hardware Result](#local-hardware-result)** | Started by a person or an AI agent, directly on the server |
    | **[Continuous Hardware](#continuous-hardware)** | The state today: each board (`BOARD_ID`) with its designs (`HW_ID`) |
    | **[Recent Hardware](#recent-hardware)** | The latest 30 jobs |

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

??? info "What the picture shows"
    A design is checked twice: first as files, later as a part of a real board. Both results are in the row of the same `HW_ID`, so you see whether a mistake was already in the design.

## GitHub Issue

<br/>

!!! abstract "GitHub Issue"
    All checks of one `HW_ID`, asked for with a [GitHub Issue](https://github.com/JeonghunLee/MCP-based-Linux-Development-Server/issues), with the form [Hardware Request](https://github.com/JeonghunLee/MCP-based-Linux-Development-Server/issues/new?template=hardware_request.yml). See [GitHub Issue-driven Workflow](../tools/repeat-tests.md).

A **CT Request** for a real board is here as well: it counts for every design in this board.

<!-- issue-table -->

## Local Hardware Result

<br/>

!!! abstract "Local Hardware Result"
    Checks that were started on the server itself, without an issue. They are here when they were started with `--publish`:

    ```bash
    lnxdev-board-test run "DV-*" --publish
    ```

??? info "Stored in a DB Branch"
    **Each server stores its results itself**, in its own **DB Branch**: a Git branch that has only results, like a database. This site reads it, and nobody edits it. See [DB Branches](index.md#db-branches).

<!-- db-list -->

??? info "Servers that ran them"
    Each result belongs to the server that made it, with its own boards, instruments, and programs. Select a server to see all of them.

<!-- server-list -->

??? info "Terms"
    | Column | Meaning |
    |---|---|
    | **BOARD_ID** | The board that has this design, from `hw_ids` in `devices.toml`, or from `board` in [`hw_ids.toml`](../hardware/overview.md#hw_id-versions-of-a-design). *Only its design*: the board exists, such as the EVM `BD-AM62A7` of TI, but only its files were checked. *Not in a board yet*: nobody has built it |
    | **HW_ID** | The design in this board, with its version: a PCB, a module, or the logic of an FPGA |
    | **ERC** | Electrical Rule Check of the circuit diagram, `DV-ERC-*` |
    | **DRC** | Design Rule Check of the layout and of the files for the factory, `DV-DRC-*` |
    | **Simulation** | The circuit and its tracks, `DV-SIM-*` |
    | **RTL** | The logic of an FPGA, `DV-RTL-*` |
    | **Real Board (HIL)** | Tests with `hil` on a board that names this version in `hw_ids` of `devices.toml`. They count for every design in the board |
    | **Date, Total Time** | When the job started, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known |
    | `-` | There is no such test for this design, or it has not run yet |

### Continuous Hardware

One row for each version of a design on a server, sorted by its board. The newest result of each test counts, also when an issue has asked for it. A failed cell leads to the job that has failed.

<!-- continuous-table -->

### Recent Hardware

The latest 30, the newest first. A job that has checked several designs has one row for each.

Calculations that belong to no design are only in the [CT Results](pytest-results.md). Results with the [former names](../hardware/overview.md#former-names) are there as well.

<!-- recent-table -->
