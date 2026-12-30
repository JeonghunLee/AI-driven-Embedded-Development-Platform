# PL-NoBoard-CI-CT-MULTI-Profile-001

Measures the program of `PL-NoBoard-CI-CT-MULTI-Check-001` with four profilers, one after another. The report links the log of each one.
**An example for finding out why a program is slow or needs much memory.**

It needs `gcc`, `make`, `time`, `strace`, and `valgrind`, but no board.

Ask the AI agent to run `PL-NoBoard-CI-CT-MULTI-Profile-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-NoBoard-CI-CT-MULTI-Profile-001
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | Builds the program | - |
| `time` | How long it takes, and how much memory it needs | - |
| `kernel` | What it asks the kernel for (strace) | - |
| `functions` | Which functions need the most instructions (callgrind) | - |
| `heap` | How its memory grows (massif) | - |
