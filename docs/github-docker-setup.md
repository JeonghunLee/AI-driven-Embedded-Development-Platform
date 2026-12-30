# GitHub and Docker Setup

<br/>

!!! abstract "GitHub and Docker Setup"
    **Optional.** The server works with GitHub and Docker Hub by itself. It needs a **Host Token** for this platform, a **Target Token** for each target project that it pushes, and a **Docker Token** for own images. You create each one once.
    Before: [AI Agent Setup](ai-agent-setup.md) · Next: [Environment Verification](environment-verification.md)

!!! warning "Git service: only GitHub, not GitLab"
    | | GitHub | GitLab and others |
    |---|---|---|
    | **Tests from issues, results on a site, links to a pull request** | **Yes** | **No** |
    | Build, flash, test, and patches of a project | **Yes** | They use only Git, with an SSH key. Not tried yet |

## How It Works

<br/>

```mermaid
flowchart LR
    subgraph SRV["LINUX SERVER"]
        T1["HOST TOKEN <br/> this platform"]
        T3["TARGET TOKEN OR KEY <br/> one for each project"]
        T2["DOCKER TOKEN"]
    end
    CLI["Your PC <br/> your own login"] --> GH
    T1 -->|"issues, results"| GH[("GitHub: <br/> this platform")]
    T3 -->|"push of <br/> patches"| GT[("GitHub: <br/> target project")]
    T2 -->|"images"| HUB[("Docker Hub")]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class CLI entry
    class T1,T2,T3 focus
    class GH,GT,HUB result
    style SRV fill:#7048e811,stroke:#7048e8,stroke-dasharray:5 5
```

!!! danger "Tokens: copy each token at once"
    **Copy a token at once**: it is shown only one time. Whoever has it works **in your name**. Never write it into a chat, a repository, or a `Dockerfile`, and never give it to an AI agent.

??? question "Host Token: why it is needed"
    The server changes issues while nobody is logged in, and GitHub allows this only to somebody it knows.

    | Other login | Why it is not enough |
    |---|---|
    | Password | GitHub does not accept it for programs |
    | Login with the browser, or `gh` | Somebody must click, and it reaches **all** your repositories. The token reaches only one |
    | SSH key | Only for Git: it cannot read issues or write comments |
    | Token of a self-hosted runner | GitHub gives one only to a runner. This server is none: in a public repository, a stranger could run code on it |

| You want | You need |
|---|---|
| **Start tests from a GitHub issue**, and publish results | [Host Token](#register-the-host-token), then [GitHub Issues](#github-issues) |
| **Let the server push** a target project, such as its patches | [Target Token or Target Key](#register-the-target-token-or-key) |
| **Build in Docker** on this server | No token: only [install Docker](#docker-images) |
| Register your own image | [Docker Token](#docker-token), then [Docker Images](#docker-images) |
| **Commit and push**, and see whether the CI has passed | [`git`](#commit-and-push) on your PC, with a token or an SSH key. For the CI: [`gh`](#gh) for the AI agent, the website for you |

## GitHub

<br/>

**This platform and a target project need different things:**

| | **This platform**, this repository | **Target project**, in `target_projects/` |
|---|---|---|
| **Tested by** | GitHub Actions | This server, with its pipelines |
| **Push** | `git`, from your PC | `git`, by the server |
| **Login of the push** | Your token or SSH key | Its own [Target Token or Target Key](#register-the-target-token-or-key) |
| **`gh`** | **Needed by the AI agent**, to look at GitHub Actions | **Not needed** |
| **Token on the server** | [Host Token](#register-the-host-token), for issues and results | Target Token |

What each of them is:

| | **`git`** | **GitHub Token** | **`gh`** |
|---|---|---|---|
| **What is it?** | A program for files and commits | The password of `git` and of the server for GitHub | A program that asks GitHub for everything else |
| **Where?** | Your PC (Host), and the server | The server. Also your PC, if you have no other login | Only your PC (Host) |
| **What for?** | `git commit`, `git push` | Push, issues, and results | **GitHub Actions**: has the CI passed? Issues |
| **Who needs it?** | Everybody | Everybody with an `https://` address | **The AI agent**. You can use the website |

```mermaid
flowchart LR
    subgraph SRV["LINUX SERVER: HTTPS + TOKEN"]
        PUSH["git push <br/> test results"]
        ISS["lnxdev-mcp-issues <br/> every 10 minutes"]
    end
    subgraph PC["YOUR PC (HOST): your own login"]
        GIT["git push <br/> you or the AI agent"]
        GHC["gh: the AI agent <br/> website: you"]
    end
    PUSH -->|"Git"| DB[("DB Branch")]
    ISS -->|"read, label, <br/> comment"| GI["GitHub issues"]
    GIT -->|"token <br/> or SSH key"| SRC["Your source"]
    GHC -->|"has the CI <br/> passed?"| CI["GitHub Actions"]
    GHC -->|"read, write"| GI

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class PUSH,ISS focus
    class GIT,GHC entry
    class DB,GI,CI,SRC result
    style SRV fill:#f08c0011,stroke:#f08c00,stroke-dasharray:5 5
    style PC fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **Linux server** | Works by itself, also at night. Its login is the token |
    | **Your PC (Host)** | You or the AI agent work here. The login is yours: a token or an SSH key |

### Commit and Push

On **your PC (Host)**, by you or the AI agent. This needs only `git`:

```bash
git add src/uart.c
git commit -m "fix: wait for the end of the UART transfer"      # stays on this PC, needs no login
git push -u origin fix/uart-timeout                             # goes to GitHub
```

The first `git push` to an `https://` address asks for the login once:

| It asks for | Enter |
|---|---|
| `Username` | Your GitHub name |
| **`Password`** | **A token**, not your password: only this repository, with **Contents: Read and write**. [Create it](https://github.com/settings/personal-access-tokens/new) as a [Target Token](#register-the-target-token-or-key), up to step 3 |

Git for Windows opens a window instead: choose **Token**, or sign in with the browser. It then remembers the login. With an address `git@github.com:`, Git uses the SSH key of your PC and asks for nothing.

| Who pushes | What | Login |
|---|---|---|
| **You or the AI agent**, on your PC | The source | A token, or the SSH key of your PC |
| **The server**, by itself | The results, onto its [DB Branch](tests/index.md#server-and-db-branch) | The [Host Token](#register-the-host-token) |
| The server, only with `push = true` in [`[patches]`](code-modification/patch-management.md#options) | The source of a target project: branches with patches | Its [Target Token or Target Key](#register-the-target-token-or-key) |

### gh

Only on **your PC (Host)**:

| Who | `gh` |
|---|---|
| **AI agent, for this platform** | **Needed.** It merges a branch only after the CI has passed, and `git` cannot ask GitHub Actions |
| AI agent, for a target project | Not needed: this server tests it |
| **You** | An option. The website shows the same, under **Actions** and **Issues** |

| Question | Command |
|---|---|
| **Has the CI passed?** | `gh run list --workflow CI --branch <branch>` |
| Why has it failed? | `gh run view <number> --log-failed` |
| Which issues are open? | `gh issue list` |

Install it from [cli.github.com](https://cli.github.com/), and log in once with `gh auth login`.

!!! warning "`gh` login: never on the server"
    Such a login reaches **all** your repositories, and every program of your account can use it. The server needs only its [tokens](#github-token).

### GitHub Token

The server needs a token, because it signs in to GitHub without you. **Each token reaches only one repository:**

| Token | File in `~/.config/lnxdev-mcp/` | For |
|---|---|---|
| **[Host Token](#register-the-host-token)** | `github-token-host` | This server: GitHub issues, and the results |
| **[Target Token](#register-the-target-token-or-key)** | `github-token-target-<repository>`, one for each project | The push of a project in `target_projects/`, such as the branches with [patches](code-modification/patch-management.md#options) |

Nobody types a token for a commit or a push. The files stay on the server, and only you can read them.

**On GitHub, both are in one list**, under [Fine-grained tokens](https://github.com/settings/personal-access-tokens):

![Fine-grained personal access tokens on GitHub: esp32-test-firmware and MCP-based-Linux-Development-Server, each with the date on which it expires](imgs/github_token_02.png)

| In the picture | Is the | Saved on the server as |
|---|---|---|
| **`esp32-test-firmware`** | **Target Token** of this project | `github-token-target-esp32-test-firmware` |
| **`MCP-based-Linux-Development-Server`**, the former name of this platform | **Host Token** | `github-token-host` |
| `Expires on ...` | After this day it does not work: [renew it](#renew-or-delete-a-token) before | |

The name in the list is only for you. Give a token the name of its repository, so that you find it again.

### Register the Host Token

??? tip "VS Code Task: Remote Setup Option A: GitHub Host HTTPS-Token"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Remote Setup Option A: GitHub Host HTTPS-Token`** |
    | **What it does** | Tries the token of this platform at GitHub, and saves it only if it works |
    | **It asks for** | The token. It is not shown while you paste it |
    | **Then you see** | Which permissions it needs, and whether the token works |
    | In a terminal | `bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_token.sh host` |

**Host = this platform.** Once for each server, for GitHub issues and the results:

1. **Open** your picture → Settings → Developer settings → Personal access tokens → Fine-grained tokens → [Generate new token](https://github.com/settings/personal-access-tokens/new).
2. **Fill in**, and press **Generate token**:

    | Field | Value |
    |---|---|
    | Expiration | A date |
    | **Repository access**, red marks 1 and 2 | **Only select repositories**: only the repository of this platform |
    | **Contents**, red mark 3 | **Read and write**, for the results. Without a [result site](#result-site), leave it out |
    | **Issues**, red mark 4 | **Read and write** |

    ![Repository access with only this repository, and the permissions Contents and Issues with Read and write](imgs/github_token_00.png)

3. **Copy** the token, `github_pat_...`. GitHub shows it only once.
4. **Save it** on the server, with the VS Code Task **`Remote Setup Option A: GitHub Host HTTPS-Token`**, or in a terminal:

    ```bash
    bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_token.sh host
    ```

    Paste the token and press Enter; it is not shown. The script reads the issues with it, and saves it only if this works: `Done: the token is in ...`. Whether it may also **write**, the first issue or result shows.

### Register the Target Token or Key

??? tip "VS Code Task: Remote Setup Option B: GitHub Target HTTPS-Token"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Remote Setup Option B: GitHub Target HTTPS-Token`** |
    | **What it does** | Tries the token of one target project, and saves it only if it works |
    | **It asks for** | The folder of the project (`hello`), then the token |
    | **Then you see** | Whether the server, and your own `git push` there, can push |
    | In a terminal | `bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_token.sh target <folder>` |

??? tip "VS Code Task: Remote Setup Option B: GitHub Target SSH Key"
    | | |
    |---|---|
    | **Start** | VS Code Remote: **Terminal → Run Task → `Remote Setup Option B: GitHub Target SSH Key`** |
    | **What it does** | Makes a key for the Git of one target project. Use it instead of the token, not with it |
    | **It asks for** | The folder of the project (`hello`), your Git name and email if they are missing, and Enter after you have added the key |
    | **Then you see** | The public key for GitHub, then whether the server can push |
    | In a terminal | `bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_ssh.sh <folder>` |

**Target = one project in `target_projects/`.** The server pushes the source of a board, such as the branches with [patches](code-modification/patch-management.md#options). Register **one of the two**, once for each project:

| | **Target Token** (recommended) | **Target Key** (SSH) |
|---|---|---|
| **`git remote -v` shows** | `https://github.com/...` | `git@github.com:...` |
| **Reaches** | Only this repository | Only this repository |
| **Ends** | At its date, then renew it | Never, until you delete it |
| **Is in** | `~/.config/lnxdev-mcp/github-token-target-<repository>` | `~/.ssh/github_<owner>_<repository>` |

A project that is only on this server, such as `hello`, needs none.

=== "Target Token"

    The example is `esp32-test-firmware`:

    1. **Open** [Generate new token](https://github.com/settings/personal-access-tokens/new), as above.
    2. **Fill in**, and press **Generate token**:

        | Field | Value |
        |---|---|
        | Expiration | A date |
        | **Repository access** | **Only select repositories**: only `esp32-test-firmware` |
        | **Contents** | **Read and write** |
        | Issues | Not needed |

    3. **Copy** the token.
    4. **Save it** on the server, with the VS Code Task **`Remote Setup Option B: GitHub Target HTTPS-Token`**, or in a terminal:

        ```bash
        bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_token.sh target ~/workspace/target_projects/esp32-test-firmware
        ```

        Paste the token and press Enter; it is not shown. The script does the rest:

        | Step | Result |
        |---|---|
        | Tries the token with `git push --dry-run`, which sends nothing | With a wrong token, the script stops: nothing is saved or changed |
        | Saves it | `github-token-target-esp32-test-firmware`. The end of the name is the name of the **repository** |
        | Sets the `credential.helper` for GitHub in this project | **Your own `git push`** in this folder works without a question. The server does not need this setting |

    5. **Turn on the push** in `~/workspace/mcp/configs/server.toml`: `commit = true` and `push = true` in [`[patches]`](code-modification/patch-management.md#options).

    | It says | What to do |
    |---|---|
    | `403` | The repository or **Contents: Read and write** is missing: **Edit** the token on GitHub. It stays the same, so start the script again with it |
    | `could not read Username`, or `Authentication failed` | The text is not the whole token. Copy it again |

    ??? question "`credential.helper`: how `git` finds the token"
        `git` does not know our file. When GitHub asks for a login, it runs the command in this setting, and takes the name and the password from its output:

        ```bash
        git config --get-all credential.https://github.com.helper      # in the folder of the project
        ```

        | Part | Meaning |
        |---|---|
        | The first, empty value | No login of another place comes first |
        | `username=x-access-token` | The name for every token |
        | `password=$(cat ...)` | The file is read at each push. So a renewed token needs no new setting |

    Without this file, the server tries the Host Token when it pushes a patch. GitHub then answers `403`, because that token is only for this platform.

=== "Target Key"

    1. **Start it** on the server: the VS Code Task `Remote Setup Option B: GitHub Target SSH Key`, or

        ```bash
        bash ~/.local/share/lnxdev-mcp/setup/scripts/setup_github_ssh.sh ~/workspace/target_projects/esp32-test-firmware
        ```

        It makes a key only for this project, if there is none yet, and changes the address of the project to `git@github.com:`. If the Git name or email is missing, it asks for them. Your other keys stay as they are.

    2. **Copy** the public key that it shows, `ssh-ed25519 ...`.
    3. **Add it** on the GitHub page that it names, with **Allow write access**.
    4. **Press Enter**. `Done: this server can push to ...` means that it works.
    5. **Turn on the push** in `~/workspace/mcp/configs/server.toml`: `commit = true` and `push = true` in [`[patches]`](code-modification/patch-management.md#options).

### GitHub Issues

!!! danger "Important"
    **The label `test:start` starts a program on your server.** An issue of the owner gets it by itself; for all others a maintainer adds it. With `hil = true`, issues also use your **real boards**.

1. Create these sixteen fixed labels in **your repository → Issues → Labels**: `test:start`, `test:running`, `test:passed`, `test:failed`, `test:error`, `ct-request`, `pl-request`, `ci-cd-request`, `hw-request`, `pt-request`, `patch:proposed`, `patch:approved`, `patch:rejected`, `patch:verified`, `patch:merge`, and `patch:merged`. See [Labels](tools/github-issue-driven-workflow.md#labels).
2. Install the GitHub MCP, which reads and answers the issues:

    ```bash
    ~/.local/bin/lnxdev-github-mcp install
    ```

3. Name the repository in `~/workspace/mcp/configs/server.toml`, and what issues may start. Everything else is refused:

    ```toml
    [issues]
    repository = "owner/name"
    pipelines = ["PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "CI-HELLO-001", "CD-HELLO-001"]     # tests with mock need no entry here
    repeat = 10               # without a label such as repeat:50
    ```

4. Try it once with `lnxdev-cli issues`. Then start it every 10 minutes: run `crontab -e`, and add this line:

    ```text
    */10 * * * * $HOME/.local/bin/lnxdev-mcp-issues >> $HOME/workspace/mcp/main_mcp/issues.log 2>&1
    ```

### Result Site

!!! danger "Result pages: they can be public"
    See [what is published](tests/index.md#setup) before you turn it on.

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

## Docker

<br/>

Builds run in Docker without a token. Only to register an image of your own, you need one.

### Docker Images

Install Docker on the server. If a package is missing, it asks for your password. Docker then runs only for your account, without the rights of root:

```bash
lnxdev-cli install docker
docker run --rm hello-world        # check: Hello from Docker!
```

For KiCad, ngspice, and Gerbv in Docker as well: `lnxdev-cli install host-tools`, see [Host Tools in Docker](toolchains.md#host-tools-in-docker).

!!! danger "Docker images: everybody can download them"
    **Everybody can download it.** No source, password, or key in an image. For a change, [make a file with a higher version](toolchains.md#build-in-docker), and never replace an old one.

A project that is named in a [`Dockerfile`](toolchains.md#build-in-docker) is now built in Docker. To register an image of your own:

1. Write into the first two lines of `target_dockers/Dockerfile.target.<name>.1.0` the image, `# image: <account>/<name>-build:1.0`, and the projects that it builds, `# projects: my-board`.
2. Let the AI agent run a [`CI_ID`](pipeline/ci-cd-ct.md#continuous-integration-ci) of the project. This makes the image, and tests it.
3. Send it:

    ```bash
    docker push <account>/<name>-build:1.0
    ```

The images that are there already: [Ready Images](toolchains.md#ready-images).

### Docker Token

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

| | **Host Token** | **Target Token** | **Docker Token** |
|---|---|---|---|
| **Saved in**, not encrypted | `~/.config/lnxdev-mcp/github-token-host` | `~/.config/lnxdev-mcp/github-token-target-<repository>` | `~/.docker/config.json` |
| **Renew** | **Regenerate token**, then [save it](#register-the-host-token) again | **Regenerate token**, then [save it](#register-the-target-token-or-key) again | Create a new one, then `docker login` again |
| **Delete** | **Delete** on the website, then the file and the line in `crontab -e` | **Delete** on the website, then the file | **Delete** on the website, then `docker logout` |
| **Without it** | Issues and new results stop | Only the push of this project stops | Registering images stops |

A **Target Key** has no date. Delete it in the repository, under **Settings → Deploy keys**.

## If Something Fails

<br/>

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

!!! success "Next"
    [Environment Verification](environment-verification.md), then start tests with the [GitHub Issue-driven Workflow](tools/github-issue-driven-workflow.md).
