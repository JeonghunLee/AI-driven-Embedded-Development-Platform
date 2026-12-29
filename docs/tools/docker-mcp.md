# Docker MCP

<br/>

!!! abstract "Docker MCP"
    The [Sub MCP](sub-mcp.md) for the **images that build your projects**: it watches Docker, checks the settings against its state, and reports both to the [Main MCP](main-mcp.md).
    Before: [Toolchains](../toolchains.md) · Install Docker: [Docker Images](../github-docker-setup.md#docker-images)

```mermaid
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart LR
    subgraph SET["Settings"]
        S1["1. DOCKER, the default <br/> target_dockers"]
        S2["2. INSTALLED TOOLS, an option <br/> target_tools"]
    end
    ENGINE["Docker <br/> images, builds, <br/> processors, disk"]
    DM["DOCKER MCP"]
    MAIN["MAIN MCP <br/> status, channels, <br/> and phases <br/> for everybody"]
    AG["AI Agent"]
    CMD["lnxdev-cli docker"]
    HUB[("DOCKER HUB <br/> images, versions")]
    HUB ==>|"docker pull, by itself <br/> no token"| ENGINE
    ENGINE ==>|"docker push, to register <br/> DOCKER TOKEN"| HUB
    S1 & S2 -->|"do they fit?"| DM
    ENGINE -->|"every 5 seconds"| DM
    DM ==>|"report, and options <br/> when Docker stops"| MAIN
    MAIN --> AG & CMD

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef set fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    class AG,CMD entry
    class DM,MAIN,HUB focus
    class ENGINE native
    class S1,S2 set
    style SET fill:#2f9e4411,stroke:#2f9e44,stroke-dasharray:5 5
```

!!! info "How to read the picture"
    | Part | Meaning |
    |---|---|
    | **1. Docker** | The default: as long as Docker runs, a project is built in the image that names it |
    | **2. Installed tools** | An option, only when Docker does not run, or when you choose it |
    | **Docker Hub** | Keeps the images, so nobody makes one twice. The server gets one by itself; to **register** your own, you need the [Docker Token](../github-docker-setup.md#docker-token) |
    | **Report** | The Main MCP always knows whether Docker runs and which `RUN_ID` builds in it, so an agent sees the real cause of a failed build |

## What It Does

<br/>

| | Task | How |
|---|---|---|
| **1** | **Dockerfiles, builds, versions** | `lnxdev-cli docker build`, `new`; a [version never changes](../toolchains.md#build-in-docker) |
| **2** | **State and settings**, look and change | `get_docker_status`, `use_docker_image` |
| **3** | **How many containers run** | All, those for builds, the one for the [host tools](../toolchains.md#host-tools-in-docker), and others by name; and how many are stopped |
| | **Use and speed** | Disk, processors and memory of a build, and how long the last ones took |
| **4** | **Exchange an image** | `use_docker_image("hello", "target.arm.1.0")`, also back to an older version |
| **5** | **Report to the Main MCP** | It looks every 5 seconds and reports every second, as `Docker MCP` in `get_mcp_status` |

A build gets its image by itself. You need none of this for the daily work.

## Commands

<br/>

An AI agent uses the two tools. For you, there is `lnxdev-cli docker`:

<!-- --8<-- [start:docker-commands] -->
| Command | What it does |
|---|---|
| **`lnxdev-cli docker`** | Everything at once: state, images, builds, use, settings, and what to correct |
| `lnxdev-cli docker build [FILE]` | Gets or makes an image, before the first build needs it |
| **`lnxdev-cli docker use <PROJECT> <FILE>`** | Builds the project in another image. `none`: with the installed tools |
| `lnxdev-cli docker new <FILE> <VERSION>` | The next version of a Dockerfile, as a copy to change |
| `lnxdev-cli docker clean` | Deletes the images here that no project needs. They stay on Docker Hub |
<!-- --8<-- [end:docker-commands] -->

`<FILE>` is for example `target.arm.1.0`.

??? example "A new version, and back"
    ```bash
    lnxdev-cli docker new target.arm 1.1          # copies the newest version, without its projects
    nano ~/workspace/target_dockers/Dockerfile.target.arm.1.1
    lnxdev-cli docker build target.arm.1.1
    lnxdev-cli docker use hello target.arm.1.1    # from now on
    lnxdev-cli docker use hello target.arm.1.0    # back: nothing is made again
    ```

!!! warning "Not while somebody builds it"
    `use` is refused while a run uses the project, and names its `RUN_ID`.

## Docker Hub

<br/>

**Docker Hub keeps the images.** A new server gets them in minutes instead of making them again:

| | Command | Who | Token |
|---|---|---|---|
| **Get an image** | `docker pull` | The server, **by itself** before the first build | None: the images are public |
| **Log in**, once | `docker login -u <account>` | You, on the server | The [Docker Token](../github-docker-setup.md#docker-token) as password |
| **Register an image** | `docker push <account>/<name>-build:<version>` | You, after a new version of a Dockerfile | Uses this login |

The steps are in [Docker Images](../github-docker-setup.md#docker-images).

!!! warning "Registering is never automatic"
    A pushed image is **public**. So the Docker MCP and the AI agents push nothing by themselves.

## When Docker Stops

<br/>

**The Main MCP tells everybody at once, with the options.** `lnxdev-cli status` then shows:

```text
  error     Docker MCP
            reason    Docker is installed, but does not run. Built with the installed tools meanwhile: CI-HELLO-001.
            Option 1: systemctl --user restart docker.
            Option 2: lnxdev-cli install esp-idf-full, to build CI-ESP32-001 without Docker.
```

| Case | What happens |
|---|---|
| The tools of the project are installed | It is built with them, and `build.json` has a note |
| They are missing | The build stops before its first step, and names Docker and the missing program |
| Docker stops **during** a build | The step fails with **the cause is Docker, not the source** |

!!! tip "Is it worth installing both?"
    Usually not: the image starts again in seconds. Install `esp-idf-full` (6 GB) only when builds must go on without Docker.

!!! success "Next"
    Which project is built where: [Toolchains](../toolchains.md#build-in-docker). All Sub MCPs: [Sub MCP](sub-mcp.md).
