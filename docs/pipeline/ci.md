# Continuous Integration (CI)

<br/>

!!! abstract "Continuous Integration (CI)"
    Builds and verifies the source after each change, before it is integrated into `main`. **No board is needed.** Its name is a [`CI_ID`](../id-structure.md#all-ids).
    [Overview](overview.md) · [CD](cd.md) · [Toolchains](../toolchains.md)

```mermaid
flowchart LR
    subgraph REQ["REQUEST: one of these"]
        RA["AI Agent <br/> through SSH"]
        RG["GitHub Issue <br/> label CI_ID:CI-ESP32-001"]
        RP["Command, comes last <br/> lnxdev-cli run <br/> CI-ESP32-001"]
    end
    RA & RG & RP --> MAIN["MAIN MCP <br/> registers the job, <br/> no board needed"]
    MAIN -.- SUB["Sub MCPs <br/> left out here"]
    MAIN ==>|start| B["BUILD"]
    SRC["Source"] --> B
    B --> C["Check the build <br/> size, unit test, memory"]
    C --> ID["Kept build <br/> for CD"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef skip fill:none,stroke:#868e96,stroke-dasharray:5 5
    class SUB skip
    class SRC,RA,RG,RP entry
    class MAIN focus
    class B,C build
    class ID result
    style REQ fill:#1c7ed611,stroke:#1c7ed6,stroke-width:2px
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Request** | An agent asks with `run_pipeline` or [`build_project`](../tools/sub-mcp.md#build-mcp), an issue with its label, and you with the command |
    | **Main MCP** | Takes every request, no matter who asks. It registers the job and lets it start when nothing that it needs is in use; otherwise the request waits or is refused |
    | Sub MCPs, dotted | Left out: a pipeline runs its steps itself. The Sub MCPs of its area only show the status `pipeline` |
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

Ready examples: `PL-Firmware-Size`, and `PL-C-Check` with all of them, see [Pipeline Runner](../tools/pipeline-runner.md#configure).

## Define a CI_ID

<br/>

A `CI_ID` is `CI`, a group, and a number, as a `CT_ID` is `CT`, a group, and a number. These are ready:

<!-- ids -->

| CI_ID | Builds and verifies |
|---|---|
| `CI-C-001` | C library: size, unit test, memory, threads, coverage |
| `CI-ESP32-001` | Firmware of the real ESP32 |
| `CI-ESP32-002` | Firmware of the virtual ESP32 |
| `CI-ESP32S3-001` | Firmware of the real ESP32-S3 |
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
| **`steps`** | What it does, in this order. Each one is written as after `step` in a [script](../tools/pipeline-runner.md#steps), but without a shell | Needed |
| **`firmware`** | The file that CD flashes | None, for a program of Linux |
| `keep` | Other files that CD needs, such as `"build/*.bin"` | None. One of `firmware` and `keep` is needed |
| `directory` | Where the source is | `directory` in `pipeline_runner.toml` |
| `description` | For lists and forms | Empty |
| `environment` | What it builds with, [see below](#environment-of-a-ci_id) | Nothing is checked |

Then the AI agent builds, verifies, and keeps it with `build_project("CI-HELLO-001")`.

| Integration | Who |
|---|---|
| **Build and verify** the work branch | The `CI_ID` |
| **Merge** it into `main` | The AI agent or you, only after the `CI_ID` has passed |

## Environment of a CI_ID

<br/>

The same source gives another firmware with another compiler. Each `CI_ID` therefore names what it builds with:

```toml
[CI-ESP32-001.environment]
toolchain = "ESP-IDF 6.1.1"
programs = { "idf.py" = "v6.1.1" }
variables = { IDF_TARGET = "esp32" }
```

| Setting | Meaning | Default |
|---|---|---|
| `toolchain` | Its name, for people | Empty |
| `programs` | Each program that is needed, and what the output of `--version` must contain. `""` accepts every version | None |
| `variables` | Environment variables for the steps | None |
| `tools` | Without [Docker](../toolchains.md#build-in-docker): folders that are searched for programs first, to use [another version](../toolchains.md#add-your-own) than the other pipelines | Those of the pipelines |

| When | What happens |
|---|---|
| **Before the build** | The step `environment` starts each program with `--version`. If one is missing or has the wrong version, nothing is built |
| **After the build** | The versions that were really found are kept with the build in `build.json` |
| **In CD** | `build.json` of the kept build shows with what the firmware was built |

!!! tip "Built in Docker"
    When a `Dockerfile` in `target_dockers/` names the project, the steps run in this container, and the programs are checked there. It gets only the `variables` of this table, `--with` is refused, and a CI_ID with its own `tools` is built without Docker. See [Build in Docker](../toolchains.md#build-in-docker).

!!! warning "Never a secret"
    The variables are kept with every build. A name such as `API_TOKEN` or `PASSWORD` is refused.

## Two Kinds of CI

<br/>

They are easily mixed up:

| | CI of your project | CI of this server |
|---|---|---|
| **Checks** | Your firmware | The source of the MCP server |
| **Runs on** | The Linux development server | A computer of GitHub |
| **Started by** | An agent or a [GitHub issue](../tools/github-issue-driven-workflow.md) | Every push to GitHub |
| **With pytest** | Only if you add unit tests | **Yes**, all tests of `mcp/unittest/`; not on a branch that changes only documents |
| **Real board** | Follows in CD and CT | **Never**: GitHub has none |

!!! success "Next"
    Bring the build onto the board: [Continuous Deployment (CD)](cd.md).
