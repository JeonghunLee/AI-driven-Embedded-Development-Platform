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
| CI_ID CI-ESP32-002 | build 1e2c09c |
| CD_ID CD-ESP32-002 | on the board: CI-ESP32-002@1e2c09c |

## PIPELINE Summary

| Item | Value |
|---|---|
| **Result** | **FAIL** |
| Runs | 1 of 1 runs failed: 100% (95% confidence: 20.7% to 100%) |
| Failed steps | test.test |
| PIPELINE_ID | PL-Sim_ESP32-CI-CD-CT-UART-Full-001 |
| RUN_ID | 20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001 |
| **Execution date** | 2026-12-30 13:07:58 |
| **Total time** | 39.4 s, from 2026-12-30 13:07:58 to 2026-12-30 13:08:38 |
| Pause between runs | none, as fast as possible |
| Report | [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001.json) |

### Run Steps

| Step | Result | Started | Seconds | Values | Log, JSON |
|---|---|---|---|---|---|
| build.CI-ESP32-002.environment | passed | 2026-12-30 13:07:59 | 6.9 | - | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.environment.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.environment.json) |
| build.CI-ESP32-002.defaults | passed | 2026-12-30 13:08:05 | 2.7 | - | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.defaults.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.defaults.json) |
| build.CI-ESP32-002.build | passed | 2026-12-30 13:08:08 | 21.2 | - | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.build.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.build.json) |
| build.CI-ESP32-002.keep | passed | 2026-12-30 13:08:29 | 0 | - | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.keep.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-build-CI-ESP32-002.keep.json) |
| deploy.CD-ESP32-002.flash | passed | 2026-12-30 13:08:29 | 0.1 | - | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.flash.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.flash.json) |
| deploy.CD-ESP32-002.boot | passed | 2026-12-30 13:08:30 | 0.3 | - | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.boot.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-deploy-CD-ESP32-002.boot.json) |
| test.test | failed | 2026-12-30 13:08:30 | 7.5 | - | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-test.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-test.json) |
| **Total** | | | **39.4** | | |

### Run Logs

| Of | Run | Log |
|---|---|---|
| dmesg | run-001 | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-dmesg.log) |
| docker | run-001 | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-docker.log) |
| proc-sys | run-001 | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-proc-sys.log) |
| script | run-001 | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-script.log) |
| uart | run-001 | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-log-uart.log) |

## CI / CD

| CI_ID / CD_ID | Description | Result | Passed runs | Build | Time (s) |
|---|---|---|---|---|---:|
| CI-ESP32-002 | Firmware of the virtual ESP32 | **PASS** | 1 of 1 | 1e2c09c | 30.8 |
| CD-ESP32-002 | Firmware onto the virtual ESP32 | **PASS** | 1 of 1 | CI-ESP32-002@1e2c09c | 0.4 |

## CT

| CT_ID | Description | Result | Passed runs | Time (s) | Log, JSON |
|---|---|---|---|---:|---|
| [CT-UART-002](#ct-uart-002) | Send patterns to the target board through its UART and get the same back | **FAIL** | 0 of 1 | 0.077 | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.json) |
| [CT-UART-003](#ct-uart-003) | The target board sends its tick once a second, and none is missing | **PASS** | 1 of 1 | 5.58 | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.json) |

## Errors and Warnings

```text
5x build.CI-ESP32-002.build: CMake Warning at /opt/esp/idf/tools/cmake/component_validation.cmake:106 (message):
1x build.CI-ESP32-002.build: NOTE: /opt/esp/idf/components/bt/host/bluedroid/Kconfig.in:75: Choice symbol BT_ENC_KEY_SIZE_CTRL_STD (member of BT_ENC_KEY_SIZE_CTRL_ENABLED choice) is defined with a warning, which has no effect for choice symbols.
1x build.CI-ESP32-002.build: NOTE: /opt/esp/idf/components/bt/host/bluedroid/Kconfig.in:81: Choice symbol BT_ENC_KEY_SIZE_CTRL_VSC (member of BT_ENC_KEY_SIZE_CTRL_ENABLED choice) is defined with a warning, which has no effect for choice symbols.
1x build.CI-ESP32-002.build: NOTE: /opt/esp/idf/components/bt/host/bluedroid/Kconfig.in:88: Choice symbol BT_ENC_KEY_SIZE_CTRL_NONE (member of BT_ENC_KEY_SIZE_CTRL_ENABLED choice) is defined with a warning, which has no effect for choice symbols.
1x test.test: Exit code 1. | =================================== FAILURES =================================== | assert len(answer) == len(data), f"{len(answer)} of {len(data)} bytes came back" | >               assert not different, f"{len(different)} bytes differ, the first is number {different[0]}. From number {begin_of_part} came: {came}" | E               AssertionError: 128 bytes differ, the first is number 128. From number 128 came: 00 01 02 03 04 05 06 07 08 09 0a 0b 0c 0d 0e 0f 10 11 12 13 14 15 16 17 18 19 1a 1b 1c 1d 1e 1f 20 21 22 23 24 25 26 27 28 29 2a 2b 2c 2d 2e 2f 30 31 32 33 34 35 36 37 38 39 3a 3b 3c 3d 3e 3f | E               assert not [128, 129, 130, 131, 132, 133, ...]
```

## CT Details

### CT-UART-002

| Item | Value |
|---|---|
| Description | Send patterns to the target board through its UART and get the same back |
| Category | communication |
| Fixture mode | mock |
| Result | FAIL |
| Log, JSON | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-002.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| bytes | 1252 | 1252 | 1252 |
| wrong_bytes | 128 | 128 | 128 |

### CT-UART-003

| Item | Value |
|---|---|
| Description | The target board sends its tick once a second, and none is missing |
| Category | timing |
| Fixture mode | mock |
| Result | PASS |
| Log, JSON | [Log](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.log), [JSON](20261230-130758-PL-Sim_ESP32-CI-CD-CT-UART-Full-001/run-001-test-CT-UART-003.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| period_ms | 1000.1 | 1000.1 | 1000.1 |
| jitter_ms | 20.8 | 20.8 | 20.8 |
