"""Answer an issue when the development server cannot do it: before it has seen the request, and when it is off.

    python3 scripts/issue_messages.py received OWNER     # the first answer, for .github/workflows/issue_title.yml
    python3 scripts/issue_messages.py received NONE
    python3 scripts/issue_messages.py invalid
    python3 scripts/issue_messages.py watch              # for .github/workflows/issue_watch.yml

It never repeats the text of an issue, because anyone can write one.
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

REPEAT, RUNNING = "test:start", "test:running"
LIMITS = {REPEAT: timedelta(minutes=25), RUNNING: timedelta(minutes=60)}  # the server looks every 10 minutes
MARK = "<!-- no answer of the server -->"  # finds the own message again; GitHub does not show it

STARTS = """# Received: this request starts by itself

| Item | Value |
|---|---|
| **State** | Waiting for the server, which looks for requests every 10 minutes |
| Next message | The result. If a channel is in use, first a waiting message with the reason and the predicted start. If a cable or a compiler is missing, an error with its name |
| If the server is off | A message here after about 30 to 60 minutes. The request is not lost |
"""
WAITS = """# Received: waiting for a maintainer

| Item | Value |
|---|---|
| **State** | Not started. A maintainer reads the request first |
| Reason | This repository is public, and a request uses a real server |
| It starts | When a maintainer adds the label `test:start` |
"""
INVALID = """# Error: the form is not complete

| Item | Value |
|---|---|
| **State** | **Error**: not started, and it will not start by itself |
| Reason | An answer is missing, or is not one of the choices of the form |
| What to do | Make a new issue with the form, and choose only from its lists. Close this one |
"""
NO_ANSWER = {
    REPEAT: """# Waiting: no server has answered yet

| Item | Value |
|---|---|
| **State** | Waiting since {since} UTC. The request is not lost, and starts when the server is back |
| Possible reasons | The server is off or has no internet, or no server has the name in the label `server:` |
| On the server | `lnxdev-cli status`, and the end of `~/workspace/mcp/main_mcp/issues.log` |
""",
    RUNNING: """# Still running, or the server has stopped

| Item | Value |
|---|---|
| **State** | The label is `test:running` since {since} UTC, without a result |
| Possible reasons | Many or long runs, or the server was switched off during a run |
| On the server | `lnxdev-cli status` shows whether it still runs, and how long it takes |
""",
}


def _time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def message(state: str, events: list[dict], comments: list[dict], now: datetime) -> str:
    """Return what to write into an issue with this label, or "" if the server has answered or there is still time."""
    since = max((_time(event["created_at"]) for event in events if event["event"] == "labeled" and event["label"]["name"] == state), default=None)
    if not since:
        return ""
    later = [comment for comment in comments if _time(comment["updated_at"]) >= since]  # the server changes its waiting message at each look
    if any(MARK in comment["body"] for comment in later):
        return ""  # once is enough
    last = max([since, *(_time(comment["updated_at"]) for comment in later)])
    return f"{NO_ANSWER[state].format(since=f'{since:%Y-%m-%d %H:%M}')}\n{MARK}\n" if now - last > LIMITS[state] else ""


def _api(path: str) -> list[dict]:
    done = subprocess.run(["gh", "api", "--paginate", "--slurp", path], check=True, capture_output=True, text=True, encoding="utf-8")
    return [entry for page in json.loads(done.stdout) for entry in page]


def watch() -> None:
    issues = f"repos/{os.environ['GH_REPO']}/issues"
    for state in LIMITS:
        for issue in _api(f"{issues}?state=open&labels={state}&per_page=100"):
            number = issue["number"]
            text = message(state, _api(f"{issues}/{number}/events?per_page=100"), _api(f"{issues}/{number}/comments?per_page=100"), datetime.now(timezone.utc))
            print(f"#{number} {state}: {'no answer of the server' if text else 'nothing to say'}")
            if text:
                subprocess.run(["gh", "issue", "comment", str(number), "--body-file", "-"], input=text, check=True, text=True, encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["watch"]:
        watch()
    elif sys.argv[1:] == ["invalid"]:
        print(INVALID)
    elif len(sys.argv) == 3 and sys.argv[1] == "received":
        print(STARTS if sys.argv[2] == "OWNER" else WAITS)
    else:
        sys.exit(__doc__)
