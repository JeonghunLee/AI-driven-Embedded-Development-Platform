# PL-hello

Builds the example firmware, flashes it onto the virtual board `BD-Sim-1`, and tests it (CI / CD / CT). It needs no
hardware. It builds `target_projects/hello`. Your own projects are next to it, so it can stay.

Ask the AI agent to run `PL-hello`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-hello
```

## Steps

Board: `BD-Sim-1` (virtual board). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | CI: builds the example firmware | - |
| `flash` | CD: starts it on the virtual board | - |
| `file` | CT: the file is a firmware for this processor | - |
| `uart` | Error and jitter of the UART | `CT-UART-001` |
| `boot` | The firmware runs | - |
| `echo` | It also receives | - |
| `print` | GDB stops it in the function `print` | - |
| `hot-spots` | Which functions need the time | - |
