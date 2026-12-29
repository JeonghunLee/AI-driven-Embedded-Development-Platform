# AI Logs

<br/>

!!! abstract "AI Logs"
    What each AI **was asked**, and what it **answered**: every request to the Local LLM, and what Codex has analyzed.
    [Execution Results](index.md) · [Local LLM MCP](../tools/local-llm.md) · [Roles of the AI Agents](../ai-agent-setup.md#roles-of-the-ai-agents)

Each **Log** has the prompt and the answer, up to 1000 lines. The server has all of it. The newest request is the first one.

**Only tests and their logs belong here.** A review or a change of the source does not: Git and `result/<BOARD_ID>/reviews/` have it. To remove an entry, delete its line on the server: the next result also takes it from this page.

## Local LLM

<br/>

<!-- local-llm-table -->

??? info "About this table"
    One row for each request to the model. A long input is sent in several parts, so one job can have several rows.

    | Column | Meaning |
    |---|---|
    | **From** | Who has asked: an AI agent, a GitHub issue, or a command |
    | **Result** | `answered`, `split` when the input was too long and each half was asked for alone, `cut off` when the model had no more room for its answer, or the error |
    | **Tokens in / out** | How much the model has read and written |
    | **RUN_ID** | The job that the request belongs to. Its page has the same rows under **AI Logs** |

## Codex

<br/>

<!-- codex-table -->

??? info "About this table"
    Codex works on its own computer, so the server does not see its requests by itself. [`lnxdev-cli ai-log --add`](../specification/cli-commands.md#lnxdev-cli-ai-log) stores them, for example the analysis of a failed test. What Codex does **through the MCP tools** is in the other results, like every job.

## Claude Code

<br/>

<!-- claude-table -->

## What Is Not Published

<br/>

**Passwords, tokens, and private keys are not even stored.** The server keeps everything else in `~/workspace/mcp/sub_mcp/local-llm/ai-logs/`, one file for each day, which only its account can read. The DB Branch can be public, so this is hidden there:

| Hidden | Shown instead |
|---|---|
| Source of a target: diffs of commits and pull requests, files or text that an agent has sent with `ask_local_llm`, and the answers about them, which can quote it | The number of its lines |
| Email addresses, `ssid`, and serial numbers with their name | `<email>`, `<hidden>` |
| Account, server, IP and MAC addresses | `<user>`, `<server>`, `<address>`, `<mac>` |

Prompts and answers are published only with `publish_details = true` in [`[db_branch]`](../specification/configuration.md). Otherwise only who asked, the model, the time, the result, the tokens, and the `RUN_ID` are.

The logs of tests, runs, and commands are published **as they are**, without this filter. `sudo` never shows a password, so none is in them. Never write one into a command or a test.

!!! warning "A program cannot find every secret"
    It knows the usual forms, such as `password = ...` or `ghp_...`. So never send a secret to an AI.
