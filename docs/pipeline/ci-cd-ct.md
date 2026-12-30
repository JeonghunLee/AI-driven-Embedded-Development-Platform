# CI/CD/CT

<br/>

!!! abstract "CI/CD/CT"
    The three stages, always in this order: **CI** builds and verifies, **CD** brings this build onto the board, and **CT** tests the board.
    [Overview](overview.md) · [Pipeline Runner](../tools/pipeline-runner.md) · [Toolchains](../toolchains.md) · [Target Boards](../target-boards.md)

!!! info "CI/CD/CT pictures: the same in all three pictures"
    | In the picture | Meaning |
    |---|---|
    | **Main MCP** | Takes every request, no matter who asks. It registers the job and lets it start when nothing that it needs is in use; otherwise the request waits or is refused |
    | Sub MCPs, dotted | Left out: a pipeline runs its steps itself. The Sub MCPs of its area only show `used` or `busy`, with the run |

| Stage | Name | Board |
|---|---|---|
| **[CI](#continuous-integration-ci)** | [`CI_ID`](../id-structure.md#all-ids) | Not needed |
| **[CD](#continuous-deployment-cd)** | [`CD_ID`](../id-structure.md#all-ids) | Virtual or real |
| **[CT](#continuous-testing-ct)** | [`CT_ID`](../id-structure.md#all-ids) | Virtual, real, or none (`NoBoard`) |

## Continuous Integration (CI)

<br/>

Builds and verifies the source after each change, before it is integrated into `main`. **No board is needed.**

```mermaid
flowchart LR
    subgraph REQ["REQUEST: one of these"]
        RA["AI Agent <br/> through SSH"]
        RG["GitHub Issue <br/> label CI_ID:CI-ESP32-001"]
        RP["Command, comes last <br/> lnxdev-cli run <br/> CI-ESP32-001"]
    end
    RA & RG & RP --> MAIN["MAIN MCP <br/> registers the job <br/> CI_ID and source <br/> no channel"]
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
    | **Build** | The [toolchain](../toolchains.md) turns the source into firmware or a program |
    | Check the build | What can be found without a board, in seconds |
    | Kept build | CI keeps the build, so that [CD needs nothing else](overview.md#from-ci-to-cd) |

#### What CI Checks

Each check is one step:

| Check | Step | Finds |
|---|---|---|
| **Does it build?** | `step build make` | Errors and warnings of the compiler |
| **Is it small enough?** | `step size --max .text=2000 arm-none-eabi-size -A hello.elf` | Firmware that grows too much |
| **Does the logic work?** | `step unit build/test_ring` | Mistakes that need no hardware |
| **Is memory used rightly?** | `step memory --with memcheck build/test_ring` | Leaks, and access outside the memory |
| **Do threads disturb each other?** | `step threads --with helgrind build/test_ring` | Data that is used without a lock |

Ready examples: `PL-NoBoard-CI-Size-001`, and `PL-NoBoard-CI-CT-MULTI-Check-001` with all of them, see [Pipeline Runner](../tools/pipeline-runner.md#configure).

### Define a CI_ID

A `CI_ID` is `CI`, a group, and a number, as a `CT_ID` is `CT`, a group, and a number. These are ready:

<!-- ids:CI_ID -->

| CI_ID | Builds and verifies |
|---|---|
| `CI-C-001` | C library: size, unit test, memory, threads, coverage |
| `CI-ESP32-001` | Firmware of the real ESP32 |
| `CI-ESP32-002` | Firmware of the virtual ESP32 |
| `CI-ESP32S3-001` | Firmware of the real ESP32-S3 |
| `CI-HELLO-001` | Example firmware and its size |

<!-- /ids:CI_ID -->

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

<!-- --8<-- [start:ci-id-settings] -->
| Setting | Meaning | Default |
|---|---|---|
| **`steps`** | What it does, in this order. Each one is written as after `step` in a [script](../tools/pipeline-runner.md#steps), but without a shell | Needed |
| **`firmware`** | The file that CD flashes | None, for a program of Linux |
| **`build_folder`** | The only folder that its steps write into, such as `"build-s3"`; `firmware` and `keep` are in it. Then other `CI_ID`s of the same source are built **at the same time** | None: the whole source is reserved |
| `keep` | Other files that CD needs, such as `"build/*.bin"` | None. One of `firmware` and `keep` is needed |
| `directory` | Where the source is | `directory` in `pipeline_runner.toml` |
| `description` | For lists and forms | Empty |
| `environment` | What it builds with, [see below](../pipeline/ci-cd-ct.md#environment-of-a-ci_id) | Nothing is checked |
<!-- --8<-- [end:ci-id-settings] -->

Then the AI agent builds, verifies, and keeps it with `build_project("CI-HELLO-001")`.

| Integration | Who |
|---|---|
| **Build and verify** the work branch | The `CI_ID` |
| **Merge** it into `main` | The AI agent or you, only after the `CI_ID` has passed |

### Environment of a CI_ID

The same source gives another firmware with another compiler. Each `CI_ID` therefore names what it builds with:

```toml
[CI-ESP32-001.environment]
toolchain = "ESP-IDF 6.1.1"
programs = { "idf.py" = "v6.1.1" }
variables = { IDF_TARGET = "esp32" }
```

<!-- --8<-- [start:ci-id-environment] -->
| Setting | Meaning | Default |
|---|---|---|
| `toolchain` | Its name, for people | Empty |
| `programs` | Each program that is needed, and what the output of `--version` must contain. `""` accepts every version | None |
| `variables` | Environment variables for the steps | None |
| `tools` | Without [Docker](../toolchains.md#build-in-docker): folders that are searched for programs first, to use [another version](../toolchains.md#add-your-own) than the other pipelines | Those of the pipelines |
<!-- --8<-- [end:ci-id-environment] -->

!!! tip "Docker environment: built in Docker"
    When a `Dockerfile` in `target_dockers/` names the project, the steps run in this container, and the programs are checked there. It gets only the `variables` of this table, `--with` is refused, and a CI_ID with its own `tools` is built without Docker. See [Build in Docker](../toolchains.md#build-in-docker).

!!! warning "Build variables: never a secret"
    The variables are kept with every build. A name such as `API_TOKEN` or `PASSWORD` is refused.

| When | What happens |
|---|---|
| **Before the build** | The step `environment` starts each program with `--version`. If one is missing or has the wrong version, nothing is built |
| **After the build** | The versions that were really found are kept with the build in `build.json` |
| **In CD** | `build.json` of the kept build shows with what the firmware was built |

#### Two Kinds of CI

They are easily mixed up:

| | CI of your project | CI of this server |
|---|---|---|
| **Checks** | Your firmware | The source of the MCP server |
| **Runs on** | The Linux development server | A computer of GitHub |
| **Started by** | An agent or a [GitHub issue](../tools/github-issue-driven-workflow.md) | Every push to GitHub |
| **With pytest** | Only if you add unit tests | **Yes**, all tests of `mcp/unittest/`; not on a branch that changes only documents |
| **Real board** | Follows in CD and CT | **Never**: GitHub has none |

## Continuous Deployment (CD)

<br/>

Brings the build of CI onto the board and makes sure that it starts.

```mermaid
flowchart LR
    subgraph REQ["REQUEST: one of these"]
        RA["AI Agent <br/> through SSH"]
        RG["GitHub Issue <br/> label CD_ID:CD-ESP32-001"]
        RP["Command, comes last <br/> lnxdev-cli run <br/> CD-ESP32-001"]
    end
    RA & RG & RP --> MAIN["MAIN MCP <br/> registers the job <br/> channels of the board <br/> phase: busy"]
    MAIN -.- SUB["Sub MCPs <br/> left out here"]
    MAIN ==>|board is reserved| F["DEPLOY <br/> AND FLASH"]
    B["Build <br/> of CI"] --> F
    F --> S["Board starts"]
    S --> CT["CT"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef skip fill:none,stroke:#868e96,stroke-dasharray:5 5
    class SUB skip
    class B,RA,RG,RP entry
    class F,S build
    class MAIN focus
    class CT result
    style REQ fill:#1c7ed611,stroke:#1c7ed6,stroke-width:2px
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Request** | An agent asks with `run_pipeline`, an issue with its label, and you with the command. A real board needs your approval |
    | **Reserve the board** | An issue, a command, and `delegate_work` do it by themselves. Before `run_pipeline`, the agent calls `lock_device`. Nobody else uses the board until the end of the run: that of CT, or that of CD if it runs alone |
    | **Deploy and flash** | *Deploy* copies files to a board with Linux; *flash* writes firmware into the memory of the board |
    | Board starts | A text on the UART shows it |

#### Ways to the Board

The board decides the way:

| Board | Way | Step |
|---|---|---|
| **Virtual** | QEMU loads the firmware | `step flash` |
| **Real, with a debug probe** | OpenOCD writes the flash through JTAG | `step flash` |
| **Real ESP32, without a debug probe** | `esptool` writes the flash through USB-UART | `step flash` |
| **Real, with Linux** | SSH copies the files | `step deploy scp app root@board.example:/usr/bin/` |

Then `step boot --expect "boot" --timeout 30` waits until the board has started.

### Define a CD_ID

A `CD_ID` names a board and the `CI_ID` whose build it gets. These are ready:

<!-- ids:CD_ID -->

| CD_ID | What it does | Build of | Board |
|---|---|---|---|
| `CD-ESP32-001` | Firmware onto the real ESP32, through JTAG | CI-ESP32-001 | **BD-ESP32** (real) |
| `CD-ESP32-002` | Firmware onto the virtual ESP32 | CI-ESP32-002 | BD-Sim_ESP32 (virtual) |
| `CD-ESP32S3-001` | Firmware onto the real ESP32-S3, through USB-JTAG | CI-ESP32S3-001 | **BD-ESP32_S3** (real) |
| `CD-HELLO-001` | Example firmware onto the virtual board | CI-HELLO-001 | BD-Sim_1 (virtual) |

<!-- /ids:CD_ID -->

They are in the same file as the `CI_ID`s, `mcp/pipeline_runner/ci_cd_ids.toml`:

```toml
[CD-HELLO-001]
description = "Example firmware onto the virtual board"
build = "CI-HELLO-001"
board = "BD-Sim_1"
steps = ["boot --expect tick"]
```

<!-- --8<-- [start:cd-id-settings] -->
| Setting | Meaning | Default |
|---|---|---|
| **`build`** | The `CI_ID` | Needed |
| **`board`** | A name of `target_boards.toml` | Needed |
| `steps` | What follows after the flash, such as waiting for the start | None |
| `description` | For lists and forms | Empty |
| `flash` | How the firmware is written, [see below](../pipeline/ci-cd-ct.md#flash-settings-of-a-cd_id) | As the board is set in `target_boards.toml` |
<!-- --8<-- [end:cd-id-settings] -->

| The AI agent calls, after `lock_device` | Brings onto the board |
|---|---|
| `run_pipeline("CD-HELLO-001")` | The newest build that has passed |
| `run_pipeline("CD-HELLO-001@6a48ae7")` | The build of this commit |

!!! example "CD_ID: a board with Linux"
    Without `firmware` in the `CI_ID`, nothing is flashed. The commands in `steps` run in the folder of the kept build, so they only copy:

    ```toml
    [CD-APP-001]
    build = "CI-APP-001"
    board = "BD-Linux"
    steps = ["copy scp build/app root@board.example:/usr/bin/"]
    ```

| Advantage | Example |
|---|---|
| **Nothing is built again** | The board gets exactly the firmware that CI has verified |
| **Go back at once** | The new firmware is bad: `CD-ESP32-001@6a48ae7` deploys the build of an older commit |
| **The same build on several boards** | One `CI_ID`, and a `CD_ID` for each board |

If CI has no passed build, the run is refused before anything is written.

### Flash Settings of a CD_ID

A wrong setting can write the wrong firmware onto a board. Each `CD_ID` therefore says how it writes:

```toml
[CD-ESP32-001.flash]
method = "openocd"
chip = "esp32"
config = "BD-ESP32.cfg"
speed_khz = 1000
```

<!-- --8<-- [start:cd-id-flash] -->
| Setting | Meaning | Default |
|---|---|---|
| `method` | `openocd`: a real board through JTAG. `esptool`: a real ESP32 through its USB-UART, without a debug probe. `qemu`: a virtual board. `copy`: a board with Linux, nothing is flashed | Not compared |
| `chip` | The chip that the build must be for. Compared with a build of ESP-IDF, with a virtual board, and with `esptool` of the board | Not compared |
| `config` | Name of the OpenOCD file that the board must have. Only for `openocd` | Not compared |
| `speed_khz` | Speed of JTAG while it writes. Lower it if the cable is long and writing fails. Only for `openocd` | That of the OpenOCD file |
<!-- --8<-- [end:cd-id-flash] -->

`method`, `chip`, and `config` are compared **before** anything is written. If one does not fit, the run ends and the board keeps its firmware.

| Other information | Where it is |
|---|---|
| **Addresses in the flash**, size, and mode | In the build: `flasher_args.json` of ESP-IDF, or the ELF file. The log of the flash shows those of ESP-IDF |
| **Check after writing** | Always done: OpenOCD compares the flash, and `esptool` the checksum of each file. So there is no setting |
| **Serial port, serial number, and address** of the board | `target_boards.toml` on the server, because `ci_cd_ids.toml` is public |

#### Is the Right Build on the Board

!!! danger "Real board flashing: flashing changes a real board"
    An AI agent asks the user first. In a terminal, `--approved` is only for a run that the user has approved. Virtual boards need no approval.

The server checks it:

| Question | Without a `CD_ID` | With a `CD_ID` |
|---|---|---|
| **Does the source still fit?** | With `--continuous`, a change of the source or of the toolchain builds and flashes again | The same, and the report shows the commit |
| **Does the board have this firmware?** | The checksum of an ESP32 is compared; another firmware is flashed again | The report names the `CI_ID` and the commit on the board |

## Continuous Testing (CT)

<br/>

Tests the running board, once or many times, and looks for the cause after a failure. How to write a test is in [Pytest Framework](../pytest-framework.md).

```mermaid
flowchart LR
    subgraph REQ["REQUEST: one of these"]
        RA["AI Agent <br/> through SSH"]
        RG["GitHub Issue <br/> label CT_ID:CT-UART-001"]
        RP["Command, comes last <br/> lnxdev-cli run"]
    end
    RA & RG & RP --> MAIN["MAIN MCP <br/> registers the job, <br/> gives its channels <br/> phase: busy"]
    MAIN -.- SUB["Sub MCPs <br/> left out here"]
    MAIN ==>|board is reserved| T["TEST <br/> steps and CT_ID"]
    BOARD["Board with <br/> the build of CD"] --> T
    T -->|again| T
    T -->|failed| A["Look for the cause <br/> 1. dmesg <br/> 2. /proc, /sys <br/> 3. own checks"]
    T -->|passed| R["Report"]
    A --> R
    R -->|result| MAIN

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef skip fill:none,stroke:#868e96,stroke-dasharray:5 5
    class SUB skip
    class BOARD,RA,RG,RP entry
    class MAIN focus
    class T,A build
    class R result
    style REQ fill:#1c7ed611,stroke:#1c7ed6,stroke-width:2px
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Request** | An agent asks with `run_test` for one test, or with `run_pipeline`; an issue with its label. A command is possible, but [comes last](../tools/device-locks.md#commands-come-last) |
    | **Again** | While the build stays the same, only CT runs: `delegate_work` with `repeat` and `continuous`. If another firmware is on the board, CD runs again |
    | **Look for the cause** | Automatically, in this order, see [Kernel Analysis](../linux-analysis.md#kernel-analysis) |
    | Report | How often each test failed, with the errors and warnings |

#### Two Ways to Test

A pipeline can use both:

| | A check in a step | A test with a **`CT_ID`** |
|---|---|---|
| **For** | One text or one number | Several functions together, such as UART and oscilloscope |
| **Written as** | `--expect`, `--min`, `--max` | Python, with [pytest](../pytest-framework.md) |
| Example | `step boot --expect "tick"` | `step uart lnxdev-pytest "$MCP_DIR/pytest/test_cases" --test-id CT-UART-001` |
| Results | [Pipeline Results](../tests/pipeline-results.md) | [CT Results](../tests/ct-results.md) |

### Mock and HIL

!!! warning "Mock results: passed with `mock` does not mean the board works"
    With an imitated device, it only shows that the test is right. Every report tells `MOCK` and `HIL` apart.

Without hardware, or with it:

| | `mock` | `hil` |
|---|---|---|
| **Tests** | The test itself, with imitated devices. After a CD onto the virtual ESP32: **your firmware** in QEMU | **The real board and instruments** |
| **Needs** | Nothing | The devices, and the approval of the user |
| **Order** | First | After `mock` has passed. `run_test` with `hil` does this by itself; a pipeline of a real board, such as `PL-ESP32-CI-CD-CT-MULTI-Full-001`, runs its tests with `hil` at once |

#### Find a Mistake of the Firmware Without a Board

`PL-Sim_ESP32-CI-CD-CT-UART-Full-001` builds the firmware, starts it on the virtual ESP32, and lets the UART tests talk to it.

```mermaid
flowchart LR
    ASK["REQUEST <br/> AI Agent, GitHub Issue, <br/> or command"] --> MAIN["MAIN MCP"] --> CI
    CI["CI-ESP32-002 <br/> build"] --> CD["CD-ESP32-002 <br/> start in QEMU"]
    CD --> CT["CT-UART-002, CT-UART-003 <br/> mode mock"]
    CT <-->|UART| FW["Your firmware <br/> on the virtual ESP32"]
    CT -->|failed| BUG["BUG_ID <br/> then PATCH_ID"]
    BUG -->|patched source| CI

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class ASK entry
    class MAIN focus
    class CI,CD,CT native
    class FW target
    class BUG result
```

!!! note "Firmware testing: what the picture shows"
    The whole way from the build to the patch needs no board. The result says `board: virtual ESP32` when a test has talked to the firmware, and nothing when the board was only imitated.

!!! warning "QEMU limits: what QEMU cannot show"
    Wi-Fi, JTAG, voltages, and exact times need the real board. The tick may differ by 50 ms on the virtual ESP32, and by 10 ms on a real one.

| In mock mode, the UART is | When |
|---|---|
| **Your firmware on the virtual ESP32** | The pipeline has `device = "BD-Sim_ESP32"`, and the test is `CT-UART-002` or `CT-UART-003` |
| An imitation in Python | In all other cases, also with `run_test` |

!!! success "Next"
    Write the steps with the [Pipeline Runner](../tools/pipeline-runner.md), or start a test from outside with the [GitHub Issue-driven Workflow](../tools/github-issue-driven-workflow.md).
