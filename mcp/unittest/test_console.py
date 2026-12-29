"""Log in on a serial console. A class plays the board, with a login as on Linux."""


import pytest
from mcp.server.mcpserver.exceptions import ToolError

from main_mcp import config
from main_mcp.saved_settings import public_toml
from sub_mcp.boards.console import log_in
from sub_mcp.boards.uart import Uart

WORD = "s3cret word"


class Board:
    """Asks for a login, then has a shell. It counts the tries."""

    def __init__(self, password=WORD, state="login"):
        self.waiting, self.line, self.state, self.password, self.tries = bytearray(), b"", state, password, 0
        self.uart = Uart(self._receive, self._send, lambda: None)

    def _receive(self):
        if not self.waiting:
            raise BlockingIOError
        data = bytes(self.waiting)
        del self.waiting[: len(data)]
        return data

    def _send(self, data):
        for byte in data:
            if byte != 10:
                self.line += bytes([byte])
                continue
            line, self.line = self.line.decode(), b""
            if self.state == "login":
                self.waiting += f"{line}\r\n".encode() + (b"board login: " if not line else b"")
                if line:
                    self.state = "password" if self.password else "shell"
                    self.waiting += b"Password: " if self.password else b"# "
            elif self.state == "password":  # nothing is echoed
                self.tries += bool(line)
                self.state = "shell" if line == self.password else "login"
                self.waiting += b"\r\nLast login: Sun Dec 27\r\n# " if self.state == "shell" else b"\r\nLogin incorrect\r\nboard login: "
            else:
                self.waiting += b"\r\n# "


@pytest.fixture
def password_file(tmp_path):
    path = tmp_path / "board.password"
    path.write_text(WORD + "\n")
    path.chmod(0o600)
    return path


@pytest.mark.parametrize("state", ["login", "password", "shell"])
def test_login(password_file, state):
    board = Board(state=state)
    log_in(board.uart, "root", str(password_file))
    assert board.state == "shell" and board.tries == (state != "shell")
    assert WORD not in board.uart.text()
    board.uart.close()


def test_account_without_a_password():
    board = Board(password="")
    log_in(board.uart, "root", "")
    assert board.state == "shell"
    board.uart.close()


def test_wrong_password_is_tried_once(password_file):
    board = Board(password="other")
    with pytest.raises(ToolError, match="refused the login of root") as error:
        log_in(board.uart, "root", str(password_file))
    assert board.tries == 1 and WORD not in str(error.value) and WORD not in board.uart.text()
    with pytest.raises(ToolError, match="Set password_file"):
        log_in(board.uart, "root", "")
    board.uart.close()


def test_file_that_others_can_read(password_file):
    password_file.chmod(0o640)
    board = Board()
    with pytest.raises(ToolError, match="chmod 600") as error:
        log_in(board.uart, "root", str(password_file))
    assert board.tries == 0 and WORD not in str(error.value)
    board.uart.close()


@pytest.mark.parametrize(
    "login, reason",
    [
        ('{ user = "root", password = "x" }', "must look like"),
        ('{ password_file = "/x" }', "must look like"),
        ('{ user = "a; b" }', "name of an account"),
        ('{ user = "root", password_file = "x" }', "absolute path"),
        ('{ user = "root", password_file = "/x" }', ""),
    ],
)
def test_settings(tmp_path, monkeypatch, login, reason):
    path = tmp_path / "target_boards.toml"
    path.write_text(f'[devices.board-l]\nserial = "/dev/ttyUSB9"\nconsole = "linux"\nconsole_login = {login}\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(path))
    if reason:
        with pytest.raises(ToolError, match=reason):
            config.load_config()
    else:
        assert config.load_config().devices["board-l"].console_login["user"] == "root"
        saved = public_toml(path.read_text())
        assert "# private: console_login" in saved and "root" not in saved
