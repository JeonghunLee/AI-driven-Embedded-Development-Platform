# CI/CD/CT Pipeline

<br/>

!!! abstract "CI/CD/CT Pipeline"
    From the source to a tested board, in three stages: **CI** builds, **CD** brings the build onto the board, and **CT** tests it there.
    [CI](ci.md) · [CD](cd.md) · [CT](ct.md) · [Pipeline Runner](../tools/pipeline.md) · [GitHub Issue-driven Workflow](../tools/repeat-tests.md)

```mermaid
flowchart LR
    SRC["Source"] --> CI
    subgraph PIPE["PIPELINE_ID: any combination"]
        CI["CI_ID <br/> build and verify"]
        CI -->|build| CD["CD_ID <br/> deploy and flash"]
        CD -->|running <br/> board| CT["TEST_ID <br/> test the board, <br/> once or many times"]
    end
    CT -->|results| REP["REPORT"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class SRC entry
    class CI,CD build
    class CT focus
    class REP result
    style PIPE fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | Stage | Question | Ends with |
    |---|---|---|
    | **[CI](ci.md)**, Continuous Integration | Does the source build, and is the result sound? | A build |
    | **[CD](cd.md)**, Continuous Deployment | Is exactly this build on the board, and does it start? | A running board |
    | **[CT](ct.md)**, Continuous Testing | Does the board do what it should, also after 100 runs? | Results of tests |

## IDs of a Pipeline

<br/>

| ID | Stage | Example |
|---|---|---|
| **CI_ID** | Build and verify one source, and keep the build | `CI-ESP32-001` |
| **CD_ID** | Bring this build onto one board | `CD-ESP32-001` |
| **TEST_ID** | Check one function, once or many times | `CT-UART-001` |
| **PIPELINE_ID** | Several of them in a fixed order | `Board-ESP32` |

Every other ID, how the names are built, and where each result is kept: **[ID Structure](../ids.md)**.

### Combine Them

A `PIPELINE_ID` contains what you want:

| You want | In the pipeline |
|---|---|
| **Everything** | `CI_ID`, then `CD_ID`, then `TEST_ID` |
| **Only CI and CD** | `CI_ID`, then `CD_ID` |
| **Test a board that is ready** | Only `TEST_ID`, several of them |
| **Flash again, then test** | `CD_ID`, then `TEST_ID` |

The script of a pipeline names them instead of the single commands:

```bash
# my-board/my-board.sh, with device = "Board-ESP32" in my-board.toml
step build --ci CI-ESP32-001
step flash --cd CD-ESP32-001
step test  --test "CT-UART-*,CT-JTAG-*"
```

!!! info "What the script says"
    | Option | Meaning |
    |---|---|
    | `--ci CI-ESP32-001` | All steps of this `CI_ID`, then the build is kept |
    | `--cd CD-ESP32-001` | The build of **this run**; without CI in the script, the newest one that has passed |
    | `--test "..."` | One `TEST_ID`, several with commas, or a group with `*` |
    | `--mode hil` | Tests with the real board. Default: `mock`, or what `--fixture-mode` says |

!!! note "One ID alone needs no pipeline"
    A pipeline connects at least two steps. One ID runs by itself, also many times:

    ```bash
    lnxdev-pipeline list                    # shows every CI_ID and CD_ID
    lnxdev-pipeline run CI-ESP32-001
    lnxdev-pipeline run CD-ESP32-001        # a real board asks you first
    lnxdev-board-test run CT-UART-001
    ```

### From CI to CD

CD needs no source and no toolchain, only the build that CI has kept:

| Part | Meaning |
|---|---|
| `result/Board-ESP32/builds/CI-ESP32-001/6a48ae7/` | The kept build: `CI_ID`, then the commit of the source |
| `CD-ESP32-001` | Deploys the newest build of its `CI_ID` that has passed |
| `CD-ESP32-001@6a48ae7` | Deploys the build of this commit, for example to go back to the one of last week |

!!! note "Name of a kept build"
    | Name | Source |
    |---|---|
    | `6a48ae7` | Exactly this commit |
    | `6a48ae7+3f2c` | This commit with changes that are not committed. Files that Git ignores do not count |
    | `build-1a2b3c4d` | Not in Git: a checksum of the kept files |

    Only a build whose steps have **all passed** is kept. Nothing deletes old builds: remove folders that you no longer need.

!!! note "Without an ID"
    `step build make` and `step flash` still work in a script, but keep no build.

## From a Failure to a Patch

<br/>

`CI_ID`, `CD_ID`, `TEST_ID`, and `PIPELINE_ID` are work that can be repeated. `BUG_ID` and `PATCH_ID` are **records**: they come from a failure, and each one is made only once.

| ID | What it is | Example |
|---|---|---|
| **BUG_ID** | A problem that has to be fixed: the `TEST_ID` that shows it, where in the source, and why | `BUG-UART-001` |
| **PATCH_ID** | The change of the target source that fixes this bug | `PATCH-UART-001` |

```mermaid
flowchart LR
    T["TEST_ID <br/> failed"] --> N["AI agent <br/> analyzes"]
    N -->|a problem of <br/> the source| B["BUG_ID <br/> source, root cause"]
    B --> P["PATCH_ID <br/> recommended fix"]
    P --> A{"You <br/> approve?"}
    A -->|no| P
    A -->|yes| C["Change the <br/> target source"]
    C --> V["Same CI_ID, <br/> CD_ID, TEST_ID"]
    V -->|failed| N
    V -->|passed| D["Bug closed"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class T entry
    class N,A,C,V build
    class B,P focus
    class D result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **AI agent analyzes** | Is it the source at all? A cable that is not plugged in, or a mistake in the test itself, gets no `BUG_ID` |
    | **BUG_ID** | One problem, also if it appears in 30 of 100 runs. It names its `TEST_ID`, or several of them |
    | **PATCH_ID** | A proposal first. The source is changed only after you have approved it, see [Code Modification](../code-modification.md) |
    | Same CI_ID, CD_ID, TEST_ID | The test that has found the bug must pass now, as often as it was repeated before |
    | Failed again | The root cause was wrong or not complete. The bug stays open and gets another `PATCH_ID` |

### Example: A Bug on a Real Board

Tried on 2026-12-27 with a real ESP32 on an ESP-Prog, through UART and JTAG. A mistake was written into a **copy** of its test firmware: the counter leaves out every fourth number.

| Step | ID | Result |
|---|---|---|
| 1. Build and flash the good firmware | `CI-ESP32-001`, `CD-ESP32-001` | Passed |
| 2. Test it | `CT-UART-002`, `CT-UART-003`, `CT-JTAG-*`, `CT-ESP32-*` | 12 tests passed |
| 3. Build and flash the one with the mistake | The same `CI_ID` and `CD_ID` | Passed: it builds and starts, so CI and CD do not see the mistake |
| 4. Test it | `CT-UART-003` | **Failed**: `3, 5, 6, 7, 9, 10`, so 4 and 8 are missing |
| 5. Write down the cause | `BUG-UART-001` | `main.c`, line 31: adds 2 instead of 1 |
| 6. Propose the change | `PATCH-UART-001` | Approved by the user |
| 7. Build, flash, and test again | The same IDs | **Passed**: the patch is `verified`, the bug is `closed` |
| 8. Go back to the first build | `CD-ESP32-001@<build>` | Passed, without building it again |

!!! success "What this shows"
    A firmware can build and start, and still be wrong. Only CT has found it, and the same test has proven the patch. The virtual ESP32 (`Sim-ESP32`) finds the same mistake without a board.

### What Belongs to Which ID

| Result | Of | Where | State |
|---|---|---|---|
| **Test Results** | `TEST_ID` | `test/`, and the page of the job on this site | Works |
| **Debugger Results** | `TEST_ID` | `debug/`: GDB, and the reason of a crash | Works |
| **Profiler Results** | `TEST_ID` | `profiling/` | Works |
| **Logs** | `CI_ID`, `CD_ID`, `TEST_ID` | `build/`, `deploy/`, `logs/`, with a list of errors and warnings | Works |
| **Source Code References** | **`BUG_ID`** | `bug.md`: file, line, and commit behind the failure | Works |
| **Root Cause Analysis** | **`BUG_ID`** | `bug.md`: why it fails, written by an AI agent | Works |
| **Recommended Fix** | **`PATCH_ID`** | `patch.md` and `patch.diff`: the change, its history, and in tables its `BUG_ID`, each `TEST_ID` with what it tests and its result before and after, and the analysis | Works |

The folders of the first four are in `result/<BOARD_ID>/<JOB_ID>/run-001/`. Bugs and patches do not belong to a single job, so they are next to the jobs of the board: `result/Board-ESP32/bugs/BUG-UART-001/`, and in your project `patches/PATCH-UART-001/`. The table `patches/PATCHES.md` lists all patches, and the site shows them in [Patch Results](../tests/patch-results.md).

| State of a bug | Meaning |
|---|---|
| **open** | Analyzed, and has to be fixed |
| **closed** | A patch has passed the `TEST_ID` of the bug |

| State of a patch | Meaning |
|---|---|
| **proposed** | Waits for your approval |
| **approved** | The source is being changed |
| **verified** | Has passed CI, CD, and CT |
| **rejected** | Not approved, or it has not helped. It stays, so that nobody tries it again |

### What the Server Checks

An AI agent writes these records with the [MCP tools](../tools/overview.md) `report_bug`, `propose_patch`, and `update_patch`. The server compares them with the results:

| The agent says | The server accepts it only if |
|---|---|
| **There is a bug** | The `TEST_ID` has really failed in this job, and a root cause and a place in the source are given |
| **It is a new bug** | No open bug has the same test and the same place |
| **The patch is approved** | It was proposed before. **The server cannot see your approval**: the agent must ask you |
| **The patch is verified** | A job **after** the approval has passed the same tests, in the same mode, and at least as often as before |

!!! example "Why as often as before"
    A test failed in 3 of 100 runs. After the patch it passes once: this proves nothing, because it passed 97 times before as well. So 100 runs are needed.

!!! question "Why are they not a part of the PIPELINE_ID"
    A pipeline runs by itself, and a patch needs your approval. So a pipeline ends with the results, and an agent analyzes them. The patch comes after it, and the same pipeline then runs again.

!!! note "A build that fails has no BUG_ID"
    The compiler already names the file and the line, and nothing reaches the board. So it is corrected at once, as a part of the change that has caused it.

!!! success "Next"
    Start with [CI](ci.md), or run the ready pipeline `hello` with the [Pipeline Runner](../tools/pipeline.md).
