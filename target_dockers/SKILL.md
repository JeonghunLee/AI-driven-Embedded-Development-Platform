---
name: make-docker
description: "How to build a project in Docker: the Dockerfile in target_dockers, its image on Docker Hub, and how its builds use it. Use it for a new Dockerfile, and before you change one."
---

# Build a Project in Docker

1. Look for the `Dockerfile.<name>` that fits, and add the project, the name of its folder in `target_projects/`, to the line `projects`:

   ```dockerfile
   # image: jeonghunlee/arm-build:1.0
   # projects: hello, my-board
   ```

2. That is all: every `CI_ID` in this project now builds in the container, if the server has Docker; else with its [cross compilers](../target_tools/SKILL.md). No setting turns it on. The server downloads the image, or makes it when Docker Hub does not have it.
3. Run it with `build_project("<CI_ID>")`: `build.json` of the build has the name of the image.

**To exchange the environment, move the name into another file.** A project is in one file only. This line is not part of the image, so nothing is made again.

## Which Image

**Few images, each for several projects. Never one image for each project or tool.** Keep the two kinds apart, and never mix them in one image:

| Kind | For | File |
|---|---|---|
| **Target** | Firmware and programs that run on a board | `Dockerfile.esp32`, `Dockerfile.arm` |
| **Server** | Work without a board: C and C++ for the server, FPGA logic, PCB | `Dockerfile.host` |

Stop at the first that fits:

1. **An image as it is:** add the project to its line.
2. **Something is missing in it:** add it there, as a `RUN` of its own at the end, with a higher version.
3. **A new `Dockerfile.<name>`:** only for another family of chips, or an SDK that does not fit into the others. Never a folder for it.

## Speed

- **One build at a time** runs in a container, because each uses all processors. The server lets the next one wait; do not start containers beside it with `docker run`.
- One `RUN` for each group of tools, first what changes least. Always `--no-install-recommends`, and `rm -rf /var/lib/apt/lists/*` in the same `RUN`.

## Rules

- After a change of the image, raise the version in its first line. Never push another image under an old version.
- **Register it on Docker Hub** when a build has passed and the user has asked for it: `docker push <image>`.
- The image is public: no source, password, key, or SDK whose license does not allow it.
- **Docker first:** name a project in a `Dockerfile`, instead of installing its compiler on the server. A server without Docker still uses `target_tools/<PROJECT>.toml`.
- Only builds. Flash, JTAG, UART, and instruments stay with the server.
- Never ask for the password or token of Docker Hub: the user types `docker login` on the server.
