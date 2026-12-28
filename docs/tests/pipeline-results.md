# Pipeline Results

<br/>

!!! abstract "Pipeline Results"
    Results of the **pipelines**: at least two steps in order, such as build, flash, and test.
    Go Back to the [Execution Results](index.md) · [CI/CD Results](ci-cd-results.md) · [CT Results](pytest-results.md) · [What Is a Pipeline](../tools/pipeline.md)

??? question "GitHub Issue and Local: is a job listed twice?"
    | Table | Which jobs | Listed twice |
    |---|---|---|
    | **[GitHub Issue](#github-issue)** | A request on GitHub has started it | No, never in Recent |
    | **[Continuous Pipelines](#continuous-pipelines)** | Both kinds, because it counts all runs | Yes: it counts every job once more |
    | **[Recent Pipelines](#recent-pipelines)** | It was started on the server itself | No, never in GitHub Issue |

    The tests of a pipeline are also in the [CT Results](pytest-results.md), one by one.

## GitHub Issue

<br/>

<!-- issue-table -->

??? info "About these jobs"
    The same pipelines, but asked for with a [GitHub Issue](https://github.com/JeonghunLee/MCP-based-Linux-Development-Server/issues), from anywhere and without a login on the server. The server runs it and answers in the issue. See [GitHub Issue-driven Workflow](../tools/repeat-tests.md).

    Select the **number** to open the issue with the request and the answer, the **PIPELINE_ID** to see the result, a **CI_ID** or **CD_ID** to see what was built and brought onto the board, or a **CT_ID** to see this test in it.

## Local Pipeline Result

<br/>

??? info "About these jobs"
    Started on the server itself, and published:

    ```bash
    lnxdev-pipeline run PL-Sim-ESP32 --publish
    ```

    **The two tables below repeat each other.** Recent has one row for each job. Continuous only counts: how often each pipeline has run in all jobs, also in those of GitHub issues.

### Continuous Pipelines

<!-- continuous-table -->

??? info "About this table"
    The statistics of all jobs: one row for each pipeline on each board, mode, and server, also when a GitHub issue has started it. Look at **Latest** and **Execution Count**. The ID leads to the newest result, and the other tables have the logs.

### Recent Pipelines

<!-- recent-table -->

??? info "About this table"
    The latest 30 jobs, the newest first.

## Explanations

<br/>

??? info "Terms"
    | Term | Meaning |
    |---|---|
    | **Date, Total Time** | The first column: the newest is at the top. When the job started, with a link to its results, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known. If a GitHub issue has asked for the job, its number is below |
    | **PIPELINE_ID** | The name of a pipeline: several steps that run one after another by themselves |
    | **CI_ID, CD_ID** | What the pipeline has [built and brought onto the board](ci-cd-results.md). `-` means that its steps build and flash without an ID, or not at all |
    | **CT_ID** | The [tests](pytest-results.md) inside the pipeline: one, many, or none. `-` means that its steps test the board directly |
    | **Step** | One of them, such as `build.build` or `deploy.flash` |
    | **CI, CD, CT** | Build the software, put it on the board, and test it |
    | **BOARD_ID** | The board that was tested |
    | **Mode** | `hil` (hardware in the loop) uses the real board, `mock` only imitates it |
    | **Latest** | `passed` or `failed` in the newest job |
    | **Execution Count** | How often it has run, in all jobs together, also in those of GitHub issues |
    | **Failed runs** | How many of the runs of one job failed. One is enough for the result `failed` |
    | **DB Branch** | Where the result is stored. Each server has its own branch: [All Servers](remote-server.md) shows which one |
    | **Log, JSON** | What the job has written, and its result for programs. `9 Logs` leads to the table with the log of each step |

??? info "What each section shows"
    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local Pipeline Result](#local-pipeline-result)** | Started by a person or an AI agent, directly on the server |
    | **[Continuous Pipelines](#continuous-pipelines)** | **Statistics of all jobs**: how often each pipeline has run, and its latest result |
    | **[Recent Pipelines](#recent-pipelines)** | The latest 30 jobs |

??? info "One page has everything of a pipeline"
    A pipeline contains CI, CD, and CT, so its result page has all of them, always in this order. It is the [format of every result](index.md#format-of-a-result). The first line leads back to this list, and the parts **CI / CD** and **CT** lead to the [CI/CD Results](ci-cd-results.md) and the [CT Results](pytest-results.md):

    | Part of the page | Shows | Log and JSON |
    |---|---|---|
    | **Environment** | The server, the board, its source, the equipment, and the builds | - |
    | **PIPELINE Summary** | Passed or failed, and when it ran and the **total time** | JSON of the whole job |
    | **Steps of the Last Run** | Every step in its order, when it started, and how long it took, with the total | Of each step |
    | **Other Logs** | What belongs to no step, such as the UART | The log |
    | **Other Results** | The latest results of the same pipeline | Of each result |
    | **CI / CD** | Each `CI_ID` and `CD_ID` | One link for each of their steps |
    | **CT** | Each `CT_ID` | Of each test |
    | **CT Details** | Values and pictures of each `CT_ID`. The `CT_ID`s of the [CT Results](pytest-results.md) lead here | Of each test |

??? info "DB Branch and server"
    Each server stores its results in its own [DB Branch](index.md#db-branches).

    <!-- db-list -->

    <!-- server-list -->

??? question "Why is this important"
    | Reason | Example |
    |---|---|
    | **The first failed step shows where the cause is** | In the source, in the connection to the board, or in the firmware. After it, there is nothing useful to test any more |
    | **One failed run counts** | 1 of 10 is a real problem that happens only sometimes |
    | **A high Execution Count makes a result trustworthy** | Passing once can be luck; passing 100 times is not |
