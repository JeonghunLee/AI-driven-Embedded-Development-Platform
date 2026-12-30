# PL-ESP32-CT-ESP32-Crash-001

Lets the real ESP32 crash and hang on purpose, and checks that it names the cause and starts again.

**It does not write the flash.** The board needs the firmware of the pipeline `PL-ESP32-CI-CD-CT-MULTI-Debug-001`.

Ask the AI agent to run `PL-ESP32-CT-ESP32-Crash-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-ESP32-CT-ESP32-Crash-001 --approved
```

## Steps

Board: `BD-ESP32` (real board, needs approval). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `alive` | The firmware runs | - |
| `crash` | The report names the function, then the board restarts | `CT-ESP32-003` |
| `watchdog` | The watchdog finds the function that hangs | `CT-ESP32-004` |
| `after` | The board works again without help | - |
