# PL-Server-Check-001

Looks at the server and changes nothing: which programs are installed, and whether the Main MCP answers. A program that
is missing is only a warning, with what needs it, because not every server needs all of them.

Ask the AI agent to run `PL-Server-Check-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-Server-Check-001
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `python` | The Pytest of the server starts, and shows its version | - |
| `main-mcp` | The Main MCP answers | - |
| `board` | Programs for real and virtual boards | - |
| `profilers` | Programs that measure | - |
| `reports` | Programs for reports and results | - |
| `instruments` | Programs for instruments | - |
