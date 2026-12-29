# Steps of the pipeline "PL-Sim_1-CI-CD-CT-MULTI-Hello-001", from top to bottom. Its settings are in PL-Sim_1-CI-CD-CT-MULTI-Hello-001.toml.

# CI
step build make

# CD
step flash

# CT
step file lnxdev-pytest -q "$MCP_DIR/pytest/test_cases/test_firmware.py"
step uart --max error=0.02 --max jitter=0.3 lnxdev-pytest -q "$MCP_DIR/pytest" \
    --test-id "${TEST_ID:-CT-UART-001}" --fixture-mode "${FIXTURE_MODE:-mock}"
step boot --expect "tick"
step echo --send "#" --expect "#"
step print --gdb "break print" --gdb "continue" --gdb "bt" --expect "print"
step hot-spots --profile 3
