# PL-Sim_ESP32-CI-CD-CT-UART-Full-001 Pipeline Result

## Environment

| Item | Value |
|---|---|
| Server | Server-JH |
| Server OS | Ubuntu 24.04.3 LTS, x86_64, kernel 6.6.87.2-microsoft-standard-WSL2 |
| Server hardware | Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 threads, 16 GiB, WSL on a Windows PC |
| Server software | v0.27.1 |
| **BOARD_ID** | BD-Sim_ESP32 (virtual) |
| HW_ID | - |
| Source of the board | not in Git yet |
| Equipment | none |
| Channels | IF-MO-UART-Sim_ESP32 |
| Fixture Mode | mock |
| CI_ID CI-ESP32-002 | build a22730c |
| CD_ID CD-ESP32-002 | on the board: CI-ESP32-002@a22730c |

## PIPELINE Summary

| Item | Value |
|---|---|
| **Result** | **FAIL** |
| Runs | 1 of 1 runs failed: 100% (95% confidence: 20.7% to 100%) |
| Failed steps | test.test |
| PIPELINE_ID | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 |
| RUN_ID | 20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001 |
| **Execution date** | 2026-12-30 10:59:00 |
| **Total time** | 37.4 s, from 2026-12-30 10:59:00 to 2026-12-30 10:59:38 |
| Pause between runs | none, as fast as possible |
| Report | [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.json) |

### Steps of the Last Run

| Step | Result | Started | Seconds | Values | Log, JSON |
|---|---|---|---|---|---|
| build.CI-ESP32-002.environment | passed | 2026-12-30 10:59:01 | 15 | - | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.environment.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.environment.json) |
| build.CI-ESP32-002.defaults | passed | 2026-12-30 10:59:16 | 2.7 | - | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.defaults.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.defaults.json) |
| build.CI-ESP32-002.build | passed | 2026-12-30 10:59:18 | 8.2 | - | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.build.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.build.json) |
| build.CI-ESP32-002.keep | passed | 2026-12-30 10:59:27 | 0 | - | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.keep.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.keep.json) |
| deploy.CD-ESP32-002.flash | passed | 2026-12-30 10:59:27 | 0.2 | - | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.flash.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.flash.json) |
| deploy.CD-ESP32-002.boot | passed | 2026-12-30 10:59:27 | 0.3 | - | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.boot.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.boot.json) |
| test.test | failed | 2026-12-30 10:59:27 | 10.4 | - | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-test.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-test.json) |
| **Total** | | | **37.4** | | |

### Other Logs

| Of | Run | Log |
|---|---|---|
| dmesg | run-001 | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-dmesg.log) |
| docker | run-001 | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-docker.log) |
| proc-sys | run-001 | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-proc-sys.log) |
| script | run-001 | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-script.log) |
| uart | run-001 | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-uart.log) |

## CI / CD

| CI_ID / CD_ID | Description | Result | Passed runs | Build | Time (s) |
|---|---|---|---|---|---:|
| CI-ESP32-002 | Firmware of the virtual ESP32 | **PASS** | 1 of 1 | a22730c | 25.9 |
| CD-ESP32-002 | Firmware onto the virtual ESP32 | **PASS** | 1 of 1 | CI-ESP32-002@a22730c | 0.5 |

## CT

| CT_ID | Description | Result | Passed runs | Time (s) | Log, JSON |
|---|---|---|---|---:|---|
| [CT-UART-002](#ct-uart-002) | Send patterns to the target board through its UART and get the same back | **FAIL** | 0 of 1 | 3.064 | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.json) |
| [CT-UART-003](#ct-uart-003) | The target board sends its tick once a second, and none is missing | **PASS** | 1 of 1 | 5.499 | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.json) |

## Errors and Warnings

```text
1x test.test: Exit code 1. | =================================== FAILURES =================================== | >               assert len(answer) == len(data), f"{len(answer)} of {len(data)} bytes came back" | E               AssertionError: 192 of 256 bytes came back | E               assert 192 == 256 | ../../mcp/pytest/test_cases/test_board_uart.py:38: AssertionError
```

## CT Details

### CT-UART-002

| Item | Value |
|---|---|
| Description | Send patterns to the target board through its UART and get the same back |
| Category | communication |
| Fixture mode | mock |
| Result | FAIL |
| Log, JSON | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| bytes | 1252 | 1252 | 1252 |
| wrong_bytes | 256 | 256 | 256 |

### CT-UART-003

| Item | Value |
|---|---|
| Description | The target board sends its tick once a second, and none is missing |
| Category | timing |
| Fixture mode | mock |
| Result | PASS |
| Log, JSON | [Log](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.log), [JSON](20261230-105900-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| period_ms | 999.7 | 999.7 | 999.7 |
| jitter_ms | 27.4 | 27.4 | 27.4 |
