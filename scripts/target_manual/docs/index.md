# Getting Started

!!! abstract "Getting Started"
    This is the manual for {TARGET_NAME}. Start with [Target Information](target-information.md), then check the [host and target connection](host-target-connection.md).

## The Board

Use the board ID to select the target when you run a test.

| Item | This board | Example |
|---|---|---|
| Name | {TARGET_NAME} | ESP32 (example) |
| Board ID | `{BOARD_ID}` | `BD-ESP32` (example) |
| SoC | `{SOC}` | ESP32 (example) |
| Project | `{PROJECT}` | `esp32-test-firmware` (example) |
| What it does | {VALUE} | Runs the ESP32 test firmware (example) |
| Source repository | `{REPOSITORY}` | |

!!! info "How to read the picture"
    The build makes firmware, the flash step puts it on the board, and the test records the results.

    ```mermaid
    flowchart LR
        SOURCE["Source"] --> CI["CI build"] --> CD["CD flash"] --> CT["CT test"] --> RESULTS["Results"]

        classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
        classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
        classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
        class SOURCE entry
        class CI,CD,RESULTS result
        class CT focus
    ```

## First Steps

Open `~/workspace` in VS Code Remote on the Linux server. Use **Terminal > Run Task**, or enter the matching command in the server terminal.

1. Check the installed tools. Run `Remote Setup-1: Checklist`.

    ```bash
    lnxdev-cli config --check
    ```

2. Check whether the board is free. Run `CLI: Status`.

    ```bash
    lnxdev-cli status
    ```

3. Find the build, test, and pipeline IDs. Run `CLI: List`.

    ```bash
    lnxdev-cli list
    ```

## Manual Pages

| Page | Use it to |
|---|---|
| [Target Information](target-information.md) | Identify the board revision and find its pins and documents |
| [Target Environment](target-environment.md) | Find the tools and build the firmware |
| [Host and Target Connection](host-target-connection.md) | Check cables, voltages, and channels |
| [Test Configuration](test-configuration.md) | Choose a test and check its limits |
| [Test Execution](test-execution.md) | Run a test or a pipeline |
| [Summary](summary.md) | Read the latest results, bugs, and patch states |
| [Test Reports](test-reports.md) | Find and record the evidence from a run |

!!! success "Next"
    Check the revision of your board in [Target Information](target-information.md).
