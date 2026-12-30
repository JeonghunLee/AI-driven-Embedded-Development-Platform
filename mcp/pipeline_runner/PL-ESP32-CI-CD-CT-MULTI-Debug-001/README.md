# PL-ESP32-CI-CD-CT-MULTI-Debug-001

Builds the test firmware with ESP-IDF, writes it to a real ESP32 through JTAG, and tests its UART and a breakpoint.
The firmware is the project `~/workspace/target_projects/esp32-test-firmware`; the pipelines `PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001` and `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` build the same one.

**It deletes the firmware on the board.** Ask the user before every run.

Ask the AI agent to run `PL-ESP32-CI-CD-CT-MULTI-Debug-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-ESP32-CI-CD-CT-MULTI-Debug-001 --approved
```

## Steps

Board: `BD-ESP32` (real board, needs approval). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | CI: builds with ESP-IDF, in Docker if the server has it | `CI-ESP32-001` |
| `flash` | CD: writes the flash through JTAG and compares it | - |
| `boot` | CT: the firmware starts | - |
| `tick` | It keeps running | - |
| `echo` | The board also receives | - |
| `breakpoint` | GDB stops it in the function `tick` | - |
| `jtag` | USB-JTAG | `CT-JTAG-*` |
| `hot-spots` | Which functions need the time | - |
| `after-debug` | The board still works after all of this | - |
