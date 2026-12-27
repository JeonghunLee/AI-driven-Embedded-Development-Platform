# Continuous Integration (CI)

<br/>

!!! abstract "Continuous Integration (CI)"
    Builds and verifies the source after each change, before it is integrated into `main`. **No board is needed.** Its name is a [`CI_ID`](overview.md#four-ids).
    [Overview](overview.md) · [CD](cd.md) · [Toolchains](../toolchains.md)

```mermaid
flowchart LR
    SRC["Source"] --> B["BUILD"]
    B --> C["Check the build <br/> size, unit test, memory"]
    C --> ID["Kept build <br/> for CD"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class SRC entry
    class B focus
    class C build
    class ID result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Build** | The [toolchain](../toolchains.md) turns the source into firmware or a program |
    | Check the build | What can be found without a board, in seconds |
    | Kept build | CI keeps the build, so that [CD needs nothing else](overview.md#from-ci-to-cd) |

## What CI Checks

<br/>

| Check | Step | Finds |
|---|---|---|
| **Does it build?** | `step build make` | Errors and warnings of the compiler |
| **Is it small enough?** | `step size --max .text=2000 arm-none-eabi-size -A hello.elf` | Firmware that grows too much |
| **Does the logic work?** | `step unit build/test_ring` | Mistakes that need no hardware |
| **Is memory used rightly?** | `step memory --with memcheck build/test_ring` | Leaks, and access outside the memory |
| **Do threads disturb each other?** | `step threads --with helgrind build/test_ring` | Data that is used without a lock |

Ready examples: `Firmware-Size`, and `C-Check` with all of them, see [Pipeline Runner](../tools/pipeline.md#configure).

## Define a CI_ID

<br/>

A `CI_ID` is `CI`, a group, and a number, as a `TEST_ID` is `CT`, a group, and a number. These are ready:

<!-- ids -->

| CI_ID | Builds and verifies |
|---|---|
| `CI-C-001` | C library: size, unit test, memory, threads, coverage |
| `CI-ESP32-001` | Firmware of the real ESP32 |
| `CI-ESP32-002` | Firmware of the virtual ESP32 |
| `CI-HELLO-001` | Example firmware and its size |

<!-- /ids -->

Every `CI_ID` and `CD_ID` is in one file, `mcp/pipeline_runner/ci_cd_ids.toml`:

```toml
[CI-HELLO-001]
description = "Example firmware and its size"
steps = [
    "build make",
    "size --max .text=2000 arm-none-eabi-size -A hello.elf",
]
firmware = "hello.elf"
```

| Setting | Meaning | Default |
|---|---|---|
| **`steps`** | What it does, in this order. Each one is written as after `step` in a [script](../tools/pipeline.md#steps), but without a shell | Needed |
| **`firmware`** | The file that CD flashes | None, for a program of Linux |
| `keep` | Other files that CD needs, such as `"build/*.bin"` | None. One of `firmware` and `keep` is needed |
| `directory` | Where the source is | `directory` in `pipeline_runner.toml` |
| `description` | For lists and forms | Empty |

Then build, verify, and keep it:

```bash
lnxdev-pipeline run CI-HELLO-001
```

| Integration | Who |
|---|---|
| **Build and verify** the work branch | The `CI_ID` |
| **Merge** it into `main` | The AI agent or you, only after the `CI_ID` has passed |

## Two Kinds of CI

<br/>

They are easily mixed up:

| | CI of your project | CI of this server |
|---|---|---|
| **Checks** | Your firmware | The source of the MCP server |
| **Runs on** | The Linux development server | A computer of GitHub |
| **Started by** | `lnxdev-pipeline`, an agent, or a [GitHub issue](../tools/repeat-tests.md) | Every push to GitHub |
| **With pytest** | Only if you add unit tests | **Yes**, all tests of `mcp/unittest/` |
| **Real board** | Follows in CD and CT | **Never**: GitHub has none |

!!! success "Next"
    Bring the build onto the board: [Continuous Deployment (CD)](cd.md).
