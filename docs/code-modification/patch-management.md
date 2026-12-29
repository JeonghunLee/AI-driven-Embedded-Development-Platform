# PATCH Management

<br/>

!!! abstract "PATCH Management"
    A `PATCH_ID` is the change of your source that fixes one [`BUG_ID`](bug-management.md). It is created from this bug, as a proposal, and is applied **only after your approval**, unless you have chosen automatic. It stays with your project afterwards.
    [Code Modification](../code-modification.md) · [Approval & Verification](approval-verification.md) · [Patch Results](../tests/patch-results.md)

```mermaid
flowchart LR
    B["BUG_ID"] --> H["AI Agent <br/> analyzes it"] --> P["PATCH_ID <br/> proposed"] -->|YOU approve| A["APPROVED"]
    A --> S["SOURCE <br/> apply_patch, <br/> on a branch"] -->|tests passed| V["verified"]
    A --> Y["YOCTO <br/> apply_patch, only adds <br/> the patch file"] -->|tests passed| V
    P -->|you refuse| R["rejected"]
    S & Y -->|did not help| R

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class B,H,P entry
    class A focus
    class S,Y build
    class V,R result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **approved** | With `approval = "ask"`, only you can bring a patch into this state. Before it, the source is not changed |
    | **Source** or **Yocto** | Two ways to apply it. You choose one in the settings |
    | verified | The server accepts it only after the tests of the bug have passed |
    | rejected | You did not want it, or it did not help. The record stays, so nobody proposes it again |

## States

<br/>

| State of a patch | Meaning |
|---|---|
| **proposed** | Waits for your approval |
| **approved** | May be applied. The history of the patch says when and on which branch this was done |
| **verified** | The tests of the bug have passed, each at least as often as it ran before, with a [build that has the patch](approval-verification.md#what-the-server-checks) |
| **rejected** | Not approved, or it has not helped. It stays, so that nobody tries it again |

## Tools

<br/>

| MCP tool | Purpose |
|---|---|
| **`propose_patch`** | Write the proposal: one sentence, and the change as a diff. The source stays as it is |
| **`apply_patch`** | Apply an approved patch in the project, as the options below say |
| **`update_patch`** | Record `verified` or `rejected`, see [Approval & Verification](approval-verification.md) |

In a terminal, [`lnxdev-cli patch`](../specification/cli-commands.md#lnxdev-cli-patch) shows, approves, and rejects patches. In VS Code, these are the tasks `Patch: List` and `Patch: Approve`.

## Options

<br/>

They are in `~/workspace/mcp/configs/server.toml` and apply to the **source of the target board**, in `target_projects/`, never to this MCP server:

```toml
[patches]
approval = "ask"
apply = "source"
branch = true
commit = false
push = false
```

| Option | Value | What happens |
|---|---|---|
| **`approval`** | **`"ask"`** (default) | You approve each patch with `lnxdev-cli patch approve <PATCH_ID>` |
| | `"auto"` | A patch is approved at once, and nobody is asked. The history of the patch says so |
| **`apply`** | **`"source"`** (default) | The files of the source are changed |
| | `"yocto"` | Only the patch file is added to a recipe. The source stays as it is |
| **`branch`** | **`true`** (default) | Each patch gets a branch of its own, such as `fix/pt-uart-001`, from the present commit |
| | `false` | The branch that is checked out is used |
| **`commit`** | **`false`** (default), `true` | Commit the change |
| **`push`** | **`false`** (default), `true` | Push the branch to `origin`. Needs `commit = true` |

!!! danger "What `auto` means"
    The AI agent then changes your source without a question. A real board is still flashed only with [your approval](approval-verification.md#what-needs-your-approval). Merging is never automatic.

!!! info "When `apply_patch` refuses"
    | Situation | Why |
    |---|---|
    | The patch is not `approved` | Only an approved patch may be applied |
    | The project has changes that are not committed | They can be yours or those of another agent |
    | Another agent has reserved the project, or a build or pipeline runs in it | Both would work with a source that changes in between |
    | The patch does not fit the source | It was written for another commit. Nothing is changed |

### Yocto

<br/>

Yocto applies patches itself while it builds. So the patch is only added, and that is all:

```text
meta-app/recipes-app/hello/
├── hello_%.bbappend              # gets the line SRC_URI += "file://PT-UART-001.patch"
└── files/
    └── PT-UART-001.patch         # new
```

The agent names the recipe, `apply_patch(patch_id="PT-UART-001", recipe="meta-app/recipes-app/hello/hello_%.bbappend")`. It has to be in the project. A `.bbappend` without `FILESEXTRAPATHS` gets this line too, because Yocto would not find the file otherwise.

!!! note "Paths in the patch"
    Yocto applies it in the source folder of the recipe (`S`). So the paths in the diff start there, such as `a/src/uart.c`.

!!! success "Tried with a real Yocto build"
    On 2026-12-28 with Yocto 5.0 (scarthgap) and a small recipe `hello`, whose program had a wrong greeting.

    | Step | Result |
    |---|---|
    | `bitbake hello` without the patch | Built, from the source with `puts("helo")` |
    | The function behind `apply_patch`, with the recipe | Wrote the two files above, on the branch `fix/pt-hello-001` |
    | `bitbake hello` again | `Applying patch 'PT-HELLO-001.patch'`, and the new program prints `hello` |

    **Not tried:** an image with the program on a real board.

## Where It Is Kept

<br/>

The commit message names both, also with `commit = true`, so that Git still shows years later why a line was changed:

```text
fix: wait for the end of the UART transfer

Bug: BG-UART-001
Patch: PT-UART-001
```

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

!!! info "They are not in the repository of the project"
    So a patch never shows up there as a changed file. Its number counts for all projects, so `PT-UART-001` exists only once. [Patch Results](../tests/patch-results.md) shows all patches on this site.

!!! success "Next"
    How a patch becomes `verified`: [Approval & Verification](approval-verification.md).
