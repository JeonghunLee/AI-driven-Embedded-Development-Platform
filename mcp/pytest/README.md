# Pytest

Tests of the boards. A test does not open a port or an instrument itself. It asks for one **fixture**, which connects
two or more interfaces, instruments, tools, or profilers, gives them to the test, and disconnects them, also after a failure. A test with
only one of them names it in its marker and has no fixture.

```text
pytest/
├── tests.toml           # settings: instruments for hil, your own groups, time limit
├── conftest.py          # loads the fixtures, selects mock or hil, records the results
├── fixtures/            # combinations: fixture_001_uart_saleae.py; only for a custom test with two or more parts
├── terms.py             # words that the result pages explain
├── single_parts.py      # parts that a test uses alone, without a fixture: uart, processor, chip, spi, i2c, mdio, gpio, fifo, network, digilent, ftdi, saleae, camera, iperf
├── test_interfaces/     # communication with the board: uart/, usb/, jtag/, spi/, i2c/, mdio/, gpio/, fifo/, and network/, each with {mock,hil}/
├── test_equipments/     # instruments: ftdi/, digilent/, saleae/, fpga/, thermal_camera/, and wifi_sniffer/, with mock/, and hil/ except for fpga/ and thermal_camera/
├── test_tools/          # test tools, such as backtrace, KiCad, and FPGA simulation
├── profilers/           # profilers, such as iperf3
└── test_cases/          # tests: test_fixture_001_uart_timing.py
```

The AI agent runs them with `run_test`, and lists all of them with `get_test_list`. The command `lnxdev-cli run "CT-FTDI-*"` is only for a quick try: it comes after all agents and issues.
Instruments for `hil` and your own groups are in `tests.toml`. As one step of a pipeline:

```bash
step uart lnxdev-pytest "$MCP_DIR/pytest" --test-id CT-UART-001 --fixture-mode mock
```

## Rules

1. The number is the same everywhere: `fixture_001_*.py`, `FIXTURE-001`, `fixture_001`, and `test_fixture_001_*.py`.
2. Each test has a `ct` marker with a `test_id` of its own. `--test-id "CT-UART-*"` selects a group.
3. `mock` runs without hardware, `hil` with a real board or instrument. Select it with `--fixture-mode`; without it, the marker
   decides. A fixture that has no `hil` mode refuses it and never uses `mock` instead.
4. Ports and serial numbers of real devices are only in `mcp/configs/`, in `target_boards.toml` and `test_equipments.<name>.toml`, never here.
5. Hardware that is both an interface and an instrument, such as an FTDI adapter, is described once, in
   `test_equipments.ft2232.toml`. A fixture opens it once and gives it to both parts.
6. A real board or instrument needs the approval of the user and its lock. The pipeline locks the instruments: name the board in `device`
   and the instruments in `uses`. Before `run_pipeline`, the agent locks the board itself.
7. Tests that need no board, such as `test_firmware.py`, need neither a fixture nor a marker.
8. A test that drives pins or a supply has `outputs="..."` in its marker, and one that needs wires has `wiring="..."`.
   In `hil` mode, a group leaves both out, unless the instrument has `allow_outputs = true`. Wires always need a single test.
9. A test of the bench has `needs="D*_hertz"`: the limits of the board in `target_boards.toml` that it checks.
10. After adding a test, run `python scripts/list_tests.py`. It writes the forms for GitHub issues and the pages of the Test Framework.
11. Do not add an `__init__.py` to this folder: Python would load it instead of the program pytest.

A test adds its numbers to `ct_result.metrics` (interface) and `ct_result.statistics` (equipment). They are printed at the
end, so a step can check them, for example with `--max jitter=0.02`. In a pipeline, each result is also saved as
`run-001-test-<CT_ID or DV_ID>.json` in the folder of the job.

`ct_result.sub_test("name", svg)` saves a picture with the result. `line_chart` and `logic_chart` of
`sub_mcp.equipment.capture_svg` draw it. With `Waves(svg, vcd(...))` of `sub_mcp.equipment.capture_vcd`, all samples are
also saved for GTKWave.

An OpenOCD configuration belongs to `mcp/configs/`, with the name of the board: `BD-A.cfg`.

The structure and the names are the same as in [AI-driven-CI-CT](https://jeonghunlee.github.io/AI-driven-CI-CT/pytest_framework.html).
To move a test here, remove `test_programs.pytest.` from its imports, and read its device from `target_boards.toml`.

The tests of the MCPs themselves are in `mcp/unittest/`, only in the repository.
