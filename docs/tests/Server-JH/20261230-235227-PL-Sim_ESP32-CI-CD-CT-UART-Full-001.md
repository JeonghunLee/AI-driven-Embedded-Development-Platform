# PL-Sim_ESP32-CI-CD-CT-UART-Full-001 Pipeline Result

## Environment

| Item | Value |
|---|---|
| Server | Server-JH |
| Server OS | Ubuntu 24.04.3 LTS, x86_64, kernel 6.6.87.2-microsoft-standard-WSL2 |
| Server hardware | Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 threads, 16 GiB, WSL on a Windows PC |
| Server software | v0.34.0 |
| **BOARD_ID** | BD-Sim_ESP32 (virtual) |
| HW_ID | - |
| Source of the board | not in Git yet |
| Equipment | none |
| Channels | IF-MO-UART-Sim_ESP32 |
| Fixture Mode | mock |
| CI_ID CI-ESP32-002 | build 11cdd50 |
| CD_ID CD-ESP32-002 | on the board: CI-ESP32-002@11cdd50 |

## PIPELINE Summary

| Item | Value |
|---|---|
| **Result** | **PASS** |
| Runs | 0 of 10 runs failed: 0% (95% confidence: 0% to 27.8%) |
| PIPELINE_ID | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 |
| RUN_ID | 20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001 |
| **Execution date** | 2026-12-30 23:52:27 |
| **Total time** | 3 min 25 s, from 2026-12-30 23:52:27 to 2026-12-30 23:55:52 |
| Pause between runs | none, as fast as possible |
| Report | [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.json) |

### Run Steps

Of run 10 of 10, the last one.

| Step | Result | Started | Seconds | Values | Log, JSON |
|---|---|---|---|---|---|
| build.CI-ESP32-002.environment | passed | 2026-12-30 23:55:32 | 6 | - | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-build-CI-ESP32-002.environment.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-build-CI-ESP32-002.environment.json) |
| build.CI-ESP32-002.defaults | passed | 2026-12-30 23:55:38 | 2.5 | - | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-build-CI-ESP32-002.defaults.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-build-CI-ESP32-002.defaults.json) |
| build.CI-ESP32-002.build | passed | 2026-12-30 23:55:40 | 3.5 | - | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-build-CI-ESP32-002.build.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-build-CI-ESP32-002.build.json) |
| build.CI-ESP32-002.keep | passed | 2026-12-30 23:55:44 | 0 | - | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-build-CI-ESP32-002.keep.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-build-CI-ESP32-002.keep.json) |
| deploy.CD-ESP32-002.flash | passed | 2026-12-30 23:55:44 | 0.2 | - | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-deploy-CD-ESP32-002.flash.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-deploy-CD-ESP32-002.flash.json) |
| deploy.CD-ESP32-002.boot | passed | 2026-12-30 23:55:44 | 0.3 | - | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-deploy-CD-ESP32-002.boot.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-deploy-CD-ESP32-002.boot.json) |
| test.test | passed | 2026-12-30 23:55:44 | 7.3 | - | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-test.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-test.json) |
| **Total** | | | **20.2** | | |

### Run Logs

| Of | Run | Log |
|---|---|---|
| docker | run-010 | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-log-docker.log) |
| script | run-010 | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-log-script.log) |
| uart | run-010 | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-log-uart.log) |

## CI / CD

| CI_ID / CD_ID | Description | Result | Passed runs | Build | Time (s) |
|---|---|---|---|---|---:|
| CI-ESP32-002 | Firmware of the virtual ESP32 | **PASS** | 10 of 10 | 11cdd50 | 12 |
| CD-ESP32-002 | Firmware onto the virtual ESP32 | **PASS** | 10 of 10 | CI-ESP32-002@11cdd50 | 0.5 |

## CT

| CT_ID | Description | Result | Passed runs | Time (s) | Log, JSON |
|---|---|---|---|---:|---|
| [CT-UART-002](#ct-uart-002) | Send patterns to the target board through its UART and get the same back | **PASS** | 10 of 10 | 0.407 | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-CT-UART-002.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-CT-UART-002.json) |
| [CT-UART-003](#ct-uart-003) | The target board sends its tick once a second, and none is missing | **PASS** | 10 of 10 | 5.242 | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-CT-UART-003.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-CT-UART-003.json) |

## CT Details

### CT-UART-002

| Item | Value |
|---|---|
| Description | Send patterns to the target board through its UART and get the same back |
| Category | communication |
| Fixture mode | mock |
| Result | PASS |
| Log, JSON | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-CT-UART-002.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-CT-UART-002.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| bytes | 1252 | 1252 | 1252 |
| wrong_bytes | 0 | 0 | 0 |

### CT-UART-003

| Item | Value |
|---|---|
| Description | The target board sends its tick once a second, and none is missing |
| Category | timing |
| Fixture mode | mock |
| Result | PASS |
| Log, JSON | [Log](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-CT-UART-003.log), [JSON](20261230-235227-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-010-test-CT-UART-003.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| period_ms | 1000 | 997.8 | 1002.1 |
| jitter_ms | 20.3 | 2.5 | 25.7 |
