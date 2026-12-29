# Issue Labels

All labels of the [GitHub Issue-driven Workflow](github-issue-driven-workflow.md) in one place.

!!! success "You add no label yourself"
    Fill in a [form](github-issue-driven-workflow.md#five-forms). GitHub makes the labels from your answers, and the server changes them while it works. You only read the title and the comments.

!!! info "Terms"
    | Term | Meaning |
    |---|---|
    | **Label** | A small colored mark on an issue, for example `CT_ID:CT-UART-001` |
    | **Form** | The questions that GitHub shows for a new issue |
    | **Maintainer** | Somebody with triage access to the repository. Only maintainers and GitHub Actions can add labels |
    | **Runner** | `lnxdev-mcp-issues` on the server. It looks for `test:start` every 10 minutes |

## Why Labels

<br/>

```mermaid
flowchart LR
    FORM["Form <br/> your answers"] --> ACT["GitHub Actions <br/> checks the answers"]
    ACT --> WHAT["What runs <br/> CT_ID, PIPELINE_ID, ..."]
    ACT --> HOW["How it runs <br/> mode, repeat, interval, server"]
    ACT --> START["test:start <br/> the permission"]
    WHAT --> RUN["Runner on the server <br/> reads the labels"]
    HOW --> RUN
    START --> RUN
    RUN --> STATE["test:passed, test:failed, <br/> or test:error"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class FORM,ACT entry
    class WHAT,HOW,START focus
    class RUN,STATE result
```

!!! info "Why the server does not read the text"
    Everybody can write an issue in a public repository, but only maintainers and GitHub Actions can add a label. So the server decides by the labels. It reads the text only in a request of the owner of the repository, and takes only the choices of the form from it.

!!! success "It also works without labels"
    GitHub Actions can be switched off or fail, so an issue can stay without labels. The server then looks at it after 3 minutes, reads the form itself, makes the labels, and starts.

    | Request without labels | What happens |
    |---|---|
    | From the **owner** of the repository | Starts by itself. GitHub says who has written it, so nobody else can pretend to be the owner |
    | From anybody else | Waits. The server does not read the text, and a maintainer has to add the labels |
    | Older than 7 days, or already answered | Is not started again |

## What Runs

<br/>

The name of the label is the [term](../id-structure.md) that is used everywhere else.

| Label | Example | Form | Runs |
|---|---|---|---|
| **`CT_ID:`** | `CT_ID:CT-UART-001`, `CT_ID:CT-FTDI-*`, `CT_ID:CT-*` | CT Request | One test, one group, or all tests |
| **`PIPELINE_ID:`** | `PIPELINE_ID:PL-hello` | PL Request | A pipeline, such as build, flash, and test |
| **`CI_ID:`** | `CI_ID:CI-ESP32-002` | CI/CD Request | Builds and verifies |
| **`CD_ID:`** | `CD_ID:CD-ESP32-002` | CI/CD Request | Brings a build onto its board. Real boards also need `hil = true` in `[issues]` |
| `commit:` | `commit:6a48ae7` | CI/CD Request | Only with `CD_ID:` and without `CI_ID:`: an older build that the server has kept |
| **`HW_ID:`** | `HW_ID:HW-PCB-FILTER-001` | HW Request | All checks of this design |
| `BOARD_ID:` | `BOARD_ID:BD-Filter` | HW Request | Nothing. It is there to find all requests for one board |
| **`PATCH_ID:`**, **`BUG_ID:`** | `PATCH_ID:PT-UART-001` | PT Request | What has found this bug, once more. Nothing is approved or applied |

!!! warning "The server also has to allow it"
    A pipeline, a `CI_ID`, and a `CD_ID` must be in `pipelines` of [`[issues]`](../specification/configuration.md#settings-of-the-server). Otherwise the issue gets `test:error` with the reason.

## How It Runs

<br/>

| Label | Example | Without it |
|---|---|---|
| <span class="nowrap">`mode:`</span> | `mode:mock` without hardware, `mode:hil` with real hardware. `mode:hil` needs `hil = true` in `[issues]` | `mock` |
| <span class="nowrap">`repeat:`</span> | `repeat:10`: number of runs, up to `most_repeats` in `[issues]` | `repeat` in `[issues]`; for a bug or a patch, as often as before |
| <span class="nowrap">`interval:`</span> | `interval:5`: seconds between two runs, up to 60 | `sec_run_interval` of the pipeline, else no pause |
| <span class="nowrap">`server:`</span> | `server:Server-JH`: only [this server](../tests/all-servers.md) takes the issue | The first server that sees it takes it, see [Choose the Server](github-issue-driven-workflow.md#choose-the-server) |

## State

<br/>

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
| <span class="nowrap">**`test:error`**</span> | Runner; GitHub, if the form is wrong | **Not started.** The comment has the reason |

To run a request again, add `test:start`. The earlier result label is then removed, and the comments stay.

!!! danger "test:start starts programs on your server"
    Read a request of somebody else before you add it. Never add it to an issue template: then anyone could start the tests.

## Kind of Request

<br/>

`ct-request`, `pl-request`, `ci-cd-request`, `hw-request`, and `pt-request` say which form was used. They start nothing, and are there for the [search](github-issue-driven-workflow.md#find-a-request).

## Which Labels to Create

<br/>

| Labels | Who creates them |
|---|---|
| `test:start`, `test:running`, `test:passed`, `test:failed`, `test:error` | You, once: **your repository → Issues → Labels → New label** |
| `ct-request`, `pl-request`, `ci-cd-request`, `hw-request`, `pt-request` | You, once |
| All others, such as `CT_ID:CT-UART-001` | GitHub Actions, from the forms; the server, if GitHub Actions has not done it |

## Earlier Names

<br/>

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

!!! success "Next"
    Ask for a test: [GitHub Issue-driven Workflow](github-issue-driven-workflow.md).
