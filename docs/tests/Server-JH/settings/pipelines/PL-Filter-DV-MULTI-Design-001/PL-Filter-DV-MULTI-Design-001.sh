# Steps of the pipeline "PL-Filter-DV-MULTI-Design-001", from top to bottom. Its settings are in PL-Filter-DV-MULTI-Design-001.toml.

tests() { lnxdev-pytest -q "$MCP_DIR/pytest" --fixture-mode mock --test-id "$1"; }
export -f tests

step diagram bash -c 'tests "DV-ERC-001"'                 # ERC: mistakes in the circuit diagram
step same_design bash -c 'tests "DV-DRC-002"'             # the layout has the parts and connections of the diagram
step layout bash -c 'tests "DV-DRC-001"'                  # DRC: mistakes in the layout
step simulation bash -c 'tests "DV-SIM-003,DV-SIM-002"'   # the circuit does what it should
step tracks bash -c 'tests "DV-SIM-005,DV-SIM-006"'       # impedance of the tracks, and overshoot of a fast signal
step factory bash -c 'tests "DV-DRC-005,DV-DRC-004"'      # the files for the factory are complete and fit together
