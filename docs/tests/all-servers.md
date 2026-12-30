# All Servers

<br/>

!!! abstract "All Servers"
    The Linux servers that did the work, and the **DB Branch** in which each one stores its results. Select a server to see all its results, then its version, operating system, boards, equipment, tests, and pipelines.
    Go Back to the [Execution Results](index.md) · [CI/CD Results](ci-cd-results.md) · [CT Results](ct-results.md) · [Pipeline Results](pipeline-results.md) · [Patch Results](patch-results.md) · [Hardware Results](hardware-results.md)

## Servers

<br/>

<!-- server-list -->

??? info "Terms: the words on this page"
    | Term | Meaning |
    |---|---|
    | **Remote Server** | A Linux computer with boards. You and the AI agents work on it from another PC |
    | **Version** | The release of this software on the server, and how many commits it is ahead of it |
    | **Supported CT_IDs and DV_IDs** | The tests that can run there. `mock` needs no hardware; `hil` needs the instrument |
    | **Supported Pipelines** | The [pipelines](../tools/pipeline-runner.md) that are set up there |
    | **Interface** | The connection to the Target Board: UART, JTAG, USB, or network |
    | **Equipment** | An instrument that measures or controls the board, such as an oscilloscope |
    | **Settings** | This software: its version, and what it is allowed to do, such as tests from issues and the local LLM. For the local LLM also how it works now: its speed, its CUDA, and [whether it uses the GPU](../tools/local-llm.md#check-local-llm) |
    | **Setup Target Board** | A section for each board of the server, real or virtual. A `BOARD_ID` in a table of results leads to it. It has the folder, path, and GitHub repository of its project, and every connection: what it goes through, and whether it works |
    | **Setup Equipment** | Each instrument, whether it is connected, and its settings. A red box says how to allow its outputs, which some tests need |
    | **Installed Programs** | The programs that the tests and pipelines use, by kind: build, debug, test tools, and others |
    | WSL | Linux inside Windows. USB devices have to be attached to it first |

??? question "Importance: why you need this"
    | Reason | Example |
    |---|---|
    | **A result belongs to its server** | A test can fail only because a program is missing or has another version |
    | **You see where a test can run** | Only a server with the instrument can measure |
    | **Servers are different** | Each one has its own instruments, tests, pipelines, and version |
    | You can compare servers | The same test passes on one and fails on the other |

??? info "Server results: what one server publishes"
    The page of a server begins with **Results**. Select the kind there, without going back to the menu:

    | Tab | Shows of this server |
    |---|---|
    | **Pipeline Results** | Its pipelines, by `PIPELINE_ID` |
    | **CI/CD Results** | Its builds, and what is on its boards, by `CI_ID` and `CD_ID` |
    | **CT Results** | Its tests with Pytest, by `CT_ID` |
    | **Patch Results** | Patches of bugs that were found there, by `PATCH_ID` |
    | **Hardware Results** | Designs that were checked there, by `HW_ID` |

    Each tab is short: how many jobs have passed, the latest five IDs, and a link to all of them. With several servers, **Change the server** is above the tabs.

## Settings of a Server

<br/>

The page of each server has three sections for its settings, with the values that are in use there: **Settings** for this software, then **Setup Target Board** with its interfaces, and **Setup Equipment**. Each value is there only once.

??? question "Importance: why you need this"
    | Setting | What it explains |
    |---|---|
    | **`hil`** is `off` | A test with real hardware from an issue does not start |
    | **`allow_outputs`** is `off` | Tests that drive pins are left out, to protect the board |
    | **`most_repeats`** is 100 | An issue cannot ask for 500 runs |
    | **`queue_limit`** is reached | The agent does the work itself instead of the local LLM |

| Section on the page | File on the server, in `mcp/configs/` | Change |
|---|---|---|
| **Settings**: Tests From GitHub Issues | `server.toml`, `[issues]` | See [GitHub and Docker Setup](../github-docker-setup.md) |
| **Settings**: Results on This Site | `server.toml`, `[db_branch]` | See [Execution Results](index.md#setup) |
| **Settings**: Local LLM | `server.toml`, `[local_llm]` | See [Local LLM MCP](../tools/local-llm.md) |
| **Settings**: GitHub MCP | `server.toml`, `[github]` | See [GitHub MCP](../tools/sub-mcp.md#github-mcp) |
| **Setup Target Board** | `target_boards.toml`, also `serial`, `openocd`, `ssh`, and `power` of a board | See [Target Board](../target-boards.md) and [Test Interfaces](../test-framework/test-interfaces.md) |
| **Setup Equipment** | `test_equipments.<name>.toml` | See [Test Equipment](../test-framework/test-equipment.md) |

After a change, run this on the server, so that the page shows it:

```bash
lnxdev-cli config --server --publish
```

!!! danger "Never on the page"
    Tokens, addresses, account names, serial numbers, and ports. The page shows only settings from a fixed list, so a new setting is not published by accident.

### Manage Servers

<br/>

Each server and the DB Branch in which it stores its results:

<!-- db-list -->

??? info "DB Branch: where the results of a server are"
    A Git branch of this repository that only holds results. **Each server writes only into its own one**, so the DB Branch in a table of results also says which server did the work. After 1000 jobs, a server gets one more. See [DB Branches](index.md#server-and-db-branch).

Nobody writes these pages. **Each server describes itself**, and sends this with every published result. The site then adds it to this list and to the menu, below **Results by Server**.

```mermaid
flowchart LR
    A["Server-JH <br/> describes itself"] -->|server.json| DA[("db_result_00")]
    B["Next server <br/> describes itself"] -->|server.json| DB[("db_result_01")]
    DA --> PAGE["All Servers <br/> one row and one <br/> page for each"]
    DB --> PAGE

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class A,B entry
    class DA,DB result
    class PAGE focus
```

| Goal | Do this on the server |
|---|---|
| **Add a server** | Give it a new name with `server = "Server-JH"` in `[db_branch]` of `server.toml`, then send it with the command below. Add the name to all five forms, so that issues can choose it: all steps are in [Add a Server](../tools/github-issue-driven-workflow.md#add-a-server) |
| **Rename a server** | Change `server`, and write the old name into `former_names = ["server-a"]`. The site then shows the old results under the new name |
| Update it later | Nothing: the next published result does it. At once: `lnxdev-cli config --server --publish` |
| Take the saved settings, for example after a new installation | See [Saved Settings](#saved-settings) |
| Add a pipeline | Create its folder in `mcp/pipeline_runner` |
| Add a board or an instrument | Add it to `mcp/configs`, for example with `lnxdev-cli config --write` |

See what would be sent. This sends nothing:

```bash
lnxdev-cli config --server
```

Send it at once, for example after an installation or a new name:

```bash
lnxdev-cli config --server --publish
```

!!! warning "One name for each server"
    Two servers with the same name replace the description of each other. Without `former_names`, an old name stays in the list as a server of its own.

!!! danger "These pages can be public"
    Host names, IP addresses, account names, serial numbers, and ports are never sent. The names and descriptions of boards and instruments in `mcp/configs` are, and the [saved settings](#saved-settings), so do not write secrets there.

### Saved Settings

<br/>

Each server also saves its **settings files and its own pipelines** on its own [DB Branch](index.md#server-and-db-branch), in `docs/tests/<server>/settings/`. The first page of the branch, its `README.md`, has a link to each file. After a new installation, one command brings them back.

```mermaid
flowchart LR
    OLD["Server-JH <br/> mcp/configs"] -->|"without private values"| DB[("db_result_00 <br/> settings")]
    DB -->|"lnxdev-cli config --restore"| NEW["New installation <br/> mcp/configs"]
    YOU["You"] -->|"private values"| NEW

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class OLD,YOU entry
    class DB focus
    class NEW result
```

1. Install the server, for example [through SSH](../linux-server-setup.md#install-from-the-repository).

2. Look at the saved settings. This changes nothing.

    ```bash
    lnxdev-cli config --restore Server-JH --repository JeonghunLee/AI-driven-Embedded-Development-Platform
    ```

3. Take them, then set the private values that the command names.

    ```bash
    lnxdev-cli config --restore Server-JH --repository JeonghunLee/AI-driven-Embedded-Development-Platform --write
    lnxdev-cli config --check
    ```

| Setting | On the DB Branch |
|---|---|
| Boards, instruments, channels, limits, local LLM, folders | **Saved** |
| Serial port, `serial_number`, `ssh`, network addresses | **Only the name**, such as `# private: serial`. A serial port also has the USB ID of its adapter, such as `# private: serial on 10c4:ea60`, and is found again if this adapter is connected once |
| `allow_outputs`, `hil` of `[issues]`, and `approval_issue` and `approval_local` of `[patches]` | **Only the name**: decide again on the new server whether programs may drive pins, use real boards, and change the source |
| **Own pipelines**: settings, steps, and README | **Saved** with `publish_details = true`, because each server has other ones. Those of the repository come with the installation |
| A pipeline with an address, an account, or a password in its files | Not saved; `lnxdev-cli config --server` names it |
| Comments in the settings, tokens, SSH keys | Never |

**Earlier versions are kept too**, so that a wrong change can be taken back quickly. When a file in `mcp/configs` has changed, the version before stays on the branch in `settings-history/`:

| | |
|---|---|
| **How many** | **3** with the newest. Change it with `settings_versions` in `[db_branch]` of `server.toml`, from 1 to **5**. The oldest is deleted |
| **What** | Only the files of `mcp/configs`. Pipelines and the settings of the targets follow the target, so only their newest version is there |
| **Take one** | `lnxdev-cli config --restore Server-JH --version 2 --write`. 1 is the newest. The command lists all versions, with the time until which each was used |

??? note "Old results: nothing is lost"
    A private value that the server already has stays. A file that changes is kept next to it as `<name>.before-restore`. If the result is not valid, everything stays as it was.

!!! warning "Not saved yet"
    Own tests in `mcp/pytest`, other files in the folder of a pipeline, the entry in `cron`, installed programs, and the GitHub token. See [Version Control](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/docs/workspace-structure.md#version-control) and [Tool Installation](../tool-installation.md).
