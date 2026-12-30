"""Check that the documents agree with the source: people and AI agents work from them.

    python scripts/check_docs.py

It finds commands, their options, MCP tools and their number, IDs, settings, fields of the results and of the issue forms, pages without an entry in the menu or with another name than there, modules, scripts, and pipelines that do not exist or are missing, wrong numbers of tests,
old names, and links with another name than the menu. It also finds pictures that are not readable in the dark mode, options of a step, tools for --with, virtual boards, and examples
of settings that the source has and the lists in the documents do not.
"""

import ast
import hashlib
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD_WORDS = {"Set Up": "Setup", "Set up": "Setup, or Create", "Supported Tests": "Pytest", "Repeat Tests]": "GitHub Issue-driven Workflow]", "Repeat with GitHub Issues": "GitHub Issue-driven Workflow"}
WRONG_LETTERS = {  # what begins with PL- is a pipeline, and with BD- a board
    r"pipeline_runner/(?!PL-|<)[\w-]+/|lnxdev-cli run (?!PL-|CI-|CD-|CT-|DV-|HW-|smoke|<|\")\w[\w-]*|BD-[\w<>-]+\.sh|pipeline:(?!PL-|<)\w[\w-]*|\[pipelines\.(?!PL-)|pipeline_runner/<name>": "PL- in the name of the pipeline",
    r"\[(?:devices|target)\.(?!BD-|NoBoard|<)[\w-]+|devices\.PL-|device = \"(?!BD-|NoBoard|<)|PL-[\w<>-]+\.cfg|<board>\.cfg|result/PL-": "BD- in the name of the board",
}
BOX_LINES = 12  # of a box that is always open
ROW_NODES = 6  # of a picture in one straight row
MENU_ENTRIES = 15  # headings of the levels 2 and 3 on one page
ALL_MCPS = ("Build", "Profiling", "Target Board", "Debug", "Equipment", "Local LLM", "Patch", "Docker", "Monitor", "CLI", "GitHub")  # a picture of all Sub MCPs has each of them
MENU_TOPICS = 7  # headings of the level 2: more of them belong into groups
MENU_NAMES = {"Install Tools": "Tool Installation", "Debug in VS Code": "VS Code Debugging", "Pipeline": "Pipeline Runner", "Workspace": "Environment Verification", "Profiling": "Profilers", "Install and Connect": "Linux Server Setup"}  # or in small letters


def read(path: str | Path) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def pages_of_the_site() -> list[Path]:
    return [path for path in (ROOT / "docs").rglob("*.md") if path.name != "SKILL.md"]  # that is for the writers


def tools() -> set[str]:
    """Return the names of the MCP tools in the source."""
    functions = [node for node in ast.walk(ast.parse(read("mcp/main_mcp/server.py"))) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)]
    return {node.name for node in functions if any(ast.unparse(entry).startswith("mcp.tool") for entry in node.decorator_list)}


def missing() -> list[str]:
    """Return the modules, scripts, commands, and pipelines without a line in the documents, and wrong numbers of tests."""
    structure, pipelines = read("docs/source-structure.md"), read("docs/tools/pipeline-runner.md")
    found = [f"docs/source-structure.md: {path.relative_to(ROOT).as_posix()} is missing"
             for folder in ("mcp/main_mcp", "mcp/sub_mcp", "mcp/pipeline_runner", "scripts") for path in sorted((ROOT / folder).rglob("*"))
             if path.suffix in (".py", ".sh") and not path.name.startswith("__") and path.stem != path.parent.name and f"{path.name}`" not in structure]
    commands = tomllib.loads(read("pyproject.toml"))["project"]["scripts"]
    found += [f"docs/source-structure.md: the command {name} is missing" for name in commands if f"`{name}`" not in structure]
    found += [f"docs/tools/pipeline-runner.md: the pipeline {path.stem} is missing" for path in sorted((ROOT / "mcp/pipeline_runner").glob("*/*.toml"))
              if path.stem == path.parent.name and not re.search(rf"^\| \**`{path.stem}`\** \|", pipelines, re.MULTILINE)]
    source = "".join(path.read_text(encoding="utf-8") for path in (ROOT / "mcp/pytest/test_cases").rglob("*.py"))
    tests = Counter(name.split("-")[1] for name in set(re.findall(r'test_id="((?:CT|DV)-[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?-\d+)"', source)))
    for path in sorted(pages_of_the_site()):
        for number, line in enumerate(read(path).split("\n"), 1):
            for group, count in re.findall(r"`(?:CT|DV)-([A-Z0-9]+)-\*`.*?\b\d+ of (\d+) (?:tests|passed)", line):
                if int(count) != tests[group]:
                    found.append(f"{path.relative_to(ROOT).as_posix()}:{number}: there are {tests[group]} tests {group}-*, not {count}")
    return found


def options() -> list[str]:
    """Return the options of commands and scripts that no document names."""
    pages = "".join(read(path) for path in [*ROOT.glob("*.md"), *pages_of_the_site(), *(ROOT / "mcp").rglob("*.md")])
    found = []
    for path in sorted([*(ROOT / "mcp").rglob("*.py"), *(ROOT / "scripts").glob("*.py")]):
        if "unittest" in path.parts:
            continue
        for node in ast.walk(ast.parse(read(path))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
                names = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and str(arg.value).startswith("--")]
                found += [f"{path.relative_to(ROOT).as_posix()}:{node.lineno}: no document names the option {name}" for name in names
                          if not re.search(rf"(?<![\w-]){name}(?![\w-])", pages)]
    return found


def with_snippets(path: str) -> str:
    """Return a page with the parts of other pages that it shows."""
    def part(match: re.Match) -> str:
        return read(match[1]).split(f"[start:{match[2]}]", 1)[1].split(f"[end:{match[2]}]", 1)[0]

    return re.sub(r'--8<-- "([\w./-]+\.md):([\w-]+)"', part, read(path))


def commands_and_settings() -> list[str]:
    """Return the options of lnxdev-cli and the keys of server.toml that their own page does not name."""
    page, found = with_snippets("docs/specification/cli-commands.md"), []
    source = ast.parse(read("mcp/sub_mcp/cli/cli.py"))
    names = {node.value for node in ast.walk(source) if isinstance(node, ast.Constant) and re.fullmatch(r"(main_mcp|sub_mcp|pipeline_runner)(\.\w+)+", str(node.value))}
    for name in sorted(names):
        for node in ast.walk(ast.parse(read(f"mcp/{name.replace('.', '/')}.py"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
                given = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and str(arg.value).startswith("-")]
                found += [f"docs/specification/cli-commands.md: the option {option} of {name} is missing" for option in given
                          if option != "--dir" and not re.search(rf"(?<![\w-]){option}(?![\w-])", page)]  # only systemd uses --dir
    page = with_snippets("docs/specification/configuration.md")
    keys = fields_of("mcp/main_mcp/config.py", {"DbBranchConfig", "LocalLlmConfig", "IssuesConfig", "PatchesConfig"}) | {"toolsets"}
    keys |= {key for key, value in tomllib.loads(read("mcp/configs/server.toml")).items() if not isinstance(value, dict)} | set(tomllib.loads(read("mcp/configs/server.toml"))["folders"])
    return found + [f"docs/specification/configuration.md: the key {key} is missing" for key in sorted(keys) if f"`{key}`" not in page]


def fields_of(path: str, names: set[str]) -> set[str]:
    """Return the fields of these dataclasses."""
    classes = [node for node in ast.walk(ast.parse(read(path))) if isinstance(node, ast.ClassDef) and node.name in names]
    return {entry.target.id for node in classes for entry in node.body if isinstance(entry, ast.AnnAssign) and not entry.target.id.startswith("_")}


def keys_of(path: str, key: str) -> set[str]:
    """Return the keys of the dictionaries in the source that have this one."""
    found = [{entry.value for entry in node.keys if isinstance(entry, ast.Constant)} for node in ast.walk(ast.parse(read(path))) if isinstance(node, ast.Dict)]
    return set().union(*(keys for keys in found if key in keys))


def specification() -> list[str]:
    """Return what the pages of System Specification do not name, and the pages that are not in the menu."""
    runner, folder = "mcp/pipeline_runner", "docs/specification"
    results = fields_of(f"{runner}/pipeline.py", {"Issue", "StepReport", "PipelineReport"}) | fields_of(f"{runner}/bugs.py", {"Bug", "Patch"})
    results |= fields_of(f"{runner}/results.py", {"Statistics"}) | fields_of(f"{runner}/test_results.py", {"TestStatistics"})
    results |= keys_of(f"{runner}/results.py", "sec_run_interval") | keys_of(f"{runner}/builds.py", "sha256")
    settings = {name if not isinstance(value, dict) else f"[{name}]" for name, value in tomllib.loads(read("mcp/configs/server.toml")).items()}
    settings |= set(re.findall(r"^# (\[\w+\])$", read("mcp/configs/server.toml"), re.MULTILINE))
    forms = {label.strip("\"'") for form in ("ct", "pl", "ci_cd", "hw", "pt") for label in re.findall(r"^      label: (.+)$", read(f".github/ISSUE_TEMPLATE/{form}_request.yml"), re.MULTILINE)}
    found = []
    for page, names, quote in ((f"{folder}/result-data-format.md", results, "`"), (f"{folder}/configuration.md", settings, "`"), (f"{folder}/github-issue-forms.md", forms, "")):
        found += [f"{page}: {name} is missing" for name in sorted(names) if f"{quote}{name}{quote}" not in read(page)]
    page = "docs/tools/device-locks.md"  # as a line of a table, not only in an example
    listed = {name for line in read(page).split("\n") if line.startswith("| ") for name in re.findall(r"`(\w+)`", line.split(" | ")[0])}
    found += [f"{page}: the setting {name} is missing in the tables" for name in sorted(fields_of("mcp/main_mcp/config.py", {"DeviceEntry"}) - {"names", "file"} - listed)]  # these two are found by the server
    menu = read("mkdocs.yml")
    pages = [path.relative_to(ROOT / "docs").as_posix() for path in sorted(pages_of_the_site())]
    for name, page in re.findall(r"^ +- \"?(.+?)\"?: ([\w/-]+\.md)$", menu, re.MULTILINE):  # people find a page by the same name everywhere
        title = read(f"docs/{page}").split("\n", 1)[0].removeprefix("# ")
        found += [f"mkdocs.yml: the menu says {name}, and the title of {page} is {title}"] if name not in (title, title.removeprefix("VS Code "), "Overview") else []
        words = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        if Path(page).stem not in ("overview", "index") and not set(Path(page).stem.split("-")) <= set(words.split("-")):
            found.append(f"docs/{page}: its name must have the words of its title: {words}.md")
    return found + [f"mkdocs.yml: {page} is not in the menu" for page in pages if f": {page}\n" not in menu and not re.match(r"tests/[^/]+/", page)]


def ids_and_counts() -> list[str]:
    """Return the IDs in the documents that do not exist, and a wrong number of MCP tools."""
    tests = "".join(read(path) for path in (ROOT / "mcp/pytest").rglob("*.py"))
    known = set(re.findall(r"\b(?:(?:CT|DV)-[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?|FIXTURE)-\d{3}\b", tests)) | set(tomllib.loads(read("mcp/pipeline_runner/ci_cd_ids.toml")))
    found = []
    for path in sorted([*ROOT.glob("*.md"), *pages_of_the_site()]):
        for number, line in enumerate(read(path).split("\n"), 1):
            if "Planned" in line or "are not used" in line or re.match(r"\| `CT-.*`DV-", line):  # not written yet, removed, or the old name of a test
                continue
            wrong = set(re.findall(r"\b(?:(?:CT|DV|CI|CD)-[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?|FIXTURE)-\d{3}\b", line)) - known
            found += [f"{path.relative_to(ROOT).as_posix()}:{number}: {name} does not exist" for name in sorted(wrong) if name.split("-")[1] not in ("APP", "NAME")]  # examples
    page = read("docs/tools/overview.md")
    rows = Counter(re.findall(r"^\| \**([\w ]+?)\** \| `[a-z_]+` \|", page, re.MULTILINE))
    counts = {name: int(count) for name, count in re.findall(r"^\| \**\[([\w ]+)\]\([^)]*\)\** \| (\d+) \|", page, re.MULTILINE)}
    if rows != counts or f"**{len(tools())} tools**" not in page:
        found.append(f"docs/tools/overview.md: there are {len(tools())} tools: {dict(rows)}")
    return found


def dockerfiles() -> list[str]:
    """A version of a Dockerfile never changes, so that an old build can be repeated."""
    folder = ROOT / "target_dockers"
    known = dict(reversed(line.split()) for line in read("target_dockers/versions.txt").splitlines() if not line.startswith("#"))
    found = [f"target_dockers/versions.txt: {name} does not exist, but a version always stays" for name in known if not (folder / name).is_file()]
    for path in sorted(folder.glob("Dockerfile*")):
        text = re.sub(rb"^# *projects:.*\n", b"", path.read_bytes().replace(b"\r\n", b"\n"), flags=re.MULTILINE)  # as mcp/pipeline_runner/docker_build.py
        if not re.fullmatch(r"Dockerfile\.(host|target)\.[\w-]+\.\d+(\.\d+)*", path.name):
            found.append(f"target_dockers/{path.name}: the name must be Dockerfile.host.<name>.<version> or Dockerfile.target.<name>.<version>")
        elif known.get(path.name) != (checksum := hashlib.sha256(text).hexdigest()):
            found.append(f"target_dockers/{path.name}: " + ("was changed: make a new file with a higher version" if path.name in known else f"add to versions.txt: {checksum}  {path.name}"))
    return found


def lists_of_the_source() -> list[str]:
    """Return what the source can do, and the lists in the documents that people and agents choose from do not have."""
    def constants(path: str, names: set[str]) -> dict[str, object]:
        nodes = [node for node in ast.parse(read(path)).body if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)]
        return {node.targets[0].id: ast.literal_eval(node.value) for node in nodes if node.targets[0].id in names}

    source, runner = read("mcp/pipeline_runner/step.py"), "mcp/pipeline_runner/README.md"
    steps = sorted(set(re.findall(r"--[a-z][a-z0-9-]*", source)))
    profilers = constants("mcp/main_mcp/config.py", {"PROFILERS"})["PROFILERS"]
    boards = sorted(set(re.findall(r'"(qemu-(?!system)[a-z0-9-]+-?[a-z0-9]*)"', read("mcp/main_mcp/config.py") + read("mcp/sub_mcp/boards/qemu.py"))) - {"qemu-spawner"})
    parts = [node.name for node in ast.parse(read("mcp/pytest/single_parts.py")).body if isinstance(node, ast.FunctionDef) and any("fixture" in ast.unparse(entry) for entry in node.decorator_list)]
    line = next(entry for entry in read("mcp/pytest/README.md").split("\n") if "single_parts.py" in entry)
    skill = {match[1]: match[0] for match in re.finditer(r"^\| `([\w-]+)` \|.*$", read("mcp/configs/SKILL.md"), re.MULTILINE)}
    found = [f"{page}: the option {name} of step is missing" for page in (runner, "docs/tools/pipeline-runner.md") for name in steps if not re.search(rf"{name}(?![\w-])", read(page))]
    for path in sorted([*ROOT.glob("*.md"), *pages_of_the_site(), *(ROOT / "mcp").rglob("*.md")]):  # people copy these commands
        for number, text in enumerate(read(path).split("\n"), 1):
            for command in re.findall(r"\bstep (?:[a-z][\w-]* +)?(--[^`#]*)", text):
                name = re.match(r"--[a-z0-9-]*", command)[0]
                found += [f"{path.relative_to(ROOT).as_posix()}:{number}: step has no option {name}"] if name not in steps else []
    found += [f"{page}: the tool {name} of --with is missing" for page in (runner, "docs/tools/pipeline-runner.md") for name in profilers
              if not any(f"`{name}`" in entry or f"--with {name}" in entry for entry in read(page).split("\n") if "--with" in entry)]
    found += [f"{page}: the virtual board {name} is missing" for page in ("README.md", "mcp/configs/SKILL.md") for name in boards if f"`{name}`" not in read(page)]
    found += [f"mcp/pytest/README.md: the part {name} of single_parts.py is missing" for name in parts if not re.search(rf"\b{name}\b", line)]
    for path in sorted((ROOT / "mcp/configs/examples").glob("*/target_boards.toml")):
        found += [f"mcp/configs/SKILL.md: the example {path.parent.name} has {name}" for name in tomllib.loads(path.read_text(encoding="utf-8"))["target"]
                  if name != path.parent.name and f"`{name}`" not in skill.get(path.parent.name, "")]
        found += [f"mcp/configs/SKILL.md: the example {path.parent.name} is missing"] if path.parent.name not in skill else []
    return found


def pictures_and_examples() -> list[str]:
    """Return the pictures without an explanation, the examples with a wrong syntax, and the pages that do not say what comes next."""
    found = []
    for path in sorted(pages_of_the_site()):
        name, page = path.relative_to(ROOT).as_posix(), read(path)
        if re.match(r"docs/tests/[^/]+/", name):  # a page of a result, written by a program
            continue
        found += [f"{name}:{page[:entry.start()].count(chr(10)) + 1}: the picture has no explanation below it" for entry in re.finditer(r"```mermaid\n(?:(?!```).)*```\n\s*(?=#|\Z)", page, re.DOTALL)]
        for entry in re.finditer(r"^( *)```toml[^\n]*\n(.*?)^\1```", page, re.DOTALL | re.MULTILINE):  # people copy the examples
            try:
                tomllib.loads("\n".join(line.removeprefix(entry[1]) for line in entry[2].split("\n")))
            except tomllib.TOMLDecodeError as exc:
                found.append(f"{name}:{page[:entry.start()].count(chr(10)) + 1}: the example is no TOML: {exc}")
        for entry in re.finditer(r"^ *```mermaid\n(.*?)```", page, re.DOTALL | re.MULTILINE):
            shown = entry[1].lower()
            if all(f"{kind} mcp" in shown for kind in ("build", "profiling", "equipment")):
                found += [f"{name}:{page[:entry.start()].count(chr(10)) + 1}: the picture of the Sub MCPs lacks the {kind} MCP" for kind in ALL_MCPS if f"{kind} mcp".lower() not in shown]
            where, picture = f"{name}:{page[:entry.start()].count(chr(10)) + 1}", entry[1]
            nodes = set(re.findall(r'\b(\w+)(?:\[|\(|\{)+"', picture))
            starts = re.findall(r"\b(\w+)(?:[\[({]+\"[^\"]*\"[\])}]+)? *(?=[-=.<]+[->])", picture)
            found += [f"{where}: the picture needs colors and an emphasis: classDef, and focus with stroke-width:4px"] if "classDef" not in picture or not re.search(r"stroke-width:[45]px", picture) else []
            plain = [group for group in re.findall(r"^\s*subgraph (\w+)", picture, re.MULTILINE) if not re.search(rf"style (?:\w+,)*{group}\b|class (?:\w+,)*{group}\b", picture)]
            found += [f"{where}: the group {', '.join(plain)} needs a style with a transparent fill"] if plain else []
            ends = re.findall(r"[-=.]>(?:\|[^|]*\|)? *(\w+)", picture)
            if len(nodes) > ROW_NODES and len(ends) == len(set(ends)) and "subgraph" not in picture and "&" not in picture and len(starts) == len(set(starts)) == len(nodes) - 1:
                found.append(f"{where}: {len(nodes)} nodes in one straight row: group them with subgraph")
        for entry in re.finditer(r"^\|.*\n\|[ :|-]+\n((?:\|.*\n?)+)", page, re.MULTILINE):  # a table with most of the Sub MCPs has all of them
            first = {match[1] for row in entry[1].splitlines() if (match := re.match(r"\|[ *\[]*([\w ]+?) MCP\b", row))}
            if len(first & set(ALL_MCPS)) > len(ALL_MCPS) // 2 and not entry[0].startswith("| MCP | Tool |"):  # three have no tool
                found += [f"{name}:{page[:entry.start()].count(chr(10)) + 1}: the table of the Sub MCPs lacks the {kind} MCP" for kind in ALL_MCPS if kind not in first]
        for number, line in enumerate(page.split("\n"), 1):  # Material makes the text light in the dark mode, so it needs a transparent fill
            if re.search(r"\*\*\w{1,4}\*\*[a-z]|[a-z]\*\*\w{1,4}\*\*", line):
                found.append(f"{name}:{number}: bold letters inside a word are shown as **: write <b>P</b>ipeline")
            if re.match(r"\s*(classDef|style) ", line) and re.search(r"fill:#(?![0-9a-fA-F]{8}\b)|[ ,]color:", line):
                found.append(f"{name}:{number}: the text of the picture is not readable in the dark mode: use a transparent fill such as #1c7ed633, and no color")
        for entry in re.finditer(r'^( *)!!! (?:info|note|tip|question|example)\b(?!.*How to read the picture).*\n((?:\1 {4}.*\n|[ \t]*\n)*)', page, re.MULTILINE):
            if (lines := sum(bool(line.strip()) for line in entry[2].split("\n"))) > BOX_LINES:
                found.append(f"{name}:{page[:entry.start()].count(chr(10)) + 1}: this box has {lines} lines: close it with ???")
        found += [
            f"{name}:{page[:entry.start()].count(chr(10)) + 1}: the title of a closed box is '<short title>: <short description>'"
            for entry in re.finditer(r'^ *\?\?\?\+? \w+(?: "(?:[^":]|:(?! ))*")? *$', page, re.MULTILINE)
        ]
        found += [f"{name}:{page[:entry.start()].count(chr(10)) + 1}: a table directly below the heading: write a sentence between them" for entry in re.finditer(r"^#{2,6} .*\n\s*\|", page, re.MULTILINE)]
        headings = re.findall(r"^#{2,3} ", re.sub(r"^( *)(`{3,}).*?^\1\2`*$", "", page, flags=re.DOTALL | re.MULTILINE), re.MULTILINE)
        entries, topics = len(headings), headings.count("## ")
        found += [f"{name}: {topics} headings with ##: put them into groups, at most {MENU_TOPICS}, see docs/SKILL.md"] if topics > MENU_TOPICS else []
        found += [f"{name}: On this page has {entries} entries, more than one screen shows: at most {MENU_ENTRIES}, see docs/SKILL.md"] if entries > MENU_ENTRIES else []
        if '!!! success "Next"' not in page and not name.startswith("docs/tests/"):
            found.append(f'{name}: the box "Next" is missing')
    config = "docs/specification/configuration.md"  # each part links to its line in the file
    for table, file, number in re.findall(r"\[`([^`]+)` in [\w.]+\]\([^)]*/blob/main/([\w./]+)#L(\d+)\)", read(ROOT / config)):
        line = read(ROOT / file).split("\n")[int(number) - 1 : int(number)]
        found += [f"{config}: {table} is not in line {number} of {file}"] if table not in "".join(line) else []
    linked = {(path.parent / link).resolve() for path in pages_of_the_site() for link in re.findall(r"\]\(([^)#\s:]+\.md)", read(path)) if (path.parent / link).resolve() != path.resolve()}
    found += [f"docs/{name}: no other page links to it" for path in sorted(pages_of_the_site()) if path.resolve() not in linked and not re.match(r"tests/[^/]+/", name := path.relative_to(ROOT / "docs").as_posix())]
    return found


def steps_of_the_pipelines() -> list[str]:
    """Return what the script of a pipeline does, and its README does not say: each step, its IDs, and the board."""
    found = []
    for script in sorted((ROOT / "mcp/pipeline_runner").glob("PL-*/PL-*.sh")):
        text = re.sub(r"^\s*#.*$", "", script.read_text(encoding="utf-8"), flags=re.MULTILINE)
        rows = re.findall(r"^\| `([\w-]+)` \|", page := read(script.parent / "README.md"), re.MULTILINE)
        steps = re.findall(r"^\s*(?:step|look) +([a-z][\w-]*)", text, re.MULTILINE)
        ids = set(re.findall(r"\b(?:CI|CD|CT|DV)-[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?-(?:\d+|\*)", text))
        board = tomllib.loads(script.with_suffix(".toml").read_text(encoding="utf-8")).get("device")
        where = script.parent.relative_to(ROOT).as_posix() + "/README.md:"
        found += [f"{where} the steps are {', '.join(steps)}"] if rows != steps else []
        found += [f"{where} the format of SKILL.md needs: {part}" for part in (f"# {script.stem}\n", f"Ask the AI agent to run `{script.stem}`", "## Steps\n\nBoard: ", "| Step | What it does | ID |") if part not in page]
        found += [f"{where} the ID {name} is missing" for name in sorted(ids) if f"`{name}`" not in page]
        found += [f"{where} the board {board} is missing"] if board and f"`{board}`" not in page else []
    return found


def problems() -> list[str]:
    commands, found = set(tomllib.loads(read("pyproject.toml"))["project"]["scripts"]), []
    pages = [*ROOT.glob("*.md"), *pages_of_the_site(), *(ROOT / "mcp").rglob("*.md")]
    for path in sorted(pages):
        for number, line in enumerate(read(path).split("\n"), 1):
            where = f"{path.relative_to(ROOT).as_posix()}:{number}:"
            for name in re.findall(r"(?<!share/)(?<!config/)(?<!cache/)(?<!#)\blnxdev-[a-z][a-z_-]*[a-z]", line):
                if name not in commands and not name.startswith("lnxdev-sub_mcp"):
                    found.append(f"{where} the command {name} does not exist")
            found += [f"{where} write {new} instead of {word}" for word, new in OLD_WORDS.items() if word in line]
            if "still finds" not in line:
                found += [f"{where} write {hint}: {match[0]}" for wrong, hint in WRONG_LETTERS.items() for match in re.finditer(wrong, line)]
            found += [f"{where} the menu says {new}, not {name}" for name, new in MENU_NAMES.items() if f"[{name}](" in line]
    listed = set(re.findall(r"^\|[^|]*\| `([a-z_]+)` \|", read("docs/tools/overview.md"), re.MULTILINE))
    found += [f"docs/tools/overview.md: the tool {name} is missing" for name in sorted(tools() - listed)]
    found += [f"docs/tools/overview.md: the tool {name} does not exist" for name in sorted(listed - tools())]
    rules = read("AGENTS.md")  # agents only follow a skill that is named there
    found += [f"AGENTS.md: the skill {path} is missing in the table of Skills" for skill in sorted(path for folder in ("docs", "mcp", "target_projects", "target_tools", "target_dockers", "target_reference") for path in (ROOT / folder).rglob("SKILL.md")) if f"| `{(path := skill.relative_to(ROOT).as_posix())}`" not in rules]
    names = read("docs/specification/cli-commands.md")
    return found + missing() + options() + commands_and_settings() + specification() + ids_and_counts() + dockerfiles() + lists_of_the_source() + steps_of_the_pipelines() + pictures_and_examples() + [f"docs/specification/cli-commands.md: the command {name} is missing" for name in sorted(commands) if f"`{name}" not in names]


if __name__ == "__main__":
    errors = problems()
    print("\n".join(errors) or "The documents agree with the source.")
    sys.exit(bool(errors))
