---
name: use-reference
description: "How to use and add designs of other companies in target_reference, such as the boards of TI and Espressif. Use it to compare a design, or to start an own board from one."
---

# Use a Reference Board

- **Get those of TI and Espressif:** `lnxdev-cli install boards`. It needs KiCad and `copper`: `lnxdev-cli install copper`. The list is in `README.md`.
- **Start an own board:** copy the files into `target_projects/<PROJECT>/`, change only the copy, and give it a new `HW_ID` in `mcp/pipeline_runner/hw_ids.toml`.
- **Add another one:** put the files as they are into `target_reference/<BOARD>/` on the server, with a `SOURCE.txt`: address, version, and date.

Rules:

- Read only: never change a file here.
- Never put these files into Git, an issue, or a published result: they belong to the companies.
- Name the source of each value that you take over.
