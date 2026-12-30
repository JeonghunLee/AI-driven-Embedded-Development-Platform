# PL-Sim_1-CI-CD-CT-UART-Stress-001

Sends short and long texts to the virtual board, also after a pause, and waits for the echo. **An example for repeated tests**:
rare errors of a UART only show up in many runs.

Ask the AI agent to run `PL-Sim_1-CI-CD-CT-UART-Stress-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-Sim_1-CI-CD-CT-UART-Stress-001 --repeat 50
```

## Steps

Board: `BD-Sim_1` (virtual board). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | Builds the firmware | - |
| `flash` | Starts it on the virtual board | - |
| `boot` | The firmware starts | - |
| `echo-1` | One character | - |
| `echo-text` | A long text | - |
| `echo-pause` | A quiet line does not stop it | - |
| `alive` | It still runs | - |
