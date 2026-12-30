# CT Results

<br/>

!!! abstract "CT Results"
    Continuous Testing (**CT**) with Pytest: tests of a **board** (`BOARD_ID`) and its instruments, one test or a group, once or repeatedly. The checks of a design (`DV_ID`) are not here, but in the [Hardware Results](hardware-results.md).
    Go Back to the [Execution Results](index.md) · [CI/CD Results](ci-cd-results.md) · [Pipeline Results](pipeline-results.md)

??? question "DV_ID: why it is not here"
    | | `CT_ID` | `DV_ID` |
    |---|---|---|
    | **Tests** | A **board** with its firmware | A **design**: its circuit diagram, layout, or FPGA logic |
    | **Needs** | The real board or instrument (`hil`), or an imitated one (`mock`) | Only the files of the design, also before the board is built |
    | **Finds** | A mistake in the firmware or on the board | A mistake in the hardware, before you pay for it |
    | **Results** | This page | [Hardware Results](hardware-results.md), by `HW_ID` |

!!! danger "`NOT RUN`, and `allow_outputs = off`: change it before you measure"
    **Every CT has this check, to protect the board and the instrument.** A test that sends a signal or a voltage, such as `CT-DIGILENT-005` with the wave generator, names its outputs. While they are `off`, it is left out, or stops with this reason before it drives anything. Tests that only measure always run.

    To run it: check the wires, then use the VS Code Task **`Equipment: Allow Outputs`**, or `lnxdev-cli outputs`. Run the test, and switch it off again. See [Allow the Outputs](../test-framework/test-equipment.md#allow-the-outputs).

??? question "GitHub Issue and Local: is a job listed twice?"
    | Table | Which jobs | Listed twice |
    |---|---|---|
    | **[GitHub Issue](#github-issue)** | A request on GitHub has started it | No, never in Local |
    | **[Local](#local-ct-result)** | It was started on the server itself | No, never in GitHub Issue |

    Both have the same two tables, and count only their own jobs. **Statistics** tells how often each test has run. **Recent** has one row for each job. So a job is a row in Recent, and is counted in Statistics.

    A test that ran inside a pipeline is also in the [Pipeline Results](pipeline-results.md), as a part of this pipeline.

## GitHub Issue

<br/>

??? info "Jobs: what is in this table"
    The same tests, but asked for with a [GitHub Issue](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues), from anywhere and without a login on the server. The server runs it and answers in the issue. See [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md).

    Select the **number** to open the issue with the request and the answer, the **CT_ID** to see the result, or the **PIPELINE_ID** to see the whole pipeline.

### GitHub Test Statistics

!!! note "Statistics, so without the PIPELINE_ID"
    One row counts all runs together, those of different pipelines and those started alone. The `PIPELINE_ID` of each run is in the table **Recent**.

<!-- issue-continuous-table -->

### GitHub Recent Tests

<!-- issue-table -->

## Local CT Result

<br/>

??? info "Jobs: what is in this table"
    Started on the server itself, and published with the option [`--publish`](../specification/cli-commands.md#lnxdev-cli-run). Usually this is not needed: the jobs of a [GitHub Issue](#github-issue), with the form [CT Request](../tools/github-issue-driven-workflow.md#five-forms), are published by themselves.

    **Statistics** tells how often each test has run, and **Recent** has one row for each job. Jobs of GitHub issues are not here, they have their own tables above.

### Test Statistics

!!! note "Statistics, so without the PIPELINE_ID"
    One row counts all runs together, those of different pipelines and those started alone. The `PIPELINE_ID` of each run is in the table **Recent**.

<!-- continuous-table -->

??? info "Table: what the columns mean"
    The statistics of the local jobs: one row for each test on each board, mode, and server, also when a pipeline has run it. Look at **Result**. The ID leads to the newest result, and the other tables have the logs.

### Recent Tests

<!-- recent-table -->

??? info "Table: what the columns mean"
    The latest 30 jobs, the newest first.

## Explanations

<br/>

??? info "Terms: the words on this page"
    | Term | Meaning |
    |---|---|
    | **Date, Total Time** | The first column: the newest is at the top. When the job started, with a link to its results, and how long all of its runs took. *about*: an older result, for which only the times of the steps are known. If a GitHub issue has asked for the job, its number is below |
    | **CT_ID** | The name of a test, such as `CT-JTAG-001`. With `*`, it is a group of tests |
    | **PIPELINE_ID** | The [pipeline](pipeline-results.md) that ran the test as one of its steps. `-` means that the test ran alone |
    | **BOARD_ID** | The board that was tested. |
    | **Mode** | `hil` (hardware in the loop) uses the real board or instrument, `mock` only imitates it |
    | **Result** | `passed` or `failed`, and how many of all runs have passed, such as `4 / 5`. One run that has failed is enough for `failed` |
    | **Result (Test Count)** | In the statistics: the result of the newest job, and below it how many of all runs have passed. `failed, 4 / 5 passed`: it has failed now, and passed 4 times of 5 |
    | **DB Branch** | Where the result is stored. Each server has its own branch: [All Servers](all-servers.md) shows which one |
    | **Log, JSON** | What this test has written, and its result for programs, both of the newest job. `9 Logs` leads to the table with the log of each test |

??? info "Sections: what each one shows"
    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Started by a request on GitHub |
    | **[Local CT Result](#local-ct-result)** | Started by a person or an AI agent, directly on the server |
    | **[GitHub Test Statistics](#github-test-statistics)**, **[Test Statistics](#test-statistics)** | How often each test has run, and its latest result. One for GitHub issues, one for local jobs |
    | **[Recent Tests](#recent-tests)** | The latest 30 jobs |

??? info "DB Branch: where the results of a server are"
    Each server stores its results in its own [DB Branch](index.md#server-and-db-branch).

    <!-- db-list -->

    <!-- server-list -->

??? question "Importance: why you need this"
    | Reason | Example |
    |---|---|
    | **`passed` with `mock` says nothing about the board** | It only proves that the test itself works |
    | **One failed run counts** | 1 of 10 is a real problem that happens only sometimes |
    | **A high count in Result makes it trustworthy** | Passing once can be luck; passing 100 times is not |
