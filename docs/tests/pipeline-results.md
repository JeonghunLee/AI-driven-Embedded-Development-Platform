# Pipeline Results

<br/>

!!! abstract "Pipeline Results"
    Results of the **pipelines**: at least two steps in order, such as build, flash, and test.
    Go Back to the [Execution Results](index.md) · [CI/CD Results](ci-cd-results.md) · [CT Results](ct-results.md) · [What Is a Pipeline](../tools/pipeline-runner.md)

??? question "GitHub Issue and Local: is a job listed twice?"
    | Table | Which jobs | Listed twice |
    |---|---|---|
    | **[GitHub Issue](#github-issue)** | A request on GitHub has started it | No, never in Local |
    | **[Local](#local-pipeline-result)** | It was started on the server itself | No, never in GitHub Issue |

    Both have the same two tables, and count only their own jobs. **Statistics** tells how often each pipeline has run. **Recent** has one row for each job. So a job is a row in Recent, and is counted in Statistics.

    The tests of a pipeline are also in the [CT Results](ct-results.md), and its `DV_ID`s in the [Hardware Results](hardware-results.md), one by one.

## GitHub Issue

<br/>

??? info "Jobs: what is in this table"
    The same pipelines, but asked for with a [GitHub Issue](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues), from anywhere and without a login on the server. The server runs it and answers in the issue. See [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md).

    Select the **number** to open the issue with the request and the answer, the **PIPELINE_ID** to see the result, a **CI_ID** or **CD_ID** to see what was built and brought onto the board, or a **CT_ID** to see this test in it.

### GitHub Pipeline Statistics

<!-- issue-continuous-table -->

### GitHub Recent Pipelines

<!-- issue-table -->

## Local Pipeline Result

<br/>

??? info "Jobs: what is in this table"
    An AI agent has started them, for example with `run_pipeline("PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001")`. They are published when the pipeline has [`report = ["db-branch"]`](../tools/pipeline-runner.md#reports).

    **Statistics** tells how often each pipeline has run, and **Recent** has one row for each job. Jobs of GitHub issues are not here, they have their own tables above.

### Pipeline Statistics

<!-- continuous-table -->

??? info "Table: what the columns mean"
    The statistics of the local jobs: one row for each pipeline on each board, mode, and server. Look at **Result**. The ID leads to the newest result, and the other tables have the logs.

### Recent Pipelines

<!-- recent-table -->

??? info "Table: what the columns mean"
    The latest 30 jobs, the newest first.

## Explanations

<br/>

??? info "Terms: the words on this page"
    | Term | Meaning |
    |---|---|
    | **Date, Total Time** | The first column: the newest is at the top. When the job started, with a link to its results, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known. If a GitHub issue has asked for the job, its number is below |
    | **PIPELINE_ID** | The name of a pipeline: several steps that run one after another by themselves |
    | **CI_ID, CD_ID** | What the pipeline has [built and brought onto the board](ci-cd-results.md). `-` means that its steps build and flash without an ID, or not at all |
    | **CT_ID or DV_ID** | The [tests](ct-results.md) inside the pipeline: one, many, or none. `-` means that its steps test the board directly |
    | **Step** | One of them, such as `build.build` or `deploy.flash` |
    | **CI, CD, CT** | Build the software, put it on the board, and test it |
    | **BOARD_ID** | The board that was tested |
    | **Mode** | `hil` (hardware in the loop) uses the real board, `mock` only imitates it |
    | **Result** | `passed` or `failed`, and how many of all runs have passed, such as `4 / 5`. One run that has failed is enough for `failed` |
    | **Result (Pipeline Count)** | In the statistics: the result of the newest job, and below it how many of all runs have passed. `failed, 4 / 5 passed`: it has failed now, and passed 4 times of 5 |
    | **DB Branch** | Where the result is stored. Each server has its own branch: [All Servers](all-servers.md) shows which one |
    | **Log, JSON** | What the job has written, and its result for programs. `9 Logs` leads to the table with the log of each step |

??? info "Sections: what each one shows"
    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local Pipeline Result](#local-pipeline-result)** | Started by a person or an AI agent, directly on the server |
    | **[GitHub Pipeline Statistics](#github-pipeline-statistics)**, **[Pipeline Statistics](#pipeline-statistics)** | How often each pipeline has run, and its latest result. One for GitHub issues, one for local jobs |
    | **[Recent Pipelines](#recent-pipelines)** | The latest 30 jobs |

??? info "Pipeline page: everything of one pipeline"
    The result page of a pipeline has the parts that it has run, always in the order CI, CD, CT. It is the [format of every result](index.md#format-of-a-result). The first line leads back to this list, and the parts **CI/CD Results (All)** and **CT Results (All)** lead to the [CI/CD Results](ci-cd-results.md) and the [CT Results](ct-results.md):

    | Part of the page | Shows | Log and JSON |
    |---|---|---|
    | **Environment** | The server, the board, its source, the equipment, and the builds | - |
    | **PIPELINE Summary** | Passed or failed, and when it ran and the **total time** | JSON of the whole job |
    | **Run Steps** | Every step in its order, of the last run when there were several, when it started, and how long it took, with the total | Of each step |
    | **Run Logs** | The logs of the whole run, not of one step, such as the UART, the kernel, and Docker, and [what the Local LLM was asked](../tools/local-llm.md#ai-logs) about the logs | The log |
    | **Compare Results of the Same Test** | Each run of the same pipeline on the same board, with its GitHub issue: at most 10 | Of each result |
    | **CI/CD Results (All)** | Each `CI_ID` and `CD_ID` | See the steps |
    | **CT Results (All)** | Each `CT_ID` | Of each test |
    | **CT Details** | Values and pictures of each `CT_ID`. The `CT_ID`s of the [CT Results](ct-results.md) lead here | Of each test |

??? info "DB Branch: where the results of a server are"
    Each server stores its results in its own [DB Branch](index.md#server-and-db-branch).

    <!-- db-list -->

    <!-- server-list -->

??? question "Importance: why you need this"
    | Reason | Example |
    |---|---|
    | **The first failed step shows where the cause is** | In the source, in the connection to the board, or in the firmware. After it, there is nothing useful to test any more |
    | **One failed run counts** | 1 of 10 is a real problem that happens only sometimes |
    | **A high count in Result makes it trustworthy** | Passing once can be luck; passing 100 times is not |
