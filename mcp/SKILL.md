---
name: use-mcp
description: "How to use the MCP server lnxdev: which tool for a build, flash, test, log, measurement, or debugging, and how to lock a board. Use it before you work with a board, an instrument, or a pipeline."
---

# Use the MCP Server

| You want to | Tool |
| :--- | :--- |
| See what is free, and what has an error | `get_mcp_status` |
| See why a job waits, and when it starts | `get_mcp_status`, first entry `Main MCP`: `queue` has the `run_id`, `ids`, `channels`, `waits_for`, and `starts_in_seconds` of each job |
| See whether Docker runs, and who builds in it | `get_docker_status` |
| Build, flash, and test in known steps | `get_pipelines`, then `delegate_work` or `run_pipeline`. One with an `error` cannot start now: it names the missing channel or compiler. Two without a common one in `channels`, and without the same `CI_ID` or build folder, run at the same time. CI has no channel, and CD needs those of its board. The ID itself is reserved too, so the same one never runs twice at the same time |
| Run one test, also repeated | `get_test_list`, then `run_test`. **Every CT has a `BOARD_ID`**: with `hil`, give one of its `boards` as `board`, such as `board="BD-ESP32"`. Without it, it is `NoBoard`: `mock`, or instruments that are connected to no board. A `DV_ID` or `HW_ID` has none |
| Only build | `build_project` |
| Read the result and the logs | `get_job_results` for the latest jobs, `get_job_log` with a `run_id` |
| Find out why a board fails | `get_kernel_log`, `get_kernel_state`, `read_uart_log`, `get_crash_dump`, then `run_gdb` |
| See which source is in a build | `get_source_changes` |
| Measure | `measure_voltage`, `capture_waveform`, `capture_logic` |
| Record a bug and its fix | `get_bugs`, `report_bug`, `propose_patch`; after the approval the server applies and tests it; only with `"auto"` or Yocto: `apply_patch`, then `update_patch` |
| Give away easy work | `ask_local_llm`, `collect_logs`; the report: `get_local_llm_report` |
| Check a design (PCB, FPGA) | `run_test` with its `HW_ID`: all its `DV_ID`s run. It is simulation, without a board |

Rules:

- These are the most important ones. Your client lists all tools with their parameters.
- **Ask the user before** you flash, reset, write to, debug, profile, or power a real board. `mock` and virtual boards need no approval.
- `delegate_work`, `collect_logs`, and `run_test` lock their devices themselves. **Before `run_pipeline` with a board, and before work by hand:** `lock_device(device, purpose)`, with a timeout for the whole run, and always `unlock_device` afterwards, also after `stop_pipeline`.
- A `PIPELINE_ID` says what it does: `PL-ESP32_S3-CI-CD-CT-MULTI-Full-001` runs on `BD-ESP32_S3`, builds (`CI`), flashes (`CD`), and tests (`CT`) with several kinds of tests (`MULTI`). One without `CD` never flashes a board, but its tests can reset it. `_` is part of a name, and `-` separates the parts.
- Read the report first, and a log only where the report points.
- To make something new, read the skill of its folder: `configs/`, `pipeline_runner/`, or `pytest/`.
