---
name: make-test
description: "How to make or change a test of a board or a design in mcp/pytest, with its CT_ID or DV_ID. Use it for a new test, a new fixture, and the texts on its result page."
---

# Make a Test

1. Look for a similar test with `get_test_list`, and copy its form. The rules are in [`README.md`](README.md#rules).
2. Write `test_cases/test_<name>.py`, with the next free number of its group. A test that **profiles through** an interface or an instrument has the name of this in front of `PROFILE`, such as `CT-JTAG-PROFILE-001` or `CT-DIGILENT-PROFILE-001`; a profiler of **Linux** has its name behind it: `CT-PROFILE-PERF-001`, `CT-PROFILE-IPERF3-002`; a **test tool** in the same way: `CT-TOOL-STRACE-001`, `CT-TOOL-GDB-001`; with two or more of them it is `CT-PROFILE-MULTI-001` or `CT-TOOL-MULTI-001`, and its fixture names the tools. The numbers begin with 001 for each tool:

   ```python
   @pytest.mark.ct(
       test_id="CT-UART-001",           # CT-* for a board, DV-* for a design; never used before
       category="timing",
       fixture_id="FIXTURE-001",        # only with a fixture; otherwise name the single part, such as interface="SPI"
       uses=["strace"],                 # only if the fixture has more tools than this test needs
       fixture_mode="mock",             # hil only runs with the approval of the user
       description="Data and bit timing of a UART",
       picture="What the picture shows, and what is right",   # only with a picture
       outputs="...", wiring="...",       # only if it drives pins, or needs wires
   )
   ```

3. Make a fixture in `fixtures/` **only if the test combines two or more functions** of interfaces, instruments, tools, or profilers. One device can have several.
4. Write what a Linux tool has found with `tool_report` of `test_record.py`: the log then has it in the words of the tool.
5. Put the numbers of the interfaces into `ct_result.metrics`, those of the instruments into `ct_result.statistics`, and compare them with limits. A test without a limit checks nothing.
   The log writes by itself what the parts do and what goes through a serial port: give the open port to `LoggedPort` of `test_record.py`, and connect parts with `connected`.
6. For `hil`, say in [`tests.toml`](tests.toml) what the test needs, unless the line of its group is right: `[needs_channels]` with the beginning of a channel such as `IF-TA-UART`, or `[needs_equipments]` with the file of an instrument. **Never name a board in a test**: every CT gets its `BOARD_ID` when it is started, and without a board it is `NoBoard`.
7. Run it: `run_test` with `mock`. In the repository, then run `python scripts/list_tests.py` and `python scripts/check_docs.py` on Linux.

Never write a port or a serial number of a real device here: they are in `mcp/configs/`.
