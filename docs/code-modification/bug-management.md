# Bug Management

<br/>

!!! abstract "Bug Management"
    A `BUG_ID` is a problem that has to be fixed. It is written **after the analysis**, and it always belongs to a test that has failed.
    [Code Modification](../code-modification.md) · [Patch Management](patch-management.md) · [Patch Verification](patch-verification.md)

```mermaid
flowchart LR
    X["CI, CD, CT <br/> RUN_ID"] -->|failed| T["CT_ID or DV_ID"] --> G["Known? <br/> get_bugs"]
    G -->|yes| O["Existing BUG_ID"]
    G -->|no| A["AI Agent analyzes <br/> the failure"]
    A --> R["REPORT_BUG <br/> new BUG_ID"]
    R --> H["AI Agent analyzes <br/> the BUG_ID"]
    O --> H
    H --> P["PATCH_ID <br/> needs your approval"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class X,T entry
    class R focus
    class G,O,A,H,P result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Known?** | Look first, so that nobody analyzes the same failure twice |
    | Analysis | See [Firmware Analysis](../analysis/firmware-analysis.md) and [Linux Analysis](../linux-analysis.md). A loose cable or a wrong test gets no `BUG_ID` |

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

!!! example "Prompt"
    CT-UART-003 has failed in the last job. Look whether the bug is known. If not, find the cause and report it. Change nothing.

## States

<br/>

| State of a bug | Meaning |
|---|---|
| **open** | Analyzed, and has to be fixed |
| **closed** | A patch has passed the test of the bug |

A bug is closed by the server when its patch is verified, never by hand.

!!! success "Next"
    Propose the correction: [Patch Management](patch-management.md).
