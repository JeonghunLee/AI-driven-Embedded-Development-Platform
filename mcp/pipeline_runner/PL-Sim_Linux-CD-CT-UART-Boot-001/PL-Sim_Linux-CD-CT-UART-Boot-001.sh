# Steps of the pipeline "PL-Sim_Linux-CD-CT-UART-Boot-001", from top to bottom. Its settings are in PL-Sim_Linux-CD-CT-UART-Boot-001.toml.

# CD
step flash
step boot --expect "sim-linux is ready" --timeout 90

# CT: the kernel first, then the network
step memory --uart "cat /proc/meminfo" --min MemAvailable=300000
step kernel --uart "sh -c '! dmesg | grep -iE \"oops|panic:|call trace\"'"
step driver --uart "cat /sys/class/net/eth0/operstate"
step network --uart "ping -c 3 10.0.2.2" --timeout 20

# iperf3 between two computers: this server receives, and the board sends. Its address for this server is 10.0.2.2.
if command -v iperf3 > /dev/null; then
    port=$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
    iperf3 -s -1 -B 127.0.0.1 -p "$port" > "$RUN_PREFIX-log-iperf3-server.txt" &
    step speed --uart "sh -c 'iperf3 -c 10.0.2.2 -p $port -t 3 -f m | awk \"/receiver/ {print \\\"mbits\\\", \\\$7}\"'" --min mbits=10 --timeout 30
    kill %1 2>/dev/null || true
fi
