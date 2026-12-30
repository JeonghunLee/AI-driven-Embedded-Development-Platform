# Steps of the pipeline "PL-Bench-CT-BENCH-Check-001", from top to bottom. Its settings are in PL-Bench-CT-BENCH-Check-001.toml.
# The supply first: with a wrong voltage, nothing else has to be measured.

tests() { lnxdev-pytest -q "$MCP_DIR/pytest" --fixture-mode hil --test-id "$1"; }
export -f tests

step supply bash -c 'tests "CT-BENCH-001,CT-BENCH-005"'
step start bash -c 'tests "CT-BENCH-003"'
step signals bash -c 'tests "CT-BENCH-002,CT-BENCH-004"'
