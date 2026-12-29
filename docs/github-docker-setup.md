# GitHub and Docker Setup

<br/>

!!! abstract "GitHub and Docker Setup"
    **Optional.** The server works with GitHub and Docker Hub by itself. For each of them it needs **one token**, which you create once.
    Before: [AI Agent Setup](ai-agent-setup.md) · Next: [Environment Verification](environment-verification.md)

## How It Works

<br/>

```mermaid
flowchart LR
    subgraph SRV["LINUX SERVER"]
        T1["GITHUB TOKEN"]
        T2["DOCKER TOKEN"]
    end
    CLI["gh on your PC <br/> your own login"] --> GH
    T1 -->|"issues, results"| GH[("GitHub")]
    T2 -->|"images"| HUB[("Docker Hub")]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class CLI entry
    class T1,T2 focus
    class GH,HUB result
    style SRV fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

| You want | You need |
|---|---|
| **Start tests from a GitHub issue**, and publish results | [GitHub Token](#github-token), then [GitHub Issues](#github-issues) |
| **Build in Docker** on this server | No token: only [install Docker](#docker-images) |
| Register your own image | [Docker Token](#docker-token), then [Docker Images](#docker-images) |
| See whether the CI has passed | [`gh`](#gh) on your PC |

!!! danger "Important for both tokens"
    **Copy a token at once**: it is shown only one time. Whoever has it works **in your name**. Never write it into a chat, a repository, or a `Dockerfile`, and never give it to an AI agent.

??? question "Why a token is needed"
    The server changes issues while nobody is logged in, and GitHub allows this only to somebody it knows.

    | Other login | Why it is not enough |
    |---|---|
    | Password | GitHub does not accept it for programs |
    | Login with the browser, or `gh` | Somebody must click, and it reaches **all** your repositories. The token reaches only one |
    | SSH key | Only for Git: it cannot read issues or write comments |
    | Token of a self-hosted runner | GitHub gives one only to a runner. This server is none: in a public repository, a stranger could run code on it |

## HTTPS and gh

<br/>

GitHub is reached through **HTTPS**, by the server with its token, and by you with `gh`:

```mermaid
flowchart LR
    subgraph SRV["LINUX SERVER: HTTPS + TOKEN"]
        PUSH["git push <br/> test results"]
        ISS["lnxdev-mcp-issues <br/> every 10 minutes"]
    end
    subgraph PC["YOUR PC: gh, your own login"]
        GHC["gh <br/> you or the AI agent"]
    end
    PUSH -->|"Git"| DB[("DB Branch")]
    ISS -->|"read, label, <br/> comment"| GI["GitHub issues"]
    GHC -->|"has the CI <br/> passed?"| CI["GitHub Actions"]
    GHC --> GI

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class PUSH,ISS focus
    class GHC entry
    class DB,GI,CI result
    style SRV fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style PC fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
```

| What | How | Login |
|---|---|---|
| **The server pushes results** | `git push` through HTTPS, onto its [DB Branch](tests/index.md#server-and-db-branch) | [GitHub token](#github-token) |
| **The server works with issues** | The API of GitHub through HTTPS, with the [GitHub MCP](tools/github-mcp.md) | The same token |
| **You or the AI agent ask GitHub** | [`gh`](#gh) on your PC, also through HTTPS | Your own, once with the browser |

!!! warning "This is not the SSH key"
    An SSH key can only push and pull with Git. **It cannot read or answer issues**, so results and issues use the token.
    Only the **source of your board** is pushed with an SSH key, see [Server to GitHub](workspace-structure.md#server-to-github). The SSH key from your PC to the server has nothing to do with GitHub.

## GitHub Token

<br/>

**1. Create it:** Your picture → Settings → Developer settings → Personal access tokens → Fine-grained tokens → [Generate new token](https://github.com/settings/personal-access-tokens/new)

| Field | Value |
|---|---|
| Expiration | A date |
| **Repository access**, red marks 1 and 2 | **Only select repositories**: only this one |
| **Contents**, red mark 3 | **Read and write**, for the results. Without a [result site](#result-site), leave it out |
| **Issues**, red mark 4 | **Read and write** |

![Repository access with only this repository, and the permissions Contents and Issues with Read and write](imgs/github_token_00.png)

**2. Save it** on the server. Paste the token and press Enter; it is not shown:

```bash
file=~/.config/lnxdev-mcp/github-token
install -m 600 /dev/null "$file"
read -rsp "Token: " token && printf '%s\n' "$token" > "$file"; unset token
```

## Docker Token

<br/>

**1. Create it:** on [Docker Hub](https://hub.docker.com/), your picture → Account settings → Personal access tokens → Generate new token

| Field | Value |
|---|---|
| Expiration date | A date |
| **Repository permissions**, red mark 1 | **Read & Write**. The default in the picture, `Repo Public Read-only`, cannot register an image |
| **Allow Cloud Sandboxes access**, red mark 2 | **Off** |

![Page Create access token, with red marks at the repository permissions and at Allow Cloud Sandboxes access](imgs/docker_token_00.png)

**2. Save it** on the server. Paste the token at `Password:`; it is not shown:

```bash
docker login -u <account>          # check: Login Succeeded
```

## Renew or Delete a Token

<br/>

If someone else has seen a token, delete it on the website **first**.

| | GitHub | Docker Hub |
|---|---|---|
| **Saved in**, not encrypted | `~/.config/lnxdev-mcp/github-token` | `~/.docker/config.json` |
| **Renew** | **Regenerate token**, then save it again | Create a new one, then `docker login` again |
| **Delete** | **Delete**, then delete the file and the line in `crontab -e` | **Delete**, then `docker logout` |
| Without it | Issues and new results stop | Registering images stops |

## gh

<br/>

`git` knows only files and commits. `gh` asks GitHub for everything else. Install it on **your PC** from [cli.github.com](https://cli.github.com/), then log in once with `gh auth login`.

| Question | Command |
|---|---|
| **Has the CI passed?** | `gh run list --workflow CI --branch <branch>` |
| Why has it failed? | `gh run view <number> --log-failed` |
| Which issues are open? | `gh issue list` |

!!! warning "Not on the server"
    Do not type `gh auth login` there: such a login reaches **all** your repositories, and every program of your account can use it. The server needs only the [token](#github-token).

## GitHub Issues

<br/>

1. Create these ten labels in **your repository → Issues → Labels**: `test:start`, `test:running`, `test:passed`, `test:failed`, `test:error`, `ct-request`, `pl-request`, `ci-cd-request`, `hw-request`, and `pt-request`. See [Issue Labels](tools/issue-labels.md).
2. Install the GitHub MCP, which reads and answers the issues:

    ```bash
    ~/.local/bin/lnxdev-github-mcp install
    ```

3. Name the repository in `~/workspace/mcp/configs/server.toml`, and what issues may start. Everything else is refused:

    ```toml
    [issues]
    repository = "owner/name"
    pipelines = ["PL-hello", "CI-HELLO-001", "CD-HELLO-001"]     # tests with mock need no entry here
    repeat = 10               # without a label such as repeat:50
    ```

4. Try it once with `lnxdev-cli issues`. Then start it every 10 minutes: run `crontab -e`, and add this line:

    ```text
    */10 * * * * $HOME/.local/bin/lnxdev-mcp-issues >> $HOME/workspace/mcp/main_mcp/issues.log 2>&1
    ```

!!! danger "Important"
    **The label `test:start` starts a program on your server.** An issue of the owner gets it by itself; for all others a maintainer adds it. With `hil = true`, issues also use your **real boards**.

## Result Site

<br/>

Only if the results should be on a site like this one:

1. **Your repository → Settings → Pages → Source → GitHub Actions**. The repository needs the workflow `github_pages.yaml`.
2. Add a `v*` tag: the site is built from the latest one.
3. Name the server in `server.toml`, but not with its real host name:

    ```toml
    [db_branch]
    repository = "owner/name"
    server = "Server-JH"     # your own name for this server, so that you recognize its results
    site = "https://owner.github.io/name"
    ```

!!! danger "The results can be public"
    See [what is published](tests/index.md#setup) before you turn it on.

## Docker Images

<br/>

Install Docker on the server. It asks for your password, and then runs only for your account, without the rights of root:

```bash
lnxdev-cli install docker
docker run --rm hello-world        # check: Hello from Docker!
```

A project with a [`Dockerfile`](toolchains.md#build-in-docker) is now built in Docker. To register its image:

1. Name the image in the first line of the [`Dockerfile`](toolchains.md#build-in-docker): `# image: <account>/<PROJECT>-build:1.0`
2. Let the AI agent run a [`CI_ID`](pipeline/ci.md) of the project. This makes the image, and tests it.
3. Send it:

    ```bash
    docker push <account>/<PROJECT>-build:1.0
    ```

!!! danger "Important"
    **Everybody can download it.** No source, password, or key in an image. After a change, raise the version, and never replace an old one.

| Registered | Builds | Download |
|---|---|---|
| [`jeonghunlee/hello-build:1.0`](https://hub.docker.com/r/jeonghunlee/hello-build) | `hello` | 38 MB |
| [`jeonghunlee/esp32-build:6.1.1`](https://hub.docker.com/r/jeonghunlee/esp32-build) | `esp32`, with ESP-IDF 6.1.1 | 4.2 GB, 13 GB on the disk |

## If Something Fails

<br/>

To try the issues, open a [new one](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/issues/new/choose) with the form **CT Request**, `CT-UART-001`, and `mock`. Within 10 minutes it has the label `test:passed`, and a comment with the result.

| Problem | Look at |
|---|---|
| Nothing happens | `~/workspace/mcp/main_mcp/issues.log`, and whether `crontab -l` shows the line |
| GitHub refuses the token | Its expiration date, the repository, and the two permissions |
| The title and the labels stay unchanged | The workflow **Title and labels of a request** in **Actions** |
| The comment has no link | `[db_branch]` with `site`, and the last run of the Pages workflow |
| `docker: command not found` | [Install](#docker-images) |
| `Cannot connect to the Docker daemon` | `systemctl --user restart docker` |
| `unauthorized: incorrect username or password` | [Log in](#docker-token) with a new token |
| `requested access to the resource is denied` | The token can only read, or the image has the name of another account |
| `no space left on device` | `docker image ls`, then `docker image rm <image>` |

??? info "Blog, in Korean: GitHub"
    | Post | Topic |
    |---|---|
    | [VSCode Github 의 계정 2개 설정 (Window)](https://ahyuo79.blogspot.com/2025/09/vscode-github-2-window.html) | Two GitHub accounts with SSH keys on Windows |
    | [Github 최근 변화사항 정리](https://ahyuo79.blogspot.com/2023/11/github.html) | Settings and functions of GitHub |
    | [Github Action 기본사용법](https://ahyuo79.blogspot.com/2023/11/github-action.html) | GitHub Actions: basics |
    | [Github Action 확장사용](https://ahyuo79.blogspot.com/2023/11/github-action_22.html) | GitHub Actions: advanced use |

    All posts: [SCM-GITHUB](https://ahyuo79.blogspot.com/search/label/SCM-GITHUB) · [SCM-GIT](https://ahyuo79.blogspot.com/search/label/SCM-GIT) · [DevOps-CI/CD](https://ahyuo79.blogspot.com/search/label/DevOps-CI%2FCD)

??? info "Blog, in Korean: GitHub Pages and MkDocs"
    | Post | Topic |
    |---|---|
    | [Mkdoc 와 Github 문서정리](https://ahyuo79.blogspot.com/2023/08/mkdoc-github.html) | Documents with MkDocs and GitHub |
    | [Github Pages/Mkdocs/ReadMe 정리2](https://ahyuo79.blogspot.com/2026/01/github-pagesmkdocsreadme-2.html) | Why MkDocs for GitHub Pages, and its limits |

    All posts: [DevOps-Mkdocs](https://ahyuo79.blogspot.com/search/label/DevOps-Mkdocs)

!!! success "Next"
    [Environment Verification](environment-verification.md), then start tests with the [GitHub Issue-driven Workflow](tools/github-issue-driven-workflow.md).
