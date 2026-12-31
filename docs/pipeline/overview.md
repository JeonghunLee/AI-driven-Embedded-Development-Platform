# CI/CD/CT Pipeline

<br/>

!!! abstract "CI/CD/CT Pipeline"
    From the source to a tested board, in three stages: **CI** builds, **CD** brings the build onto the board, and **CT** tests it there.
    [CI](ci-cd-ct.md#continuous-integration-ci) · [CD](ci-cd-ct.md#continuous-deployment-cd) · [CT](ci-cd-ct.md#continuous-testing-ct) · [Pipeline Runner](../tools/pipeline-runner.md) · [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md)

```mermaid
flowchart LR
    subgraph REQ["REQUEST: one of these"]
        RA["AI Agent <br/> through SSH"]
        RG["GitHub Issue <br/> label test:start"]
        RP["Command, comes last <br/> lnxdev-cli run, cron"]
    end
    RA & RG & RP --> MAIN["MAIN MCP <br/> registers the job, <br/> gives its channels <br/> phase: busy"]
    MAIN -.- SUB["Sub MCPs <br/> left out here"]
    MAIN ==>|start| CI
    SRC["Source"] --> CI
    subgraph PIPE["PIPELINE_ID: any combination"]
        CI["CI_ID <br/> build and verify"]
        CI -->|build| CD["CD_ID <br/> deploy and flash"]
        CD -->|running <br/> board| CT["CT_ID <br/> test the board, <br/> once or many times"]
    end
    CT -->|results| REP["REPORT <br/> RUN_ID"]
    REP -->|result| MAIN

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef skip fill:none,stroke:#868e96,stroke-dasharray:5 5
    class SUB skip
    class SRC,RA,RG,RP entry
    class CI,CD,CT build
    class MAIN focus
    class REP result
    style PIPE fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
    style REQ fill:#1c7ed611,stroke:#1c7ed6,stroke-width:2px
```

!!! info "Who asks: always through the Main MCP"
    | Request from | How it reaches the Main MCP | Example |
    |---|---|---|
    | **AI Agent** | Through SSH, with an MCP tool | `lock_device("BD-ESP32", ...)`, then `run_pipeline("PL-ESP32-CI-CD-CT-MULTI-Debug-001")`. `delegate_work` locks the board itself |
    | **GitHub Issue** | The program `lnxdev-mcp-issues` on the server brings the request, see [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md) | Labels `PIPELINE_ID:PL-ESP32-CI-CD-CT-MULTI-Debug-001` and `test:start` |
    | **Pipeline command** | You in a terminal, or cron, through the CLI MCP. **Not recommended**: it [comes last](../tools/device-locks.md#commands-come-last) | `lnxdev-cli run PL-ESP32-CI-CD-CT-MULTI-Debug-001` |

    The **Main MCP** registers each job with its `RUN_ID`, gives a board to only one job at a time, and knows the results of all of them. The Sub MCPs are left out in the picture: a pipeline runs its steps itself.

!!! info "How to read the picture"
    | Stage | Question | Ends with |
    |---|---|---|
    | **[CI](ci-cd-ct.md#continuous-integration-ci)**, Continuous Integration | Does the source build, and is the result sound? | A build |
    | **[CD](ci-cd-ct.md#continuous-deployment-cd)**, Continuous Deployment | Is exactly this build on the board, and does it start? | A running board |
    | **[CT](ci-cd-ct.md#continuous-testing-ct)**, Continuous Testing | Does the board do what it should, also after 100 runs? | Results of tests |

## IDs of a Pipeline

<br/>

| ID | Stage | Example |
|---|---|---|
| **CI_ID** | Build and verify one source, and keep the build | `CI-ESP32-001` |
| **CD_ID** | Bring this build onto one board | `CD-ESP32-001` |
| **CT_ID** | Check one function, once or many times | `CT-UART-001` |
| **PIPELINE_ID** | Several of them in a fixed order | `PL-ESP32-CI-CD-CT-MULTI-Debug-001` |

Every other ID, how the names are built, and where each result is kept: **[ID Structure](../id-structure.md)**.

### Combine Them

A `PIPELINE_ID` contains what you want:

| You want | In the pipeline |
|---|---|
| **Everything** | `CI_ID`, then `CD_ID`, then `CT_ID` |
| **Only CI and CD** | `CI_ID`, then `CD_ID` |
| **Test a board that is ready** | Only `CT_ID`, several of them |
| **Flash again, then test** | `CD_ID`, then `CT_ID` |

!!! info "Script options: what the script says"
    | Option | Meaning |
    |---|---|
    | `--ci CI-ESP32-001` | All steps of this `CI_ID`, then the build is kept |
    | `--cd CD-ESP32-001` | The build of **this run**; without CI in the script, the newest one that has passed |
    | `--test "..."` | One `CT_ID` or `DV_ID`, several with commas, or a group with `*` |
    | `--mode hil` | Tests with the real board. Default: `mock`, or what `--fixture-mode` says. If the two differ, the step fails |

!!! note "Pipeline: one ID alone needs no pipeline"
    A pipeline connects at least two steps. One ID runs by itself, also many times:

    | ID | MCP tool of the AI agent | Command |
    |---|---|---|
    | All | `get_pipelines`, `get_test_list` | `lnxdev-cli list` |
    | `CI_ID` | `build_project("CI-ESP32-001")` | `lnxdev-cli run CI-ESP32-001` |
    | `CD_ID` | `run_pipeline("CD-ESP32-001")` | `lnxdev-cli run CD-ESP32-001` |
    | `CT_ID` | `run_test("CT-UART-001")` | `lnxdev-cli run CT-UART-001` |

The script of a pipeline names them instead of the single commands:

```bash
# PL-ESP32-CI-CD-CT-MULTI-Check-001.sh, with device = "BD-ESP32" in its .toml
step build --ci CI-ESP32-001
step flash --cd CD-ESP32-001
step test  --test "CT-UART-*,CT-JTAG-*"
```

### From CI to CD

??? tip "VS Code Task: Build: BD-Sim_1"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Build: BD-Sim_1`** |
    | **What it does** | Builds `hello.elf` for the virtual board. It keeps no build for CD |
    | **It asks for** | Nothing |
    | **Then you see** | The output of `make` |
    | In a terminal | `lnxdev-cli use hello make -C ~/workspace/target_projects/hello` |

??? tip "VS Code Task: Build: BD-Sim_ESP32"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Build: BD-Sim_ESP32`** |
    | **What it does** | Builds and keeps the firmware of the virtual ESP32 |
    | **It asks for** | Nothing |
    | **Then you see** | `passed`, and the kept build |
    | In a terminal | `lnxdev-cli run CI-ESP32-002 --no-publish` |

??? tip "VS Code Task: Build: BD-ESP32"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Build: BD-ESP32`** |
    | **What it does** | Builds and keeps the firmware of the real ESP32. It does not flash it |
    | **It asks for** | Nothing |
    | **Then you see** | `passed`, and the kept build for `CD-ESP32-001` |
    | In a terminal | `lnxdev-cli run CI-ESP32-001 --no-publish` |

??? tip "VS Code Task: Build: BD-ESP32_S3"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Build: BD-ESP32_S3`** |
    | **What it does** | The same for the real ESP32-S3 |
    | **It asks for** | Nothing |
    | **Then you see** | `passed`, and the kept build for `CD-ESP32S3-001` |
    | In a terminal | `lnxdev-cli run CI-ESP32S3-001 --no-publish` |

!!! note "Kept build name: name of a kept build"
    | Name | Source |
    |---|---|
    | `6a48ae7` | Exactly this commit |
    | `6a48ae7+3f2c` | This commit with changes that are not committed. Files that Git ignores do not count |
    | `build-1a2b3c4d` | Not in Git: a checksum of the kept files |

    Only a build whose steps have **all passed** is kept. A new build of the same commit replaces the old one. Nothing deletes the others: remove folders that you no longer need.

!!! note "Build ID: without an ID"
    `step build make` and `step flash` still work in a script, but keep no build.

CD needs no source and no toolchain, only the build that CI has kept:

| Part | Meaning |
|---|---|
| `result/BD-ESP32/builds/CI-ESP32-001/6a48ae7/` | The kept build: `CI_ID`, then the commit of the source |
| `CD-ESP32-001` | Deploys the newest build of its `CI_ID` that has passed |
| `CD-ESP32-001@6a48ae7` | Deploys the build of this commit, for example to go back to the one of last week |

## From a Failure to a Patch

<br/>

`CI_ID`, `CD_ID`, `CT_ID`, and `PIPELINE_ID` are work that can be repeated. `BUG_ID` and `PATCH_ID` are **records**: they come from a failure, and each one is made only once.

| ID | What it is | Example |
|---|---|---|
| **BUG_ID** | A problem that has to be fixed: the `CT_ID` that shows it, where in the source, and why | `BG-UART-001` |
| **PATCH_ID** | The change of the target source that fixes this bug | `PT-UART-001` |

```mermaid
flowchart LR
    T["CT_ID <br/> failed"] --> N["AI agent analyzes <br/> the failure"]
    N -->|a problem of <br/> the source| B["BUG_ID <br/> source, root cause"]
    B --> H["AI agent analyzes <br/> the BUG_ID"]
    H --> P["PATCH_ID <br/> recommended fix"]
    P --> A{"YOU <br/> approve?"}
    A -->|no, another way| H
    A -->|yes| C["Change the <br/> target source"]
    C --> V["Same CI_ID, <br/> CD_ID, CT_ID"]
    V -->|failed| N
    V -->|passed| D["Bug closed"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class T entry
    class N,H,B,P,C,V build
    class A focus
    class D result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **AI agent analyzes** | Is it the source at all? A cable that is not plugged in, or a mistake in the test itself, gets no `BUG_ID` |
    | **BUG_ID** | One problem, also if it appears in 30 of 100 runs. It names its `CT_ID`, or several of them |
    | **PATCH_ID** | What the AI agent makes from the `BUG_ID`: a proposal first. The source is changed only after you have approved it, see [Host and Target Management](../host-and-target-management.md) |
    | Same CI_ID, CD_ID, CT_ID | The test that has found the bug must pass now, as often as it was repeated before |
    | Failed again | The root cause was wrong or not complete. The bug stays open and gets another `PATCH_ID` |

### Example: A Bug on a Real Board

!!! success "Real board bug: what this shows"
    A firmware can build and start, and still be wrong. Only CT has found it, and the same test has proven the patch. The virtual ESP32 (`BD-Sim_ESP32`) finds the same mistake without a board.

Tried on 2026-12-27 with a real ESP32 on an ESP-Prog, through UART and JTAG. A mistake was written into a **copy** of its test firmware: the counter leaves out every fourth number.

| Step | ID | Result |
|---|---|---|
| 1. Build and flash the good firmware | `CI-ESP32-001`, `CD-ESP32-001` | Passed |
| 2. Test it | `CT-UART-002`, `CT-UART-003`, `CT-JTAG-*`, `CT-ESP32-*` | 12 tests passed |
| 3. Build and flash the one with the mistake | The same `CI_ID` and `CD_ID` | Passed: it builds and starts, so CI and CD do not see the mistake |
| 4. Test it | `CT-UART-003` | **Failed**: `3, 5, 6, 7, 9, 10`, so 4 and 8 are missing |
| 5. Write down the cause | `BG-UART-001` | `main.c`, line 31: adds 2 instead of 1 |
| 6. Propose the change | `PT-UART-001` | Approved by the user |
| 7. Build, flash, and test again | The same IDs | **Passed**: the patch is `verified`, the bug is `closed` |
| 8. Go back to the first build | `CD-ESP32-001@<build>` | Passed, without building it again |

### What Belongs to Which ID

Each result has an ID, a folder, and a state of its own:

| Result | Of | Where | State |
|---|---|---|---|
| **Test Results** | `CT_ID` | `test-*`, and the page of the job on this site | Works |
| **Debugger Results** | `CT_ID` | `debug-*`: GDB, and the reason of a crash | Works |
| **Profiler Results** | `CT_ID` | `profiling-*` | Works |
| **Logs** | `CI_ID`, `CD_ID`, `CT_ID` | `build-*`, `deploy-*`, `log-*`, with a list of errors and warnings | Works |
| **Source Code References** | **`BUG_ID`** | `bug.md`: file, line, and commit behind the failure | Works |
| **Root Cause Analysis** | **`BUG_ID`** | `bug.md`: why it fails, written by an AI agent | Works |
| **Recommended Fix** | **`PATCH_ID`** | `<PATCH_ID>.md` and `<PATCH_ID>.diff`: the change, its history, and in tables its `BUG_ID`, each `CT_ID` with what it tests and its result before and after, and the analysis | Works |

The files of the first four are in `result/<BOARD_ID>/<RUN_ID>/`, and start with the repetition, such as `run-001-test-CT-UART-001.json`. Bugs and patches do not belong to a single job, so they are next to the jobs of the board: `result/BD-ESP32/bugs/BG-UART-001/`, and on the server `target_projects/patch/<PROJECT>/PT-UART-001.md`. The table `target_projects/patch/PATCHES.md` lists all patches, and the site shows them in [Patch Results](../tests/patch-results.md).

Their states are in [Bug Management](../code-modification/bug-management.md#states) and [Patch Management](../code-modification/patch-management.md#states), and what the server checks in [Verify a Patch](../code-modification/patch-management.md#verify-a-patch).

!!! success "Next"
    Start with [CI](ci-cd-ct.md#continuous-integration-ci), or run the ready pipeline `PL-Sim_1-CI-CD-CT-MULTI-Hello-001` with the [Pipeline Runner](../tools/pipeline-runner.md).
