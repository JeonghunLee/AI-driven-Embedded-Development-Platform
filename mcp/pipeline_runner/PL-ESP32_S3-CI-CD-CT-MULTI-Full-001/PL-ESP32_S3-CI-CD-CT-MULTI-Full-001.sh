# Steps of the pipeline "PL-ESP32_S3-CI-CD-CT-MULTI-Full-001", from top to bottom. Everything has an ID.
# It writes the flash of the board: the firmware that was there, such as the Wi-Fi sniffer, is gone afterwards.

step build --ci CI-ESP32S3-001                                 # CI
step flash --cd CD-ESP32S3-001                                 # CD, through USB-UART
step uart --mode hil --test "CT-UART-002,CT-UART-003"          # CT, from the outside to the inside
step firmware --mode hil --test "CT-ESP32-001,CT-ESP32-002,CT-ESP32-005,CT-ESP32-006,CT-ESP32-007,CT-ESP32-008"
step crash --mode hil --test "CT-ESP32-003,CT-ESP32-004"       # crash and hang on purpose, at the end
