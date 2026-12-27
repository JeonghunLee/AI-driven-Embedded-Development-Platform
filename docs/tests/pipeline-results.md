# Pipeline Results

<br/>

!!! abstract "Pipeline Results"
    Results of the **pipelines**: at least two steps in order, such as build, flash, and test.
    Go Back to the [Execution Results](index.md) · [CI/CD Results](ci-cd-results.md) · [CT Results](pytest-results.md) · [What Is a Pipeline](../tools/pipeline.md)

    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local Pipeline Result](#local-pipeline-result)** | Started by a person or an AI agent, directly on the server |
    | **[Continuous Pipelines](#continuous-pipelines)** | The state today: one row for each pipeline, and how often it has run |
    | **[Recent Pipelines](#recent-pipelines)** | The latest 30 jobs |

??? info "One page has everything of a pipeline"
    A pipeline contains CI, CD, and CT, so its result page has all of them, always in this order. It is the [format of every result](index.md#format-of-a-result). The first line leads back to this list, and the parts **CI / CD** and **CT** lead to the [CI/CD Results](ci-cd-results.md) and the [CT Results](pytest-results.md):

    | Part of the page | Shows | Log and JSON |
    |---|---|---|
    | **Environment** | The server, the board, its source, the equipment, and the builds | - |
    | **PIPELINE Summary** | Passed or failed, and when it ran and the **total time** | JSON of the whole job |
    | **CI / CD** | Each `CI_ID` and `CD_ID` | One link for each of their steps |
    | **CT** | Each `CT_ID` | Of each test |
    | **Steps of the Last Run** | Every step in its order, when it started, and how long it took, with the total | Of each step |
    | **Other Logs** | What belongs to no step, such as the UART | The log |
    | **CT Details** | Values and pictures of each `CT_ID`. The `CT_ID`s of the [CT Results](pytest-results.md) lead here | Of each test |

## GitHub Issue

<br/>

!!! abstract "GitHub Issue"
    The same pipelines, but asked for with a [GitHub Issue](https://github.com/JeonghunLee/MCP-based-Linux-Development-Server/issues), from anywhere and without a login on the server. The server runs it and answers in the issue. See [GitHub Issue-driven Workflow](../tools/repeat-tests.md).

Select the **number** to open the issue with the request and the answer, the **PIPELINE_ID** to see the result, a **CI_ID** or **CD_ID** to see what was built and brought onto the board, or a **CT_ID** to see this test in it.

<!-- issue-table -->

## Local Pipeline Result

<br/>

!!! abstract "Local Pipeline Result"
    Pipelines that were started on the server itself, without an issue. They are here when they were started with `--publish`:

    ```bash
    lnxdev-pipeline run PL-Sim-ESP32 --publish
    ```

??? info "Stored in a DB Branch"
    **Each server stores its results itself**, in its own **DB Branch**: a Git branch that has only results, like a database. This site reads it, and nobody edits it. See [DB Branches](index.md#db-branches).

<!-- db-list -->

??? info "Servers that ran them"
    Each result belongs to the server that made it, with its own boards, instruments, and programs. Select a server to see all of them.

<!-- server-list -->

??? info "Terms"
    | Term | Meaning |
    |---|---|
    | **PIPELINE_ID** | The name of a pipeline: several steps that run one after another by themselves |
    | **CI_ID, CD_ID** | What the pipeline has [built and brought onto the board](ci-cd-results.md). `-` means that its steps build and flash without an ID, or not at all |
    | **CT_ID** | The [tests](pytest-results.md) inside the pipeline: one, many, or none. `-` means that its steps test the board directly |
    | **Step** | One of them, such as `build.build` or `deploy.flash` |
    | **CI, CD, CT** | Build the software, put it on the board, and test it |
    | **BOARD_ID** | The board that was tested |
    | **Mode** | `hil` (hardware in the loop) uses the real board, `mock` only imitates it |
    | **Latest Result** | `passed` or `failed` in the newest job |
    | **Date, Total Time** | When the job started, with a link to its results, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known |
    | **Execution Count** | How often it has run, in all results together |
    | **Failed runs** | How many of the runs of one job failed. One is enough for the result `failed` |

??? question "Why is this important"
    | Reason | Example |
    |---|---|
    | **The first failed step shows where the cause is** | In the source, in the connection to the board, or in the firmware. After it, there is nothing useful to test any more |
    | **One failed run counts** | 1 of 10 is a real problem that happens only sometimes |
    | **A high Execution Count makes a result trustworthy** | Passing once can be luck; passing 100 times is not |

### Continuous Pipelines

One row for each pipeline and mode, with its state today.

<!-- continuous-table -->

### Recent Pipelines

The latest 30 jobs, the newest first.

<!-- recent-table -->
