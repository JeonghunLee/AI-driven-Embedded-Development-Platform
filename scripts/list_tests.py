"""Write the supported tests and pipelines into the forms "CT Request" and "PL Request", every CI_ID, CD_ID, and HW_ID into theirs and into the documentation, and the programs of the checklist into Linux Server Setup and requirements-apt.txt.

    python scripts/list_tests.py          # after a change in mcp/pytest/ or of the pipelines
    python scripts/list_tests.py --check  # only tell whether something is missing
"""

import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp"))

from main_mcp.checklist import ITEMS  # noqa: E402
from main_mcp.config import id_name  # noqa: E402
from sub_mcp.boards.known_tests import group_of, hil_text, is_simulation, names_of, read_fixtures, read_tests  # noqa: E402

FORM = ROOT / ".github" / "ISSUE_TEMPLATE" / "ct_request.yml"
PIPELINE_FORM = FORM.with_name("pl_request.yml")
CI_CD_FORM = FORM.with_name("ci_cd_request.yml")
HW_FORM = FORM.with_name("hw_request.yml")
PIPELINE_PAGE = ROOT / "docs" / "pipeline" / "ci-cd-ct.md"
PAGES = [ROOT / "docs" / "test-framework", ROOT / "docs" / "hardware"]
TOOLS = ROOT / "docs" / "tool-installation.md"
PACKAGES = ROOT / "requirements-apt.txt"
GROUPS = {
    "FTDI": "Adapters with an FT2232H, FT4232H, or FT232H, such as an ESP-Prog: the chip, SPI, I2C, JTAG, GPIO, and UART",
    "DIGILENT": "Analog Discovery 2: oscilloscope, logic analyzer, generators, and supplies",
    "SALEAE": "Saleae logic analyzer: digital and analog recording, and decoding",
    "SNIFFER": "Wi-Fi sniffer: frames, signal, and repeated frames of the target board, heard by an ESP32-S3",
    "FPGA": "FPGA: loading it through JTAG",
    "BENCH": "Bench of a board: power supply, start time, digital and analog signals with a Saleae, pins with a Digilent, and multimeters",
    "ERC": "Circuit diagram: Electrical Rule Check with KiCad",
    "DRC": "Layout: Design Rule Check with KiCad, comparison with the circuit diagram, the files for the factory with Gerbv, and two real boards, of TI for the AM62A7 and of Espressif for the ESP32-S3",
    "SIM": "Circuit simulation with ngspice and Xyce, and the tracks with FastHenry, FastCap, and openEMS",
    "RTL": "Logic of an FPGA with cocotb and Icarus Verilog: waveforms, and the FIFO of an FT2232H",
    "THERMAL": "Thermal camera on the target board: parts, hot spots, rise, and final temperature",
}


def form_table(tests: list[dict]) -> list[str]:
    lines = ["| CT_ID | What it checks | mock | hil |", "| --- | --- | --- | --- |"]
    for name, what in GROUPS.items():
        count = sum(group_of(test) == name for test in tests)
        some = [test for test in tests if group_of(test) == name]
        if not some:
            continue
        hil = "**Yes**" if any(test["hil"] for test in some) else "Not needed" if all(test["simulation"] for test in some) else "Not yet"
        lines.append(f"| {some[0]['test_id'].rsplit('-', 1)[0]}-* | {count} test{'s' if count > 1 else ''}. {what} | **Yes** | {hil} |")
    others = [test for test in tests if group_of(test) not in GROUPS]
    return lines + [f"| {test['test_id']} | {test['description']} | **Yes** | {hil_text(test)} |" for test in others]


def ids_of(script: Path) -> list[str]:
    """Return every CI_ID, CD_ID, CT_ID, and DV_ID that the script of a pipeline names, in its order. Steps without an ID are not listed."""
    lines = [line for line in script.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("#")] if script.is_file() else []
    return list(dict.fromkeys(re.findall(r"\b(?:CI|CD|CT|DV)-[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?-(?:\d{3}|\*)", "\n".join(lines))))


def pipeline_table(folder: Path) -> list[str]:
    """Return what each pipeline does: the first sentence of its README."""
    lines = ["| PIPELINE_ID | What it does | Board | CI_ID, CD_ID, CT_ID, DV_ID |", "| --- | --- | --- | --- |"]
    for path in sorted(folder.glob("*/*.toml"), key=lambda path: path.parent.name):
        text = (path.parent / "README.md").read_text(encoding="utf-8").split("\n\n")[1]
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", " ".join(text.split()).replace("**", ""))
        device = tomllib.loads(path.read_text(encoding="utf-8")).get("device")
        board = "NoBoard" if device in (None, "NoBoard") else f"{device} (virtual)" if device.lower().startswith("bd-sim-") else f"**{device}** (real)"
        lines.append(f"| {path.parent.name} | {re.split(r'(?<=[.])(?: |$)', text)[0].rstrip('.')} | {board} | {', '.join(ids_of(path.with_suffix('.sh'))) or '-'} |")
    return lines


def id_rows(root: Path) -> tuple[list[list[str]], list[list[str]]]:
    """Return each CI_ID with what it builds, and each CD_ID with what it does, its CI_ID, and its board."""
    entries = tomllib.loads((root / "mcp" / "pipeline_runner" / "ci_cd_ids.toml").read_text(encoding="utf-8"))
    real = lambda board: f"{board} (virtual)" if board.lower().startswith("bd-sim-") else f"**{board}** (real)"  # noqa: E731
    ci = [[name, entry["description"]] for name, entry in sorted(entries.items()) if name.startswith("CI-")]
    return ci, [[name, entry["description"], entry["build"], real(entry["board"])] for name, entry in sorted(entries.items()) if name.startswith("CD-")]


def replace_table(form: str, head: str, rows: list[list[str]]) -> str:
    """Write the rows of the table below its two head lines."""
    lines = "".join(f"        | {' | '.join(row)} |\n" for row in rows)
    text, count = re.subn(rf"(^        \| {head} \|[^\n]*\n        \| ---[^\n]*\n)(?:        \|[^\n]*\n)*", lambda match: match[1] + lines, form, count=1, flags=re.MULTILINE)
    assert count == 1, f"The form has no table {head}"
    return text


def fixture_text(test: dict) -> str:
    return f"`{test['fixture_id']}`" if test.get("fixture_id") else "-"  # a single part


def page_table(tests: list[dict], group: str) -> str:
    """Return the table of a group for the pages of the test framework. OTHER are the interfaces and their combinations."""
    some = [test for test in tests if (group_of(test) == group if group in GROUPS else group_of(test) not in GROUPS)]
    lines = [f"| {id_name(test['test_id'] for test in some)} | What it checks | Interface and Tool | Fixture | mock | hil |", "|---|---|---|---|---|---|"]
    lines += [f"| `{test['test_id']}` | {test['description']} | {re.sub(r' [(]FT2232H channel .[)]', '', ', '.join(test['parts']))} | {fixture_text(test)} | **Yes** | {hil_text(test)} |" for test in some]
    return "\n".join(lines)


def tool_table(kind: str) -> str:
    """Return the programs of the checklist that are installed in this way."""
    code = lambda text: f"`{text.partition('     #')[0]}`"  # noqa: E731
    chosen = {
        "automatic": ("Package", [(item, code(item.package) + (f" from `{item.repository}`" if item.repository else "")) for item in ITEMS if item.package]),
        "download": ("Download page and file", [(item, f"[Open]({item.download}), `{item.file}`") for item in ITEMS if item.file]),
        "own": ("How", [(item, code(item.how) if item.how.startswith(("bash", "sudo", "lnxdev-")) else item.how) for item in ITEMS if item.how]),
        "permission": ("Command", [(item, code(item.permission)) for item in ITEMS if item.permission]),
    }
    title, rows = chosen[kind]
    links = {"gh": "github-docker-setup.md#gh", "crontab": "github-docker-setup.md#github-issues"}  # what these need besides the package
    lines, group = [f"| Group | Program | What you need it for | {title} |", "|---|---|---|---|"], ""
    for item, how in rows:
        lines.append(f"| {f'**{item.group}**' if item.group != group else ''} | `{item.name}` | {f'[{item.purpose}]({links[item.name]})' if item.name in links else item.purpose} | {how} |")
        group = item.group
    return "\n".join(lines)


def package_list() -> str:
    """Return the packages of Ubuntu, in the same groups as in the checklist."""
    lines, group = [
        "# Packages of Ubuntu that the server uses. Written by scripts/list_tests.py from mcp/main_mcp/checklist.py: do not edit it by hand.",
        "# Only what is missing:  lnxdev-cli config --check --install",
        "# All of them:           sed 's/#.*//' requirements-apt.txt | xargs sudo apt install --no-install-recommends",
    ], ""  # fmt: skip
    for item in ITEMS:
        if item.package:
            if item.group != group:
                lines += ["", f"# {item.group}"]
            group = item.group
            if item.repository:
                lines.append(f"# first: sudo add-apt-repository {item.repository}")
            lines.append(f"{item.package}  # " + (f"{item.name}: " if item.name != item.package else "") + item.purpose)
    return "\n".join(lines) + "\n"


def short_list(names: list[str]) -> str:
    """Return sorted CT_IDs or DV_IDs, with "to" only between numbers that follow each other."""
    runs: list[list[str]] = []
    for name in names:
        group, number = name.rsplit("-", 1)
        if runs and runs[-1][-1] == f"{group}-{int(number) - 1:03}":
            runs[-1].append(name)
        else:
            runs.append([name])
    texts, before = [], ""
    for run in runs:
        group = run[0].rsplit("-", 1)[0]
        ends = [run[0] if group != before else run[0].rsplit("-", 1)[1]] + ([run[-1].rsplit("-", 1)[1]] if len(run) > 1 else [])
        texts.append((" to " if len(run) > 2 else ", ").join(f"`{end}`" for end in ends))
        before = group
    return ", ".join(texts)


def fixture_table(tests: list[dict], root: Path) -> str:
    lines = ["| Fixture | Combines | hil | Tried with real hardware | Tests |", "|---|---|---|---|---|"]
    for meta in read_fixtures(root / "mcp" / "pytest"):
        names = [test["test_id"] for test in tests if test.get("fixture_id") == meta["fixture_id"]]
        shown = short_list(names) or "-"
        parts = " + ".join(names_of(meta))
        hil = meta["modes"]["hil"]
        state = "Not needed" if is_simulation(meta) else "**Yes**" if hil["enabled"] else "Not yet"
        tried = f"**Passed**, {hil['tried']}" if "tried" in hil else "No" if hil["enabled"] else "-"
        lines.append(f"| `{meta['fixture_id']}` | {parts} | {state} | {tried} | {shown} |")
    return "\n".join(lines)


def designs_of(root: Path) -> list[tuple[str, dict]]:
    return sorted(tomllib.loads((root / "mcp" / "pipeline_runner" / "hw_ids.toml").read_text(encoding="utf-8")).items())


def hw_table(root: Path) -> str:
    """Return each version of a design with what it is, what has changed, and its tests."""
    lines = ["| HW_ID | BOARD_ID | What it is | Based on | Changes | Tests |", "|---|---|---|---|---|---|"]
    for name, entry in designs_of(root):
        based_on = f"`{entry['based_on']}`" if "based_on" in entry else "-"
        lines.append(f"| `{name}` | {f"`{entry['board']}`" if "board" in entry else 'Not in a board yet'} | {entry['description']} | {based_on} | {entry.get('changes', '-')} | {short_list(sorted(entry['tests']))} |")
    return "\n".join(lines)


def replace_options(form: str, name: str, options: list[str]) -> str:
    pattern = rf"(^    id: {name}\n.*?^      options:\n)(?:^        - [^\n]+\n)+"
    lines = "".join(f"        - {option}\n" for option in options)
    text, count = re.subn(pattern, lambda match: match[1] + lines, form, count=1, flags=re.MULTILINE | re.DOTALL)
    assert count == 1, f"The form has no list {name}"
    return text


def updated(root: Path = ROOT) -> dict[Path, str]:
    """Return the text that the files should have."""
    tests = read_tests(root / "mcp" / "pytest")
    board_tests = [test for test in tests if test["test_id"].startswith("CT-")]  # for a design, an issue asks for its HW_ID
    pipelines = sorted({path.parent.name for path in (root / "mcp" / "pipeline_runner").glob("*/*.toml")})
    form = FORM.read_text(encoding="utf-8")
    settings = tomllib.loads((root / "mcp" / "pytest" / "tests.toml").read_text(encoding="utf-8"))
    groups = Counter(test["test_id"].rsplit("-", 1)[0] for test in board_tests)  # a group of one test is only this test
    names = [f"{name}-*" for name, count in sorted(groups.items()) if count > 1] + [test["test_id"] for test in board_tests]
    form = replace_options(form, "test_id", ["All tests", *settings["test_groups"], *names])
    table = "".join(f"        {line}\n" for line in form_table(board_tests))
    form = re.sub(r"^        \| CT_ID \|.*?(?=^\s*$)", lambda _: table, form, count=1, flags=re.MULTILINE | re.DOTALL)
    table_of_pipelines = "".join(f"        {line}\n" for line in pipeline_table(root / "mcp" / "pipeline_runner"))
    other = replace_options(PIPELINE_FORM.read_text(encoding="utf-8"), "pipeline", pipelines)
    other = re.sub(r"^        \| PIPELINE_ID \|.*?(?=^\s*$)", lambda _: table_of_pipelines, other, count=1, flags=re.MULTILINE | re.DOTALL)
    texts = {FORM: form, PIPELINE_FORM: other}
    texts |= {path: path.read_text(encoding="utf-8") for path in (CI_CD_FORM, PIPELINE_PAGE)}
    for name, rows in zip(("CI_ID", "CD_ID"), id_rows(root)):
        text = replace_options(texts[CI_CD_FORM], name.lower(), [f"No {name[:2]}", *(row[0] for row in rows)])  # GitHub does not allow "None"
        texts[CI_CD_FORM] = replace_table(text, name, rows)
        table = "\n".join(f"| `{row[0]}` | {' | '.join(row[1:])} |" for row in rows)
        pattern = rf"(<!-- ids:{name} -->\n\n\|[^\n]*\n\|[^\n]*\n).*?\n*(<!-- /ids:{name} -->)"
        texts[PIPELINE_PAGE], count = re.subn(pattern, lambda match: f"{match[1]}{table}\n\n{match[2]}", texts[PIPELINE_PAGE], flags=re.DOTALL)
        assert count == 1, f"{PIPELINE_PAGE} has no table for {name}"
    designs = sorted(((name, entry) for name, entry in designs_of(root) if entry.get("tests")), key=lambda design: (design[1]["board"], design[0]))
    texts[HW_FORM] = replace_options(HW_FORM.read_text(encoding="utf-8"), "hw_id", [f"{entry['board']}, {name}" for name, entry in designs])
    texts[HW_FORM] = replace_table(texts[HW_FORM], "BOARD_ID", [[entry["board"], name, "FPGA" if all(test.startswith("DV-RTL-") for test in entry["tests"]) else "PCB", entry["description"], short_list(sorted(entry["tests"]))] for name, entry in designs])
    for path in sorted(path for folder in PAGES for path in folder.glob("*.md")):
        page = path.read_text(encoding="utf-8")
        page = re.sub(r"(<!-- tests:(\w+) -->\n).*?(<!-- /tests:\2 -->)",
                      lambda match: f"{match[1]}\n{page_table(tests, match[2])}\n\n{match[3]}", page, flags=re.DOTALL)  # fmt: skip
        texts[path] = re.sub(r"(<!-- fixtures -->\n).*?(<!-- /fixtures -->)",
                             lambda match: f"{match[1]}\n{fixture_table(tests, root)}\n\n{match[2]}", page, flags=re.DOTALL)  # fmt: skip
        texts[path] = re.sub(r"(<!-- hw-ids -->\n).*?(<!-- /hw-ids -->)", lambda match: f"{match[1]}\n{hw_table(root)}\n\n{match[2]}", texts[path], flags=re.DOTALL)
    texts[TOOLS] = re.sub(r"(<!-- tools:(\w+) -->\n).*?(<!-- /tools:\2 -->)",
                          lambda match: f"{match[1]}\n{tool_table(match[2])}\n\n{match[3]}", TOOLS.read_text(encoding="utf-8"), flags=re.DOTALL)  # fmt: skip
    texts[PACKAGES] = package_list()
    return texts


if __name__ == "__main__":
    wrong = {path: text for path, text in updated().items() if path.read_text(encoding="utf-8") != text}
    if "--check" not in sys.argv:
        for changed, new in wrong.items():
            changed.write_text(new, encoding="utf-8", newline="\n")
    for changed in wrong:
        print(f"{'out of date' if '--check' in sys.argv else 'updated'}: {changed.relative_to(ROOT)}")
    sys.exit(bool(wrong) and "--check" in sys.argv)
