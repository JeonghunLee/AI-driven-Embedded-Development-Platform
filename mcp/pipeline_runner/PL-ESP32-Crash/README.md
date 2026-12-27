# PL-ESP32-Crash

Lets the real ESP32 crash and hang on purpose, and checks that it names the cause and starts again.

**It does not write the flash.** The board needs the firmware of the pipeline `PL-ESP32`.

```bash
lnxdev-pipeline run PL-ESP32-Crash --approved
```
