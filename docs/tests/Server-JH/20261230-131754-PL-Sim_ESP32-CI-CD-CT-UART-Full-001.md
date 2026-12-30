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
| CI_ID CI-ESP32-002 | build b26cb4a |
| CD_ID CD-ESP32-002 | on the board: CI-ESP32-002@b26cb4a |

## PIPELINE Summary

| Item | Value |
|---|---|
| **Result** | **PASS** |
| Runs | 0 of 1 runs failed: 0% (95% confidence: 0% to 79.3%) |
| PIPELINE_ID | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 |
| RUN_ID | 20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001 |
| **Execution date** | 2026-12-30 13:17:54 |
| **Total time** | 40.8 s, from 2026-12-30 13:17:54 to 2026-12-30 13:18:35 |
| Pause between runs | none, as fast as possible |
| Report | [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.json) |

### Steps of the Last Run

| Step | Result | Started | Seconds | Values | Log, JSON |
|---|---|---|---|---|---|
| build.CI-ESP32-002.environment | passed | 2026-12-30 13:17:54 | 6.9 | - | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.environment.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.environment.json) |
| build.CI-ESP32-002.defaults | passed | 2026-12-30 13:18:01 | 3 | - | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.defaults.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.defaults.json) |
| build.CI-ESP32-002.build | passed | 2026-12-30 13:18:04 | 22.4 | - | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.build.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.build.json) |
| build.CI-ESP32-002.keep | passed | 2026-12-30 13:18:26 | 0 | - | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.keep.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.keep.json) |
| deploy.CD-ESP32-002.flash | passed | 2026-12-30 13:18:27 | 0.1 | - | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.flash.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.flash.json) |
| deploy.CD-ESP32-002.boot | passed | 2026-12-30 13:18:27 | 0.3 | - | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.boot.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.boot.json) |
| test.test | passed | 2026-12-30 13:18:27 | 7.5 | - | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-test.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-test.json) |
| **Total** | | | **40.8** | | |

### Other Logs

| Of | Run | Log |
|---|---|---|
| docker | run-001 | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-docker.log) |
| script | run-001 | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-script.log) |
| uart | run-001 | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-uart.log) |

## CI / CD

| CI_ID / CD_ID | Description | Result | Passed runs | Build | Time (s) |
|---|---|---|---|---|---:|
| CI-ESP32-002 | Firmware of the virtual ESP32 | **PASS** | 1 of 1 | b26cb4a | 32.3 |
| CD-ESP32-002 | Firmware onto the virtual ESP32 | **PASS** | 1 of 1 | CI-ESP32-002@b26cb4a | 0.4 |

## CT

| CT_ID | Description | Result | Passed runs | Time (s) | Log, JSON |
|---|---|---|---|---:|---|
| [CT-UART-002](#ct-uart-002) | Send patterns to the target board through its UART and get the same back | **PASS** | 1 of 1 | 0.412 | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.json) |
| [CT-UART-003](#ct-uart-003) | The target board sends its tick once a second, and none is missing | **PASS** | 1 of 1 | 5.272 | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.json) |

## Errors and Warnings

```text
5x build.CI-ESP32-002.build: CMake Warning at /opt/esp/idf/tools/cmake/component_validation.cmake:106 (message):
1x build.CI-ESP32-002.build: NOTE: /opt/esp/idf/components/bt/host/bluedroid/Kconfig.in:75: Choice symbol BT_ENC_KEY_SIZE_CTRL_STD (member of BT_ENC_KEY_SIZE_CTRL_ENABLED choice) is defined with a warning, which has no effect for choice symbols.
1x build.CI-ESP32-002.build: NOTE: /opt/esp/idf/components/bt/host/bluedroid/Kconfig.in:81: Choice symbol BT_ENC_KEY_SIZE_CTRL_VSC (member of BT_ENC_KEY_SIZE_CTRL_ENABLED choice) is defined with a warning, which has no effect for choice symbols.
1x build.CI-ESP32-002.build: NOTE: /opt/esp/idf/components/bt/host/bluedroid/Kconfig.in:88: Choice symbol BT_ENC_KEY_SIZE_CTRL_NONE (member of BT_ENC_KEY_SIZE_CTRL_ENABLED choice) is defined with a warning, which has no effect for choice symbols.
```

## CT Details

### CT-UART-002

| Item | Value |
|---|---|
| Description | Send patterns to the target board through its UART and get the same back |
| Category | communication |
| Fixture mode | mock |
| Result | PASS |
| Log, JSON | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.json) |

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
| Log, JSON | [Log](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.log), [JSON](20261230-131754-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| period_ms | 998.3 | 998.3 | 998.3 |
| jitter_ms | 26.4 | 26.4 | 26.4 |
