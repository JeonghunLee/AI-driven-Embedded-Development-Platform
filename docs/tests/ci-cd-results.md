# CI/CD Results

<br/>

!!! abstract "CI/CD Results"
    What **CI** has built, and what **CD** has brought onto the boards of all servers. For only one server, select it in [Results by Server](remote-server.md): its page has a tab for them.
    Go Back to the [Execution Results](index.md) · [CI](../pipeline/ci.md) · [CD](../pipeline/cd.md) · [Pipeline Results](pipeline-results.md)

    | Section | What it shows |
    |---|---|
    | **[State Today](#state-today)** | One row for each `CI_ID` and `CD_ID` of each server |
    | **[Recent Jobs](#recent-jobs)** | The latest 30 jobs |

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

!!! info "What the picture shows"
    CI keeps each build that has passed, and CD takes it from there without building again. So the same **Build** in the row of a `CI_ID` and of a `CD_ID` means that exactly this build is on the board.

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **CI_ID** | What is built and verified, such as `CI-HELLO-001` |
    | **CD_ID** | Which build is brought onto which board, such as `CD-HELLO-001` |
    | **Build** | The commit of the source from which it was built. `-` means that nothing was built or written, for example after a failure |
    | **Issue** | The GitHub issue that asked for it, with the form [CI/CD Request](../tools/repeat-tests.md#three-forms). `-` means that it was started on the server |
    | **Execution Count** | How often it has run, in all results together |

!!! question "Why is this important"
    | Reason | Example |
    |---|---|
    | **You see which build is on a board** | A test result is only useful when you know what was tested |
    | **You find the last good build** | With its commit you can [go back to it](../pipeline/cd.md) |

## State Today

<br/>

A `CI_ID` or `CD_ID` that ran inside a pipeline is in the [Pipeline Results](pipeline-results.md), not here.

<!-- ci-cd-table -->

## Recent Jobs

<br/>

The newest first. A job can have both: then the build of the `CI_ID` was brought onto the board of the `CD_ID`. Jobs that were started on the server are here when they were started with `--publish`:

```bash
lnxdev-pipeline run CI-HELLO-001 --publish
```

<!-- ci-cd-recent -->
