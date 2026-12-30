"""Keep the settings of a server on its DB Branch, and write them back after a new installation.

The branch can be public. So only settings that are known to be harmless are saved. Instead of every other one, the file
has a line such as "# private: serial", and the restored server asks for it. A serial port also has the USB ID of its
adapter, such as "# private: serial on 10c4:ea60", because a board can have two ports.
"""

import json
import os
import re
import sys
import tempfile
import tomllib
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import BOARDS, COMMON, OLD_BOARDS, config_path, load_config, load_pipelines_dir
from pipeline_runner.results import redact
from sub_mcp.equipment.usb import UsbAdapter, read_adapters

PIPELINES = "pipelines"  # the folder next to the settings, for pipelines that are not from the repository
README = "README.txt"  # README.md there, because MkDocs would make a page of it
FILE = re.compile(
    r"(?:target_boards|devices|server|(?:pytest\.)?test_equipments\.\w+)\.toml|[\w-]+\.cfg"
    rf"|{PIPELINES}/(?:{re.escape(COMMON)}|(?P<name>[A-Za-z0-9][\w-]*)/(?:(?P=name)\.(?:toml|sh)|{re.escape(README)}))", re.ASCII
)
SECRET = re.compile(r"(?i)(?:password|passwd|secret|token|api[_-]?key)\w*\s*[=:]\s*\S|PRIVATE KEY|\bgh[a-z]_\w{20}|[\w.-]+@[\w-]+(?:\.[\w-]+)*")
LOCAL = re.compile(r"(?:https?://)?(?:127\.0\.0\.1|localhost)(?::\d+)?")
ADDRESSES = {"gdb", "scpi", "logic2", "url"}  # harmless only if they stay on the server itself
DEVICE = {  # allow_outputs is missing on purpose: somebody has to decide it again, with the wires in view
    "description", "target", "baudrate", "openocd", "esptool", "usb_id", "board", "channels", "input_only_pins", "query", "sample_rate",
    "analog_sample_rate", "capture_seconds", "limits", "drive", "hw_ids", "ci_ids", "cd_ids", "equipments", "power", "digilent",
    "mock", "usb_port", "board_changes", *ADDRESSES,
}  # fmt: skip
SERVER = {  # hil of [issues], and approval_issue and approval_local of [patches], are missing for the same reason
    "local_llm": {"url", "model", "context_tokens", "timeout_seconds", "parallel_jobs", "queue", "queue_limit", "think", "output_dir"},
    "github": {"toolsets"},
    "patches": {"apply", "branch", "commit", "push"},
    "monitor": {"check_seconds", "llm_seconds", "output_seconds", "stalled_seconds", "shortest_stalled_seconds"},
    "issues": {"repository", "pipelines", "repeat", "most_repeats", "worktree", "publish_details"},
    "db_branch": {"repository", "server", "former_names", "site", "publish_details", "settings_versions"},
}
PLACES = {"lock_dir", "result_dir", "pipelines_dir"}
BOARD_TABLES = ("target", "devices", "equipment")  # devices: a board until 0.25.2
MARK, ADAPTER = "# private: ", " on "


def _clean(value: object) -> object:
    """Return the value with ~ for the home directory, or None if it has something that must not be public."""
    if isinstance(value, dict):
        cleaned = {key: _clean(item) for key, item in value.items()}
        return None if None in cleaned.values() or any(_clean(key) != key for key in cleaned) else cleaned
    if isinstance(value, list):
        cleaned = [_clean(item) for item in value]
        return None if None in cleaned else cleaned
    if isinstance(value, str) and not LOCAL.fullmatch(value):
        short = value.replace(str(Path.home()), "~")
        return short if redact(short) == short else None
    return value


def _is_harmless(path: tuple[str, ...], value: object) -> bool:
    key = path[-1]
    if key == "digilent":
        return value == "auto"  # else it is the serial number
    if key in ADDRESSES:
        return bool(LOCAL.fullmatch(str(value)))
    if path[0] == "limits":
        return len(path) == 2
    if path[0] in BOARD_TABLES:
        return len(path) == 3 and key in DEVICE
    if len(path) == 1:
        return key in PLACES
    return len(path) == 2 and (path[0] == "folders" or key in SERVER.get(path[0], ()))


def _key(name: str) -> str:
    return name if re.fullmatch(r"[\w-]+", name, re.ASCII) else json.dumps(name)


def _table(path: tuple[str, ...], values: dict, private: dict[tuple[str, ...], str]) -> list[str]:
    """Return the lines of a TOML table and of the tables in it. Texts and lists look the same in JSON."""
    own = [f"{_key(key)} = {json.dumps(value, ensure_ascii=False)}" for key, value in values.items() if not isinstance(value, dict)]
    own += [f"{MARK}{entry[-1]}{ADAPTER + usb_id if usb_id else ''}" for entry, usb_id in sorted(private.items()) if entry[:-1] == path]
    lines = ["", f"[{'.'.join(map(_key, path))}]", *own] if path and (own or not values) else own
    for key, value in values.items():
        if isinstance(value, dict):
            lines += _table((*path, key), value, private)
    return lines


def as_toml(values: dict, private: dict[tuple[str, ...], str]) -> str:
    """Return the file. private has the settings that are only named, with the USB ID of a serial port, or ""."""
    lines = _table((), values, private)
    return "\n".join(["# Settings of a development server, written by lnxdev-cli config. Private ones are only named.", *lines]) + "\n"


def usb_id_of(port: object, adapters: list[UsbAdapter]) -> str:
    """Return the USB ID of the adapter with this serial port, or "" if it is not connected now."""
    return next((adapter.id for adapter in adapters if isinstance(port, str) and Path(port).resolve() in {Path(name).resolve() for name in adapter.ports}), "")


def public_toml(text: str, adapters: list[UsbAdapter] = ()) -> str:
    """Return the settings of a file that may be public. Comments are left out, because nobody has checked them."""
    private: dict[tuple[str, ...], str] = {}

    def select(path: tuple[str, ...], values: dict) -> dict:
        chosen = {}
        for key, value in values.items():
            place = (*path, key)
            is_group = isinstance(value, dict) and (len(place) == 1 or len(place) == 2 and place[0] in BOARD_TABLES)
            if is_group and _clean(key) == key:
                chosen[key] = select(place, value)
            elif not is_group and _is_harmless(place, value) and (cleaned := _clean(value)) is not None:
                chosen[key] = cleaned
            elif re.fullmatch(r"\w+", key) and _clean(key) == key:
                private[place] = usb_id_of(value, adapters) if key == "serial" else ""
        return chosen

    return as_toml(select((), tomllib.loads(text)), private)


def public_cfg(text: str) -> str:
    """Return an OpenOCD configuration without comments and without lines that name a serial number or this server."""
    lines = [line.rstrip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    return "".join(f"{line}\n" if "serial" not in line and _clean(line) == line else f"{MARK}{line.split()[0]}\n" for line in lines)


def public_files() -> dict[str, str]:
    """Return the settings files of this server as they may be published."""
    files, adapters = {}, read_adapters()
    for path in sorted(config_path().resolve().parent.iterdir()):
        if FILE.fullmatch(path.name) and path.is_file():
            text = path.read_text(encoding="utf-8")
            files[path.name] = public_toml(text, adapters) if path.suffix == ".toml" else public_cfg(text)
    return files


def own_pipelines() -> tuple[dict[str, str], list[str]]:
    """Return the settings and steps of the pipelines that only this server has or has changed, and which ones are kept back.

    A script can contain anything. If it has something that looks private, nothing of this pipeline is published.
    """
    folder, installed = load_pipelines_dir(), Path(sys.prefix) / "files/pipeline_runner"
    files, private = {}, []
    if folder is None or not folder.is_dir():
        return files, private
    groups = {COMMON: [folder / COMMON]}
    groups |= {path.stem: [path, path.with_suffix(".sh"), path.with_name("README.md")] for path in sorted(folder.glob("*/*.toml")) if path.stem == path.parent.name}
    for name, paths in groups.items():
        texts = {path: path.read_text(encoding="utf-8", errors="replace") for path in paths if path.is_file()}
        before = [installed / path.relative_to(folder) for path in texts]
        if all(old.is_file() and old.read_text(encoding="utf-8", errors="replace") == text for old, text in zip(before, texts.values())):
            continue  # the installation brings it
        places = {f"{PIPELINES}/{path.relative_to(folder).as_posix()}".replace("README.md", README): text for path, text in texts.items()}
        if any(SECRET.search(text) or not _is_public(text) for text in texts.values()) or not all(map(FILE.fullmatch, places)):
            private.append(name)
        else:
            files |= places
    return files, private


def _is_public(text: str) -> bool:
    """Tell whether redact would hide something. It also changes @ and ```, which mean nothing here."""
    text = LOCAL.sub("", text).replace("@", "").replace("```", "")
    return redact(text) == text


def private_settings(text: str) -> dict[tuple[str, ...], str]:
    """Return which settings the saved file only names, and the USB ID of a serial port, or ""."""
    table: tuple[str, ...] = ()
    found = {}
    for line in text.splitlines():
        if line.startswith("["):
            table, inside = (), tomllib.loads(line)
            while inside:
                [(key, inside)] = inside.items()
                table = (*table, key)
        elif line.startswith(MARK):
            name, _, usb_id = line.removeprefix(MARK).partition(ADAPTER)
            found[*table, name] = usb_id
    return found


def _get(values: dict, path: tuple[str, ...]) -> object:
    for key in path:
        values = values.get(key) if isinstance(values, dict) else None
    return values


def fill(saved: str, current: str, ports: dict[str, str]) -> tuple[str, list[str]]:
    """Return the file with the private settings that this server already has, and the names of those that are missing.

    ports has the serial port of each instrument and of each USB ID that is connected with exactly one.
    """
    values, now = tomllib.loads(saved), tomllib.loads(current)
    missing = {}
    for path, usb_id in private_settings(saved).items():
        value = _get(now, path)
        entry = _get(values, path[:-1])
        if usb_id in ports:
            value = ports[usb_id]  # also if this server has another port there
        elif value is None and not usb_id and path[-1] == "serial" and isinstance(entry, dict):
            if "esptool" not in entry:  # such a board has a serial port of its own; the one of its instrument sends other data
                value = next((ports[name] for name in entry.get("equipments", []) if name in ports), None)
        if value is None or not isinstance(entry, dict):
            missing[path] = usb_id
        else:
            entry[path[-1]] = value
    return as_toml(values, missing), [".".join(path) + (f", the port of the USB adapter {usb_id}" if usb_id else "") for path, usb_id in sorted(missing.items())]


def restore(files: dict[str, str], ports: dict[str, str], write: bool) -> list[str]:
    """Write the saved files back and return what happened. An old file is kept as <name>.before-restore."""
    if wrong := [name for name in files if not FILE.fullmatch(name)]:
        raise ToolError(f"{wrong[0]} is not a settings file.")
    folder, lines, new, missing, pipelines = config_path().resolve().parent, [], {}, [], load_pipelines_dir()
    if OLD_BOARDS in files and BOARDS not in files:  # saved until 0.25.2; the tables inside can still be read
        files = {BOARDS if name == OLD_BOARDS else name.removeprefix("pytest."): text for name, text in files.items()}
    for name, text in files.items():
        path = folder / name
        if name.startswith(f"{PIPELINES}/"):
            if pipelines is None:
                raise ToolError("pipelines_dir is missing in server.toml, so the saved pipelines have no place.")
            path = pipelines / name.removeprefix(f"{PIPELINES}/").replace(README, "README.md")
        old = path.read_text(encoding="utf-8") if path.is_file() else ""
        if path.is_relative_to(folder) and path.suffix == ".toml":
            text, names = fill(text, old, ports)
            missing += [f"{name}: {entry}" for entry in names]
            same = bool(old) and tomllib.loads(text) == tomllib.loads(old)
        elif not path.is_relative_to(folder):
            same = old == text
        else:
            same = public_cfg(old) == text
            if not same and MARK in text:
                missing.append(f"{name}: a line with a private value")
        lines.append(f"  {'same' if same else 'changed' if old else 'new':<8} {name}")
        if not same:
            new[path] = text
    later = sorted(path.name for path in folder.iterdir() if FILE.fullmatch(path.name) and path.name not in files)
    lines += [f"  stays    {name}, which this version did not have" for name in later]
    if write and new:
        before = {path: path.read_bytes() if path.is_file() else None for path in new}
        try:
            for path, text in new.items():
                if before[path] is not None:
                    _write(path.with_name(f"{path.name}.before-restore"), before[path])
                _write(path, text.encode())
            load_config()
        except BaseException:
            for path, content in before.items():
                path.unlink(missing_ok=True) if content is None else _write(path, content)
            raise
    elif not write:
        lines += [f"\n{path.name}\n\n{text}" for path, text in new.items()]
    if missing:
        lines += ["", "Set these by hand, they were not published:", *(f"  {entry}" for entry in missing)]
    return lines


def _write(path: Path, content: bytes) -> None:
    """Write a file that only this account can read, without a moment in which it is incomplete: the server reads it at any time."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        file.write(content)
    os.replace(file.name, path)
