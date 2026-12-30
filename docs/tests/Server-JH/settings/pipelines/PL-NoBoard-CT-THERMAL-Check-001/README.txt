# PL-NoBoard-CT-THERMAL-Check-001

Checks the temperatures of a circuit board, with images of an imitated camera.

Ask the AI agent to run `PL-NoBoard-CT-THERMAL-Check-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-NoBoard-CT-THERMAL-Check-001
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `image` | The camera gives a useful image | `CT-THERMAL-001` |
| `parts` | Each part, and places that are too warm | `CT-THERMAL-002`, `CT-THERMAL-003` |
| `warm-up` | What warms up, and how warm it will become | `CT-THERMAL-004`, `CT-THERMAL-005` |
