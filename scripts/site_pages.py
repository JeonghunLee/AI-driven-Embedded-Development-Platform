"""Hook of MkDocs: pages without empty space, IDs in one line, and old addresses that still work.

A page has the name of its title, so a new title gives a new address. At the old one, a small page leads to the new one: links from a
blog, an issue, or a bookmark still work.
"""

import json
import re
from pathlib import Path

PAGES = {  # old name, and new name, below docs/ and without its ending
    "mcp-server": "linux-server-setup",
    "setup-linux-server": "linux-server-setup",
    "install-tools": "tool-installation",
    "agent-setup": "ai-agent-setup",
    "setup-ai-agents": "ai-agent-setup",
    "github-setup": "github-docker-setup",
    "setup-github": "github-docker-setup",
    "workspace": "environment-verification",
    "check-workspace": "environment-verification",
    "ssh-keys": "linux-server-setup",
    "vscode-debug": "vs-code-debugging",
    "debug-in-vs-code": "vs-code-debugging",
    "ids": "id-structure",
    "pytest_framework": "pytest-framework",
    "target-board": "target-boards",
    "pipeline/ci": "pipeline/ci-cd-ct",
    "pipeline/cd": "pipeline/ci-cd-ct",
    "pipeline/ct": "pipeline/ci-cd-ct",
    "tools/pipeline": "tools/pipeline-runner",
    "tools/issue-labels": "tools/github-issue-driven-workflow",
    "tools/repeat-tests": "tools/github-issue-driven-workflow",
    "tools/queue": "tools/queue-management",
    "tools/github-mcp": "tools/sub-mcp",
    "tools/docker-mcp": "tools/sub-mcp",
    "tools/serial-and-gdb": "development/serial-gdb-crash",
    "tools/crash-analysis": "development/serial-gdb-crash",
    "tools/ids": "tools/mcp-id-channel-management",
    "tools/ids-in-the-mcp": "tools/mcp-id-channel-management",
    "test-framework/profiler": "test-framework/profilers",
    "test-framework/test-interface": "test-framework/test-interfaces",
    "tests/pytest-results": "tests/ct-results",
    "tests/remote-server": "tests/all-servers",
    "tests/ai-logs": "tests/index",
    "code-modification": "host-and-target-management",
    "code-modification/bug": "code-modification/bug-management",
    "code-modification/patch": "code-modification/patch-management",
    "code-modification/approval": "code-modification/patch-management",
    "code-modification/approval-verification": "code-modification/patch-management",
    "code-modification/patch-verification": "code-modification/patch-management",
    "code-modification/source-changes": "code-modification/patch-management",
    "hardware/schematic": "hardware/schematic-erc",
    "hardware/layout": "hardware/pcb-layout-drc",
    "hardware/simulation": "hardware/circuit-simulation",
    "hardware/rtl": "hardware/rtl-verification",
    "hardware/waveform": "hardware/signal-waveform-analysis",
    "hardware/waveform-analysis": "hardware/signal-waveform-analysis",
    "hardware/board": "hardware/board-inspection",
    "hardware/order-and-finished-board": "hardware/board-inspection",
    "analysis/firmware": "analysis/firmware-analysis",
    "analysis/performance": "analysis/performance-analysis",
    "analysis/network": "analysis/network-analysis",
    "analysis/hardware": "analysis/hardware-analysis",
    "specification/cli": "specification/cli-commands",
    "specification/issue-forms": "specification/github-issue-forms",
    "specification/result-format": "specification/result-data-format",
    "development/status": "development/implementation-status",
    "development/roadmap": "development/development-roadmap",
}  # fmt: skip
_SERVER = {
    "vs-code-tasks": "vs-code-tasks server-tasks run-and-debug tests-in-the-testing-view documentation-tasks development-tasks",
    "ai-agent-setup": "connect-an-agent",
    "tool-installation": "install-tools the-checklist settings-and-devices states-of-the-programs automatic download-by-hand a-way-of-its-own permissions lists-of-packages on-your-pc see-it-as-a-graph",
    "linux-server-setup": "ssh-keys pc-to-server",
    "workspace-structure": "server-to-github",
}  # fmt: skip
_BOARD = {"pcb-layout-drc": "order-the-board order-with-pcbway manufacturers order-from-another-manufacturer"}
MOVED = {  # old pages of which some sections are on another page now
    **dict.fromkeys(("mcp-server", "setup-linux-server", "ssh-keys"), _SERVER),
    **dict.fromkeys(("hardware/board", "hardware/order-and-finished-board"), _BOARD),
}

SECTIONS = {"tools/docker-mcp": "#docker-mcp", "tools/github-mcp": "#github-mcp"}  # old pages that are one section of another page now


def page(old: str, new: str) -> str:
    """Return the page for an old address. It keeps the part after #, which only the browser knows."""
    moved = {section: name for name, sections in MOVED.get(old, {}).items() for section in sections.split()}
    target = new.rsplit("/", 1)[-1]
    start = SECTIONS.get(old, "")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="robots" content="noindex">
<title>This page has moved</title>
<script>
const moved = {json.dumps(moved)};
const section = location.hash.slice(1);
location.replace((moved[section] || "{target}") + ".html" + (section && moved[section] !== section ? "#" + section : "{start}"));
</script>
</head>
<body>This page has moved to <a href="{target}.html">{target}</a>.</body>
</html>
"""


def on_page_content(html: str, **_) -> str:
    """Remove the empty lines that <br/> makes above and below a heading, and keep an ID such as DV-DRC-001 in one line: less scrolling."""
    html = re.sub(r"(</h[1-6]>)(?:\s*<p><br\s*/?></p>)+", r"\1", html)
    html = re.sub(r"(?:<p><br\s*/?></p>\s*)+(?=<h[1-6])", "", html)
    return re.sub(r"<code>(?=[A-Z]{2,7}-[\w*-]{1,20}</code>)", '<code class="id">', html)


def on_post_build(config, **_) -> None:
    for old, new in PAGES.items():
        path = Path(config["site_dir"]) / f"{old}.html"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(page(old, new), encoding="utf-8")
