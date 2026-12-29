"""Which channels a board has with its instruments, and whether a test fits a board.

target_boards.toml says what a board is connected to, and test_equipments.<name>.toml what changes when this instrument is in its
equipments. mcp/pytest/tests.toml says what a test needs. No pipeline and no test names a channel of its own.
"""

import re
from fnmatch import fnmatchcase

from mcp.server.mcpserver.exceptions import ToolError

NO_BOARD = "NoBoard"  # the BOARD_ID of a test without a board: with mock, or with instruments that are connected to none
USB = "-{usb}"  # the end of a name in the settings; the server puts the USB ID there
CHIPS = {"0403:6010": "FT2232", "0403:6011": "FT4232", "0403:6014": "FT232H"}  # usb_id, and its name in a channel
CHIP_FILES = {"0403:6010": "ft2232", "0403:6011": "ft4232", "0403:6014": "ft232h"}
DIGILENT = ("SCOPE-DIGILENT-1", "SCOPE-DIGILENT-2", "WAVE-DIGILENT-1", "WAVE-DIGILENT-2", "LOGIC-DIGILENT", "PATTERN-DIGILENT", "GPIO-DIGILENT",
            "UART-DIGILENT", "SPI-DIGILENT", "I2C-DIGILENT", "SUPPLY-DIGILENT-1", "SUPPLY-DIGILENT-2")  # fmt: skip
SNIFFER = "303a:4001"
CHANGES = {"add_channels", "remove_channels", "only_ct", "esptool"}
NEEDS = ("needs_channels", "needs_equipments", "needs_second_board")  # tables of tests.toml
NAME = re.compile(r"IF-(?:EQ|MO)-[A-Z0-9]+(?:-[A-Za-z0-9_]+)*")
CHIP_CHANNEL = re.compile(r"IF-EQ-(\w+)-(?:FT\w+|CP210X)-([A-D])")  # the channel of a chip that has several


def bare(name: str) -> str:
    """Return the name of a channel without the place for the USB ID."""
    return name.removesuffix(USB)


def file_of(path_name: str, entry: dict) -> str:
    """Return the name of an instrument file as it is today. Until 0.25.2 it had "pytest." in front, and all FTDI chips were in one."""
    name = path_name.removeprefix("pytest.")
    chip = CHIP_FILES.get(str(entry.get("usb_id")))
    return f"test_equipments.{chip}.toml" if name == "test_equipments.ftdi.toml" and chip else name


def check_changes(where: str, entry: dict) -> None:
    """Check [equipment.<name>.board_changes] of an instrument."""
    changes = entry.get("board_changes", {})
    if not isinstance(changes, dict) or (unknown := changes.keys() - CHANGES):
        raise ToolError(f"board_changes of {where} can only have {', '.join(sorted(CHANGES))}" + (f", not {', '.join(sorted(unknown))}." if isinstance(changes, dict) else "."))
    for key in ("add_channels", "remove_channels", "only_ct"):
        if not isinstance(value := changes.get(key, []), list) or not all(isinstance(one, str) for one in value):
            raise ToolError(f"{key} of {where} must be a list of names.")
    if changes.get("esptool") not in (None, "esp32", "esp32s2", "esp32s3"):
        raise ToolError(f"esptool of {where} must be the chip: esp32, esp32s2, or esp32s3.")
    mode = "MO" if entry.get("mock") else "EQ"
    for name in changes.get("add_channels", []):
        if not NAME.fullmatch(bare(name)) or not name.startswith(f"IF-{mode}-"):
            raise ToolError(f"add_channels of {where} has {name}. " + ("A simulated instrument has names that begin with IF-MO-." if mode == "MO" else 'It must look like "IF-EQ-LOGIC-DIGILENT-{usb}".'))
    if wrong := [one for one in changes.get("only_ct", []) if not re.fullmatch(r"CT-(\*-[A-Z][A-Z0-9]*-\*|[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?-(\d{3}|\*))", one)]:
        raise ToolError(f"only_ct of {where} has {wrong[0]}. It must be a CT_ID or a group such as CT-SNIFFER-*.")
    used, functions = {}, entry.get("channels", {})
    for name in map(bare, changes.get("add_channels", [])):
        if not (found := CHIP_CHANNEL.fullmatch(name)):
            continue
        kind, letter = found.groups()
        if letter in used:
            raise ToolError(f"add_channels of {where} has {used[letter]} and {name}. Channel {letter} can do only one of them at a time.")
        used[letter] = name
        if functions.get(letter) != [kind.lower()]:
            raise ToolError(f'add_channels of {where} has {name}, but its channels do not say {letter} = ["{kind.lower()}"]. Write the same into both.')


def names_of_equipment(name: str, entry: dict) -> list[str]:
    """Return the channels that an instrument adds to its board, without the USB ID."""
    own = [bare(one) for one in entry.get("board_changes", {}).get("add_channels", [])]
    usb_id = str(entry.get("usb_id"))
    if chip := CHIPS.get(usb_id) if entry.get("channels") else None:  # JTAG and UART are those of the board, IF-TA-
        own += [f"IF-EQ-{use[0].upper()}-{chip}-{letter}" for letter, use in entry["channels"].items() if len(use) == 1 and use[0] not in ("jtag", "uart")]
    elif not own and "digilent" in entry:
        own = [f"IF-EQ-{one}" for one in DIGILENT]
    elif not own and ("logic2" in entry or usb_id.startswith("21a9:")):
        own = ["IF-EQ-LOGIC-SALEAE", "IF-EQ-SCOPE-SALEAE"]
    elif not own and usb_id == SNIFFER:
        own = ["IF-EQ-USB-CDC-WIFI-SNIFFER"]
    elif not own and "scpi" in entry:
        own = [f"IF-EQ-{'METER' if 'query' in entry else 'SUPPLY'}-{name.upper()}"]
    return list(dict.fromkeys(own))


def names_of_board(name: str, entry: dict) -> list[str]:
    """Return the channels of a board itself, from its connections."""
    short = name.removeprefix("BD-")
    if entry.get("target"):
        return [f"IF-MO-UART-{short}"]
    has = {"JTAG": "openocd" in entry, "UART": "serial" in entry, "MAC": "ssh" in entry}
    return [f"IF-TA-{kind}-{short}" for kind, connected in has.items() if connected]


def with_equipments(where: str, name: str, entry: dict, equipment: dict[str, dict]) -> dict:
    """Return the settings of a board after the changes of its instruments."""
    entry, names, only = dict(entry), names_of_board(name, entry), []
    for other in entry.get("equipments", []):
        if equipment[other].get("mock") and not entry.get("target"):
            raise ToolError(f"{where} has {other}, which is simulated. It is only for a virtual board.")
        changes = equipment[other].get("board_changes", {})
        for removed in map(bare, changes.get("remove_channels", [])):
            if removed in names:
                names.remove(removed)
                if removed.startswith("IF-TA-JTAG-"):
                    entry.pop("openocd", None)
        if "esptool" in changes:
            if "serial" not in entry:
                raise ToolError(f"{where} has {other}, which needs serial of the board for esptool.")
            entry.pop("openocd", None)
            names = [one for one in names if not one.startswith("IF-TA-JTAG-")]
            entry["esptool"] = changes["esptool"]
        names += [one for one in names_of_equipment(other, equipment[other]) if one not in names]
        only += changes.get("only_ct", [])
    return entry | {"names": names, "only_ct": only}


def need_of(table: dict[str, list[str]], test_id: str) -> list[str] | None:
    """Return the line of a CT_ID, or else that of its group."""
    return table[test_id] if test_id in table else next((value for key, value in table.items() if fnmatchcase(test_id, key)), None)


def check_test(test: dict, board: str, needs: dict[str, dict[str, list[str]]], devices: dict, no_board: object) -> tuple[str, list[str]]:
    """Return why a test with hil cannot run on a board, or "", and the instruments that it uses there."""
    test_id = test["test_id"]
    entry = no_board if board == NO_BOARD else devices[board]
    channels, files, second = (need_of(needs.get(table, {}), test_id) for table in NEEDS)
    if channels is None and files is None:
        return f"{test_id} has no line in tests.toml that says what it needs", []
    if entry.only_ct and not any(fnmatchcase(test_id, one) for one in entry.only_ct):
        return f"the firmware of {board} is only for {', '.join(entry.only_ct)}", []
    if missing := [kind for kind in channels or [] if not any(name.startswith(kind) for name in entry.names)]:
        return f"{board} has no channel {' and '.join(missing)}", []
    if test.get("needs") and not entry.limits:
        return f"{board} has no [limits.{board}]", []
    fitting = [name for name in entry.equipments if devices[name].file in (files or [])]
    if files and not fitting:
        return f"{board} has none of {', '.join(files)} in its equipments", []
    used = fitting + [name for name in entry.equipments if test.get("needs") or any(own.startswith(kind) for own in devices[name].names for kind in channels or [])]
    if test.get("needs") and entry.power and entry.power.supply not in used:  # the limits can need every instrument of the bench
        used.append(entry.power.supply)
    if test.get("needs"):  # an instrument that measures a limit under its own name, also without a line in equipments as in old settings
        used += [name for name in entry.limits if name in devices and devices[name].scpi and name not in used and not any(name in one.equipments for key, one in devices.items() if key != board)]
    if second:
        others = [*((name, one) for name, one in devices.items() if name != board and not one.file), *([(NO_BOARD, no_board)] if board != NO_BOARD else [])]
        found = {name: one for name, one in others if one.equipments and all(any(own.startswith(kind) for own in one.names) for kind in second)}
        if not found:
            return f"no second board has {' and '.join(second)}", []
        if len(found) > 1:  # none is guessed
            return f"{' and '.join(found)} both have {' and '.join(second)}, and only one of them can be the second board", []
        [other] = found.values()
        used += [name for name in other.equipments if any(own.startswith(kind) for own in devices[name].names for kind in second)]
    return "", list(dict.fromkeys(used))


def boards_for(test: dict, needs: dict[str, dict[str, list[str]]], devices: dict, no_board: object) -> list[str]:
    """Return every board that a test with hil can run on."""
    boards = [name for name, entry in devices.items() if not entry.file]
    return [board for board in (*boards, NO_BOARD) if not check_test(test, board, needs, devices, no_board)[0]]
