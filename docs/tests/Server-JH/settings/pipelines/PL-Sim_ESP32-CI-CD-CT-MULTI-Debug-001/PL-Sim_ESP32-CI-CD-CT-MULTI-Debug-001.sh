# Steps of the pipeline "PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001", from top to bottom. Its settings are in PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001.toml.

# CI
step build --ci CI-ESP32-002

# CD
step flash

# CT
step boot --expect "boot" --timeout 30
step tick --expect "tick 3" --timeout 30
step echo --send "#" --expect "#"
step breakpoint --gdb "break tick" --gdb "continue" --gdb "bt" --expect "tick ("
