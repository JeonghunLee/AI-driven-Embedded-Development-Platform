# PL-Sim_1-CI-CD-CT-GDB-Crash-001

Runs a firmware that crashes on purpose on the virtual board, and finds with GDB where it is and which address was wrong.
**An example for finding the cause of a crash.** On the ESP32, `PL-ESP32-CT-ESP32-Crash-001` does this.

It needs the tools of the virtual board.

Ask the AI agent to run `PL-Sim_1-CI-CD-CT-GDB-Crash-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-Sim_1-CI-CD-CT-GDB-Crash-001
```

## Steps

Board: `BD-Sim_1` (virtual board). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | Builds the firmware | - |
| `flash` | Starts it on the virtual board | - |
| `alive` | It runs before the crash | - |
| `where` | The processor is in the handler of the fault | - |
| `address` | The address that does not exist | - |
