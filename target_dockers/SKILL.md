---
name: make-docker
description: "How to build a project in Docker: the Dockerfile in target_dockers, its image on Docker Hub, and how its builds use it. Use it for a new Dockerfile, and before you change one."
---

# Build a Project in Docker

1. Write `target_dockers/<PROJECT>/Dockerfile`, with the name of the folder in `target_projects/`. The first line names the image:

   ```dockerfile
   # image: jeonghunlee/<PROJECT>-build:1.0
   FROM ubuntu:24.04
   RUN apt-get update && apt-get install -y --no-install-recommends make gcc-arm-none-eabi
   ```

2. That is all: every `CI_ID` in this project now builds in the container. No setting turns it on. The server downloads the image, or makes it when Docker Hub does not have it.
3. Run it with `build_project("<CI_ID>")`: `build.json` of the build has the name of the image.
4. **Register it on Docker Hub** when the build has passed and the user has asked for it: `docker push <image>`.

Rules:

- After a change of the `Dockerfile`, raise the version in its first line. Never push another image under an old version.
- The image is public: no source, password, key, or SDK whose license does not allow it.
- **Docker first:** give a project without a `Dockerfile` one, instead of installing its compiler on the server. A server without Docker still uses `target_tools/<PROJECT>.toml`.
- Only builds. Flash, JTAG, UART, and instruments stay with the server.
- Never ask for the password or token of Docker Hub: the user types `docker login` on the server.
