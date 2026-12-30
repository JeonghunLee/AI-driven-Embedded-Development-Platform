# Steps of the pipeline "PL-ESP32-CI-CD-CT-MULTI-Debug-001", from top to bottom. Its settings are in PL-ESP32-CI-CD-CT-MULTI-Debug-001.toml.
# It writes the flash of the board: the firmware that was there is gone afterwards.

# CI
step build --ci CI-ESP32-001

# CD
step flash

# CT
step boot --expect "boot" --timeout 30
step tick --expect "tick 3" --timeout 30
step echo --send "#" --expect "#"
step breakpoint --gdb "hbreak tick" --gdb "continue" --gdb "bt" --expect "tick ("
step jtag lnxdev-pytest -q "$MCP_DIR/pytest/test_cases" --test-id "CT-JTAG-*" --fixture-mode hil
step hot-spots --profile 10
step after-debug --expect "tick" --timeout 10   # the board still works after all of this
