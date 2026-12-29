# PL-AM62A7_Custom-DV-MULTI-Design-001

The way to an own circuit board, with a real one: it starts with the board of TI for the AM62A7 (SK-AM62A-LP, 12 layers, LPDDR4),
takes HDMI out, and checks the rest from the circuit to the files for the factory. **It orders nothing.**
`PL-Filter-DV-MULTI-Design-001` does the same with a small filter, which shows how the tools work.

It needs KiCad and ngspice, and the board of TI: `lnxdev-cli install copper boards`. The files belong to TI: do not publish them.

Ask the AI agent to run `PL-AM62A7_Custom-DV-MULTI-Design-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-AM62A7_Custom-DV-MULTI-Design-001
```

## Steps

Board: `BD-AM62A7`, the EVM of TI, only as files (`HW-PCB-AM62A7-001`, and the own `HW-PCB-AM62A7-CUSTOM-001`). The `BOARD_ID` of the run is `NoBoard`. No board is needed. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `import` | KiCad has read the board of TI: every connection is as in the list of TI | `DV-DRC-006` |
| `circuit` | Each I2C line has a pull-up resistor, and each supply a capacitor, with and without HDMI | `DV-ERC-002` |
| `own-board` | HDMI goes, and all other parts and connections stay | `DV-DRC-007` |
| `parts` | The list of parts fits the layout | `DV-DRC-009` |
| `layout` | DRC with the values of the board of TI | `DV-DRC-010` |
| `tracks` | Length and impedance of the fast tracks | `DV-DRC-008`, `DV-SIM-010` |
| `signal` | Bits of the memory through the longest track | `DV-SIM-011` |
| `factory` | One file for each of the 12 layers, and every hole where TI has it | `DV-DRC-011` |
