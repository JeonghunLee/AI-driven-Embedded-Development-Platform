---
name: make-pipeline
description: "How to make or change a pipeline of the Linux development server in mcp/pipeline_runner, always in the same format: the folder PL-<name> with PL-<name>.toml, PL-<name>.sh, and README.md. Use it for a new pipeline, and for its steps, IDs, or README."
---

# Make a Pipeline

A pipeline has **at least two steps**, one after another. One test, also repeated, is not a pipeline: use `run_test`.
Every kind of `step` is in [`README.md`](README.md#steps) of this folder.

## Steps

1. **Look for a similar pipeline**, with `get_pipelines` or `lnxdev-cli list`, and copy its form:

   | You want | Start from |
   | :--- | :--- |
   | Build, flash, and test on a virtual board | `PL-hello` |
   | The same on a real board, everything with an ID | `PL-ESP32-Full` |
   | Check a program without a board | `PL-C-Check` |
   | Check a design, such as a PCB | `PL-PCB-Check` |

2. **Make the folder `PL-<name>`** with the three files below. The folder, the TOML file, and the script have the same name.
   On a server, work in `~/workspace/mcp/pipeline_runner/`; a pipeline for all servers belongs into the repository.
3. **Use IDs** where there are some: `CI_ID` and `CD_ID` from `ci_cd_ids.toml`, `CT_ID` and `DV_ID` from `mcp/pytest`, and the `HW_ID` of a design from `hw_ids.toml`. Never invent one, and never change an old `HW_ID`: add the next number. A new `CI_ID` whose steps write only into one folder names it as `build_folder`: then other `CI_ID`s of the same source are built at the same time. Without it, the whole source is reserved.
4. **Check it:** `lnxdev-cli list` shows it, or why it cannot run. In the repository also run `python scripts/check_docs.py`.
5. **Run it once** with `run_pipeline` or `delegate_work`. **For a real board, ask the user before.**

## The three files

`PL-A.toml` has only settings. Leave out what is not needed:

```toml
# Settings of the pipeline "PL-A". Its steps are in PL-A.sh.
device = "BD-A"                           # its BOARD_ID, a name of target_boards.toml; "NoBoard" without a board. Every pipeline has one
directory = "{target_projects}/<PROJECT>" # where the script starts
firmware = "build/app.elf"                # for "step flash" without an ID, and for GDB
timeout_seconds = 600                     # limit of one run
```

`PL-A.sh` has only steps, in the order CI, CD, CT:

```bash
# Steps of the pipeline "PL-A", from top to bottom. Its settings are in PL-A.toml.

# CI
step build --ci CI-A-001

# CD
step flash --cd CD-A-001

# CT
step boot --expect "ready" --timeout 30
step uart --mode hil --test "CT-UART-002"
```

`README.md` has exactly these parts:

````markdown
# PL-A

What it does, in one or two sentences. What it needs: programs, board, instruments.

**It deletes the firmware on the board.** Ask the user before every run.

Ask the AI agent to run `PL-A`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-A --approved
```

## Steps

Board: `BD-A` (real board, needs approval). One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `build` | CI: builds the firmware and keeps it | `CI-A-001` |
| `flash` | CD: writes this build to the board | `CD-A-001` |
| `boot` | CT: the firmware starts | - |
| `uart` | CT: the UART | `CT-UART-002` |
````

Without a real board, leave out the bold line and `--approved`, and write `Board: none.` or
`` Board: `BD-Sim-1` (virtual board). `` instead.

## Rules

- The names of the steps are short, in small letters, and the same in the script and in the table of the README, in the same order.
- Every step does its work with `step`; only then it has a result and a log. `on_failure` only measures and reads.
- No password, address, or serial number in the files. No path of one computer: use `{target_projects}`, `{mcp}`, and `$MCP_DIR`.
- **In the repository**, also add the pipeline to the table in `docs/tools/pipeline-runner.md`, and to `.github/ISSUE_TEMPLATE/pl_request.yml` if an
  issue may start it.
