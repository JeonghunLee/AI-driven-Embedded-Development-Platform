#!/bin/bash
# Steps of the pipeline "PL-ESP32_S3_Custom-DV-MULTI-Design-001", from top to bottom. Its settings are in PL-ESP32_S3_Custom-DV-MULTI-Design-001.toml.
# The way to an own board with an ESP32-S3: start with the board of Espressif, take the second USB port out, and check the rest up to the files for the factory.
tests() { lnxdev-pytest -q "$MCP_DIR/pytest" --fixture-mode mock --test-id "$1"; }
export -f tests
step import bash -c 'tests "DV-DRC-012"'                  # KiCad has read the board of Espressif without a mistake
step circuit bash -c 'tests "DV-ERC-003"'                 # what the module needs: reset, supply, start pins, USB
step own-board bash -c 'tests "DV-DRC-013"'               # without the USB-UART chip, the rest stays, and the list to buy fits
step reset bash -c 'tests "DV-SIM-012"'                   # the chip starts after its supply
step factory bash -c 'tests "DV-DRC-014"'                 # DRC, then the files with both layers and every hole
