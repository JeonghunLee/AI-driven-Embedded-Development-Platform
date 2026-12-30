# Steps of the pipeline "PL-Sim_1-CI-CD-CT-UART-Stress-001", from top to bottom. Its settings are in PL-Sim_1-CI-CD-CT-UART-Stress-001.toml.

step build make
step flash
step boot --expect "boot"
step echo-1 --send "#" --expect "#"
step echo-text --send "The quick brown fox 0123456789" --expect "0123456789"
step echo-pause --pause 3 --send "after a pause" --expect "after a pause"   # a quiet line does not stop it
step alive --expect "tick"
