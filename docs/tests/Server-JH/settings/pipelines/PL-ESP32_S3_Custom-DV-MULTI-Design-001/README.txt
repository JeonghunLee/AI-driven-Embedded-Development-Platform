# PL-ESP32_S3_Custom-DV-MULTI-Design-001

The way to an own board with an ESP32-S3: it starts with the board of Espressif, the ESP32-S3-DevKitC-1 v1.1 (2 layers, 48 parts),
takes the USB-UART chip and its USB port out, and checks the rest from the circuit to the files for the factory. **It orders nothing, and needs no board.**
The ESP32-S3 has a USB port of its own, for the firmware, the console, and JTAG, so one port is enough.

It needs KiCad and ngspice, and the files of Espressif: `lnxdev-cli install copper boards`. They belong to Espressif: do not publish them.

Ask the AI agent to run `PL-ESP32_S3_Custom-DV-MULTI-Design-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-ESP32_S3_Custom-DV-MULTI-Design-001
```

## Steps

Board: `BD-ESP32_S3`, the EVM of Espressif, only as files (`HW-PCB-ESP32S3-001`, and the own `HW-PCB-ESP32S3-CUSTOM-001`). The `BOARD_ID` of the run is `NoBoard`. No board is needed. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `import` | KiCad has read the board of Espressif: every pin and every hole is as in its own files | `DV-DRC-012` |
| `circuit` | Reset, supply, start pins, and USB follow the rules of Espressif, on both boards | `DV-ERC-003` |
| `own-board` | The second USB port goes, all other parts and connections stay, and the list of parts fits | `DV-DRC-013` |
| `reset` | The chip starts only after its supply is ready | `DV-SIM-012` |
| `factory` | DRC with the values of the board of Espressif, then the files for the factory | `DV-DRC-014` |
