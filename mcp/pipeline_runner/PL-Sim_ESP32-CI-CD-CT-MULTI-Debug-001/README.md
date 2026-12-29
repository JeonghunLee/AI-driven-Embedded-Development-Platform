# PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001

Builds the test firmware with ESP-IDF, runs it on a virtual ESP32 (QEMU), and tests its UART and a breakpoint.
It needs no hardware and no approval. Install the programs once with `lnxdev-cli install esp-idf`.

Ask the AI agent to run `PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001
```

## Steps

Board: `BD-Sim_ESP32` (virtual board). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | CI: builds with ESP-IDF, in Docker if the server has it | `CI-ESP32-002` |
| `flash` | CD: starts it in QEMU | - |
| `boot` | CT: the firmware starts | - |
| `tick` | It keeps running | - |
| `echo` | It also receives | - |
| `breakpoint` | GDB stops it in the function `tick` | - |
