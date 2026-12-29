# PL-Sim-ESP32-Docker

Builds the firmware in Docker, and starts and tests it on a virtual ESP32 (QEMU). It is `PL-Sim-ESP32-Full` with another build.

Ask the AI agent to run `PL-Sim-ESP32-Docker`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-Sim-ESP32-Docker
```

It needs Docker (`lnxdev-cli install docker`), but no ESP-IDF on the server for the build. The first run downloads the image, several gigabytes.

## Steps

Board: `BD-Sim-ESP32` (virtual board). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | CI: builds the firmware in the container, and keeps it | `CI-ESP32-003` |
| `flash` | CD: starts this build in QEMU | `CD-ESP32-003` |
| `test` | CT: the UART | `CT-UART-002`, `CT-UART-003` |
