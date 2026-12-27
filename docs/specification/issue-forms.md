# GitHub Issue Forms

<br/>

!!! abstract "GitHub Issue Forms"
    The exact fields of the three forms, and the labels that they become. The server reads **only the labels**, never the text of the issue.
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
| **What to run** | `TEST_ID` | `PIPELINE_ID` | `CI_ID`, `CD_ID`, or both | A pipeline has to be chosen |
| **Server** | Yes | Yes | Yes | `Server-JH` |
| Fixture Mode | `mock` or `hil` | Fixed by the pipeline | - | `mock` |
| Commit | - | - | Only for a `CD_ID` alone: an older build | The newest build |
| Number of runs | Yes | Yes | Yes | `10` |
| Pause between runs (seconds) | Yes | Yes | Yes | `0` |
| Branch / Tag / Commit | Yes | Yes | - | Has to be filled in |
| Purpose (optional) | Yes | Yes | Yes | Empty |
| Report Outputs | Yes | Yes | Yes | None |

| Form | File in `.github/ISSUE_TEMPLATE/` | Title begins with | First label |
|---|---|---|---|
| Test Request | `test_request.yml` | `[TEST-REQUEST]` | `test-request` |
| Pipeline Request | `pipeline_request.yml` | `[PIPELINE-REQUEST]` | `pipeline-request` |
| CI/CD Request | `ci_cd_request.yml` | `[CI-CD-REQUEST]` | `ci-cd-request` |

!!! warning "Branch / Tag / Commit does not choose the source"
    It is information for the maintainer. The server builds the source that it has, see [Three Forms](../tools/repeat-tests.md#three-forms).

!!! info "The choices are written by a program"
    `scripts/list_tests.py` writes every `TEST_ID`, `PIPELINE_ID`, `CI_ID`, and `CD_ID` into the forms. The CI fails if one is missing.

## Labels

<br/>

| Label | Set by | Meaning |
|---|---|---|
| **`test:repeat`** | You | Run the tests at the next start of the runner |
| **`server:Server-JH`** | GitHub, from the form | The [server](../tests/remote-server.md) that runs it. All others leave the issue alone. Without this label, the first server that sees it takes it |
| **`id:CT-UART-001`**, `id:CT-FTDI-*` | GitHub, from the form | The [TEST_ID](../pytest_framework.md) or group to run |
| `pipeline:hello` | GitHub, from the form | The **PIPELINE_ID**. Only for a pipeline, which does several steps such as build, flash, and test. Without this label, only the test runs |
| `ci:CI-ESP32-001` | GitHub, from the form | The **CI_ID** to build and verify. It has to be in `pipelines` of [`[issues]`](configuration.md#settings-of-the-server) |
| `cd:CD-ESP32-001` | GitHub, from the form | The **CD_ID** to bring onto its board. It has to be in `pipelines` as well, and a real board also needs `hil = true` in `[issues]` |
| `commit:6a48ae7` | GitHub, from the form | Only with `cd:` and without `ci:`: an older build that this server has kept |
| `mode:mock`, `mode:hil` | GitHub, from the form | Without or with real hardware. `mode:hil` also needs `hil = true` in `[issues]` |
| `repeat:10` | GitHub, from the form | Number of runs, up to `most_repeats` in `[issues]`; without it, `repeat` |
| `interval:5` | GitHub, from the form | Pause between two runs in seconds, up to 60; without it, as fast as possible |
| `local-llm` | You | Let the local LLM group the failures |
| `test:running` | Runner | The runs have started |
| `test:passed` | Runner | Every run passed |
| `needs-agent` | Runner | At least one run failed, or the runs were interrupted |

To repeat the tests, add `test:repeat` again.

!!! success "Next"
    Ask for a test: [GitHub Issue-driven Workflow](../tools/repeat-tests.md).
