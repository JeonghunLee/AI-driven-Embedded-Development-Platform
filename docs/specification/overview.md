# System Specification

<br/>

!!! abstract "System Specification"
    The exact names and formats of this server: what you can **start**, what you can **set**, what you can **ask for** in a GitHub issue, and what comes **out**. The other pages explain how to use them; these pages are for looking something up.
    [MCP Architecture](../tools/main-mcp.md) · [ID Structure](../id-structure.md) · [MCP Tools](../tools/overview.md)

```mermaid
flowchart LR
    subgraph IN["REQUEST"]
        C["CLI Commands <br/> lnxdev-*"]
        T["MCP Tools <br/> of an AI agent"]
        I["GitHub Issue Forms <br/> labels"]
    end
    F["Configuration <br/> TOML files"] --> M
    C & T & I --> M["MAIN MCP <br/> registers it, <br/> gives its channels <br/> phase: busy"]
    M --> J["JOB <br/> CI, CD, CT, DV, <br/> or pipeline"]
    J --> R["Result Data Format <br/> report.json, logs"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef build fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class C,T,I entry
    class F,J build
    class M focus
    class R result
    style IN fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Request** | Three ways to ask for the same work: you in a terminal, an AI agent, or a GitHub issue |
    | **Configuration** | Says which boards, instruments, and pipelines exist, and what is allowed |
    | **Main MCP** | Every request goes through it. It keeps two jobs off the same board |
    | **Result** | Every job writes the same files, no matter who has asked for it |

## Pages

<br/>

!!! note "Page details: specified on other pages"
    | What | Page |
    |---|---|
    | Every ID and its form | [ID Structure](../id-structure.md) |
    | Every MCP tool | [MCP Tools](../tools/overview.md) |
    | Every folder on the server | [Workspace Structure](../workspace-structure.md) |

| Page | Answers | Look here when |
|---|---|---|
| **[CLI Commands](cli-commands.md)** | Which commands exist, with which options and exit codes? | You write a script, or use `cron` or GitHub Actions |
| **[Configuration](configuration.md)** | Which file has which setting, and which one is secret? | You add a board, an instrument, or a permission |
| **[GitHub Issue Forms](github-issue-forms.md)** | Which fields does a form have, and which labels do they become? | You write an issue without the form, or a program that does |
| **[Result Data Format](result-data-format.md)** | Which files does a job write, and what does each field mean? | You read results with a program |
| [Licenses](licenses.md) | What may I do with this server, and with what is in it? | You use it in a company, or pass it on |

## One Job, Four Pages

<br/>

!!! warning "Names in the form: they are fixed"
    Scripts, issues, and AI agents depend on them. CI compares the commands, the settings, and the tools on these pages with the source, so a name that has changed is noticed.

The same job, a test of the UART that is repeated 10 times, as each page describes it:

| Page | What it says about this job |
|---|---|
| **Configuration** | `[target.BD-ESP32]` in `target_boards.toml` says at which port the board is |
| **CLI Commands** | `lnxdev-cli run CT-UART-002 -b BD-ESP32 -m hil -n 10` |
| **GitHub Issue Forms** | The labels `CT_ID:CT-UART-002`, `BOARD_ID:BD-ESP32`, `mode:hil`, and `repeat:10`, and `test:start` from GitHub for the owner, otherwise from a maintainer |
| **Result Data Format** | `result/BD-ESP32/<RUN_ID>/report.json`, with `run-001-*` to `run-010-*` |

!!! success "Next"
    Start with the [CLI Commands](cli-commands.md).
