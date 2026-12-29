# Docker Setup

<br/>

!!! abstract "Docker Setup"
    **Optional, but the first choice for builds.** Install Docker on the server once, log in to Docker Hub, and register the images of your projects.
    Before: [Linux Server Setup](linux-server-setup.md) · Next: [Tool Installation](tool-installation.md)
    The `Dockerfile` of a project: [Build in Docker](toolchains.md#build-in-docker).

!!! info "Terms"
    | Word | Meaning |
    |---|---|
    | **Dockerfile** | A text file: it says which programs a build needs. It is in `target_dockers/<PROJECT>/` |
    | **Image** | The result of a `Dockerfile`: all these programs in one package, with a name and a version |
    | **Container** | A running image. A build starts one, and removes it at the end |
    | **Docker Hub** | The website that keeps images, as GitHub keeps source |

```mermaid
flowchart LR
    FILE["Dockerfile <br/> of a project"] -->|make| IMAGE["IMAGE <br/> on the server"]
    IMAGE -->|docker push| HUB[("Docker Hub")]
    HUB -->|download| OTHER["Other servers"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class FILE entry
    class IMAGE focus
    class HUB,OTHER result
```

!!! question "Do I need Docker Hub?"
    | You want | Steps |
    |---|---|
    | **Build in Docker on this server** | Only [Install](#install). The server downloads public images without a login, and makes those that Docker Hub does not have |
    | Give an image to other servers | Also [Log In to Docker Hub](#log-in-to-docker-hub) and [Register an Image](#register-an-image) |

## Install

<br/>

Type it in a terminal on the server. It asks for your password for the packages of Ubuntu:

```bash
lnxdev-cli install docker
```

Then check it. The second line must show `rootless`:

```bash
docker run --rm hello-world
docker info --format '{{.SecurityOptions}}'
```

!!! info "Docker without the rights of root"
    It runs only for your account ("rootless"). So nobody gets all rights on the server through it, and the files of a build belong to you.

!!! warning "Space on the disk"
    An image can be large: the one with ESP-IDF needs about 13 GB. `docker system df` shows how much all of them need.

## Log In to Docker Hub

<br/>

You need an account on [Docker Hub](https://hub.docker.com/), and a token instead of your password. Do it once on each server that registers images:

1. Open Docker Hub in the browser: **Account settings → Personal access tokens → Generate new token**. Fill in the page **Create access token**:

    | Field | Select | Why |
    |---|---|---|
    | Access token description | The name of the server or project | You find it again when you want to delete it |
    | Expiration date | Such as 30 days, or longer | After it, make a new token and log in again |
    | **Repository permissions** | **Read & Write** | The default, `Repo Public Read-only`, cannot register an image |
    | Allow Cloud Sandboxes access | Leave it off | It is for containers in the cloud of Docker. Builds run on your own server |

    Then select **Generate**, and copy the token. It is shown only once.

2. Log in on the server, with your own account name:

    ```bash
    docker login -u <account>
    ```

3. Paste the token at `Password:`. Nothing is shown while you paste. The answer must be `Login Succeeded`.

!!! danger "The token is a secret"
    - Never give it to an AI agent, and never write it into a chat, a `Dockerfile`, or Git. Type it only at `Password:`.
    - Docker saves it on the server in `~/.docker/config.json`, not encrypted. `docker logout` deletes it there.
    - If someone else may have seen it, delete it on Docker Hub first.

## Register an Image

<br/>

1. Write your account and a version into the first line of the `Dockerfile`:

    ```dockerfile
    # image: <account>/<PROJECT>-build:1.0
    ```

2. Let the AI agent run a [`CI_ID`](pipeline/ci.md) of the project once. This makes the image, and shows that the build works with it:

    ```text
    Run CI-HELLO-001.
    ```

3. Send it. A new repository on Docker Hub is made by itself, and is normally public:

    ```bash
    docker push <account>/<PROJECT>-build:1.0
    ```

!!! warning "Everybody can download a public image"
    Never put source, passwords, keys, or an SDK whose license does not allow it into an image.

!!! tip "After a change"
    Raise the version in the first line, such as `1.1`, and register it again. Never replace an old version: an old build could not be repeated.

## If Something Fails

<br/>

These are the usual reasons:

| Message | Reason | What to do |
|---|---|---|
| `docker: command not found` | Docker is not installed | [Install](#install) |
| `Cannot connect to the Docker daemon` | Docker does not run | `systemctl --user restart docker` |
| `unauthorized: incorrect username or password` | Wrong or deleted token | [Log in](#log-in-to-docker-hub) again with a new one |
| `requested access to the resource is denied` | Not logged in, the name begins with another account, or the token can only read | Compare the first line of the `Dockerfile` with your account |
| `no space left on device` | Too many old images | `docker image ls` shows them, `docker image rm <image>` deletes one |

!!! success "Next"
    Give your project a `Dockerfile`: [Build in Docker](toolchains.md#build-in-docker). Then [Tool Installation](tool-installation.md).
