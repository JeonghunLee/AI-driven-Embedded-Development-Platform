# Result Data Format

<br/>

!!! abstract "Result Data Format"
    What a job writes into `result/`, for programs that read it. People read `report.md` or the [result pages](../tests/index.md).
    [System Specification](overview.md) · [ID Structure](../id-structure.md) · [Folder of a Job](#folder-of-a-job) · [CLI Commands](cli-commands.md)

```mermaid
flowchart LR
    J["result/BOARD_ID/ <br/> RUN_ID/"] --> R["report.json <br/> ALL RUNS"]
    J --> M["report.md <br/> for people"]
    J --> N["run-001-report.json"]
    N --> L["run-001-* <br/> build, deploy, test, check, <br/> debug, profiling, log"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class J entry
    class R,N focus
    class M,L result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **`report.json` of the job** | Numbers of all runs together: how often it failed |
    | **`run-001-report.json`** | Every step of this one run, with its log |
    | **`run-001-*`** | The other files of this run, see [Names of the Files](#names-of-the-files) |

    The checks of a design are in `result/<BOARD_ID>/hw/<HW_ID>/<RUN_ID>/`, with the same files.

## Results of a Job

<br/>

From the whole job down to one test:

### Folder of a Job

<br/>

??? question "Result forms: which forms are there for people?"
    --8<-- "README.md:result-forms"

!!! warning "Published results: what is never published"
    --8<-- "README.md:result-safety"

--8<-- "README.md:result-folder"

### Report of a Job

<br/>

!!! info "Job reports: stopped jobs and older results"
    A run that was stopped is not counted, so its time is only in its own report, `run-00x-report.json`. If the first run is stopped, the job has no `report.json` or `report.md`. Results until v0.15.0 have no total time.

`result/<BOARD_ID>/<RUN_ID>/report.json`:

| Field | Type | Meaning |
|---|---|---|
| `run_id` | Text | The `RUN_ID`: start and name, such as `20260115-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001` |
| `pipeline` | Text | The `PIPELINE_ID`, `CI_ID`, or `CD_ID`; `board-test` for tests alone, whose `CT_ID`s or `DV_ID`s are in `tests` |
| `directory` | Text | Where the commands ran |
| `device` | Text or `null` | The `BOARD_ID` in `target_boards.toml` |
| `board` | Text | `MOCK` or `HIL` with the devices, or `no board` |
| **`environment`** | Object | Where it has run: the server, its system and software, the board, the commit of its source, the equipment, and since v0.25.0 the `Channels`, each with its name. The names are those of the table [Environment](../tests/index.md#format-of-a-result). Results until v0.16.1 do not have it |
| `hw_ids` | List | The design that was checked, or all designs in the board; can be empty |
| `test_id`, `fixture_mode` | Text | What was asked for, such as `CT-UART-*` and `mock`; empty for a pipeline that always runs the same. Results until v0.19.0 do not have them |
| `issue` | Number | `ISSUE_ID` of the GitHub issue that has asked for the job; `null` without one. Results until v0.15.0 do not have it |
| **`started`, `ended`** | Text | Start of the first run and end of the last one, with the time zone, such as `2026-01-15T10:00:00+09:00` |
| **`total_seconds`** | Number | The total time of the job, from `started` to `ended`, with the pauses between the runs |
| **`statistics`** | Table | `runs`, `failed_runs`, `failure_percent`, the range `lowest_percent` to `highest_percent` with 95% confidence, and `failures_by_step` |
| `sec_run_interval` | Number | Pause between two runs |
| `failed_runs` | List | Names of the runs that failed, such as `run-003` |
| `tests` | Table | For each `CT_ID` or `DV_ID`, and each other test in a JUnit file, by its class and name, such as `uart.echo`: `mode`, how often it `passed`, `failed`, and was `skipped`, `seconds` of the last run, and `values` with the smallest, largest, and last number |

### Report of a Run

<br/>

`result/<BOARD_ID>/<RUN_ID>/run-001-report.json`:

| Field | Meaning |
|---|---|
| `run_id`, `pipeline`, `directory`, `folder`, `repetition` | `run_id` is the `RUN_ID` of the whole job; `folder` is its folder |
| **`finished`, `passed`, `stopped`** | The result. After `stopped`, `passed` says nothing |
| **`started`, `ended`, `total_seconds`** | The total time of this run. It is a little more than the sum of its steps, because saving the logs takes time too |
| **`steps`** | One entry for each step, see below |
| `builds` | Each `CI_ID` with the build that it has kept, and each `CD_ID` with the build on the board |

Each entry of `steps`:

| Field | Meaning |
|---|---|
| `stage`, `name` | `build`, `deploy`, `test`, `check`, or `diagnose`, and the name of the step |
| **`status`** | `waiting`, `running`, `passed`, `failed`, or `skipped` |
| `seconds`, `sec_pause_in_run` | How long it took, and the pause before it. Always in seconds: `msec_pause_in_run = 300` is `0.3` here |
| **`failure`** | Why it failed or was skipped |
| `issues` | Errors and warnings of the log: `level`, `line`, `count`, and `text` |
| `log`, `log_end` | Path of the log; its end only for a step that failed |
| `values` | Numbers that have a limit |
| `profile` | The top lines of a profiler |

### Each Step

<br/>

Every step that has run has two files with the same name: `run-001-test-uart.log` is its whole output, and `run-001-test-uart.json` its result.

| Field | Meaning |
|---|---|
| `run_id`, `repetition`, `step` | Which job, which repetition, and which step, such as `test.uart` |
| `status`, `started`, `seconds`, `sec_pause_in_run` | `passed`, `failed`, or `skipped`, and when and how long |
| `failure`, `issues` | Why it has failed, and the errors and warnings of its log |
| `values`, `profile` | Numbers that have a limit, and the top lines of a profiler |
| **`tests`** | Each `CT_ID` or `DV_ID` that this step has run. Each has files of its own, see [Each Test](#each-test) |
| `log` | The name of its log |

The table **Run Steps** of a [published result](../tests/index.md) links both files, and so do the tables of the `CI_ID`s, `CD_ID`s, and `CT_ID`s, and the answer to a GitHub issue. A step without output has a log that says so. The published JSON has the results of the tests inside. The log, `failure`, and `issues` are published only with `publish_details = true`.

!!! note "Test step: a step with the name of a test"
    `run-001-test-CT-UART-001.json` is then the result of the test, and the step has `run-001-test-CT-UART-001.step.json`. Both share the log of the step. A step that never started has no files.

### Each Test

<br/>

Every `CT_ID` and `DV_ID` has two files of its own in each repetition, also when one step runs several of them:

| File | Content |
|---|---|
| **`run-001-test-CT-JTAG-002.log`** | For people: the result, what was tested and with what, each step, the measured values, **what happened**, the **serial log**, what the test has printed, and why it has failed or was skipped |
| **`run-001-test-CT-JTAG-002.json`** | For programs: the same result with `status`, `mode`, `seconds`, `metrics`, `statistics`, and `sub_tests` |

```text
CT-JTAG-002, hil: PASS after 0.539 s, ended 2026-12-28 07:47:17
What it checks: Stop the processor of the target board and let it continue, 5 times
Interfaces: USB-JTAG

--- Steps of the test ---
PASS Stop 1
PASS Continue 1
...

--- Values ---
stops = 5
slowest_stop_ms = 114.7

--- What happened, in seconds since the start of the test ---
    0.412 s  OpenOCD > halt  < done
    0.411 s  HILProcessor.halt()  (103.1 ms)
    0.530 s  step: PASS Stop 1
...

--- Serial log: TX was sent to the board, RX came from it ---
    0.871 s  RX  tick 42
...
```

??? tip "Something takes long: where is the time?"
    | Step | Look at |
    |---|---|
    | **1. Which step?** | `seconds` of each step in `run-001-report.json`, and `sec_pause_in_run`, a pause that is wanted |
    | **2. Which test?** | The first line of `run-001-test-<CT_ID>.log`: `PASS after 0.539 s` |
    | **3. Which action?** | **What happened** in this log: the time of each call is behind it, such as `HILProcessor.halt()  (103.1 ms)` |
    | 4. Was it only waiting? | `lnxdev-cli status`, while it runs: the waiting line names the `RUN_ID` that is in the way |

    A first ESP-IDF build compiles about 1000 files and takes more than a minute. The next one compiles only what has changed.

??? note "Test results: what is not in it"
    What the Wi-Fi sniffer and Wireshark have received, because it has addresses of other devices: only the number of bytes. Serial numbers of instruments are hidden. When a program of its own uses the port, such as the C program of `CT-TOOL-MEMCHECK-001`, the bytes are not seen.

| Part | What it shows |
|---|---|
| **What a tool has found** | The complete analysis of a Linux tool, such as `--- What strace has found ---`. Only tests with [such a tool](../test-framework/profilers.md#tests-and-their-logs) have it |
| **What happened** | Each call of an interface, instrument, or tool with its answer and its time, the commands to OpenOCD, and the programs that were started. A long list keeps its first and its last 300 lines |
| **Serial log** | Everything that went through the serial port: text as text, other bytes as hexadecimal numbers. A test through JTAG listens to the UART meanwhile. If the board has printed nothing, the log says so |

!!! abstract "JSON is the summary, the log has the details"
    | Question | Where |
    |---|---|
    | **Passed or failed, how long, which values?** | `.json`, and `report.json` for all repetitions |
    | **Why, and in which order?** | `.log`: each action with its time, and what the board has printed |

    With `result_dir`, the server deletes no results by itself, so a run can still be analyzed later: `get_job_log` finds it by its `RUN_ID`.

A [published result](../tests/index.md) links both next to the `CT_ID`: in the table **CT Results (All)**, in **CT Details**, and in the list of the [CT Results](../tests/ct-results.md). Tests of other programs, which come from a JUnit file, have only the files of their step.

### Names of the Files

<br/>

The folder of a job has **only files**. The name of each file of a repetition is `<repetition>-<kind>-<name>`, so files that belong together are next to each other:

| Kind | Content | Example |
|---|---|---|
| `build-` | Output of a build step | `run-001-build-CI-ESP32-001.build.log` |
| `deploy-` | Output of deploying and flashing | `run-001-deploy-CD-ESP32-001.flash.log` |
| **The same name with `.json`** | Next to the log of **each step**: its result, see [Each Step](#each-step) | `run-001-build-CI-ESP32-001.build.json` |
| **`test-`** | Result of each `CT_ID` or `DV_ID`, its pictures and waveforms, and the output of a test step | `run-001-test-CT-UART-001.log`, `run-001-test-CT-UART-001.json`, `run-001-test-CT-DIGILENT-004-1.vcd` |
| `check-` | Output of a check at the end | `run-001-check-boot.log` |
| `debug-` | GDB, and the reason of a crash | `run-001-debug-crash.log` |
| `profiling-` | Output of a profiler | `run-001-profiling-speed.log` |
| `source-` | [Which source was built](../code-modification/patch-management.md#source-in-a-build): commit, patches, and changes that are not committed. Never published | `run-001-source-CI-HELLO-001.json`, `run-001-source-CI-HELLO-001.diff` |
| `<PIPELINE_ID>.sh`, without a repetition | The script of the pipeline as it was at the start | `PL-Sim_1-CI-CD-CT-MULTI-Hello-001.sh` |
| `log-` | UART, Docker, kernel, and the script itself. **`log-uart.log` has the whole run**: also what the tests have read while they had the serial port, each below the name of its test | `run-001-log-uart.log`, `run-001-log-docker.log`, `run-001-log-dmesg.log`, `run-001-log-proc-sys.log`, `run-001-log-script.log` |

!!! info "Repeated job files: many repetitions"
    A job with 500 repetitions has about 3000 files. Start with `report.md`: it names the failed repetitions and links to their logs.
    Until v0.14.1, each repetition had its own folder `run-001/` with `build/`, `deploy/`, `test/`, `debug/`, `profiling/`, and `logs/`. These older results stay as they are.

```bash
ls ~/workspace/result/<BOARD_ID>/<RUN_ID>/run-*-test-CT-UART-001.json      # one test in all repetitions
ls ~/workspace/result/<BOARD_ID>/<RUN_ID>/run-037-*                        # everything of one repetition
```

## Other Records

<br/>

They are kept apart from the jobs:

### Record of a Build

<br/>

`result/<BOARD_ID>/builds/<CI_ID>/<commit>/build.json`:

| Field | Meaning |
|---|---|
| `ci_id`, `source`, `built`, `run_id` | Which `CI_ID`, commit, time, and job |
| `firmware`, `sha256` | The file that CD flashes, and the checksum of all kept files |
| `environment` | `toolchain`, the versions of `programs`, and `variables`, see [Environment of a CI_ID](../pipeline/ci-cd-ct.md#environment-of-a-ci_id) |

Next to it are `source.json` and `source.diff`: which [source](../code-modification/patch-management.md#source-in-a-build) was built.

### Records of Bugs and Patches

<br/>

!!! info "Old bug records: older results"
    Until v0.14.1, the files called the `RUN_ID` `job_id`, and a patch had `failed_job` and `verified_job`. The server and this site still read these files, and show the new names.

!!! warning "Bug and patch records: only read these files"
    The server writes them and compares them with the jobs. A file that was changed by hand makes the record wrong. See [Bug Management](../code-modification/bug-management.md) and [Patch Management](../code-modification/patch-management.md).

!!! danger "Result paths: paths are internal"
    `directory`, `folder`, and `log` contain the account name of the server. Results on the [DB Branch](../tests/index.md#server-and-db-branch) are published without them; do not put a `report.json` into an issue.

| File | Fields |
|---|---|
| `result/<BOARD_ID>/bugs/<BUG_ID>/bug.json` | `bug_id`, `state`, `title`, `test_ids`, `mode`, `run_id`, `failed`, `runs`, `root_cause`, `references`, `commit`, `issue`, `found_by`, `found`, `patches`, `runs_of`: how often each test ran in this job, and `project`: its folder in `target_projects`, empty in results until v0.20.0 |
| `result/<BOARD_ID>/patches/<PATCH_ID>/patch.json` | `patch_id`, `bug_id`, `state`, `summary`, `diff`, `proposed_by`, `history`, `approved`, `approved_in` (`issue`, `terminal`, or `auto`), `asked` (when the owner was asked in the issue), `shown_in` (the issue that the server has opened for it), `told` (the state that the issue shows), `followed` (when the server could not verify it by itself), `verified_run`, `jobs`: each `run_id` in which the server has built or tested it, and why (`tested`, `merged`), `merged_into` (the branch, after the merge), `merge_commit`, `merged_in` (`issue` or `terminal`), `merge_asked` (when the owner was asked about the merge), `commit`, `tested` (the build that has passed), and a copy of the bug: `bug`, `mode`, `tests`, `root_cause`, `references`, `issue`, `failed_run`, `project` |

!!! success "Next"
    See real results in [Execution Results](../tests/index.md).
