# Patch Results

<br/>

!!! abstract "Patch Results"
    Every **patch** of a target source: which bug it fixes, which test has found the bug, what the analysis says, and whether the same test passes now.
    [Execution Results](index.md) · [From a Failure to a Patch](../pipeline/overview.md#from-a-failure-to-a-patch) · [Host and Target Management](../host-and-target-management.md)

??? info "State of a patch: proposed → approved → verified → merged, or rejected"
    | State | What it means | Who sets it | Next step |
    |---|---|---|---|
    | **1. proposed** | The bug is analyzed, and the change is written. The source is not changed yet | AI agent, with `propose_patch` | You read it, and approve or reject it |
    | **2. approved** | The step of the **commit**, and of the **push** as an option: the change is applied on a branch of its own | **Only you**: in the GitHub issue, or in a terminal without an issue | The test of the bug runs again |
    | **3. verified** | The test of the bug **ran again** with this commit and passes now, at least as often as before | The server, only with a job that has passed. With Yocto, the AI agent | **Merge or pull request**, see below |
    | **4. merged** | The change is in the branch with the bug, such as `main`. The table says `merged into <branch>` | **Only you**: with the Task `Target Patch: Merge`, the label `patch:merge`, in VS Code by hand, or with a pull request on GitHub | Finished |
    | **rejected** | Not wanted, or it has not helped. It stays, so that nobody tries it again | You or the AI agent | A new patch for the same `BUG_ID` |

    **How do I merge a verified patch?** Choose one way, see [Merge a Patch](../code-modification/patch-management.md#merge-a-patch):

    | Way | What you do | Is it tested again? |
    |---|---|---|
    | **VS Code Task** `Target Patch: Merge` | Choose the project, then `y` or `n` for each patch | **Yes**, also with the whole pipeline of the board, and only pushed if all pass |
    | **GitHub issue** | Add the label `patch:merge` | **Yes**, the same |
    | **Pull request** | Open the link `merge or pull request` in the table, and merge it on GitHub | Not before the merge, only what your repository checks itself. **After it**, start `Target Patch: Merge`: the server notices the merge, and tests it after your `y` |
    | **VS Code**, or `git merge` | [Merge it by hand](../code-modification/patch-management.md#merge-a-patch), such as after a conflict | The same: after the merge, before you push |

    `approved (Issue)`, `approved (Local)`, and `approved (automatic)` say where, see [Approve a Patch](../code-modification/patch-management.md#approve-a-patch).

    **Is an approved patch in Git already?** Yes, as soon as the server has applied it, after your approval: with `commit = true`, the default, it makes the commit. The **push is an option**, [`push = true`](../code-modification/patch-management.md#options) in `[patches]`; without it, you push the branch yourself. The tables have the link to the commit; *not pushed yet* means that GitHub does not have it.

??? question "GitHub Issue and Local: is a patch listed twice?"
    | Table | Which patches | Listed twice |
    |---|---|---|
    | **[GitHub Issue](#github-issue)** | A test of a GitHub issue has found the bug | No, never in Recent |
    | **Statistics**, of both | Counts the patches of its own kind for each repository | No, each patch is counted once |
    | **[Recent Patches](#recent-patches)** | A test on the server itself has found the bug | No, never in GitHub Issue |

## GitHub Issue

<br/>

??? info "Jobs: what is in this table"
    The test of a [GitHub Issue](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues) has failed, an AI agent has found the cause, and this patch corrects it. See [Bug, Issue, and Patch](../host-and-target-management.md).

    To see whether a bug is still there, or whether a patch helps, run its test again, in the same mode and with the present source of the server, with the form [PT Request](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/new?template=pt_request.yml).

    Select the **number** to open the issue, or the **PATCH_ID** to see the patch.

### GitHub Patch Statistics

<!-- issue-continuous-table -->

### GitHub Recent Patches

!!! warning "Merge link: `merge or pull request` works only until the merge"
    | What you do on GitHub | What happens to the link |
    |---|---|
    | **Open a pull request** | It becomes `pull request #<number>` |
    | **Merge** | It is **removed**, and the table says `merged into <branch>`. Only the link of a pull request stays |
    | **Delete the branch** `fix/…` | It does not open any more. So delete the branch **only after the merge** |

    The table changes when the server sends its next results. Until then, the old link is still there.

<!-- issue-table -->

## Local Patch Result

<br/>

??? info "Patches: what is in this table"
    The bug was found in a job on the server itself, without an issue.

    **The two tables below show the same patches.** Recent has one row for each patch, the newest first, and Statistics one row for each repository, with its counts.

### Patch Statistics

??? info "Patch Statistics: Patch Count of each repository"
    Simple statistics: one row for each repository. Patches of GitHub issues are counted in **GitHub Patch Statistics**, with the same columns.

    | Column | Meaning |
    |---|---|
    | **Patch Count** | How many of all patches are verified: `9 / 12, verified` means that this repository has had 12 patches, and 9 of them have passed their test |
    | **Merged** | How many of the verified patches are in the branch with the bug: `2 / 9, merged` means that 7 still wait for [your merge](../code-modification/patch-management.md#merge-a-patch) |
    | **Bugs** | How many of its bugs are fixed: `9 / 10, fixed`. A bug can need several patches, so this number can be lower than that of the patches |
    | **proposed**, **approved**, **rejected** | How many patches are in this state now |
    | **Latest** | The newest patch, and its state |

<!-- continuous-table -->

### Recent Patches

<!-- recent-table -->

??? info "Table: what the columns mean"
    The latest 30, the newest first.

## Explanations

<br/>

??? info "Sections: what each one shows"
    | Section | What it shows |
    |---|---|
    | **[GitHub Issue](#github-issue)** | Patches for a bug that a GitHub issue has found |
    | **[Local Patch Result](#local-patch-result)** | Patches for a bug that was found directly on the server |
    | **[GitHub Patch Statistics](#github-patch-statistics)**, **[Patch Statistics](#patch-statistics)** | Statistics: one row for each repository, with its **Patch Count**, and how many of its bugs are fixed |
    | **[GitHub Recent](#github-recent-patches)**, **[Recent Patches](#recent-patches)** | Each patch, with their logs and commits |

??? info "The tables: what the columns mean"
    | Column | Meaning |
    |---|---|
    | **PATCH_ID, State** | The patch, with a link to its own page, and below it its state. After the merge, also the branch: `merged into <branch>` |
    | **BUG_ID** | The bug that the patch corrects, with a link to its log |
    | **CT_ID or DV_ID** | The tests that have found the bug, and must pass with the patch |
    | **Patch Information** | Select Bug, Analysis, Fix, or Git to open its log when available. **Merge**, when shown, links to the change or names the branch. **JSON** has the patch data |
    | **Target Branch / Commit** | Two lines: **Bug**, the branch and the commit with the bug, and **Patch**, those with the patch as soon as there is one. The repository is behind the link of the **BOARD_ID**. "with changes": something was not committed yet. "not pushed yet": GitHub does not have this commit, so it has no link |
    | **BOARD_ID** | The board on which the patch was tested. The build (`CI_ID`) and the flash (`CD_ID`) of this test are in the [CI/CD Results](ci-cd-results.md), with the `PATCH_ID` |

    The repository, the links to the commits, and the patch file are shown **only if the project is public on GitHub**, and only with `publish_details = true` in `[db_branch]`. The name of a private repository is never sent.

??? info "Logs of a patch: Bug → Analysis → Fix → Git"
    | Log | What it has |
    |---|---|
    | **Bug** | What is wrong, and the whole log of the first test that has failed |
    | **Analysis** | Why it is wrong, and the places in the source |
    | **Fix** | What the patch changes, the change itself, and the result of the test after it |
    | **Git** | State, the steps until now with the place of the approval, such as `approved (issue #197)` or `approved (local)`, and the next step with a link to the change on GitHub, where you can merge it or open a pull request. Then repository, branch, commit, push, merge, pull request, and `FAIL` or `PASS`: with the bug and its analysis, and with the patch. **JSON** has the same for programs |

    The texts are only sent with `publish_details = true` in `[db_branch]`. When this setting is off, **Analysis** appears as plain text, and the other logs have only IDs and results. The change itself is only there if the project is public on GitHub.

??? info "Page of a patch: what it shows"
    Select a **PATCH_ID** in a table: each patch has a page of its own.

    | Part | What it shows |
    |---|---|
    | **Patch Summary** | State, the logs of bug, analysis, fix, and Git, repository, branch, and commits, and the logs of the tests |
    | **CT Results** or **DV Results** | The tests of the bug, before the patch and after it |
    | **Change** | The change itself, only if the project is public on GitHub |
    | **How to Apply It** | The commands: on the server, and in your own copy of a public project. A rejected patch says that it must not be applied |

    The result **before** is from the job in which the bug was found, and the result **after** from the job that has verified the patch.

??? info "Patch files: where they are kept"
    | Place | Has | For |
    |---|---|---|
    | **Server**, `target_projects/patch/PATCHES.md` | One table with the patches of all projects | You and the AI agents |
    | **Server**, `target_projects/patch/<PROJECT>/` | `<PATCH_ID>.md` with the bug, the tests, and the analysis, and `<PATCH_ID>.diff` with the change | The same, with every detail |
    | **Server**, `result/<BOARD_ID>/patches/<PATCH_ID>/patch.json` | The same as data | The MCP server: all branches of the project share it |
    | **This page** | A summary. The change itself only if the project is public on GitHub | Everyone, also without the project |

    **This page is updated** with each result that is sent with `--publish`, or at once with:

    ```bash
    lnxdev-cli config --server --publish
    ```

!!! danger "Public page: what everybody can see"
    The **change itself is only sent if the project is public on GitHub already**, as `<PATCH_ID>.diff`. That of a private project never leaves the server. The title of the bug, the analysis, the places in the source, the fix, the names of the project and of its branches, and its address on GitHub are sent only with `publish_details = true` in `[db_branch]`. Without it, this page shows the IDs, the tests, and their results, and says *Only on the server*.

??? info "DB Branch: where the results of a server are"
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

??? note "Picture: what it shows"
    A patch never stands alone: it always has the test that has found the bug, and the same test has to pass afterwards. The record is in your project, and a summary of it is on this page.
