# GitHub Issue-driven Workflow

<br/>

!!! abstract "GitHub Issue-driven Workflow"
    Ask in a GitHub issue for a [test](../pytest-framework.md), a [pipeline](pipeline-runner.md), CI/CD, the checks of a design, or the test of a patch. With many runs, it finds failures that happen only sometimes.
    The [Local LLM](local-llm.md) groups the failures, and an AI agent analyzes only the issues that need it.

```mermaid
flowchart LR
    ISSUE["GitHub issue <br/> REQUEST <br/> test:start"] --> RUN["lnxdev-mcp-issues <br/> brings the request"]
    RUN -->|request| MAIN["MAIN MCP <br/> registers the issue, <br/> gives its channels, <br/> phase: busy"]
    MAIN --> PR["Pipeline Runner <br/> runs it, once <br/> or many times"]
    PR --> OK{"All passed?"}
    OK -->|yes| PASS["test:passed"]
    OK -->|no| LLM["Local LLM <br/> groups failures"]
    LLM --> AGENT["test:failed <br/> AI agent analyzes"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class ISSUE entry
    class PASS,LLM,AGENT result
    class RUN,PR mcp
    class MAIN focus
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
```

!!! info "Workflow diagram: what the picture shows"
    | Step | Who does it |
    |---|---|
    | 1. Find the issue | `lnxdev-mcp-issues` on the server asks GitHub every 10 minutes. No AI agent and no SSH is needed |
    | **2. Take the request** | The **Main MCP** registers the issue and gives the board. If another job uses the board, the issue gets a [waiting message](#the-server-is-busy) and is tried again after 10 minutes. For an instrument or a project it waits up to 10 minutes |
    | 3. Build, flash, test | The Pipeline Runner |
    | **4. Show status and result** | The **Main MCP**: `get_job_status` and `get_job_results` show this job to every agent |
    | 5. Answer | The Main MCP keeps the answer until GitHub has it: a comment and a label. Failures are summarized by the local LLM |

!!! info "GitHub issue: only makes the request"
    The **Main MCP** knows the real state. The labels in the issue only show it:

    | What happens | Main MCP | GitHub |
    |---|---|---|
    | The runs have started | The issue is in use, with its `RUN_ID`, see `get_job_status` | `test:running` |
    | **The server stops during the runs** | Still knows the issue | At the next start of `lnxdev-mcp-issues`: `test:failed`, with a comment that the runs were interrupted |
    | **No internet when the runs end** | Keeps the answer | The next start sends it. No test runs again for that |
    | An AI agent analyzes the issue | Reserved with `lock_device("issue-104")` | The tests of this issue wait |
    | Later | `get_job_results` and `report.json` name the `issue` of each job | The comment names the result |

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Issue** | A page on GitHub for one question or task, with comments |
    | **Label** | A small colored mark on an issue. Here, labels are the settings of the test and show its state |
    | **Runner** | `lnxdev-mcp-issues` on your server: it looks for the label `test:start` every 10 minutes and runs the test |
    | **Maintainer** | Somebody with triage access to the repository. Only maintainers and GitHub Actions can add labels |
    | **CT_ID** | The name of a test, such as `CT-UART-001` |
    | **PIPELINE_ID** | The name of a pipeline, such as `PL-ESP32-CI-CD-CT-MULTI-Debug-001`: several steps one after another, with its own tests |
    | **Failure rate** | How many of the runs failed. The range behind it shows how sure this number is |

??? question "Workflow importance: why it matters"
    | Reason | Example |
    |---|---|
    | **One run proves little** | A test that fails once in 100 runs passes almost always |
    | **You do not need the server** | Ask for a test in the browser, and read the answer there |
    | **Request and result stay together** | Months later, the issue still shows what was tested, and how |

## Five Forms

<br/>

!!! note "Pipeline IDs: which `CI_ID` and `CD_ID` a pipeline has"
    The table in the form lists the `CI_ID`, `CD_ID`, `CT_ID`, and `DV_ID` of each pipeline. A `-` means that its steps have no IDs: it builds and tests with commands of its own, and the answer then has no part CI / CD.

!!! info "HW Request: files, not boards"
    The [checks of a design](../hardware/overview.md) read its files in the repository, so they need no board and no entry in the settings. One run is usually enough. For a real board, use the CT Request.

    `PL-Filter-DV-MULTI-Design-001`, `PL-AM62A7_Custom-DV-MULTI-Design-001`, and `PL-ESP32_S3_Custom-DV-MULTI-Design-001` (from the circuit to the files for the factory) and `PL-FPGA-DV-RTL-Logic-001` have several steps, so they are in the PL Request.

!!! info "PT Request: the same test again"
    | Step | What the server does |
    |---|---|
    | 1. Find the bug | It reads its own record of the `BUG_ID`. Another server does not have it |
    | 2. Run | **The same pipeline** that has found the bug, if it is in `pipelines`, or only its tests. The mode is the same, and without another choice also the number of runs |
    | 3. Answer | Whether the bug is still there. Only IDs and numbers: the texts about the source stay on the server |

!!! danger "PT Request: approves and applies nothing"
    Everybody can write an issue, so this form approves nothing. The owner approves [a patch of an issue](../code-modification/patch-management.md#approve-a-patch) with the label `patch:approved`. The server then [applies and tests it by itself](../code-modification/patch-management.md#what-happens-after-your-approval). This form only tests the source that is there. An AI agent can use the `RUN_ID` of the answer to [verify the patch](../code-modification/patch-management.md#verify-a-patch).

The five forms ask for different [IDs](../id-structure.md#all-ids), and each one has only its own choices. **PL** means pipeline, **HW** hardware design, and **PT** patch, see [all letters](../specification/github-issue-forms.md#fields):

| Form | You choose | Example | The answer has |
|---|---|---|---|
| **CI/CD Request** | One **CI_ID**, one **CD_ID**, or both | Does the source still build, and does it start on the board? | **CI / CD**: the kept build, and which build is on the board |
| **CT Request** | One **CT_ID** or a group, `mock` or `hil` | Is the UART right in 100 of 100 runs? | The failure rate |
| **PL Request** | One **PIPELINE_ID**. Its steps, tests, and board are fixed | Does the firmware still build, start, and pass its tests? | **CI / CD**: each `CI_ID` and `CD_ID` with its result, build, and time. **CT**: each `CT_ID`. **Steps**: the result of all steps |
| **HW Request** | One **BOARD_ID** with one of its designs, an **HW_ID**. All `DV_ID`s of this design run | Is this version of the design right? | **Hardware Summary**: how many checks have passed. **DV**: each `DV_ID` with its pictures |
| **PT Request** | One **PATCH_ID** or **BUG_ID** | Does the patch help? Is the bug still there? | **Patch Summary**: the state, and how often the test failed before and now |

!!! info "Pipeline IDs: which `CI_ID` and `CD_ID` belong together"
    Each CD_ID uses the build of one CI_ID, see the table in [CD](../pipeline/ci-cd-ct.md#continuous-deployment-cd). Another combination is refused, and the answer names the right one.

!!! warning "CI source: builds the version on the server"
    A form cannot choose a branch: nobody can bring another source onto the server with an issue. Somebody with access to the server has to update it first.

All of them also have the server, the number of runs, and the pause. For CI, CD, and tests together, choose a pipeline. An issue with the labels of several forms is not started, and the server answers why.

| In the CI/CD Request you choose | The server |
|---|---|
| Only a **CI_ID** | Builds and verifies the source, and keeps the build |
| Only a **CD_ID** | Brings the newest kept build onto the board, or an older one with its **commit**, for example to go back |
| **Both** | Builds first, then brings this new build onto the board. After a failed build, the board stays as it is |

## What Happens

<br/>

!!! danger "Workflow labels: start programs on your server"
    Tests in `mock` mode, and every PIPELINE_ID, CI_ID, and CD_ID listed in `pipelines`, run without further approval, so list a real board only if that is acceptable.
    Never add `test:start` to an issue template: then anyone could start the tests.

!!! tip "Test request: ask for a test or pipeline"
    Each form lists its IDs. **A request of the owner of the repository starts by itself**: GitHub adds the label `test:start`. A request of anybody else waits until a maintainer has read it and adds the label. GitHub writes the ID into the title, and what to run, how often, and on which server into the labels. These labels start nothing. The server decides by the labels, [not by the text](#why-labels). After a new ID, run `python scripts/list_tests.py`, which updates the forms. They show everything in the repository, but a server runs only the pipelines, CI_IDs, and CD_IDs in `pipelines` of its `[issues]`; for another one it answers `Error: the request was not started`.

!!! info "Result analysis: who analyzes the result"
    | Step | Who | Starts by itself |
    |---|---|---|
    | Run, count, write the comment and the label | The program `lnxdev-mcp-issues`, without AI | Yes |
    | If a run has failed: group the failures into a short summary in the full report on the server | The [Local LLM](local-llm.md) | Yes, if it is [set up](local-llm.md) |
    | Find the cause, and propose a fix | An AI agent. It reads the report and the logs of the failed runs through SSH, and records a `BUG_ID` and a `PATCH_ID` with the number of the issue. Both are then in [Patch Results](../tests/patch-results.md#github-issue) | No, you ask it, for example *"Analyze the issues with test:failed"* |

!!! warning "Issue details: can be internal"
    By default, comments contain only counts. `publish_details = true` also posts error lines and the summary. It hides the home directory, account name, IP and MAC addresses, but not other internal details.

| Behavior | Detail |
|---|---|
| Result | A comment with one row for each test: what it checks, its result, and a link to its values. Below are the failure rate with its likely range (95 % confidence), the board, and the pictures. A pipeline also lists its steps |
| **State** | A label such as `test:passed`, see [State](#state), also for how to run it again |
| Open or closed | The server never closes an issue. Close it yourself when you have read the answer |
| Without `test:start` | Nothing runs. So it is with a request of somebody else, until a maintainer adds the label; the issue says so |
| Times | How long the request waited for the server, and how long the runs and the report took |
| **Links** | The CT_IDs link to the page of this job on this site, and the first line to the index of all [Execution Results](../tests/index.md). Each result page leads back to this index. It needs `[db_branch]` in `server.toml` |
| Full report | `result/<BOARD_ID>/reports`, with the failures and the summary, if `result_dir` is set; the logs of each run are in `result/<BOARD_ID>/<RUN_ID>` |
| Device or project in use | The issue gets a [waiting message](#the-server-is-busy). A board of a pipeline: the issue keeps its label and waits for the next start. An instrument, or the project that is built: the runner waits up to 10 minutes; if it is still in use, the label is `test:start` again |

!!! example "Screen: the answer in an issue"
    The beginning of the answer to a **PL Request**. Each kind of request gets the same parts in the same order.

    ![Answer in an issue: environment, latency of the request, and summary of the pipeline PL-ESP32-CT-MULTI-Check-001](../imgs/issue_test_result.png)

    | On the screen | Meaning |
    |---|---|
    | **Title** | How many runs have passed |
    | **Environment** | The server with its version, the board, and the mode: `hil` is the real board |
    | **Request Latency** | Here the request has waited 16 minutes, because other jobs used the board |
    | **PIPELINE Summary** | Result, date, and total time. **Result page** leads to the site, with all logs |
    | Below it | The CT_IDs, the steps, and the pictures |

### Every Request Gets an Answer

**No request stays without an answer**, also if it waits, is wrong, or the server is off:

| Situation | Message in the issue | From | When |
|---|---|---|---|
| Request of the owner | `Received: this request starts by itself` | GitHub | Within about a minute |
| Request of anybody else | `Received: waiting for a maintainer` | GitHub | Within about a minute |
| An answer in the form is missing or wrong | **`Error: the form is not complete`**, and the label `test:error` | GitHub | Within about a minute |
| A board or project is in use | [`Waiting: the server is busy`](#the-server-is-busy), with the reason | The server | At its next look, within 10 minutes |
| **The pipeline is not allowed on this server**, a label is wrong, or [a cable or a compiler is missing](main-mcp.md#errors-before-the-start) | **`Error: the request was not started`**, with the reason, and the label `test:error` | The server | At its next look |
| The runs were stopped in the middle | **`Error: the runs were interrupted`**, and the label `test:failed` | The server | At its next start |
| **The server is off**, has no internet, or no server has this name | `Waiting: no server has answered yet` | GitHub | After about 30 to 60 minutes |
| The runs take longer than an hour, or the server was switched off during them | `Still running, or the server has stopped` | GitHub | After about 60 to 90 minutes |
| The runs are ready | The result | The server | At once |

A server that is off cannot say so. So the workflow `issue_watch.yml` looks at the waiting requests twice an hour, and writes only once for each wait. GitHub can start it later than planned, and switches it off after 60 days without a change in the repository.

### The Server Is Busy

**An issue asks the Main MCP for its channels, like an agent.** The Main MCP knows exactly why it cannot start, so the issue gets one of two messages:

| Reason | Message | Then |
|---|---|---|
| **A channel is in use** | **`Waiting`**: which channel, which `RUN_ID` has it, the place in the [queue](queue-management.md#queue-of-the-main-mcp), and the predicted start | It starts by itself |
| **A channel or a compiler is missing** | **`Error`**: its name and the reason, with the label `test:error`, see [Errors Before the Start](main-mcp.md#errors-before-the-start) | Repair it, then add `test:start` again |

The waiting message, so that nobody takes a busy server for one that does nothing:

```text
Waiting: the server is busy with other work

Waiting for     BD-ESP32
Used by         PL-ESP32-CI-CD-CT-MULTI-Full-001, run-003 of 10
In use since    2026-01-15 10:00:00 (UTC+09:00)
Time left       about 6 min, from earlier runs
Channel in use  IF-TA-UART-ESP32-0403:6010-B, used by RUN_ID 20260115-100000-PL-ESP32-CI-CD-CT-MULTI-Full-001
Place in the queue  1
Starts          in about 6 min, latency 16 min
Waiting since   2026-01-15 10:02:10 (UTC+09:00)
Last look       2026-01-15 10:12:08 (UTC+09:00)
```

| About | Details |
|---|---|
| **When it comes** | At the first look of the server after the request, so up to 10 minutes after the label `test:start` |
| **Several requests** | The runs come one after another. The next one starts while the answer of the last one still waits for its result page |
| **One comment for one wait** | Each later look changes the same comment. When the runs begin, it says **Started after a wait of ...**. The result is a new comment |
| **In the middle of a run** | A run that has begun can wait too, for example for a project that only its script knows. The comment then says so, with the reason, and is changed every minute until the run goes on |
| **Reason** | `Waiting for` and `Used by`. If another job gets the device meanwhile, the comment names the new one |
| What it can wait for | A board, an instrument, a tool such as `ftrace`, the [source folder of a project](device-locks.md#what-is-reserved), an earlier request, or an AI agent that works on this issue |
| **Starts** | The [predicted start](queue-management.md#how-the-start-is-predicted), and the latency from the first message to the start. The server looks every 10 minutes, so it can be up to 10 minutes later |
| Time left | Only after 5 earlier runs that passed; else `not known` |
| What is not public | What an AI agent or a person in a terminal does: the comment only says `an AI agent` or `a command on the server` |
| Without internet | The request still waits and runs; only the comment is missing |

## Labels

<br/>

!!! success "Issue labels: you add none yourself"
    Fill in a form. GitHub makes the labels from your answers, and the server changes them while it works. You only read the title and the comments.

#### Why Labels

```mermaid
flowchart LR
    subgraph GH["GITHUB"]
        FORM["Form <br/> your answers"] --> ACT["GitHub Actions <br/> checks the answers"]
        ACT --> WHAT["What runs <br/> CT_ID, PIPELINE_ID, ..."]
        ACT --> HOW["How it runs <br/> mode, repeat, interval, server"]
        ACT --> START["test:start <br/> the permission"]
        STATE["test:passed, test:failed, <br/> or test:error"]
    end
    subgraph SRV["LINUX SERVER"]
        RUN["lnxdev-mcp-issues <br/> reads the labels"] --> MAIN["MAIN MCP <br/> gives the board <br/> and the channels"] --> SUB["SUB MCPs <br/> build, flash, test"]
    end
    WHAT & HOW & START --> RUN
    SUB --> STATE

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class FORM,ACT,WHAT,HOW,START entry
    class RUN,SUB mcp
    class MAIN focus
    class STATE result
    style GH fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style SRV fill:#7048e811,stroke:#7048e8,stroke-width:2px
```

!!! info "Issue text: why the server does not read it"
    Everybody can write an issue in a public repository, but only maintainers and GitHub Actions can add a label. So the server decides by the labels. It reads the text only in a request of the owner of the repository, and takes only the choices of the form from it.

!!! success "Issue labels: requests work without them"
    GitHub Actions can be switched off or fail, so an issue can stay without labels. The server then looks at it after 3 minutes, reads the form itself, makes the labels, and starts.

    | Request without labels | What happens |
    |---|---|
    | From the **owner** of the repository | Starts by itself. GitHub says who has written it, so nobody else can pretend to be the owner |
    | From anybody else | Waits. The server does not read the text, and a maintainer has to add the labels |
    | Older than 7 days, or already answered | Is not started again |

#### What Runs

!!! warning "Server settings: must allow a pipeline or ID"
    A pipeline, a `CI_ID`, and a `CD_ID` must be in `pipelines` of [`[issues]`](../specification/configuration.md#issues). Otherwise the issue gets `test:error` with the reason.

The name of the label is the [term](../id-structure.md) that is used everywhere else.

| Label | Example | Form | Runs |
|---|---|---|---|
| **`CT_ID:`** | `CT_ID:CT-UART-001`, `CT_ID:CT-FTDI-*`, `CT_ID:CT-*` | CT Request | One test, one group, or all tests |
| **`PIPELINE_ID:`** | `PIPELINE_ID:PL-Sim_1-CI-CD-CT-MULTI-Hello-001` | PL Request | A pipeline, such as build, flash, and test |
| **`CI_ID:`** | `CI_ID:CI-ESP32-002` | CI/CD Request | Builds and verifies |
| **`CD_ID:`** | `CD_ID:CD-ESP32-002` | CI/CD Request | Brings a build onto its board. Real boards also need `hil = true` in `[issues]` |
| `commit:` | `commit:6a48ae7` | CI/CD Request | Only with `CD_ID:` and without `CI_ID:`: an older build that the server has kept |
| **`HW_ID:`** | `HW_ID:HW-PCB-FILTER-001` | HW Request | All checks of this design |
| **`BOARD_ID:`** | `BOARD_ID:BD-ESP32`, `BOARD_ID:NoBoard` | CT Request, PL Request, HW Request | The board of the test. Without it, a test runs on `NoBoard`, and a pipeline on its own board. In an HW Request it runs nothing |
| **`PATCH_ID:`**, **`BUG_ID:`** | `PATCH_ID:PT-UART-001` | PT Request | What has found this bug, once more. Nothing is approved or applied |

#### How It Runs

Each of them has a default:

| Label | Example | Without it |
|---|---|---|
| <span class="nowrap">`mode:`</span> | `mode:mock` without hardware, `mode:hil` with real hardware. `mode:hil` needs `hil = true` in `[issues]` | `mock` |
| <span class="nowrap">`repeat:`</span> | `repeat:10`: number of runs, up to `most_repeats` in `[issues]` | `repeat` in `[issues]`; for a bug or a patch, as often as before |
| <span class="nowrap">`interval:`</span> | `interval:5`: seconds between two runs, up to 60 | `sec_run_interval` of the pipeline, else no pause |
| <span class="nowrap">`server:`</span> | `server:Server-JH`: only [this server](../tests/all-servers.md) takes the issue | The first server that sees it takes it, see [Choose the Server](#choose-the-server) |

### State

An issue has one of these labels at a time.

```mermaid
flowchart LR
    S["test:start"] --> R["test:running"]
    R --> P["test:passed"]
    R --> F["test:failed"]
    S --> E["test:error"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef good fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef bad fill:#e0313133,stroke:#e03131,stroke-width:2px
    class S entry
    class R focus
    class P good
    class F,E bad
```

| Label | Set by | Meaning |
|---|---|---|
| <span class="nowrap">**`test:start`**</span> | GitHub for the owner of the repository; a maintainer for everybody else | Permission to run at the next look of the server |
| <span class="nowrap">`test:running`</span> | Runner | The runs have started |
| <span class="nowrap">`test:passed`</span> | Runner | Every run passed |
| <span class="nowrap">**`test:failed`**</span> | Runner | At least one run failed, or the runs were interrupted. An AI agent can analyze it |
| <span class="nowrap">**`patch:proposed`**</span> | Runner | A patch for the bug of this issue waits for your approval. The comment has its links |
| <span class="nowrap">**`patch:approved`**</span>, <span class="nowrap">**`patch:rejected`**</span> | **Only you**, the owner | Your answer. See [Approve a Patch](../code-modification/patch-management.md#approve-a-patch) |
| <span class="nowrap">**`patch:verified`**</span> | Runner | The server has applied the patch on a branch of its own, and its test has passed there. `test:failed` becomes `test:passed` |
| <span class="nowrap">**`patch:merge`**</span> | **Only you**, the owner | After the server asks in a comment, choose to merge a verified patch. Works only for patches verified since version 0.36.0 |
| <span class="nowrap">`patch:merged`</span> | Runner | The patch is in the branch with the bug: the server has merged it after its test, or you with Git |
| <span class="nowrap">`patch:PT-UART-001`</span> | Runner | The name of the patch, for the list of the issues. It starts nothing; `PATCH_ID:` asks for a test |
| <span class="nowrap">**`test:error`**</span> | Runner; GitHub, if the form is wrong | **Not started.** The comment has the reason |

To run a request again, add `test:start`. The earlier result label is then removed, and the comments stay.

!!! danger "test:start starts programs on your server"
    Read a request of somebody else before you add it. Never add it to an issue template: then anyone could start the tests.

#### Which Labels to Create

??? note "Label names: earlier names were renamed"
    The labels were renamed. Old issues show the new names, because GitHub renames a label everywhere.

    | Before | Now |
    |---|---|
    | `id:` | `CT_ID:` |
    | `pipeline:` | `PIPELINE_ID:` |
    | `ci:`, `cd:` | `CI_ID:`, `CD_ID:` |
    | `hw:`, `board:` | `HW_ID:`, `BOARD_ID:` |
    | `bug:`, `patch:` | `BUG_ID:`, `PATCH_ID:` |
    | `test:repeat` | `test:start` |
    | `needs-agent` | `test:failed` |

Only the sixteen fixed ones:

| Labels | Who creates them |
|---|---|
| `test:start`, `test:running`, `test:passed`, `test:failed`, `test:error`, `patch:proposed`, `patch:approved`, `patch:rejected`, `patch:verified`, `patch:merge`, `patch:merged` | You, once: **your repository → Issues → Labels → New label** |
| `ct-request`, `pl-request`, `ci-cd-request`, `hw-request`, `pt-request` | You, once |
| All others, such as `CT_ID:CT-UART-001` | GitHub Actions, from the forms; the server, if GitHub Actions has not done it, and for `patch:PT-UART-001` |

## Choose the Server

<br/>

With several development servers, each one has its own boards and instruments. Choose the **Server** in the form, and GitHub adds the label `server:<name>`.

```mermaid
flowchart LR
    ISSUE["GitHub issue <br/> server:Server-JH"] --> A["Server-JH <br/> its own name"]
    ISSUE -.-> B["Next server <br/> another name"]
    A --> RUN["Runs the test <br/> and answers"]
    B -.-> SKIP["Leaves it alone"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class ISSUE entry
    class RUN,SKIP result
    class A,B focus
```

??? question "Server choice: why it matters"
    | Reason | Example |
    |---|---|
    | **Only one server has the board** | `mode:hil` for an ESP32 fails on a server without it |
    | **You can compare servers** | Make two issues with the same test and different servers |
    | You need no login on any of them | One page on GitHub reaches all servers |

| Label of the issue | Which server runs it |
|---|---|
| **`server:Server-JH`** | Only Server-JH. If it is off, the issue waits for it |
| None (**Any server** in the form) | The first one that looks. Use it only for `mock`, because not every server has the board |

### Add a Server

!!! warning "Server name: must appear in every form"
    It takes only issues without a `server:` label. If the name is missing in only one of the forms, a test of the repository fails, so all lists stay the same.

Each server looks for its own issues. A new one, here `Server-Lab`, needs a name in two places: on the server, and in the forms.

1. Install the software and connect it with GitHub: [GitHub and Docker Setup](../github-docker-setup.md#github-issues).
2. **On the new server**, write its name into `~/workspace/mcp/configs/server.toml`. If the repository is public, do not use the real host name.

    ```toml
    [db_branch]
    repository = "owner/name"
    server = "Server-Lab"
    ```

3. **On the new server**, show it on this site. It takes the next free DB Branch by itself, such as `db_result_01`.

    ```bash
    lnxdev-cli config --server --publish
    ```

4. **In the repository**, add the name to the list **Server** in **all five** forms, `*_request.yml` except `feature_request.yml`, in `.github/ISSUE_TEMPLATE/`, and merge this into `main`.

    ```yaml
    options:
      - Any server
      - Server-JH
      - Server-Lab
    ```

5. Try it: make an issue with **Server-Lab** and `CT-UART-001` in `mock` mode, and add the label `test:start` if you are not the owner of the repository.

## Find a Request

<br/>

The title of a request is short: only its ID, such as `[CT-REQUEST] CT-UART-001` or `[PL-REQUEST] PL-Sim_1-CI-CD-CT-MULTI-Hello-001`. The labels have the ID, the mode, the number of runs, and the result. So the search of GitHub finds each request:

??? example "Request search: available searches"
    | Find | Search |
    |---|---|
    | **All CT requests** | [`is:issue label:ct-request`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3Act-request) |
    | **All PL requests** | [`is:issue label:pl-request`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3Apl-request) |
    | All CI/CD requests | [`is:issue label:ci-cd-request`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3Aci-cd-request) |
    | All HW requests | [`is:issue label:hw-request`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3Ahw-request) |
    | All PT requests | [`is:issue label:pt-request`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3Apt-request) |
    | One CT_ID | [`is:issue in:title "CT-UART-001"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+in%3Atitle+%22CT-UART-001%22) |
    | One pipeline | [`is:issue label:"PIPELINE_ID:PL-Sim_1-CI-CD-CT-MULTI-Hello-001"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3A%22PIPELINE_ID%3APL-Sim_1-CI-CD-CT-MULTI-Hello-001%22) |
    | One CI_ID or CD_ID | [`is:issue in:title "CI-ESP32-001"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+in%3Atitle+%22CI-ESP32-001%22) |
    | One group of tests | [`is:issue in:title "CT-FTDI"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+in%3Atitle+%22CT-FTDI%22) |
    | One server | [`is:issue label:"server:Server-JH"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3A%22server%3AServer-JH%22) |
    | Real boards only | [`is:issue label:ct-request label:"mode:hil"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3Act-request+label%3A%22mode%3Ahil%22) |
    | **Error, not started** | [`is:issue label:"test:error"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3A%22test%3Aerror%22) |
    | **Failed, needs an analysis** | [`is:issue label:"test:failed"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3A%22test%3Afailed%22) |
    | One CT_ID that failed | [`is:issue in:title "CT-UART-001" label:"test:failed"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+in%3Atitle+%22CT-UART-001%22+label%3A%22test%3Afailed%22) |
    | Passed | [`is:issue label:"test:passed"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3A%22test%3Apassed%22) |
    | Running now | [`is:issue label:"test:running"`](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues?q=is%3Aissue+label%3A%22test%3Arunning%22) |

## Setup

<br/>

Do it once, step by step, in [GitHub and Docker Setup](../github-docker-setup.md).

!!! info "Blog, in Korean: Repeat with cron, and GitHub Actions"
    | Post | Topic |
    |---|---|
    | [cron 과 anacron](https://ahyuo79.blogspot.com/2018/11/cron-anacron.html) | `cron` and `anacron` |
    | [Github Action 기본사용법](https://ahyuo79.blogspot.com/2023/11/github-action.html) | GitHub Actions: basics |

    All posts: [Linux-cron](https://ahyuo79.blogspot.com/search/label/Linux-cron) · [DevOps-CI/CD](https://ahyuo79.blogspot.com/search/label/DevOps-CI%2FCD)

!!! success "Next"
    Look into a failure with [Serial, GDB, and Crash Analysis](../development/serial-gdb-crash.md).
