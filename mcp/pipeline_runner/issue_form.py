"""Read the forms "CI/CD", "CT", "PL", "HW", and "PT Request": the short title says what to run, the labels how.

scripts/issue_title.py uses it in GitHub Actions, and the issue runner when an issue has no labels. It needs only Python.
"""

import re
from pathlib import Path

CI_CD, CT, PIPELINE, HARDWARE, PATCH = "[CI-CD-REQUEST]", "[CT-REQUEST]", "[PL-REQUEST]", "[HW-REQUEST]", "[PT-REQUEST]"  # an issue asks for exactly one of them
PREFIXES = (CI_CD, CT, PIPELINE, HARDWARE, PATCH)
QUESTIONS = {CI_CD: ("CI_ID", "CD_ID"), CT: ("CT_ID", "Fixture Mode", "BOARD_ID"), PIPELINE: ("PIPELINE_ID", "BOARD_ID"), HARDWARE: ("BOARD_ID and HW_ID",), PATCH: ()}
NOT_CHOSEN = ("No CI", "No CD")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
RECORD = re.compile(r"(PT|BG)-[A-Z0-9]+-\d{3}")  # only the server knows which ones exist
AS_BEFORE = "As often as before"
COMMON = ("Server", "Number of runs", "Pause between runs (seconds)")
ANY_SERVER = "Any server"
ALL_TESTS = "All tests"
OWN_BOARD = "Board of the pipeline"
NO_BOARD = "NoBoard"  # as in main_mcp/board_channels.py, which this file cannot read in GitHub Actions
PLAIN = re.compile(r"[\w .,*()-]{1,80}", re.ASCII)  # an answer that can become a label
OLD_NAMES = {"CT_ID": "TEST_ID"}  # in issues that were written before the form has changed


def choices(form: str, question: str) -> list[str]:
    entry = re.search(rf"^      label: {re.escape(question)}\n(.*?)(?=^  - type:|\Z)", form, re.MULTILINE | re.DOTALL)
    return re.findall(r"^        - (.+)$", entry[1], re.MULTILINE) if entry else []


def _answer(body: str, question: str) -> str:
    answer = re.search(rf"^### {re.escape(question)}\s*\n+(.+)$", body.replace("\r\n", "\n"), re.MULTILINE)
    return answer[1].strip() if answer else ""


def describe(title: str, body: str, forms: Path | None = None) -> tuple[str, list[str]]:
    """Return the title and the labels, or nothing if the issue was not written with the form.

    With the folder of the forms, each answer has to be one of their choices. A server does not have them: it checks
    the labels against its own lists, as it does with labels from GitHub.

    These labels start nothing: the issue runner needs test:start. The workflow adds it for the owner, otherwise a maintainer does.
    """
    prefix = next((prefix for prefix in PREFIXES if title.startswith(prefix)), CT)
    form = (forms / f"{prefix[1:-1].lower().replace('-', '_')}.yml").read_text(encoding="utf-8") if forms else ""
    values = []
    for question in (*COMMON, *QUESTIONS[prefix]):
        if question == "BOARD_ID" and not re.search(r"^### BOARD_ID\s*$", body.replace("\r\n", "\n"), re.MULTILINE):
            values.append(OWN_BOARD if prefix == PIPELINE else NO_BOARD)  # an issue from before 0.26.0, which has no such question
            continue
        values.append(_answer(body, question) or _answer(body, OLD_NAMES.get(question, question)))
        if values[-1] not in choices(form, question) if forms else not PLAIN.fullmatch(values[-1]):
            return "", []
    commit = _answer(body, "Commit") if prefix == CI_CD else ""
    if commit in ("", "_No response_"):  # GitHub writes this for an empty answer
        commit = ""
    elif not COMMIT.fullmatch(commit):
        return "", []
    server, runs, pause, *rest = values
    name, *mode = rest or [_answer(body, "PATCH_ID or BUG_ID")]
    if prefix == CI_CD:
        ids = [answer for answer in values[3:] if answer not in NOT_CHOSEN]
        if not ids or commit and [answer[:3] for answer in ids] != ["CD-"]:  # CI builds the source as it is
            return "", []
        name, labels = ", ".join(ids), [f"{answer[:2]}_ID:{answer}" for answer in ids] + ([f"commit:{commit}"] if commit else [])
    elif prefix == PIPELINE:
        labels = [f"PIPELINE_ID:{name}"] + ([f"BOARD_ID:{mode[0]}"] if mode[0] != OWN_BOARD else [])
    elif prefix == HARDWARE:
        board, _, design = name.partition(", ")
        labels = [f"BOARD_ID:{board}", f"HW_ID:{design}"]
    elif prefix == PATCH:
        if not (record := RECORD.fullmatch(name)):
            return "", []
        labels = [f"{'PATCH_ID' if record[1] == 'PT' else 'BUG_ID'}:{name}"]
    else:
        labels = [f"CT_ID:{name}" if name != ALL_TESTS else "CT_ID:CT-*", f"mode:{mode[0]}", f"BOARD_ID:{mode[1]}"]
        name = name if name != ALL_TESTS else "all tests"
    labels += ([f"repeat:{runs}"] if runs != AS_BEFORE else []) + ([f"interval:{pause}"] if pause != "0" else [])
    labels += [f"server:{server}"] if server != ANY_SERVER else []
    own = " ".join(title.removeprefix(prefix).split())
    while own == name or own.startswith(f"{name}:"):  # somebody has written the ID into the title
        own = own.removeprefix(name).removeprefix(":").strip()
    return (f"{prefix} {name}" + (f": {own}" if own else ""))[:250], labels
