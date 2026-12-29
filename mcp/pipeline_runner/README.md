# Pipeline Runner

A pipeline connects **at least two steps**, runs them one after another, and reports the result. Repeating it is an option.
One test, also repeated, is not a pipeline: the AI agent uses `run_test` for it.

[`SKILL.md`](SKILL.md) says how to make one, with a template for each file. AI agents follow it, so all pipelines look the same.
Each pipeline has its own folder, so that everyone can manage it separately:

```text
pipeline_runner/
├── ci_cd_ids.toml         # every CI_ID and CD_ID: what is built, and onto which board it goes
├── hw_ids.toml            # every HW_ID: the versions of the designs, and their tests
├── pipeline_runner.toml   # settings for all pipelines: where the tools are, where to report
├── SKILL.md               # how to make a pipeline
├── *.py                   # source that runs them, only in the repository
└── PL-A/
    ├── PL-A.toml          # settings of this pipeline: board, firmware
    ├── PL-A.sh            # its steps, from top to bottom
    └── README.md          # what it is for
```

The AI agent runs it with `run_pipeline` or `delegate_work`, and lists all of them with `get_pipelines`. The command `lnxdev-cli run PL-A` is only for a quick try: it comes after all agents and issues.

## Rules

You decide what a pipeline does and how many there are. Only these rules apply:

1. The folder, the TOML file, and the script have the same name. Otherwise the pipeline does not run.
2. The TOML file has only settings, the script has the steps. A setting of the pipeline replaces the common one; its
   `tools` are searched before the common ones.
3. Do the work with `step`, so that each step gets a result and a log. The first step that fails ends the script.
4. A step that failed makes the run fail, even if the script goes on after it. A script with only one step does not start.
5. `on_failure` can only measure and read.
6. A pipeline for a real board needs the approval of the user before it runs.

| Purpose | Steps |
|---|---|
| CI: only build | `step build make`, and for example `step size --max .text=30000 size -A hello.elf` |
| CI / CD | `step build make` and `step flash` |
| CI / CD / CT | and tests, such as `step boot --expect "login:"` |
| CT: only test | two or more tests |

## Steps

| Step | Does |
|---|---|
| `step build make -j8` | Runs a command. Names with `build.` or `deploy.`, such as `build.kernel`, belong to that stage; others are tests |
| `step flash` | Flashes the `firmware` of the TOML file onto a virtual board, or onto a real board that has `openocd` or `esptool` in `target_boards.toml` |
| `step boot --power cycle --expect "login:"` | Switches the power off and on, and waits for the text on the UART. `--off-seconds` is the time between them |
| `step login --send $'root\n' --expect "# "` | Sends a text to the UART |
| `step memory --uart "cat /proc/meminfo" --min MemAvailable=100000` | Runs a command on the console and checks a number |
| `step link --ssh "ethtool eth0" --expect "Link detected: yes"` | Runs a command on the board through SSH |
| `step print --gdb "break print" --gdb "continue" --expect "print"` | Runs GDB commands |
| `step build --ci CI-HELLO-001` | Builds and verifies as in `ci_cd_ids.toml`, and keeps the build in `result/<BOARD_ID>/builds/` |
| `step flash --cd CD-HELLO-001` | Brings this build, or the newest one, onto the board; `CD-HELLO-001@6a48ae7` the one of a commit |
| `step uart --test "CT-UART-*"` | Runs tests of `mcp/pytest`; `--mode hil` with the real board |
| `step speed --with perf ./app` | Runs a command with a Linux tool: `perf`, `memcheck`, `helgrind`, `massif`, `callgrind`, `gprof`, `uftrace`, `strace`, `ltrace`, `gdb`, `time`, `vmstat`, `pidstat`, `iostat`, `tcpdump`, `usbmon`, `ftrace`, `bpftrace`, or `lttng`. `bpftrace=FILE.bt` runs your own eBPF program |
| `step rail --measure digilent --channels 1 --min volts=3.2 --max volts=3.4` | Measures with an instrument that is in `uses`, and checks the numbers |
| `step chip --spi digilent --channels D0,D1,D2,D3 --send "9f 00 00 00" --expect "ef 40"` | Sends on SPI with a Digilent; `--i2c` with `--address`, `--read`, and `--hertz` does it on I2C. It drives pins, so the instrument needs `allow_outputs = true` |
| `step hot-spots --profile 3` | Measures where the firmware spends its time, on a virtual board or on a real one with `openocd` |

Steps always run one after another. Each one can have `--timeout SECONDS`, and `--pause SECONDS` (`sec_pause_in_run`) or
`--pause-ms MILLISECONDS` (`msec_pause_in_run`) to wait before it starts, for example `step flash --pause 2` or `step echo --pause 5 --send "#" --expect "#"`. The script knows the folders of `server.toml`, such as `$PROJECT_DIR` and
`$MCP_DIR`, and also `$DEVICE`, `$FIRMWARE`, `$RUN_DIR` (the folder of the job), and `$RUN_PREFIX`,
with which each file of this repetition starts.

## Example

```toml
# PL-A/PL-A.toml
device = "BD-A"
report = ["local-llm"]
```

```bash
# PL-A/PL-A.sh
on_failure() {
    step supply --power measure
}

step boot --power cycle --expect "login:" --timeout 60
step login --send $'root\n' --expect "# "
step memory --uart "cat /proc/meminfo" --min MemAvailable=100000
```
