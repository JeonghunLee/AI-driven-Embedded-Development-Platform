"""Remove what looks like a password, a token, or a key from the AI logs, before they are stored or published.

Everything can be in a prompt. The logs of tests, runs, and commands are kept as they are: sudo and others do not show a password.

A program knows only the usual forms, so this is the last net: nobody shall print a secret in the first place.
"""

import re

VALUE = r"(\"[^\"\n]*\"|'[^'\n]*'|[^\s,;\"']+)"
SECRETS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.DOTALL), "<private key>"),
    (re.compile(r"\b(?:gh[oprsu]_|github_pat_|glpat-|sk-|xox[abp]-|dckr_pat_|hf_)[\w-]{10,}"), "<token>"),
    (re.compile(r"\bA[KS]IA[0-9A-Z]{16}\b"), "<token>"),
    (re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*"), "<token>"),  # a JSON web token
    (re.compile(r"(?i)\b(bearer|basic)(\s+)[\w.~+/=-]{8,}"), r"\1\2<hidden>"),
    (re.compile(r"(\w+://[^\s/:@]+:)[^\s/@]+(?=@)"), r"\1<hidden>"),  # https://name:password@host
    (re.compile(rf"(?i)((?:\b|_)(?:password|passwd|passphrase|pwd|psk|secret|token|api[_-]?key|access[_-]?key)[\"']?\s*[=:]\s*){VALUE}"), r"\1<hidden>"),
    (re.compile(rf"(?i)(--(?:password|passphrase|token|secret|api-key)\s+){VALUE}"), r"\1<hidden>"),
]
PRIVATE = [  # stays on the server, but is no secret there
    (re.compile(rf"(?i)(\b(?:ssid|serial[_ ]?(?:number|no))[\"']?\s*[=:]\s*){VALUE}"), r"\1<hidden>"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b"), "<email>"),
]


def without_secrets(text: str) -> str:
    for pattern, shown in SECRETS:
        text = pattern.sub(shown, text)
    return text


def without_private(text: str) -> str:
    """For what everyone can read."""
    for pattern, shown in (*SECRETS, *PRIVATE):
        text = pattern.sub(shown, text)
    return text
