# Development Servers

<br/>

!!! abstract "Development Servers"
    The computer with Linux that builds, flashes, and tests. It has the boards and the instruments. This page helps you to choose one, and shows how several of them work together.
    [Why Linux](why-linux.md) · [Linux Server Setup](linux-server-setup.md) · [Workspace Structure](workspace-structure.md)

```mermaid
flowchart LR
    PC["Your PC <br/> VS Code, AI agent"] -->|SSH| S1["SERVER 1 <br/> its boards"]
    PC -->|SSH| S2["SERVER 2 <br/> its boards"]
    S1 --> R1["DB Branch <br/> db_result_00"]
    S2 --> R2["DB Branch <br/> db_result_01"]
    R1 & R2 --> SITE["All Servers"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class PC entry
    class S1,S2 focus
    class R1,R2,SITE result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Server** | Servers do not talk to each other |
    | DB Branch | Each server writes its results onto a branch of its own, so two servers never disturb each other |
    | All Servers | This site collects all of them |

## Choose a Server

<br/>

| Kind | Good for | Weak point |
|---|---|---|
| **Computer with Ubuntu** | Real boards, exact times, USB | It is one more computer |
| **WSL on your Windows PC** | Virtual boards, and a first try with a real board | USB takes a detour, and times are less exact: read the [limits of WSL](why-linux.md#limits-of-wsl) first |
| GitHub Actions | The checks of this repository | No board, see [Two Kinds of CI](pipeline/ci-cd-ct.md#two-kinds-of-ci) |

| What it needs | Why |
|---|---|
| Ubuntu with **Python 3.12 or later**, as in Ubuntu 24.04 | The MCP server |
| **SSH** | The AI agent connects only through it, also on the same PC; VS Code uses it too |
| USB | Debug probes, UART adapters, and instruments |
| A graphics card, optional | Only for the [local LLM](tools/local-llm.md) |

## Several Servers

<br/>

!!! warning "Board ownership: one board belongs to one server"
    The Main MCP of a server knows only its own devices. A board that is connected to two servers could be flashed by both at the same time.

| Question | Answer |
|---|---|
| **How is a server named?** | You choose it: `server = "Server-JH"` in `[db_branch]` of [`server.toml`](specification/configuration.md#mcp-server-config-configs). Never use the real host name if the site is public |
| **Which one runs a test from GitHub?** | The one chosen in the form, see [Choose the Server](tools/github-issue-driven-workflow.md#choose-the-server) |
| How do I add one? | All steps are in [Add a Server](tools/github-issue-driven-workflow.md#add-a-server) |
| How do I move to a new one? | It takes the [saved settings](tests/all-servers.md#saved-settings) of the old one |
| Where do I see their programs and boards? | [All Servers](tests/all-servers.md) |

!!! success "Next"
    See what is where on the server: [Workspace Structure](workspace-structure.md).
