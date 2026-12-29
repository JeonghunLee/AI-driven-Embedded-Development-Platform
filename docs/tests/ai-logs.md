# AI Logs

<br/>

!!! abstract "AI Logs"
    What each AI **was asked**, and what it **answered**: every request to the Local LLM, and the reviews by Codex.
    [Execution Results](index.md) · [Local LLM MCP](../tools/local-llm.md) · [Roles of the AI Agents](../ai-agent-setup.md#roles)

Each **Log** has the whole prompt and the whole answer. The newest request is the first one.

## Local LLM

<br/>

<!-- local-llm-table -->

??? info "About this table"
    One row for each request to the model. A long input is sent in several parts, so one job can have several rows.

    | Column | Meaning |
    |---|---|
    | **From** | Who has asked: an AI agent, a GitHub issue, or a command |
    | **Result** | `answered`, `cut off` when the model had no more room, or the error |
    | **Tokens in / out** | How much the model has read and written |
    | **RUN_ID** | The job that the request belongs to. Its page has the same rows under **AI Logs** |

## Codex

<br/>

<!-- codex-table -->

??? info "About this table"
    Codex works on its own computer, so the server does not see its requests by itself. [`lnxdev-cli ai-log --add`](../specification/cli-commands.md#lnxdev-cli-ai-log) stores them, for example after a review. What Codex does **through the MCP tools** is in the other results, like every job.

## Claude Code

<br/>

<!-- claude-table -->

## What Is Not Published

<br/>

The DB Branch can be public. The server keeps everything in `~/workspace/mcp/sub_mcp/local-llm/ai-logs/`, one file for each day, and hides this on the branch:

| Hidden | Shown instead |
|---|---|
| Source of a target: diffs of commits, and files or text that an agent has sent with `ask_local_llm` | The number of its lines |
| Passwords, tokens, private keys, email addresses, `ssid`, and serial numbers with their name | `<hidden>`, `<token>`, `<private key>`, `<email>` |
| Account, server, IP and MAC addresses | `<user>`, `<server>`, `<address>`, `<mac>` |

Prompts and answers are published only with `publish_details = true` in [`[db_branch]`](../specification/configuration.md). Otherwise only the numbers are.

!!! warning "A program cannot find every secret"
    It knows the usual forms. So never send a secret to an AI.
