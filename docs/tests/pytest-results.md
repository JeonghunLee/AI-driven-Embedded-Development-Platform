# CT Results

<br/>

!!! abstract "CT Results"
    Continuous Testing (**CT**) with Pytest: tests of a **board** (`BOARD_ID`) and its instruments, one test or a group, once or repeatedly.
    Go Back to the [Execution Results](index.md) · [CI/CD Results](ci-cd-results.md) · [Pipeline Results](pipeline-results.md)

## GitHub Issue

<br/>

<!-- issue-table -->

??? info "About these jobs"
    The same tests, but asked for with a [GitHub Issue](https://github.com/JeonghunLee/MCP-based-Linux-Development-Server/issues), from anywhere and without a login on the server. The server runs it and answers in the issue. See [GitHub Issue-driven Workflow](../tools/repeat-tests.md).

    Select the **number** to open the issue with the request and the answer, the **CT_ID** to see the result, or the **PIPELINE_ID** to see the whole pipeline.

## Local CT Result

<br/>

Started on the server itself, and published: `lnxdev-board-test run CT-UART-003 --publish`

### Continuous Tests

One row for each test and mode, with its state today.

<!-- continuous-table -->

### Recent Tests

The latest 30 jobs, the newest first.

<!-- recent-table -->

## Explanations

<br/>

??? info "Terms"
    | Term | Meaning |
    |---|---|
    | **CT_ID** | The name of a test, such as `CT-JTAG-001`. With `*`, it is a group of tests |
    | **PIPELINE_ID** | The [pipeline](pipeline-results.md) that ran the test as one of its steps. `-` means that the test ran alone |
    | **Category** | What a test looks at: `functional`, `communication`, `timing`, or `debug` |
    | **BOARD_ID** | The board that was tested. In *Continuous Tests*, the one of the newest job |
    | **Mode** | `hil` (hardware in the loop) uses the real board, `mock` only imitates it |
    | **Latest Result** | `passed` or `failed` in the newest job |
    | **Log**, **JSON** | What this test has written, and its result for programs, both of the newest job. `9 Logs` leads to the table with the log of each test |
    | **Date, Total Time** | When the job started, with a link to its results, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known |
    | **Execution Count** | How often it has run, in all results together |
    | **Failed runs** | How many of the runs of one job failed. One is enough for the result `failed` |

??? info "What each section shows"
    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local CT Result](#local-ct-result)** | Started by a person or an AI agent, directly on the server |
    | **[Continuous Tests](#continuous-tests)** | The state today: one row for each test, and how often it has run |
    | **[Recent Tests](#recent-tests)** | The latest 30 jobs |

??? info "DB Branch and server"
    Each server stores its results in its own [DB Branch](index.md#db-branches).

    <!-- db-list -->

    <!-- server-list -->

??? question "Why is this important"
    | Reason | Example |
    |---|---|
    | **`passed` with `mock` says nothing about the board** | It only proves that the test itself works |
    | **One failed run counts** | 1 of 10 is a real problem that happens only sometimes |
    | **A high Execution Count makes a result trustworthy** | Passing once can be luck; passing 100 times is not |
