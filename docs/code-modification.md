# Code Modification

<br/>

!!! abstract "Code Modification"
    How the source of your project is changed: an AI agent finds the cause, proposes a fix, and changes the source **only after you have approved it**. Then CI, CD, and CT prove the change.
    [Target Boards](target-board.md) · [CI/CD/CT Pipeline](pipeline/overview.md) · [Linux Analysis](linux-analysis.md)

```mermaid
flowchart LR
    F["Failure <br/> or new wish"] --> P["AI agent <br/> what to change, and why"]
    P --> A{"You <br/> approve?"}
    A -->|no| P
    A -->|yes| C["CHANGE <br/> on a work branch"]
    C --> V["CI, CD, CT"]
    V -->|failed| P
    V -->|passed| M["Merge <br/> into main"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class F entry
    class P,V build
    class A,C focus
    class M result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **You approve?** | The agent says what it wants to change and why, and waits. **One approval is for one change** |
    | **Change** | On a branch of its own, never directly on `main` |
    | CI, CD, CT | Build, flash, and test. After a failure, the next change needs a new approval |

## Where the Source Is

<br/>

| Source | Place | Changed by |
|---|---|---|
| **Your project** | `~/workspace/project-main/` on the server | You, or one AI agent at a time |
| **Tests and pipelines** | `~/workspace/mcp/pytest/`, `~/workspace/mcp/pipeline_runner/` | You, or an AI agent |
| **This MCP server** | Only in its repository, never on the server by hand | See [Source Structure](source-structure.md) |

## Change It Step by Step

<br/>

1. **Reserve the project**, so that no other agent changes it: `lock_device("project-main")`.
2. **Look for changes of others** with `git status`. If there are some, ask first.
3. **Create a branch.**

    ```bash
    git switch -c fix/uart-timeout origin/main
    ```

4. **Change only what was approved.**
5. **Commit it on the branch**, if you ask for it.
6. **Verify it**, from the fastest to the slowest:

    ```bash
    lnxdev-pipeline run CI-HELLO-001     # CI: does it build, and is it sound?
    lnxdev-pipeline run CD-HELLO-001     # CD: does this build start on the board?
    lnxdev-board-test run CT-UART-001    # CT: does the board do what it should?
    ```

7. **Merge it into `main`**, only when all of them have passed and you ask for it.

!!! question "Why commit before CI"
    CI names a kept build after its commit, such as `6a48ae7`. With changes that are not committed, the name has a mark, such as `6a48ae7+3f2c`: nobody can get this source again later.

## Bug and Patch

<br/>

Each change that fixes a failure has two IDs, see [From a Failure to a Patch](pipeline/overview.md#from-a-failure-to-a-patch):

| ID | Has | Written in |
|---|---|---|
| **`BUG_ID`**, such as `BUG-UART-001` | Its `TEST_ID` and how often it failed, file and line, root cause | After the analysis, before step 1 |
| **`PATCH_ID`**, such as `PATCH-UART-001` | Its `BUG_ID`, the change as a diff, your approval, the tests that it has passed | Steps 4 to 7 |

The commit message names both, so that Git still shows years later why a line was changed:

```text
fix: wait for the end of the UART transfer

Bug: BUG-UART-001
Patch: PATCH-UART-001
```

The patch is kept in your project, so that it stays with the source:

```text
project-main/
└── patches/
    ├── PATCHES.md             # one table with all patches
    └── PATCH-UART-001/
        ├── patch.md           # BUG_ID, TEST_ID, what it tests, before and after, analysis
        └── patch.diff         # the change
```

!!! info "Commit this folder"
    Commit it together with the change, and once more after the patch is **verified**, because the result is added then. These files are no source: they do not change the name of a build. [Patch Results](tests/patch-results.md) shows all patches on this site.

!!! note "A new feature has no BUG_ID"
    It is changed in the same steps, but nothing has failed before.

## Who Does What

<br/>

| | Does |
|---|---|
| **You** | Approve each change, each flash of a real board, and the merge |
| **AI agent, Developer** | Writes the change on its branch |
| **AI agent, Reviewer** | Looks for mistakes and other solutions, and changes nothing |
| **Local LLM** | Builds, tests, collects logs, and writes the commit message. Its drafts are reviewed before they are used |

!!! danger "Go back when a change is bad"
    The builds before the change are still there: `lnxdev-pipeline run CD-HELLO-001@6a48ae7` brings the one of an older commit onto the board, without building it again.

!!! success "Next"
    Prove the change with the [CI/CD/CT Pipeline](pipeline/overview.md).
