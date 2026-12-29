# PL-NoBoard-CT-MULTI-Network-001

Measures the network inside the server with iperf3, and shows its slow services.
**Repeat it for a while**: `report.md` then has the lowest and the highest speed.

Ask the AI agent to run `PL-NoBoard-CT-MULTI-Network-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-NoBoard-CT-MULTI-Network-001 --minutes 10 --interval 30
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `start` | Which services were slow when the server started | `CT-PROFILE-SYSTEMD-001` |
| `tcp` | How fast | `CT-PROFILE-IPERF3-001` |
| `udp` | How many packets are lost | `CT-PROFILE-IPERF3-002` |
