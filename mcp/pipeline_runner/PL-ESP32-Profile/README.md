# PL-ESP32-Profile

Measures memory, tasks, and functions of the real ESP32, from the outside to the inside.

**It does not write the flash.** The board needs the firmware of the pipeline `PL-ESP32`.

Ask the AI agent to run `PL-ESP32-Profile`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-pipeline run PL-ESP32-Profile --approved
```

## Steps

Board: `BD-ESP32` (real board, needs approval). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `alive` | The firmware runs | - |
| `memory` | Free memory | `CT-ESP32-001` |
| `tasks` | Time of each task of FreeRTOS | `CT-ESP32-005` |
| `functions` | Time of each function, through USB-JTAG | `CT-PROFILE-001` |
| `after` | The firmware goes on | - |
