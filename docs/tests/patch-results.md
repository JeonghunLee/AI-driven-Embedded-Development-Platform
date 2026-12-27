# Patch Results

<br/>

!!! abstract "Patch Results"
    Every **patch** of a target source: which bug it fixes, which test has found the bug, what the analysis says, and whether the same test passes now.
    [Execution Results](index.md) · [From a Failure to a Patch](../pipeline/overview.md#from-a-failure-to-a-patch) · [Code Modification](../code-modification.md)

    | Section | What it shows |
    |---|---|
    | **[All Patches](#all-patches)** | One row for each `PATCH_ID` |
    | **[Each Patch](#each-patch)** | Its bug, its tests before and after, and the analysis |
    | **[Where They Are Kept](#where-they-are-kept)** | In your project, on the server, and on this site |

```mermaid
flowchart LR
    T["CT_ID or DV_ID <br/> failed"] --> B["BUG_ID <br/> analysis"]
    B --> P["PATCH_ID <br/> fix"]
    P --> V["Same test <br/> passed"]
    P --> F["Your project <br/> patches/"]
    V --> S["Patch Results <br/> this page"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class T,B entry
    class P focus
    class V,F,S result
```

!!! note "What the picture shows"
    A patch never stands alone: it always has the test that has found the bug, and the same test has to pass afterwards. The record is in your project, and a summary of it is on this page.

## All Patches

<br/>

Select a **PATCH_ID** to see the patch below.

<!-- patch-table -->

!!! info "States"
    | State | Meaning |
    |---|---|
    | **proposed** | Waits for the approval of the user |
    | **approved** | The source is being changed |
    | **verified** | The tests of the bug pass now, at least as often as they ran before |
    | **rejected** | Not wanted, or it has not helped. It stays, so that nobody tries it again |

## Each Patch

<br/>

The result **before** is from the job in which the bug was found, and the result **after** from the job that has verified the patch.

<!-- patch-details -->

## Where They Are Kept

<br/>

| Place | Has | For |
|---|---|---|
| **Your project**, `project-main/patches/PATCHES.md` | One table with all patches | Everyone who reads the source |
| **Your project**, `project-main/patches/<PATCH_ID>/` | `patch.md` with the bug, the tests, and the analysis, and `patch.diff` with the change | To be committed together with the change |
| **Server**, `result/<BOARD_ID>/patches/<PATCH_ID>/patch.json` | The same as data | The MCP server: all branches of the project share it |
| **This page** | A summary without the change itself | Everyone, also without the project |

!!! info "When this page is updated"
    With each result that is sent with `--publish`, or at once with:

    ```bash
    lnxdev-config --server --publish
    ```

!!! danger "This page can be public"
    The **change itself is never sent**. The title of the bug, the analysis, the places in the source, and the fix are sent only with `publish_details = true` in `[db_branch]`. Without it, this page shows the IDs, the tests, and their results, and says *Only on the server*.
