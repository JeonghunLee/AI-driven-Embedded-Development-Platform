# CT-*-PROFILE-* CT Result

## Environment

| Item | Value |
|---|---|
| Server | Server-JH |
| Server OS | Ubuntu 24.04.3 LTS, x86_64, kernel 6.6.87.2-microsoft-standard-WSL2 |
| Server hardware | Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 threads, 16 GiB, WSL on a Windows PC |
| Server software | v0.26.0 |
| **BOARD_ID** | NoBoard |
| HW_ID | - |
| Source of the board | not in Git yet |
| Equipment | imitated (mock) |
| Channels | none |
| Fixture Mode | mock |

## CT Summary

| Item | Value |
|---|---|
| **Result** | **PASS** |
| Runs | 0 of 1 runs failed: 0% (95% confidence: 0% to 79.3%) |
| CT_ID | CT-*-PROFILE-* |
| RUN_ID | 20261230-072718-CT-all-PROFILE-all |
| **Execution date** | 2026-12-30 07:27:18 |
| **Total time** | 4.1 s, from 2026-12-30 07:27:18 to 2026-12-30 07:27:22 |
| Pause between runs | none, as fast as possible |
| Report | [JSON](20261230-072718-CT-all-PROFILE-all.json) |

### Steps of the Last Run

| Step | Result | Started | Seconds | Values | Log, JSON |
|---|---|---|---|---|---|
| test.tests | passed | 2026-12-30 07:27:18 | 3.8 | - | [Log](20261230-072718-CT-all-PROFILE-all/run-001-test-tests.log), [JSON](20261230-072718-CT-all-PROFILE-all/run-001-test-tests.json) |
| **Total** | | | **4.1** | | |

### Other Logs

| Of | Run | Log |
|---|---|---|
| script | run-001 | [Log](20261230-072718-CT-all-PROFILE-all/run-001-log-script.log) |

## CT

| CT_ID | Description | Result | Passed runs | Time (s) | Log, JSON |
|---|---|---|---|---:|---|
| [CT-JTAG-PROFILE-001](#ct-jtag-profile-001) | Measure through JTAG where the firmware spends its time: a quarter in the function busy | **PASS** | 1 of 1 | 0.001 | [Log](20261230-072718-CT-all-PROFILE-all/run-001-test-CT-JTAG-PROFILE-001.log), [JSON](20261230-072718-CT-all-PROFILE-all/run-001-test-CT-JTAG-PROFILE-001.json) |

## CT Details

### CT-JTAG-PROFILE-001

| Item | Value |
|---|---|
| Description | Measure through JTAG where the firmware spends its time: a quarter in the function busy |
| Category | timing |
| Fixture ID | FIXTURE-018 |
| Fixture mode | mock |
| Result | PASS |
| Log, JSON | [Log](20261230-072718-CT-all-PROFILE-all/run-001-test-CT-JTAG-PROFILE-001.log), [JSON](20261230-072718-CT-all-PROFILE-all/run-001-test-CT-JTAG-PROFILE-001.json) |

| Measurement | Last run | Lowest | Highest |
|---|---:|---:|---:|
| samples | 100 | 100 | 100 |
| busy_percent | 25 | 25 | 25 |
