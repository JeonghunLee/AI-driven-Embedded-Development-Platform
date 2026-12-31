# Test Execution

!!! abstract "Test Execution"
    Run a single CT or the full pipeline for {TARGET_NAME}. Use VS Code Remote or the Linux server terminal.
    [Test Configuration](test-configuration.md) · [Summary](summary.md)

!!! danger "HIL: get approval before using real hardware"
    `hil` can change the real board. Get approval before starting a hardware test, flashing firmware, or switching power. Check the [wiring](host-target-connection.md) first.

!!! info "How to read the picture"
    Choose one CT or a pipeline. Use the saved report to record the result or investigate a failure.

    ```mermaid
    flowchart LR
        CHECK["Check board and mode"] --> CT["Run one CT"] --> REPORT["Read report"]
        CHECK --> PIPE["Run pipeline"] --> REPORT
        REPORT -->|PASS| SAVE["Record result"]
        REPORT -->|FAIL| LOG["Check logs"]

        classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
        classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
        classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
        class CHECK entry
        class CT,PIPE,SAVE,LOG result
        class REPORT focus
    ```

## Tasks and Commands

In VS Code Remote, select **Terminal > Run Task**. Open the command link for the terminal version.

| Goal | VS Code Task | Command |
|---|---|---|
| Check whether the board is free | `CLI: Status` | [Before the test](#before-the-test) |
| Run one test | `CLI: Run CT` | [One test](#one-test) |
| Build, flash, and test | `CLI: Run` | [Full pipeline](#full-pipeline) |
| Repeat the same CT | `CLI: Run CT` | [Repeated test](#repeated-test) |
| Read a failed run's log | `Results: Show Log` | [After a failure](#after-a-failure) |

## Before the Test

Check that the board is free and that the test supports the chosen mode.

```bash
lnxdev-cli status
```

## One Test

Select `{CT_ID}`, `{BOARD_ID}`, and one run. Use `mock` for a simulated run. Select `hil` only for an approved hardware run.

```bash
lnxdev-cli run {CT_ID} -m mock -b {BOARD_ID} -n 1
```

## Full Pipeline

In `CLI: Run`, select `{PIPELINE_ID}` and one run. The task uses mock mode and takes the board from the pipeline settings. Confirm that the pipeline names `{BOARD_ID}`.

```bash
lnxdev-cli run {PIPELINE_ID} -b {BOARD_ID} --repeat 1
```

## Repeated Test

To look for rare failures, repeat the same CT on the same build. In `CLI: Run CT`, enter the chosen mode and run count. Replace `{VALUE}` with that count.

```bash
lnxdev-cli run {CT_ID} -m mock -b {BOARD_ID} -n {VALUE}
```

## After a Failure

Look at the known bugs with `lnxdev-cli bug`. Select the failed `{RUN_ID}` and its log. On a Linux target, check the kernel log and then kernel state over UART before looking at the app.

```bash
lnxdev-cli log
```

Record the result in [Summary](summary.md) and the evidence in [Test Reports](test-reports.md).
