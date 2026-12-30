"""The log of requests to an AI: what is recorded, and what may leave the server."""

import json
import sys
from pathlib import Path

import pytest

from main_mcp.config import DbBranchConfig, ToolError
from pipeline_runner import db_branch
from sub_mcp.local_llm import ai_log
from sub_mcp.local_llm.local_llm import InputTooLong

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))
import add_results  # noqa: E402

JOB = {"id": "20260101-100000-PL-Sim_1-CI-CD-CT-MULTI-Hello-001", "who": "codex", "what": "Run pipeline PL-Sim_1-CI-CD-CT-MULTI-Hello-001"}


@pytest.fixture
def server(tmp_path, monkeypatch):
    config = tmp_path / "target_boards.toml"
    config.write_text(f'lock_dir = "{tmp_path}"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))


def record(prompt="Task: Group these errors\n\nInput (problems, lines 1-1):\nE x", answer="one error", private=False, **more):
    with ai_log.recorded(JOB, "small", "You do one task.", prompt, "problems, lines 1-1", private) as reply:
        reply |= {"message": {"content": answer}, "prompt_eval_count": 12, "eval_count": 3, "done_reason": "stop"} | more
    return ai_log.entries(1)[0]


def test_the_whole_request_is_recorded(server):
    entry = record()
    assert entry["prompt"].endswith("E x") and entry["answer"] == "one error" and entry["system"] == "You do one task."
    assert (entry["agent"], entry["who"], entry["run_id"], entry["result"]) == ("local-llm", "codex", JOB["id"], "answered")
    assert (entry["input_tokens"], entry["output_tokens"]) == (12, 3) and ai_log.ENTRY_ID.fullmatch(entry["id"])
    assert record(done_reason="length")["result"] == "cut off"


def test_a_request_that_fails_is_recorded_too(server):
    with pytest.raises(ToolError), ai_log.recorded(JOB, "small", "", "Task: x", "text", False):
        raise ToolError("Ollama returned an error")
    assert ai_log.entries(5)[0]["result"] == "ToolError: Ollama returned an error"


def test_the_answer_comes_although_the_log_cannot_be_written(server, monkeypatch, capsys):
    monkeypatch.setattr(ai_log, "write", lambda entry: (_ for _ in ()).throw(OSError("disk full")))
    with ai_log.recorded(JOB, "small", "", "Task: x", "text", False) as reply:
        reply |= {"message": {"content": "fine"}}
    assert "disk full" in capsys.readouterr().err


@pytest.mark.parametrize("secret", [
    "password = hunter2abc", 'psk="my wifi key"', "API_KEY: abcdef123", "ghp_abcdefghijklmnopqrstuvwxyz012345", "github_pat_11AAAAAAA0abcdefghij",
    "Authorization: Bearer abcdef1234567", "ASIA" + "ABCDEFGHIJKLMNOP", "https://me:hunter2abc@example.com/x", "WIFI_PASSWORD=hunter2abc", "tool --password hunter2abc", '{"token": "abcdef123"}',
    "someone@example.com", "192.168.0.17", "a0:b1:c2:d3:e4:f5", 'ssid: "HomeNet"', "serial_number = 12345SN", "-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNz\n-----END OPENSSH PRIVATE KEY-----",
])  # fmt: skip
def test_secrets_stay_on_the_server(server, secret):
    data, text = ai_log.public_entry(record(f"Task: read\n\nInput (log):\n{secret}", f"I saw {secret}"), True)
    for word in ("hunter2abc", "my wifi key", "abcdef123", "ghp_abc", "github_pat_11", "someone@", "192.168.0.17", "a0:b1", "HomeNet", "12345SN", "b3BlbnNz"):
        assert word not in text and word not in json.dumps(data)
    assert "Task: read" in text and "===== Answer =====" in text


def test_a_password_is_not_even_stored(server):
    record("Task: read\n\nInput (log):\npassword = hunter2abc", "the password: hunter2abc")
    assert "hunter2abc" not in "".join(path.read_text() for path in ai_log.folder().iterdir()) and "<hidden>" in ai_log.entries(1)[0]["answer"]


def test_source_stays_on_the_server(server):
    data, text = ai_log.public_entry(record("Task: Write the commit message\n\nInput (secret_file.c, lines 1-2):\n+int x;\n+int y;", "feat: x", private=True), True)
    assert "int x" not in text and "secret_file" not in text + json.dumps(data)
    assert "Task: Write the commit message" in text and "2 lines of source, only on the server" in text
    assert "feat: x" not in text and "1 lines, only on the server" in text  # the answer can quote the source


def test_without_details_only_numbers(server):
    data, text = ai_log.public_entry(record(), False)
    assert text == "" and not {"what", "source", "prompt", "answer"} & data.keys() and data["output_tokens"] == 3


def test_add_a_review_by_codex(server, tmp_path, monkeypatch, capsys):
    (tmp_path / "p.md").write_text("Review this")
    (tmp_path / "a.md").write_text("No defect")
    arguments = ["ai-log", "--add", "codex", "--model", "gpt-6-luna", "--what", "Review", "--prompt", str(tmp_path / "p.md"), "--answer", str(tmp_path / "a.md"), "--seconds", "60"]
    monkeypatch.setattr(sys, "argv", arguments)
    assert ai_log.main() == 0
    name = capsys.readouterr().out.strip()
    monkeypatch.setattr(sys, "argv", ["ai-log", name])
    assert ai_log.main() == 0 and "Review this" in (shown := capsys.readouterr().out) and "No defect" in shown
    monkeypatch.setattr(sys, "argv", ["ai-log"])
    assert ai_log.main() == 0 and "gpt-6-luna" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["ai-log", "20260101-000000-codex-000000"])
    assert ai_log.main() == 1


def test_from_the_branch_to_the_page(server, tmp_path):
    entry = record()
    settings = DbBranchConfig("owner/name", "Server-A", "", True)
    db_branch._add_ai_logs(tmp_path / "branch", settings)
    folder = tmp_path / "branch" / "docs/tests/Server-A/ai-logs"
    saved = json.loads((folder / f"{entry['id']}.json").read_text())
    assert "one error" in (folder / saved["log"]).read_text()
    (folder / saved["log"]).write_text("not again")
    db_branch._add_ai_logs(tmp_path / "branch", settings)  # the next result
    assert (folder / saved["log"]).read_text() == "not again"
    job = {"run_id": JOB["id"], "server": "Server-A", "last_run": []}
    add_results.add_requests([job, other := {"run_id": "20260101-110000-CT-A-001", "server": "Server-A"}], [saved])
    assert job["requests"] == [saved] and "requests" not in other
    log = f"[Log](../Server-A/ai-logs/{entry['id']}.log)"
    read = saved | {"source": "~/workspace/result/BD-A/20260101-110000-CT-A-001/run-002-log-uart.log, lines 1-9"}
    page = ["# x", "", "### Run Logs", "", "| Of | Run | Log |", "|---|---|---|", "| uart | run-002 | [Log](a.log) |", "", "## CT"]
    assert add_results.with_requests(page, [read]) == [*page[:7], f"| Local LLM, uart | run-002 | {log} |", *page[7:]]
    assert add_results.with_requests(["# x"], [saved])[-1] == f"| Local LLM | - | {log} |" and add_results.with_requests(page, []) == page
    [row] = add_results.ai_rows([saved | {"source": "/run-001-![x](a)`b`.log"}])
    assert "![x](" not in row and "`b`" not in row  # the name of a file is never a picture or a link


def test_only_the_logs_of_a_job_are_published(server, tmp_path):
    """A log that was read belongs to the job in its path. An analysis by Codex and work on the source stay on the server."""
    run, own = "20260101-120000-CT-UART-002", {"id": "20260101-130000-local-llm-0a1b2c", "who": "codex", "what": "Read"}
    for job, source, private in ((own, f"~/workspace/result/BD-A/{run}/run-001-test.log, lines 1-9", False), (own, "", False), (JOB, "diff", True)):
        with ai_log.recorded(job, "small", "", "Task: x", source, private):
            pass
    ai_log.write({"agent": "codex", "model": "m", "run_id": "", "who": "codex", "what": "Analysis", "source": "", "started": "2026-01-01T12:00:00+00:00", "seconds": None, "result": "answered", "private": False, "system": "", "prompt": "p", "answer": "a"})
    assert sorted(ai_log.result_of(entry) for entry in ai_log.entries(9)) == ["", "", "", run]
    db_branch._add_ai_logs(tmp_path / "branch", DbBranchConfig("owner/name", "Server-A", "", True))
    [file] = (tmp_path / "branch/docs/tests/Server-A/ai-logs").glob("*.json")
    assert json.loads(file.read_text())["run_id"] == run
    design = {"run_id": "20260101-120000-DV-RTL-001", "server": "s"}
    add_results.add_requests([design], [{"source": "~/workspace/result/BD-FPGA/hw/HW-RTL-PWM-001/20260101-120000-DV-RTL-001/run-001-check.log"}])
    assert design["requests"]


def test_an_entry_that_the_server_has_removed_leaves_the_branch(server, tmp_path):
    first, second = record(), record()
    settings = DbBranchConfig("owner/name", "Server-A", "", True)
    folder = tmp_path / "branch" / "docs/tests/Server-A/ai-logs"
    folder.mkdir(parents=True)
    (folder / "20200101-000000-local-llm-000000.json").write_text("{}")  # older than the log of the server
    (folder / "20200101-000000-codex-000000.json").write_text("{}")  # an AI agent: never
    (folder / "99991231-000000-codex-000000.json").write_text("{}")
    db_branch._add_ai_logs(tmp_path / "branch", settings)
    ids = {path.stem for path in folder.glob("*.json")}
    assert ids == {"20200101-000000-local-llm-000000", first["id"], second["id"]}
    for path in ai_log.folder().glob("*.jsonl"):
        path.write_text("")
    db_branch._add_ai_logs(tmp_path / "branch", settings)  # an empty log, such as after a new installation, removes nothing
    assert {path.stem for path in folder.glob("*.json")} == ids


def test_a_long_input_is_split_and_no_error(server):
    with pytest.raises(InputTooLong), ai_log.recorded(JOB, "small", "", "Task: x", "text", False):
        raise InputTooLong
    assert ai_log.entries(1)[0]["result"] == "split"
