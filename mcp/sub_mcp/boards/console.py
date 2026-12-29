"""Log in on the serial console of a board with Linux. The password is read from a file, and is in no message of this server."""

import os
import re
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from sub_mcp.boards.uart import Uart

LOGIN = rb"(?<!Last )login:\s*$"
PASSWORD = rb"[Pp]assword:\s*$"
SHELL = rb"[#$>]\s*$"
REFUSED = rb"incorrect|[Dd]enied|Authentication failure"


def read_password(file: str) -> bytes:
    path = Path(file).expanduser()
    try:
        info = path.stat()
        if info.st_mode & 0o077 or info.st_uid != os.getuid():
            raise ToolError(f"Other accounts can read {file}. Correct it with: chmod 600 {file}")
        password = path.read_text(encoding="utf-8").rstrip("\r\n")
    except (OSError, UnicodeDecodeError) as exc:
        raise ToolError(f"Cannot read password_file of console_login: {file}") from exc
    if not password or "\n" in password:
        raise ToolError(f"{file} must have the password in a single line.")
    return password.encode()


def log_in(uart: Uart, user: str, password_file: str) -> None:
    """Log in if the console asks for it. An open shell stays as it is. It tries once, so that no account gets locked."""

    def send(data: bytes, *ends: bytes, seconds: float = 10) -> bytes:
        return uart.exchange(data + b"\n", b"", re.compile(b"|".join(ends)), seconds)

    answer = send(b"", LOGIN, PASSWORD, SHELL, seconds=6)
    if re.search(PASSWORD, answer):  # somebody has begun to log in
        answer = send(b"", LOGIN)
    if not re.search(LOGIN, answer):
        return
    password = read_password(password_file) if password_file else b""
    answer = send(user.encode(), PASSWORD, SHELL, REFUSED)
    if re.search(PASSWORD, answer):
        if not password:
            raise ToolError("The console asks for a password. Set password_file in console_login of the board.")
        answer = send(password, REFUSED, LOGIN, SHELL, seconds=20)
    if re.search(REFUSED, answer) or re.search(LOGIN, answer):
        raise ToolError(f"The console has refused the login of {user}. Check console_login of the board; it is not tried again by itself.")
