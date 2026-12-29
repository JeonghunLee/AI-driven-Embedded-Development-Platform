# Steps of the pipeline "PL-Sim-ESP32-Docker", from top to bottom. Only the build runs in Docker.

step build --ci CI-ESP32-003                       # CI: in the container of target_dockers/esp32
step flash --cd CD-ESP32-003                       # CD
step test --test "CT-UART-002,CT-UART-003"         # CT: they talk to the firmware in QEMU
