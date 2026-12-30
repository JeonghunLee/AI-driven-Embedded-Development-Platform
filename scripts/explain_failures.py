"""Give the errors of failed unit tests to the local LLM of this server, through its queue, and print its summary."""

import sys
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import load_local_llm_config
from sub_mcp.local_llm.local_llm import run_task
from sub_mcp.local_llm.work_queue import ticket

TASK = (
    "This is the output of failed unit tests of pytest. Name each failed test once, one line for each: "
    "test name | file:line | the error in at most 15 words. Copy names and numbers exactly. "
    "Then say in one line which of them seem to have the same cause. No advice."
)
MOST_TEXT = 12000  # what a small model can read at once; the end of the output has all names

log = Path(sys.argv[1])
text = log.read_text(encoding="utf-8", errors="replace")[-MOST_TEXT:]
try:
    config = load_local_llm_config()
    with ticket(config, "unit tests", "Find the errors of the unit tests") as job:
        for answer in run_task(job, config, config.model, TASK, [(log.name, text)], private=True).answers:
            print(answer.answer)
except ToolError as exc:
    sys.exit(f"The local LLM has not answered: {exc}\nThe errors are above.")
