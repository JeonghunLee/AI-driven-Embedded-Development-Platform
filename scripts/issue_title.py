"""Print a short title and labels for an issue of the form "Test Request" or "Pipeline Request": the title says what to run, the labels how.

    [TEST-REQUEST] CT-UART-001: fails sometimes
    id:CT-UART-001,mode:mock,repeat:10,interval:5,server:Server-JH

    [PIPELINE-REQUEST] hello
    pipeline:hello,repeat:10,server:Server-JH

.github/workflows/issue_title.yml runs it. Anyone can write an issue, so only the choices of the form are taken over.
"""

import os
import re
from pathlib import Path

FORMS = Path(__file__).resolve().parents[1] / ".github" / "ISSUE_TEMPLATE"
TEST, PIPELINE = "[TEST-REQUEST]", "[PIPELINE-REQUEST]"  # an issue asks for a test or for a pipeline, never for both
FORM_OF = {TEST: FORMS / "test_request.yml", PIPELINE: FORMS / "pipeline_request.yml"}
QUESTIONS = {TEST: ("Test ID", "Fixture Mode"), PIPELINE: ("Pipeline ID",)}
COMMON = ("Server", "Number of runs", "Pause between runs (seconds)")
ANY_SERVER = "Any server"
ALL_TESTS = "All tests"


def choices(form: str, question: str) -> list[str]:
    entry = re.search(rf"^      label: {re.escape(question)}\n(.*?)(?=^  - type:|\Z)", form, re.MULTILINE | re.DOTALL)
    return re.findall(r"^        - (.+)$", entry[1], re.MULTILINE) if entry else []


def describe(title: str, body: str) -> tuple[str, list[str]]:
    """Return the title and the labels, or nothing if the issue was not written with the form.

    The labels start nothing: the issue runner needs test:repeat, which only a maintainer adds.
    """
    prefix = PIPELINE if title.startswith(PIPELINE) else TEST
    form, values = FORM_OF[prefix].read_text(encoding="utf-8"), []
    for question in (*COMMON, *QUESTIONS[prefix]):
        answer = re.search(rf"^### {re.escape(question)}\s*\n+(.+)$", body.replace("\r\n", "\n"), re.MULTILINE)
        if not answer or answer[1].strip() not in choices(form, question):
            return "", []
        values.append(answer[1].strip())
    server, runs, pause, name, *mode = values
    if prefix == PIPELINE:
        labels = [f"pipeline:{name}"]
    else:
        labels = [f"id:{name}" if name != ALL_TESTS else "id:CT-*", f"mode:{mode[0]}"]
        name = name if name != ALL_TESTS else "all tests"
    labels += [f"repeat:{runs}"] + ([f"interval:{pause}"] if pause != "0" else [])
    labels += [f"server:{server}"] if server != ANY_SERVER else []
    own = " ".join(title.removeprefix(prefix).split())
    return (f"{prefix} {name}" + (f": {own}" if own else ""))[:250], labels


if __name__ == "__main__":
    new_title, new_labels = describe(os.environ["TITLE"], os.environ["BODY"])
    print(new_title, ",".join(new_labels), sep="\n")
