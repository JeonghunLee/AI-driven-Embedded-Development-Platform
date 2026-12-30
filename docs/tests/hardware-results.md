# Hardware Results

<br/>

!!! abstract "Hardware Results"
    The checks of each design, by `HW_ID`. The number is the version, so two rows of the same design show whether the newer one is better. A `DV_ID` reads only the files of the design, so it finds a mistake **before the board is built**.
    Go Back to the [Execution Results](index.md) · [Hardware Verification](../hardware/overview.md) · [All IDs](../id-structure.md)

??? question "GitHub Issue and Local: is a job listed twice?"
    | Table | Which jobs | Listed twice |
    |---|---|---|
    | **[GitHub Issue](#github-issue)** | A request on GitHub has started it | No, never in Local |
    | **[Local](#local-hardware-result)** | It was started on the server itself | No, never in GitHub Issue |

    Both have the same two tables, and count only their own jobs. **Statistics** tells how often each version of a design has run. **Recent** has one row for each job. So a job is a row in Recent, and is counted in Statistics.

## GitHub Issue

<br/>

??? info "Jobs: what is in this table"
    All checks of one `HW_ID`, asked for with a [GitHub Issue](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues), with the form [HW Request](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/new?template=hw_request.yml). See [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md).

    A **CT Request** for a real board is here as well: it counts for every design in this board.

### GitHub Hardware Statistics

<!-- issue-continuous-table -->

### GitHub Recent Hardware

<!-- issue-table -->

## Local Hardware Result

<br/>

??? info "Jobs: what is in this table"
    Started on the server itself, and published with the option [`--publish`](../specification/cli-commands.md#lnxdev-cli-run). Usually this is not needed: the jobs of a [GitHub Issue](#github-issue), with the form [HW Request](../tools/github-issue-driven-workflow.md#five-forms), are published by themselves.

    **Statistics** tells how often each version of a design has run, and **Recent** has one row for each job. Jobs of GitHub issues are not here, they have their own tables above.

### Hardware Statistics

<!-- continuous-table -->

??? info "Table: what the columns mean"
    The statistics of the local jobs: one row for each version of a design on a server. Each check shows how many of its tests have passed when they ran last, and **Result** how many runs of all its tests have passed. The ID leads to the newest result.

### Recent Hardware

<!-- recent-table -->

??? info "Table: what the columns mean"
    The latest 30, the newest first. A job that has checked several designs has one row for each.

    **No design**: a `DV_ID` that belongs to no `HW_ID`, such as a calculation. Every `DV_ID` is on this page, and none in the [CT Results](ct-results.md).

## Explanations

<br/>

??? info "Terms: the words on this page"
    | Column | Meaning |
    |---|---|
    | **Date, Total Time** | The first column: the newest is at the top. When the job started, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known. If a GitHub issue has asked for the job, its number is below |
    | **BOARD_ID** | The board that has this design, from `hw_ids` in `target_boards.toml`, or from `board` in [`hw_ids.toml`](../hardware/overview.md#hw_id-versions-of-a-design). *Only its design*: only its files were checked, because the board is not here, such as the EVM `BD-AM62A7` of TI, or not built yet, such as `BD-AM62A7_Custom` |
    | **HW_ID** | The design in this board, with its version: a PCB, a module, or the logic of an FPGA |
    | **ERC** | Electrical Rule Check of the circuit diagram, `DV-ERC-*` |
    | **DRC** | Design Rule Check of the layout and of the files for the factory, `DV-DRC-*` |
    | **Simulation** | The circuit and its tracks, `DV-SIM-*` |
    | **RTL** | The logic of an FPGA, `DV-RTL-*` |
    | **Real Board (HIL)** | Tests with `hil` on a board that names this version in `hw_ids` of `target_boards.toml`. They count for every design in the board |
    | **Result** | `passed` or `failed`, and how many of all runs have passed, such as `4 / 5`. One run that has failed is enough for `failed` |
    | **Result (Check Count)** | In the statistics: the result of the newest job, and below it how many of all runs have passed. `failed, 4 / 5 passed`: it has failed now, and passed 4 times of 5 |
    | **DB Branch** | Where the result is stored. Each server has its own branch: [All Servers](all-servers.md) shows which one |
    | **Log, JSON** | What the job has written, and its result for programs. `9 Logs` leads to the table with the log of each test |
    | `-` | There is no such test for this design, or it has not run yet |

??? info "Sections: what each one shows"
    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local Hardware Result](#local-hardware-result)** | Started by a person or an AI agent, directly on the server |
    | **[GitHub Hardware Statistics](#github-hardware-statistics)**, **[Hardware Statistics](#hardware-statistics)** | How often each version of a design has run, and its latest result. One for GitHub issues, one for local jobs |
    | **[Recent Hardware](#recent-hardware)** | The latest 30 jobs |

??? info "DB Branch: where the results of a server are"
    Each server stores its results in its own [DB Branch](index.md#server-and-db-branch).

    <!-- db-list -->

    <!-- server-list -->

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

??? info "Picture: what it shows"
    A design is checked twice: first as files, later as a part of a real board. Both results are in the row of the same `HW_ID`, so you see whether a mistake was already in the design.
