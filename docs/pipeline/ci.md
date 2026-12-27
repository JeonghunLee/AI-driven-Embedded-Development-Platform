# Continuous Integration (CI)

<br/>

!!! abstract "Continuous Integration (CI)"
    Builds the source after each change and checks the result. **No board is needed.**
    [Overview](overview.md) · [CD](cd.md) · [Toolchains](../toolchains.md)

```mermaid
flowchart LR
    SRC["Source"] --> B["BUILD"]
    B --> C["Check the build <br/> size, unit test, memory"]
    C --> ID["Build with <br/> a BUILD ID"]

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
    | [BUILD ID](overview.md#build-id) | **Planned:** the name of this build in CD, CT, and the report |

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
