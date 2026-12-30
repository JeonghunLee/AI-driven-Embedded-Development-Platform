# Code Modification

<br/>

!!! abstract "Code Modification"
    After CI, CD, and CT, an AI agent analyzes the failure and records it as a **`BUG_ID`**. From this `BUG_ID` it analyzes how to fix the bug, and creates the patch, the **`PATCH_ID`**. The source of the target board is changed **only after you have approved the patch**, unless you have switched to automatic; then CI, CD, and CT prove it.
    [Target Boards](target-boards.md) · [CI/CD/CT Pipeline](pipeline/overview.md) · [Linux Analysis](linux-analysis.md)

```mermaid
flowchart LR
    Q["REQUEST <br/> AI Agent, issue, <br/> or command"] --> M["MAIN MCP"] --> V["CI, CD, CT <br/> RUN_ID"]
    V -->|failed| N["AI Agent analyzes <br/> THE FAILURE"]
    N --> B["BUG_ID <br/> root cause, <br/> place in the source"]
    B --> H["AI Agent analyzes <br/> THE BUG_ID: <br/> how to fix it"]
    H --> P["PATCH_ID <br/> patch is created, <br/> source unchanged"]
    P --> A{"APPROVAL <br/> ask: you <br/> auto: at once"}
    A -->|no, another way| H
    A -->|yes| C["SERVER applies it <br/> on a new branch"]
    C -->|test again| M
    V -->|"passed <br/> with the patch"| D["PATCH_ID verified <br/> BUG_ID closed"]
    D --> Y{"MERGE <br/> only you"}
    Y -->|yes| J["SERVER joins it <br/> with the branch <br/> of the bug"]
    J -->|"CI, CD, CT <br/> of the joined source"| G["MERGED <br/> and pushed"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class Q,N,H entry
    class V,B,P,C,J build
    class M,A,Y focus
    class D,G result
```

!!! danger "Source changes: no patch without your approval"
    The AI agent may analyze, and write the `BUG_ID` and the `PATCH_ID`, by itself. **It changes the source only after you have said yes**: in the GitHub issue with the label `patch:approved`, or in a terminal with `lnxdev-cli patch approve <PATCH_ID>`. One approval is for one patch: if it does not help, the next one needs a new approval. With `"auto"` nobody is asked, see [Options](code-modification/patch-management.md#options).

!!! info "How to read the picture"
    | Step | Who | What happens | MCP tool |
    |---|---|---|---|
    | **1. CI, CD, CT** | The server | Builds, flashes, and tests. A test fails: the `RUN_ID` has all logs | `run_pipeline`, `run_test` |
    | **2. Analyze the failure** | AI agent | Looks for the root cause in the report and the logs. A loose cable or a wrong test ends here | `get_bugs`, `get_job_log` |
    | **3. `BUG_ID`** | AI agent | Records the root cause and the place in the source, for the test that has failed | `report_bug` |
    | **4. Analyze the `BUG_ID`** | AI agent | Reads the root cause, the place in the source, and the patches that were rejected before, and finds out how to fix it | `get_bugs` |
    | **5. `PATCH_ID`** | AI agent | Creates the patch from this `BUG_ID`, as a proposal. **Without a `BUG_ID` there is no `PATCH_ID`** | `propose_patch` |
    | **6. Approval** | **You** | Read the patch, and say yes or no in its GitHub issue or in a terminal. With `auto`, the patch is approved at once | None: `lnxdev-cli patch` |
    | 7. Apply | The server, when the AI agent asks for it | Applies exactly this patch to the source of the target board, or adds it to a recipe of Yocto. A branch, a commit, and a push are [options](code-modification/patch-management.md#options) | `apply_patch` |
    | 8. Same test again | The server | As often as before. Only then the patch is `verified` and the bug `closed` | `run_pipeline`, `update_patch`: `verified` |
    | **9. Merge** | **You** | Say yes with the task `Target Patch: Merge`, the label `patch:merge`, or a pull request. **The server then joins it, runs CI, CD, and CT of the joined source, and pushes only if all pass**, see [Merge a Patch](code-modification/patch-management.md#merge-a-patch) | None: `lnxdev-cli patch merge` |

!!! note "New feature: it needs your approval"
    Nothing has failed, so it has no `BUG_ID` and no `PATCH_ID`, and the server cannot check it. It needs your approval in the same way: the agent says what it wants to change and why, and waits.

## Where the Source Is

<br/>

| Source | Place | Changed by |
|---|---|---|
| **Your projects** | `~/workspace/target_projects/<name>/` on the server, [one folder for each](workspace-structure.md#target-projects) | You, or one AI agent at a time |
| **Tests and pipelines** | `~/workspace/mcp/pytest/`, `~/workspace/mcp/pipeline_runner/` | You, or an AI agent |
| **This MCP server** | Only in its repository, never on the server by hand | See [Source Structure](source-structure.md) |

## Change It Step by Step

<br/>

??? question "CI build: why commit before CI"
    CI names a kept build after its commit, such as `6a48ae7`. With changes that are not committed, the name has a mark, such as `6a48ae7+3f2c`: Git does not have this source; what was changed is in its [record](code-modification/patch-management.md#source-in-a-build).

For a `PATCH_ID`, `apply_patch` does steps 1 to 5, as the [options](code-modification/patch-management.md#options) say. For everything else, such as a new feature:

1. **Reserve the project**, so that no other agent changes it: `lock_device("hello")`.
2. **Look for changes of others** with `git status`. If there are some, ask first.
3. **Create a branch.**

    ```bash
    git switch -c fix/uart-timeout origin/main
    ```

4. **Change only what was approved**, and nothing else.
5. **Commit it on the branch**, if you ask for it.
6. **Verify it**, from the fastest to the slowest:

    | Stage | The AI agent calls | Question |
    |---|---|---|
    | CI | `build_project("CI-HELLO-001")` | Does it build, and is it sound? |
    | CD | `run_pipeline("CD-HELLO-001")` | Does this build start on the board? |
    | CT | `run_test("CT-UART-001")` | Does the board do what it should? |

7. **[Merge it into `main`](code-modification/patch-management.md#merge-a-patch)**, only when all of them have passed and you ask for it. The server never does it by itself.

## Bug and Patch

<br/>

!!! tip "PT Request: test it again from GitHub"
    The form **PT Request** runs the test or the pipeline that has found the bug, for a `BUG_ID` or a `PATCH_ID`. It approves and applies nothing. See [Five Forms](tools/github-issue-driven-workflow.md#five-forms).

A change that fixes a failure has two records. A new feature has none, because nothing has failed before.

| Page | Answers |
|---|---|
| **[Bug Management](code-modification/bug-management.md)** | What is wrong, where, and which test shows it? |
| **[Patch Management](code-modification/patch-management.md)** | What is changed, and where is the change kept? |
| **[Source in a Build](code-modification/patch-management.md#source-in-a-build)** | Which commit, patches, and other changes are in this build? |
| **[Verify a Patch](code-modification/patch-management.md#verify-a-patch)** | Who has to agree, and how is it proven? |

## From a Failed Pipeline to the Merge

<br/>

!!! warning "Planned: parts of this chain do not exist yet"
    The table below says for each step what works today.

A failed pipeline starts the way to the patch, and each later step runs the pipeline again. The patch is **not a step inside the `PIPELINE_ID`**: it comes after it, so each `RUN_ID` still has the result of exactly one source.

```mermaid
flowchart LR
    P["PIPELINE_ID <br/> CI, CD, CT"] -->|failed| B["BUG_ID <br/> unconfirmed, <br/> by the server"]
    B --> R["ROOT CAUSE <br/> AI Agent or you"]
    R --> C["PATCH_ID <br/> proposed"]
    C --> A{"APPROVAL <br/> ask: you <br/> auto: at once"}
    A -->|yes| V["Test of the bug, <br/> then the WHOLE <br/> PIPELINE"]
    V -->|passed| Y{"MERGE <br/> only you"}
    Y -->|yes| J["Joined source: <br/> both again"]
    J -->|passed| M["MERGED"]
    R -->|"cable, instrument, <br/> or wrong test"| N["closed, <br/> no patch"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class R,C entry
    class P,B,V,J build
    class A,Y focus
    class M,N result
```

!!! info "How to read the picture"
    | Step | Today | Planned |
    |---|---|---|
    | **Failed test → `BUG_ID`** | An AI agent or you record it | **The server records it by itself** as `unconfirmed`: the `CT_ID`, the `RUN_ID`, and the error, without a root cause. If the test has an open bug already, the run is added to that one |
    | **Root cause** | An AI agent or you | The same. It confirms the bug, or closes it as no bug. **Without it there is no patch** |
    | **`PATCH_ID`** | An AI agent or you | The same |
    | **Test after the approval** | The pipeline that has found the bug. If a single test has found it: `CI_ID`, `CD_ID`, and this test | The test of the bug, as often as before, **then the whole pipeline of the board once** |
    | **Test before the merge** | The same, with the joined source | The test of the bug and the whole pipeline again, with the joined source. **If one test fails, nothing is merged** |
    | **Another open bug** | Its test fails in the whole pipeline, and a person has to see that it is an old failure | A test that failed before the patch and has its own open bug does not stop the patch. The question about the merge names it |
    | **Approval and merge** | You. With `"auto"`, only the merge | The same |

??? question "Inside the pipeline: why the patch is not one of its steps"
    | If it were a step | What would happen |
    |---|---|
    | **Approval** | The pipeline waits for your answer, and keeps the board reserved |
    | **Result** | One `RUN_ID` has two sources, and nobody sees which one has passed |
    | **Repeated runs** | The source changes between the runs, so the failure rate means nothing |

## Who Does What

<br/>

!!! danger "Earlier build: go back when a change is bad"
    The builds before the change are still there: `run_pipeline("CD-HELLO-001@6a48ae7")` brings the one of an older commit onto the board, without building it again.

| | Does |
|---|---|
| **You** | Approve each change, each flash of a real board, and the merge |
| **The server** | Applies an approved patch, builds, flashes, and tests it, and merges it after your yes |
| **[Analyst](ai-agent-setup.md#roles-of-the-ai-agents)** | Finds the root cause, and records it as a `BUG_ID` |
| **Development Agent** | Writes the tests, and the patch with its `PATCH_ID`, on its branch |
| **Review Agent** | Reviews the target code, finds defects, and checks that the documents agree with it. It changes nothing |
| **Local LLM** | Finds the errors in logs and in the output of tests, and summarizes the results of repeated tests. It also starts builds and tests, and writes the commit message. Its drafts are reviewed before they are used |

!!! success "Next"
    Prove the change with the [CI/CD/CT Pipeline](pipeline/overview.md).
