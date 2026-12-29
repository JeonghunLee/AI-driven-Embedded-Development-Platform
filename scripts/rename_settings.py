"""Give the settings files of a server the names of 0.26.0: target_boards.toml, with [target.<BOARD_ID>] and [limits.<BOARD_ID>]
instead of devices.toml with [devices.<name>], and test_equipments.<name>.toml without "pytest." in front.

    python3 rename_settings.py <workspace>

The installation runs it. It does nothing when everything has its new name. Before it changes a file, it keeps a copy next to it,
<file>.before-v0.26. Comments and values stay as they are. If the values would differ afterwards, it changes nothing.
"""

import re
import shutil
import sys
import tomllib
from pathlib import Path

END = ".before-v0.26"
CHIPS = {"0403:6010": "ft2232", "0403:6011": "ft4232", "0403:6014": "ft232h"}  # each FTDI chip has a file of its own now


def new_tables(text: str) -> str:
    """Return the file of the boards with the new tables."""
    text = re.sub(r"(?m)^(\s*#?\s*)\[devices\.([^\]]+?)\.limits\]", r"\1[limits.\2]", text)
    text = re.sub(r"(?m)^(\s*#?\s*)\[devices\.([^\]]+?)\.limits\.([^\]]+)\]", r"\1[limits.\2.\3]", text)
    return re.sub(r"(?m)^(\s*#?\s*)\[devices\.", r"\1[target.", text)


def values_of(text: str) -> dict:
    """Return the boards and all else, in the same form for both kinds of tables."""
    data = tomllib.loads(text)
    boards = {name: dict(entry) for name, entry in (data.pop("devices", {}) | data.pop("target", {})).items()}
    for name, limits in data.pop("limits", {}).items():
        boards.setdefault(name, {})["limits"] = limits
    return data | {"boards": boards}


def rename_equipment(configs: Path) -> None:
    for old in sorted(configs.glob("pytest.test_equipments.*.toml")):
        name = old.name.removeprefix("pytest.")
        if name == "test_equipments.ftdi.toml":
            entries = tomllib.loads(old.read_text(encoding="utf-8")).get("equipment", {})
            chips = {CHIPS.get(entry.get("usb_id")) for entry in entries.values()}
            if not entries:  # only comments: the new files have better ones
                old.rename(old.with_name(old.name + END))
                print(f"   {old.name} had no entry. It is now {old.name}{END}.")
                continue
            if len(chips) == 1 and (chip := chips.pop()):
                name = f"test_equipments.{chip}.toml"
        if (new := configs / name).exists():
            print(f"   {old} is kept, because {new.name} is already there. Move its entries by hand.")
            continue
        old.rename(new)
        print(f"   {old.name} is now {new.name}.")


def main(workspace: Path, link: Path) -> None:
    configs = workspace / "mcp/configs"
    old, new = configs / "devices.toml", configs / "target_boards.toml"
    if old.is_file() and not old.is_symlink() and new.exists():  # the server reads only the new one, so no board may be lost
        before, now = (values_of(path.read_text(encoding="utf-8"))["boards"] for path in (old, new))
        if lost := sorted(before.keys() - now.keys()):
            sys.exit(f"   {old} has {', '.join(lost)}, but {new.name} has not, and the server reads only {new.name}. Nothing was changed. Move these boards into it, then remove {old.name}.")
    rename_equipment(configs)
    if old.is_file() and not old.is_symlink():
        if new.exists():
            print(f"   {old} is kept, because {new.name} is already there. The server reads only {new.name}.")
        else:
            text = old.read_text(encoding="utf-8")
            changed = new_tables(text)
            if values_of(changed) != values_of(text):
                print(f"   {old} is kept: it has a form that this script does not know. The server still reads it.")
                return
            shutil.copy2(old, old.with_name(old.name + END))
            old.write_text(changed, encoding="utf-8")  # the file keeps its rights
            old.rename(new)
            print(f"   devices.toml is now {new.name}, with [target.<BOARD_ID>] and [limits.<BOARD_ID>]. The old file is devices.toml{END}.")
    before = link.with_name("devices.toml")
    if before.is_symlink() and before.readlink() == old and new.is_file():  # Path.readlink, as the installation has written it
        if not link.exists() and not link.is_symlink():
            link.symlink_to(new)
        before.unlink()
        print(f"   {link} leads to {new}.")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path.home() / ".config/lnxdev-mcp/target_boards.toml")
