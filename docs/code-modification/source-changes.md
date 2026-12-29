# Source Changes

<br/>

!!! abstract "Source Changes"
    **Which source is in this build?** For every build of a `CI_ID`, the [Patch MCP](../tools/sub-mcp.md#patch-mcp) records the commit, the patches in it, and every change that is not committed. So a result still says later what was tested.
    [PATCH Management](patch-management.md) · [Approval & Verification](approval-verification.md) · [CI](../pipeline/ci.md)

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

## What the Name of a Build Says

<br/>

| Name | Meaning | Can you get this source again? |
|---|---|---|
| `6a48ae7` | Exactly this commit | Yes, from Git |
| **`6a48ae7+3f2c`** | This commit **and changes that are not committed** | Only with the recorded diff |
| `build-1a2b3c4d` | The source is not in Git | No |

The name says **that** something was changed. The record says **what**.

!!! tip "The source is not in Git yet?"
    Run the task `Project: Create Git`, or [`lnxdev-cli project init`](../specification/cli-commands.md#lnxdev-cli-project). It stays on this server.

## Look at the Changes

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

## Where It Is Kept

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

!!! question "Why no lock for the source?"
    The source is only changed with [patches](patch-management.md), and a build already reserves the project. A second lock would only make others wait. To know what was changed is enough.

!!! success "Next"
    How a patch gets into the source: [PATCH Management](patch-management.md).
