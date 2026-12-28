# GitHub Issue Forms

<br/>

!!! abstract "GitHub Issue Forms"
    The exact fields of the five forms, and the labels that they become. The server reads **only the labels**, never the text of the issue.
    [GitHub Issue-driven Workflow](../tools/repeat-tests.md) explains how to use them.

```mermaid
flowchart LR
    F["Form <br/> your choices"] --> G["GitHub Actions <br/> checks them"]
    G --> L["LABELS <br/> id:, mode:, repeat:"]
    L --> S["lnxdev-mcp-issues <br/> on the server"]
    T["Text of <br/> the issue"] -.->|"only for people"| P["Maintainer, <br/> AI agent"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class F,T entry
    class L focus
    class G,S,P result
```

!!! danger "Why the text is not read"
    Anybody can write an issue. Its text is data and never an instruction: a command in it is not run. A label can have only a value that the server already knows.

## Fields

<br/>

| Field | CT Request | PL Request | CI/CD Request | Default |
|---|---|---|---|---|
| **What to run** | `CT_ID` | `PIPELINE_ID` | `CI_ID`, `CD_ID`, or both | A pipeline has to be chosen |
| **Server** | Yes | Yes | Yes | `Server-JH` |
| Fixture Mode | `mock` or `hil` | Fixed by the pipeline | - | `mock` |
| Commit | - | - | Only for a `CD_ID` alone: an older build | The newest build |
| Number of runs | Yes | Yes | Yes | `10` |
| Pause between runs (seconds) | Yes | Yes | Yes | `0` |
| Branch / Tag / Commit | Yes | Yes | - | `main` |
| Purpose (optional) | Yes | Yes | Yes | Empty |
| Report Outputs | Yes | Yes | Yes | None |

The two other forms have fewer fields:

| Field | HW Request | PT Request | Default |
|---|---|---|---|
| **What to run** | BOARD_ID and HW_ID: all `DV_ID`s of this design | PATCH_ID or BUG_ID: you write it | None for a patch |
| **Server** | Yes | Yes. It must be the one that has found the bug | `Server-JH` |
| Fixture Mode | Always `mock`: only files are read | The mode in which the bug was found | - |
| Number of runs | `1` or `10` | `As often as before`, or a number | The first one |
| Pause between runs (seconds) | Yes | Yes | `0` |
| Purpose (optional), Report Outputs | Yes | Yes | Empty |

!!! info "What the two letters mean"
    | Letters | Meaning | ID |
    |---|---|---|
    | **CI** | Continuous Integration: build and verify | `CI_ID` |
    | **CD** | Continuous Deployment: bring a kept build onto a board | `CD_ID` |
    | **CT** | Continuous Testing: a test of a whole board | `CT_ID` |
    | **PL** | Pipeline: several steps one after another | `PIPELINE_ID` |
    | **HW** | Hardware design: one version of a PCB or of FPGA logic | `HW_ID` |
    | **BD** | Board: the whole board, with all its designs | `BOARD_ID` |
    | **DV** | Design Verification: a check of a design | `DV_ID` |
    | **PT**, **BG** | Patch, and the bug that it repairs | `PATCH_ID`, `BUG_ID` |

    All of them are explained in [IDs](../ids.md).

| Form | File in `.github/ISSUE_TEMPLATE/` | Title begins with | First label |
|---|---|---|---|
| CT Request | `ct_request.yml` | `[CT-REQUEST]` | `ct-request` |
| PL Request | `pl_request.yml` | `[PL-REQUEST]` | `pl-request` |
| CI/CD Request | `ci_cd_request.yml` | `[CI-CD-REQUEST]` | `ci-cd-request` |
| HW Request | `hw_request.yml` | `[HW-REQUEST]` | `hw-request` |
| PT Request | `pt_request.yml` | `[PT-REQUEST]` | `pt-request` |

!!! warning "Branch / Tag / Commit does not choose the source"
    It is information for the maintainer. The server builds the source that it has, see [Five Forms](../tools/repeat-tests.md#five-forms).

!!! info "The choices are written by a program"
    `scripts/list_tests.py` writes every `CT_ID`, `PIPELINE_ID`, `CI_ID`, `CD_ID`, and `HW_ID` into the forms. The CI fails if one is missing. Only bugs and patches are written by you, because each server has its own.

## Labels

<br/>

| Label | Set by | Meaning |
|---|---|---|
| **`test:start`** | GitHub, for a request of the owner; otherwise a maintainer | Run the tests at the next start of the runner |
| **`server:Server-JH`** | GitHub, from the form | The [server](../tests/remote-server.md) that runs it. All others leave the issue alone. Without this label, the first server that sees it takes it |
| **`CT_ID:CT-UART-001`**, `CT_ID:CT-FTDI-*` | GitHub, from the form | The [CT_ID](../pytest_framework.md) or group to run |
| `PIPELINE_ID:PL-hello` | GitHub, from the form | The **PIPELINE_ID**. Only for a pipeline, which does several steps such as build, flash, and test. Without this label, only the test runs |
| `CI_ID:CI-ESP32-001` | GitHub, from the form | The **CI_ID** to build and verify. It has to be in `pipelines` of [`[issues]`](configuration.md#settings-of-the-server) |
| `CD_ID:CD-ESP32-001` | GitHub, from the form | The **CD_ID** to bring onto its board. It has to be in `pipelines` as well, and a real board also needs `hil = true` in `[issues]` |
| `commit:6a48ae7` | GitHub, from the form | Only with `CD_ID:` and without `CI_ID:`: an older build that this server has kept |
| `BOARD_ID:BD-Filter` | GitHub, from the form | The **BOARD_ID** of the design, to find all requests for one board |
| `HW_ID:HW-PCB-FILTER-001` | GitHub, from the form | The **HW_ID** whose checks run |
| `PATCH_ID:PT-UART-001`, `BUG_ID:BG-UART-001` | GitHub, from the form | What has found this bug runs again. Nothing is approved or applied. Without `repeat:`, it runs as often as before |
| `mode:mock`, `mode:hil` | GitHub, from the form | Without or with real hardware. `mode:hil` also needs `hil = true` in `[issues]` |
| `repeat:10` | GitHub, from the form | Number of runs, up to `most_repeats` in `[issues]`; without it, `repeat` |
| `interval:5` | GitHub, from the form | Pause between two runs in seconds, up to 60; without it, `sec_run_interval` of the pipeline, else as fast as possible |
| `test:running` | Runner | The runs have started |
| `test:passed` | Runner | Every run passed |
| `test:failed` | Runner | At least one run failed, or the runs were interrupted |
| **`test:error`** | Runner; GitHub, if the form is wrong | **Not started.** The comment has the reason, for example a pipeline that this server does not allow |

To repeat the tests, add `test:start` again. The earlier `test:passed`, `test:failed`, or `test:error` is then removed.

!!! success "Next"
    Ask for a test: [GitHub Issue-driven Workflow](../tools/repeat-tests.md).
