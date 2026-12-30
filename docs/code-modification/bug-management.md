# Bug Management

<br/>

!!! abstract "Bug Management"
    A `BUG_ID` is a problem that has to be fixed. It is written **after the analysis**, and it always belongs to a test that has failed.
    [Code Modification](../code-modification.md) · [Patch Management](patch-management.md)

```mermaid
flowchart LR
    X["MAIN MCP runs <br/> CI, CD, CT <br/> RUN_ID"] -->|failed| T["CT_ID or DV_ID"] --> G["Known? <br/> get_bugs"]
    G -->|yes| O["Existing BUG_ID"]
    G -->|no| A["AI Agent analyzes <br/> the failure"]
    A --> R["REPORT_BUG <br/> new BUG_ID"]
    R --> H["AI Agent analyzes <br/> the BUG_ID"]
    O --> H
    H --> P["PATCH_ID <br/> proposed"] -->|YOU approve| V["SERVER applies it, <br/> then CI, CD, CT"]
    V -->|failed| H
    V -->|passed| C["PATCH_ID verified <br/> BUG_ID closed"] -->|YOU merge| M["SERVER joins it, <br/> CI, CD, CT again <br/> MERGED"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class T,G,O,A,H,P entry
    class X,V build
    class R focus
    class C,M result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Known?** | Look first, so that nobody analyzes the same failure twice |
    | Analysis | See [Firmware Analysis](../analysis/firmware-analysis.md) and [Linux Analysis](../linux-analysis.md). A loose cable or a wrong test gets no `BUG_ID` |
    | **BUG_ID closed** | The test of the bug passes with the patch. The branch with the bug still has it until you merge |
    | **MERGED** | The change is in the branch with the bug, see [Merge a Patch](patch-management.md#merge-a-patch) |

## What a Bug Has

<br/>

| Part | Example |
|---|---|
| **Name** | `BG-UART-001`: the group of its test, and the next free number |
| **Test** | `CT-UART-003`, failed in 1 of 1 runs |
| **Place in the source** | `main/main.c:31` |
| **Root cause** | Adds 2 instead of 1 |
| Job | The `RUN_ID` with all logs |
| Issue | `#12`, if it came from GitHub |

It is kept in `result/<BOARD_ID>/bugs/<BUG_ID>/`, as `bug.md` for people and `bug.json` for programs, see [Result Data Format](../specification/result-data-format.md#records-of-bugs-and-patches).

## Tools

<br/>

| MCP tool | Purpose |
|---|---|
| **`get_bugs`** | The open bugs and their patches; all with `state=null` |
| **`report_bug`** | Write a new one |

!!! example "Bug prompt: ask whether the bug is known"
    CT-UART-003 has failed in the last job. Look whether the bug is known. If not, find the cause and report it. Change nothing.

## Record a Bug Yourself

<br/>

??? tip "VS Code Task: Target Bug: Record"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Bug: Record`** |
    | **What it does** | Records a bug of the target source after a failed test, without an AI agent |
    | **It asks for** | The number of the failed job, a title, the root cause, the place such as `src/uart.c:42`, then `y` |
    | **Then you see** | The new `BUG_ID` |
    | In a terminal | `lnxdev-cli bug add` |

It shows the first error of each failed test, and the open bugs that have the same test, so that no bug is recorded twice. If you do not know the cause yet, look into the log first with the Task `Results: Show Log`.

Then change the source, and [propose your change](patch-management.md#propose-your-own-change).

## States

<br/>

| State of a bug | Meaning |
|---|---|
| **unconfirmed** | **Planned**: the server has recorded a failed test by itself, and nobody has looked for the cause yet. After the analysis it is open, or closed as no bug, for example because of a loose cable, see [From a Failed Pipeline to the Merge](../code-modification.md#from-a-failed-pipeline-to-the-merge) |
| **open** | Analyzed, and has to be fixed |
| **closed** | A patch has passed the test of the bug. **The branch with the bug gets the change only after your merge** |

A bug is closed by the server when its patch is verified, never by hand.

!!! success "Next"
    Propose the correction: [Patch Management](patch-management.md).
