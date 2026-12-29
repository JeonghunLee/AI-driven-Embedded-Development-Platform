# PL-NoBoard-CI-CT-MULTI-Check-001

Builds a small C library, a ring buffer as for a UART, and checks it with the tools of Linux: size, unit test,
memory errors, thread errors, and coverage. **An example for the CI of your own C code**: copy the folder and replace `src`.

It needs `gcc`, `make`, and `valgrind`, but no board.

Ask the AI agent to run `PL-NoBoard-CI-CT-MULTI-Check-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-NoBoard-CI-CT-MULTI-Check-001
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | Builds the library and its test | - |
| `size` | Fails if the program is larger than allowed | - |
| `unit` | The unit test | - |
| `memory` | Leaks, and access outside the memory (memcheck) | - |
| `threads` | Two threads that use the same data without a lock (helgrind) | - |
| `coverage` | At least 90% of the lines were run by the test | - |
