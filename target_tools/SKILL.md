---
name: make-toolchain
description: "How to add a cross compiler or SDK to target_tools: the file <PROJECT>.toml with the folders of the compilers that a project uses."
---

# Add a Toolchain

**First choice: Docker.** Name the project in a `target_dockers/Dockerfile.target.<name>.<version>`, skill `make-docker`. Here is only what the server itself needs: flash, debug, QEMU, and compilers for projects without a `Dockerfile`, or for a server without Docker.

1. Write `target_tools/<PROJECT>.toml`, with the name of the folder in `target_projects/`:

   ```toml
   # Cross compilers of the project target_projects/<PROJECT>: a name, and the folder with its programs.
   gcc-arm = "/opt/gcc-arm-14.2/bin"   # outside the workspace: the whole path
   gcc-riscv = "gcc-riscv-13/bin"      # in target_tools: without a / in front
   ```

2. Check it: `lnxdev-cli config --check` shows `Found`, `Not installed` for a missing folder in `target_tools/`, or `Wrong`.

Rules:

- Leave an SDK in `/opt` where it is. ESP-IDF: `lnxdev-cli install esp-idf`; with Docker, the compilers are in its image, and `lnxdev-cli install esp-idf-full` also installs them here.
- Never guess a path or a version: ask the user. Never use `export PATH` in `~/.bashrc`.
- Compilers are never in Git. Other programs belong into `mcp/tools`.
