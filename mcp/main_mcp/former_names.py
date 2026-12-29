"""The BOARD_IDs and PIPELINE_IDs until v0.26.0, and their names of today. In a name, "-" separates its parts, and "_" the words of one part.
A pipeline is PL-<board>-<CI, CD, CT, or DV>-<the kind of its tests, or MULTI>-<purpose>-<NNN>.
The purpose has small letters, so that no name ends like a CT_ID.

A command, a GitHub issue, and an older result can still have the old name. scripts/rename_ids.py also reads this file, so it needs nothing else.
"""

BOARDS = {
    "BD-ESP32-S3": "BD-ESP32_S3",
    "BD-ESP32-S3-Custom": "BD-ESP32_S3_Custom",
    "BD-AM62A7-Custom": "BD-AM62A7_Custom",
    "BD-Sim-1": "BD-Sim_1",
    "BD-Sim-ESP32": "BD-Sim_ESP32",
    "BD-Sim-Linux": "BD-Sim_Linux",
}

PIPELINES = {
    "PL-ESP32-Full": "PL-ESP32-CI-CD-CT-MULTI-Full-001",
    "PL-ESP32": "PL-ESP32-CI-CD-CT-MULTI-Debug-001",
    "PL-ESP32-Check": "PL-ESP32-CT-MULTI-Check-001",
    "PL-ESP32-Profile": "PL-ESP32-CT-MULTI-Profile-001",
    "PL-ESP32-Radio": "PL-ESP32-CT-MULTI-Radio-001",
    "PL-ESP32-Crash": "PL-ESP32-CT-ESP32-Crash-001",
    "PL-ESP32-S3": "PL-ESP32_S3-CI-CD-CT-MULTI-Full-001",
    "PL-hello": "PL-Sim_1-CI-CD-CT-MULTI-Hello-001",
    "PL-UART-Stress": "PL-Sim_1-CI-CD-CT-UART-Stress-001",
    "PL-Crash-Report": "PL-Sim_1-CI-CD-CT-GDB-Crash-001",
    "PL-Sim-ESP32": "PL-Sim_ESP32-CI-CD-CT-MULTI-Debug-001",
    "PL-Sim-ESP32-Full": "PL-Sim_ESP32-CI-CD-CT-UART-Full-001",
    "PL-Sim-Linux": "PL-Sim_Linux-CD-CT-UART-Boot-001",
    "PL-C-Check": "PL-NoBoard-CI-CT-MULTI-Check-001",
    "PL-C-Profile": "PL-NoBoard-CI-CT-MULTI-Profile-001",
    "PL-Firmware-Size": "PL-NoBoard-CI-Size-001",
    "PL-Network-Speed": "PL-NoBoard-CT-MULTI-Network-001",
    "PL-Mock-Tests": "PL-NoBoard-CT-MULTI-Mock-001",
    "PL-Thermal-Check": "PL-NoBoard-CT-THERMAL-Check-001",
    "PL-FPGA-Check": "PL-FPGA-DV-RTL-Logic-001",
    "PL-PCB-Check": "PL-Filter-DV-MULTI-Design-001",
    "PL-PCB-AM62A7": "PL-AM62A7_Custom-DV-MULTI-Design-001",
    "PL-PCB-ESP32S3": "PL-ESP32_S3_Custom-DV-MULTI-Design-001",
    "PL-server-check": "PL-Server-Check-001",
}
