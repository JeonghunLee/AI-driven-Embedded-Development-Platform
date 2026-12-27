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

## All IDs

<br/>

Each kind of work, and each result of it, has an ID of its own:

| ID | Definition | Used for | Example |
|---|---|---|---|
| **ISSUE_ID** | Number of a [GitHub issue](../tools/repeat-tests.md) | **Ask** for a run from outside, and get the answer in the same place | `#12` |
| **CI_ID** | Steps that build and verify one source | **Build**, find mistakes without a board, and keep the build for CD | `CI-ESP32-001` |
| **CD_ID** | One board, and the `CI_ID` whose build it gets | **Deploy and flash**, also an older build to go back | `CD-ESP32-001` |
| **TEST_ID** | One test with [pytest](../pytest_framework.md), or a group of them | **Check** one function of the board, once or many times | `CT-UART-001` |
| **PIPELINE_ID** | A list of steps in a fixed order: CI, CD, tests, or only tests | **Run everything** with one command | `Board-ESP32` |
| **BUG_ID** | A problem that has to be fixed. It is written **after the analysis** of a failed `TEST_ID` | **Keep** what fails, where in the source, and why, until it is fixed | `BUG-UART-001` |
| **PATCH_ID** | One change of the target source for a `BUG_ID` | **Fix** the bug: propose, approve, and prove the change | `PATCH-UART-001` |
| **PCB_ID** | One **version** of a circuit board design. A better board gets the next number | **Improve** a board step by step, and compare the results of its versions | `PCB-AM62A7-001` |

Two more names say where a result is kept:

| Name | Definition | Example |
|---|---|---|
| **BOARD_ID** | The name of a real or virtual board in `devices.toml`. Everything that its jobs share is in its folder: builds, bugs, patches, reports, and captures | `Board-ESP32` |
| **JOB_ID** | One execution: its time, and what ran. The server gives it | `20260115-100000-hello` |

```mermaid
flowchart LR
    I["ISSUE_ID"] -->|asks for| P["PIPELINE_ID"]
    P --> CI["CI_ID"]
    P --> CD["CD_ID"]
    P --> T["TEST_ID"]
    CI -->|build| CD
    T -->|failed, <br/> analyzed| B["BUG_ID"]
    B --> F["PATCH_ID"]
    F -->|build and <br/> test again| P

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class I entry
    class CI,CD,T build
    class P,B,F focus
```

!!! info "How to read the picture"
    | From | To | Why |
    |---|---|---|
    | ISSUE_ID | PIPELINE_ID | An issue can also ask for only one `CI_ID`, `CD_ID`, or `TEST_ID` |
    | CI_ID | CD_ID | CD takes exactly the build that CI has kept |
    | **TEST_ID** | **BUG_ID** | A bug always names the test that shows it. Without this test, nobody can prove that it is fixed |
    | **BUG_ID** | **PATCH_ID** | A bug can need several patches, and a patch belongs to one bug |
    | PATCH_ID | PIPELINE_ID | The same test must pass now |

### Use Them

| ID | Defined in | Run it | Label of an issue | Results |
|---|---|---|---|---|
| **ISSUE_ID** | GitHub gives the number | The label `test:repeat` starts what the issue asks for | - | A comment in the issue |
| **CI_ID** | `mcp/pipeline_runner/ci_cd_ids.toml` | `lnxdev-pipeline run CI-HELLO-001` | `ci:` | `result/<BOARD_ID>/builds/` |
| **CD_ID** | The same file | `lnxdev-pipeline run CD-HELLO-001` | `cd:` | On the board |
| **TEST_ID** | The marker of a test in `mcp/pytest/` | `lnxdev-board-test run CT-UART-001` | `id:` | [Pytest Results](../tests/pytest-results.md) |
| **PIPELINE_ID** | The folder in `mcp/pipeline_runner/` | `lnxdev-pipeline run hello` | `pipeline:` | [Pipeline Results](../tests/pipeline-results.md) |
| **PCB_ID** | `mcp/pipeline_runner/pcb_ids.toml` | With its tests: `lnxdev-board-test run "CT-PCB-*"`, or `lnxdev-pipeline run PCB-Check` | - | `result/pcb/<PCB_ID>/` |
| **BUG_ID** | Written after the analysis of a failed `TEST_ID` | `report_bug`, `get_bugs` | - | `result/<BOARD_ID>/bugs/`; the answer to an issue names it |
| **PATCH_ID** | Written for a `BUG_ID` | `propose_patch`, `update_patch` | - | `project-main/patches/`, and [Patch Results](../tests/patch-results.md) |

!!! info "How a name is built"
    | Part | In `CI-ESP32-001` | Meaning |
    |---|---|---|
    | **Kind** | `CI` | `CI`, `CD`, `CT` for a `TEST_ID`, `BUG`, `PATCH`, or `PCB` |
    | **Group** | `ESP32` | The board or the function, such as `UART` |
    | **Number** | `001` | Always three digits. For a `PCB_ID` it is the version |

    Two are different: a `PIPELINE_ID` is the name of its folder, such as `Board-ESP32` or `hello`, and an `ISSUE_ID` is the number that GitHub gives, such as `#12`.

!!! question "ISSUE_ID or BUG_ID"
    | | **ISSUE_ID** | **BUG_ID** |
    |---|---|---|
    | **Is** | A **request** or a question | A **problem to fix**, whose cause is known |
    | **Comes** | Before the run | After a failed test and its analysis |
    | **Without the other** | All tests of the issue passed: there is no bug | An agent found the bug without an issue |

    If both exist, each one names the other.

!!! question "Why an ID for each"
    | Reason | Example |
    |---|---|
    | **Each one can run alone** | Only build, or only flash the board again |
    | **Each one can be used again** | One `CI_ID` for several boards, one `TEST_ID` in several pipelines |
    | **A failure says where it belongs** | `CI-ESP32-001` failed: the source. `CD-ESP32-001` failed: the connection to the board |

!!! question "Why TEST_ID, and not CT_ID"
    CI and CD are **one job** each: build this source, flash this board. CT is **divided into many small tests**, and each one has its own ID:

    | Divided by | Example |
    |---|---|
    | **Function** | `CT-UART-*`, `CT-JTAG-*`, `CT-NETWORK-*`, `CT-PROFILE-*` |
    | **Single check** | `CT-UART-001`, `CT-UART-002`, ... |
    | **With or without hardware** | The same `TEST_ID` as `mock` or `hil` |

    So a failure names the exact check, only this one is repeated, and one `TEST_ID` fits into several pipelines. `CT` is the stage, and `TEST_ID` is a single test in it.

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
