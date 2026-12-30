"""What each AI was asked and what it answered: every request to the local LLM, and those to Codex that lnxdev-cli ai-log adds.

A password or a token is not even stored. The DB Branch can be public, so public_entry also hides what identifies the
server, and the source of a target.
"""

import argparse
import json
import re
import sys
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.secrets import without_private, without_secrets

LOCAL_LLM, CODEX, CLAUDE = "local-llm", "codex", "claude"
FOLDER = "ai-logs"  # in the folder of the Local LLM MCP, one file for each day
RESULT_PATH = re.compile(r"/result/(?:[\w.-]+/)+?(\d{8}-\d{6}-[\w.-]+)/")  # the RUN_ID in the path of a file
ENTRY_ID = re.compile(r"\d{8}-\d{6}-[a-z-]+-[0-9a-f]{6}")
MOST_LINES, MOST_CHARACTERS = 1000, 2000  # of each text on the DB Branch, and of each of its lines


def folder() -> Path:
    from sub_mcp.local_llm.work_queue import Queue

    path = Queue().directory / FOLDER
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def write(entry: dict) -> str:
    """Add an entry to the file of its day, without passwords and tokens, and return its ID."""
    entry = {key: without_secrets(value) if isinstance(value, str) else value for key, value in entry.items()}
    entry = {"id": f"{datetime.fromisoformat(entry['started']):%Y%m%d-%H%M%S}-{entry['agent']}-{uuid.uuid4().hex[:6]}", **entry}
    with (folder() / f"{entry['started'][:10]}.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")  # one write for each line, so requests in parallel do not mix
    return entry["id"]


@contextmanager
def recorded(job: dict, model: str, system: str, prompt: str, source: str, private: bool) -> Iterator[dict]:
    """Record a request to the local LLM, also one that fails. The caller puts the reply of Ollama into the dictionary that it gets."""
    begin, started, reply, result = time.monotonic(), datetime.now().astimezone().isoformat(timespec="seconds"), {}, "answered"
    try:
        yield reply
        if reply.get("done_reason") == "length":
            result = "cut off"
    except BaseException as exc:
        # Too long is no error: ask() halves the input, and asks for each half
        result = "split" if type(exc).__name__ == "InputTooLong" else f"{type(exc).__name__}: {exc}".strip(": ")
        raise
    finally:
        try:
            write({
                "agent": LOCAL_LLM, "model": model, "run_id": job.get("id", ""), "who": job.get("who", ""), "what": job.get("what", ""), "source": source, "started": started,
                "seconds": round(time.monotonic() - begin, 1), "input_tokens": reply.get("prompt_eval_count"), "output_tokens": reply.get("eval_count"), "result": result,
                "private": private, "system": system, "prompt": prompt, "answer": str(reply.get("message", {}).get("content", "")),
            })  # fmt: skip
        except (OSError, ToolError) as exc:
            print(f"The request to the local LLM is not in the AI log: {exc}", file=sys.stderr)  # the answer is more important


def entries(most: int) -> list[dict]:
    """Return the newest entries, the newest first."""
    found = []
    for path in sorted(folder().glob("*.jsonl"), reverse=True):
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            try:
                found.append(json.loads(line))
            except ValueError:
                continue  # the computer has stopped while it was written
        if len(found) >= most:
            break
    return sorted(found, key=lambda entry: entry["started"], reverse=True)[:most]


def hide(text: str) -> str:
    from pipeline_runner.results import redact  # it needs the configuration, and this module is also in the Local LLM MCP

    return redact(without_private(text))  # redact breaks the @ of an address


def _public_text(text: str) -> str:
    lines = [re.sub(r"[^\t\x20-\x7e\xa0-\uffff]", "?", line)[:MOST_CHARACTERS] for line in hide(text).split("\n")]
    if len(lines) > MOST_LINES:
        lines = [*lines[:MOST_LINES], f"... {len(lines) - MOST_LINES} more lines are only on the server"]
    return "\n".join(lines)


def result_of(entry: dict) -> str:
    """Return the RUN_ID of the job whose logs the local LLM has read. It is empty for all other work, such as an analysis by Codex or a change of the source: this stays on the server."""
    if entry["agent"] != LOCAL_LLM or entry["private"]:
        return ""
    if found := RESULT_PATH.search(entry["source"]):
        return found[1]
    return "" if f"-{LOCAL_LLM}-" in entry["run_id"] else entry["run_id"]


def public_entry(entry: dict, details: bool) -> tuple[dict, str]:
    """Return the JSON file and the log of an entry for the DB Branch. The log is empty without details."""
    numbers = ("id", "agent", "model", "run_id", "started", "seconds", "input_tokens", "output_tokens")
    data = {key: entry.get(key) for key in numbers} | {"run_id": result_of(entry)} | {"who": hide(entry["who"]), "result": entry["result"].split(":")[0]}
    if not details:
        return data, ""
    data |= {"what": hide(entry["what"]).split("\n")[0][:200], "source": "" if entry["private"] else hide(entry["source"])}
    prompt = entry["prompt"]
    if entry["private"]:
        task, _, text = prompt.partition("\n\nInput (")
        prompt = f"{task}\n\nInput: {text.count(chr(10))} lines of source, only on the server" if text else task
    answer = entry["answer"] or f"No answer: {entry['result'].split(':')[0]}"
    if entry["private"] and entry["answer"]:  # it can quote the source
        answer = f"{len(entry['answer'].splitlines())} lines, only on the server"
    parts = [("System prompt", entry["system"]), ("Prompt", prompt), ("Answer", answer)]
    head = "".join(f"{key}: {value}\n" for key, value in data.items() if value not in (None, ""))
    return data, head + "".join(f"\n===== {title} =====\n{_public_text(text)}\n" for title, text in parts if text)


def main() -> int:
    """Show the newest entries, or add one of an AI that does not work through this server, such as an analysis by Codex. Changes of the source do not belong here."""
    parser = argparse.ArgumentParser(prog="lnxdev-cli ai-log", description=main.__doc__)
    parser.add_argument("id", nargs="?", help="show this entry with its whole prompt and answer")
    parser.add_argument("-n", "--number", type=int, default=20, help="how many entries to list (default: 20)")
    parser.add_argument("--add", choices=(CODEX, CLAUDE), help="add an entry of this AI")
    parser.add_argument("--model", default="", help="with --add: its model")
    parser.add_argument("--what", default="", help="with --add: the work in a few words")
    parser.add_argument("--prompt", type=Path, help="with --add: the file with the prompt")
    parser.add_argument("--answer", type=Path, help="with --add: the file with the answer")
    parser.add_argument("--seconds", type=float, default=0, help="with --add: how long it took (default: 0, not known)")
    parser.add_argument("--private", action="store_true", help="with --add: the input after the task has source, so it and the answer stay on the server")
    options = parser.parse_args()
    try:
        if options.add:
            if not (options.model and options.what and options.prompt and options.answer):
                parser.error("--add needs --model, --what, --prompt, and --answer")
            answer = options.answer.read_text(encoding="utf-8").strip()
            started = datetime.fromtimestamp(time.time() - options.seconds).astimezone().isoformat(timespec="seconds")
            print(write({
                "agent": options.add, "model": options.model, "run_id": "", "who": options.add, "what": options.what, "source": "", "started": started, "seconds": options.seconds or None,
                "input_tokens": None, "output_tokens": None, "result": "answered" if answer else "no answer", "private": options.private, "system": "",
                "prompt": options.prompt.read_text(encoding="utf-8").strip(), "answer": answer,
            }))  # fmt: skip
            return 0
        if options.id:
            entry = next((entry for entry in entries(sys.maxsize) if entry["id"] == options.id), None)
            if entry is None:
                raise ToolError(f"There is no entry {options.id}. lnxdev-cli ai-log lists them.")
            print("\n\n".join(f"===== {key} =====\n{value}" for key, value in entry.items() if value not in (None, "")))
            return 0
        for entry in entries(options.number):
            print(f"{entry['id']}  {entry['model']:<14}  {entry['result'][:20]:<9}  {entry['seconds'] or 0:>6g} s  {entry['who']}: {' '.join(entry['what'].split())[:90]}")
    except (ToolError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
