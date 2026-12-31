# Target Environment

!!! abstract "Target Environment"
    Find the software on {TARGET_NAME}, the tools that build it, and the settings that select them.
    [Target Information](target-information.md) · [Host and Target Connection](host-target-connection.md)

## Build the Firmware

In VS Code Remote, use the board's build task if it is installed. For example, `Build: BD-ESP32` runs `CI-ESP32-001`. You can also run this board's `CI_ID` from the server terminal.

```bash
lnxdev-cli run {CI_ID} --no-publish
```

A successful build keeps its firmware and `build.json` with the build environment. Find it under `result/{BOARD_ID}/builds/{CI_ID}/`, in the folder for the build commit.

## Tools in Use

Record the versions in use now. Read the build tools from `build.json` and the flash tools from the board and CD settings.

| Role | Tool in use | Version | Where it runs or lives | Example |
|---|---|---|---|---|
| OS or RTOS | {VALUE} | `{VERSION}` | On the board | |
| SDK | {VALUE} | `{VERSION}` | {VALUE} | ESP-IDF `6.1.1` (example) |
| Compiler | {VALUE} | `{VERSION}` | {VALUE} | |
| Docker image | {VALUE} | `{VERSION}` | {VALUE} | |
| Build tool | {VALUE} | `{VERSION}` | {VALUE} | `idf.py` (example) |
| Flash tool | {VALUE} | `{VERSION}` | {VALUE} | OpenOCD (example) |
| Debugger | {VALUE} | `{VERSION}` | {VALUE} | GDB (example) |

## Settings Files

Use these files to find the configured version, options, and paths.

| File | What to check |
|---|---|
| `mcp/pipeline_runner/ci_cd_ids.toml` | `{CI_ID}` for build steps, output, and tool versions. `{CD_ID}` for the flash method |
| `target_tools/{PROJECT}.toml` | Tool paths if the project uses tools on the server |
| `target_dockers/` | Dockerfile and image version if the project builds in Docker |
| `mcp/configs/target_boards.toml` | Board entry and the build and flash IDs it uses |
| `mcp/configs/{BOARD_ID}.cfg` | OpenOCD settings if the board uses JTAG through OpenOCD |

!!! success "Next"
    Check how the [host connects to the target](host-target-connection.md).
