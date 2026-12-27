# Result Data Format

<br/>

!!! abstract "Result Data Format"
    What a job writes into `result/`, for programs that read it. People read `report.md` or the [result pages](../tests/index.md).
    [ID Structure](../ids.md) · [Folder of a Job](../tools/main-mcp.md#folder-of-a-job) · [CLI Commands](cli.md)

```mermaid
flowchart LR
    J["result/BOARD_ID/ <br/> RUN_ID/"] --> R["report.json <br/> ALL RUNS"]
    J --> M["report.md <br/> for people"]
    J --> N["run-001/ <br/> report.json"]
    N --> L["build/, deploy/, test/, <br/> debug/, profiling/, logs/"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class J entry
    class R,N focus
    class M,L result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **`report.json` of the job** | Numbers of all runs together: how often it failed |
    | **`report.json` of a run** | Every step of this one run, with its log |
    | Folders | Only those that the run needed |

    The checks of a design are in `result/hw/<HW_ID>/<RUN_ID>/`, with the same files.

## Report of a Job

<br/>

`result/<BOARD_ID>/<RUN_ID>/report.json`:

| Field | Type | Meaning |
|---|---|---|
| `run_id` | Text | The `RUN_ID`: start and name, such as `20260115-100000-hello` |
| `pipeline` | Text | The `PIPELINE_ID`, `CI_ID`, or `CD_ID`; `board-test` for a single test |
| `directory` | Text | Where the commands ran |
| `device` | Text or `null` | The `BOARD_ID` in `devices.toml` |
| `board` | Text | `MOCK` or `HIL` with the devices, or `no board` |
| `hw_ids` | List | The design that was checked, or all designs in the board; can be empty |
| **`statistics`** | Table | `runs`, `failed_runs`, `failure_percent`, the range `lowest_percent` to `highest_percent` with 95% confidence, and `failures_by_step` |
| `interval_seconds` | Number | Pause between two runs |
| `failed_runs` | List | Numbers of the runs that failed |
| `tests` | Table | For each `CT_ID` or `DV_ID`: `mode`, how often it `passed`, `failed`, and was `skipped`, `seconds` of the last run, and `values` with the smallest, largest, and last number |

## Report of a Run

<br/>

`result/<BOARD_ID>/<RUN_ID>/run-001/report.json`:

| Field | Meaning |
|---|---|
| `run_id`, `pipeline`, `directory`, `folder` | `run_id` is the `RUN_ID` of the whole job; `folder` is this repetition |
| **`finished`, `passed`, `stopped`** | The result. After `stopped`, `passed` says nothing |
| **`steps`** | One entry for each step, see below |
| `builds` | Each `CI_ID` with the build that it has kept, and each `CD_ID` with the build on the board |

Each entry of `steps`:

| Field | Meaning |
|---|---|
| `stage`, `name` | `build`, `deploy`, `test`, `check`, or `diagnose`, and the name of the step |
| **`status`** | `waiting`, `running`, `passed`, `failed`, or `skipped` |
| `seconds`, `pause_seconds` | How long it took, and the pause before it |
| **`failure`** | Why it failed or was skipped |
| `issues` | Errors and warnings of the log: `level`, `line`, `count`, and `text` |
| `log`, `log_end` | Path of the log; its end only for a step that failed |
| `values` | Numbers that have a limit |
| `profile` | The top lines of a profiler |

## Record of a Build

<br/>

`result/<BOARD_ID>/builds/<CI_ID>/<commit>/build.json`:

| Field | Meaning |
|---|---|
| `ci_id`, `source`, `built`, `run_id` | Which `CI_ID`, commit, time, and job |
| `firmware`, `sha256` | The file that CD flashes, and the checksum of all kept files |
| `environment` | `toolchain`, the versions of `programs`, and `variables`, see [Environment of a CI_ID](../pipeline/ci.md#environment-of-a-ci_id) |

## Records of Bugs and Patches

<br/>

| File | Fields |
|---|---|
| `result/<BOARD_ID>/bugs/<BUG_ID>/bug.json` | `bug_id`, `state`, `title`, `test_ids`, `mode`, `run_id`, `failed`, `runs`, `root_cause`, `references`, `commit`, `issue`, `found_by`, `found`, `patches` |
| `result/<BOARD_ID>/patches/<PATCH_ID>/patch.json` | `patch_id`, `bug_id`, `state`, `summary`, `diff`, `proposed_by`, `history`, `approved`, `verified_run`, `commit`, `tested` (the build that has passed), and a copy of the bug: `bug`, `mode`, `tests`, `root_cause`, `references`, `issue`, `failed_run` |

!!! info "Older results"
    Until v0.14.1, the files called the `RUN_ID` `job_id`, and a patch had `failed_job` and `verified_job`. The server and this site still read these files, and show the new names.

!!! warning "Only read these files"
    The server writes them and compares them with the jobs. A file that was changed by hand makes the record wrong. See [BUG Management](../code-modification/bug.md) and [PATCH Management](../code-modification/patch.md).

!!! danger "Paths are internal"
    `directory`, `folder`, and `log` contain the account name of the server. Results on the [DB Branch](../tests/index.md#db-branches) are published without them; do not put a `report.json` into an issue.

!!! success "Next"
    See real results in [Execution Results](../tests/index.md).
