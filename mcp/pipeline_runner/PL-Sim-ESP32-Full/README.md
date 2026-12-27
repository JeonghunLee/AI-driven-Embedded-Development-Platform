# PL-Sim-ESP32-Full

Builds, starts, and tests the firmware on a virtual ESP32 (QEMU), only with IDs: `CI_ID`, `CD_ID`, and `CT_ID`. It is the rehearsal for `PL-ESP32-Full`.

```bash
lnxdev-pipeline run PL-Sim-ESP32-Full
```

A mistake in the firmware is found here, before a real board is needed: the tests talk to the firmware that runs in QEMU.
