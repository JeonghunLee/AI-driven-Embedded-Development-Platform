# Steps of the pipeline "PL-FPGA-DV-RTL-Logic-001", from top to bottom. Its settings are in PL-FPGA-DV-RTL-Logic-001.toml.

tests() { lnxdev-pytest -q "$MCP_DIR/pytest" --fixture-mode mock --test-id "$1"; }
export -f tests

step logic bash -c 'tests "DV-RTL-001"'                             # one part alone: a PWM
step fifo bash -c 'tests "DV-RTL-002,DV-RTL-003"'                  # the connection to the server
step calculation bash -c 'tests "DV-RTL-004"'                       # a multiplier behind it, with all inputs
step signals bash -c 'tests "DV-RTL-005"'                           # record signals inside the FPGA
