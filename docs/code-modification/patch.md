# PATCH Management

<br/>

!!! abstract "PATCH Management"
    A `PATCH_ID` is the change of your source that fixes one [`BUG_ID`](bug.md). It is created from this bug, as a proposal, and is applied **only after your approval**. It stays with your project afterwards.
    [Code Modification](../code-modification.md) · [Approval & Verification](approval.md) · [Patch Results](../tests/patch-results.md)

```mermaid
flowchart LR
    B["BUG_ID"] --> H["AI Agent <br/> analyzes it"] --> P["PATCH_ID <br/> proposed"] -->|YOU approve| A["APPROVED"]
    A -->|tests passed| V["verified"]
    P -->|you refuse| R["rejected"]
    A -->|did not help| R

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class B,H,P entry
    class A focus
    class V,R result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **approved** | Only you can bring a patch into this state. Before it, the source is not changed |
    | verified | The server accepts it only after the tests of the bug have passed |
    | rejected | You did not want it, or it did not help. The record stays, so nobody proposes it again |

## States

<br/>

| State of a patch | Meaning |
|---|---|
| **proposed** | Waits for your approval |
| **approved** | The source is being changed |
| **verified** | Has passed CI, CD, and CT, with a [build that has the patch](approval.md#what-the-server-checks) |
| **rejected** | Not approved, or it has not helped. It stays, so that nobody tries it again |

## Tools

<br/>

| MCP tool | Purpose |
|---|---|
| **`propose_patch`** | Write the proposal: one sentence, and the change as a diff. The source stays as it is |
| **`update_patch`** | Set the next state, see [Approval & Verification](approval.md) |

## Where It Is Kept

<br/>

The commit message names both, so that Git still shows years later why a line was changed:

```text
fix: wait for the end of the UART transfer

Bug: BUG-UART-001
Patch: PATCH-UART-001
```

The patch is kept in your project, so that it stays with the source:

```text
project-main/
└── patches/
    ├── PATCHES.md             # one table with all patches
    └── PATCH-UART-001/
        ├── patch.md           # BUG_ID, CT_ID or DV_ID, what it tests, before and after, analysis
        └── patch.diff         # the change
```

!!! info "Commit this folder"
    Commit it together with the change, and once more after the patch is **verified**, because the result is added then. These files are no source: they do not change the name of a build. [Patch Results](../tests/patch-results.md) shows all patches on this site.

!!! success "Next"
    How a patch becomes `verified`: [Approval & Verification](approval.md).
