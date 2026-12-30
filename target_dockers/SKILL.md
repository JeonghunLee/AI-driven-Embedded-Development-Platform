---
name: make-docker
description: "How to build a project in Docker: the Dockerfile in target_dockers, its image on Docker Hub, and how its builds use it. Use it for a new Dockerfile, and before you change one."
---

# Build a Project in Docker

1. Look for the `Dockerfile.target.<name>.<version>` that fits, and add the project, the name of its folder in `target_projects/`, to the line `projects`:

   ```dockerfile
   # image: jeonghunlee/arm-build:1.0
   # projects: hello, my-board
   ```

2. That is all: every `CI_ID` in this project without `tools` of its own now builds in the container, if the server has Docker; else, or when Docker does not run, with its [cross compilers](../target_tools/SKILL.md). No setting turns it on. The server downloads the image, or makes it when Docker Hub does not have the one of exactly this Dockerfile.
3. Look with `get_docker_status` whether Docker runs and the settings fit. `use_docker_image` moves a project into another file, also back.
4. Run it with `build_project("<CI_ID>")`: `build.json` of the build has the name of the image.

**To exchange the environment, move the name into another file.** A project is in one file only. This line is not part of the image, so nothing is made again.

## Which Image

**Few images, each for several projects. Never one image for each project or tool.** Keep the two kinds apart, and never mix them in one image:

| Kind | For | File |
|---|---|---|
| **Target** | Firmware and programs that run on a board | `Dockerfile.target.esp32.6.1.1`, `Dockerfile.target.arm.1.0` |
| **Server** | Work without a board: C and C++ for the server, FPGA logic, PCB. `lnxdev-cli install host-tools` lets KiCad, ngspice, and Gerbv run in it | `Dockerfile.host.tools.1.0` |

**The file is always `Dockerfile.target.<name>.<version>` or `Dockerfile.host.<name>.<version>`**, with the version of its image. Never a project in the name.

Stop at the first that fits:

1. **An image as it is:** add the project to its line.
2. **Something is missing in it:** copy the file with a higher version, add a `RUN` of its own at the end, and move the projects into the new file. Give its `# image:` the new version too, and add the line that `python scripts/check_docs.py` prints to `versions.txt`. The old one stays, without projects.
3. **A new `Dockerfile.target.<name>.1.0`:** only for another family of chips, or an SDK that does not fit into the others. Never a folder for it.

## Speed

- **One build for every 4 processors** runs in a container at the same time. The server lets the next one wait; do not start containers beside it with `docker run`.
- One `RUN` for each group of tools, first what changes least. Always `--no-install-recommends`, and `rm -rf /var/lib/apt/lists/*` in the same `RUN`.

## Rules

- **A version never changes.** Its checksum is in `versions.txt`, and `scripts/check_docs.py` stops the CI after a change. Never push another image under an old version.
- **Register it on Docker Hub** when a build has passed and the user has asked for it: `docker push <image>`.
- The image is public: no source, password, key, or SDK whose license does not allow it.
- **Docker first:** name a project in a `Dockerfile`, instead of installing its compiler on the server. A server without Docker still uses `target_tools/<PROJECT>.toml`.
- Only builds. Flash, JTAG, UART, and instruments stay with the server.
- Never ask for the password or token of Docker Hub: the user types `docker login` on the server.
