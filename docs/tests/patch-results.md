# Patch Results

<br/>

!!! abstract "Patch Results"
    Every **patch** of a target source: which bug it fixes, which test has found the bug, what the analysis says, and whether the same test passes now.
    [Execution Results](index.md) · [From a Failure to a Patch](../pipeline/overview.md#from-a-failure-to-a-patch) · [Code Modification](../code-modification.md)

??? info "State of a patch: proposed → approved → verified, or rejected"
    | State | What it means | Who sets it | Next step |
    |---|---|---|---|
    | **1. proposed** | The bug is analyzed, and the change is written. The source is not changed yet | AI agent, with `propose_patch` | You read it, and approve or reject it |
    | **2. approved** | The step of the **commit**, and of the **push** as an option: the change is applied on a branch of its own | **Only you**, with `lnxdev-cli patch approve` | The test of the bug runs again |
    | **3. verified** | The test of the bug **ran again** with this commit and passes now, at least as often as before | AI agent, only with a job that has passed | Finished |
    | **rejected** | Not wanted, or it has not helped. It stays, so that nobody tries it again | You or the AI agent | A new patch for the same `BUG_ID` |

    With `approval = "auto"` in `[patches]`, step 2 needs no answer from you.

    **Is an approved patch in Git already?** Yes, as soon as the AI agent has used `apply_patch`: with `commit = true`, the default, it makes the commit. The **push is an option**, [`push = true`](../code-modification/patch-management.md#options) in `[patches]`; without it, you push the branch yourself. **With the patch** has the link to the commit; *not pushed yet* means that GitHub does not have it.

??? question "GitHub Issue and Local: is a patch listed twice?"
    | Table | Which patches | Listed twice |
    |---|---|---|
    | **[GitHub Issue](#github-issue)** | A test of a GitHub issue has found the bug | No, never in Recent |
    | **[Continuous Patches](#continuous-patches)** | Both kinds, because it counts all patches of a repository | Only as a number |
    | **[Recent Patches](#recent-patches)** | A test on the server itself has found the bug | No, never in GitHub Issue |

## Patches and Commits

<br/>

??? info "Patches and Commits: what the columns mean"
    | Column | Meaning |
    |---|---|
    | **PATCH_ID** | The patch, with a link to [its own page](#page-of-a-patch) |
    | **Repository** | Where the source is on GitHub |
    | **With the bug** | The commit that was built when the test has failed, and its branch. "with changes": something was not committed yet |
    | **With the patch** | The commit that has the correction, and its branch. "not pushed yet": GitHub does not have this commit, so it has no link |
    | **Patch file** | The same change as its commit. It is there before the approval too |
    | **BUG_ID** | The bug that the patch corrects, with a link to its log |
    | **Patch Information** | Four [logs](#logs-of-a-patch), in the order of the work: Bug → Analysis → Fix → Git |

    The repository, the links to the commits, and the patch file are shown **only if the project is public on GitHub**, and only with `publish_details = true` in `[db_branch]`. The name of a private repository is never sent.

<!-- commit-table -->

## Logs of a Patch

<br/>

The tables have the column **Patch Information**: Bug → Analysis → Fix → Git. Select a **log** to read it. The **BUG_ID** leads to the log of the bug too.

| Log | What it has |
|---|---|
| **Bug** | What is wrong, the job that has failed, **repository, branch, commit, and whether it is pushed**, the result of the test before the patch, and the **whole log of the first run that has failed**. It stays, also when the patch is verified |
| **Analysis** | Why it is wrong, and the places in the source |
| **Fix** | What the patch changes, the result of the test after the patch, and the change itself |
| **Git** | **Where the patch is in Git**: repository, and for the commit with the bug and the one with the patch its branch, whether it is pushed, and `FAIL` or `PASS` of the test. The one with the patch also has its merge and its pull request |

**Repository, Commit** has the commit with the bug, and below it the one with the patch, as soon as there is one.

The [page of the patch](#page-of-a-patch) has the logs of the tests, **`FAIL Log`** with the bug and **`PASS Log`** with the patch.

**JSON**, next to the log **Git**, has the same for programs: `repository`, and for each of the two commits `branch`, `commit`, `push`, and `result`. The commit with the patch also has `merge`, the branch into which it was merged, and `pull_request`. `null` means not known, or not there.

??? info "Logs of a Patch: what is only on the server"
    The texts are only sent with `publish_details = true` in `[db_branch]`; without it, **Analysis** shows `-`, and the others have only IDs and results. The change itself is only there if the project is public on GitHub.

## GitHub Issue

<br/>

<!-- issue-table -->

??? info "About these jobs"
    The test of a [GitHub Issue](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues) has failed, an AI agent has found the cause, and this patch corrects it. See [Bug, Issue, and Patch](../code-modification.md).

    To see whether a bug is still there, or whether a patch helps, run its test again with the form [PT Request](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/new?template=pt_request.yml).

    Select the **number** to open the issue, or the **PATCH_ID** to see the patch.

## Local Patch Result

<br/>

??? info "About these patches"
    The bug was found in a job on the server itself, without an issue.

    **The two tables below repeat each other.** Recent has one row for each patch, the newest first, and Continuous one row for each repository, with its counts.

### Continuous Patches

??? info "Continuous Patches: Patch Count of each repository"
    Simple statistics: one row for each repository, also with the patches of GitHub issues.

    | Column | Meaning |
    |---|---|
    | **Patch Count** | How many of all patches are verified: `9 / 12, verified` means that this repository has had 12 patches, and 9 of them have passed their test |
    | **Bugs** | How many of its bugs are fixed: `9 / 10, fixed`. A bug can need several patches, so this number can be lower than that of the patches |
    | **proposed**, **approved**, **rejected** | How many patches are in this state now |
    | **Latest** | The newest patch, and its state |

<!-- continuous-table -->

### Recent Patches

<!-- recent-table -->

??? info "About this table"
    The latest 30, the newest first.

## Page of a Patch

<br/>

Select a **PATCH_ID** in a table: each patch has a page of its own.

| Part | What it shows |
|---|---|
| **Patch Summary** | State, the [logs](#logs-of-a-patch) of bug, analysis, fix, and Git, repository, branch, and commits, and the logs of the tests |
| **CT Results** or **DV Results** | The tests of the bug, before the patch and after it |
| **Change** | The change itself, only if the project is public on GitHub |
| **How to Apply It** | The commands: on the server, and in your own copy of a public project. A rejected patch says that it must not be applied |

??? info "Before and after: which jobs"
    The result **before** is from the job in which the bug was found, and the result **after** from the job that has verified the patch.

## Where They Are Kept

<br/>

| Place | Has | For |
|---|---|---|
| **Server**, `target_projects/patch/PATCHES.md` | One table with the patches of all projects | You and the AI agents |
| **Server**, `target_projects/patch/<PROJECT>/` | `<PATCH_ID>.md` with the bug, the tests, and the analysis, and `<PATCH_ID>.diff` with the change | The same, with every detail |
| **Server**, `result/<BOARD_ID>/patches/<PATCH_ID>/patch.json` | The same as data | The MCP server: all branches of the project share it |
| **This page** | A summary. The change itself only if the project is public on GitHub | Everyone, also without the project |

??? info "When this page is updated"
    With each result that is sent with `--publish`, or at once with:

    ```bash
    lnxdev-cli config --server --publish
    ```

!!! danger "This page can be public"
    The **change itself is only sent if the project is public on GitHub already**, as `<PATCH_ID>.diff`. That of a private project never leaves the server. The title of the bug, the analysis, the places in the source, the fix, the names of the project and of its branches, and its address on GitHub are sent only with `publish_details = true` in `[db_branch]`. Without it, this page shows the IDs, the tests, and their results, and says *Only on the server*.

## Explanations

<br/>

??? info "What each section shows"
    | Section | What it shows |
    |---|---|
    | **[Patches and Commits](#patches-and-commits)** | The name of each patch, its repository, and its two commits with their branches: with the bug, and with the correction |
    | **[Logs of a Patch](#logs-of-a-patch)** | What the logs of the bug, the analysis, the fix, and Git have |
    | **[GitHub Issue](#github-issue)** | Patches for a bug that a GitHub issue has found |
    | **[Local Patch Result](#local-patch-result)** | Patches for a bug that was found directly on the server |
    | **[Continuous Patches](#continuous-patches)** | Statistics: one row for each repository, with its **Patch Count**, and how many of its bugs are fixed |
    | **[Recent Patches](#recent-patches)** | The latest 30, with their logs and commits |
    | **[Page of a Patch](#page-of-a-patch)** | Its logs, its tests before and after, and **how to apply it** |
    | **[Where They Are Kept](#where-they-are-kept)** | In your project, on the server, and on this site |

??? info "DB Branch and server"
    Each server stores its results in its own [DB Branch](index.md#server-and-db-branch).

    <!-- db-list -->

    <!-- server-list -->

```mermaid
flowchart LR
    T["CT_ID or DV_ID <br/> failed"] --> B["BUG_ID <br/> analysis"]
    B --> P["PATCH_ID <br/> fix"]
    P --> V["Same test <br/> passed"]
    P --> F["On the server <br/> target_projects/patch/"]
    V --> S["Patch Results <br/> this page"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class T,B entry
    class P focus
    class V,F,S result
```

??? note "What the picture shows"
    A patch never stands alone: it always has the test that has found the bug, and the same test has to pass afterwards. The record is in your project, and a summary of it is on this page.
