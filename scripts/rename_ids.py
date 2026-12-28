"""Give the pipelines and boards of a server the names of v0.17: PL-<name> and BD-<name>. Before, Board-ESP32 was both.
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


DESIGNS = {  # HW_ID until v0.19: its name of today, and its board
    "HW-AM62A7-001": ("HW-PCB-AM62A7-001", "BD-AM62A7"), "HW-AM62A7-002": ("HW-PCB-AM62A7-CUSTOM-001", "BD-AM62A7-Custom"),
    "HW-ESP32S3-001": ("HW-PCB-ESP32S3-001", "BD-ESP32-S3"), "HW-ESP32S3-002": ("HW-PCB-ESP32S3-CUSTOM-001", "BD-ESP32-S3-Custom"),
    "HW-FILTER-001": ("HW-PCB-FILTER-001", "BD-Filter"), "HW-PWM-001": ("HW-RTL-PWM-001", "BD-FPGA"), "HW-FIFO-001": ("HW-RTL-FIFO-001", "BD-FPGA"),
}  # fmt: skip


def board_of_today(name: str) -> str:
    if name.startswith("Board-"):
        return "BD-" + name.removeprefix("Board-")
    return f"BD-Sim-{name[4:]}" if re.fullmatch(r"Sim-.+|sim-\d+", name) else name


def pipeline_of_today(name: str) -> str:
    return name if name.startswith("PL-") else f"PL-{name.removeprefix('Board-')}"


def move(old: Path, new: Path) -> bool:
    if not old.exists():
        return False
    if new.exists():
        print(f"   {old} is kept, because {new.name} is already there.")
        return False
    old.rename(new)
    return True


def rename_pipelines(folder: Path) -> dict[str, str]:
    """Rename the pipelines that come with this software. Those that somebody has made keep their names."""
    names = {}
    for own in sorted(folder.iterdir()) if folder.is_dir() else []:
        new = pipeline_of_today(own.name)
        if new == own.name or not (own / f"{own.name}.toml").is_file() or not (ROOT / "mcp/pipeline_runner" / new).is_dir():
            continue
        if move(own, folder / new):
            names[own.name] = new
            for end in (".toml", ".sh"):
                move(folder / new / f"{own.name}{end}", folder / new / f"{new}{end}")
            for build in (folder / new / "firmware").glob("build-*"):  # CMake keeps the old path in it, and builds it again
                shutil.rmtree(build)
    return names


def write(path: Path, text: str) -> None:
    before = path.with_name(f"{path.name}.before-v0.17")
    if not before.exists():
        shutil.copy2(path, before)
    path.write_text(text, encoding="utf-8")  # the file keeps its rights
    print(f"   {path} has the new names. The old file is {before.name}.")


def rename_in(text: str, names: dict[str, str]) -> str:
    """Replace whole names in quotes and in the heads of tables. Comments and other texts stay."""
    for old, new in names.items():
        text = re.sub(rf'(?m)^(\s*\[devices\."?){re.escape(old)}(?=["\].])', rf"\g<1>{new}", text)
        text = re.sub(rf'(?m)^(?!\s*#)(.*)$', lambda line: re.sub(rf'"{re.escape(old)}(\.cfg)?"', rf'"{new}\1"', line[0]), text)
    return text


def changed_files(folder: Path, original: Path) -> list[Path]:
    """Return the files of pipelines that somebody has written or changed on the server. The installation replaces all others."""
    files = [path for path in (*folder.glob("*.toml"), *folder.glob("*/*.toml"), *folder.glob("*/*.sh")) if path.is_file()]
    same = lambda path: (before := original / path.relative_to(folder)).is_file() and before.read_bytes() == path.read_bytes()  # noqa: E731
    return [path for path in sorted(files) if not same(path)]


def main(workspace: Path, installed: Path) -> None:
    configs, results = workspace / "mcp/configs", workspace / "result"
    devices = configs / "devices.toml"
    text = devices.read_text(encoding="utf-8") if devices.is_file() else ""
    found = re.findall(r'(?m)^\s*\[devices\."?([\w-]+)', text)
    boards = {name: new for name in dict.fromkeys(found) if (new := board_of_today(name)) != name and new not in found}
    for folder in (configs, installed / "files/configs"):
        for file in sorted(folder.glob("Board-*.cfg")):
            move(file, file.with_name(board_of_today(file.stem) + ".cfg"))
            if folder == configs:
                boards.setdefault(file.stem, board_of_today(file.stem))
    pipelines = rename_pipelines(workspace / "mcp/pipeline_runner")
    rename_pipelines(installed / "files/pipeline_runner")
    for file in [devices, *sorted(configs.glob("pytest.test_equipments.*.toml"))]:
        if file.is_file() and (new := rename_in(old := file.read_text(encoding="utf-8"), boards | {name: new for name, (new, _) in DESIGNS.items()})) != old:
            write(file, new)
    for file in changed_files(workspace / "mcp/pipeline_runner", installed / "files/pipeline_runner"):
        new = old = file.read_text(encoding="utf-8")
        if file.suffix == ".toml":
            new = rename_in(new, boards)
        for name, today in pipelines.items():  # such as directory = "{mcp}/pipeline_runner/Board-ESP32/firmware"
            new = re.sub(rf"(pipeline_runner/){re.escape(name)}(?=[/\"'\s]|$)", rf"\g<1>{today}", new)
        if new != old:
            write(file, new)
    server = configs / "server.toml"
    if server.is_file():
        old = server.read_text(encoding="utf-8")
        # Only the lists of pipelines: the same ones stay allowed, and no other
        new = re.sub(r"(?ms)^(\s*pipelines\s*=\s*)(\[.*?\])", lambda match: match[1] + rename_in(match[2], {name: pipeline_of_today(name) for name in ("server-check", *pipelines)}), old)
        if new != old:
            write(server, new)
    for name, new in boards.items():
        if move(results / name, results / new):
            print(f"   The results of {name} are in {results / new}.")
    designs = results / "hw"
    for folder in sorted(designs.iterdir()) if designs.is_dir() else []:
        name, board = DESIGNS.get(folder.name, (folder.name, "no-board"))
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
