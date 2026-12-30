"""Check the waiting message on a terminal and on redirected stderr."""

import os
import re
import sys
from contextlib import nullcontext
from io import StringIO
from threading import Event

import pytest

from main_mcp.waiting import waiting


class Stderr(StringIO):
    def __init__(self, terminal: bool):
        super().__init__()
        self.terminal = terminal
        self.written = Event()

    def isatty(self) -> bool:
        return self.terminal

    def flush(self) -> None:
        super().flush()
        self.written.set()


def test_fast_block_writes_nothing(capsys):
    with waiting("Ollama"):
        pass
    assert capsys.readouterr() == ("", "")


def test_slow_block_writes_one_line_to_stderr(monkeypatch, capsys):
    stderr = Stderr(terminal=False)
    monkeypatch.setattr(sys, "stderr", stderr)
    with waiting("Ollama", after=0.01):
        assert stderr.written.wait(2)
    assert re.fullmatch(r"waiting for Ollama, \d+ s\n", stderr.getvalue())
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("error", [None, RuntimeError, KeyboardInterrupt])
def test_terminal_line_is_removed(monkeypatch, error):
    stderr = Stderr(terminal=True)
    monkeypatch.setattr(sys, "stderr", stderr)
    outcome = pytest.raises(error) if error else nullcontext()
    with outcome, waiting("Ollama", after=0.01):
        assert stderr.written.wait(2)
        if error:
            raise error
    assert re.fullmatch(r"(?:waiting for Ollama, \d+ s\r)+\r\x1b\[2K", stderr.getvalue())


def test_terminal_line_leaves_the_last_column_free(monkeypatch):
    stderr = Stderr(terminal=True)
    monkeypatch.setattr(sys, "stderr", stderr)
    monkeypatch.setattr("main_mcp.waiting.shutil.get_terminal_size", lambda: os.terminal_size((20, 24)))
    with waiting("Ollama", after=0.01):
        assert stderr.written.wait(2)
    assert re.fullmatch(r"(?:waiting for Ollama,\r)+\r\x1b\[2K", stderr.getvalue())
