# SSH Keys

<br/>

!!! abstract "SSH Keys"
    Log in to the server and to GitHub with a key instead of a password: from your PC to the server, and from the server to GitHub.
    Before: [Setup Linux Server](setup-linux-server.md) · Next: [Setup GitHub](setup-github.md)

There are two connections with an SSH key. **GitHub issues and published results need none**: they use a [token](setup-github.md#token).

```mermaid
flowchart LR
    PC["Your PC"] -->|"1. log in <br/> SSH key of the PC"| SRV["DEVELOPMENT <br/> SERVER"]
    SRV -->|"2. commit, push <br/> own key, or shared <br/> GitHub SSH key of the PC"| GH["GitHub"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class PC entry
    class SRV focus
    class GH result
```

!!! info "How to read the picture"
    | In the picture | Meaning |
    |---|---|
    | **1. Log in** | From your PC to the server, with the SSH key of your PC |
    | **2. Commit, push** | From the server to GitHub. The server has a key of its own, or uses that of your PC while you are connected |

## PC to Server

<br/>

The AI agent and VS Code then log in without a password. Run the task `Setup-1: Copy SSH Key` on your PC, or:

=== "Linux"

    ```bash
    bash scripts/copy_ssh_key.sh dev-server
    ```

=== "Windows"

    ```powershell
    powershell -ExecutionPolicy Bypass -File scripts/copy_ssh_key.ps1 dev-server
    ```

## Server to GitHub

<br/>

Your SSH connection to the server is not a connection to GitHub. `git push` in a window on the server goes **directly from the server to GitHub**, which needs a login of its own. These go to GitHub, each in its own way:

| What | From | Login | Setup |
|---|---|---|---|
| Source of this platform | Your PC | SSH key of your PC | - |
| Test results, and answers to issues | The server, [by itself](tests/index.md#how-the-server-pushes-a-result) | Token, through HTTPS | [Setup GitHub](setup-github.md) |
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
    An SSH key can push, but not open pull requests or read issues. Issues need the [GitHub MCP](tools/github-mcp.md), and pull requests the GitHub CLI [`gh`](setup-github.md#what-gh-is-for), with a login of its own. See [Who Does What](setup-github.md#who-does-what).

!!! success "Next"
    [Setup GitHub](setup-github.md) if you want issues and results on this site, otherwise [check the workspace](check-workspace.md).
