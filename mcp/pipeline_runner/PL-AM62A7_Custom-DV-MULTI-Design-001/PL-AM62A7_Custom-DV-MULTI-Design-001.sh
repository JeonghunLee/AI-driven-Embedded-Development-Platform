#!/bin/bash
# Steps of the pipeline "PL-AM62A7_Custom-DV-MULTI-Design-001", from top to bottom. Its settings are in PL-AM62A7_Custom-DV-MULTI-Design-001.toml.
# The way to an own board: start with the board of TI, take out what is not needed, and check the rest up to the files for the factory.
tests() { lnxdev-pytest -q "$MCP_DIR/pytest" --fixture-mode mock --test-id "$1"; }
export -f tests
step import bash -c 'tests "DV-DRC-006"'                  # KiCad has read the board of TI without a mistake
step circuit bash -c 'tests "DV-ERC-002"'                 # pull-up resistors and capacitors, before and after
step own-board bash -c 'tests "DV-DRC-007"'               # without HDMI, the rest stays
step parts bash -c 'tests "DV-DRC-009"'                   # the list to buy fits the layout
step layout bash -c 'tests "DV-DRC-010"'                  # DRC with the values of TI
step tracks bash -c 'tests "DV-DRC-008,DV-SIM-010"'       # length and impedance of the fast tracks
step signal bash -c 'tests "DV-SIM-011"'                  # bits of the memory through the longest track
step factory bash -c 'tests "DV-DRC-011"'                 # 12 layers and every hole
