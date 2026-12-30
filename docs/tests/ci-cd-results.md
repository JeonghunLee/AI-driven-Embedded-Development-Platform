# CI/CD Results

<br/>

!!! abstract "CI/CD Results"
    What **CI** has built, and what **CD** has brought onto the boards of all servers. For only one server, select it in [All Servers](all-servers.md): its page has a tab for them.
    Go Back to the [Execution Results](index.md) · [CI](../pipeline/ci-cd-ct.md#continuous-integration-ci) · [CD](../pipeline/ci-cd-ct.md#continuous-deployment-cd) · [Pipeline Results](pipeline-results.md)

??? question "GitHub Issue and Local: is a job listed twice?"
    | Table | Which jobs | Listed twice |
    |---|---|---|
    | **[GitHub Issue](#github-issue)** | A request on GitHub has started it | No, never in Local |
    | **[Local](#local-cicd-result)** | It was started on the server itself | No, never in GitHub Issue |

    Both have the same two tables, and count only their own jobs. **Statistics** tells how often each `CI_ID` and `CD_ID` has run. **Recent** has one row for each job. So a job is a row in Recent, and is counted in Statistics.

    A `CI_ID` or `CD_ID` that ran **inside a pipeline** is here too, with its `PIPELINE_ID`. Select this to see the whole job, which is also in the [Pipeline Results](pipeline-results.md).

    **Below it is the patch**, if there is one: the `BUG_ID` that this job has found, or the `PATCH_ID` that it has tested. See [Patch Results](patch-results.md).

## GitHub Issue

<br/>

??? info "Jobs: what is in this table"
    The same builds and deployments, but asked for with a [GitHub Issue](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues), with the form [CI/CD Request](../tools/github-issue-driven-workflow.md#five-forms). The server runs it and answers in the issue. See [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md).

    Select the **number** to open the issue with the request and the answer, or the **CI_ID** or **CD_ID** to see the result.

### GitHub CI/CD Statistics

!!! note "Statistics, so without the PIPELINE_ID"
    One row counts all runs together, those of different pipelines and those started alone. The `PIPELINE_ID` of each run is in the table **Recent**.

<!-- issue-continuous-table -->

### GitHub Recent CI/CD

<!-- issue-table -->

## Local CI/CD Result

<br/>

??? info "Jobs: what is in this table"
    An AI agent has started them, for example with `run_pipeline("CI-HELLO-001")`. They are published when `pipeline_runner.toml` has [`report = ["db-branch"]`](../tools/pipeline-runner.md#reports).

    **Statistics** tells how often each `CI_ID` and `CD_ID` has run, and **Recent** has one row for each job. Jobs of GitHub issues are not here, they have their own tables above.

### CI/CD Statistics

!!! note "Statistics, so without the PIPELINE_ID"
    One row counts all runs together, those of different pipelines and those started alone. The `PIPELINE_ID` of each run is in the table **Recent**.

<!-- continuous-table -->

??? info "Table: what the columns mean"
    The statistics of the local jobs: one row for each `CI_ID` and `CD_ID` on each board, mode, and server, also when a pipeline has run it. Look at **Result**. The ID leads to the newest result, which names the build, and the other tables have the logs.

### Recent CI/CD

<!-- recent-table -->

??? info "Table: what the columns mean"
    The latest 30 jobs, the newest first. A job can have both IDs: then the build of the `CI_ID` was brought onto the board of the `CD_ID`.

## Explanations

<br/>

??? info "Terms: the words on this page"
    | Term | Meaning |
    |---|---|
    | **Date, Total Time** | The first column: the newest is at the top. When the job started, with a link to its results, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known. If a GitHub issue has asked for the job, its number is below |
    | **CI_ID** | What is built and verified, such as `CI-HELLO-001` |
    | **CD_ID** | Which build is brought onto which board, such as `CD-HELLO-001` |
    | **PIPELINE_ID** | The [pipeline](pipeline-results.md) that ran them as some of its steps, with a link to its result. `-` means that they ran alone |
    | **Build**, on the page of a result | The commit of the source from which it was built. `-` means that nothing was built or written, for example after a failure |
    | **BOARD_ID** | The board that got the build. `-` for a `CI_ID`, because it only builds |
    | **Mode** | `hil` (hardware in the loop) is a real board, `mock` a virtual one. `-` for a `CI_ID`, because it needs no board |
    | **Result** | `passed` or `failed`, and how many of all runs have passed, such as `4 / 5`. One run that has failed is enough for `failed` |
    | **Result (CI/CD Count)** | In the statistics: the result of the newest job, and below it how many of all runs have passed. `failed, 4 / 5 passed`: it has failed now, and passed 4 times of 5 |
    | **DB Branch** | Where the result is stored. Each server has its own branch: [All Servers](all-servers.md) shows which one |
    | **Log, JSON** | What the job has written, and its result for programs. `9 Logs` leads to the table with the log of each step |

??? info "Sections: what each one shows"
    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local CI/CD Result](#local-cicd-result)** | Started by a person or an AI agent, directly on the server |
    | **[GitHub CI/CD Statistics](#github-cicd-statistics)**, **[CI/CD Statistics](#cicd-statistics)** | How often each `CI_ID` and `CD_ID` has run, and its latest result. One for GitHub issues, one for local jobs |
    | **[Recent CI/CD](#recent-cicd)** | The latest 30 jobs |

??? info "DB Branch: where the results of a server are"
    Each server stores its results in its own [DB Branch](index.md#server-and-db-branch).

    <!-- db-list -->

    <!-- server-list -->

??? question "Importance: why you need this"
    | Reason | Example |
    |---|---|
    | **You see which build is on a board** | A test result is only useful when you know what was tested |
    | **You find the last good build** | With its commit you can [go back to it](../pipeline/ci-cd-ct.md#continuous-deployment-cd) |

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

??? info "Picture: what it shows"
    CI keeps each build that has passed, and CD takes it from there without building again. So the same **Build** on the result page of a `CI_ID` and of a `CD_ID` means that exactly this build is on the board.
