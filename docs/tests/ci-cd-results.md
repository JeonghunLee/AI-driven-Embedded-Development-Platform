# CI/CD Results

<br/>

!!! abstract "CI/CD Results"
    What **CI** has built, and what **CD** has brought onto the boards of all servers. For only one server, select it in [Results by Server](remote-server.md): its page has a tab for them.
    Go Back to the [Execution Results](index.md) · [CI](../pipeline/ci.md) · [CD](../pipeline/cd.md) · [Pipeline Results](pipeline-results.md)

??? question "GitHub Issue and Local: is a job listed twice?"
    | Table | Which jobs | Listed twice |
    |---|---|---|
    | **[GitHub Issue](#github-issue)** | A request on GitHub has started it | No, never in Recent |
    | **[Continuous CI/CD](#continuous-cicd)** | Both kinds, because it shows the state today | Yes: the newest result of each `CI_ID` and `CD_ID` of a server |
    | **[Recent CI/CD](#recent-cicd)** | It was started on the server itself | No, never in GitHub Issue |

    A `CI_ID` or `CD_ID` that ran inside a pipeline is in the [Pipeline Results](pipeline-results.md), not here.

## GitHub Issue

<br/>

<!-- issue-table -->

??? info "About these jobs"
    The same builds and deployments, but asked for with a [GitHub Issue](https://github.com/JeonghunLee/MCP-based-Linux-Development-Server/issues), with the form [CI/CD Request](../tools/repeat-tests.md#five-forms). The server runs it and answers in the issue. See [GitHub Issue-driven Workflow](../tools/repeat-tests.md).

    Select the **number** to open the issue with the request and the answer, or the **CI_ID** or **CD_ID** to see the result.

## Local CI/CD Result

<br/>

??? info "About these jobs"
    Started on the server itself, and published: `lnxdev-pipeline run CI-HELLO-001 --publish`

    **The two tables below repeat each other.** Recent has one row for each job, and Continuous one row for each `CI_ID` and `CD_ID` of a server, with the newest of these jobs and how often it has run.

### Continuous CI/CD

<!-- continuous-table -->

??? info "About this table"
    One row for each `CI_ID` and `CD_ID` of a server, with its state today. The jobs of GitHub issues count here as well, because they also change what is on the board.

### Recent CI/CD

<!-- recent-table -->

??? info "About this table"
    The latest 30 jobs, the newest first. A job can have both IDs: then the build of the `CI_ID` was brought onto the board of the `CD_ID`.

## Explanations

<br/>

??? info "Terms"
    | Term | Meaning |
    |---|---|
    | **Date, Total Time** | The first column: the newest is at the top. When the job started, with a link to its results, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known. If a GitHub issue has asked for the job, its number is below |
    | **CI_ID** | What is built and verified, such as `CI-HELLO-001` |
    | **CD_ID** | Which build is brought onto which board, such as `CD-HELLO-001` |
    | **Build** | The commit of the source from which it was built. `-` means that nothing was built or written, for example after a failure |
    | **BOARD_ID** | The board that got the build. `-` for a `CI_ID`, because it only builds |
    | **Mode** | `hil` (hardware in the loop) is a real board, `mock` a virtual one |
    | **Latest Result** | `passed` or `failed` in the newest job |
    | **Execution Count** | How often it has run, in all results together |
    | **Failed runs** | How many of the runs of one job failed. One is enough for the result `failed` |
    | **Server, DB Branch** | Where the job ran, with a link to the page of this server, and the report on the [DB Branch](index.md#db-branches) |
    | **Log, JSON** | What the job has written, and its result for programs. `9 Logs` leads to the table with the log of each step |

??? info "What each section shows"
    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local CI/CD Result](#local-cicd-result)** | Started by a person or an AI agent, directly on the server |
    | **[Continuous CI/CD](#continuous-cicd)** | The state today: one row for each `CI_ID` and `CD_ID` of each server, and which build is on the board |
    | **[Recent CI/CD](#recent-cicd)** | The latest 30 jobs |

??? info "DB Branch and server"
    Each server stores its results in its own [DB Branch](index.md#db-branches).

    <!-- db-list -->

    <!-- server-list -->

??? question "Why is this important"
    | Reason | Example |
    |---|---|
    | **You see which build is on a board** | A test result is only useful when you know what was tested |
    | **You find the last good build** | With its commit you can [go back to it](../pipeline/cd.md) |

```mermaid
flowchart LR
    CI["CI_ID <br/> build and verify"] --> K[("Kept build <br/> named by its commit")]
    K --> CD["CD_ID <br/> onto the board"]
    CI --> R["CI/CD Results <br/> this page"]
    CD --> R

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class CI,CD entry
    class K focus
    class R result
```

??? info "What the picture shows"
    CI keeps each build that has passed, and CD takes it from there without building again. So the same **Build** in the row of a `CI_ID` and of a `CD_ID` means that exactly this build is on the board.
