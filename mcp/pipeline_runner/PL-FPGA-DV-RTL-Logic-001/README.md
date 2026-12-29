# PL-FPGA-DV-RTL-Logic-001

Simulates an FPGA from the inside to the outside: first one part alone, then its connection, then all together.

It needs Icarus Verilog, but no FPGA.

Ask the AI agent to run `PL-FPGA-DV-RTL-Logic-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-FPGA-DV-RTL-Logic-001
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `logic` | One part alone: a PWM | `DV-RTL-001` |
| `fifo` | The connection to the server | `DV-RTL-002`, `DV-RTL-003` |
| `calculation` | A multiplier behind it, with all inputs | `DV-RTL-004` |
| `signals` | Records signals inside the FPGA | `DV-RTL-005` |
