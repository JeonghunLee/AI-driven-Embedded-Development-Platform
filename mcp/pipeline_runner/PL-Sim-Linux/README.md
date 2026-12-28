# PL-Sim-Linux

Starts Linux on a virtual ARM64 board (QEMU) and asks it on its UART console, as on a real board: memory, kernel messages, network driver, and the speed of the network.

Make the small Linux once, in the source of this project:

```bash
python3 scripts/setup_linux_board.py
```

Ask the AI agent to run `PL-Sim-Linux`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-pipeline run PL-Sim-Linux
```

To test your own kernel, set `directory` and `firmware` in `PL-Sim-Linux.toml` to it. The file `initrd.gz` has to be in the same folder.

## Steps

Board: `BD-Sim-Linux` (virtual board). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `flash` | CD: starts the virtual board | - |
| `boot` | Linux is ready | - |
| `memory` | CT: enough free memory | - |
| `kernel` | No oops or panic in the kernel messages | - |
| `driver` | The network driver is up | - |
| `network` | `ping` to this server | - |
| `speed` | Speed to this server; only if the server has `iperf3` | - |
