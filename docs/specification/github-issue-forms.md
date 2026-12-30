# GitHub Issue Forms

<br/>

!!! abstract "GitHub Issue Forms"
    The exact fields of the five forms, and the labels that they become.
    [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md) explains how to use them. [System Specification](overview.md)

```mermaid
flowchart LR
    subgraph GH["GITHUB: only the request and the answer"]
        F["1. Form <br/> your choices"] --> A["2. GitHub Actions <br/> checks them, <br/> adds the labels"]
        A --> L["LABELS <br/> CT_ID:, mode:, <br/> repeat:, test:start"]
        R["6. Answer <br/> comment, test:passed <br/> or test:failed"]
    end
    subgraph SRV["LINUX SERVER: the MCP does the work"]
        I["3. lnxdev-mcp-issues <br/> brings the request"] --> M["4. MAIN MCP <br/> registers it, waits for <br/> the board, gives channels"]
        M --> S["5. SUB MCPs <br/> build, flash, test, <br/> measure"]
    end
    L -->|"asked every 10 minutes"| I
    S -->|"result"| R

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class F,A,L entry
    class I,S mcp
    class M focus
    class R result
    style GH fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style SRV fill:#7048e811,stroke:#7048e8,stroke-width:2px
```

!!! info "How to read the picture"
    | Step | Where | What it does |
    |---|---|---|
    | **1. Form** | GitHub | You choose what runs, and how often |
    | 2. GitHub Actions | GitHub | **Builds and tests nothing.** It only checks the choices, and writes them as labels |
    | 3. `lnxdev-mcp-issues` | Server | Asks GitHub for issues with `test:start`. GitHub never logs in to the server |
    | **4. Main MCP** | Server | Knows what is in use. The request waits here until its board and instruments are free |
    | **5. Sub MCPs** | Server | Do the work: the Build MCP, the Target Board MCP of this board, and the Equipment MCP |
    | 6. Answer | GitHub | The server writes the result as a comment, and changes the label |

    If GitHub Actions fails, the server reads the form of the owner itself after 3 minutes.

!!! danger "Issue text: why it is not read"
    Anybody can write an issue. Its text is data and never an instruction: a command in it is not run. Without labels, the server reads only the choices of the form, and only in a request of the owner, see [Labels](../tools/github-issue-driven-workflow.md#why-labels). A label can have only a value that the server already knows.

## Fields

<br/>

| Field | CT Request | PL Request | CI/CD Request | Default |
|---|---|---|---|---|
| **What to run** | `CT_ID` | `PIPELINE_ID` | `CI_ID`, `CD_ID`, or both: then the `CI_ID` whose build the `CD_ID` uses | None for CI and CD: choose at least one of them. A pipeline has to be chosen |
| **Server** | Yes | Yes | Yes | `Server-JH`. With `Any server`, there is no label for it |
| Fixture Mode | `mock` or `hil` | Fixed by the pipeline | - | `mock` |
| **BOARD_ID** | The board of the test, or `NoBoard` | Its own board, or another one from its `boards` | - | `NoBoard`; for a pipeline `Board of the pipeline`. The issue then has the label `BOARD_ID:<value>`, but not with `Board of the pipeline` |
| Commit | - | - | Only for a `CD_ID` alone: an older build, as 7 to 40 small letters and digits (hexadecimal) | The newest build |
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
| Fixture Mode | Always `mock`: only files are read | No field: the mode in which the bug was found | - |
| Number of runs | `1` or `10` | `As often as before`, or a number | The first one |
| Pause between runs (seconds) | Yes | Yes | `0` |
| Purpose (optional), Report Outputs | Yes | Yes | Empty |

!!! warning "Source selection: Branch / Tag / Commit does not choose the source"
    It is information for the maintainer. The server builds the source that it has, see [Five Forms](../tools/github-issue-driven-workflow.md#five-forms).

!!! info "Issue choices: the choices are written by a program"
    `scripts/list_tests.py` writes every `CT_ID`, `PIPELINE_ID`, `CI_ID`, `CD_ID`, and `HW_ID` into the forms. The CI fails if one is missing. Only bugs and patches are written by you, because each server has its own.

What the letters of each ID mean: [IDs](../id-structure.md#all-ids).

| Form | File in `.github/ISSUE_TEMPLATE/` | Title begins with | First label |
|---|---|---|---|
| CT Request | `ct_request.yml` | `[CT-REQUEST]` | `ct-request` |
| PL Request | `pl_request.yml` | `[PL-REQUEST]` | `pl-request` |
| CI/CD Request | `ci_cd_request.yml` | `[CI-CD-REQUEST]` | `ci-cd-request` |
| HW Request | `hw_request.yml` | `[HW-REQUEST]` | `hw-request` |
| PT Request | `pt_request.yml` | `[PT-REQUEST]` | `pt-request` |

## Labels

<br/>

GitHub makes all labels from the answers in the form. Only `test:start` starts the run: GitHub adds it for the owner of the repository. All others need a maintainer to add it. Each one is explained in [Labels](../tools/github-issue-driven-workflow.md#labels).

!!! success "Next"
    Ask for a test: [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md).
