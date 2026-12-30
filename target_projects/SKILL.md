---
name: make-project
description: "How to add the source of a target board to target_projects: one folder for each project, each a Git repository of its own. Use it for a new project, and before you change one."
---

# Add a Project

1. Get the source: `lnxdev-cli project clone <address> [PROJECT]`, or `lnxdev-cli project init <PROJECT>` for files that are already there. `lnxdev-cli project state` shows which ones are in Git.
2. Give it a compiler: first choice Docker, skill `make-docker`; without it, name the compiler in `target_tools/<PROJECT>.toml`, skill `make-toolchain`.
3. Build and test it with a pipeline: skill `make-pipeline`.

Rules:

- Look at `hello` (Makefile) or `esp32-test-firmware` (ESP-IDF) for the form. What a build makes belongs into `.gitignore`.
- Before a change, `lock_device("<PROJECT>", purpose="<why>")`. Build with `build_project`; in a terminal, without your own lock, with `lnxdev-cli use <PROJECT> make`, never with `make` alone.
- Never edit `patch/` by hand.
