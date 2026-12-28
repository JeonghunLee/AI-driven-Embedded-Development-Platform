# PL-ESP32-Check

Checks in less than a minute whether the real ESP32 is healthy: its firmware runs, USB-UART and USB-JTAG work, and the
firmware goes on afterwards. A pause before the steps gives the board time.

**It does not write the flash.** The board needs the firmware of the pipeline `PL-ESP32`, so run that one first.

Ask the AI agent to run `PL-ESP32-Check`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-pipeline run PL-ESP32-Check --approved                             # once
lnxdev-pipeline run PL-ESP32-Check --approved --repeat 20 --interval 5    # 20 times, with 5 seconds between two runs
```

## Steps

Board: `BD-ESP32` (real board, needs approval). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `alive` | The firmware runs | - |
| `echo` | USB-UART works in both directions | - |
| `memory` | The free memory, asked on the UART | - |
| `jtag` | USB-JTAG works | `CT-JTAG-001`, `CT-JTAG-002`, `CT-JTAG-004` |
| `after-jtag` | The firmware goes on after JTAG | - |
