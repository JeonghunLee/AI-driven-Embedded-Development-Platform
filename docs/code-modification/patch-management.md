# Host Patch Management

<br/>

!!! abstract "Host Patch Management"
    A `PATCH_ID` is the change of your source that fixes one [`BUG_ID`](bug-management.md). It is created from this bug, as a proposal, and is applied **only after your approval**, unless you have chosen automatic. It stays with your project afterwards.
    [Host and Target Management](../host-and-target-management.md) · [Host Bug Management](bug-management.md) · [Patch Results](../tests/patch-results.md)

```mermaid
flowchart LR
    B["BUG_ID"] --> H["AI Agent <br/> analyzes it"] --> P["PATCH_ID <br/> proposed"] -->|YOU approve| A["APPROVED"]
    A --> S["SOURCE <br/> the server applies it"] --> T["CI, CD, CT <br/> build, flash, test"] -->|passed| V["verified"]
    V -->|YOU merge| J["SERVER joins it <br/> with the branch of the bug, <br/> CI, CD, CT again, <br/> whole pipeline"] -->|passed| M["merged <br/> and pushed"]
    A --> Y["YOCTO <br/> apply_patch, only adds <br/> the patch file"] -->|tests passed| V
    P -->|you refuse| R["rejected"]
    T & Y -->|did not help| R
    J -.->|failed| V

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class B,H,P entry
    class A focus
    class S,T,Y,J build
    class V,R,M result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **approved** | With `"ask"`, only you can bring a patch into this state. Before it, the source is not changed |
    | **Source** or **Yocto** | Two ways to apply it. You choose one in the settings |
    | verified | The server accepts it only after the tests of the bug have passed |
    | **merged** | After your yes, the server tests it again together with the branch of the bug, and merges it |
    | rejected | You did not want it, or it did not help. The record stays, so nobody proposes it again |

## States

<br/>

| State of a patch | Meaning |
|---|---|
| **proposed** | Waits for your approval |
| **approved** | The server applies it, with the **commit**, and the **push** if `push = true`, and [tests it](#what-happens-after-your-approval). If the test fails or cannot start, the patch stays approved, and its history says why. Start it again with `lnxdev-cli patch apply <PATCH_ID>` |
| **verified** | The tests of the bug have passed, each at least as often as it ran before, with a [build that has the patch](#what-the-server-checks) |
| **merged** | You have merged it: the change is in the branch with the bug, see [Merge a Patch](#merge-a-patch). In the records the state stays `verified`, with the branch in `merged_into` |
| **rejected** | Not approved, or it has not helped. It stays, so that nobody tries it again |

## Tools

<br/>

| MCP tool | Purpose |
|---|---|
| **`propose_patch`** | Write the proposal: one sentence, and the change as a diff. The source stays as it is |
| **`apply_patch`** | Apply an approved patch in the project, as the options below say. Needed only with `"auto"` and with Yocto: otherwise [the server does it](#what-happens-after-your-approval) |
| **`update_patch`** | Record `verified` or `rejected`, see [Verify a Patch](#verify-a-patch) |

In a terminal, [`lnxdev-cli patch`](../specification/cli-commands.md#lnxdev-cli-patch) shows, approves, rejects, and merges patches. In VS Code, these are the tasks `Target Patch: List All`, `Target Patch: List Target`, `Target Patch: Approve`, and `Target Patch: Merge`.

### Propose Your Own Change

<br/>

??? tip "VS Code Task: Target Patch: Propose"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Patch: Propose`** |
    | **What it does** | Records your change of the source as a `PATCH_ID`, without an AI agent |
    | **It asks for** | The number of the bug, whether new files belong to it, one line about the change, then `y` |
    | **Then you see** | The new `PATCH_ID`, and the command that approves it |
    | In a terminal | `lnxdev-cli patch propose` |

| Step | What to do |
|---|---|
| **1. Bug** | [Record it](bug-management.md#record-a-bug-yourself), or take one that is open |
| **2. Change** | Change the source in `target_projects/<PROJECT>/`. **Do not commit it** |
| **3. Propose** | Task `Target Patch: Propose` |
| **4. Put aside** | Say `y` when it asks: the server applies a patch only to a source without other changes. Your change goes into `git stash`, nothing is lost |
| **5. Approve** | Task `Target Patch: Approve`. The server applies the patch, and tests it |

To get your change back instead: `git stash pop --index` in the folder of the project.

## Options

<br/>

They are in `~/workspace/mcp/configs/server.toml` and apply to the **source of the target board**, in `target_projects/`, never to this MCP server:

```toml
[patches]
approval_issue = "ask"
approval_local = "ask"
apply = "source"
branch = true
commit = true
push = false
```

!!! danger "`auto`: what it means"
    The AI agent then changes your source without a question. A real board is still flashed only with [your approval](#what-needs-your-approval). Merging is never automatic.

!!! info "`apply_patch`: when it refuses"
    | Situation | Why |
    |---|---|
    | The patch is not `approved` | Only an approved patch may be applied |
    | The project has changes that are not committed | They can be yours or those of another agent |
    | Another agent has reserved the project, or a build or pipeline runs in it | Both would work with a source that changes in between |
    | The patch does not fit the source | It was written for another commit. Nothing is changed |

| Option | Value | What happens |
|---|---|---|
| **`approval_issue`** | **`"ask"`** (default) | A patch for a bug that a GitHub issue has found: you are asked |
| **`approval_local`** | **`"ask"`** (default) | A patch for a bug that a test on the server has found: you are asked |
| Both | `"auto"` | A patch is approved at once, and nobody is asked. The history of the patch says so |
| **`apply`** | **`"source"`** (default) | The files of the source are changed |
| | `"yocto"` | The patch file is added next to a recipe, and its name into the recipe. The source stays as it is |
| **`branch`** | **`true`** (default) | Each patch gets a branch of its own, such as `fix/pt-uart-001`, from the present commit |
| | `false` | The branch that is checked out is used |
| **`commit`** | **`true`** (default) | An approved patch is committed when it is applied |
| | `false` | You commit it yourself |
| **`push`** | **`false`** (default), `true` | Option: also push the branch to `origin`, so that [Patch Results](../tests/patch-results.md) has a link to the commit. Needs `commit = true` |

### Yocto

<br/>

Yocto applies patches itself while it builds. So the patch is only added, and that is all:

```text
meta-app/recipes-app/hello/
├── hello_%.bbappend              # gets the line SRC_URI += "file://PT-UART-001.patch"
└── files/
    └── PT-UART-001.patch         # new
```

The agent names the recipe, `apply_patch(patch_id="PT-UART-001", recipe="meta-app/recipes-app/hello/hello_%.bbappend")`. It has to be in the project. A `.bbappend` without `FILESEXTRAPATHS` gets this line too, because Yocto would not find the file otherwise. The patch file begins with the summary, the IDs, and `Upstream-Status: Pending`.

!!! note "Patch paths: paths start in the recipe source folder"
    Yocto applies it in the source folder of the recipe (`S`). So the paths in the diff start there, such as `a/src/uart.c`.

!!! success "Yocto build: tried with a real Yocto build"
    On 2026-12-28 with Yocto 5.0 (scarthgap) and a small recipe `hello`, whose program had a wrong greeting.

    | Step | Result |
    |---|---|
    | `bitbake hello` without the patch | Built, from the source with `puts("helo")` |
    | The function behind `apply_patch`, with the recipe | Wrote the two files above, on the branch `fix/pt-hello-001` |
    | `bitbake hello` again | `Applying patch 'PT-HELLO-001.patch'`, and the new program prints `hello` |

    **Not tried:** an image with the program on a real board.

## Approve a Patch

<br/>

Without your approval, no patch gets into the source, unless you have chosen `auto`. **Every patch is in a GitHub issue, and you answer there or in a terminal. The first answer counts:**

| | In the GitHub issue | In a terminal of the server |
|---|---|---|
| **You approve it** | The label `patch:approved` | `lnxdev-cli patch approve` |
| **You refuse it** | The label `patch:rejected` | `lnxdev-cli patch reject` |
| **Who may do it** | Only the owner of the repository. GitHub says who has added the label | Who can log in on the server |
| **Patch Results** shows | approved (Issue) | approved (Local) |

The other place then shows that the patch is already approved or refused. **Which issue?** The one whose test has found the bug. For a bug that a test on the server has found, the server opens an issue such as `[PATCH] PT-UART-001 on Server-JH`; this one starts no test. Without [`[issues]`](../specification/configuration.md), there is only the terminal.

### In the GitHub Issue

<br/>

| Step | Who | What happens |
|---|---|---|
| 1 | AI agent | Records the patch with `propose_patch` |
| 2 | Server | Opens an issue if the bug has none. Writes a comment into the issue, with a link to the bug, the analysis, and the change, and adds `patch:proposed` and the name of the patch, such as `patch:PT-UART-001`: so you see it in the list of the issues |
| 3 | **You** | Read it, and add `patch:approved` or `patch:rejected` |
| 4 | Server | Checks who has added the label and when, and records your answer |
| 5 | Server | [Applies and tests the patch](#what-happens-after-your-approval), and writes the result into the issue. When all patches of the issue have passed, `patch:verified` and `test:passed` replace `patch:approved` and `test:failed` |

The server looks at the issues every 10 minutes, or at once with `lnxdev-cli issues`. If the board is in use, it tries again later.

!!! warning "A label that does not count"
    | Label | What the server does |
    |---|---|
    | Of somebody else, or older than the question | Removes it, and says why. The patch still waits |
    | Both labels | The same |
    | **Of an AI agent with your account** | **It cannot see the difference.** `AGENTS.md` forbids it. If this is not enough for you, give the agents a GitHub account of their own |

### In a Terminal

<br/>

??? tip "VS Code Task: Target Patch: List All"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Patch: List All`** |
    | **What it does** | Lists the patches of all projects |
    | **It asks for** | Nothing |
    | **Then you see** | Every patch with its state and `BUG_ID`, below its project and boards |
    | In a terminal | `lnxdev-cli patch list --all` |

??? tip "VS Code Task: Target Patch: List Target"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Patch: List Target`** |
    | **What it does** | Lists the patches of one project |
    | **It asks for** | The number of the project, if several have patches |
    | **Then you see** | All of its patches, also the finished ones |
    | In a terminal | `lnxdev-cli patch list --target` |

??? tip "VS Code Task: Target Patch: Approve"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Patch: Approve`** |
    | **What it does** | Shows each patch that waits. After your yes, the server applies and tests it |
    | **It asks for** | The number of the project if several wait, then `y` or `n` for each patch |
    | **Then you see** | `verified`, or why not |
    | In a terminal | `lnxdev-cli patch approve` |

```bash
lnxdev-cli patch list                           # proposed and approved patches of all projects
lnxdev-cli patch list --all                     # every patch, also the verified and rejected ones
lnxdev-cli patch list --target                  # choose the project, then all of its patches
lnxdev-cli patch show PT-UART-001               # bug, analysis, and change
lnxdev-cli patch approve                        # choose the project; it shows each patch that waits, and asks [y/n]
lnxdev-cli patch approve BD-ESP32               # the same for a board, or for the name of a project
lnxdev-cli patch approve PT-UART-001            # only this one; then the server applies and tests it
lnxdev-cli patch approve PT-UART-001 PT-UART-002  # asks about all of them first, and then does one after another
lnxdev-cli patch apply PT-UART-001              # an approved patch again, such as after an interruption
lnxdev-cli patch reject PT-UART-001 "Too slow"  # with the reason, for the next patch
```

Only Enter does not approve. You can close the terminal after your answers: the server goes on. Without a terminal, for example when an agent starts it, `approve` ends with an error.

!!! warning "Patch protection: it protects against mistakes, not attacks"
    An agent with a shell on the server works with your account. It could change the settings. `AGENTS.md` forbids it, and the history of each patch shows how it was approved.

### What Happens After Your Approval

**The server goes on by itself. No AI agent is needed:**

```mermaid
flowchart LR
    Y["YOUR YES <br/> label or terminal"] --> A["APPLY <br/> branch fix/pt-uart-001"] --> C["COMMIT <br/> and push, if set"] --> CI["CI <br/> build it"] --> CD["CD <br/> onto the same board"] --> T["CT <br/> same test, as often <br/> as before"]
    T -->|passed| V["verified <br/> BUG_ID closed"]
    T -->|failed| N["stays approved <br/> needs an analysis"]
    CI & CD -->|failed| N
    V -->|YOU merge| M["merged"]
    M & N --> R["Patch Results <br/> and the issue"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class Y focus
    class A,C,CI,CD,T build
    class V,N,M,R result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Your yes** | The question already names the pipeline, the board, and the number of runs. So your yes is also the approval to flash a **real board** for it |
    | **Apply** | From the branch in which the bug was found. After the test, the project is on its earlier branch again |
    | **Commit** | With `commit = false`, the change stays in the files, and the next patch has to wait for your commit |
    | **CI, CD, CT** | The pipeline that has found the bug does all three. If a single test has found it, the server runs the `CI_ID` and `CD_ID` of the board first, and keeps the board reserved until the test has ended. It waits while the board or the project is in use |
    | **merged** | Only after another yes of yours, see [Merge a Patch](#merge-a-patch) |
    | Stays approved | It does not try again by itself. An AI agent analyzes it, or you start `lnxdev-cli patch apply` |

!!! warning "Push: the server needs its own access to the project"
    Everything else works without it: then the branch stays on the server.

    | `git remote -v` of the project | What the server needs |
    |---|---|
    | **`https://github.com/…`** | A [Target Token](../github-docker-setup.md#register-the-target-token-or-key) |
    | `git@github.com:…` | A [Target Key](../github-docker-setup.md#register-the-target-token-or-key) |

An AI agent is still needed to find the cause of a bug, to write the patch, and for a recipe of [Yocto](#yocto).

#### What Needs Your Approval

A patch is not the only thing that needs it:

| Action | Approval | Checked by |
|---|---|---|
| **A patch (`PATCH_ID`)** | Each one, or none with `"auto"` in [`[patches]`](#options) | The label `patch:approved` of the owner, or `lnxdev-cli patch approve`. Without it, `apply_patch` refuses the patch |
| **Another change of your source**, such as a new feature | Each one | The AI agent asks. The server cannot see your answer |
| **Flash or reset of a real board, a pipeline or a test with `hil`** | Each one, with the number of runs | In a terminal: type `yes`. Without a terminal: `--approved`, otherwise nothing starts |
| **Upload to a PCB manufacturer** | Each one, for exactly these files | `--approved` |
| `hil` from a GitHub issue | Once, by the owner of the server | `hil = true` in [`[issues]`](../specification/configuration.md#issues) |
| Virtual boards, `mock`, builds, and reading | None | - |

## Verify a Patch

<br/>

Passed tests have to prove that the bug is gone, and that nothing else is broken:

```mermaid
flowchart LR
    B["BUG_ID"] --> P["PATCH_ID <br/> proposed"] --> Y{"APPROVAL <br/> ask: you <br/> auto: at once"}
    Y -->|no| N["rejected"]
    Y -->|yes| C["Applied <br/> by the server"]
    C --> S["CI, CD, CT <br/> same test, <br/> as often as before"]
    S --> V["verified"]
    V --> G{"MERGE <br/> only you"} --> R["Joined source: <br/> same test, then the <br/> WHOLE PIPELINE"] -->|passed| M["merged"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class B,P entry
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class Y,G focus
    class C,S,R build
    class V,N,M result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Approval** | With `ask`, only you can do it: [in the issue or in a terminal](#approve-a-patch). With `auto`, nobody is asked |
    | Same `CT_ID` or `DV_ID` | Proves that this bug is gone |
    | **Merge** | Only you decide, see [Merge a Patch](#merge-a-patch) |
    | **Whole pipeline** | Finds what else is broken, as far as its tests can see it. The server runs it with the joined source, and merges only if it passes |

#### What the Server Checks

!!! info "Patch tests: how the server knows they were tested"
    Passed tests alone prove nothing if they ran with the old build. So the server looks at the builds of the job:

    | The job has tested | Answer |
    |---|---|
    | **The build with the bug** | Refused |
    | Several builds of one `CI_ID` | Refused: test one build as often as needed |
    | Another commit than the one that the agent names | Refused |
    | A commit of your project without the change of the patch, or without its file in a recipe of Yocto | Refused |
    | No build, with `hil` | Refused: nobody knows what was on the board. Run the `CI_ID`, the `CD_ID`, and the test in **one pipeline**. After your approval, the server does this by itself |
    | No build, with `mock` | Accepted, and the history says that the source is not known |
    | Uncommitted changes, or a source without Git | Accepted if it is not the build with the bug. Whether the patch is in it cannot be checked |

    The page of the patch shows the **Tested build**.

??? question "`PIPELINE_ID`: why patches are not part of it"
    A pipeline runs by itself, and a patch needs an analysis and your approval. So a pipeline ends with the results, and an agent analyzes them. The patch comes after it, and the same pipeline then runs again.

!!! note "Build failure: it has no `BUG_ID`"
    The compiler already names the file and the line, and nothing reaches the board. So it is corrected at once, as a part of the change that has caused it.

An AI agent writes these records with the [MCP tools](../tools/overview.md) `report_bug`, `propose_patch`, `apply_patch`, and `update_patch`. The server compares them with the results:

| The agent says | The server accepts it only if |
|---|---|
| **There is a bug** | The `CT_ID` or `DV_ID` has really failed in this job, and a root cause and a place in the source are given |
| **It is a new bug** | No open bug has the same test and the same place |
| **There is a patch** | The bug is open and has no other patch that waits, and **Git can read the change**. A change that is cut off is refused before you approve it |
| **The patch is approved** | Never with `"ask"`: only you can, [in the issue or in a terminal](#approve-a-patch). With `"auto"`, always |
| **Apply the patch** | It is approved, and the project is free and has no changes that are not committed |
| **The patch is verified** | A job **after** the approval has passed the same tests, in the same mode, and each of them at least as often as it ran before. Its **build must have the patch**, see below |

!!! example "Test runs: why use as many as before"
    A test failed in 3 of 100 runs. After the patch it passes once: this proves nothing, because it passed 97 times before as well. So 100 runs are needed.

### Regression Testing

A regression is an old function that a new change has broken. There is **no special command**: run the tests that already exist, with their `CT_ID`, `DV_ID`, or `PIPELINE_ID`.

| When | Run | Time |
|---|---|---|
| **After every change** | `run_test("smoke")` | Seconds, without a board |
| **Before a patch is `verified`** | The test of the bug, as often as before | Depends on the bug |
| **Before the merge** | Nothing: the server runs the whole pipeline of the board, such as `PL-ESP32-CI-CD-CT-MULTI-Full-001` | Minutes |
| A rare failure | `delegate_work("PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001", repeat=100, continuous=true)` | Longer |

| Question | Answer |
|---|---|
| **Which test do I add for a bug?** | None, if a test has found it: this one stays and finds it again. If a person has found the bug, write a test first |
| **How do I see that something became worse?** | [CT Results](../tests/ct-results.md) and [Pipeline Results](../tests/pipeline-results.md) show the failure rate of earlier jobs |
| How do I go back? | `run_pipeline("CD-ESP32-001@<commit>")` brings an older build onto the board |

### Merge a Patch

<br/>

??? tip "VS Code Task: Target Patch: Merge"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Patch: Merge`** |
    | **What it does** | Joins a verified patch with the branch of its bug, runs CI, CD, and CT and the whole pipeline of the board, and pushes only if all pass |
    | **It asks for** | The number of the project if several can be merged, then `y` or `n` for each patch |
    | **Then you see** | `merged into <branch>`, or why not |
    | In a terminal | `lnxdev-cli patch merge` |

There are three ways to merge a verified patch:

| Way | How | Test of the joined source |
|---|---|---|
| **Server** | Task `Target Patch: Merge`, `lnxdev-cli patch merge`, or label `patch:merge` | CI, CD, CT, and the whole pipeline of the board run before the merge. This is the recommended way |
| **VS Code** | Merge by hand in Source Control | After the merge, before the push, when you start `Target Patch: Merge` |
| **Pull request on GitHub** | Use the link in Patch Results | After the merge, the same way |

??? tip "VS Code Source Control: merge a patch by hand"
    1. In VS Code Remote, open the project folder `~/workspace/target_projects/<PROJECT>`.
    2. Switch to the branch with the bug by clicking the branch name at the bottom left.
    3. Press `F1`, choose **Git: Merge Branch...**, then choose `fix/pt-uart-001`.
    4. If there is a conflict, choose **Resolve in Merge Editor**, then **Complete Merge**, and commit.
    5. Run the Task **Target Patch: Merge**. It says `PT-UART-001 was merged with Git.` and asks `Test PT-UART-001? [y/n]`.
    6. After a passed test, push with **Sync Changes**.

!!! warning "Merge by hand: nothing has tested the joined source yet"
    The server notices the merge itself, including a squash or rebase, and notices a pull request after the next `git fetch`. It records the patch as merged. Only after you answer `y`, it runs CI, CD, and CT and the whole pipeline of the board. If the test fails, nothing is taken back: undo the merge with Git, or propose a new patch. After an undo, the patch is **verified** again, and can be merged later.

**You choose a verified patch.** The server uses a branch of its own, such as `merge/pt-uart-001`, builds the joined source (CI), brings it onto the board (CD), and tests it (CT). Then it runs the **whole pipeline of the board**, so that nothing else is broken. Only if all of them pass, the server pushes the result into the branch with the bug.

```mermaid
flowchart LR
    F["fix/pt-uart-001 <br/> patch verified"] --> D{"YOU choose"}
    D -->|merge| S["Server branch <br/> merge/pt-uart-001"] --> C["CI <br/> build the joined source"] --> B["CD <br/> onto the board"] --> T["CT <br/> the tests of the bug"]
    T -->|passed| G["WHOLE PIPELINE <br/> of the board"] -->|passed| M["merged into <br/> the branch with the bug"]
    D -->|"by hand: VS Code <br/> or pull request"| H["merged with Git"] --> C2["the same tests <br/> after your y"] --> M
    C & B & T & G -.->|failed| F
    S -.->|conflict| F

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class F entry
    class G,S,C,B,T,H,C2 build
    class D focus
    class M result
```

!!! info "How to read the picture"
    | In the picture | Who | Meaning |
    |---|---|---|
    | **Patch verified** | Server | The test of the bug passed on the patch branch |
    | **You choose** | **You** | Only you can start the merge |
    | **CI** | Server | Build and verify the joined source, with the `CI_ID` of the project |
    | **CD** | Server | Bring this build onto the board, with its `CD_ID`. Without a board there is no CD |
    | **CT** | Server | The tests that have found the bug, as often as they ran before |
    | **Whole pipeline** | Server | The pipeline with `Full` in its name, once. It is left out if it has found the bug itself, or if the board has none |
    | **Merged** | Server | Only a passing test is pushed into the branch with the bug |
    | **Merged with Git** | You | Merge in VS Code Source Control or through a GitHub pull request; testing starts after your `y` |

Choose a project by its number, then answer `y` or `n` for each patch that can be merged:

```bash
lnxdev-cli patch merge                          # choose the project
lnxdev-cli patch merge BD-ESP32                 # the project of this board, or the name of a project
lnxdev-cli patch merge PT-UART-001              # only this one
```

In a GitHub issue, after the server asks about the merge in a comment, the owner can add `patch:merge`. This label works only for patches verified since version 0.36.0.

The server refuses local commits that GitHub does not have, uncommitted changes, and Yocto patches. It never force pushes. If there is a conflict or the test fails, the branch with the bug stays as it was, and the patch stays verified. With `push = false` in `[patches]`, the merge stays on the server.

[Patch Results](../tests/patch-results.md) then says **merged into `<branch>`**. The issue gets the label `patch:merged`.

An AI agent never merges a patch. The server merges it after you choose **Target Patch: Merge**, or after you add `patch:merge` in GitHub. You can also merge by hand in VS Code Source Control or with the **merge or pull request** link in Patch Results.

| Question | Answer |
|---|---|
| Which jobs run during the merge? | The pipeline that has found the bug: it has CI, CD, and CT. If a single test has found it, the `CI_ID` and `CD_ID` of the board run first. After it, the whole pipeline of the board |
| Where are their results? | In [CI/CD Results](../tests/ci-cd-results.md) and [CT Results](../tests/ct-results.md), with `PT-… merged` next to them |
| How do I check for a full regression? | The server runs the whole pipeline of the board before it merges: the one with `Full` in its name, such as `PL-ESP32-CI-CD-CT-MULTI-Full-001`. **If it fails, nothing is merged.** A board without one: run its pipelines yourself |
| Several patches at once? | Choose each patch in turn. Each merge runs the whole pipeline with the patches that were merged before |
| **A practice bug?** | Do not merge it. In [esp32-test-firmware](https://github.com/JeonghunLee/esp32-test-firmware), the bugs are only in the branches `practice/…`, and `main` never had them |

## Source in a Build

<br/>

??? tip "VS Code Task: Target Project: Source Changes"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Project: Source Changes`** |
    | **What it does** | Shows what is changed in a project now |
    | **It asks for** | The project (`hello`) |
    | **Then you see** | The branch, the commit, the patches, and the files that are not committed |
    | In a terminal | `lnxdev-cli patch changes --project <PROJECT>` |

??? tip "VS Code Task: Target Project: Changes in a Build"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Target Project: Changes in a Build`** |
    | **What it does** | Shows the same for a build that was kept |
    | **It asks for** | The `CI_ID` (`CI-HELLO-001`), for an older build `CI_ID@<commit>` |
    | **Then you see** | The commit, the patches, and the other changes in this build |
    | In a terminal | `lnxdev-cli patch changes <CI_ID>` |

**Which source is in this build?** For every build of a [`CI_ID`](../pipeline/ci-cd-ct.md#continuous-integration-ci), the [Patch MCP](../tools/sub-mcp.md#patch-mcp) records the commit, the patches in it, and every change that is not committed. So a result still says later what was tested.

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

#### What the Name of a Build Says

The name has the commit:

| Name | Meaning | Can you get this source again? |
|---|---|---|
| `6a48ae7` | Exactly this commit | Yes, from Git |
| **`6a48ae7+3f2c`** | This commit **and changes that are not committed** | Only with the recorded diff |
| `build-1a2b3c4d` | The source is not in Git | No |

The name says **that** something was changed. The record says **what**.

!!! tip "Git source: what if the source is not in Git yet?"
    Run the task `Target Project: Create Git`, or [`lnxdev-cli project init`](../specification/cli-commands.md#lnxdev-cli-project). It stays on this server.

#### Look at the Changes

Ask the agent, or use the command:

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

#### Patches in the Source

Each patch has one of these states:

| State | Meaning |
|---|---|
| **`committed`** | The commit has the change of this patch |
| **`not committed`** | The change is in the files, but not in the commit |
| `changed since` | The patch was committed, and later somebody has changed the same lines |

A patch that is not in the list is not in the source. Only the patches of [this project](#where-it-is-kept) are looked for.

#### What Is Kept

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

!!! danger "Source files: they never go to GitHub"
    The names of the files and the change itself stay on the server. The result pages and the comments in issues show only the name of the build, also with `publish_details = true`. [Patch Results](../tests/patch-results.md) also links the repository, its commits, and the patch file, but only when the project is **public on GitHub** already.

??? question "Source lock: why is there none?"
    The source is only changed with [patches](#options), and a build already reserves the project. A second lock would only make others wait. To know what was changed is enough.

| Limit | Why |
|---|---|
| At most 1 MB of a diff is kept; the list of files is always complete | A generated file can be very large |
| Of a binary file only the name | Its change cannot be read |
| Files that Git ignores are not in it | They are build results |
| Only builds of a `CI_ID` | A build step without one is not kept |

## Where It Is Kept

<br/>

The commit message names both, also with `commit = true`, so that Git still shows years later why a line was changed:

```text
fix: wait for the end of the UART transfer

Bug: BG-UART-001
Patch: PT-UART-001
```

!!! info "Patch files: they are not in the project repository"
    So a patch never shows up there as a changed file. Its number counts for all projects, so `PT-UART-001` exists only once. [Patch Results](../tests/patch-results.md) shows all patches on this site.

The patches of all projects are in one place, next to the projects:

```text
~/workspace/target_projects/
├── my-esp32/                   # the source
└── patch/
    ├── PATCHES.md              # one table with the patches of all projects
    └── my-esp32/
        ├── PT-UART-001.md      # BUG_ID, CT_ID or DV_ID, what it tests, before and after, analysis
        └── PT-UART-001.diff    # the change
```

!!! success "Next"
    All patches with their commits and tests: [Patch Results](../tests/patch-results.md). An example with ten practice bugs: [esp32-test-firmware](https://github.com/JeonghunLee/esp32-test-firmware).
