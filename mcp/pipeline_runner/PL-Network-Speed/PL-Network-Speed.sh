# Steps of the pipeline "PL-Network-Speed", from top to bottom. Its settings are in PL-Network-Speed.toml.

tests() { lnxdev-pytest -q "$MCP_DIR/pytest" --fixture-mode mock --test-id "$1"; }
export -f tests

step start bash -c 'tests "CT-PROFILE-SYSTEMD-001"'  # which services were slow when the server started
step tcp bash -c 'tests "CT-PROFILE-IPERF3-001"'     # how fast
step udp bash -c 'tests "CT-PROFILE-IPERF3-002"'     # how many packets are lost
