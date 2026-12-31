# Summary

!!! abstract "Summary"
    See the latest test status for {TARGET_NAME}, open bugs, and patch states.
    [Test Execution](test-execution.md) · [Test Reports](test-reports.md)

## Test Status

Use separate rows for each `CT_ID` and mode. Put the newest run first.

| Date | `CT_ID` | Mode | Result | Count |
|---|---|---|---|---|
| `{DATE}` | `{CT_ID}` | `{VALUE}` | `{VALUE}` | `{VALUE}` / `{VALUE}` |

??? info "Count: how to read the values"
    The count shows passed runs out of all runs for that test and mode in the report.

## Open Bugs

List each open bug once and name the test and run where it was found.

| `BUG_ID` | `CT_ID` | `RUN_ID` | Problem |
|---|---|---|---|
| `{BUG_ID}` | `{CT_ID}` | `{RUN_ID}` | {VALUE} |

## Patch States

Copy the recorded state for each patch. The states used here are `proposed`, `approved`, `verified`, `merged`, and `rejected`.

| `PATCH_ID` | `BUG_ID` | State | Verification `RUN_ID` |
|---|---|---|---|
| `{PATCH_ID}` | `{BUG_ID}` | `{VALUE}` | `{RUN_ID}` |

!!! info "How to read the picture"
    This path shows a fix that passed verification and was then merged.

    ```mermaid
    flowchart LR
        FAIL["CT FAIL"] --> BUG["BUG_ID"] --> PATCH["PATCH_ID"] --> VERIFIED["Verified"] --> MERGED["Merged"]

        classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
        classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
        classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
        class FAIL entry
        class BUG,PATCH focus
        class VERIFIED,MERGED result
    ```

## Update the Pages

Nothing fills these pages automatically. Copy the test date, mode, result, and count from `report.md` or `report.json` in `result/{BOARD_ID}/{RUN_ID}/`. Use the bug and patch lists to update the other two tables.

```bash
lnxdev-cli bug
lnxdev-cli patch list --target
```

[Next: Test Reports](test-reports.md)
