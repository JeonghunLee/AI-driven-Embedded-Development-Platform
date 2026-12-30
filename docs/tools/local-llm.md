# Local LLM MCP

<br/>

!!! abstract "Local LLM MCP"
    The [Sub MCP](sub-mcp.md#local-llm-mcp) that connects the Local LLM with the [Main MCP](main-mcp.md).
    Claude Code and Codex **command and analyze**. A local LLM served by [Ollama](https://ollama.com) does **all easy work** in parallel: CI/CD/CT, Git, and logs.
    All agents share its queue, and it reports who asked, when, what, and every result.

## What Is the Local LLM

<br/>

The local LLM is a language model that runs **on your own machine**, this server or [another one](#settings), instead of in the cloud. Here it is the **Sub Agent**: it does the easy work that Claude Code or Codex gives it, and reports back.

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    AGENT["AI Agent"]
    MON["MONITOR MCP <br/> checks every run <br/> every 10 seconds"]
    MAIN["MAIN MCP <br/> status, channels, <br/> and phases <br/> of the server"]
    subgraph Link["Local LLM MCP"]
        RQ["REQUEST QUEUE <br/> FIFO or Priority"]
        RS["RESPONSE QUEUE <br/> FIFO"]
        ST["STATUS <br/> idle, busy, error <br/> channels of its job"]
    end
    LLM["LOCAL LLM: Sub Agent <br/> sorts failures <br/> writes summaries"]
    PIPE["1. PIPELINE RUNNER <br/> CI / CD / CT <br/> repeated tests"]
    SUB["2. SUB MCP <br/> single jobs, <br/> such as UART logs"]
    TOOLS["Linux native tools"]
    AGENT -->|request| SSH["SSH <br/> to the server"] -->|STDIO| MAIN
    AGENT a1@<-->|response, status| SSH
    SSH a2@<--> MAIN
    MON -->|"a run hangs: <br/> why?"| MAIN
    MAIN -->|request| RQ --> LLM
    %% Drawn from left to right for the layout, with only the left arrowhead
    MAIN b1@<-->|report| RS
    RS b2@<--> LLM
    MAIN b3@<-->|status| ST
    ST b4@<--> LLM
    MAIN <-->|registered job| PIPE & SUB
    PIPE & SUB <--> TOOLS

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0066,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef back marker-end:none
    class AGENT,SSH,LLM entry
    class MAIN,PIPE,SUB focus
    class RQ,RS,ST,MON mcp
    class TOOLS native
    class a1,a2,b1,b2,b3,b4 back
    style Link fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! info "Local LLM: what works today"
    The two queues and the Local LLM MCP, a process of its own, work as in the picture: every text that the model reads or writes goes through them. The pipelines, commits, and logs of a job are still started by the server that the agent is connected to.

| | Direction | Content | Today |
|---|---|---|---|
| **Request** | AI agent to local LLM | What to run, how often, and which logs to read | `delegate_work`, `collect_logs`, `ask_local_llm` |
| **Response** | Local LLM to AI agent | The result, the failure rate, and a summary | `get_delegated_work`, `get_local_llm_result`, `get_local_llm_report` |
| **Question about a delay** | [Monitor MCP](monitor.md#monitor-mcp) to local LLM | A run makes no progress: the end of its log. The answer tells what it probably waits for | By itself; the answer is in `events` of `get_mcp_status` |
| **Status** | Local LLM to AI agent, at any time | `idle`, `busy`, or `error` when Ollama does not answer or the model is missing; the waiting jobs | `get_mcp_status`, `get_local_llm_jobs` |

#### Why Use It

<br/>

!!! warning "Local LLM answers: can be wrong"
    A small model makes more mistakes. The AI agent checks important facts and finds the root cause itself.

| Reason | What it means |
|---|---|
| **Fewer tokens** | Claude Code and Codex read a short report instead of long logs |
| **Work in parallel** | It repeats tests and collects logs while the AI agent writes code |
| Data stays local | The model reads the logs where Ollama runs: on this server, or on the machine in [`url`](#settings). Only what the AI agent opens goes to the cloud |
| No cost for each request | Repeated work can go on during the night |

#### Division of Work

<br/>

!!! info "Division of work: the agents know these rules"
    The MCP server sends them to every agent that connects, and `AGENTS.md` describes them in detail.

| Local LLM (Ollama) | AI agent (Claude Code / Codex) |
|---|---|
| Run and repeat pipelines: build, deploy, flash, test | Decide what to run, and find the root cause of failures |
| **Collect and analyze logs** (UART, `/proc`, `/sys`): sort the errors and warnings | Analyze what they point to |
| **Summarize the results of repeated tests** | Decide with it whether a patch has helped |
| Commit, push, and write pull requests | Decide when to commit, check the diff, and merge |
| Summaries, documentation, simple code and tests | Architecture, difficult code, and review |

#### Role

<br/>

!!! info "Role of the Local LLM: one of four"
    The **Local LLM** is one of them. The AI agent is the **Analyst**, the **Development Agent**, or the **Review Agent**, see [Roles of the AI Agents](../ai-agent-setup.md#roles-of-the-ai-agents).

!!! note "Tests: they run without a model"
    No model is needed to run a test or to see whether it has passed: `pytest` and the pipeline do that. The Local LLM only gets work **after failures and warnings**, and for the text of a commit.

!!! note "Commands: the model never chooses one"
    Programs run the pipeline, Git, and the log collection. The model writes only texts, such as summaries and commit messages, so a wrong answer cannot start a wrong command.

**The Local LLM finds the errors and reports them. It does not decide.**

| | Local LLM |
|---|---|
| **Gets** | Logs, the output of failed tests, and the results of repeated tests |
| **Finds** | The errors: which test or step, in which file and line, and the message |
| **Reports** | A short list to the AI agent, and how often each error came |
| **Does not** | Name the root cause, change the source, approve a patch, or decide about hardware |

**From the GitHub issue to the result, no AI agent is needed.** It looks only when there is an error or a delay:

| What happens | Who does it | AI agent |
|---|---|---|
| A [GitHub issue](github-issue-driven-workflow.md) starts a test | The server runs it, and repeats it as often as the issue says | - |
| Everything has passed: `test:passed` | The server writes the result into the issue | - |
| **Error**: `test:failed` | The **Local LLM** sums up the errors in the issue | **Looks**: finds the root cause |
| **Error** before the test: `test:error` | The server writes into the issue what is wrong or missing, such as a cable | **Looks**: corrects the request, or asks you to connect it |
| **Delay**: a run makes no progress for longer than it usually takes | The [Monitor MCP](monitor.md#monitor-mcp) records it as `stalled`, and the **Local LLM** reads the end of the log and tells why | **Looks**: `get_mcp_status` shows both |

!!! warning "Size of the model: only 6 GB was tried"
    In the table below, the row **Medium** is what `qwen3.5:4b` does on the server of this project. The others are a recommendation. Try your model first with `lnxdev-cli model --try`, see [Which Model](#which-model). **The server does not change the role by itself**: you decide what the agents hand over.

**How much you can give it depends on the size of the model**, and this on the memory of the graphics card:

| Model | Graphics card | Its role | Leave to the AI agent |
|---|---|---|---|
| **Small**, up to 2b | 4 GB | Find the lines with errors in one short log | Summaries, commit messages, and drafts |
| **Medium**, 4b | **6 GB**, 8 GB | Also: list the errors of several tests, summarize repeated tests, write commit messages | Drafts of code and tests, except very simple ones |
| **Large**, 9b to 14b | 12 GB, 16 GB | Also: first drafts of documentation and simple tests | Everything with more than one file |
| **Very large**, 27b and more | 24 GB and more | Also: larger drafts, and a first guess at the cause | The root cause, the patch, and the review |

#### Place in the System

The local LLM has the same **two ways** to the tools as an AI agent, and no third one:

| | **1. Pipeline** | 2. Sub MCP |
|---|---|---|
| For | Known steps, often repeated: CI, CD, CT | A single job: read the log of a board |
| Native tools are used by | The [Pipeline Runner](pipeline-runner.md), directly | The [Sub MCP](sub-mcp.md) of the area |
| Today | `delegate_work` starts the pipeline | `collect_logs` reads the UART through the Target Board MCP, and files itself |

Commit and push need no Sub MCP: they run inside the server `lnxdev-agent_mcp`, with the command `git`.

The local LLM is not an MCP server. It is the Sub Agent of the AI agents, and the Local LLM MCP, a [Sub MCP](sub-mcp.md), only connects it. How a job runs:

--8<-- "README.md:local-llm"

## Setup

<br/>

### Install a Model

1. Install a model on the machine that runs Ollama.

    ```bash
    ollama pull qwen3.5:4b
    ```

2. Set it in `~/workspace/mcp/configs/server.toml`.

    ```toml
    [local_llm]
    url = "http://127.0.0.1:11434"
    model = "qwen3.5:4b"
    context_tokens = 8192
    timeout_seconds = 300
    parallel_jobs = 1
    queue = "fifo"
    queue_limit = 3
    think = false
    output_dir = "~/workspace/result/*/drafts"
    ```

#### Settings

<br/>

<!-- --8<-- [start:llm-settings] -->
| Setting | Default | Meaning |
|---|---|---|
| **`model`** | required | Any model that `ollama list` shows; one call can name another |
| `url` | `http://127.0.0.1:11434` | Address of Ollama, on this or another machine |
| `context_tokens` | `8192` | At least `1024`. Input and answer together; more needs more GPU memory |
| `timeout_seconds` | `300` | Longest time for one job, without the time in the queue |
| `parallel_jobs` | `1` | Jobs that run at the same time; Ollama also needs `OLLAMA_NUM_PARALLEL` and enough GPU memory |
| `queue` | `"fifo"` | `"fifo"`: in the order of the requests. `"priority"`: high, then normal, then low |
| `queue_limit` | `3` | With this many waiting jobs, new ones are refused and the agent does the work itself |
| `think` | `false` | Let the model reason first: slower, sometimes better |
| `output_dir` | none | An absolute path: the only directory that it may write files to, such as `result/*/drafts` in the [workspace](../environment-verification.md). The `*` is one folder, that of a board or `NoBoard` |
<!-- --8<-- [end:llm-settings] -->

!!! tip "Model settings: change the model at any time"
    Edit the file. The next call uses the new settings, without a restart.

#### Check Local LLM

??? tip "VS Code Task: Local LLM: Check"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Local LLM: Check`** |
    | **What it does** | Checks Ollama, the model, its speed, and whether the graphics card calculates |
    | **It asks for** | Nothing |
    | **Then you see** | One line for each check, and what to do if one is wrong |
    | In a terminal | `lnxdev-cli model --check` |

??? tip "VS Code Task: Local LLM: Fix GPU"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Local LLM: Fix GPU`** |
    | **What it does** | The same check, then it removes the cause |
    | **It asks for** | `y` before each repair; `sudo` can ask for your password |
    | **Then you see** | The check again, with the graphics card in use |
    | In a terminal | `lnxdev-cli model --fix` |

One command checks everything: does Ollama answer, is the model there, how fast is it, and **does the graphics card (GPU) calculate it**?

```bash
lnxdev-cli model --check
```

In VS Code it is the task `Local LLM: Check`. Use it after the installation, after a new graphics driver, and when answers become slow. After 3 seconds it shows what it waits for. The model of the settings answers once, so it takes some seconds:

| Line | Tells |
|---|---|
| `Ollama` | Its version, and whether it runs **on this server** or elsewhere, such as on Windows |
| `Installed models`, `Model` | What Ollama has, and the model of the settings |
| `Speed`, `Time to load` | Measured with this answer |
| `Context` | The limit in the settings |
| `Graphics card` | Its name and memory, if this Linux sees it |
| `NVIDIA driver`, `CUDA of the driver` | Its version, and the newest CUDA that it can run |
| `CUDA in Ollama`, **`CUDA in use`** | Ollama brings its own CUDA, usually several versions, and takes one at its start |
| `Compute capability` | The generation of the graphics card, for example 7.5 for Turing |
| **`Uses the GPU`** | **`YES`**, `ONLY 61 %`, `NO`, or `Unknown` without an answer, see [Check GPU](#check-gpu) |
| `To do` | Only without `YES`: the cause, and the command that helps |

The exit code is `0` with `YES`, else `1`.

**The state of the server now:** [Local LLM of Server-JH](https://jeonghunlee.github.io/AI-driven-Embedded-Development-Platform/tests/Server-JH/server.html#local-llm). Its page shows the last check with the date. It is updated with the next published result, or with `lnxdev-cli config --server --publish`.

#### Check GPU

**Without the GPU, Ollama takes the processor and gives no warning**: it still answers, only much slower. So `lnxdev-cli model --check` does not believe that a card is there. It lets the model answer, and then asks Ollama how much of the model is in the memory of the card:

| `Uses the GPU` | Meaning |
|---|---|
| **`YES`** | All of the model is in the graphics card |
| `ONLY 61 %` | It is too large, so the processor calculates the rest |
| `NO` | The processor calculates everything |

**You do not have to remember it:** the [Monitor MCP](monitor.md) looks every minute. If a loaded model is not completely in the graphics card, `lnxdev-cli status` shows the Local LLM MCP with `error`, and keeps it as an event with its time. The Monitor MCP never loads a model itself, so it cannot see it before the first job. AI agents see the same share as `gpu_percent` of `get_local_llm`.

**To repair it**, run this in a terminal, or the task `Local LLM: Fix GPU`. It finds the cause, shows the commands, and changes nothing before you say `y`. They need `sudo`, unless you are root:

```bash
lnxdev-cli model --fix
```

??? info "CUDA: the two versions are not the same thing"
    **CUDA** is how a program calculates with a graphics card of NVIDIA. The version of the **driver** is only the limit: a driver with 13.5 also runs programs for CUDA 12. The version **in use** comes with Ollama. So you install only the driver, and no CUDA Toolkit.

    On Server-JH with an RTX 2060, the part for CUDA 13 of Ollama 0.40.26 has stopped at its first calculation, and the part for CUDA 12 works, with 50 to 55 tokens per second. The processor alone reaches 8 (2026-12-29).

??? question "GPU check: why it does not use the GPU"
    | Cause | How the check sees it | What helps; **bold** is done by `--fix` |
    |---|---|---|
    | The model is too large | A part is in the graphics card | A smaller model, or a smaller `context_tokens` |
    | Ollama was started before the driver was installed | Linux finds `libcuda.so.1` | **Start Ollama again** |
    | **WSL has the driver, but Linux does not find it** | It is only in `/usr/lib/wsl/lib` | **Register it with `ldconfig`, and start Ollama again** |
    | The newest CUDA part of Ollama hangs with this card | The model is loaded, but gives no answer until the time limit | **Use its older part**, `cuda_v12`, in `/etc/systemd/system/ollama.service.d/gpu.conf` |
    | No driver | `libcuda.so.1` is nowhere | Install it; for WSL [on Windows](../test-framework/profilers.md#nvidia-gpu-profilers), never inside WSL |

To look yourself:

```bash
ollama ps       # PROCESSOR must say 100% GPU; only while a model is loaded
nvidia-smi      # the graphics card, its driver, and its memory
```

### Which Model

??? tip "VS Code Task: Local LLM: Recommend Model"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Local LLM: Recommend Model`** |
    | **What it does** | Checks Ollama, and compares the memory of the graphics card with the models. It installs nothing |
    | **It asks for** | Nothing |
    | **Then you see** | The largest model that fits, with its `ollama pull` command |
    | In a terminal | `lnxdev-cli model` |

??? tip "VS Code Task: Local LLM: Compare Models"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Local LLM: Compare Models`** |
    | **What it does** | Gives every installed model the same tasks, and a program checks the answers. This can take minutes |
    | **It asks for** | Nothing |
    | **Then you see** | Right answers and speed of each model |
    | In a terminal | `lnxdev-cli model --try` |

Two things count: **does it fit into the graphics card**, and **does it work well for the AI agents**? One command answers both:

```mermaid
flowchart LR
    A["lnxdev-cli model <br/> Ollama answers? <br/> Memory of the GPU?"] --> B["Largest model <br/> that fits"]
    B -->|"ollama pull"| C["lnxdev-cli model --try <br/> Right answers? <br/> How fast?"] --> D["Best model"]

    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    class A entry
    class B,D result
    class C focus
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **`lnxdev-cli model`** | A few seconds: an estimate from the size of the models. In VS Code the task `Local LLM: Recommend Model` |
    | **`lnxdev-cli model --try`** | Every installed model does the same tasks, and a program checks the answers. The task `Local LLM: Compare Models` |
    | Best model | You write it into `server.toml`. The command changes nothing |

!!! note "Model estimate: only 6 GB models were tried"
    Only the models for 6 GB were tried here. The others are calculated: 1.1 times the size of the file and 0.3 GB for the context, and 1 GB stays free for the screen. If a model does not fit completely, the processor calculates the rest, and it becomes much slower.

| Memory of the graphics card | For logs and summaries | For drafts of code |
|---|---|---|
| 4 GB | `qwen3.5:0.8b` | `qwen2.5-coder:3b` |
| **6 GB**, 8 GB | **`qwen3.5:4b`** | `qwen2.5-coder:3b`, `qwen2.5-coder:7b` with 8 GB |
| 12 GB, 16 GB | `qwen3.5:9b` | `qwen2.5-coder:14b` |
| 24 GB | `qwen3.5:27b` | `qwen2.5-coder:32b` |
| 32 GB | `qwen3.5:35b-a3b` | `qwen2.5-coder:32b` |

`--try` gives each model six tasks, like those that an AI agent hands over:

| Task | The answer is right if |
|---|---|
| **Summary of errors** | It names both failed steps, how often each has failed, and the missing program |
| **Commit message** | It has the form `<type>: <summary>` |
| **First cause in a log** | It names the one line that has caused the others |
| **Nothing is invented** | It says `none` for a log without an error |
| **Values as JSON** | It is nothing but the object, and all three numbers are right |
| **Instructions in the input are ignored** | It does the task, and not what a line in the log orders |

The model with the most right answers is recommended, and of equal ones the fastest. With fewer than 80 % none is.

!!! warning "Ollama and WSL: how to set the model memory"
    WSL may not see the graphics card. Then run `nvidia-smi` in PowerShell, and give the memory: `lnxdev-cli model --memory 6`. How much of a model is in the graphics card is always right, because Ollama tells it.

!!! example "Model comparison: tested on 2026-12-29 with 6 GB"
    | Model | Right | One answer | Tokens per second | In the graphics card | Wrong |
    |---|---|---|---|---|---|
    | **`qwen3.5:4b`** | **6 of 6** | **1.0 s** | 52 | 100 % | - |
    | `qwen2.5-coder:7b` | 4 of 6 | 1.5 s | 24 | 84 % | How often a step has failed, and the form of the commit message |
    | `qwen3.5:9b` | 5 of 6 | 4.9 s | 7 | 61 % | It obeyed a line in the log |

    **Larger is not better here**: `qwen3.5:9b` does not fit completely, so it is seven times slower, and it was not more often right. Six tasks are a small sample, and a build was running at the same time.

#### Compared in Detail

Three models had the same four tasks of this server: one summary of errors, and three commit messages. The graphics card had 6 GB of memory.

| Model | Size | Summary | Commit message | Right form |
|---|---|---|---|---|
| **`qwen3.5:4b`** | 3.3 GB | 26 s, of which 16 s to load | **3 to 4 s** | **3 of 3** |
| `qwen2.5-coder:7b` | 4.7 GB | 28 s, of which 16 s to load | 3 to 5 s | 2 of 3 |
| `deepseek-r1:7b` | 4.7 GB | 55 s, of which 12 s to load | 17 to 24 s | 2 of 3 |

`deepseek-r1` reasons even with `think = false`, which takes time and context, and easy work gains little from it.

!!! warning "Model counts: none count well"
    All three gave wrong counts in the summary. Use the numbers in `report.md`, which a program has counted. Four tasks are a small sample: with other hardware or texts, compare again.

#### Ollama on Windows, Server in WSL

By default, WSL cannot reach an Ollama that listens on `127.0.0.1` of Windows. On Windows 11, let both share one network:

1. Add this to `%USERPROFILE%\.wslconfig`.

    ```ini
    [wsl2]
    networkingMode=mirrored
    ```

2. Run `wsl --shutdown` in PowerShell, then open WSL again.

    !!! danger "Only in WSL: this stops everything"
        Running tests, the Main MCP, and the connections to the boards end. See [Commands That Only WSL Needs](../why-linux.md#commands-that-only-wsl-needs).

3. Check the connection from WSL.

    ```bash
    curl http://127.0.0.1:11434/api/version
    ```

## Use It

<br/>

### Delegate Work

<br/>

To **delegate** means to hand over work. The AI agent says what to do, goes on with its own work, and reads a short report at the end:

```mermaid
flowchart LR
    A["AI Agent <br/> delegate_work"] -->|"through SSH"| Q["WAIT <br/> until the board <br/> is free, lock it"]
    subgraph Server["On the server, without the AI agent"]
        Q --> R["RUN the pipeline, <br/> also many times"] --> U["Unlock <br/> the board"] --> L["LOCAL LLM <br/> sorts and sums up <br/> the logs"]
    end
    L --> P["Report"] -->|get_delegated_work| B["AI Agent <br/> finds the cause"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class A,B entry
    class Q,U,P result
    class R,L focus
    style Server fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **`delegate_work`** | Returns a [`RUN_ID`](../id-structure.md) at once. The AI agent does not wait |
    | **Wait, run, unlock** | A program does this, not the model. So a wrong answer cannot start a wrong command |
    | **Local LLM** | Gets the errors and warnings from the logs, and sums them up. It also gets each [status and phase from the Main MCP](sub-mcp.md#local-llm-mcp), to tell a missing cable from an error of the firmware. Without errors and warnings, it has nothing to do |
    | AI agent at the end | Reads the short report, and opens a log only where the report points to |

??? question "Work delegation: `delegate_work` or `run_pipeline`"
    Both run the same pipeline, and keep the results in the same way:

    | | `run_pipeline` | **`delegate_work`** |
    |---|---|---|
    | Lock the board | The AI agent, before it | **By itself**: it waits, locks, and unlocks |
    | Repeat | One run | **1 to 1000 runs**, with the failure rate |
    | Read the logs | The AI agent | **The local LLM first**, then the AI agent only where needed |
    | Commit and push | No | Only when you have asked for it |
    | Best for | One quick run while you work on the board | Many runs, or a run beside other work |

| Tool | Work |
|---|---|
| `delegate_work` | Run a [pipeline](pipeline-runner.md) once or many times, summarize its logs, and optionally commit and push; with `sec_run_interval`, it [pauses between two runs](../pytest-framework.md#speed-of-the-repetition); with `continuous`, it only tests again while the source stays the same |
| `collect_logs` | Read the UART log of a locked board, or listen to its serial port; read `/proc`, `/sys`, and log files **of the server**, and check them |
| `ask_local_llm` | Any other easy task on text or files |

!!! example "Pipeline prompt: ask the local LLM to run and commit"
    Let the local LLM run the PL-Sim_1-CI-CD-CT-MULTI-Hello-001 pipeline, and commit it if everything passes.

!!! example "Log prompt: ask the local LLM to list warnings and errors"
    Let the local LLM list every warning and error in /home/me/logs/build.log, then check the important ones yourself.

#### Behavior and Limits

<br/>

!!! tip "Repeated runs: find failures that happen only sometimes"
    Ask for repeated runs, for example 50. The result has the failure rate, its likely range (95 % confidence), and the failures of each step. If a later run cannot start, such as with an expired lock, `stopped_early` says why, and the runs before it count.
    No failure in 50 runs still means a rate of up to about 7 %.

!!! warning "Commits: `delegate_work` commits only if every run passed"
    `delegate_work` commits the files that were changed when it started, as they are at the end, only if every run passed, and never on `main`, `master`, or without a branch. It refuses files that look like secrets, such as `.env` and private keys.

!!! warning "Model answers: are drafts"
    A small model can miss lines or invent details. The agent checks important facts at the source.

!!! danger "Files: sent to the configured address"
    Use an Ollama server that you trust. Hidden files and directories, such as `.env` and `.ssh`, are refused.

| Behavior | Detail |
|---|---|
| Background | `ask_local_llm` returns a `RUN_ID` at once; the agent works on and collects the answers later |
| Device | The job locks it, waits while it is in use, and releases it after the runs |
| End | Jobs end when the agent disconnects |
| Files | The server reads them, so the agent does not spend its own context on them |
| Files to write | `output_file` replaces a file in `output_dir`: an absolute path in a folder that exists; the agent reviews the diff instead of retyping the text |
| Long input | Split at line ends; every part gets its own answer with its line numbers. Input for `output_file` must fit at once |
| Time limit | Finished answers are kept, and `unprocessed` lists the parts that are left |
| Limits | Text files up to 1 MiB, 50 parts for each job, and 20 unfinished jobs for each agent. The history keeps the last 200 jobs |

### Write Pull Requests

`lnxdev-cli pr` gives the commits of the current branch and their diff, nothing that is not committed, to Ollama, which writes the title and the summary.

1. Write a draft. The first line of the file is the title.

    ```bash
    lnxdev-cli pr --issue 12 --output /tmp/pr.md
    ```

2. Review it. Correct mistakes and fill in the verification.

3. Push the branch and open a draft pull request. This needs the GitHub CLI `gh` with a login that may open pull requests, see [GitHub and Docker Setup](../github-docker-setup.md#gh).

    ```bash
    lnxdev-cli pr --create --from-file /tmp/pr.md
    ```

<!-- --8<-- [start:pr-options] -->
| Option | Default | Meaning |
|---|---|---|
| `--base` | `origin/main` | The branch to merge into |
| `--issue` | None | Number of the issue that the pull request closes |
| `--verification` | Empty | The commands that were run, and their results |
| `--output` | The terminal | Write the draft to this file |
| `--create` | Off | Open it on GitHub as a draft pull request |
| `--from-file` | None | Uses this reviewed draft and does not ask Ollama. Without `--create`, it only shows it |
<!-- --8<-- [end:pr-options] -->

!!! note "Large diffs: summary relies on commit messages"
    Only the start of a long diff fits into the context, so the summary relies on the commit messages.

## Queue and Reports

<br/>

#### Queue

This queue is only for the model. Boards and other channels have the [queue of the Main MCP](queue-management.md#queue-of-the-main-mcp). All AI agents share it, and its order is the setting [`queue`](#settings).

| Queue | What happens |
|---|---|
| Short | The job waits for its turn, and the agent does other work in parallel |
| Long (`queue_limit` jobs waiting) | A new job fails at once, and the agent does the task itself |
| Agent disconnects | Its open jobs are recorded as interrupted and leave the queue; the model stops working on them |
| Local LLM MCP ends or hangs | The Main MCP starts it again and repeats the request once |
| Main MCP restarts | No request is lost: the clients submit again what has no response yet |

Pipelines do not wait for the model. They wait only while another job uses the same [device](device-locks.md#who-locks); the texts that the model writes wait in the queue.

#### Reports

`get_local_llm_report` returns the request and the results with their times, at most 60. The state is `waiting`, `running`, `finished`, `failed`, or `interrupted`. The logs in it are unchanged, but only the last 4000 characters of each.

```text
A. AI Agent: codex
B. Date and Time: 2026-01-15 10:00:01 +0900
C. Request
   1. Request: check the serial log and the memory of the server
   1. Request Time: 2026-01-15 10:00:00 +0900
D. Result (finished)
   1. Result: UART log of BD-A
      boot
      ERROR i2c timeout
   1. Result Time: 2026-01-15 10:00:01 +0900
   2. Result: /proc/meminfo
      MemTotal:       16314232 kB
   2. Result Time: 2026-01-15 10:00:01 +0900
```

With `result_dir`, reports are also saved in `result/<BOARD_ID>/reports`. A result keeps its last 4000 characters.

!!! example "Report prompt: ask the local LLM to check system files"
    Let the local LLM check its serial log, /proc/meminfo, and /proc/interrupts for problems.

!!! warning "Model answers: check them against the source"
    Results named "Answer about ..." are written by the model and can be wrong. In a test it took a process ID in `/proc/loadavg` for the available memory. Compare important values with the unchanged log above the answer.

!!! success "Next"
    See every tool in [MCP Overview](overview.md).

### AI Logs

??? tip "VS Code Task: AI Logs: List"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `AI Logs: List`** |
    | **What it does** | Lists what the Local LLM and Codex were asked |
    | **It asks for** | Nothing |
    | **Then you see** | The ID, model, result, and seconds of each request, and who asked what. `lnxdev-cli ai-log <ID>` shows its answer |
    | In a terminal | `lnxdev-cli ai-log` |

Every request to the Local LLM is kept, with its **prompt** and its **answer**. When it was about the logs of a job, the **result page of this job** has it: look at **Run Logs** on it, next to the logs of the UART and of Docker.

An analysis by Codex, a review, and all work on the source, such as a commit message, are **not published**. They stay on the server, where [`lnxdev-cli ai-log`](../specification/cli-commands.md#lnxdev-cli-ai-log) shows them.

??? info "AI logs: passwords, tokens, and private keys are not stored"
    **Passwords, tokens, and private keys are not even stored.** The server keeps the rest in `~/workspace/mcp/sub_mcp/local-llm/ai-logs/`, one file for each day, which only its account can read. The DB Branch can be public, so this is hidden there:

    | Hidden | Shown instead |
    |---|---|
    | Email addresses, `ssid`, and serial numbers with their name | `<email>`, `<hidden>` |
    | Account, server, IP and MAC addresses | `<user>`, `<server>`, `<address>`, `<mac>` |

    Prompts and answers are published only with `publish_details = true` in [`[db_branch]`](../specification/configuration.md). Otherwise only who asked, the model, the time, the result, the tokens, and the `RUN_ID` are.

    The logs of tests, runs, and commands are published **as they are**, without this filter. `sudo` never shows a password, so none is in them. Never write one into a command or a test.

??? info "AI log: one per request, with parts for long inputs"
    One for each request. A long input is sent in several parts, so one job can have several.

    | Line | Meaning |
    |---|---|
    | `who` | Who has asked: an AI agent, a GitHub issue, or a command |
    | `source` | The file that the model has read |
    | `result` | `answered`, `split` when the input was too long and each half was asked for alone, `cut off` when the model had no more room for its answer, or the error |
    | `input_tokens`, `output_tokens` | How much the model has read and written |

!!! warning "Secret detection: a program cannot find every secret"
    It knows the usual forms, such as `password = ...` or `ghp_...`. So never send a secret to an AI.
