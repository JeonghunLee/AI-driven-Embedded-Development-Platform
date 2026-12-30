# AI Agent Setup

<br/>

!!! abstract "AI Agent Setup"
    Install **Claude Code** and **Codex**, sign in, connect them to the MCP server, and give them their first task.
    Before: [Linux Server Setup](linux-server-setup.md) · Next: [GitHub and Docker Setup](github-docker-setup.md)

```mermaid
flowchart LR
    INSTALL["Install <br/> Claude Code / Codex"] --> LOGIN["Sign in"]
    LOGIN --> CONNECT["Connect <br/> lnxdev MCP server"]
    CONNECT --> USE["Give a task <br/> in plain words"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class INSTALL,LOGIN entry
    class CONNECT focus
    class USE result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Install, sign in, connect** | Only once for each AI agent |
    | Give a task | From then on, write what you want in your own language. The agent chooses the MCP tools |

## Install and Connect an Agent

<br/>

Install one agent, then connect it to the server.

### Install an Agent

Install it on the **Host**, your PC with Windows or Linux, **not on the server**. It reaches the server through SSH. One agent is enough to start.

=== "Claude Code"

    1. Install it.

        Linux or WSL:

        ```bash
        curl -fsSL https://claude.ai/install.sh | bash
        ```

        Windows PowerShell:

        ```powershell
        irm https://claude.ai/install.ps1 | iex
        ```

    2. Open a new terminal and check it.

        ```bash
        claude --version
        ```

    3. Start it in a folder on your PC (Host), and sign in when it asks.

        ```bash
        cd AI-driven-Embedded-Development-Platform      # this repository on your PC, or another folder of yours
        claude
        ```

!!! info "Installation guides: official guides"
    [Claude Code](https://code.claude.com/docs/en/setup) · [Codex](https://github.com/openai/codex) for other systems, accounts, and problems during installation.

=== "Codex"

    1. Install it.

        Linux or WSL:

        ```bash
        curl -fsSL https://chatgpt.com/codex/install.sh | sh
        ```

        Windows PowerShell:

        ```powershell
        irm https://chatgpt.com/codex/install.ps1 | iex
        ```

    2. Open a new terminal and check it.

        ```bash
        codex --version
        ```

    3. Start it in a folder on your PC (Host), and sign in when it asks.

        ```bash
        cd AI-driven-Embedded-Development-Platform      # this repository on your PC, or another folder of yours
        codex
        ```

### Install in VS Code

!!! tip "Command line: install it too"
    The commands that connect the MCP server, `claude mcp add` and `codex mcp add`, need it. The extension on the same machine uses the same settings.

??? note "VS Code Remote: install the agent there too"
    It is not needed. In VS Code Remote (Linux server) or in a window of WSL, an extension of the Host does not work: install it there too. The agent then runs on that machine. It needs its own entry for the MCP server there, which also goes through SSH.

Install these extensions in **VS Code Host** (your PC). They add a chat panel next to your files, and the agent reaches the server through SSH:

| Agent | Extension | Command |
|---|---|---|
| Claude Code | `anthropic.claude-code` | `code --install-extension anthropic.claude-code` |
| Codex | `openai.chatgpt` | `code --install-extension openai.chatgpt` |

### Connect an Agent

[`dev-server`](linux-server-setup.md#the-name-dev-server) is the name of your server in `~/.ssh/config`. An agent connects **only through SSH**, also to a server on the same PC. Register the [installed server](linux-server-setup.md#install-from-the-repository):

=== "Claude Code"

    ```bash
    claude mcp add lnxdev -- ssh -T dev-server .local/bin/lnxdev-agent_mcp
    ```

!!! warning "SSH registration: is it registered without SSH?"
    Look with `claude mcp get lnxdev` or `codex mcp get lnxdev`. The command must be `ssh`. If it is `wsl.exe` or something else, remove it, then add it again as above:

    === "Claude Code"

        ```bash
        claude mcp remove lnxdev
        ```

    === "Codex"

        ```bash
        codex mcp remove lnxdev
        ```

=== "Codex"

    ```bash
    codex mcp add lnxdev -- ssh -T dev-server .local/bin/lnxdev-agent_mcp
    ```

The [GitHub MCP](tools/sub-mcp.md#github-mcp-setup) is a second entry, also through SSH. Agents need it only to read and write issues.

!!! info "Agent roles: who does what"
    | Part | Job |
    |---|---|
    | `ssh` on your PC (Host) | The agent starts it. It connects to the server, and passes input and output on |
    | `sshd` on the server | The package `openssh-server` of Ubuntu. It checks your key, and starts `lnxdev-agent_mcp` |
    | `lnxdev-agent_mcp` | Speaks only STDIO, and does not know that SSH is in between |

    Tried with these servers:

    | Server | What worked |
    |---|---|
    | Ubuntu in WSL, on the same PC | Login with a key, the installation into a new workspace, and **Claude Code and Codex** through SSH: `PL-Sim_1-CI-CD-CT-MULTI-Hello-001`, `CT-UART-001`, and `PL-ESP32-CT-MULTI-Check-001` with a real ESP32. When both asked for the ESP32 at the same time, one waited until the other was ready |
    | A **new Ubuntu 24.04 server** in a virtual machine (QEMU), with its own kernel, network, and SSH server | The first key was copied with a password, then the installation, an agent that has run a test three times, and the Main MCP that started by itself after the power was switched off and on |

    A server on a **second real computer** was not tried yet.

!!! tip "lnxdev tools: the agent says it has none"
    The connection through SSH takes one or two seconds. `claude -p`, which answers once and ends, does not wait for it: the server is still `pending`. Let it wait:

    ```bash
    MCP_CONNECTION_NONBLOCKING=false claude -p "Show the status of the server with get_mcp_status."
    ```

    In a normal session, look with `/mcp` whether `lnxdev` is connected. On a very slow server the connection can take longer than `claude -p` waits, even with this setting: the emulated one needed 20 to 35 seconds. Use a normal session there.

Then check the connection, and start a **new conversation**. Agents load the tools only when a conversation starts:

```bash
claude mcp list
codex mcp list
```

!!! success "Agent connection: the agent is registered"
    `claude mcp list` shows `lnxdev` as connected. `codex mcp list` shows only that it is registered, so ask Codex to list the devices.

### What the Entry Means

An agent has an entry for each MCP server: which tools there are, and how to reach them. This is the entry of Codex:

```toml
[mcp_servers.lnxdev]
command = "ssh"
args = ["-T", "dev-server", ".local/bin/lnxdev-agent_mcp"]

[mcp_servers.github]
command = "ssh"
args = ["-T", "dev-server", ".local/bin/lnxdev-github-mcp"]
```

| MCP server | Role | What the agent can do with it |
|---|---|---|
| **`lnxdev`** | Boards and tests | Build, flash, test, read UART logs, debug, measure, and lock a board |
| **`github`** | [GitHub issues](tools/sub-mcp.md#github-mcp) | Read and write issues, comments, and labels. It is optional |

| Part | Meaning |
|---|---|
| `command = "ssh"` | The program that the agent starts on your PC. Both servers are reached **only through SSH** |
| `-T` | No terminal: two programs talk to each other, not a person |
| `dev-server` | The [name of your server](linux-server-setup.md#the-name-dev-server) in `~/.ssh/config` |
| `.local/bin/lnxdev-agent_mcp` | The program that SSH starts on the server |

The token for GitHub is [only on the server](github-docker-setup.md#github-token), so the entry needs no password and no token.

| Agent | Its entries are in | Written by |
|---|---|---|
| Claude Code | Its own settings on your PC | `claude mcp add` |
| Codex | `~/.codex/config.toml` on your PC, for all projects | `codex mcp add` |
| Codex, only in this project | `.codex/config.toml` in this repository | It is already there. Codex reads it only if you **trust** the project; otherwise it uses the file on your PC |

Claude Code does not read the files of Codex, so register the servers with each agent that you use.

## Use an Agent

<br/>

!!! info "Project rules: both agents read them at the start"
    Both agents read `AGENTS.md` at the start; Claude Code finds it through `CLAUDE.md`. Put rules there that every conversation needs, instead of repeating them in prompts.

!!! warning "Approval: read what the agent wants to run"
    Read what the agent wants to run, above all for flash, reset, and power control of a real board. Never put passwords or tokens in a prompt.

Write what you want in plain words, in any language. The agent chooses the tools, and asks before it runs something that needs your approval.

| Goal | Prompt |
|---|---|
| **Check the setup** | Show the devices of lnxdev and whether the local LLM is ready. |
| Build and test | Let the local LLM run the PL-Sim_1-CI-CD-CT-MULTI-Hello-001 pipeline, and explain any failure. |
| Find a rare failure | Repeat the PL-Sim_1-CI-CD-CT-MULTI-Hello-001 pipeline 50 times and tell me how likely it fails. |
| Hand over easy work | Let the local LLM summarize this log, and continue with the fix meanwhile. |
| Review | You are the Review Agent. Review this branch against main, check that the documents agree with it, and change nothing. |

### Roles of the AI Agents

There are four roles. The Local LLM has its own; you give an AI agent one of the others in the prompt. It can change its role, and both agents can have the same one.

| Role | Who | Work | Project |
|---|---|---|---|
| **Local LLM** | Ollama, on the server or on [another computer](tools/local-llm.md) | Finds the errors in logs and in the output of tests, and summarizes the results of repeated tests. [What it can do depends on the size of the model](tools/local-llm.md#role) | None: it gets its jobs from the others |
| **Analyst** | Claude Code or Codex | Finds the root cause of a failure, and writes it down as a [`BUG_ID`](code-modification/bug-management.md) | Reads the source and the results |
| **Development Agent** | Claude Code or Codex | Implements the tests and the target board, and makes the [patch](code-modification/patch-management.md) | A project in `target_projects/` or the source of this server, on a work branch |
| **Review Agent** | Claude Code or Codex | Reviews the target code, finds defects, and checks that the documents agree with it. It changes nothing | Reads the branch of the Development Agent |

```mermaid
flowchart LR
    LLM["LOCAL LLM <br/> finds the errors, <br/> summarizes repeated tests"] -->|what has failed, <br/> and how often| ANA["ANALYST <br/> root cause"]
    ANA -->|BUG_ID| DEV["DEVELOPMENT AGENT <br/> tests, target board, <br/> patches"]
    DEV -->|PATCH_ID, <br/> on a branch| REV["REVIEW AGENT <br/> code, defects, <br/> documents"]
    REV -->|findings| DEV
    REV -->|review| YOU["YOU <br/> approve"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class LLM entry
    class ANA,DEV,REV focus
    class YOU result
```

!!! info "How to read the picture"
    | Arrow | Meaning |
    |---|---|
    | From the Local LLM | A log of 10,000 lines becomes a few: the Analyst reads code only where they point |
    | **`BUG_ID`** | The cause, and the test that shows it. So the Development Agent knows when its change is right |
    | **`PATCH_ID` and findings** | The two go back and forth until the review has nothing left. The one who has written a change does not judge it alone |
    | To you | You decide with the change and its review in front of you |

#### Connect a Review Agent

It needs no server of its own. **Start a second agent and give it the role**: each agent opens its own connection through SSH, and the one Main MCP gives the boards to one of them after the other. So both can be connected at the same time.

1. Let the Development Agent commit its work on a branch.

2. Start the second agent in the same project. Codex is a good choice when Claude Code has written the change, because it is another model. In VS Code, open its own panel. In a terminal, start it so that it can only read:

    === "Codex"
        ```bash
        codex exec --sandbox read-only -o review.md \
          "You are the Review Agent. Review the branch feat/uart-timeout against main."
        ```

        `AGENTS.md` tells it what this role does. The findings are in `review.md`.

    === "Claude Code"
        ```bash
        claude --permission-mode plan
        ```

        Then write the same sentence as the first prompt.

3. Give the findings to the Development Agent. It checks each one, and corrects what is right.

!!! tip "Review Agents: why use two"
    Claude Code and Codex are different models, so they notice different problems. What both report is probably real, and where they disagree, look yourself.

!!! warning "Review independence: keep the first reviews independent"
    An agent that has read the other review tends to agree with it. Compare the two only after both are finished.

| Way of working | When | How |
|---|---|---|
| Split | The tasks are independent | Each agent gets its own project, or its own branch in the same project, one agent after the other |
| Develop and review | A normal change | One is the Development Agent, the other the Review Agent |
| **Two Review Agents** | An important or unclear change | Both review the same branch independently |
| Same task twice | The best solution is unknown | Both develop it one after the other, each on its own branch, and you choose |

!!! example "Review prompt: prompt for both agents"
    You are the Review Agent. Review the branch feat/uart-timeout against main, check that the documents agree with it, and write your findings to ~/workspace/result/BD-ESP32/reviews/uart-timeout-claude.md. Do not read the review of the other agent before yours is finished.

## Troubleshooting

<br/>

| Problem | Solution |
|---|---|
| `claude` or `codex` is not found | Open a new terminal, so that it loads the new `PATH` |
| After an **update of the server**, a pipeline does not find a program, or a new tool is missing | The conversation still uses the old version, because its `lnxdev-agent_mcp` runs until the conversation ends. Start a new conversation |
| The `lnxdev` tools are missing | Start a new conversation, then check `claude mcp list` or `codex mcp list` |
| The server does not connect over SSH | It must not ask for a password. Copy your key, as in [PC to Server](linux-server-setup.md#pc-to-server) |
| Claude Code finds the server only in one project | `claude mcp add` registers it for the current project. Add `--scope user` for all projects |

!!! success "Next"
    Install the server and its tools in [Linux Server Setup](linux-server-setup.md). Prepare the Sub Agent in [Local LLM](tools/local-llm.md#setup).
