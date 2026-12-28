# CLI Commands

<br/>

!!! abstract "CLI Commands"
    Every command of this server, its options, and its exit code. They work in a terminal and in `cron`.
    [Configuration](configuration.md) · [Process Names](../workspace.md#process-names) · [MCP Tools](../tools/overview.md)

## Commands

<br/>

!!! warning "Use an AI agent or a GitHub issue for pipelines and tests"
    `lnxdev-pipeline` and `lnxdev-board-test` are **not recommended**. They [come last](../tools/device-locks.md#commands-come-last): they stop when an agent or an issue needs their board. AI agents use the MCP tools `delegate_work`, `run_pipeline`, `run_test`, and `build_project` instead.

They are in `~/.local/bin`.

| Process name and command | What it does | Used by |
|---|---|---|
| **[`lnxdev-main_mcp`](../tools/main-mcp.md)** | Main MCP; `status` and `use` for you | `systemd`, you |
| **[`lnxdev-agent_mcp`](../mcp-server.md#connect-an-agent)** | Connection of one AI agent | The AI agent |
| **[`lnxdev-board-test`](../pytest_framework.md#run-a-test)** | [Tests](../pytest_framework.md): one test or a group, also repeated | You, for a quick try |
| **[`lnxdev-pipeline`](../tools/pipeline.md#run-without-mcp)** | [Pipelines](../tools/pipeline.md): two or more steps in order | You, for a quick try, and cron |
| [`lnxdev-mcp-issues`](../tools/repeat-tests.md) | [Tests from GitHub issues](../tools/repeat-tests.md) | cron |
| [`lnxdev-github-mcp`](../tools/github-mcp.md) | [GitHub MCP](../tools/github-mcp.md) | The AI agent |
| [`lnxdev-pytest`](../pytest_framework.md) | Pytest of the installed server | A step of a pipeline |
| [`lnxdev-patch`](../code-modification/approval.md#approve-a-patch) | Shows, [approves](../code-modification/approval.md#approve-a-patch), and rejects patches | You |
| [`lnxdev-report`](../tools/pipeline.md#reports) | [Report](../tools/pipeline.md#reports) as HTML or Word | You |
| [`lnxdev-thermal`](../tools/sub-mcp.md#thermal-images-of-the-target-board) | [Thermal images](../tools/sub-mcp.md#thermal-images-of-the-target-board) | A pipeline, you |
| [`lnxdev-pcb-order`](../hardware/board.md#order-with-pcbway) | [Price and shopping cart](../hardware/board.md#order-the-board) of a PCB manufacturer | You |
| [`lnxdev-config`](../tools/device-locks.md#register-devices) | Writes the settings of connected devices | You |
| [`lnxdev-mcp-pr`](../tools/local-llm.md#write-pull-requests) | Pull requests, only if you want them | The AI agent |

!!! note "`lnxdev-mcp-issues` has no options"
    It looks once for new issues, runs them, and ends. Its settings are in [`[issues]`](configuration.md#settings-of-the-server).

## Options

<br/>

`--help` shows the options of every command. The tables have those that you need most.

### lnxdev-pipeline

`lnxdev-pipeline list` shows all pipelines, `CI_ID`s, and `CD_ID`s. `lnxdev-pipeline run <ID>` starts one of them:

| Option | Meaning | Default |
|---|---|---|
| `-n`, `--repeat` | Number of runs | `1`; with `-t`, as many as fit |
| `-t`, `--minutes` | Start no further run after this time | No limit |
| `-i`, `--interval` | Pause between two runs, in seconds | `0` |
| `-x`, `--stop-on-failure` | End at the first run that fails | All runs |
| `-c`, `--continuous` | After a passed run, only test again while the source stays the same | All steps |
| `-b`, `--board` | Another board from `boards` of the pipeline | Its `device` |
| `-m`, `--fixture-mode` | `mock` or `hil` | What the pipeline sets |
| `--test-id` | Only this test, or a group such as `CT-UART-*` | All of its tests |
| `-w`, `--wait` | Wait for a device or project that is in use, in seconds, and go on after an agent or an issue has needed it | `0`: end at once |
| `--worktree` | Folder name, only if `directory` has `{worktree}` | None |
| `--json` | One JSON report at the end, see [Result Data Format](result-format.md) | Text |
| **`--approved`** | The user has approved this run on real hardware | Not approved |
| **`--publish`** | Send the result to the DB Branch, which can be public | Not sent |

### lnxdev-board-test

`lnxdev-board-test list` shows all tests. `lnxdev-board-test run <CT_ID>` runs one test or a group such as `CT-JTAG-*`. It has the options of `lnxdev-pipeline run`, except `--continuous`, `--board`, `--worktree`, and `--test-id`. The default of `-m` is `mock`.

### lnxdev-main_mcp

| Command | Meaning |
|---|---|
| `lnxdev-main_mcp status` | What is in use, who waits, the latest results, and all Sub MCPs |
| `lnxdev-main_mcp use --wait 600 BD-ESP32 <command>` | Reserve a device, or a project such as `project-main`, while this command runs |
| `lnxdev-main_mcp serve` | Only for `systemd` |

### lnxdev-config

Without options, it shows the entries for connected devices and changes nothing.

| Option | Meaning |
|---|---|
| **`--check`** | Checklist of programs, permissions, and devices; `--install` with it installs what is missing |
| `--write` | Write the new entries. Existing ones are never changed. Only with `--restore` they are: then the old file stays as `<name>.before-restore` |
| `--board NAME=PORT`, `--product NAME=PRODUCT` | Add a board with its UART; name what an FTDI chip is built into |
| `--example` | List, show, or with `--write` add an [example](../workspace.md#example-settings) |
| `--supported` | Supported boards, chips, and instruments |
| `--server` | The description of this server; `--publish` with it sends it |
| `--restore` | The [saved settings](../tests/remote-server.md#saved-settings) of a server; `--repository` names the place |

### lnxdev-patch

| Command | Meaning |
|---|---|
| **`list`** | The patches that wait for you or for their test. `--all` also shows the verified and rejected ones |
| `show <PATCH_ID>` | The bug, its cause, and the change |
| **`approve <PATCH_ID>`** | Shows the patch and asks. Needs a terminal and the answer `yes` |
| `reject <PATCH_ID> "<reason>"` | Refuses it. It stays in the records |

It ends with `0`, or with `1` if nothing was changed because of a mistake or another answer. See [Approve a Patch](../code-modification/approval.md#approve-a-patch).

### Other Commands

| Command | Explained in |
|---|---|
| `lnxdev-report html`, `docx`, `install` | [Reports](../tools/pipeline.md#reports) |
| `lnxdev-pcb-order look`, `price`, `cart`, `state` | [Order the Board](../hardware/board.md#order-with-pcbway) |
| `lnxdev-thermal` | [Thermal images](../tools/sub-mcp.md#thermal-images-of-the-target-board) |
| `lnxdev-mcp-pr` | [Write Pull Requests](../tools/local-llm.md#write-pull-requests) |

## Exit Codes

<br/>

For scripts and `cron`:

| Exit code of `lnxdev-pipeline` and `lnxdev-board-test` | Meaning |
|---|---|
| **`0`** | Every run passed |
| **`1`** | At least one run failed |
| **`2`** | Not run, or not to the end: a wrong name or option, a missing approval, a device that is in use, or an agent or issue that needed it |
| `130` | Ended with `Ctrl+C`. The board is released |

`lnxdev-config` ends with `0`, with `1` after a mistake in the settings, and with `2` for a wrong option.

!!! success "Next"
    Where the settings of these commands are: [Configuration](configuration.md).
