# Test Configuration

!!! abstract "Test Configuration"
    Choose the tests for {TARGET_NAME} and check their equipment, wiring, and pass limits.
    [Host and Target Connection](host-target-connection.md) · [Test Execution](test-execution.md)

## Supported Tests

Check board support with `get_test_list`. Use one row per supported mode. `mock` uses simulated interfaces. `hil` uses the real board and needs approval.

| `CT_ID` | What it tests | Mode | Needs |
|---|---|---|---|
| `{CT_ID}` | {VALUE} | `{VALUE}` | {VALUE} |

## Equipment and Wiring

Match each test to the channels in [Host and Target Connection](host-target-connection.md). Record the reference ground and levels where the test uses them.

| `CT_ID` | Equipment or interface | `IF-` channel | Target pins and ground | Setting and unit |
|---|---|---|---|---|
| `{CT_ID}` | {VALUE} | `{VALUE}` | {VALUE} | {VALUE} |

## Pipelines

Use the pipeline whose configured `device` is `{BOARD_ID}`. List the tests in run order.

| `PIPELINE_ID` | `BOARD_ID` | `CI_ID` | `CD_ID` | `CT_ID` |
|---|---|---|---|---|
| `{PIPELINE_ID}` | `{BOARD_ID}` | `{CI_ID}` | `{CD_ID}` | `{CT_ID}` |

## Pass and Fail Limits

Copy each rule from the test or `[limits.{BOARD_ID}]` in `mcp/configs/target_boards.toml`. Include the units and whether the boundary values pass.

| `CT_ID` | Measurement | Unit | Pass when | Fail when |
|---|---|---|---|---|
| `{CT_ID}` | {VALUE} | {VALUE} | {VALUE} | {VALUE} |

!!! success "Next"
    Run the selected test or pipeline in [Test Execution](test-execution.md).
