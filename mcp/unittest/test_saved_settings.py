"""The settings of a server on its DB Branch: nothing private is published, and a new server gets the rest back."""

import getpass
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from main_mcp import make_config, saved_settings
from pipeline_runner import db_branch
from sub_mcp.equipment.usb import UsbAdapter

DEVICES = """
# the board of customer SECRET
[devices."board.a"]
description = "ESP32"
serial = "/dev/serial/by-id/usb-SECRET-if01"
baudrate = 115200
openocd = "board-a.cfg"
equipments = ["ft2232"]
ssh = "root@secret.example"
limits = { rail = { min = 3.2, max = 3.4 } }

[devices.board-b]
gdb = "localhost:3333"

[devices.sim-1]
target = "qemu-mps2-an385"
"""
FTDI = """
[equipment.ft2232]
description = "FT2232H"
usb_id = "0403:6010"
serial_number = "SECRET"
allow_outputs = true
[equipment.ft2232.channels]
A = ["jtag"]
B = ["uart"]
"""
SERVER = """
lock_dir = "{home}/locks"
result_dir = "/srv/{user}/result"
[folders]
mcp = "~/workspace/mcp"
[issues]
repository = "owner/name"
hil = true
[db_branch]
repository = "owner/name"
server = "Server-JH"
[local_llm]
url = "http://10.1.2.3:11434"
model = "a:1b"
"""


def git(*arguments, folder):
    return subprocess.run(["git", *arguments], cwd=folder, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def server(tmp_path, monkeypatch):
    remote = tmp_path / "remote.git"
    git("init", "--quiet", "--bare", str(remote), folder=tmp_path)
    monkeypatch.setattr(db_branch, "remote_url", lambda repository: str(remote))
    monkeypatch.setattr(make_config, "read_adapters", lambda: [])

    def use(name):
        folder = tmp_path / name
        folder.mkdir(exist_ok=True)
        monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(folder / "target_boards.toml"))
        return folder

    old = use("old")
    (old / "target_boards.toml").write_text(DEVICES)
    (old / "test_equipments.ftdi.toml").write_text(FTDI)
    (old / "server.toml").write_text(SERVER.format(home=Path.home(), user=getpass.getuser()))
    (old / "server.toml.before-issues").write_text("SECRET")
    (old / "board-a.cfg").write_text("# SECRET\nadapter driver ftdi\nadapter serial SECRET\nftdi vid_pid 0x0403 0x6010\n")
    return use, remote


def run(monkeypatch, capsys, *arguments):
    monkeypatch.setattr(sys, "argv", ["lnxdev-cli config", *arguments])
    code = make_config.main()
    output = capsys.readouterr()
    return code, output.out + output.err


def test_only_harmless_settings_are_published(server, monkeypatch, capsys):
    _, remote = server
    code, text = run(monkeypatch, capsys, "--server", "--publish")
    assert code == 0, text
    names = git("ls-tree", "-r", "--name-only", "db_result_00", folder=remote).split()
    start = "docs/tests/Server-JH/settings/"
    assert [name.removeprefix(start) for name in names if name.startswith(start)] == [
        "board-a.cfg", "server.toml", "target_boards.toml", "test_equipments.ftdi.toml"]  # fmt: skip
    everything = git("log", "--all", "-p", folder=remote)
    for text in ("SECRET", "secret.example", "10.1.2.3", str(Path.home()), "/srv/"):
        assert text not in everything
    devices = git("show", f"db_result_00:{start}target_boards.toml", folder=remote)
    boards = tomllib.loads(devices)["devices"]
    board = boards["board.a"]
    assert boards["board-b"] == {"gdb": "localhost:3333"} and board["limits"] == {"rail": {"min": 3.2, "max": 3.4}} and "ssh" not in board
    assert saved_settings.private_settings(devices) == {("devices", "board.a", "serial"): "", ("devices", "board.a", "ssh"): ""}
    assert "allow_outputs = " not in git("show", f"db_result_00:{start}test_equipments.ftdi.toml", folder=remote)
    text = git("show", f"db_result_00:{start}server.toml", folder=remote)
    assert 'lock_dir = "~/locks"' in text and "hil = " not in text
    assert saved_settings.private_settings(text) == {("result_dir",): "", ("issues", "hil"): "", ("local_llm", "url"): ""}


def test_a_new_server_gets_its_settings_back(server, monkeypatch, capsys):
    use, _ = server
    run(monkeypatch, capsys, "--server", "--publish")
    new = use("new")
    (new / "target_boards.toml").write_text('# default\n[devices.sim-1]\ntarget = "qemu-mps2-an385"\n')
    port = "/dev/serial/by-id/usb-NEW-if01"
    monkeypatch.setattr(make_config, "read_adapters", lambda: [UsbAdapter("ftdi", "0403:6010", "FT2232H", "FTDI", "", "NEW", True, True, [port])])
    code, text = run(monkeypatch, capsys, "--restore", "Server-JH", "--repository", "owner/name")
    assert code == 0 and "Nothing was written" in text and [path.name for path in new.iterdir()] == ["target_boards.toml"]

    code, text = run(monkeypatch, capsys, "--restore", "Server-JH", "--repository", "owner/name", "--write")
    assert code == 0, text
    board = tomllib.loads((new / "target_boards.toml").read_text())["devices"]["board.a"]
    assert board["serial"] == port and board["equipments"] == ["ft2232"]  # found through the connected instrument
    assert "target_boards.toml: devices.board.a.ssh" in text and "test_equipments.ftdi.toml: equipment.ft2232.allow_outputs" in text
    assert (new / "target_boards.toml.before-restore").read_text().startswith("# default")
    assert (new / "target_boards.toml").stat().st_mode & 0o777 == 0o600

    (new / "target_boards.toml").write_text((new / "target_boards.toml").read_text().replace("# private: ssh", 'ssh = "root@mine"'))
    code, text = run(monkeypatch, capsys, "--restore", "Server-JH", "--write")  # server.toml now knows the repository
    assert code == 0 and "same     target_boards.toml" in text and "board.a.ssh" not in text
    assert "root@mine" in (new / "target_boards.toml").read_text()


def test_mistakes_change_nothing(server, monkeypatch, capsys):
    use, _ = server
    run(monkeypatch, capsys, "--server", "--publish")
    new = use("new")
    (new / "target_boards.toml").write_text("[devices]\n")
    for arguments, reason in ((("--restore", "server-x"), "no saved settings of server-x"), (("--restore", "../x"), "not a valid name")):
        code, text = run(monkeypatch, capsys, *arguments, "--repository", "owner/name", "--write")
        assert code == 1 and reason in text
    monkeypatch.setattr(db_branch, "read_saved_settings", lambda *_: ({"target_boards.toml": "[devices.a]\nbaudrate = \"x\"\n"}, []))
    assert run(monkeypatch, capsys, "--restore", "Server-JH", "--repository", "owner/name", "--write")[0] == 1
    monkeypatch.setattr(db_branch, "read_saved_settings", lambda *_: ({"../x.toml": ""}, []))
    assert "not a settings file" in run(monkeypatch, capsys, "--restore", "Server-JH", "--repository", "owner/name", "--write")[1]
    assert (new / "target_boards.toml").read_text() == "[devices]\n"


def test_own_pipelines(server, monkeypatch, capsys, tmp_path):
    """Each server has other pipelines. Those of the repository are not saved, and a private one is only named."""
    use, remote = server
    folder = tmp_path / "old-pipelines"
    settings = tmp_path / "old" / "server.toml"
    settings.write_text(f'pipelines_dir = "{folder}"\n' + settings.read_text())
    texts = {"hello": "step build make\n", "mine": 'step test ./run "$@"  # at 127.0.0.1\n', "login": "curl -u me@10.1.2.3\n", "key": "TOKEN=abc ./x\n"}
    for name, script in texts.items():
        (folder / name).mkdir(parents=True)
        (folder / name / f"{name}.toml").write_text('directory = "~/x"\n')
        (folder / name / f"{name}.sh").write_text(script)
    (folder / "mine" / "README.md").write_text("# mine\n\n```bash\nls\n```\n")
    installed = tmp_path / "installed"
    monkeypatch.setattr(sys, "prefix", str(installed))
    (installed / "files/pipeline_runner").mkdir(parents=True)
    subprocess.run(["cp", "-r", str(folder / "hello"), str(installed / "files/pipeline_runner/hello")], check=True)

    def saved():
        names = git("ls-tree", "-r", "--name-only", "db_result_00", folder=remote).split()
        return [name.split("/pipelines/")[1] for name in names if "/pipelines/" in name]

    code, text = run(monkeypatch, capsys, "--server", "--publish")
    assert code == 0 and "only with publish_details = true: mine" in text and "a password: key, login" in text and saved() == []
    settings.write_text(settings.read_text().replace("[db_branch]", "[db_branch]\npublish_details = true"))
    assert run(monkeypatch, capsys, "--server", "--publish")[0] == 0
    assert saved() == ["mine/README.txt", "mine/mine.sh", "mine/mine.toml"]

    new, target = use("new"), tmp_path / "new-pipelines"
    (new / "target_boards.toml").write_text("[devices]\n")
    (new / "server.toml").write_text(f'pipelines_dir = "{target}"\n')
    code, text = run(monkeypatch, capsys, "--restore", "Server-JH", "--repository", "owner/name")
    assert code == 0 and "./run" in text and not target.exists()  # the steps are shown before anything is written
    code, text = run(monkeypatch, capsys, "--restore", "Server-JH", "--repository", "owner/name", "--write")
    assert code == 0, text
    assert (target / "mine/mine.sh").read_text() == texts["mine"] and "```bash" in (target / "mine/README.md").read_text()


def test_a_board_with_two_ports_gets_the_right_one(monkeypatch):
    """The port of the instrument on an ESP32-S3 is not the one that flashes it."""
    uart = UsbAdapter("serial", "10c4:ea60", "", "Silicon Labs", "CP2102N", "", True, False, ["/dev/serial/by-id/usb-UART"])
    sniffer = UsbAdapter("serial", "303a:4001", "", "Espressif", "Device", "", True, False, ["/dev/serial/by-id/usb-SNIFFER"])
    board = '[devices.board-s]\nesptool = "esp32s3"\nequipments = ["wifi-sniffer"]\nserial = "/dev/serial/by-id/usb-UART"\n'
    saved = saved_settings.public_toml(board, [uart, sniffer])
    assert "# private: serial on 10c4:ea60" in saved and "usb-UART" not in saved
    monkeypatch.setattr(make_config, "read_adapters", lambda: [uart, sniffer])
    ports = make_config.only_ports({"test_equipments.wifi_sniffer.toml": '[equipment.wifi-sniffer]\nusb_id = "303a:4001"\n'})
    assert "/dev/serial/by-id/usb-SNIFFER" not in {place for name, place in ports.items() if name != "303a:4001"}
    assert 'serial = "/dev/serial/by-id/usb-UART"' in saved_settings.fill(saved, "", ports)[0]
    for text, known in ((saved_settings.public_toml(board), ports), (saved, {"wifi-sniffer": "/dev/serial/by-id/usb-SNIFFER"})):  # an older file, and not connected
        filled, missing = saved_settings.fill(text, "", known)
        assert "serial = " not in filled and missing[0].startswith("devices.board-s.serial")


def test_earlier_versions_are_kept(server, monkeypatch, capsys):
    """Three with the newest, or up to five. They have only the files of mcp/configs."""
    use, remote = server
    old = use("old")
    now = iter(f"2026010{day}-100000" for day in range(1, 9))

    class Clock:
        @staticmethod
        def now():
            return type("Time", (), {"strftime": lambda self, _: next(now)})()

    monkeypatch.setattr(db_branch, "datetime", Clock)
    for rate in (1, 2, 2, 3, 4):
        (old / "target_boards.toml").write_text(f"[devices.board-a]\nbaudrate = {rate}\n")
        assert run(monkeypatch, capsys, "--server", "--publish")[0] == 0
    names = git("ls-tree", "-r", "--name-only", "db_result_00", folder=remote).split()
    assert sorted({name.split("/")[4] for name in names if "/settings-history/" in name}) == ["20260102-100000", "20260103-100000"]
    readme = git("show", "db_result_00:README.md", folder=remote)
    assert "## Server Settings" in readme and "| [target_boards.toml](docs/tests/Server-JH/settings/target_boards.toml) | Boards |" in readme and "--version 3 --write" in readme
    (use("new") / "target_boards.toml").write_text("[devices]\n")
    for version, rate in ((1, 4), (2, 3), (3, 2)):
        code, text = run(monkeypatch, capsys, "--restore", "Server-JH", "--repository", "owner/name", "--version", str(version))
        assert code == 0 and f"baudrate = {rate}" in text and f"* {version}  " in text
    assert "3 saved versions" in run(monkeypatch, capsys, "--restore", "Server-JH", "--repository", "owner/name", "--version", "4")[1]
    (old / "server.toml").write_text((old / "server.toml").read_text().replace('server = "Server-JH"', 'server = "Server-JH"\nsettings_versions = 6'))
    use("old")
    assert "from 1 to 5" in run(monkeypatch, capsys, "--server", "--publish")[1]
