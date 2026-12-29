"""lnxdev-cli config --check: the checklist of programs and permissions."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from main_mcp import check_settings, checklist, config, make_config
from main_mcp.checklist import MISSING, NO_PERMISSION, NOT_NEEDED, NOT_POSSIBLE, OK, Item
from main_mcp.config import DeviceEntry
from pipeline_runner import server_info
from sub_mcp.equipment.usb import UsbAdapter
from sub_mcp.profiling import profiler


@pytest.fixture
def items(monkeypatch):
    found = Item("Base", "good", "works", "good", find=lambda: True)
    monkeypatch.setattr(checklist, "ITEMS", [
        found,
        Item("Base", "gone", "is missing", "gone-package", find=lambda: False),
        Item("Tools", "other", "is not a package", how="do this", find=lambda: False),
        Item("Tools", "closed", "needs a permission", "closed", find=lambda: True, allowed=lambda: False, permission="allow this"),
        Item("Tools", "unused", "no device uses it", find=lambda: False, needed=lambda: False),
        Item("Tools", "board", "from another place", "board-package", repository="ppa:board", find=lambda: False),
        Item("Tools", "vendor", "only for people", file="vendor.tool_*amd64.deb", download="https://vendor.example/", find=lambda: False),
        Item("Tools", "never", "not in this kernel", how="never shown", find=lambda: False, possible=lambda: False),
    ])  # fmt: skip


def command(monkeypatch, capsys, *arguments):
    monkeypatch.setattr(check_settings, "settings_rows", lambda is_known: [])
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli config", *arguments])
    code = make_config.main()
    return code, capsys.readouterr().out


def test_states_and_steps(items, monkeypatch, capsys):
    monkeypatch.setattr(checklist, "downloaded", lambda item: None)
    states = [OK, MISSING, MISSING, NO_PERMISSION, NOT_NEEDED, MISSING, MISSING, NOT_POSSIBLE]
    assert [row.state for row in checklist.checklist()] == states
    code, output = command(monkeypatch, capsys, "--check")
    assert code == 0 and "3 of 8 are ready" in output
    assert "[x] good" in output and "[ ] gone" in output and "[-] unused" in output
    automatic, rest = output.split("Automatic:")[1].split("Download by hand")
    by_hand, rest = rest.split("With a way of its own:")
    own, permissions = rest.split("Permissions")
    assert "gone-package board-package" in automatic and "https://vendor.example/" in by_hand
    assert "do this" in own and "allow this" in permissions
    assert "[-] never" in output and "never shown" not in output


def test_an_installed_program_is_ready_also_without_its_device():
    def hang():
        raise checklist.subprocess.TimeoutExpired("waveforms", 60)

    states = [checklist.check(Item("WaveForms SDK", "x", "x", find=find, needed=lambda: False)) for find in (lambda: True, lambda: False, hang)]
    assert states == [OK, NOT_NEEDED, NOT_NEEDED]


def test_a_program_that_hangs_does_not_end_the_list():
    def hang():
        raise checklist.subprocess.TimeoutExpired("kicad-cli", 60)

    assert checklist.check(Item("kicad-cli", "x", "x", find=hang)) == MISSING


def test_the_design_of_a_reference_board(monkeypatch, tmp_path):
    """Without its files, the tests of a circuit board are skipped, so the checklist names them."""
    monkeypatch.setattr(checklist, "load_tools_dir", lambda: tmp_path / "mcp" / "tools")
    monkeypatch.setattr(checklist, "_kicad", lambda: True)
    designs = [item for item in checklist.ITEMS if item.name.endswith(" design")]
    assert [item.name for item in designs] == ["AM62A7 design", "ESP32-S3 design"]
    folder = tmp_path / "target_reference" / "ESP32-S3"
    folder.mkdir(parents=True)
    (folder / "board.kicad_pcb").touch()
    assert [item.find() for item in designs] == [False, True]


@pytest.mark.parametrize(("entry", "state"), [
    ({"target": "qemu-mps2-an385"}, NOT_NEEDED), ({"target": "qemu-esp32"}, MISSING), ({"esptool": "esp32s3"}, MISSING), ({"openocd": "BD-ESP32.cfg"}, MISSING),
])  # fmt: skip
def test_esp_idf_only_with_an_esp32_in_the_settings(monkeypatch, tmp_path, entry, state):
    board = DeviceEntry("Board", entry.get("target"), None, 0, None, openocd=entry.get("openocd"), esptool=entry.get("esptool"))
    monkeypatch.setattr(checklist, "load_config", lambda: SimpleNamespace(devices={"BD-A": board}))
    monkeypatch.setattr(checklist, "load_tools_dir", lambda: tmp_path)
    monkeypatch.setattr(checklist, "find", lambda name: None)
    states = {item.name: checklist.check(item) for item in checklist.ITEMS if item.name in ("ESP32 tools", "wifisniffer")}
    assert states == {"ESP32 tools": state, "wifisniffer": NOT_NEEDED}
    boards = {"openocd-esp32", "xtensa-esp32-elf-gdb", "xtensa-esp32s3-elf-gdb", "qemu-system-xtensa", "esptool"}
    for more, ready in ((set(), False), ({"docker"}, True), ({"idf.py"}, True)):  # ESP-IDF itself only without Docker
        monkeypatch.setattr(checklist, "find", lambda name, there=boards | more: name if name in there else None)
        assert checklist._esp32_tools() is ready


def test_install_only_missing_packages(items, monkeypatch, capsys):
    started = []
    monkeypatch.setattr(checklist.shutil, "which", lambda name: name)
    monkeypatch.setattr(checklist.subprocess, "run", lambda command: started.append(command) or SimpleNamespace(returncode=0))
    monkeypatch.setattr(checklist, "downloaded", lambda item: None)
    code, output = command(monkeypatch, capsys, "--check", "--install")
    assert code == 0 and "Not downloaded yet: vendor" in output
    assert [arguments[-3:] for arguments in started[:1]] == [["add-apt-repository", "-y", "ppa:board"]]
    assert started[-1][-4:] == ["-y", "--no-install-recommends", "gone-package", "board-package"]  # and no permission


def test_install_the_tools_of_the_server(monkeypatch, capsys):
    """They need no package and no password. One that fails does not stop the others."""
    rows = [("a", "lnxdev-cli install copper"), ("b", "lnxdev-cli install copper"), ("c", "lnxdev-cli report install"), ("d", "do this")]
    monkeypatch.setattr(checklist, "ITEMS", [Item("Base", name, "x", how=how, find=lambda: False) for name, how in rows])
    started = []
    monkeypatch.setattr(checklist.subprocess, "run", lambda command: started.append(command) or SimpleNamespace(returncode=3 if "copper" in command else 0))
    code, output = command(monkeypatch, capsys, "--check", "--install")
    assert code == 1 and output.rstrip().endswith("FAILED, the reason is above the list:\n  lnxdev-cli install copper")  # the last thing that a person sees
    assert [arguments[1:] for arguments in started] == [["install", "copper"], ["report", "install"]]
    assert all(Path(arguments[0]).name == "lnxdev-cli" for arguments in started)
    automatic, own = output.split("Automatic:")[1].split("With a way of its own:")[:2]
    assert automatic.count("lnxdev-cli install copper") == 1 and "do this" in own and "copper" not in own.split("lnxdev-cli")[0]


@pytest.mark.parametrize(("answers", "expected"), [
    ([""], ["apt", "copper", "report"]), (["2"], ["copper"]), (["3, 4"], ["report", "xyce"]), (["0"], []), (["9", "x", "1"], ["apt"]),
])  # fmt: skip
def test_choose_what_to_install(monkeypatch, capsys, answers, expected):
    monkeypatch.setattr(checklist, "ITEMS", [
        Item("Base", "gone", "x", "gone-package", find=lambda: False),
        Item("Base", "tracks", "x", how="lnxdev-cli install copper", find=lambda: False),
        Item("Base", "paper", "x", how="lnxdev-cli report install", find=lambda: False),
        Item("Base", "large", "x", how="lnxdev-cli install xyce", find=lambda: False, needed=lambda: False),
    ])  # fmt: skip
    started = []
    monkeypatch.setattr(checklist.shutil, "which", lambda name: name)
    monkeypatch.setattr(checklist.subprocess, "run", lambda command: started.append(" ".join(command)) or SimpleNamespace(returncode=0))
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda _: answers.pop(0))
    code, output = command(monkeypatch, capsys, "--check", "--install")
    done = [next(word for word in ("apt", "copper", "report", "xyce") if word in line) for line in started if "update" not in line]
    assert code == 0 and done == expected and not answers
    assert ("Nothing was installed." in output) == (not expected)
    assert "4  large: lnxdev-cli install xyce" in output and "only if you want it" in output


@pytest.mark.parametrize(("answer", "given"), [("", False), ("1", True)])
def test_a_permission_is_given_only_if_a_person_chooses_it(monkeypatch, capsys, answer, given):
    monkeypatch.setattr(checklist, "ITEMS", [
        Item("Base", "closed", "x", allowed=lambda: False, find=lambda: True, permission="allow this"),
        Item("Base", "root", "x", allowed=lambda: False, find=lambda: True, permission=checklist.ONLY_ROOT),
    ])  # fmt: skip
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda _: answer)
    started = []
    monkeypatch.setattr(checklist.subprocess, "run", lambda command: started.append(command) or SimpleNamespace(returncode=0))
    code, output = command(monkeypatch, capsys, "--check", "--install")
    assert code == 0 and started == ([["bash", "-c", "allow this"]] if given else [])
    assert "Permission for closed: allow this" in output and "Nothing can be installed" not in output and "Permission for root" not in output


@pytest.mark.parametrize("package", ["vendor.tool", "something.else"])
def test_install_a_downloaded_file(items, monkeypatch, capsys, tmp_path, package):
    (tmp_path / "Downloads").mkdir()
    for name in ("vendor.tool_1.0_amd64.deb", "vendor.tool_1.0_arm64.deb", "other_1.0_amd64.deb"):
        (tmp_path / "Downloads" / name).touch()
    monkeypatch.setattr(checklist.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(checklist.shutil, "which", lambda name: name)
    started = []
    monkeypatch.setattr(
        checklist.subprocess, "run", lambda command, **_: started.append(command) or SimpleNamespace(returncode=0, stdout=f"{package}\n")
    )
    code, output = command(monkeypatch, capsys, "--check", "--install")
    if package == "vendor.tool":
        assert code == 0 and started[-1][-1] == str(tmp_path / "Downloads" / "vendor.tool_1.0_amd64.deb")
    else:  # a file with the right name, but another content, is never installed as root
        assert code and len(started) == 1 and started[0][0] == "dpkg-deb"


@pytest.mark.parametrize(("is_there", "answer", "installed"), [(False, None, False), (True, "1", True), (True, "", False)])
def test_a_download_for_a_device_that_is_not_in_the_settings(monkeypatch, capsys, is_there, answer, installed):
    """apt does not have it, so the link is always shown. It is installed only if a person chooses it."""
    vendor = Item("Equipment", "vendor", "x", file="vendor.tool_*amd64.deb", download="https://vendor.example/", find=lambda: False, needed=lambda: False)
    monkeypatch.setattr(checklist, "ITEMS", [vendor])
    monkeypatch.setattr(checklist, "downloaded", lambda item: Path("/x/vendor.tool_1_amd64.deb") if is_there else None)
    monkeypatch.setattr(checklist.shutil, "which", lambda name: name)
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda _: answer)
    started = []
    monkeypatch.setattr(checklist.subprocess, "run", lambda command, **_: started.append(command) or SimpleNamespace(returncode=0, stdout="vendor.tool"))
    code, output = command(monkeypatch, capsys, "--check", "--install")
    assert code == 0 and "[-] vendor" in output and "Only if you want to connect such a device" in output
    assert ("https://vendor.example/" in output) != is_there and bool(started) == installed


def test_every_tool_of_the_steps_is_in_the_list():
    packages = {item.package for item in checklist.ITEMS}
    assert set(profiler.PACKAGES.values()) <= packages
    assert {"python3-venv", "g++", "cmake", "cron", "usbutils", "acl", "tshark", "gtkwave", "gh"} <= packages  # scripts and pages use them
    assert all(item.package or item.how or item.permission or (item.download and item.file) for item in checklist.ITEMS)


def test_every_package_of_the_ci_is_in_the_list():
    text = (Path(__file__).parents[2] / ".github" / "workflows" / "ci.yml").read_text()
    [line] = [line for line in text.splitlines() if "apt-get install" in line]
    names = set(line.partition("--no-install-recommends")[2].split())
    assert names and names - {item.package for item in checklist.ITEMS} == {"pandoc"}  # lnxdev-cli report install brings it


def adapter(usb_id, chip="", ports=()):
    return UsbAdapter("ftdi" if chip else "serial", usb_id, chip, "maker", "product", "", False, False, list(ports))


@pytest.mark.parametrize("wsl", [True, False])
def test_settings(monkeypatch, tmp_path, wsl):
    port = tmp_path / "usb-port"
    port.touch()
    devices = {
        "ft2232": DeviceEntry("FT2232H", None, None, 0, None, usb_id="0403:6010"),
        "gone": DeviceEntry("Sniffer", None, None, 0, None, usb_id="303a:4001"),
        "board-a": DeviceEntry("Board", None, str(port), 115200, None),
        "sim-1": DeviceEntry("Virtual", "qemu-mps2-an385", None, 0, None),
    }
    connected = [adapter("0403:6010", "FT2232H"), adapter("10c4:ea60", ports=[str(port)]), adapter("1a86:7523")]
    monkeypatch.setattr(check_settings, "load_config", lambda: SimpleNamespace(devices=devices))
    monkeypatch.setattr(check_settings, "load_pipelines", lambda: ({}, {"broken": "no steps"}))
    monkeypatch.setattr(check_settings, "load_ids", lambda: ({}, {}, {"CI-A-001": "no firmware"}))
    monkeypatch.setattr(check_settings, "read_adapters", lambda: connected)
    monkeypatch.setattr(check_settings, "load_projects", lambda: SimpleNamespace(names=["hello"]))  # not those of this computer
    monkeypatch.setattr(check_settings, "cross_compilers", lambda: {"hello": {"system": tmp_path}})
    monkeypatch.setattr(check_settings, "_docker_rows", lambda: [])
    monkeypatch.setattr(check_settings, "in_wsl", lambda: wsl)
    monkeypatch.setattr(server_info, "usb_error", lambda usb_id, number: "" if usb_id == "0403:6010" else "missing")
    text = check_settings.as_text(make_config.is_known)
    lines = {line.split("] ")[1].split()[0]: line for line in text.splitlines() if line.startswith("  [")}
    assert "[x] ft2232" in lines["ft2232"] and "[ ] gone" in lines["gone"] and "Not connected" in lines["gone"]
    assert "[x] board-a" in lines["board-a"] and "USB-UART" in lines["board-a"] and "[x] sim-1" in lines["sim-1"]
    assert "Not in the settings" in lines["1a86:7523"] and "10c4:ea60" not in lines  # the board uses this one
    assert "no steps" in lines["broken"] and "no firmware" in lines["CI-A-001"] and ("usbipd attach" in text) == wsl


def test_the_cross_compilers_of_each_project(monkeypatch, tmp_path):
    """target_tools/<project>.toml has their paths, so that a build finds them without the PATH of a person, and no other project does."""
    workspace, outside = tmp_path / "workspace", tmp_path / "opt/gcc-arm/bin"
    tools, projects = workspace / "target_tools", workspace / "target_projects"
    for folder in (outside, tools / "gcc-13/bin", projects / "hello", projects / "board/app", workspace / "mcp/tools", workspace / "pipelines/PL-A", workspace / "pipelines/PL-B"):
        folder.mkdir(parents=True)
    for program in (outside / "arm-gcc", tools / "gcc-13/bin/riscv-gcc", tools / "not-named"):
        program.write_text("#!/bin/sh\n")
        program.chmod(0o755)
    settings = tmp_path / "target_boards.toml"
    settings.write_text(f'pipelines_dir = "{workspace}/pipelines"\n[folders]\nworkspace = "{workspace}"\ntarget_projects = "{{workspace}}/target_projects"\nproject = "{{target_projects}}/hello"\nmcp = "{{workspace}}/mcp"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(settings))
    for name, directory in (("PL-A", "{project}"), ("PL-B", "{target_projects}/board/app")):
        (workspace / f"pipelines/{name}/{name}.toml").write_text(f'directory = "{directory}"\n')
        (workspace / f"pipelines/{name}/{name}.sh").write_text("step build make\n")
    (workspace / "pipelines/ci_cd_ids.toml").write_text('[CI-A-001]\ndescription = "x"\ndirectory = "{target_projects}/board"\nsteps = ["build make"]\nkeep = ["app.bin"]\n')
    (tools / "board.toml").write_text(f'gcc-arm = "{outside}"\ngcc-13 = "gcc-13/bin"\nold = "/gone/bin"\nesp-idf = "esp-idf-tools/bin"\n')
    (tools / "hello.toml").write_text('system = "/usr/bin"\n')
    (tools / "nobody.toml").write_text("")
    good, bad = config.load_pipelines()
    path = {name: pipeline.variables["PATH"].split(":") for name, pipeline in good.items()}
    assert not bad and path["PL-B"][:2] == [str(outside), str(tools / "gcc-13/bin")] and "/gone/bin" not in path["PL-B"]
    assert not {str(outside), str(tools)} & set(path["PL-A"]) and config.find_ci("CI-A-001").environment.tools == [outside, tools / "gcc-13/bin"]
    assert checklist.find("riscv-gcc") == str(tools / "gcc-13/bin/riscv-gcc") and checklist.find("not-named") is None
    monkeypatch.setattr(check_settings, "read_adapters", lambda: [])
    text = check_settings.as_text(lambda *_: False)
    assert f"gcc-arm, {outside}" in text and "/gone/bin does not exist. Correct old in target_tools/board.toml" in text and "delete target_tools/nobody.toml" in text
    assert "Not installed        esp-idf: lnxdev-cli install esp-idf" in text  # as on a new server: nothing there is wrong
    (tools / "board.toml").write_text("[paths]\n")
    assert "must only have lines" in config.load_pipelines()[1]["PL-B"] and "PL-A" in config.load_pipelines()[0]


@pytest.mark.parametrize(("gpu", "expected"), [(False, NOT_POSSIBLE), (True, MISSING)])
def test_nsight_is_only_asked_for_with_an_nvidia_gpu(tmp_path, monkeypatch, gpu, expected):
    card = tmp_path / "nvidia0"
    if gpu:
        card.touch()
    monkeypatch.setattr(checklist, "NVIDIA_GPU", (str(card),))
    monkeypatch.setattr(checklist, "find", lambda name: None)
    items = [item for item in checklist.ITEMS if item.name in ("nsys", "ncu")]
    assert [checklist.check(item) for item in items] == [expected, expected]
