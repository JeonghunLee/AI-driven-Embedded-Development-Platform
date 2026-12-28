"""Print the VS Code Tasks for the workspace on the server: those of .vscode/tasks.json that begin with "Server: ".

scripts/setup_workspace.sh writes them into .vscode/tasks.json of the workspace. The repository has the only original.
"""

import json
import re
import sys
from pathlib import Path

HEAD = "// Tasks of the development server. The installation writes this file: python scripts/install_server.py <server>\n"


def server_tasks(text: str) -> str:
    data = json.loads(re.sub(r"(?m)^\s*//.*$", "", text))  # VS Code allows comments, JSON does not
    tasks = [task for task in data["tasks"] if task["label"].startswith("Server: ")]
    used = set(re.findall(r"\$\{input:(\w+)\}", json.dumps(tasks)))
    inputs = [entry for entry in data["inputs"] if entry["id"] in used]
    return HEAD + json.dumps({"version": data["version"], "inputs": inputs, "tasks": tasks}, indent=4, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    sys.stdout.write(server_tasks((Path(__file__).parents[1] / ".vscode" / "tasks.json").read_text(encoding="utf-8")))
