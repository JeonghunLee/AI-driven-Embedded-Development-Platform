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

| Field | Test Request | Pipeline Request | CI/CD Request | Default |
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

| Field | Hardware Request | Patch Request | Default |
|---|---|---|---|
| **What to run** | `HW_ID`: all its `DV_ID`s | `PATCH_ID` or `BUG_ID`, written by you | None for a patch |
| **Server** | Yes | Yes. It must be the one that has found the bug | `Server-JH` |
| Fixture Mode | Always `mock`: only files are read | The mode in which the bug was found | - |
| Number of runs | `1` or `10` | `As often as before`, or a number | The first one |
| Pause between runs (seconds) | Yes | Yes | `0` |
| Purpose (optional), Report Outputs | Yes | Yes | Empty |

| Form | File in `.github/ISSUE_TEMPLATE/` | Title begins with | First label |
|---|---|---|---|
| Test Request | `test_request.yml` | `[TEST-REQUEST]` | `test-request` |
| Pipeline Request | `pipeline_request.yml` | `[PIPELINE-REQUEST]` | `pipeline-request` |
| CI/CD Request | `ci_cd_request.yml` | `[CI-CD-REQUEST]` | `ci-cd-request` |
| Hardware Request | `hardware_request.yml` | `[HARDWARE-REQUEST]` | `hardware-request` |
| Patch Request | `patch_request.yml` | `[PATCH-REQUEST]` | `patch-request` |

!!! warning "Branch / Tag / Commit does not choose the source"
    It is information for the maintainer. The server builds the source that it has, see [Five Forms](../tools/repeat-tests.md#five-forms).

!!! info "The choices are written by a program"
    `scripts/list_tests.py` writes every `CT_ID`, `PIPELINE_ID`, `CI_ID`, `CD_ID`, and `HW_ID` into the forms. The CI fails if one is missing. Only bugs and patches are written by you, because each server has its own.

## Labels

<br/>

| Label | Set by | Meaning |
|---|---|---|
| **`test:repeat`** | You | Run the tests at the next start of the runner |
| **`server:Server-JH`** | GitHub, from the form | The [server](../tests/remote-server.md) that runs it. All others leave the issue alone. Without this label, the first server that sees it takes it |
| **`id:CT-UART-001`**, `id:CT-FTDI-*` | GitHub, from the form | The [CT_ID](../pytest_framework.md) or group to run |
| `pipeline:hello` | GitHub, from the form | The **PIPELINE_ID**. Only for a pipeline, which does several steps such as build, flash, and test. Without this label, only the test runs |
| `ci:CI-ESP32-001` | GitHub, from the form | The **CI_ID** to build and verify. It has to be in `pipelines` of [`[issues]`](configuration.md#settings-of-the-server) |
| `cd:CD-ESP32-001` | GitHub, from the form | The **CD_ID** to bring onto its board. It has to be in `pipelines` as well, and a real board also needs `hil = true` in `[issues]` |
| `commit:6a48ae7` | GitHub, from the form | Only with `cd:` and without `ci:`: an older build that this server has kept |
| `hw:HW-FILTER-001` | GitHub, from the form | The **HW_ID** whose checks run |
| `patch:PATCH-UART-001`, `bug:BUG-UART-001` | GitHub, from the form | What has found this bug runs again. Nothing is approved or applied. Without `repeat:`, it runs as often as before |
| `mode:mock`, `mode:hil` | GitHub, from the form | Without or with real hardware. `mode:hil` also needs `hil = true` in `[issues]` |
| `repeat:10` | GitHub, from the form | Number of runs, up to `most_repeats` in `[issues]`; without it, `repeat` |
| `interval:5` | GitHub, from the form | Pause between two runs in seconds, up to 60; without it, as fast as possible |
| `test:running` | Runner | The runs have started |
| `test:passed` | Runner | Every run passed |
| `needs-agent` | Runner | At least one run failed, or the runs were interrupted |

To repeat the tests, add `test:repeat` again. The earlier `test:passed` or `needs-agent` is then removed.

!!! success "Next"
    Ask for a test: [GitHub Issue-driven Workflow](../tools/repeat-tests.md).
