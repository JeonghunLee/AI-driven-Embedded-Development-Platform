# PL-NoBoard-CT-MULTI-Mock-001

Runs many CT_IDs in a fixed order, without hardware: the connections, then the instruments, then the board.
A step that fails ends the run, because the steps after it need what it has tested.

Ask the AI agent to run `PL-NoBoard-CT-MULTI-Mock-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-NoBoard-CT-MULTI-Mock-001              # once
lnxdev-cli run PL-NoBoard-CT-MULTI-Mock-001 --publish    # and show the result on the site
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `interface` | The connections | `CT-UART-*`, `CT-JTAG-*`, `CT-NETWORK-*`, `CT-USB-*` |
| `equipment` | The instruments | `CT-FTDI-*`, `CT-DIGILENT-*`, `CT-SALEAE-*` |
| `board` | The board that needs both | `CT-ESP32-*`, `CT-BENCH-*` |
