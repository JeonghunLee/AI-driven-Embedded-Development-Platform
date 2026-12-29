"""The tests in mcp/pytest, read from their files. It needs no other package, because scripts/list_tests.py uses it too."""

import ast
import copy
import functools
from pathlib import Path

DESIGN_PIPELINES = ("PL-Filter-DV-MULTI-Design-001", "PL-AM62A7_Custom-DV-MULTI-Design-001", "PL-ESP32_S3_Custom-DV-MULTI-Design-001", "PL-FPGA-DV-RTL-Logic-001")  # they only read the files of a design, so an issue can ask for them without an entry in the settings
SINGLE = {"interface": "interfaces", "equipment": "equipments", "tool": "tools", "profiler": "profilers"}


def _constants(path: Path, name: str) -> list[dict]:
    return [
        ast.literal_eval(node.value)
        for node in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == name
    ]


def read_fixtures(folder: Path) -> list[dict]:
    """Return FIXTURE_META of each fixture."""
    return [meta for path in sorted(folder.glob("fixtures/fixture_*.py")) for meta in _constants(path, "FIXTURE_META")]


def is_simulation(meta: dict) -> bool:
    """Only programs that calculate: there is no hardware that could be used."""
    return not meta["interfaces"] and not meta["equipments"]


def names_of(meta: dict) -> list[str]:
    """Return the functions that a fixture combines, from its interfaces, equipments, tools, and profilers.

    Something with several functions names those that are used, such as the oscilloscope of a Digilent.
    """
    functions = meta.get("functions", {})
    parts = [name for kind in SINGLE.values() for name in meta.get(kind, [])]
    return [f"{name} {function}".strip() for name in parts for function in functions.get(name, [""])]


def tools_of(marker: dict, meta: dict) -> list[str]:
    """Return the tools and profilers of a test. A fixture can have more than one test needs: then the marker names its own with uses."""
    return list(marker.get("uses") or meta.get("tools", []) + meta.get("profilers", []))


def read_single_parts(folder: Path) -> dict[str, dict]:
    """Return PARTS: what a test can use alone, without a fixture."""
    path = folder / "single_parts.py"
    return _constants(path, "PARTS")[0] if path.is_file() else {}


def read_terms(folder: Path) -> dict[str, str]:
    """Return TERMS: the meaning of the words that the results explain."""
    path = folder / "terms.py"
    return next(iter(_constants(path, "TERMS")), {}) if path.is_file() else {}


def parts_of(marker: dict, fixtures: dict[str, dict], single: dict[str, dict]) -> dict:
    """Return FIXTURE_META of a test. A test with a single part has no fixture, and names the part in its marker."""
    if fixture := marker.get("fixture_id"):
        return fixtures[fixture]
    parts = {kind: [marker[field]] if field in marker else [] for field, kind in SINGLE.items()}
    part = single[next(marker[field] for field in SINGLE if field in marker)]
    modes = {"mock": {"enabled": True}, "hil": {"enabled": part["hil"]}}
    return parts | {"fixture_id": "", "modes": modes, "instrument": part.get("instrument", ""), "channel": part.get("channel", ""), "board": part.get("board", [])}


def read_tests(folder: Path) -> list[dict]:
    """Return the ct markers of the tests, and whether they have a hil mode, without running anything."""
    files = tuple((str(path), (stat := path.stat()).st_mtime_ns, stat.st_size) for path in sorted([*folder.glob("*.*"), *folder.glob("fixtures/*.py"), *folder.glob("test_cases/*.py")]))
    return copy.deepcopy(_read_tests(folder, files))


@functools.lru_cache(maxsize=2)
def _read_tests(folder: Path, files: tuple) -> list[dict]:
    """files changes with each of them, so they are read again."""
    fixtures = {meta["fixture_id"]: meta for meta in read_fixtures(folder)}
    single, terms, tests = read_single_parts(folder), read_terms(folder), []
    for path in folder.glob("test_cases/test_*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "ct":
                values = {word.arg: ast.literal_eval(word.value) for word in node.keywords}
                values["terms"] = {word: terms[word] for word in values.get("terms", []) if word in terms}
                fixture = parts_of(values, fixtures, single)
                simulation = "fixture_id" in values and is_simulation(fixture)
                parts = names_of(fixture | {"tools": tools_of(values, fixture), "profilers": []})
                tests.append(values | {"parts": parts, "simulation": simulation, "hil": fixture["modes"]["hil"]["enabled"], "instrument": fixture.get("instrument", ""), "board": fixture.get("board", [])})
    return sorted(tests, key=lambda test: test["test_id"])


def group_of(test: dict) -> str:
    return test["test_id"].split("-")[1]


def hil_text(test: dict) -> str:
    if not test["hil"]:
        return "Not needed" if test.get("simulation") else "Not yet"
    if "wiring" in test:
        return f"Needs wires: {test['wiring']}"
    return f"Drives {test['outputs']}" if "outputs" in test else "**Yes**"
