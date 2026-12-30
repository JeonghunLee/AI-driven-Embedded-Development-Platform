# PL-ESP32-CI-CD-CT-MULTI-Full-001

Builds, flashes, and tests the firmware on a real ESP32, only with IDs: `CI_ID`, `CD_ID`, and `CT_ID`. Run `PL-Sim_ESP32-CI-CD-CT-UART-Full-001` first, which needs no board.

Ask the AI agent to run `PL-ESP32-CI-CD-CT-MULTI-Full-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-ESP32-CI-CD-CT-MULTI-Full-001     # asks before it writes the board
```

## Steps

Board: `BD-ESP32` (real board, needs approval). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | CI: builds the firmware and keeps it | `CI-ESP32-001` |
| `flash` | CD: writes this build to the board | `CD-ESP32-001` |
| `uart` | CT: the UART | `CT-UART-002`, `CT-UART-003` |
| `jtag` | CT: USB-JTAG | `CT-JTAG-*` |
| `firmware` | CT: memory, tasks, a slow command, a pin that switches, and SPI | `CT-ESP32-001`, `CT-ESP32-005`, `CT-ESP32-006`, `CT-ESP32-007`, `CT-ESP32-008` |
