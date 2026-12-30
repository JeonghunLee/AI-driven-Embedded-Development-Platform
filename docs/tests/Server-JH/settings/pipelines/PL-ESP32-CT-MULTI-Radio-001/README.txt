# PL-ESP32-CT-MULTI-Radio-001

Checks the Wi-Fi of the real ESP32 with a second board, an ESP32-S3 with
[wifisniffer](https://github.com/JeonghunLee/wifisniffer) (Copyright (c) JeonghunLee, Apache-2.0).

**It does not write the flash.** The ESP32 needs the firmware of the pipeline `PL-ESP32-CI-CD-CT-MULTI-Debug-001`.

Ask the AI agent to run `PL-ESP32-CT-MULTI-Radio-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-ESP32-CT-MULTI-Radio-001 --approved
```

## Steps

Board: `BD-ESP32` (real board, needs approval). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `alive` | The firmware runs | - |
| `sniffer` | The instrument first: complete and in order | `CT-SNIFFER-001` |
| `radio` | The radio of the board | `CT-ESP32-002` |
| `signal` | How strong the board is heard | `CT-SNIFFER-002` |
| `repeats` | It sends again when nobody answers | `CT-SNIFFER-003` |
