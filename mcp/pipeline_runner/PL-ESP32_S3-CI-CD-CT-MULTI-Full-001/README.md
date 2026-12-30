# PL-ESP32_S3-CI-CD-CT-MULTI-Full-001

Builds, flashes, and tests the firmware on a real ESP32-S3, without a debug probe of its own. It is the firmware of `PL-ESP32-CI-CD-CT-MULTI-Debug-001`, built for the other chip.

**It replaces the firmware of the board.** It does not start on a board whose settings say that it is the Wi-Fi sniffer. If the board is also your [Wi-Fi sniffer](https://github.com/JeonghunLee/wifisniffer), write that firmware again afterwards.

Ask the AI agent to run `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-ESP32_S3-CI-CD-CT-MULTI-Full-001     # asks before it writes the board
```

## Steps

Board: `BD-ESP32_S3` (real board, needs approval). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | CI: builds the firmware and keeps it | `CI-ESP32S3-001` |
| `flash` | CD: writes this build to the board as `target_boards.toml` says: JTAG or `esptool` | `CD-ESP32S3-001` |
| `uart` | CT: the UART | `CT-UART-002`, `CT-UART-003` |
| `firmware` | CT: memory, Wi-Fi, tasks, a slow command, a pin that switches, and SPI | `CT-ESP32-001`, `CT-ESP32-002`, `CT-ESP32-005`, `CT-ESP32-006`, `CT-ESP32-007`, `CT-ESP32-008` |
| `crash` | CT: crash and hang on purpose: the report names the function, and the board starts again | `CT-ESP32-003`, `CT-ESP32-004` |
