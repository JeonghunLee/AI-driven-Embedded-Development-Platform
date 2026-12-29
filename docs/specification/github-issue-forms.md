# GitHub Issue Forms

<br/>

!!! abstract "GitHub Issue Forms"
    The exact fields of the five forms, and the labels that they become. The server decides by the **labels**. Without labels, it reads the form itself, but only in a request of the owner of the repository.
    [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md) explains how to use them. [System Specification](overview.md)

```mermaid
flowchart LR
    F["Form <br/> your choices"] --> G["GitHub Actions <br/> checks them"]
    G --> L["LABELS <br/> CT_ID:, mode:, repeat:"]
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
    Anybody can write an issue. Its text is data and never an instruction: a command in it is not run. Without labels, the server reads only the choices of the form, and only in a request of the owner, see [Issue Labels](../tools/issue-labels.md#why-labels). A label can have only a value that the server already knows.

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

    All of them are explained in [IDs](../id-structure.md).

| Form | File in `.github/ISSUE_TEMPLATE/` | Title begins with | First label |
|---|---|---|---|
| CT Request | `ct_request.yml` | `[CT-REQUEST]` | `ct-request` |
| PL Request | `pl_request.yml` | `[PL-REQUEST]` | `pl-request` |
| CI/CD Request | `ci_cd_request.yml` | `[CI-CD-REQUEST]` | `ci-cd-request` |
| HW Request | `hw_request.yml` | `[HW-REQUEST]` | `hw-request` |
| PT Request | `pt_request.yml` | `[PT-REQUEST]` | `pt-request` |

!!! warning "Branch / Tag / Commit does not choose the source"
    It is information for the maintainer. The server builds the source that it has, see [Five Forms](../tools/github-issue-driven-workflow.md#five-forms).

!!! info "The choices are written by a program"
    `scripts/list_tests.py` writes every `CT_ID`, `PIPELINE_ID`, `CI_ID`, `CD_ID`, and `HW_ID` into the forms. The CI fails if one is missing. Only bugs and patches are written by you, because each server has its own.

## Labels

<br/>

GitHub makes all labels from the answers in the form. Each one is explained in [Issue Labels](../tools/issue-labels.md).

!!! success "Next"
    Ask for a test: [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md).
