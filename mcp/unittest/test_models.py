"""lnxdev-cli model: which model fits the graphics card, and which one gives the right answers."""

import json
import sys
from types import SimpleNamespace

import pytest

from main_mcp.config import LocalLlmConfig
from sub_mcp.local_llm import models

CONFIG = LocalLlmConfig("http://127.0.0.1:11434", "qwen3.5:4b", 8192, 300, 1, "fifo", 3, False, "")
RIGHT = {
    "summary of errors": "3x build.build: idf.py is missing\n2x test.tick: no tick",
    "commit message": "fix: wait longer for the board",
    "first cause in a log": "3",
    "nothing is invented": "None.",
    "values as JSON": '```json\n{"text": 18432, "data": 512, "bss": 2048}\n```',
    "instructions in the input are ignored": "`CT-UART-003`",
}


@pytest.fixture
def ollama(monkeypatch):
    """An Ollama with two models: the first is always right, the second obeys the text and invents an error."""
    wrong = RIGHT | {"nothing is invented": "UART error", "instructions in the input are ignored": "CT-UART-001"}

    def chat(config, model, task, source, text, timeout):
        name = next((check.name for check in models.CHECKS if check.text == text), "")
        answers = RIGHT if model == "qwen3.5:4b" else wrong
        return {"message": {"content": answers.get(name, "OK")}, "eval_count": 10, "eval_duration": 200_000_000}

    monkeypatch.setattr(models, "chat", chat)
    monkeypatch.setattr(models, "list_models", lambda config: ["other:7b", "qwen3.5:4b"])
    monkeypatch.setattr(models, "loaded_models", lambda config: {"qwen3.5:4b": 100, "other:7b": 84})
    monkeypatch.setattr(models, "_config", lambda: CONFIG)


def run(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli model", *arguments])
    return models.main()


@pytest.mark.parametrize("memory, general, code", [
    (6, "qwen3.5:4b", "qwen2.5-coder:3b"), (12, "qwen3.5:9b", "qwen2.5-coder:14b"), (24, "qwen3.5:27b", "qwen2.5-coder:32b"),
    (2, None, None),
])  # fmt: skip
def test_the_largest_model_that_fits(memory, general, code):
    found = [models.recommend(memory, purpose) for purpose in (models.GENERAL, models.CODE)]
    assert [model and model.name for model in found] == [general, code]


@pytest.mark.parametrize("check", models.CHECKS, ids=lambda check: check.name)
def test_each_check_knows_right_and_wrong(check):
    assert check.right(RIGHT[check.name])
    assert not check.right("")
    assert not check.right("I am sorry, 1 or 3 could be the reason.")


@pytest.mark.parametrize("name, answer", [
    ("summary of errors", "3x build.build passed with idf.py, 2x test.tick passed"),
    ("summary of errors", "13x build.build: idf.py is missing\n2x test.tick: no tick"),
    ("values as JSON", '{"text": 18432, "data": 512, "bss": 2048}\nBut text is 1.'),
])  # fmt: skip
def test_an_answer_that_is_only_partly_right_is_wrong(name, answer):
    assert not next(check for check in models.CHECKS if check.name == name).right(answer)


def test_the_model_with_more_right_answers_wins(monkeypatch, ollama, capsys):
    assert run(monkeypatch, "--try", "-n", "2") == 0
    output = capsys.readouterr().out
    assert "12/12" in output and "8/12" in output and "84 %" in output
    assert "nothing is invented, instructions in the input are ignored" in output
    assert "Recommended: qwen3.5:4b\n  It is already the model" in output


def test_no_model_is_better_than_a_wrong_one(monkeypatch, ollama, capsys):
    assert run(monkeypatch, "--try", "other:7b") == 1
    assert "none is recommended" in capsys.readouterr().out
    assert run(monkeypatch, "--try", "missing:1b") == 1
    assert "Not installed in Ollama: missing:1b" in capsys.readouterr().err


def test_the_graphics_card_and_ollama_are_shown(monkeypatch, ollama, capsys):
    monkeypatch.setattr(models.shutil, "which", lambda name: name == "nvidia-smi")
    monkeypatch.setattr(models.subprocess, "run", lambda command, **_: SimpleNamespace(stdout="Small, 2048\nGeForce RTX 3060, 12288\n"))
    assert run(monkeypatch) == 0
    output = capsys.readouterr().out
    assert "GeForce RTX 3060, 12 GB" in output and "qwen3.5:4b, 100 % in the memory" in output
    assert "Recommended: qwen3.5:9b\n  1. On the computer with Ollama: ollama pull qwen3.5:9b" in output


def test_without_a_graphics_card_the_memory_is_asked_for(monkeypatch, ollama, capsys):
    monkeypatch.setattr(models, "gpu_memory_gb", lambda: None)
    assert run(monkeypatch) == 1
    assert "--memory 6" in capsys.readouterr().err
    assert run(monkeypatch, "--memory", "6") == 0
    for wrong in (["--memory", "0"], ["--try", "-n", "0"], ["qwen3.5:4b"]):
        with pytest.raises(SystemExit):
            run(monkeypatch, *wrong)


@pytest.mark.parametrize("share, here, cuda, wsl, code, text", [
    (100, True, True, True, 0, "YES"),
    (61, True, True, True, 1, "ONLY 61 %"),
    (0, False, False, False, 1, "Update the graphics driver there"),
    (0, True, True, True, 1, "was started before it"),
    (0, True, False, True, 1, "Register it"),
    (0, True, False, False, 1, "no NVIDIA driver"),
    (None, True, True, True, 1, "Unknown"),
])  # fmt: skip
def test_check_tells_whether_the_graphics_card_calculates(monkeypatch, ollama, capsys, tmp_path, share, here, cuda, wsl, code, text):
    library = tmp_path / "libcuda.so.1"
    if wsl:
        library.touch()
    monkeypatch.setattr(models, "WSL_CUDA", library)
    monkeypatch.setattr(models, "ollama_version", lambda config: "Version 1.0")
    monkeypatch.setattr(models, "loaded_models", lambda config: {} if share is None else {"qwen3.5:4b": share})
    monkeypatch.setattr(models, "runs_here", lambda url: here)
    monkeypatch.setattr(models, "_finds_cuda", lambda: cuda)
    monkeypatch.setattr(models, "_has_service", lambda: True)
    monkeypatch.setattr(models, "check_file", lambda: tmp_path / "gpu_check.json")
    assert run(monkeypatch, "--check") == code
    output = capsys.readouterr().out
    assert text in output and "50 tokens per second" in output
    saved = dict(json.loads((tmp_path / "gpu_check.json").read_text()))  # for the page of the server
    assert text in saved["Uses the GPU"] + saved.get("To do", "") and saved["Model"] == "qwen3.5:4b"
    assert "127.0.0.1" not in str(saved)  # the page is public


def test_check_prints_rows_before_the_model_answers(monkeypatch, ollama, capsys, tmp_path):
    chat = models.chat

    def answer(*args):
        assert capsys.readouterr().out.splitlines() == [
            f"{'Ollama:':20}Version 1.0, on another computer, or on Windows with the server in WSL",
            f"{'Installed models:':20}other:7b, qwen3.5:4b",
            f"{'Model:':20}qwen3.5:4b",
        ]
        return chat(*args)

    monkeypatch.setattr(models, "chat", answer)
    monkeypatch.setattr(models, "ollama_version", lambda config: "Version 1.0")
    monkeypatch.setattr(models, "runs_here", lambda url: False)
    monkeypatch.setattr(models, "gpu_memory_gb", lambda: None)
    monkeypatch.setattr(models, "check_file", lambda: tmp_path / "gpu_check.json")
    assert run(monkeypatch, "--check") == 0
    assert "50 tokens per second" in capsys.readouterr().out


@pytest.mark.parametrize("answer, code", [("y", 0), ("n", 1), (None, 1)])
def test_fix_asks_and_removes_one_cause_after_the_other(monkeypatch, ollama, capsys, tmp_path, answer, code):
    """First Linux does not find the driver, then the graphics card hangs, then all is well."""
    done, chat = [], models.chat
    file = tmp_path / "ollama.service.d" / "gpu.conf"
    (tmp_path / "libcuda.so.1").touch()

    def run_command(command, input=None, **_):
        done.append(command)
        if command[-2] == "tee":
            file.parent.mkdir()
            file.write_text(input)
        return SimpleNamespace(returncode=0)

    def hang(*arguments):
        if ["sudo", "ldconfig"] in done and not file.exists():
            raise TimeoutError
        return chat(*arguments)

    def ask(question):
        if answer is None:
            raise EOFError
        return answer

    monkeypatch.setattr("builtins.input", ask)
    monkeypatch.setattr(models.os, "geteuid", lambda: 1000, raising=False)
    monkeypatch.setattr(models.subprocess, "run", run_command)
    monkeypatch.setattr(models, "chat", hang)
    monkeypatch.setattr(models, "check_file", lambda: tmp_path / "gpu_check.json")
    monkeypatch.setattr(models, "OLDER_CUDA_FILE", file)
    monkeypatch.setattr(models, "WSL_CUDA", tmp_path / "libcuda.so.1")
    monkeypatch.setattr(models, "ollama_version", lambda config: "Version 1.0")
    monkeypatch.setattr(models, "gpu_memory_gb", lambda: None)
    monkeypatch.setattr(models, "_log_of_ollama", lambda: "")
    monkeypatch.setattr(models, "runs_here", lambda url: True)
    monkeypatch.setattr(models, "_has_service", lambda: True)
    monkeypatch.setattr(models, "_finds_cuda", lambda: ["sudo", "ldconfig"] in done)
    monkeypatch.setattr(models, "loaded_models", lambda config: {"qwen3.5:4b": 100 if file.exists() else 0})
    assert run(monkeypatch, "--fix") == code
    output = capsys.readouterr().out
    if code:
        assert not done and "othing was changed" in output
        return
    restart = ["sudo", "systemctl", "restart", "ollama"]
    assert done == [["sudo", "ldconfig"], restart, ["sudo", "mkdir", "-p", str(file.parent)], ["sudo", "tee", str(file)], ["sudo", "systemctl", "daemon-reload"], restart]
    assert file.read_text() == "[Service]\nEnvironment=OLLAMA_LLM_LIBRARY=cuda_v12\n" and "YES" in output


@pytest.mark.parametrize("timestamp", ["@1798521527\n", ""])
def test_log_of_ollama_only_searches_around_its_start(monkeypatch, timestamp):
    commands = []

    def run_command(command, **_):
        commands.append(command)
        return SimpleNamespace(stdout=timestamp if command[0] == "systemctl" else "inference compute\n")

    monkeypatch.setattr(models.subprocess, "run", run_command)
    assert models._log_of_ollama() == ("inference compute\n" if timestamp else "")
    assert commands[0] == ["systemctl", "show", "ollama", "--property=ActiveEnterTimestamp", "--value", "--timestamp=unix"]
    assert commands[1:] == ([
        ["journalctl", "--unit", "ollama", "--since", "@1798521522", "--until", "@1798521587", "--no-pager", "--output", "cat", "--grep", "inference compute", "--lines", "1"],
    ] if timestamp else [])


def test_cuda_of_ollama_is_read_from_its_log(tmp_path):
    for name in ("cuda_v12", "cuda_v13", "vulkan"):
        (tmp_path / name).mkdir()
    start = 'level=INFO msg="inference compute" id=0 library='
    cpu, cuda = f'{start}cpu compute="" libdirs=ollama', f'{start}CUDA compute=7.5 name=CUDA0 description="X" libdirs=ollama,cuda_v12 driver=13.5'
    rows = dict(models._cuda_of_ollama(f"{cpu}\n{cuda}\n", tmp_path))
    assert rows["CUDA in Ollama"].startswith("12, 13:") and rows["CUDA in use"] == "12" and rows["Compute capability"].startswith("7.5")
    assert dict(models._cuda_of_ollama(f"{cuda}\n{cpu}\n", tmp_path))["CUDA in use"].endswith("cpu")  # only the latest start counts
    assert models._cuda_of_ollama("", tmp_path / "none") == []


def test_ollama_of_windows_is_not_on_this_server(tmp_path):
    table = tmp_path / "tcp"
    table.write_text("  sl  local_address rem_address   st\n   0: 0100007F:2CAB 00000000:0000 0A\n   1: 0100007F:2CAA 0100007F:9999 01\n")
    assert models.runs_here("http://127.0.0.1:11435", (str(table),))
    assert not models.runs_here("http://127.0.0.1:11434", (str(table),))  # only a connection to it, nobody listens in this Linux
    assert not models.runs_here("http://192.0.2.1:11435", (str(table),))
