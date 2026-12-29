# Steps of the pipeline "PL-ESP32-CT-MULTI-Profile-001", from top to bottom. Its settings are in PL-ESP32-CT-MULTI-Profile-001.toml.
# It only measures and does not write the flash.

tests=(lnxdev-pytest -q "$MCP_DIR/pytest" --fixture-mode hil --test-id)

step alive --expect "tick" --timeout 10
step memory --pause 1 "${tests[@]}" CT-ESP32-001          # free memory
step tasks --pause 1 "${tests[@]}" CT-ESP32-005           # time of each task of FreeRTOS
step functions --pause 1 "${tests[@]}" CT-JTAG-PROFILE-001  # time of each function, through USB-JTAG
step after --pause 2 --expect "tick" --timeout 10
