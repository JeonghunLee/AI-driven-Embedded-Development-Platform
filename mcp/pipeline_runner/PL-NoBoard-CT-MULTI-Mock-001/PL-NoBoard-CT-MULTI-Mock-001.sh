# Steps of the pipeline "PL-NoBoard-CT-MULTI-Mock-001", from top to bottom. Its settings are in PL-NoBoard-CT-MULTI-Mock-001.toml.
# Each step runs several CT_IDs. Everything is imitated, so it needs no hardware and no approval.

tests() { lnxdev-pytest -q "$MCP_DIR/pytest/test_cases" --fixture-mode mock --test-id "$1"; }
export -f tests

step interface bash -c 'tests "CT-UART-*,CT-JTAG-*,CT-NETWORK-*,CT-USB-*"'      # the connections first
step equipment bash -c 'tests "CT-FTDI-*,CT-DIGILENT-*,CT-SALEAE-*"'            # then the instruments
step board bash -c 'tests "CT-ESP32-*,CT-BENCH-*"'                              # then the board that needs both
