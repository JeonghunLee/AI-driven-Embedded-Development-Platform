# PL-Sim-Linux

Starts Linux on a virtual ARM64 board (QEMU) and asks it on its UART console, as on a real board: memory, kernel messages, network driver, and the speed of the network.

```bash
python3 scripts/setup_linux_board.py     # once, in the source of this project: makes the small Linux
lnxdev-pipeline run PL-Sim-Linux
```

To test your own kernel, set `directory` and `firmware` in `PL-Sim-Linux.toml` to it. The file `initrd.gz` has to be in the same folder.
