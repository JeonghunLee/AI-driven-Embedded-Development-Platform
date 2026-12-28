# Execution Results

<br/>

!!! abstract "Execution Results"
    What the development servers have done: builds, deployments, tests, pipelines, checks of designs, and patches. Each server has its own **DB Branch**: a Git branch that stores only test results, like a database.
    [Pipeline reports](../tools/pipeline.md#reports) · [Repeat tests with GitHub issues](../tools/repeat-tests.md)

## Result Pages

<br/>

| Page | Shows |
|---|---|
| **[All Servers](remote-server.md)** | Each server with its DB Branch. One page for each server, with all kinds of results below as tabs, and what the server is: operating system, boards, equipment, and programs |
| **[Pipeline Results](pipeline-results.md)** | Several steps in order, such as build, flash, and test, by `PIPELINE_ID` |
| **[CI/CD Results](ci-cd-results.md)** | Builds and what is on the boards, by `CI_ID` and `CD_ID` |
| **[CT Results](pytest-results.md)** | Tests of a board and its instruments with Pytest, by `CT_ID`. No `DV_ID`: these are in the Hardware Results |
| **[Patch Results](patch-results.md)** | Patches of the target source, with the test that has found the bug and the analysis, by `PATCH_ID` |
| **[Hardware Results](hardware-results.md)** | Checks of each version of a design, by `HW_ID`, with every `DV_ID` |

Each result names its **`BOARD_ID`**, the equipment, the mode (`mock` or `hil`), the tested commit, and **when it ran and how long**, and leads back to these pages.

??? info "Read an ID, and select it"
    The first two letters say what it is, see [ID Structure](../ids.md). In the results, every ID is a link:

    | ID | Leads to |
    |---|---|
    | **`PL-`** `PIPELINE_ID` | The result of this job; on the page of the result, its settings and steps on GitHub |
    | **`CI-`**, **`CD-`** | The result of this job; on the page of the result, what [CI](../pipeline/ci.md) and [CD](../pipeline/cd.md) are |
    | **`CT-`**, **`DV-`** | This test in the result |
    | **`BD-`** `BOARD_ID` | The board with its settings, on the page of its server |
    | **`HW-`** `HW_ID` | The newest result of this design |
    | **`PT-`** `PATCH_ID` | The patch with its bug, tests, and analysis |
    | **`#12`** GitHub Issue | The request and the answer |

## Format of a Result

<br/>

Every result has the same parts in the same order: the page of a result on this site, the answer to a GitHub issue, and `report.md` on the server. Pipeline, CI/CD, CT, and Hardware Results differ only in the parts that they do not need. Below the summary and each part, **Go Back to all ...** leads to the list of its kind.

| Order | Part | Shows |
|---|---|---|
| **1** | **Environment** | Where it has run, see below |
| **2** | **Summary** | `PASS` or `FAIL`, the failure rate, the IDs, the `RUN_ID`, the execution date, and the **total time** of all runs with their pauses |
| 3 | Steps, Other Logs, Other Results | Below the summary: each step with its time and the total, the logs of no step, and the latest results of the same test |
| 4 | CI / CD | Each `CI_ID` and `CD_ID` with its build |
| 5 | CT or DV | Each `CT_ID` or `DV_ID` with its result and time |
| 6 | Details, Captures | The values and the pictures |

The answer to an issue also has **Request Latency** after the environment: how long the request has waited. For a design, a bug, or a patch, **Hardware Summary** or **Patch Summary** follows.

??? info "Environment: always the first table"
    | Row | Example | Why it is there |
    |---|---|---|
    | **Server** | `Server-JH` | A result belongs to its server; the name leads to its page |
    | **Server OS**, **hardware**, **software** | Ubuntu 24.04, kernel, processor, and the version of this software | They are recorded at the time of the run, so a later update does not change an old result |
    | **`BOARD_ID`** | `BD-ESP32` | Real, virtual, or imitated |
    | `HW_ID` | `HW-PCB-FILTER-001` | The versions of the designs |
    | **Source of the board** | `6a48ae7`, or `not in Git yet` | The Git commit of the firmware. It appears by itself as soon as your project is in Git; `-dirty` means that files were changed after the commit |
    | Equipment, Fixture Mode | `ft2232`, `hil` | What has measured, and whether it was real |
    | `CI_ID`, `CD_ID` | `CI-ESP32-001` | Which build was made, and which one is on the board |

    A `-` means that the row does not apply.

## Parts of a List

<br/>

??? info "Every page of a kind has the same parts"
    **Each server stores its own results**, so Pipeline, CI/CD, CT, Patch, and Hardware Results are built in the same way:

    | Part | Shows |
    |---|---|
    | **GitHub Issue** | What a request on GitHub has started, in the same two tables as Local |
    | **Local ... Result** | What was started on a server, in the next two tables |
    | **Continuous ...** | Statistics, kept simple: how often each ID has run, and its latest result. GitHub Issue and Local are counted separately |
    | **Recent ...** | The latest 30 |
    | **Explanations** | The terms, the DB Branch, and the server: closed boxes that open with a click, because the tables come first |

    **All tables have their columns in the same order**, so you find a value in the same place:
    **Date, Total Time** → `BOARD_ID` → the other IDs → Mode → Result → how many runs → **DB Branch** → **Log, JSON**. Each server has its own DB Branch, and [All Servers](remote-server.md) shows which one. The files are always in the last column.
    The newest row is at the top. If a GitHub issue has asked for the job, its number is below the date; there is no column of its own for it. A table of patches has the `PATCH_ID` after the date.

??? tip "Two ways to the same results"
    **By kind:** the pages Pipeline, CI/CD, CT, Patch, and Hardware Results show all servers together. **By server:** its page shows only its own results, and you change the kind with the tabs.

## Results by DB Branch

<br/>

<!-- result-tabs -->

## Get the Results of a Server

<br/>

| | DB Branch | `scp` |
|---|---|---|
| **What** | Report, JSON, SVG captures, and the end of the logs | Everything: whole logs of all runs, CSV, MAT |
| Who moves it | The server pushes it to GitHub | You copy it |
| Use it to | Keep a history, and compare several servers | Analyze one job in detail |

```bash
scp -r dev-server:workspace/result/<BOARD_ID>/<RUN_ID> .
```

```mermaid
flowchart LR
    A["Server-JH"] -->|git push| DA[("DB Branch <br/> db_result_00")]
    B["Next server"] -->|git push| DB[("DB Branch <br/> db_result_01")]
    DA --> SITE["Result page <br/> on this site"]
    DB --> SITE
    SITE --> ISSUE["Comment in the <br/> GitHub issue"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class A,B entry
    class SITE,ISSUE result
    class DA,DB focus
```

??? info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **DB Branch** | Each server writes only onto its own one, so two servers never disturb each other |
    | Result page | This site reads all DB Branches and shows them together |
    | Comment | Only for a job that a GitHub issue has started |

## DB Branches

<br/>

**Each server has its own DB Branch**, and no other server writes there. You set nothing: a new server takes the next free number with its first result.

| DB Branch | Belongs to |
|---|---|
| `db_result_00` | **Server-JH** |
| `db_result_01` | The next server that publishes a result |

After 1000 jobs, a server takes another free number and goes on there. The site still shows its older branch.

What a job stores on the branch, in `docs/tests/<server>/`:

| File | Content |
|---|---|
| `<RUN_ID>.md` | **Report**: the result page |
| `<RUN_ID>.json` | **JSON**: the summary of the report, for programs |
| `<RUN_ID>/*.svg` | **Captures**: the pictures of the last run, at most 60, each up to 1 MB |
| `<RUN_ID>/*.log` | **Log**: the related logs of the last run and of the first failed run, the last 300 lines of each, at most 40 logs. Only with `publish_details = true` |
| `<RUN_ID>/*.json` | **JSON** of each step of the last run: its result, its time, and its tests |
| `<RUN_ID>/run-*-test-<CT_ID>.log`, `.json` | **Log and JSON of each `CT_ID` and `DV_ID`** of the last run, also when several of them ran in one step, at most 300 tests. The log only with `publish_details = true` |
| `settings/` | The [settings files](remote-server.md#saved-settings) and own pipelines of the server, without private values |
| `patches.json` | The [patches](patch-results.md) of the project, never with the change itself |
| `server.json` | What the server says about itself, shown on its page in [All Servers](remote-server.md) |

??? info "Log and JSON on a result page"
    A **log** is what a step or a test has written, such as the output of pytest or the text of the USB-UART. It shows why a run has failed. The **JSON** has the same numbers as the page, in a form that a program can read. **Every table with results links both**, and so do the details of each test. `9 Logs` means that the job has several: it leads to the table with the log of each test or step. **Each `CT_ID` and `DV_ID` has its own two files.** Results until v0.17.0 link those of the step that has run the test. The JSON of the whole job is in the summary.

### How the Server Pushes a Result

**`~/workspace` and `result/` are no Git repositories, and need no Git settings.** For each result the server makes a small Git repository in a temporary folder, pushes from there, and deletes it:

```mermaid
flowchart LR
    RESULT["result/&lt;BOARD_ID&gt;/<br/>&lt;RUN_ID&gt;/"] -->|"1. copy report, <br/> pictures, logs"| TEMP["Temporary folder <br/> with Git"]
    BRANCH[("DB Branch <br/> on GitHub")] -->|"2. git fetch, <br/> only the latest state"| TEMP
    TEMP -->|"3. git commit, <br/> git push"| BRANCH
    TEMP -.->|"4. delete"| GONE["Nothing is left <br/> on the server"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class RESULT entry
    class BRANCH,GONE result
    class TEMP focus
```

??? info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | `result/` | The original. It always stays on the server, also when the push fails |
    | **Temporary folder** | A new one for each result, so that two jobs that end together do not disturb each other |
    | Nothing is left | Only the temporary folder is deleted, never the result |

| Git needs | Where it comes from |
|---|---|
| A repository | `git init` in the temporary folder, each time |
| Name and email of the commit | A fixed name of the server program with an address at `localhost`, never yours |
| Login to GitHub | The [token](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/docs/github-setup.md#token) of the server, through HTTPS. **No SSH key** |

If another job was faster, the server fetches the new state and tries again, up to 6 times. It never pushes with force.

This is only for results. The source of your board needs a real clone with its history, see [Server to GitHub](../mcp-server.md#server-to-github).

### Send a Result Later

A result goes to GitHub by itself only if one of these is true. Otherwise it stays in `~/workspace/result`:

| The run was started | Goes to GitHub |
|---|---|
| By a GitHub issue | Yes |
| Of a pipeline with `report = ["db-branch"]` | Yes |
| With `lnxdev-cli run ... --publish` | Yes |
| By a person in a terminal: `lnxdev-cli run`, the task `CLI: Run`, or `pytest` | **It asks you.** Only `y` sends it, Enter does not |
| In the [Testing view](../mcp-server.md#tests-in-the-testing-view) of VS Code | No. It shows the `RUN_ID` for the task `Results: Publish` |
| In any other way, for example by an AI agent | **No** |

**You can send it later. The test does not run again:**

```bash
lnxdev-cli publish                                  # which results are not on GitHub yet?
lnxdev-cli publish 20260115-100000-PL-hello         # send this one
lnxdev-cli publish --latest 5                       # send the newest 5
lnxdev-cli publish --choose                         # show them with numbers, and ask which ones to send
```

In VS Code, these are the tasks `Results: Not on GitHub` and `Results: Publish` in the window [on the server](../mcp-server.md#server-tasks). The report is the same as if it had been sent at once, only without the summary of the local LLM.

!!! info "Which results can be sent"
    Those since v0.17.0. Older ones do not say on which server and with which source they have run, so they cannot be compared with others.

### Why a Branch of Its Own

| Reason for a branch of its own | Otherwise |
|---|---|
| **Only source commits on `main`** | One more commit for each job |
| `git push` works as usual | `git pull` before almost every push |
| The working folder stays small | It grows with every result |

!!! warning "Keep these branches"
    Do not merge, edit, or delete them. They hold the results, and comments in issues link to them.

## Setup

<br/>

1. Create the token and `[db_branch]`, see [Result Site](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/docs/github-setup.md#result-site).

2. Turn it on for a pipeline, or in `pipeline_runner.toml` for all. Jobs for GitHub issues need no setting.

    ```toml
    report = ["db-branch"]
    ```

| Behavior | Detail |
|---|---|
| The site | With `site` in `[db_branch]`, it is built again after every job, from the latest release and all DB Branches; this needs one or two minutes |
| Comment in an issue | Waits until the page can be opened, and then links to it |
| GitHub cannot be reached | The result of the pipeline stays the same, and the report is in `result/<BOARD_ID>/<RUN_ID>` as always |

!!! danger "The results can be public"
    Published are the [saved settings](remote-server.md#saved-settings) of the server without private values, the names of the pipeline, board, and steps, times, measured values, the tested commit, and all SVG files of the job. Logs, error lines, the summary, and own pipelines are only published with `publish_details = true` in `[db_branch]`; that hides the home directory, account, host name, IP and MAC addresses, and the serial numbers in `/dev/serial/by-id`, but not other internal details.
