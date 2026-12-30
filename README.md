# Test Results of Server-JH

This branch belongs to Server-JH: only this server writes here. Do not merge, edit, or delete this branch.

## Server Settings

The settings of Server-JH, without private values. After a new installation, `lnxdev-cli config --restore Server-JH` brings them back.

| File | What |
|---|---|
| [BD-ESP32.cfg](docs/tests/Server-JH/settings/BD-ESP32.cfg) | OpenOCD, for a board |
| [BD-ESP32_S3.cfg](docs/tests/Server-JH/settings/BD-ESP32_S3.cfg) | OpenOCD, for a board |
| [server.toml](docs/tests/Server-JH/settings/server.toml) | The server itself: folders, local LLM, issues, DB Branch |
| [target_boards.toml](docs/tests/Server-JH/settings/target_boards.toml) | Boards |
| [test_equipments.cp210x.toml](docs/tests/Server-JH/settings/test_equipments.cp210x.toml) | Instruments |
| [test_equipments.digilent.toml](docs/tests/Server-JH/settings/test_equipments.digilent.toml) | Instruments |
| [test_equipments.ft2232.toml](docs/tests/Server-JH/settings/test_equipments.ft2232.toml) | Instruments |
| [test_equipments.ft232h.toml](docs/tests/Server-JH/settings/test_equipments.ft232h.toml) | Instruments |
| [test_equipments.ft4232.toml](docs/tests/Server-JH/settings/test_equipments.ft4232.toml) | Instruments |
| [test_equipments.mock.toml](docs/tests/Server-JH/settings/test_equipments.mock.toml) | Instruments |
| [test_equipments.multimeter.toml](docs/tests/Server-JH/settings/test_equipments.multimeter.toml) | Instruments |
| [test_equipments.power_supply.toml](docs/tests/Server-JH/settings/test_equipments.power_supply.toml) | Instruments |
| [test_equipments.saleae.toml](docs/tests/Server-JH/settings/test_equipments.saleae.toml) | Instruments |
| [test_equipments.wifi_sniffer.toml](docs/tests/Server-JH/settings/test_equipments.wifi_sniffer.toml) | Instruments |

The versions before. Only the files of `mcp/configs` are kept, because the pipelines follow the target:

| Version | Used until | Take it |
|---|---|---|
| 2 | [20261231-044026](docs/tests/Server-JH/settings-history/20261231-044026) | `lnxdev-cli config --restore Server-JH --version 2 --write` |
| 3 | [20261230-235216](docs/tests/Server-JH/settings-history/20261230-235216) | `lnxdev-cli config --restore Server-JH --version 3 --write` |

## Results

| Job | Server | CT_ID or DV_ID | Test Pipeline | Board | Result |
|---|---|---|---|---|---|
| [20261231-024836-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261231-024836-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261231-024722-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261231-024722-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261231-024610-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261231-024610-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261231-024501-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261231-024501-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261231-024351-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261231-024351-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261231-024233-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261231-024233-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>10 / 10 |
| [20261230-235011-CT-UART-all](docs/tests/Server-JH/20261230-235011-CT-UART-all.md) | Server-JH | CT-UART-* | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-222813-CT-DIGILENT-all](docs/tests/Server-JH/20261230-222813-CT-DIGILENT-all.md) | Server-JH | CT-DIGILENT-* | - | MOCK | **passed**<br/>10 / 10 |
| [20261230-222009-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-222009-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261230-221121-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-221121-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261230-221014-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-221014-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261230-210616-CT-DIGILENT-013](docs/tests/Server-JH/20261230-210616-CT-DIGILENT-013.md) | Server-JH | CT-DIGILENT-013 | - | HIL digilent | **passed**<br/>1 / 1 |
| [20261230-210611-CT-DIGILENT-009](docs/tests/Server-JH/20261230-210611-CT-DIGILENT-009.md) | Server-JH | CT-DIGILENT-009 | - | HIL digilent | **passed**<br/>1 / 1 |
| [20261230-210606-CT-DIGILENT-008](docs/tests/Server-JH/20261230-210606-CT-DIGILENT-008.md) | Server-JH | CT-DIGILENT-008 | - | HIL digilent | **passed**<br/>1 / 1 |
| [20261230-210601-CT-DIGILENT-007](docs/tests/Server-JH/20261230-210601-CT-DIGILENT-007.md) | Server-JH | CT-DIGILENT-007 | - | HIL digilent | **passed**<br/>1 / 1 |
| [20261230-210556-CT-DIGILENT-005](docs/tests/Server-JH/20261230-210556-CT-DIGILENT-005.md) | Server-JH | CT-DIGILENT-005 | - | HIL digilent | **passed**<br/>1 / 1 |
| [20261230-194646-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-194646-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261230-132113-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-132113-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **passed**<br/>1 / 1 |
| [20261230-131457-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-131457-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-131159-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-131159-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-131106-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-131106-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-131023-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-131023-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-130941-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-130941-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-130846-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-130846-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-130649-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-130649-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-130306-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-130306-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001](docs/tests/Server-JH/20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.md) | Server-JH | - | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 | MOCK BD-Sim_ESP32 | **failed**<br/>0 / 1 |
| [20261230-085059-CT-TOOL-LTRACE-001](docs/tests/Server-JH/20261230-085059-CT-TOOL-LTRACE-001.md) | Server-JH | CT-TOOL-LTRACE-001 | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001](docs/tests/Server-JH/20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001.md) | Server-JH | - | PL-ESP32_S3-CI-CD-CT-MULTI-Full-001 | HIL BD-ESP32_S3 | **passed**<br/>1 / 1 |
| [20261230-082835-PL-FPGA-DV-RTL-Logic-001](docs/tests/Server-JH/20261230-082835-PL-FPGA-DV-RTL-Logic-001.md) | Server-JH | - | PL-FPGA-DV-RTL-Logic-001 | NoBoard | **passed**<br/>1 / 1 |
| [20261230-080749-CI-ESP32-001-CD-ESP32-001](docs/tests/Server-JH/20261230-080749-CI-ESP32-001-CD-ESP32-001.md) | Server-JH | - | CI-ESP32-001-CD-ESP32-001 | HIL BD-ESP32 | **passed**<br/>1 / 1 |
| [20261230-080139-CT-JTAG-all](docs/tests/Server-JH/20261230-080139-CT-JTAG-all.md) | Server-JH | CT-JTAG-* | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-080120-PL-ESP32-Check](docs/tests/Server-JH/20261230-080120-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed**<br/>1 / 1 |
| [20261230-080007-PL-ESP32-Full](docs/tests/Server-JH/20261230-080007-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed**<br/>1 / 1 |
| [20261230-075113-PL-hello](docs/tests/Server-JH/20261230-075113-PL-hello.md) | Server-JH | - | PL-hello | MOCK BD-Sim-1 | **passed**<br/>10 / 10 |
| [20261230-075020-PL-ESP32-S3](docs/tests/Server-JH/20261230-075020-PL-ESP32-S3.md) | Server-JH | - | PL-ESP32-S3 | HIL BD-ESP32-S3 | **passed**<br/>1 / 1 |
| [20261230-074441-HW-RTL-FIFO-001](docs/tests/Server-JH/20261230-074441-HW-RTL-FIFO-001.md) | Server-JH | DV-RTL-002,DV-RTL-003,DV-RTL-004,DV-RTL-005 | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-074211-PL-Sim-Linux](docs/tests/Server-JH/20261230-074211-PL-Sim-Linux.md) | Server-JH | - | PL-Sim-Linux | MOCK BD-Sim-Linux | **passed**<br/>3 / 3 |
| [20261230-074147-CT-DIGILENT-all](docs/tests/Server-JH/20261230-074147-CT-DIGILENT-all.md) | Server-JH | CT-DIGILENT-* | - | HIL digilent | **passed**<br/>10 / 10 |
| [20261230-074043-CT-UART-002](docs/tests/Server-JH/20261230-074043-CT-UART-002.md) | Server-JH | CT-UART-002 | - | HIL BD-ESP32-S3 | **passed**<br/>10 / 10 |
| [20261230-073946-PL-hello](docs/tests/Server-JH/20261230-073946-PL-hello.md) | Server-JH | - | PL-hello | MOCK BD-Sim-1 | **passed**<br/>10 / 10 |
| [20261230-073946-PL-UART-Stress](docs/tests/Server-JH/20261230-073946-PL-UART-Stress.md) | Server-JH | - | PL-UART-Stress | MOCK BD-Sim-1 | **passed**<br/>3 / 3 |
| [20261230-073946-PL-Sim-ESP32](docs/tests/Server-JH/20261230-073946-PL-Sim-ESP32.md) | Server-JH | - | PL-Sim-ESP32 | MOCK BD-Sim-ESP32 | **passed**<br/>3 / 3 |
| [20261230-073946-PL-ESP32-Check](docs/tests/Server-JH/20261230-073946-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-073946-PL-Crash-Report](docs/tests/Server-JH/20261230-073946-PL-Crash-Report.md) | Server-JH | - | PL-Crash-Report | MOCK BD-Sim-1 | **passed**<br/>10 / 10 |
| [20261230-073945-PL-C-Profile](docs/tests/Server-JH/20261230-073945-PL-C-Profile.md) | Server-JH | - | PL-C-Profile | NoBoard | **passed**<br/>5 / 5 |
| [20261230-073945-PL-C-Check](docs/tests/Server-JH/20261230-073945-PL-C-Check.md) | Server-JH | - | PL-C-Check | NoBoard | **passed**<br/>10 / 10 |
| [20261230-073556-PL-UART-Stress](docs/tests/Server-JH/20261230-073556-PL-UART-Stress.md) | Server-JH | - | PL-UART-Stress | MOCK BD-Sim-1 | **passed**<br/>1 / 1 |
| [20261230-073556-PL-Sim-ESP32](docs/tests/Server-JH/20261230-073556-PL-Sim-ESP32.md) | Server-JH | - | PL-Sim-ESP32 | MOCK BD-Sim-ESP32 | **passed**<br/>1 / 1 |
| [20261230-073556-PL-Crash-Report](docs/tests/Server-JH/20261230-073556-PL-Crash-Report.md) | Server-JH | - | PL-Crash-Report | MOCK BD-Sim-1 | **passed**<br/>1 / 1 |
| [20261230-073555-PL-server-check](docs/tests/Server-JH/20261230-073555-PL-server-check.md) | Server-JH | - | PL-server-check | NoBoard | **passed**<br/>1 / 1 |
| [20261230-073555-PL-Network-Speed](docs/tests/Server-JH/20261230-073555-PL-Network-Speed.md) | Server-JH | - | PL-Network-Speed | NoBoard | **passed**<br/>3 / 3 |
| [20261230-073555-PL-Firmware-Size](docs/tests/Server-JH/20261230-073555-PL-Firmware-Size.md) | Server-JH | - | PL-Firmware-Size | NoBoard | **passed**<br/>1 / 1 |
| [20261230-073555-PL-C-Profile](docs/tests/Server-JH/20261230-073555-PL-C-Profile.md) | Server-JH | - | PL-C-Profile | NoBoard | **passed**<br/>1 / 1 |
| [20261230-073555-PL-C-Check](docs/tests/Server-JH/20261230-073555-PL-C-Check.md) | Server-JH | - | PL-C-Check | NoBoard | **passed**<br/>3 / 3 |
| [20261230-073555-CT-TOOL-all](docs/tests/Server-JH/20261230-073555-CT-TOOL-all.md) | Server-JH | CT-TOOL-* | - | HIL BD-ESP32-S3 | **passed**<br/>3 / 3 |
| [20261230-073400-CT-UART-003](docs/tests/Server-JH/20261230-073400-CT-UART-003.md) | Server-JH | CT-UART-003 | - | HIL BD-ESP32-S3 | **passed**<br/>10 / 10 |
| [20261230-073352-CI-HELLO-001](docs/tests/Server-JH/20261230-073352-CI-HELLO-001.md) | Server-JH | - | CI-HELLO-001 | NoBoard | **passed**<br/>1 / 1 |
| [20261230-073352-CI-ESP32S3-001](docs/tests/Server-JH/20261230-073352-CI-ESP32S3-001.md) | Server-JH | - | CI-ESP32S3-001 | NoBoard | **passed**<br/>1 / 1 |
| [20261230-073352-CI-ESP32-002](docs/tests/Server-JH/20261230-073352-CI-ESP32-002.md) | Server-JH | - | CI-ESP32-002 | NoBoard | **passed**<br/>1 / 1 |
| [20261230-073352-CI-ESP32-001](docs/tests/Server-JH/20261230-073352-CI-ESP32-001.md) | Server-JH | - | CI-ESP32-001 | NoBoard | **passed**<br/>1 / 1 |
| [20261230-073352-CI-C-001](docs/tests/Server-JH/20261230-073352-CI-C-001.md) | Server-JH | - | CI-C-001 | NoBoard | **passed**<br/>1 / 1 |
| [20261230-073307-CT-UART-002](docs/tests/Server-JH/20261230-073307-CT-UART-002.md) | Server-JH | CT-UART-002 | - | HIL BD-ESP32-S3 | **passed**<br/>10 / 10 |
| [20261230-073136-CT-JTAG-PROFILE-001](docs/tests/Server-JH/20261230-073136-CT-JTAG-PROFILE-001.md) | Server-JH | CT-JTAG-PROFILE-001 | - | HIL BD-ESP32-S3 | **passed**<br/>3 / 3 |
| [20261230-073132-CT-TOOL-all](docs/tests/Server-JH/20261230-073132-CT-TOOL-all.md) | Server-JH | CT-TOOL-* | - | HIL BD-ESP32 | **failed**<br/>9 / 10 |
| [20261230-073132-CT-FTDI-all](docs/tests/Server-JH/20261230-073132-CT-FTDI-all.md) | Server-JH | CT-FTDI-* | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-073131-CT-UART-all](docs/tests/Server-JH/20261230-073131-CT-UART-all.md) | Server-JH | CT-UART-* | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-073131-CT-PROFILE-all](docs/tests/Server-JH/20261230-073131-CT-PROFILE-all.md) | Server-JH | CT-PROFILE-* | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-073131-CT-JTAG-all](docs/tests/Server-JH/20261230-073131-CT-JTAG-all.md) | Server-JH | CT-JTAG-* | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-073131-CT-ESP32-all](docs/tests/Server-JH/20261230-073131-CT-ESP32-all.md) | Server-JH | CT-ESP32-* | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |
| [20261230-072718-CT-all-PROFILE-all](docs/tests/Server-JH/20261230-072718-CT-all-PROFILE-all.md) | Server-JH | CT-*-PROFILE-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072715-CT-UART-all](docs/tests/Server-JH/20261230-072715-CT-UART-all.md) | Server-JH | CT-UART-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072715-CT-SPI-all](docs/tests/Server-JH/20261230-072715-CT-SPI-all.md) | Server-JH | CT-SPI-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072714-CT-THERMAL-all](docs/tests/Server-JH/20261230-072714-CT-THERMAL-all.md) | Server-JH | CT-THERMAL-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072714-CT-PROFILE-all](docs/tests/Server-JH/20261230-072714-CT-PROFILE-all.md) | Server-JH | CT-PROFILE-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072714-CT-MDIO-all](docs/tests/Server-JH/20261230-072714-CT-MDIO-all.md) | Server-JH | CT-MDIO-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072714-CT-I2C-all](docs/tests/Server-JH/20261230-072714-CT-I2C-all.md) | Server-JH | CT-I2C-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072714-CT-FPGA-all](docs/tests/Server-JH/20261230-072714-CT-FPGA-all.md) | Server-JH | CT-FPGA-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072714-CT-ESP32-all](docs/tests/Server-JH/20261230-072714-CT-ESP32-all.md) | Server-JH | CT-ESP32-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072713-CT-GATEWAY-all](docs/tests/Server-JH/20261230-072713-CT-GATEWAY-all.md) | Server-JH | CT-GATEWAY-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072713-CT-BRIDGE-all](docs/tests/Server-JH/20261230-072713-CT-BRIDGE-all.md) | Server-JH | CT-BRIDGE-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-USB-all](docs/tests/Server-JH/20261230-072707-CT-USB-all.md) | Server-JH | CT-USB-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-TOOL-all](docs/tests/Server-JH/20261230-072707-CT-TOOL-all.md) | Server-JH | CT-TOOL-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-SYSTEM-all](docs/tests/Server-JH/20261230-072707-CT-SYSTEM-all.md) | Server-JH | CT-SYSTEM-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-SOFTCORE-all](docs/tests/Server-JH/20261230-072707-CT-SOFTCORE-all.md) | Server-JH | CT-SOFTCORE-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-SALEAE-all](docs/tests/Server-JH/20261230-072707-CT-SALEAE-all.md) | Server-JH | CT-SALEAE-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-NETWORK-all](docs/tests/Server-JH/20261230-072707-CT-NETWORK-all.md) | Server-JH | CT-NETWORK-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-JTAG-all](docs/tests/Server-JH/20261230-072707-CT-JTAG-all.md) | Server-JH | CT-JTAG-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-GPIO-all](docs/tests/Server-JH/20261230-072707-CT-GPIO-all.md) | Server-JH | CT-GPIO-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-FTDI-all](docs/tests/Server-JH/20261230-072707-CT-FTDI-all.md) | Server-JH | CT-FTDI-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-FIFO-all](docs/tests/Server-JH/20261230-072707-CT-FIFO-all.md) | Server-JH | CT-FIFO-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-DIGILENT-all](docs/tests/Server-JH/20261230-072707-CT-DIGILENT-all.md) | Server-JH | CT-DIGILENT-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072707-CT-BENCH-all](docs/tests/Server-JH/20261230-072707-CT-BENCH-all.md) | Server-JH | CT-BENCH-* | - | MOCK | **passed**<br/>1 / 1 |
| [20261230-072706-PL-ESP32-S3](docs/tests/Server-JH/20261230-072706-PL-ESP32-S3.md) | Server-JH | - | PL-ESP32-S3 | HIL BD-ESP32-S3 | **passed**<br/>1 / 1 |
| [20261230-072700-CT-DIGILENT-all](docs/tests/Server-JH/20261230-072700-CT-DIGILENT-all.md) | Server-JH | CT-DIGILENT-* | - | HIL digilent | **passed**<br/>20 / 20 |
| [20261230-072659-PL-ESP32-Full](docs/tests/Server-JH/20261230-072659-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed**<br/>1 / 1 |
| [20261230-055639-CT-JTAG-all](docs/tests/Server-JH/20261230-055639-CT-JTAG-all.md) | Server-JH | CT-JTAG-* | - | HIL BD-ESP32 | **passed**<br/>10 / 10 |

The latest 100 of 642 reports. All are in `docs/tests`.
