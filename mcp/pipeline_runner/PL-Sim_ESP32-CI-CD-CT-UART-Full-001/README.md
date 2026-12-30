# PL-Sim_ESP32-CI-CD-CT-UART-Full-001

Builds, starts, and tests the firmware on a virtual ESP32 (QEMU), only with IDs: `CI_ID`, `CD_ID`, and `CT_ID`. It is the rehearsal for `PL-ESP32-CI-CD-CT-MULTI-Full-001`.
Setup, only once: `lnxdev-cli install esp-idf`, and `lnxdev-cli config --example Sim-Boards --write` when `BD-Sim_ESP32` is not in `target_boards.toml`.

Ask the AI agent to run `PL-Sim_ESP32-CI-CD-CT-UART-Full-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-Sim_ESP32-CI-CD-CT-UART-Full-001
```

A mistake in the firmware is found here, before a real board is needed: the tests talk to the firmware that runs in QEMU.

## Steps

Board: `BD-Sim_ESP32` (virtual board). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | CI: builds the firmware and keeps it | `CI-ESP32-002` |
| `flash` | CD: starts this build in QEMU | `CD-ESP32-002` |
| `test` | CT: the UART | `CT-UART-002`, `CT-UART-003` |
