# Steps of the pipeline "PL-ESP32-CI-CD-CT-MULTI-Full-001", from top to bottom. Everything has an ID.
# It writes the flash of the board: the firmware that was there is gone afterwards.

step build --ci CI-ESP32-001                                   # CI
step flash --cd CD-ESP32-001                                   # CD
step uart --mode hil --test "CT-UART-002,CT-UART-003"          # CT, from the outside to the inside
step jtag --mode hil --test "CT-JTAG-*"
step firmware --mode hil --test "CT-ESP32-001,CT-ESP32-005,CT-ESP32-006,CT-ESP32-007,CT-ESP32-008"
