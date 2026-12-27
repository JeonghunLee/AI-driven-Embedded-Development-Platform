# PL-Mock-Tests

Runs many CT_IDs in a fixed order, without hardware: the connections, then the instruments, then the board.
A step that fails ends the run, because the steps after it need what it has tested.

```bash
lnxdev-pipeline run PL-Mock-Tests              # once
lnxdev-pipeline run PL-Mock-Tests --publish    # and show the result on the site
```
