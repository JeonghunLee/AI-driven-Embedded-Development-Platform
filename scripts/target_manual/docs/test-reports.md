# Test Reports

!!! abstract "Test Reports"
    Use these forms to record a run and the evidence for any bug and patch it led to.
    [Test Execution](test-execution.md) · [Summary](summary.md)

## Run Report

Copy this section for each run you record. Use the commit and build used by that run.

| Field | Value |
|---|---|
| `RUN_ID` | `{RUN_ID}` |
| Date | `{DATE}` |
| `BOARD_ID` | `{BOARD_ID}` |
| Commit | `{VALUE}` |
| Build | `{CI_ID}`, `{VALUE}` |
| Run folder | `result/{BOARD_ID}/{RUN_ID}/` |

Record each CT from the run and keep the mode with its result.

| `CT_ID` | Mode | Result | Passed / total | Log, JSON |
|---|---|---|---|---|
| `{CT_ID}` | `{VALUE}` | `{VALUE}` | `{VALUE}` / `{VALUE}` | `{LINK}`, `{LINK}` |

??? info "Run files: where to find the evidence"
    In the run folder, `report.md` is the summary for readers and `report.json` holds the result data. `run-001-report.json` and `run-001-log-uart.log` are examples of files for the first repetition. Use the log file for the repetition that produced the result.

??? note "Picture: what it shows and where it came from"
    Use a real plot or screen capture from the run. Keep the public copy in `docs/imgs/`. Add a short description as alt text. For a screen capture, put the steps to reach the screen above the picture and explain it in the table below. Remove private details before publishing.

    Picture file or public URL: `{LINK}`

    | On the screen | Meaning |
    |---|---|
    | {VALUE} | {VALUE} |

## Bug and Patch

Use the before and after reports to show what failed and how the change was tested.

| Field | Value |
|---|---|
| `BUG_ID` | `{BUG_ID}` |
| Root cause | {VALUE} |
| `PATCH_ID` | `{PATCH_ID}` |
| Change | {VALUE} |
| State | `{VALUE}` |

Record the mode and count for each run so readers can compare the evidence.

| When | `RUN_ID` | `CT_ID` | Mode | Result | Passed / total |
|---|---|---|---|---|---|
| Before the change | `{RUN_ID}` | `{CT_ID}` | `{VALUE}` | `{VALUE}` | `{VALUE}` / `{VALUE}` |
| After the change | `{RUN_ID}` | `{CT_ID}` | `{VALUE}` | `{VALUE}` | `{VALUE}` / `{VALUE}` |

??? info "Bug and patch files: where to find the records"
    The bug record is in `result/{BOARD_ID}/bugs/{BUG_ID}/bug.md`. The patch page is in `target_projects/patch/{PROJECT}/{PATCH_ID}.md`.

[Back to Summary](summary.md)
