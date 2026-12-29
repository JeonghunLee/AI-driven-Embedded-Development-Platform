# Patch Verification

<br/>

!!! abstract "Patch Verification"
    Two questions before a change counts: **did you agree to it** (or allow it with `auto`), and **do the tests prove it**? Also [which source is in a build](#source-in-a-build), and how old tests find new mistakes (regression testing).
    [Code Modification](../code-modification.md) · [Bug Management](bug-management.md) · [Patch Management](patch-management.md)

```mermaid
flowchart LR
    B["BUG_ID"] --> P["PATCH_ID <br/> proposed"] --> Y{"APPROVAL <br/> ask: you <br/> auto: at once"}
    Y -->|no| N["rejected"]
    Y -->|yes| C["apply_patch"]
    C --> S["Same test, <br/> as often as before"]
    S --> R["REGRESSION <br/> all other tests"]
    R --> V["verified, <br/> then merge"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class B,P entry
    class Y,R focus
    class C,S,V,N result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Approval** | With `ask`, a program cannot do it for you: the command needs a person in a terminal. With `auto`, nobody is asked |
    | Same `CT_ID` or `DV_ID` | Proves that this bug is gone |
    | **Regression** | Proves that nothing else is broken |

## What Needs Your Approval

<br/>

| Action | Approval | Checked by |
|---|---|---|
| **A patch (`PATCH_ID`)** | Each one, or none with `approval = "auto"` in [`[patches]`](patch-management.md#options) | `lnxdev-cli patch approve`. Without it, `apply_patch` refuses the patch |
| **Another change of your source**, such as a new feature | Each one | The AI agent asks. The server cannot see your answer |
| **Flash or reset of a real board, a pipeline or a test with `hil`** | Each one, with the number of runs | In a terminal: type `yes`. Without a terminal: `--approved`, otherwise nothing starts |
| **Upload to a PCB manufacturer** | Each one, for exactly these files | `--approved` |
| `hil` from a GitHub issue | Once, by the owner of the server | `hil = true` in [`[issues]`](../specification/configuration.md#settings-of-the-server) |
| Virtual boards, `mock`, builds, and reading | None | - |

## Approve a Patch

<br/>

```bash
lnxdev-cli patch list                           # which patches wait for me?
lnxdev-cli patch show PT-UART-001               # bug, analysis, and change
lnxdev-cli patch approve PT-UART-001            # shows it again, and asks: type yes
lnxdev-cli patch reject PT-UART-001 "Too slow"  # with the reason, for the next patch
```

Then tell the AI agent to go on. Without a terminal, for example when an agent starts it, `approve` ends with an error.

!!! warning "A protection against mistakes, not against an attack"
    An agent with a shell on the server works with your account. It could change the settings. `AGENTS.md` forbids it, and the history of each patch shows how it was approved.

## What the Server Checks

<br/>

An AI agent writes these records with the [MCP tools](../tools/overview.md) `report_bug`, `propose_patch`, `apply_patch`, and `update_patch`. The server compares them with the results:

| The agent says | The server accepts it only if |
|---|---|
| **There is a bug** | The `CT_ID` or `DV_ID` has really failed in this job, and a root cause and a place in the source are given |
| **It is a new bug** | No open bug has the same test and the same place |
| **The patch is approved** | Never with `approval = "ask"`: only you can, with `lnxdev-cli patch approve <PATCH_ID>`. With `"auto"`, always |
| **Apply the patch** | It is approved, and the project is free and has no changes that are not committed |
| **The patch is verified** | A job **after** the approval has passed the same tests, in the same mode, and each of them at least as often as it ran before. Its **build must have the patch**, see below |

!!! info "How the server knows that the patch was tested"
    Passed tests alone prove nothing if they ran with the old build. So the server looks at the builds of the job:

    | The job has tested | Answer |
    |---|---|
    | **The build with the bug** | Refused |
    | Several builds of one `CI_ID` | Refused: test one build as often as needed |
    | Another commit than the one that the agent names | Refused |
    | A commit of your project without the change of the patch, or without its file in a recipe of Yocto | Refused |
    | No build, with `hil` | Refused: nobody knows what was on the board. Run the `CI_ID`, the `CD_ID`, and the test in **one pipeline** |
    | No build, with `mock` | Accepted, and the history says that the source is not known |
    | Uncommitted changes, or a source without Git | Accepted if it is not the build with the bug. Whether the patch is in it cannot be checked |

    The page of the patch shows the **Tested build**.

!!! example "Why as often as before"
    A test failed in 3 of 100 runs. After the patch it passes once: this proves nothing, because it passed 97 times before as well. So 100 runs are needed.

??? question "Why are they not a part of the PIPELINE_ID"
    A pipeline runs by itself, and a patch needs an analysis and your approval. So a pipeline ends with the results, and an agent analyzes them. The patch comes after it, and the same pipeline then runs again.

!!! note "A build that fails has no BUG_ID"
    The compiler already names the file and the line, and nothing reaches the board. So it is corrected at once, as a part of the change that has caused it.

## Source in a Build

<br/>

**Which source is in this build?** For every build of a [`CI_ID`](../pipeline/ci.md), the [Patch MCP](../tools/sub-mcp.md#patch-mcp) records the commit, the patches in it, and every change that is not committed. So a result still says later what was tested.

```mermaid
flowchart LR
    SRC["Source of the board <br/> a project"] -->|"CI_ID starts"| REC["PATCH MCP <br/> records the source"]
    REC --> C["Commit <br/> and branch"]
    REC --> P["PATCH_IDs <br/> in this source"]
    REC --> U["Not committed: <br/> files and diff"]
    C & P & U --> KEEP[("Kept with the run <br/> and with the build")]
    KEEP --> ASK["get_source_changes <br/> lnxdev-cli patch changes"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class SRC entry
    class C,P,U build
    class REC focus
    class KEEP,ASK result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Records the source** | Before the build starts. A change during the build belongs to the next one |
    | Kept with the run | Also when the build fails |
    | Kept with the build | Only a build that has passed is kept, and with it what was in its source |

### What the Name of a Build Says

<br/>

| Name | Meaning | Can you get this source again? |
|---|---|---|
| `6a48ae7` | Exactly this commit | Yes, from Git |
| **`6a48ae7+3f2c`** | This commit **and changes that are not committed** | Only with the recorded diff |
| `build-1a2b3c4d` | The source is not in Git | No |

The name says **that** something was changed. The record says **what**.

!!! tip "The source is not in Git yet?"
    Run the task `Project: Create Git`, or [`lnxdev-cli project init`](../specification/cli-commands.md#lnxdev-cli-project). It stays on this server.

### Look at the Changes

<br/>

| You want to know | MCP tool of the AI agent | In a terminal |
|---|---|---|
| What is changed in the source now? | `get_source_changes()` | `lnxdev-cli patch changes` |
| **What is in the newest build?** | `get_source_changes(ci_id="CI-HELLO-001")` | `lnxdev-cli patch changes CI-HELLO-001` |
| What is in this build? | `get_source_changes(ci_id="CI-HELLO-001", build="6a48ae7")` | `lnxdev-cli patch changes CI-HELLO-001@6a48ae7` |
| **What is different from an earlier build?** | `get_source_changes(ci_id="CI-HELLO-001", since="1b2c3d4")` | `lnxdev-cli patch changes CI-HELLO-001 --since 1b2c3d4` |

The answer, here in a terminal:

```text
CI-HELLO-001@6a48ae7+3f2c, built 2026-01-15 10:00:00
  Commit         6a48ae7 on fix/pt-uart-001
  Patches        PT-UART-001 (not committed)
  Not committed  2 files
    modified  src/uart.c     +3 -1
    new       src/retry.c    +12
```

| Option of `lnxdev-cli patch changes` | Meaning | Default |
|---|---|---|
| `<CI_ID>`, `<CI_ID>@<build>` | A kept build | The source as it is now |
| `--project <name>`, `-p` | The source of this folder in `target_projects`. Not together with a build, because a `CI_ID` names its own | `project` in `server.toml` |
| `--since <build>`, `-s` | Also list the commits and files after this earlier build or commit | Not listed |
| `--diff`, `-d` | Also print the change itself | Only the files |

### Patches in the Source

Each patch has one of these states:

| State | Meaning |
|---|---|
| **`committed`** | The commit has the change of this patch |
| **`not committed`** | The change is in the files, but not in the commit |
| `changed since` | The patch was committed, and later somebody has changed the same lines |

A patch that is not in the list is not in the source. Only the patches of [this project](patch-management.md#where-it-is-kept) are looked for.

### Where It Is Kept

<br/>

```text
result/<BOARD_ID>/
├── <RUN_ID>/
│   ├── run-001-source-CI-HELLO-001.json     # also of a build that has failed
│   └── run-001-source-CI-HELLO-001.diff     # only if something was not committed
└── builds/CI-HELLO-001/6a48ae7+3f2c/
    ├── source.json                          # the same, with the kept build
    └── source.diff
```

| Limit | Why |
|---|---|
| At most 1 MB of a diff is kept; the list of files is always complete | A generated file can be very large |
| Of a binary file only the name | Its change cannot be read |
| Files that Git ignores are not in it | They are build results |
| Only builds of a `CI_ID` | A build step without one is not kept |

!!! danger "It never goes to GitHub"
    The names of the files and the change itself stay on the server. The result pages and the comments in issues show only the name of the build, also with `publish_details = true`.

??? question "Why no lock for the source?"
    The source is only changed with [patches](patch-management.md), and a build already reserves the project. A second lock would only make others wait. To know what was changed is enough.

## Regression Testing

<br/>

A regression is an old function that a new change has broken. There is **no special command**: run the tests that already exist, with their `CT_ID`, `DV_ID`, or `PIPELINE_ID`.

| When | Run | Time |
|---|---|---|
| **After every change** | `run_test("smoke")` | Seconds, without a board |
| **Before a patch is `verified`** | The test of the bug, as often as before | Depends on the bug |
| **Before the merge** | The pipeline of the board, such as `run_pipeline("PL-ESP32-Full")` | Minutes |
| A rare failure | `delegate_work("PL-Sim-ESP32", repeat=100, continuous=true)` | Longer |

| Question | Answer |
|---|---|
| **Which test do I add for a bug?** | None, if a test has found it: this one stays and finds it again. If a person has found the bug, write a test first |
| **How do I see that something became worse?** | [CT Results](../tests/ct-results.md) and [Pipeline Results](../tests/pipeline-results.md) show the failure rate of earlier jobs |
| How do I go back? | `run_pipeline("CD-ESP32-001@<commit>")` brings an older build onto the board |

!!! success "Next"
    All patches and their tests: [Patch Results](../tests/patch-results.md).
