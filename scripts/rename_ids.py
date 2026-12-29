"""Give the pipelines and boards of a server the names of v0.17: PL-<name> and BD-<name>. Before, Board-ESP32 was both.
The boards and pipelines get the names after v0.26.0: BD-ESP32_S3 instead of BD-ESP32-S3, and
PL-<board>-<CI, CD, CT, or DV>-<the kind of its tests, or MULTI>-<purpose>-<NNN>.
The designs get the names of v0.20: HW-PCB-<name> or HW-RTL-<name>, and their results move below their board.

    python3 rename_ids.py <workspace> <installed>

The installation runs it. It does nothing when everything has its new name. Before it changes a settings file, it keeps
a copy next to it, <file>.before-v0.17. A name that is already used is never replaced.
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp"))
from main_mcp.former_names import BOARDS, PIPELINES  # noqa: E402 - the package is not installed yet

DESIGNS = {  # HW_ID until v0.19: its name of today, and its board
    "HW-AM62A7-001": ("HW-PCB-AM62A7-001", "BD-AM62A7"), "HW-AM62A7-002": ("HW-PCB-AM62A7-CUSTOM-001", "BD-AM62A7_Custom"),
    "HW-ESP32S3-001": ("HW-PCB-ESP32S3-001", "BD-ESP32_S3"), "HW-ESP32S3-002": ("HW-PCB-ESP32S3-CUSTOM-001", "BD-ESP32_S3_Custom"),
    "HW-FILTER-001": ("HW-PCB-FILTER-001", "BD-Filter"), "HW-PWM-001": ("HW-RTL-PWM-001", "BD-FPGA"), "HW-FIFO-001": ("HW-RTL-FIFO-001", "BD-FPGA"),
}  # fmt: skip


def board_of_today(name: str) -> str:
    if name.startswith("Board-"):
        name = "BD-" + name.removeprefix("Board-")
    elif re.fullmatch(r"Sim-.+|sim-\d+", name):
        name = f"BD-Sim_{name[4:]}"
    return BOARDS.get(name, name)


def pipeline_of_today(name: str) -> str:
    name = name if name.startswith("PL-") else f"PL-{name.removeprefix('Board-')}"
    return PIPELINES.get(name, name)


def move(old: Path, new: Path) -> bool:
    if not old.exists():
        return False
    if new.exists():
        print(f"   {old} is kept, because {new.name} is already there.")
        return False
    old.rename(new)
    return True


def merge(old: Path, new: Path) -> None:
    """Move the results of a board, also when an interrupted update has already moved some of them. Nothing is replaced."""
    if not new.exists():
        old.rename(new)
        return
    for own in sorted(old.iterdir()):
        if own.is_dir() and (new / own.name).is_dir():
            merge(own, new / own.name)
        else:
            move(own, new / own.name)
    if not any(old.iterdir()):
        old.rmdir()


def rename_pipelines(folder: Path) -> dict[str, str]:
    """Rename the pipelines that come with this software. Those that somebody has made keep their names."""
    names = {}
    for own in sorted(folder.iterdir()) if folder.is_dir() else []:
        new = pipeline_of_today(own.name)
        if new == own.name or not (own / f"{own.name}.toml").is_file() or not (ROOT / "mcp/pipeline_runner" / new).is_dir():
            continue
        if move(own, folder / new):
            names[own.name] = new
            for build in (folder / new / "firmware").glob("build-*"):  # CMake keeps the old path in it, and builds it again
                shutil.rmtree(build)
    for old, new in PIPELINES.items():  # after the folders, so that an interrupted update goes on here
        for end in (".toml", ".sh"):
            for name in (old, old.removeprefix("PL-"), f"Board-{old.removeprefix('PL-')}"):
                move(folder / new / f"{name}{end}", folder / new / f"{new}{end}")
    return names


def write(path: Path, text: str) -> None:
    before, number = path.with_name(f"{path.name}.before-v0.17"), 1
    while before.exists():  # from an earlier update
        number += 1
        before = path.with_name(f"{path.name}.before-v0.17-{number}")
    shutil.copy2(path, before)
    changed = path.with_name(f".{path.name}.new")
    shutil.copy2(path, changed)  # with its rights
    changed.write_text(text, encoding="utf-8")
    changed.replace(path)  # at once: an interrupted update never leaves half a file
    print(f"   {path} has the new names. The old file is {before.name}.")


def rename_in(text: str, names: dict[str, str]) -> str:
    """Replace whole names in quotes and in the heads of tables. Comments and other texts stay."""
    for old, new in names.items():
        name = re.escape(old)
        text = re.sub(rf"""(?m)^(\s*\[(?:devices|target|limits)\.["']?){name}(?=["'\].])""", rf"\g<1>{new}", text)
        found = [(rf"""(?<=["']){name}(?=["'])""", new), (rf"""(?<=["'/]){name}\.cfg(?=["'])""", f"{new}.cfg")]
        if old.startswith("BD-"):  # its channels: IF-TA-UART-ESP32-S3
            found.append((rf"(?<=-){re.escape(old[3:])}(?=[\"']|-[0-9a-f]{{4}}:)", new[3:]))
        lines = text.split("\n")
        for number, line in enumerate(lines):
            if not line.lstrip().startswith("#"):
                for pattern, today in found:
                    line = re.sub(pattern, today, line)
                lines[number] = line
        text = "\n".join(lines)
        if old in BOARDS:  # also the examples in the comments, which somebody may copy
            text = re.sub(rf"(?<![\w-])({name}(?![\w-])|(IF-[A-Z]+-[A-Z]+-){re.escape(old[3:])}(?!\w|-[A-Z]))", lambda match: f"{match[2]}{new[3:]}" if match[2] else new, text)
    return text


def changed_files(folder: Path, original: Path) -> list[Path]:
    """Return the files of pipelines that somebody has written or changed on the server. The installation replaces all others."""
    files = [path for path in (*folder.glob("*.toml"), *folder.glob("*/*.toml"), *folder.glob("*/*.sh")) if path.is_file()]
    same = lambda path: (before := original / path.relative_to(folder)).is_file() and before.read_bytes() == path.read_bytes()  # noqa: E731
    return [path for path in sorted(files) if not same(path)]


def main(workspace: Path, installed: Path) -> None:
    configs, results = workspace / "mcp/configs", workspace / "result"
    settings = [path for name in ("devices.toml", "target_boards.toml") if (path := configs / name).is_file()]
    own = Path.home() / ".config/lnxdev-mcp/target_boards.toml"  # usually a link to the file above
    settings += [own] if own.is_file() and not own.is_symlink() else []
    text = "\n".join(path.read_text(encoding="utf-8") for path in settings)
    found = re.findall(r"""(?m)^\s*\[(?:devices|target)\.["']?([\w-]+)""", text)
    boards = {name: new for name in dict.fromkeys((*found, *BOARDS)) if (new := board_of_today(name)) != name and not {name, new} <= {*found}}
    for folder in (configs, installed / "files/configs"):
        for file in sorted(path for path in folder.glob("*.cfg") if board_of_today(path.stem) != path.stem):
            if not {file.stem, board_of_today(file.stem)} <= {*found}:  # both are boards: each keeps its file
                move(file, file.with_name(board_of_today(file.stem) + ".cfg"))
                if folder == configs:
                    boards.setdefault(file.stem, board_of_today(file.stem))
        for old, new in BOARDS.items():
            if (folder / "examples" / old).is_dir():
                merge(folder / "examples" / old, folder / "examples" / new)
    runner = workspace / "mcp/pipeline_runner"
    pipelines = rename_pipelines(runner)
    moved = {old: new for old, new in (PIPELINES | {"server-check": pipeline_of_today("server-check")} | pipelines).items() if not (runner / old).exists()}
    rename_pipelines(installed / "files/pipeline_runner")
    for file in [*settings, *sorted(configs.glob("*test_equipments.*.toml"))]:
        if (new := rename_in(old := file.read_text(encoding="utf-8"), boards | {name: new for name, (new, _) in DESIGNS.items()})) != old:
            write(file, new)
    for file in changed_files(workspace / "mcp/pipeline_runner", installed / "files/pipeline_runner"):
        new = old = file.read_text(encoding="utf-8")
        if file.suffix == ".toml":
            new = rename_in(new, boards)
        for name, today in moved.items():  # such as directory = "{mcp}/pipeline_runner/Board-ESP32/firmware"
            new = re.sub(rf"(pipeline_runner/){re.escape(name)}(?=[/\"'\s]|$)", rf"\g<1>{today}", new)
        if new != old:
            write(file, new)
    server = configs / "server.toml"
    if server.is_file():
        old = server.read_text(encoding="utf-8")
        # Only the lists of pipelines: the same ones stay allowed, and no other
        new = re.sub(r"(?ms)^(\s*pipelines\s*=\s*)(\[.*?\])", lambda match: match[1] + rename_in(match[2], moved), old)
        if new != old:
            write(server, new)
    for name, new in boards.items():
        if (results / name).is_dir():
            merge(results / name, results / new)
            print(f"   The results of {name} are in {results / new}.")
    designs = results / "hw"
    for folder in sorted(designs.iterdir()) if designs.is_dir() else []:
        name, board = DESIGNS.get(folder.name, (folder.name, "NoBoard"))
        place = results / board / "hw" / name
        place.parent.mkdir(parents=True, exist_ok=True)
        if move(folder, place):
            print(f"   The results of {folder.name} are in {place}.")
    if designs.is_dir() and not any(designs.iterdir()):
        designs.rmdir()
    for name, new in pipelines.items():
        print(f"   The pipeline {name} is now {new}.")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
