# Steps of the pipeline "PL-Sim-ESP32-Full", from top to bottom. Everything has an ID, and no real board is needed.

step build --ci CI-ESP32-002                       # CI
step flash --cd CD-ESP32-002                       # CD
step test --test "CT-UART-002,CT-UART-003"         # CT: they talk to the firmware in QEMU
