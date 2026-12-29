# PL-NoBoard-CI-Size-001

Builds the example firmware and fails when it needs more memory than allowed. **An example with only CI.**

It needs `binutils-arm-none-eabi`. For your project, change the name of the ELF file and the limits.

Ask the AI agent to run `PL-NoBoard-CI-Size-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-NoBoard-CI-Size-001
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | Builds the firmware | - |
| `size` | Fails if it is larger than allowed | - |
| `symbols` | The start of the firmware is there | - |
| `sections` | The parts of the file, for the log | - |
