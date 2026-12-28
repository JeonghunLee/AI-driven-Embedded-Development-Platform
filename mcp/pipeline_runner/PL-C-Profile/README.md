# PL-C-Profile

Measures the program of `PL-C-Check` with four profilers, one after another. The report has a table for each one.
**An example for finding out why a program is slow or needs much memory.**

It needs `gcc`, `make`, `strace`, and `valgrind`, but no board.

Ask the AI agent to run `PL-C-Profile`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-pipeline run PL-C-Profile
```

## Steps

Board: none. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | Builds the program | - |
| `time` | How long it takes, and how much memory it needs | - |
| `kernel` | What it asks the kernel for (strace) | - |
| `functions` | Which functions need the most instructions (callgrind) | - |
| `heap` | How its memory grows (massif) | - |
