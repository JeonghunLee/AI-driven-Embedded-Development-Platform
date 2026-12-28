"""lnxdev-cli model: which model fits the graphics card, and which one gives the right answers."""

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
