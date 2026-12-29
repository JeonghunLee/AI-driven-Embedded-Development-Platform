# Test Results of Server-JH

This branch belongs to Server-JH: only this server writes here. Do not merge, edit, or delete this branch.

## Server Settings

The settings of Server-JH, without private values. After a new installation, `lnxdev-cli config --restore Server-JH` brings them back.

| File | What |
|---|---|
| [BD-ESP32-S3.cfg](docs/tests/Server-JH/settings/BD-ESP32-S3.cfg) | OpenOCD, for a board |
| [BD-ESP32.cfg](docs/tests/Server-JH/settings/BD-ESP32.cfg) | OpenOCD, for a board |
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
| 2 | [20261230-054245](docs/tests/Server-JH/settings-history/20261230-054245) | `lnxdev-cli config --restore Server-JH --version 2 --write` |
| 3 | [20261230-054056](docs/tests/Server-JH/settings-history/20261230-054056) | `lnxdev-cli config --restore Server-JH --version 3 --write` |

## Results

| Job | Server | CT_ID or DV_ID | Test Pipeline | Board | Result | Failed runs |
|---|---|---|---|---|---|---|
| [20261230-055533-CT-SOFTCORE-all](docs/tests/Server-JH/20261230-055533-CT-SOFTCORE-all.md) | Server-JH | CT-SOFTCORE-* | - | MOCK | **passed** | 0 of 1 |
| [20261230-055209-CT-UART-003](docs/tests/Server-JH/20261230-055209-CT-UART-003.md) | Server-JH | CT-UART-003 | - | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261230-055112-PL-ESP32-Profile](docs/tests/Server-JH/20261230-055112-PL-ESP32-Profile.md) | Server-JH | - | PL-ESP32-Profile | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261230-055049-PL-ESP32-Crash](docs/tests/Server-JH/20261230-055049-PL-ESP32-Crash.md) | Server-JH | - | PL-ESP32-Crash | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261230-054937-PL-ESP32-Full](docs/tests/Server-JH/20261230-054937-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261230-054748-PL-ESP32-Check](docs/tests/Server-JH/20261230-054748-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed** | 0 of 10 |
| [20261230-054314-CT-DIGILENT-001](docs/tests/Server-JH/20261230-054314-CT-DIGILENT-001.md) | Server-JH | CT-DIGILENT-001 | - | HIL digilent | **passed** | 0 of 1 |
| [20261230-054251-PL-server-check](docs/tests/Server-JH/20261230-054251-PL-server-check.md) | Server-JH | - | PL-server-check | NoBoard | **passed** | 0 of 1 |
| [20261230-054101-PL-hello](docs/tests/Server-JH/20261230-054101-PL-hello.md) | Server-JH | - | PL-hello | MOCK BD-Sim-1 | **passed** | 0 of 10 |
| [20261230-054034-PL-Sim-ESP32](docs/tests/Server-JH/20261230-054034-PL-Sim-ESP32.md) | Server-JH | - | PL-Sim-ESP32 | MOCK BD-Sim-ESP32 | **passed** | 0 of 1 |
| [20261230-030825-PL-ESP32-Full](docs/tests/Server-JH/20261230-030825-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261230-030516-HW-RTL-FIFO-001](docs/tests/Server-JH/20261230-030516-HW-RTL-FIFO-001.md) | Server-JH | DV-RTL-002,DV-RTL-003,DV-RTL-004,DV-RTL-005 | - | MOCK | **passed** | 0 of 1 |
| [20261230-030444-CI-ESP32-002-CD-ESP32-002](docs/tests/Server-JH/20261230-030444-CI-ESP32-002-CD-ESP32-002.md) | Server-JH | - | CI-ESP32-002-CD-ESP32-002 | MOCK BD-Sim-ESP32 | **passed** | 0 of 1 |
| [20261230-030428-PL-hello](docs/tests/Server-JH/20261230-030428-PL-hello.md) | Server-JH | - | PL-hello | MOCK BD-Sim-1 | **passed** | 0 of 1 |
| [20261230-030354-CT-DIGILENT-all](docs/tests/Server-JH/20261230-030354-CT-DIGILENT-all.md) | Server-JH | CT-DIGILENT-* | - | HIL digilent | **passed** | 0 of 1 |
| [20261230-030329-CT-UART-all](docs/tests/Server-JH/20261230-030329-CT-UART-all.md) | Server-JH | CT-UART-* | - | MOCK | **passed** | 0 of 1 |
| [20261230-030317-CT-UART-002](docs/tests/Server-JH/20261230-030317-CT-UART-002.md) | Server-JH | CT-UART-002 | - | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261229-172009-PL-ESP32-Full](docs/tests/Server-JH/20261229-172009-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261229-171147-board-test](docs/tests/Server-JH/20261229-171147-board-test.md) | Server-JH | DV-RTL-002,DV-RTL-003,DV-RTL-004,DV-RTL-005 | - | MOCK | **passed** | 0 of 1 |
| [20261229-171017-board-test](docs/tests/Server-JH/20261229-171017-board-test.md) | Server-JH | DV-DRC-007,DV-DRC-009,DV-DRC-010,DV-DRC-011 | - | MOCK | **passed** | 0 of 1 |
| [20261229-171002-board-test](docs/tests/Server-JH/20261229-171002-board-test.md) | Server-JH | DV-ERC-003,DV-DRC-013,DV-DRC-014,DV-SIM-012 | - | MOCK | **passed** | 0 of 1 |
| [20261229-170950-board-test](docs/tests/Server-JH/20261229-170950-board-test.md) | Server-JH | CT-JTAG-* | - | HIL ft2232 | **passed** | 0 of 1 |
| [20261229-170927-CI-ESP32-001-CD-ESP32-001](docs/tests/Server-JH/20261229-170927-CI-ESP32-001-CD-ESP32-001.md) | Server-JH | - | CI-ESP32-001-CD-ESP32-001 | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261229-170915-CI-HELLO-001-CD-HELLO-001](docs/tests/Server-JH/20261229-170915-CI-HELLO-001-CD-HELLO-001.md) | Server-JH | - | CI-HELLO-001-CD-HELLO-001 | MOCK BD-Sim-1 | **passed** | 0 of 1 |
| [20261229-170850-PL-Sim-ESP32](docs/tests/Server-JH/20261229-170850-PL-Sim-ESP32.md) | Server-JH | - | PL-Sim-ESP32 | MOCK BD-Sim-ESP32 | **passed** | 0 of 1 |
| [20261229-164342-PL-ESP32-Full](docs/tests/Server-JH/20261229-164342-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261229-164049-board-test](docs/tests/Server-JH/20261229-164049-board-test.md) | Server-JH | CT-JTAG-* | - | HIL ft2232 | **passed** | 0 of 1 |
| [20261229-162820-board-test](docs/tests/Server-JH/20261229-162820-board-test.md) | Server-JH | DV-RTL-002,DV-RTL-003,DV-RTL-004,DV-RTL-005 | - | MOCK | **passed** | 0 of 1 |
| [20261229-162706-board-test](docs/tests/Server-JH/20261229-162706-board-test.md) | Server-JH | DV-DRC-007,DV-DRC-009,DV-DRC-010,DV-DRC-011 | - | MOCK | **passed** | 0 of 1 |
| [20261229-162645-board-test](docs/tests/Server-JH/20261229-162645-board-test.md) | Server-JH | DV-ERC-003,DV-DRC-013,DV-DRC-014,DV-SIM-012 | - | MOCK | **passed** | 0 of 1 |
| [20261229-162629-board-test](docs/tests/Server-JH/20261229-162629-board-test.md) | Server-JH | CT-FTDI-* | - | MOCK | **passed** | 0 of 1 |
| [20261229-162527-PL-Sim-ESP32](docs/tests/Server-JH/20261229-162527-PL-Sim-ESP32.md) | Server-JH | - | PL-Sim-ESP32 | MOCK BD-Sim-ESP32 | **passed** | 0 of 1 |
| [20261229-162109-board-test](docs/tests/Server-JH/20261229-162109-board-test.md) | Server-JH | CT-JTAG-* | - | HIL ft2232 | **passed** | 0 of 1 |
| [20261229-161911-CI-ESP32-001-CD-ESP32-001](docs/tests/Server-JH/20261229-161911-CI-ESP32-001-CD-ESP32-001.md) | Server-JH | - | CI-ESP32-001-CD-ESP32-001 | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261229-161739-CI-HELLO-001-CD-HELLO-001](docs/tests/Server-JH/20261229-161739-CI-HELLO-001-CD-HELLO-001.md) | Server-JH | - | CI-HELLO-001-CD-HELLO-001 | MOCK BD-Sim-1 | **passed** | 0 of 1 |
| [20261229-161554-PL-hello](docs/tests/Server-JH/20261229-161554-PL-hello.md) | Server-JH | - | PL-hello | MOCK BD-Sim-1 | **passed** | 0 of 1 |
| [20261229-161107-PL-ESP32-Full](docs/tests/Server-JH/20261229-161107-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261229-155253-PL-hello](docs/tests/Server-JH/20261229-155253-PL-hello.md) | Server-JH | - | PL-hello | MOCK BD-Sim-1 | **passed** | 0 of 1 |
| [20261229-111209-board-test](docs/tests/Server-JH/20261229-111209-board-test.md) | Server-JH | CT-DIGILENT-030 | - | HIL digilent | **passed** | 0 of 1 |
| [20261229-111006-board-test](docs/tests/Server-JH/20261229-111006-board-test.md) | Server-JH | CT-FIFO-001 | - | MOCK | **passed** | 0 of 10 |
| [20261229-081153-board-test](docs/tests/Server-JH/20261229-081153-board-test.md) | Server-JH | CT-UART-001 | - | MOCK | **passed** | 0 of 1 |
| [20261229-003155-PL-hello](docs/tests/Server-JH/20261229-003155-PL-hello.md) | Server-JH | - | PL-hello | MOCK BD-Sim-1 | **passed** | 0 of 1 |
| [20261229-003011-board-test](docs/tests/Server-JH/20261229-003011-board-test.md) | Server-JH | CT-UART-001 | - | MOCK | **passed** | 0 of 1 |
| [20261229-002746-board-test](docs/tests/Server-JH/20261229-002746-board-test.md) | Server-JH | CT-UART-* | - | HIL ft2232 | **passed** | 0 of 1 |
| [20261229-002520-board-test](docs/tests/Server-JH/20261229-002520-board-test.md) | Server-JH | DV-DRC-007,DV-DRC-009,DV-DRC-010,DV-DRC-011 | - | MOCK | **passed** | 0 of 1 |
| [20261229-002342-CI-ESP32-002-CD-ESP32-002](docs/tests/Server-JH/20261229-002342-CI-ESP32-002-CD-ESP32-002.md) | Server-JH | - | CI-ESP32-002-CD-ESP32-002 | MOCK BD-Sim-ESP32 | **passed** | 0 of 1 |
| [20261229-002210-PL-ESP32-Check](docs/tests/Server-JH/20261229-002210-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261229-002006-board-test](docs/tests/Server-JH/20261229-002006-board-test.md) | Server-JH | CT-* | - | MOCK | **passed** | 0 of 1 |
| [20261228-223447-board-test](docs/tests/Server-JH/20261228-223447-board-test.md) | Server-JH | CT-* | - | MOCK | **passed** | 0 of 1 |
| [20261228-223005-board-test](docs/tests/Server-JH/20261228-223005-board-test.md) | Server-JH | CT-* | - | MOCK | **passed** | 0 of 10 |
| [20261228-222156-board-test](docs/tests/Server-JH/20261228-222156-board-test.md) | Server-JH | CT-* | - | MOCK | **passed** | 0 of 1 |
| [20261228-222005-PL-ESP32-Check](docs/tests/Server-JH/20261228-222005-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-220005-board-test](docs/tests/Server-JH/20261228-220005-board-test.md) | Server-JH | CT-* | - | MOCK | **passed** | 0 of 10 |
| [20261228-144005-board-test](docs/tests/Server-JH/20261228-144005-board-test.md) | Server-JH | DV-DRC-007,DV-DRC-009,DV-DRC-010,DV-DRC-011 | - | MOCK | **passed** | 0 of 1 |
| [20261228-135208-PL-ESP32-Check](docs/tests/Server-JH/20261228-135208-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-133545-PL-ESP32-Check](docs/tests/Server-JH/20261228-133545-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-125005-PL-ESP32-Check](docs/tests/Server-JH/20261228-125005-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed** | 0 of 10 |
| [20261228-123426-PL-hello](docs/tests/Server-JH/20261228-123426-PL-hello.md) | Server-JH | - | PL-hello | MOCK BD-Sim-1 | **passed** | 0 of 1 |
| [20261228-121943-PL-ESP32-Radio](docs/tests/Server-JH/20261228-121943-PL-ESP32-Radio.md) | Server-JH | - | PL-ESP32-Radio | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-115658-PL-ESP32-S3](docs/tests/Server-JH/20261228-115658-PL-ESP32-S3.md) | Server-JH | - | PL-ESP32-S3 | HIL BD-ESP32-S3 | **passed** | 0 of 2 |
| [20261228-113209-PL-ESP32-Check](docs/tests/Server-JH/20261228-113209-PL-ESP32-Check.md) | Server-JH | - | PL-ESP32-Check | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-111213-PL-ESP32-Full](docs/tests/Server-JH/20261228-111213-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-102005-board-test](docs/tests/Server-JH/20261228-102005-board-test.md) | Server-JH | DV-ERC-003,DV-DRC-013,DV-DRC-014,DV-SIM-012 | - | MOCK | **passed** | 0 of 1 |
| [20261228-101217-PL-ESP32-Full](docs/tests/Server-JH/20261228-101217-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-091426-board-test](docs/tests/Server-JH/20261228-091426-board-test.md) | Server-JH | CT-JTAG-* | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-090257-board-test](docs/tests/Server-JH/20261228-090257-board-test.md) | Server-JH | DV-ERC-003,DV-DRC-013,DV-DRC-014,DV-SIM-012 | - | MOCK | **passed** | 0 of 1 |
| [20261228-090140-board-test](docs/tests/Server-JH/20261228-090140-board-test.md) | Server-JH | DV-DRC-012 | - | MOCK | **passed** | 0 of 1 |
| [20261228-085930-board-test](docs/tests/Server-JH/20261228-085930-board-test.md) | Server-JH | CT-ESP32-008 | - | HIL ft2232 | **passed** | 0 of 10 |
| [20261228-085712-board-test](docs/tests/Server-JH/20261228-085712-board-test.md) | Server-JH | CT-ESP32-007 | - | HIL ft2232 | **passed** | 0 of 10 |
| [20261228-085534-board-test](docs/tests/Server-JH/20261228-085534-board-test.md) | Server-JH | CT-UART-* | - | MOCK | **passed** | 0 of 10 |
| [20261228-085403-board-test](docs/tests/Server-JH/20261228-085403-board-test.md) | Server-JH | DV-DRC-006,DV-DRC-008,DV-ERC-002,DV-SIM-010,DV-SIM-011 | - | MOCK | **passed** | 0 of 1 |
| [20261228-085159-PL-ESP32-Full](docs/tests/Server-JH/20261228-085159-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-085005-CI-ESP32-002-CD-ESP32-002](docs/tests/Server-JH/20261228-085005-CI-ESP32-002-CD-ESP32-002.md) | Server-JH | - | CI-ESP32-002-CD-ESP32-002 | MOCK BD-Sim-ESP32 | **passed** | 0 of 1 |
| [20261228-084652-board-test](docs/tests/Server-JH/20261228-084652-board-test.md) | Server-JH | CT-JTAG-* | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-084648-PL-PCB-ESP32S3](docs/tests/Server-JH/20261228-084648-PL-PCB-ESP32S3.md) | Server-JH | - | PL-PCB-ESP32S3 | no board | **passed** | 0 of 1 |
| [20261228-084629-board-test](docs/tests/Server-JH/20261228-084629-board-test.md) | Server-JH | CT-ESP32-008 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-084605-board-test](docs/tests/Server-JH/20261228-084605-board-test.md) | Server-JH | CT-ESP32-007 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-084458-PL-PCB-AM62A7](docs/tests/Server-JH/20261228-084458-PL-PCB-AM62A7.md) | Server-JH | - | PL-PCB-AM62A7 | no board | **passed** | 0 of 1 |
| [20261228-084458-PL-ESP32-Full](docs/tests/Server-JH/20261228-084458-PL-ESP32-Full.md) | Server-JH | - | PL-ESP32-Full | HIL BD-ESP32 | **passed** | 0 of 1 |
| [20261228-080051-board-test](docs/tests/Server-JH/20261228-080051-board-test.md) | Server-JH | CT-UART-004 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-080008-board-test](docs/tests/Server-JH/20261228-080008-board-test.md) | Server-JH | CT-UART-003 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075943-board-test](docs/tests/Server-JH/20261228-075943-board-test.md) | Server-JH | CT-UART-002 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075917-board-test](docs/tests/Server-JH/20261228-075917-board-test.md) | Server-JH | CT-TOOL-006 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075850-board-test](docs/tests/Server-JH/20261228-075850-board-test.md) | Server-JH | CT-TOOL-005 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075822-board-test](docs/tests/Server-JH/20261228-075822-board-test.md) | Server-JH | CT-TOOL-004 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075752-board-test](docs/tests/Server-JH/20261228-075752-board-test.md) | Server-JH | CT-TOOL-003 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075718-board-test](docs/tests/Server-JH/20261228-075718-board-test.md) | Server-JH | CT-TOOL-002 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075641-board-test](docs/tests/Server-JH/20261228-075641-board-test.md) | Server-JH | CT-TOOL-001 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075546-board-test](docs/tests/Server-JH/20261228-075546-board-test.md) | Server-JH | CT-SNIFFER-005 | - | HIL ft2232 wifi-sniffer | **passed** | 0 of 3 |
| [20261228-075455-board-test](docs/tests/Server-JH/20261228-075455-board-test.md) | Server-JH | CT-SNIFFER-004 | - | HIL ft2232 wifi-sniffer | **passed** | 0 of 3 |
| [20261228-075406-board-test](docs/tests/Server-JH/20261228-075406-board-test.md) | Server-JH | CT-SNIFFER-003 | - | HIL ft2232 wifi-sniffer | **passed** | 0 of 3 |
| [20261228-075313-board-test](docs/tests/Server-JH/20261228-075313-board-test.md) | Server-JH | CT-SNIFFER-002 | - | HIL ft2232 wifi-sniffer | **passed** | 0 of 3 |
| [20261228-075157-board-test](docs/tests/Server-JH/20261228-075157-board-test.md) | Server-JH | CT-SNIFFER-001 | - | HIL ft2232 wifi-sniffer | **passed** | 0 of 3 |
| [20261228-075124-board-test](docs/tests/Server-JH/20261228-075124-board-test.md) | Server-JH | CT-PROFILE-004 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075042-board-test](docs/tests/Server-JH/20261228-075042-board-test.md) | Server-JH | CT-PROFILE-003 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-075006-board-test](docs/tests/Server-JH/20261228-075006-board-test.md) | Server-JH | CT-PROFILE-002 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-074824-board-test](docs/tests/Server-JH/20261228-074824-board-test.md) | Server-JH | CT-PROFILE-001 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-074803-board-test](docs/tests/Server-JH/20261228-074803-board-test.md) | Server-JH | CT-JTAG-004 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-074738-board-test](docs/tests/Server-JH/20261228-074738-board-test.md) | Server-JH | CT-JTAG-003 | - | HIL ft2232 | **passed** | 0 of 3 |
| [20261228-074714-board-test](docs/tests/Server-JH/20261228-074714-board-test.md) | Server-JH | CT-JTAG-002 | - | HIL ft2232 | **passed** | 0 of 3 |

The latest 100 of 487 reports. All are in `docs/tests`.
