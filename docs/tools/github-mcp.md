# GitHub MCP

<br/>

!!! abstract "GitHub MCP"
    Reads and writes the **issues** of the repository, for the AI agents and for [GitHub Issue-driven Workflow](github-issue-driven-workflow.md).
    It is the [official GitHub MCP](https://github.com/github/github-mcp-server); this project only installs it and limits what it may do.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    AG["AI Agent"] ==> SSH["SSH <br/> to the server"]
    SSH ==>|STDIO| GH["GITHUB MCP <br/> lnxdev-github-mcp"]
    subgraph MM["MAIN MCP"]
        LD["lnxdev-agent_mcp"] -->|local socket| MAIN["lnxdev-main_mcp"]
    end
    SSH -->|STDIO| LD
    MAIN --> SUB["Other Sub MCPs <br/> boards, builds"]
    RUN["lnxdev-mcp-issues <br/> tests from issues"] ==>|STDIO| GH
    RUN -->|request, <br/> local socket| MAIN
    GH -->|HTTPS| WEB["GitHub issues"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    class AG,SSH,RUN entry
    class GH focus
    class LD,MAIN,SUB mcp
    class WEB result
    style MM fill:#f08c0011,stroke:#f08c00,stroke-width:3px
```

!!! info "The AI agent has two connections, both through SSH with STDIO"
    | Connection | For |
    |---|---|
    | **To the GitHub MCP**, a server of its own | Issues. It does not go through the Main MCP: no board is used, so there is nothing to lock |
    | To the Main MCP, through `lnxdev-agent_mcp` | Boards, instruments, and builds, see [Sub MCP](sub-mcp.md#what-is-a-sub-mcp) |

    `lnxdev-mcp-issues` is a program and no agent: it reads and answers the issue with the GitHub MCP, and brings it to the Main MCP as a request.

| | GitHub MCP | The [Sub MCPs](sub-mcp.md) |
|---|---|---|
| **Work** | Issues; pull requests only if you allow them | Boards, instruments, builds, logs |
| Who wrote it | GitHub | This project |
| Connected to | The AI agent and the issue runner directly | The [Main MCP](main-mcp.md) |
| Status in `get_mcp_status` | No | Yes |
| Lock and queue | Not needed: it uses no board | Yes |

## Setup

<br/>

| Step | Command |
|---|---|
| **1. Install it** into `mcp/tools/` | `~/.local/bin/lnxdev-github-mcp install` |
| 2. Save a token, if tests start from issues | See [GitHub Token](../github-docker-setup.md#github-token) |
| 3. Connect an agent | On your PC, with one of the commands below |

=== "Claude Code"

    ```bash
    claude mcp add github -- ssh -T dev-server .local/bin/lnxdev-github-mcp
    ```

=== "Codex"

    ```bash
    codex mcp add github -- ssh -T dev-server .local/bin/lnxdev-github-mcp
    ```

`dev-server` is the [name of your server](../linux-server-setup.md#the-name-dev-server). What the parts mean is in [AI Agent Setup](../ai-agent-setup.md#what-the-entry-means).

Without a [token](../github-docker-setup.md#github-token), an agent can still use it: GitHub then asks you to log in with the browser, again after each start.

**Pull requests are off.** Turn them on in `server.toml` only if you want them; the token then also needs **Pull requests: Read and write**:

```toml
[github]
toolsets = ["issues", "pull_requests"]
```

!!! success "Next"
    Start tests from an issue with [GitHub Issue-driven Workflow](github-issue-driven-workflow.md).
