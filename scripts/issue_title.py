"""Print a short title and labels for an issue of the forms "CI/CD", "CT", "PL", "HW", and "PT Request": the title says what to run, the labels how.

    [CT-REQUEST] CT-UART-001: fails sometimes
    CT_ID:CT-UART-001,mode:mock,repeat:10,interval:5,server:Server-JH

    [PL-REQUEST] PL-hello
    PIPELINE_ID:PL-hello,repeat:10,server:Server-JH

    [CI-CD-REQUEST] CI-HELLO-001, CD-HELLO-001: new compiler
    CI_ID:CI-HELLO-001,CD_ID:CD-HELLO-001,repeat:1,server:Server-JH

    [CI-CD-REQUEST] CD-HELLO-001: go back
    CD_ID:CD-HELLO-001,commit:6a48ae7,repeat:1,server:Server-JH

    [HW-REQUEST] BD-Filter, HW-PCB-FILTER-001
    BOARD_ID:BD-Filter,HW_ID:HW-PCB-FILTER-001,repeat:1,server:Server-JH

    [PT-REQUEST] PT-UART-001
    PATCH_ID:PT-UART-001,server:Server-JH

.github/workflows/issue_title.yml runs it. Anyone can write an issue, so only the choices of the form are taken over.
"""

import os
import re
from pathlib import Path

FORMS = Path(__file__).resolve().parents[1] / ".github" / "ISSUE_TEMPLATE"
CI_CD, CT, PIPELINE, HARDWARE, PATCH = "[CI-CD-REQUEST]", "[CT-REQUEST]", "[PL-REQUEST]", "[HW-REQUEST]", "[PT-REQUEST]"  # an issue asks for exactly one of them
FORM_OF = {prefix: FORMS / f"{prefix[1:-1].lower().replace('-', '_')}.yml" for prefix in (CI_CD, CT, PIPELINE, HARDWARE, PATCH)}
QUESTIONS = {CI_CD: ("CI_ID", "CD_ID"), CT: ("CT_ID", "Fixture Mode"), PIPELINE: ("PIPELINE_ID",), HARDWARE: ("BOARD_ID and HW_ID",), PATCH: ()}
NOT_CHOSEN = ("No CI", "No CD")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
RECORD = re.compile(r"(PT|BG)-[A-Z0-9]+-\d{3}")  # only the server knows which ones exist
AS_BEFORE = "As often as before"
COMMON = ("Server", "Number of runs", "Pause between runs (seconds)")
ANY_SERVER = "Any server"
ALL_TESTS = "All tests"
OLD_NAMES = {"CT_ID": "TEST_ID"}  # in issues that were written before the form has changed


def choices(form: str, question: str) -> list[str]:
    entry = re.search(rf"^      label: {re.escape(question)}\n(.*?)(?=^  - type:|\Z)", form, re.MULTILINE | re.DOTALL)
    return re.findall(r"^        - (.+)$", entry[1], re.MULTILINE) if entry else []


def _answer(body: str, question: str) -> str:
    answer = re.search(rf"^### {re.escape(question)}\s*\n+(.+)$", body.replace("\r\n", "\n"), re.MULTILINE)
    return answer[1].strip() if answer else ""


def describe(title: str, body: str) -> tuple[str, list[str]]:
    """Return the title and the labels, or nothing if the issue was not written with the form.

    These labels start nothing: the issue runner needs test:start. The workflow adds it for the owner, otherwise a maintainer does.
    """
    prefix = next((prefix for prefix in FORM_OF if title.startswith(prefix)), CT)
    form, values = FORM_OF[prefix].read_text(encoding="utf-8"), []
    for question in (*COMMON, *QUESTIONS[prefix]):
        values.append(_answer(body, question) or _answer(body, OLD_NAMES.get(question, question)))
        if values[-1] not in choices(form, question):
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
        labels = [f"PIPELINE_ID:{name}"]
    elif prefix == HARDWARE:
        board, _, design = name.partition(", ")
        labels = [f"BOARD_ID:{board}", f"HW_ID:{design}"]
    elif prefix == PATCH:
        if not (record := RECORD.fullmatch(name)):
            return "", []
        labels = [f"{'PATCH_ID' if record[1] == 'PT' else 'BUG_ID'}:{name}"]
    else:
        labels = [f"CT_ID:{name}" if name != ALL_TESTS else "CT_ID:CT-*", f"mode:{mode[0]}"]
        name = name if name != ALL_TESTS else "all tests"
    labels += ([f"repeat:{runs}"] if runs != AS_BEFORE else []) + ([f"interval:{pause}"] if pause != "0" else [])
    labels += [f"server:{server}"] if server != ANY_SERVER else []
    own = " ".join(title.removeprefix(prefix).split())
    while own == name or own.startswith(f"{name}:"):  # somebody has written the ID into the title
        own = own.removeprefix(name).removeprefix(":").strip()
    return (f"{prefix} {name}" + (f": {own}" if own else ""))[:250], labels


if __name__ == "__main__":
    new_title, new_labels = describe(os.environ["TITLE"], os.environ["BODY"])
    print(new_title, ",".join(new_labels), sep="\n")
