# Tools

Programs for pipelines and MCPs that are not packages of the system, one folder for each version, for example
`gcc-arm-14.2/`. Programs directly in this folder are found by pipelines. For a toolchain, add its `bin` folder to `tools`
in `mcp/pipeline_runner/pipeline_runner.toml`. The programs are installed on the server and not in Git.

These come from Ubuntu with `sudo apt install <package>`. All packages of the server are in `requirements-apt.txt` of the repository:

| Package | Used by |
| :--- | :--- |
| `make`, `binutils-arm-none-eabi` | Example firmware |
| `qemu-system-arm` | Virtual board |
| `gdb-multiarch` | Debug MCP, GDB steps |
| `openocd` | Flash and debug a real board |
| `linux-tools-generic` | Profiling MCP (`perf`) |

`lnxdev-cli install` fills this folder, without `sudo`: `lnxdev-cli install esp-idf` with ESP-IDF, and
`lnxdev-cli install copper libraries` with the PCB tools. `lnxdev-cli config --check` shows what is missing.
