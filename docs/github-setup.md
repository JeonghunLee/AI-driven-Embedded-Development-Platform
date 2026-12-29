# GitHub Setup

<br/>

!!! abstract "GitHub Setup"
    **Optional.** Start tests from a **GitHub issue**, get the answer as a comment, and publish the results on this site.
    Do it once, after [AI Agent Setup](ai-agent-setup.md). Next: [Environment Verification](environment-verification.md). Tests in a terminal or with an AI agent need nothing of this page.

!!! warning "The server uses HTTPS with a token"
    **One token does both jobs.** They need no SSH key and no login of `gh`:

    | The server does | How | Permission of the token |
    |---|---|---|
    | **GitHub issues**: read, set labels, answer | **HTTPS + token** | **Issues**: Read and write |
    | **DB Branch**: push the test results | **HTTPS + token** | **Contents**: Read and write |

    The token is only in the file [`~/.config/lnxdev-mcp/github-token`](#save-the-token) on the server, never in Git. SSH is for other things, see [SSH or HTTPS](#ssh-or-https).

```mermaid
flowchart LR
    CRON["cron <br/> every 10 minutes"] --> RUN["lnxdev-mcp-issues"]
    TOKEN["GITHUB TOKEN <br/> file on the server"] --> RUN
    RUN -->|Issues| ISSUE["Labels and <br/> comment"]
    RUN -->|Contents| DB[("DB Branch <br/> results")]
    DB --> SITE["Result page"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#7048e833,stroke:#7048e8,stroke-width:2px
    class CRON entry
    class TOKEN focus
    class RUN mcp
    class ISSUE,DB,SITE result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Token** | The key of the server for GitHub. It is a file on the server, never in Git |
    | Issues | The server reads the [labels](tools/issue-labels.md), and answers in a comment |
    | Contents | The server pushes the results onto its DB Branch |
    | cron | Looks for new issues. GitHub never connects to your server |

## What You Need

<br/>

| You want | Steps |
|---|---|
| **Start tests from an issue** | [Token](#token), [Labels](#labels), [Server](#server), [Start by Itself](#start-by-itself) |
| Also publish the results on a site | And [Result Site](#result-site) |
| Let an AI agent read and write issues | Only [install and connect the GitHub MCP](tools/github-mcp.md#setup); it can log in with the browser |
| See the state of the CI | Only [`gh`](#what-gh-is-for) on your PC |
| Let the local LLM commit and push | Only the [SSH key from the server to GitHub](#server-to-github) |

## Who Does What

<br/>

Four programs talk to GitHub. Each one has its own job, its own login, and its own settings:

| Program | Job | Runs on | Login |
|---|---|---|---|
| **`git`** | **The files**: clone, commit, push, and branches | Your PC and the server | SSH key; for the DB Branch, HTTPS with the [token](#token) |
| **`gh`**, the GitHub CLI | **Everything else of GitHub, as a command**: state of the CI, issues, releases, and pull requests | Your PC, the server, and GitHub Actions | On your PC, your own login with the browser. On the server, the [token](#token) |
| **GitHub MCP**, `lnxdev-github-mcp` | **Issues**, for the AI agents and for the tests from issues | The server | Browser for an agent, or the token |
| **Server programs**: `lnxdev-mcp-issues`, `lnxdev-cli publish` | Start tests from issues, answer them, and send results to the [DB Branch](tests/index.md#server-and-db-branch) | The server | [Token](#token) |

### SSH or HTTPS

<br/>

GitHub can be reached in two ways. **Git works with both, but issues only with HTTPS**:

| What is managed | SSH | HTTPS | This platform uses |
|---|---|---|---|
| **[DB Branch](tests/index.md#server-and-db-branch)**: Git with the test results | Possible with Git | Possible | **HTTPS with the [token](#token)**, by itself |
| **GitHub issues**: read, labels, and comments | **Not possible**: SSH is only for Git | **The only way** | **HTTPS with the [token](#token)**, by itself |
| **Source of your board**: Git in `target_projects/<name>` | Possible | Possible | **SSH with a [key](#server-to-github)** |

```mermaid
flowchart LR
    subgraph SRV["LINUX SERVER"]
        RES["Test results"]
        ISS["lnxdev-mcp-issues"]
        SRC["target_projects <br/> source of your board"]
    end
    RES ==>|"HTTPS + token <br/> Git"| DB[("DB Branch")]
    ISS ==>|"HTTPS + token <br/> API"| GI["GitHub issues"]
    SRC -->|"SSH key <br/> Git"| REPO["Repository <br/> of your board"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class RES,ISS focus
    class SRC entry
    class DB,GI,REPO result
    style SRV fill:#7048e811,stroke:#7048e8,stroke-width:2px
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **HTTPS + token** | One token does both: the results and the issues. So this needs no SSH key |
    | SSH key | Only for the source of your board, when you or the local LLM push it from the server |

!!! question "Why not SSH for the DB Branch as well?"
    The issues need the token in any case. With the same token for the results, there is only one login to set up, to renew, and to delete.

!!! note "Another SSH"
    The connection from your PC to the server is also SSH, but has nothing to do with GitHub, see [PC to Server](linux-server-setup.md#pc-to-server).

### What gh Is For

<br/>

`git` knows only files and commits. Whether the CI has passed, or what is in an issue, only GitHub knows, and `gh` asks it:

| You, or the AI agent, want to | Command |
|---|---|
| **See whether the CI has passed**, before a merge or a tag | `gh run list --workflow CI --branch <branch>` |
| Read why it has failed | `gh run view <number> --log-failed` |
| See the open issues | `gh issue list` |
| See what the last release is | `gh release view` |
| Open a pull request, only if you ask for one | `lnxdev-cli pr --create`, which uses `gh pr create` |

| Where | Is `gh` needed? |
|---|---|
| **Your PC** | **Yes, if you change the source of this platform**: the AI agent looks at the CI with it before it merges |
| The server | No. Tests from issues and results use the [token](#token) without `gh`. It is needed only for `lnxdev-cli pr --create` |
| GitHub Actions | It is already there: the workflows use it to set the labels of a request and to write the first answer |

### Settings of Each One

<br/>

| Program | Set it up once | Where it is kept | Check it |
|---|---|---|---|
| **`git`** on your PC | An SSH key that GitHub knows | `~/.ssh` | `ssh -T git@github.com` |
| `git` on the server | [Server to GitHub](#server-to-github): own key, or share that of your PC | `~/.ssh`, and `.git/config` of the project | `lnxdev-cli project state` |
| **`gh`** on your PC | Install it from [cli.github.com](https://cli.github.com/), then `gh auth login` | The password store of your system | `gh auth status` |
| `gh` on the server | `Setup-2: Install Missing Tools` installs it. For one command, lend it the [token](#token), as below | [`~/.config/lnxdev-mcp/github-token`](#save-the-token); `gh` itself keeps nothing | The command below |
| **GitHub MCP** | [Install and connect it](tools/github-mcp.md#setup) | `[github]` in `mcp/configs/server.toml` | `claude mcp list` |
| **Server programs** | [Token](#token), [Server](#server), and [Start by Itself](#start-by-itself) | `~/.config/lnxdev-mcp/github-token`, and `[issues]` and `[db_branch]` in `mcp/configs/server.toml` | [Check It](#check-it) |
| GitHub Actions | Nothing | `.github/workflows/` in the repository | `gh run list` |

```bash
# on the server: gh with the token of this server, only for this one command
GH_TOKEN="$(cat ~/.config/lnxdev-mcp/github-token)" gh issue list --repo OWNER/REPOSITORY
```

!!! success "Tried on 2026-12-28"
    With the token of the server, `gh issue list`, `gh label list`, and `gh run list` have worked on a public repository. The token has only the permissions [Issues and Contents](#create-the-token), so it cannot open a pull request.

!!! warning "Do not log in with `gh auth login` on a shared server"
    Such a login usually reaches **all** your repositories, and every program of your account on the server can use it, also an AI agent. The [token](#create-the-token) reaches only one.

## Why a Token Is Needed

<br/>

!!! warning "GitHub and a token are required, because there is no self-hosted runner"
    A **self-hosted runner** gets a temporary token from GitHub for each job. This server does not use a runner, so it gets none, and **you have to create the token yourself**.

    | Question | Answer |
    |---|---|
    | **What is required?** | A GitHub account, a repository with Issues, and the token |
    | Why no self-hosted runner? | GitHub advises against one in a public repository: a pull request of a stranger could run its code on your server, next to your boards |
    | When is GitHub not required? | For tests in a terminal or with an AI agent |

!!! success "It is free"
    The account, the token, and Issues cost nothing, also with GitHub Free. For a **public** repository, the [result site](#result-site) with GitHub Pages and the standard runners of GitHub Actions are free as well. With a **private** repository, GitHub Pages needs a paid plan, and the minutes of GitHub Actions are limited.

The server **changes something on GitHub while you are not there**. GitHub allows that only to somebody it knows, and the token is the identity of the server.

```mermaid
flowchart LR
    CRON["cron at night <br/> nobody is logged in"] --> RUN["lnxdev-mcp-issues"]
    RUN -->|with token| OK["GITHUB <br/> knows the server <br/> and its permissions"]
    RUN -.->|without token| NO["Refused <br/> anonymous, read only"]
    OK --> DO["Label, comment, <br/> result"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class CRON,RUN entry
    class OK focus
    class DO result
    class NO target
```

The server uses it for these five things, and nothing else:

| When | What it does on GitHub | Permission |
|---|---|---|
| Every 10 minutes | Looks for issues with the label `test:start`, and for [requests of the owner without labels](tools/issue-labels.md#why-labels) | Issues: read |
| A test starts and ends | Changes the label to `test:running`, then to `test:passed`, `test:failed`, or `test:error` | **Issues: write** |
| The test has ended | Writes the result as a comment | **Issues: write** |
| The report is ready | Pushes it to the [DB Branch](tests/index.md#server-and-db-branch) | **Contents: write** |
| After the push | Asks GitHub to build the result site again | **Contents: write** |

### Why Not Another Login

<br/>

| Login | Why it is not enough |
|---|---|
| **Your password** | GitHub does not accept passwords for programs |
| Login with the browser | Somebody must click each time. An AI agent can use it while you are there, but `cron` cannot |
| [SSH key](#server-to-github) | Only for Git: it can push, but not read issues, set labels, or write comments |
| Token of a self-hosted runner | GitHub creates it for each job of a workflow and deletes it afterwards. This server is no runner, so it gets none |
| Login of the GitHub CLI (`gh`) | Usually reaches **all** your repositories. The token reaches only one |

!!! question "Why did AI-driven-CI-CT not need one?"
    Its tests run in GitHub Actions on a self-hosted runner, so GitHub starts them and gives them a temporary token. Here **the server** starts the tests by itself, also when no workflow runs.

### How Safe Is It

<br/>

| If someone gets the token | |
|---|---|
| **Can** | Change issues, and read and change the files of **this one repository**, until the token expires or you delete it |
| Cannot | Reach other repositories, your account, its password, or the server itself |

So give it only the two permissions and an expiration date. Without `[db_branch]`, leave out **Contents**: then it cannot change files.

### Who Can Use the Token

<br/>

**Everybody who has it, with any account or without one.** GitHub looks only at the token, not at the person who sends it. In a public repository, this is what each person can do:

| Action | Everybody | With write access to the repository | With your token |
|---|---|---|---|
| Write an issue or a comment | Yes, as themselves | Yes, as themselves | Yes, **in your name** |
| Add `test:start`, which **starts a test on your server** | No | Yes, as themselves | Yes, **in your name** |
| Change files of the repository | No | Yes, as themselves | Yes, **in your name**, if it has **Contents** |

**An issue of the owner starts by itself**: if it is made with one of the forms, GitHub adds the label. If GitHub Actions is off or has failed, the server [reads the form itself](tools/issue-labels.md#why-labels). An issue of anybody else starts nothing until a maintainer adds it. With the label, the server runs only what [`[issues]`](#server) allows. With `hil = true`, that can also be your real board.

!!! danger "Do not give your token to another person"
    Everything that they do has your name, and it works until the token expires or you [delete it](#delete-the-token).

    | You want | Do this instead |
    |---|---|
    | **Another person** starts tests | Add their account in **your repository → Settings → Collaborators**. They work in their own name, and you can remove only them. They can then also change the files |
    | **Another server** starts tests | Create a token of its own for each server. If one is lost, delete only this one |

!!! warning "A server that somebody else manages"
    Its token is in a file that this person can read. So a token for this server is a token for this person. Do it only with somebody you trust: only this repository, a short expiration date, and only **Issues** if the server pushes no results.

## Steps

<br/>

Do them in this order.

### Token

A fine-grained personal access token lets the server work with GitHub while nobody is logged in.

#### Create the Token

On GitHub, open **Your picture → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**. This is the **Settings** of your account, not of the repository. The [direct link](https://github.com/settings/personal-access-tokens/new) opens the same page.

| Field | Value |
|---|---|
| Token name | For example `test-server-a` |
| Expiration | A date. After it, issues start no more tests until you [renew the token](#renew-the-token) |
| **Repository access** | **Only select repositories**, and only this one |
| Permission **Issues** | **Read and write** |
| Permission **Contents** | **Read and write**, only for results on a DB Branch |
| Other permissions | None, except **Metadata**, which GitHub adds. **Pull requests** only if you allow them in the [GitHub MCP](tools/github-mcp.md#setup) |

!!! info "Terms on the screens"
    | Term | Meaning |
    |---|---|
    | **Fine-grained token** | A password for a program. You choose which repositories it reaches and what it may do there. A **classic** token reaches all of them |
    | **Repository access** | Which repositories the token reaches |
    | **Permissions** | What it may do there: read, or read and write |
    | **Contents** | The files, commits, and branches. After creation, GitHub calls it **code** |
    | **Issues** | The issues with their comments and labels |
    | **Metadata** | The name and other basic data of the repository. GitHub always adds it, read-only |

!!! warning "Why these choices matter"
    The token is in a file on the server and works **without you**. Whoever gets the file can do everything that the token may do.

    | Choice | If it is wrong |
    |---|---|
    | **Only one repository** | With **All repositories**, a lost token opens all your projects |
    | **Only two permissions** | More of them help nobody here, but make a lost token more dangerous |
    | **Read and write** for Issues | With read-only, the server sees the request, but cannot set labels or write the result |
    | **An expiration date** | Without one, a lost token works until somebody notices it |

!!! example "Screen 1: create the token"
    **Your picture → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**

    The red marks show the four choices.

    ![Repository access with only this repository, and the permissions Contents and Issues with Read and write](imgs/github_token_00.png)

    | Red mark, from top to bottom | Where to select it | Used for |
    |---|---|---|
    | 1 | **Repository access → Only select repositories** | Opens the list of repositories |
    | 2 | **Select repositories →** your repository | The one with your issues. Only this one is in the list |
    | 3 | **Permissions → Add permissions → Contents → Access: Read and write** | Test results on the DB Branch. Without `[db_branch]`, remove it with the **x** |
    | 4 | **Permissions → Add permissions → Issues → Access: Read and write** | Requests, labels, and results as comments |

    Then select **Generate token**, and **copy the token at once**: GitHub shows it only this one time. If you have lost it, [renew it](#renew-the-token).

!!! success "Screen 2: check the token"
    **Your picture → Settings → Developer settings → Personal access tokens → Fine-grained tokens →** name of your token

    Compare it with this table.

    ![Page of the token with its expiration date, one repository, and its permissions](imgs/github_token_01.png)

    | On the screen | Must be |
    |---|---|
    | **Expires on** | A date that you have noted. After it, issues start no more tests |
    | **Repository access** | Exactly one repository |
    | **User permissions** | None: the token cannot change your account |
    | **Repository permissions** | Write access only to **code** and **issues** |

!!! tip "Buttons on screen 2"
    | Button | Effect |
    |---|---|
    | **Edit** | Changes the repository or the permissions. The token stays the same |
    | **Regenerate token** | Makes a new token, and the old one ends. [Save the new one](#save-the-token) on the server |
    | **Delete** | Ends the token at once, for example when somebody else has seen it |

#### Save the Token

!!! danger "Important: where the token is saved"
    Only in this one file **on the server**, not on your PC and not in `~/workspace`:

    **`~/.config/lnxdev-mcp/github-token`**

    Nothing saves it for you: neither GitHub, nor the installation, nor a VS Code Task. **You save it yourself, once, with the commands below.**

Run this **on the Linux server**, not in PowerShell. Paste the token and press Enter. It is not shown while you paste it, and it does not get into the history of the shell.

```bash
file=~/.config/lnxdev-mcp/github-token
install -m 600 /dev/null "$file"
read -rsp "Token: " token && printf '%s\n' "$token" > "$file"; unset token
```

!!! info "How it is saved"
    | Step | Command | What it does |
    |---|---|---|
    | **1** | `file=...` | Names the file. The installation has already made its folder |
    | **2** | `install -m 600 /dev/null "$file"` | Makes an empty file that only your account can read and write (`600`), **before** the token is in it. An old token is removed |
    | **3** | `read -rsp "Token: " token` | Waits until you paste the token, and does not show it |
    | **4** | `printf ... > "$file"` | Writes the token into the file, as one line of plain text. It is **not encrypted**: the permission `600` protects it |
    | **5** | `unset token` | Forgets it in the terminal. Now it is only in the file |

    From then on, the server reads the file each time that it works with GitHub. It asks for no login, and nothing has to be restarted.

    To check it without showing the token, type `ls -l ~/.config/lnxdev-mcp/github-token`. The line must begin with `-rw-------`.

!!! info "How long it stays there"
    | What happens | The token |
    |---|---|
    | You delete `~/workspace`, or install the server again | **Stays**, because it is outside the workspace |
    | You save a new token | The new one replaces the old one |
    | You delete the account or the Linux of the server, such as the Ubuntu in WSL | **Is lost.** GitHub cannot show it again, so [renew it](#renew-the-token) |

!!! danger "Keep the token secret"
    Never write it into `mcp/configs/`, a repository, a chat, or the settings of an agent. The file must be readable only by you, or it is refused.

!!! info "Blog, in Korean: GitHub"
    | Post | Topic |
    |---|---|
    | [VSCode Github 의 계정 2개 설정 (Window)](https://ahyuo79.blogspot.com/2025/09/vscode-github-2-window.html) | Two GitHub accounts with SSH keys on Windows |
    | [Github 최근 변화사항 정리](https://ahyuo79.blogspot.com/2023/11/github.html) | Settings and functions of GitHub |
    | [Github Action 기본사용법](https://ahyuo79.blogspot.com/2023/11/github-action.html) | GitHub Actions: basics |
    | [Github Action 확장사용](https://ahyuo79.blogspot.com/2023/11/github-action_22.html) | GitHub Actions: advanced use |

    All posts: [SCM-GITHUB](https://ahyuo79.blogspot.com/search/label/SCM-GITHUB) · [SCM-GIT](https://ahyuo79.blogspot.com/search/label/SCM-GIT) · [DevOps-CI/CD](https://ahyuo79.blogspot.com/search/label/DevOps-CI%2FCD)

### Labels

Create these ten once in **your repository → Issues → Labels → New label**. GitHub creates all others from the forms.

| Label | Needed for |
|---|---|
| `test:start`, `test:running`, `test:passed`, `test:failed`, `test:error` | Start and state |
| `ct-request`, `pl-request`, `ci-cd-request`, `hw-request`, `pt-request` | The form that was used |

What each label means: [Issue Labels](tools/issue-labels.md).

!!! danger "Labels start programs on your server"
    Everybody with triage access can add them. Never add `test:start` to an issue template: then anyone could start the tests.

### Server

On the server, install the official GitHub MCP, which reads and answers the issues:

```bash
~/.local/bin/lnxdev-github-mcp install
```

Then add the repository to `~/workspace/mcp/configs/server.toml`:

```toml
[issues]
repository = "owner/name"
pipelines = ["PL-hello", "CI-HELLO-001", "CD-HELLO-001"]     # tests with mock need no entry here
repeat = 10               # without a label such as repeat:50
```

| Setting | Meaning |
|---|---|
| **`pipelines`** | Every `PIPELINE_ID`, `CI_ID`, and `CD_ID` that issues may start without further approval. All others are refused: `is not enabled for issues` |
| `most_repeats` | The highest number of runs in a label |
| `hil = true` | Issues may also use **real hardware**. Leave it off if that is not acceptable |

### Start by Itself

1. Run it once by hand. Without a waiting request, this prints no error and starts nothing.

    ```bash
    lnxdev-cli issues
    ```

2. Start it every 10 minutes: run `crontab -e` and add this line.

    ```text
    */10 * * * * $HOME/.local/bin/lnxdev-mcp-issues >> $HOME/workspace/mcp/main_mcp/issues.log 2>&1
    ```

### Result Site

Only if the results should be on a MkDocs site like this one. The repository needs the workflow `github_pages.yaml`.

1. On GitHub, open **your repository → Settings → Pages → Build and deployment → Source → GitHub Actions**.
2. Add a `v*` tag for the first release: the site is built from the latest one.
3. Add the server to `server.toml`. Give every server another name, but no real host name if the repository is public.

    ```toml
    [db_branch]
    repository = "owner/name"
    server = "Server-JH"     # your own name for this server, so that you recognize its results
    site = "https://owner.github.io/name"
    ```

The server creates the [DB Branch](tests/index.md#server-and-db-branch) for the results by itself.

!!! danger "The results can be public"
    See [what is published](tests/index.md#setup) before you turn it on.

!!! info "Blog, in Korean: GitHub Pages and MkDocs"
    | Post | Topic |
    |---|---|
    | [Mkdoc 와 Github 문서정리](https://ahyuo79.blogspot.com/2023/08/mkdoc-github.html) | Documents with MkDocs and GitHub |
    | [Github Pages/Mkdocs/ReadMe 정리2](https://ahyuo79.blogspot.com/2026/01/github-pagesmkdocsreadme-2.html) | Why MkDocs for GitHub Pages, and its limits |

    All posts: [DevOps-Mkdocs](https://ahyuo79.blogspot.com/search/label/DevOps-Mkdocs)

## Check It

<br/>

1. Open a [new issue](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/new/choose) with the form **CT Request**, and choose `CT-UART-001`, and `mock`.
2. Look at the issue: GitHub has written the title and the labels `CT_ID:CT-UART-001`, `mode:mock`, and `repeat:…`.
3. GitHub adds the label **`test:start`** within a minute, if you are the owner of the repository. Otherwise a maintainer adds it. A [first answer](tools/github-issue-driven-workflow.md#every-request-gets-an-answer) says which of both.
4. Wait up to 10 minutes. If the server is busy, a [waiting message](tools/github-issue-driven-workflow.md#the-server-is-busy) says so. The label changes to `test:running`, then to `test:passed`, and a comment shows the result.

| Problem | Look at |
|---|---|
| Nothing happens after 10 minutes | `~/workspace/mcp/main_mcp/issues.log` on the server, and whether `crontab -l` shows the line |
| GitHub refuses the token | Its expiration date, the selected repository, and the two permissions |
| The title and the labels stay unchanged | The workflow **Title and labels of a request** in **Actions** |
| The comment has no link | `[db_branch]` with `site`, and the last run of the Pages workflow |

## Server to GitHub

<br/>

Your SSH connection to the server is not a connection to GitHub. `git push` in a window on the server goes **directly from the server to GitHub**, which needs a login of its own. These go to GitHub, each in its own way:

| What | From | Login | Setup |
|---|---|---|---|
| Source of this platform | Your PC | SSH key of your PC | - |
| Test results, and answers to issues | The server, [by itself](tests/index.md#how-the-server-pushes-a-result) | Token, through HTTPS | [Token](#token) |
| **Source of your board**, `~/workspace/target_projects/<name>` | The server | **SSH key** | **This section** |

`~/workspace` itself is no Git repository, and must not become one: `mcp/configs/` belongs to this server, and `result/` and `mcp/tools/` and `target_tools/` are large. Only each project in `target_projects/` is one. It needs three things, and an SSH key is only the first:

| A project needs | What for | Command on the server |
|---|---|---|
| **SSH key** | GitHub lets the server in | See the two ways below |
| **Clone** | Where to push | `lnxdev-cli project clone git@github.com:OWNER/REPOSITORY.git` |
| **Name and email** | Who has made the commit. In a public repository everybody can read them; GitHub offers a [private address](https://github.com/settings/emails) | The clone asks for them |

!!! note "The example that is there"
    After the installation, `target_projects/hello` has a small example. A clone gets a folder next to it, with the name of the repository. Without a repository on GitHub, `lnxdev-cli project init` puts the example into Git, only on this server. See [Several Projects](workspace-structure.md#several-projects).

For the SSH key, the server can have **its own key**, or **share the GitHub SSH key of your PC** over the remote connection (SSH or VS Code Remote-SSH). Choose one for each repository:

| | **Own key of the server** | **Share the GitHub SSH key of your PC with the remote server** |
|---|---|---|
| How | The server has its own deploy key | The remote server uses the key of your PC while you are connected (*SSH agent forwarding*) |
| **Works without you** | **Yes**: the local LLM and `cron` can push at night | No, only while you are logged in |
| Reaches | Only this one repository | Every repository of your GitHub account |
| Private key | A second one, on the server | Stays on your PC, and is never copied |
| Use it for | **The local LLM and automatic work** | Your own `git push` in a terminal on the server |

=== "Own key of the server"

    1. Run the task `Setup: GitHub SSH Key` in the window on the server, or the script. It asks for the Git name and email if they are missing, and shows a public key.

        ```bash
        bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_ssh.sh ~/workspace/target_projects/my-esp32
        ```

    2. Add the key on the GitHub page that it names, and turn on **Allow write access**.
    3. Press Enter. The script checks that the server can push.

=== "Share the GitHub SSH key of your PC"

    The remote server then pushes to GitHub with the key of your PC. The key itself stays on your PC.

    1. On your PC, load your GitHub key into the SSH agent. On Windows, start the agent once in PowerShell as administrator: `Set-Service ssh-agent -StartupType Automatic; Start-Service ssh-agent`

        ```bash
        ssh-add ~/.ssh/id_ed25519      # the key that GitHub knows
        ssh -T git@github.com          # shows your GitHub name
        ```

    2. Allow it for this one server in `~/.ssh/config` on your PC:

        ```text
        Host dev-server
            ForwardAgent yes
        ```

    3. Connect again, with `ssh dev-server` or **Remote-SSH: Connect to Host**, and check it on the remote server:

        ```bash
        ssh-add -l                     # shows the key of your PC
        ssh -T git@github.com          # shows your GitHub name
        ```

        `Permission denied` or `Could not open a connection to your authentication agent` means that the agent on your PC does not run, or has no key: do step 1 again.

    4. The address of the repository must begin with `git@`. If the server had its own key before, remove that setting, because Git would use only that key:

        ```bash
        git remote set-url origin git@github.com:OWNER/REPOSITORY.git
        git config --unset core.sshCommand
        ```

!!! danger "Share a key only with a server that you trust"
    While you are connected, an administrator of the server, and every program of your account there, can use the key for all of your repositories. This includes AI agents. Never write `ForwardAgent yes` under `Host *`.

!!! info "Private keys stay where they are"
    No private key is copied in either way. To revoke the own key of the server, delete it in the repository under **Settings > Deploy keys**.

!!! note "WSL on this PC"
    Agent forwarding is only for SSH. A WSL with an SSH server can use the key of your PC as well.

!!! note "Pull requests need more"
    An SSH key can push, but not open pull requests or read issues. Issues need the [GitHub MCP](tools/github-mcp.md), and pull requests the GitHub CLI [`gh`](#what-gh-is-for), with a login of its own. See [Who Does What](#who-does-what).

## Renew or Delete the Token

<br/>

### Renew the Token

Open the [page of the token](#create-the-token) on GitHub and select **Regenerate token**. The same page shows when it expires. Then [save](#save-the-token) the new one: it replaces the old one in the file. Nothing has to be restarted.

### Delete the Token

You can delete it at any time. Issues, comments, results, and result pages stay.

| After that | State |
|---|---|
| Tests from issues, comments, new results on the site | **Stopped** |
| Tests and pipelines in a terminal or with an AI agent | Work as before |

1. On GitHub, open the [page of the token](#create-the-token) and select **Delete**.
2. On the server, delete the file:

    ```bash
    rm ~/.config/lnxdev-mcp/github-token
    ```

3. Run `crontab -e` and delete the line with `lnxdev-mcp-issues`. Otherwise it writes an error into its log every 10 minutes.

!!! warning "If someone else may have seen it"
    Delete the token on GitHub **first**. Deleting only the file does not make it invalid.

!!! success "Next"
    Check the [workspace](environment-verification.md), then start and find requests with [GitHub Issue-driven Workflow](tools/github-issue-driven-workflow.md).
