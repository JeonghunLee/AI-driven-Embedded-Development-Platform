# PL-ESP32_S3-CI-CD-CT-MULTI-Full-001 Pipeline Result

## Environment

| Item | Value |
|---|---|
| Server | Server-JH |
| Server OS | Ubuntu 24.04.3 LTS, x86_64, kernel 6.6.87.2-microsoft-standard-WSL2 |
| Server hardware | Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 threads, 16 GiB, WSL on a Windows PC |
| Server software | v0.26.0 + 8 commits (b5c880bb) |
| **BOARD_ID** | BD-ESP32_S3 |
| HW_ID | - |
| Source of the board | not in Git yet |
| Equipment | none |
| Channels | IF-TA-JTAG-ESP32_S3, IF-TA-UART-ESP32_S3-10c4:ea60 |
| Fixture Mode | hil |
| CI_ID CI-ESP32S3-001 | build build-08e68db9 |
| CD_ID CD-ESP32S3-001 | on the board: CI-ESP32S3-001@build-08e68db9 |

## PIPELINE Summary

| Item | Value |
|---|---|
| **Result** | **PASS** |
| Runs | 0 of 1 runs failed: 0% (95% confidence: 0% to 79.3%) |
| PIPELINE_ID | PL-ESP32_S3-CI-CD-CT-MULTI-Full-001 |
| RUN_ID | 20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001 |
| **Execution date** | 2026-12-30 08:50:07 |
| **Total time** | 45 s, from 2026-12-30 08:50:07 to 2026-12-30 08:50:52 |
| Pause between runs | none, as fast as possible |
| Report | [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001.json) |

### Steps of the Last Run

| Step | Result | Started | Seconds | Values | Log, JSON |
|---|---|---|---|---|---|
| build.CI-ESP32S3-001.environment | passed | 2026-12-30 08:50:07 | 6.6 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.environment.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.environment.json) |
| build.CI-ESP32S3-001.defaults | passed | 2026-12-30 08:50:13 | 2.5 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.defaults.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.defaults.json) |
| build.CI-ESP32S3-001.build | passed | 2026-12-30 08:50:16 | 3.7 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.build.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.build.json) |
| build.CI-ESP32S3-001.keep | passed | 2026-12-30 08:50:19 | 0 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.keep.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.keep.json) |
| deploy.CD-ESP32S3-001.flash | passed | 2026-12-30 08:50:20 | 5.1 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-deploy-CD-ESP32S3-001.flash.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-deploy-CD-ESP32S3-001.flash.json) |
| deploy.CD-ESP32S3-001.boot | passed | 2026-12-30 08:50:25 | 0 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-deploy-CD-ESP32S3-001.boot.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-deploy-CD-ESP32S3-001.boot.json) |
| test.uart | passed | 2026-12-30 08:50:25 | 7.6 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-uart.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-uart.json) |
| test.firmware | passed | 2026-12-30 08:50:32 | 15.2 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-firmware.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-firmware.json) |
| test.crash | passed | 2026-12-30 08:50:48 | 3.9 | - | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-crash.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-crash.json) |
| **Total** | | | **45** | | |

### Other Logs

| Of | Run | Log |
|---|---|---|
| docker | run-001 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-log-docker.log) |
| script | run-001 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-log-script.log) |
| uart | run-001 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-log-uart.log) |

## CI / CD

| CI_ID / CD_ID | Description | Result | Passed runs | Build | Time (s) | Log, JSON |
|---|---|---|---|---|---:|---|
| CI-ESP32S3-001 | Firmware of the real ESP32-S3 | **PASS** | 1 of 1 | build-08e68db9 | 12.8 | Log: [environment](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.environment.log), [defaults](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.defaults.log), [build](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.build.log), [keep](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.keep.log)<br/>JSON: [environment](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.environment.json), [defaults](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.defaults.json), [build](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.build.json), [keep](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-build-CI-ESP32S3-001.keep.json) |
| CD-ESP32S3-001 | Firmware onto the real ESP32-S3, through USB-JTAG | **PASS** | 1 of 1 | CI-ESP32S3-001@build-08e68db9 | 5.1 | Log: [flash](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-deploy-CD-ESP32S3-001.flash.log), [boot](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-deploy-CD-ESP32S3-001.boot.log)<br/>JSON: [flash](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-deploy-CD-ESP32S3-001.flash.json), [boot](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-deploy-CD-ESP32S3-001.boot.json) |

## CT

| CT_ID | Description | Result | Passed runs | Time (s) | Log, JSON |
|---|---|---|---|---:|---|
| [CT-ESP32-001](#ct-esp32-001) | Measure the free memory of the ESP32, and whether a test uses it up | **PASS** | 1 of 1 | 0.3 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-001.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-001.json) |
| [CT-ESP32-002](#ct-esp32-002) | The radio of the ESP32 receives Wi-Fi networks, without joining one or showing its name | **PASS** | 1 of 1 | 5.282 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-002.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-002.json) |
| [CT-ESP32-003](#ct-esp32-003) | Crash the firmware on purpose: the report names the function, and the board starts again | **PASS** | 1 of 1 | 0.449 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-003.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-003.json) |
| [CT-ESP32-004](#ct-esp32-004) | Let the firmware hang on purpose: the watchdog finds the function and restarts the board | **PASS** | 1 of 1 | 0.804 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-004.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-004.json) |
| [CT-ESP32-005](#ct-esp32-005) | FreeRTOS measures the time of each task: the task work needs a quarter of one processor | **PASS** | 1 of 1 | 2.036 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-005.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-005.json) |
| [CT-ESP32-006](#ct-esp32-006) | Send a command letter by letter with pauses, as from a computer that is very busy: the ESP32 must still run it | **PASS** | 1 of 1 | 1.795 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-006.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-006.json) |
| [CT-ESP32-007](#ct-esp32-007) | Switch a pin of the ESP32 1000 times a second, and measure the same pin inside the chip | **PASS** | 1 of 1 | 1.04 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-007.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-007.json) |
| [CT-ESP32-008](#ct-esp32-008) | One SPI controller of the ESP32 sends to another one through its pins, in both directions, at 0.1, 1, and 4 MHz | **PASS** | 1 of 1 | 0.17 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-008.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-008.json) |
| [CT-UART-002](#ct-uart-002) | Send patterns to the target board through its UART and get the same back | **PASS** | 1 of 1 | 0.427 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-UART-002.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-UART-002.json) |
| [CT-UART-003](#ct-uart-003) | The target board sends its tick once a second, and none is missing | **PASS** | 1 of 1 | 5.487 | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-UART-003.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-UART-003.json) |

## CT Details

### CT-ESP32-001

| Item | Value |
|---|---|
| Description | Measure the free memory of the ESP32, and whether a test uses it up |
| Category | functional |
| Fixture ID | FIXTURE-020 |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-001.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-001.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| free_bytes | 311956 | 311956 | 311956 |
| lowest_bytes | 311956 | 311956 | 311956 |
| largest_bytes | 258048 | 258048 | 258048 |
| stack_bytes | 5084 | 5084 | 5084 |
| lost_bytes | 0 | 0 | 0 |

### CT-ESP32-002

| Item | Value |
|---|---|
| Description | The radio of the ESP32 receives Wi-Fi networks, without joining one or showing its name |
| Category | communication |
| Fixture ID | FIXTURE-020 |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-002.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-002.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| networks | 15 | 15 | 15 |
| strongest_dbm | -36 | -36 | -36 |

### CT-ESP32-003

| Item | Value |
|---|---|
| Description | Crash the firmware on purpose: the report names the function, and the board starts again |
| Category | functional |
| Fixture ID | FIXTURE-020 |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-003.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-003.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| reset_reason | 4 | 4 | 4 |

### CT-ESP32-004

| Item | Value |
|---|---|
| Description | Let the firmware hang on purpose: the watchdog finds the function and restarts the board |
| Category | functional |
| Fixture ID | FIXTURE-020 |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-004.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-004.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| reset_reason | 5 | 5 | 5 |

### CT-ESP32-005

| Item | Value |
|---|---|
| Description | FreeRTOS measures the time of each task: the task work needs a quarter of one processor |
| Category | timing |
| Fixture ID | FIXTURE-020 |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-005.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-005.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| echo_percent | 0 | 0 | 0 |
| work_percent | 25 | 25 | 25 |
| IDLE0_percent | 99.9 | 99.9 | 99.9 |
| IDLE1_percent | 75.1 | 75.1 | 75.1 |
| ipc1_percent | 0 | 0 | 0 |
| Tmr_Svc_percent | 0 | 0 | 0 |
| main_percent | 0 | 0 | 0 |
| ipc0_percent | 0 | 0 | 0 |
| esp_timer_percent | 0 | 0 | 0 |

### CT-ESP32-006

| Item | Value |
|---|---|
| Description | Send a command letter by letter with pauses, as from a computer that is very busy: the ESP32 must still run it |
| Category | communication |
| Fixture ID | FIXTURE-020 |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-006.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-006.json) |

### CT-ESP32-007

| Item | Value |
|---|---|
| Description | Switch a pin of the ESP32 1000 times a second, and measure the same pin inside the chip |
| Category | timing |
| Fixture ID | FIXTURE-020 |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-007.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-007.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| frequency_hz | 1000 | 1000 | 1000 |
| high_percent | 24.9 | 24.9 | 24.9 |

### CT-ESP32-008

| Item | Value |
|---|---|
| Description | One SPI controller of the ESP32 sends to another one through its pins, in both directions, at 0.1, 1, and 4 MHz |
| Category | communication |
| Fixture ID | FIXTURE-020 |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-008.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-ESP32-008.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| transfers | 60 | 60 | 60 |
| wrong_out_100k | 0 | 0 | 0 |
| wrong_in_100k | 0 | 0 | 0 |
| wrong_out_1m | 0 | 0 | 0 |
| wrong_in_1m | 0 | 0 | 0 |
| wrong_out_4m | 0 | 0 | 0 |
| wrong_in_4m | 0 | 0 | 0 |

### CT-UART-002

| Item | Value |
|---|---|
| Description | Send patterns to the target board through its UART and get the same back |
| Category | communication |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-UART-002.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-UART-002.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| bytes | 1252 | 1252 | 1252 |
| wrong_bytes | 0 | 0 | 0 |
| seconds | 0.43 | 0.43 | 0.43 |

### CT-UART-003

| Item | Value |
|---|---|
| Description | The target board sends its tick once a second, and none is missing |
| Category | timing |
| Fixture mode | hil |
| Result | PASS |
| Log, JSON | [Log](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-UART-003.log), [JSON](20261230-085007-PL-ESP32_S3-CI-CD-CT-MULTI-Full-001/run-001-test-CT-UART-003.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| period_ms | 999.9 | 999.9 | 999.9 |
| jitter_ms | 1.4 | 1.4 | 1.4 |
