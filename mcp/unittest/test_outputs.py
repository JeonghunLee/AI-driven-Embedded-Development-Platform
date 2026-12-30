"""A person allows the outputs of an instrument in a terminal: nobody has to edit a file."""

import tomllib
from types import SimpleNamespace

import pytest

from sub_mcp.equipment import outputs

TEXT = '# allow_outputs = false\n[equipment.digilent]\n# a comment\ndescription = "AD2"\ndigilent = "auto"\n\n[equipment.digilent.board_changes]\nadd_channels = []\n'


@pytest.fixture
def server(tmp_path, monkeypatch):
    (tmp_path / "target_boards.toml").write_text("")
    (tmp_path / "test_equipments.digilent.toml").write_text(TEXT)
    (tmp_path / "test_equipments.ft2232.toml").write_text('[equipment.ft2232]\ndescription = "Adapter"\nusb_id = "0403:6010"\nallow_outputs = false  # old\n')
    (tmp_path / "test_equipments.cp210x.toml").write_text('[equipment.cp210x]\ndescription = "UART"\nusb_id = "10c4:ea60"\n')
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(tmp_path / "target_boards.toml"))

    def run(*typed, name=(), tty=True):
        lines = iter(typed)
        monkeypatch.setattr(outputs.sys, "stdin", SimpleNamespace(isatty=lambda: tty, readline=lambda: next(lines)))
        monkeypatch.setattr(outputs.sys, "argv", ["outputs", *name])
        return outputs.main()

    def allowed(name):
        return tomllib.loads((tmp_path / f"test_equipments.{name}.toml").read_text())["equipment"][name].get("allow_outputs", False)

    return SimpleNamespace(run=run, allowed=allowed, folder=tmp_path)


def test_outputs_are_allowed_and_switched_off_again(server, capsys):
    assert server.run("1\n", "y\n") == 0 and server.allowed("digilent") and not server.allowed("ft2232")
    text = capsys.readouterr().out
    assert "cp210x" not in text and "lnxdev-cli run CT-DIGILENT-005 -m hil" in text  # it has no pins to drive
    assert (server.folder / "test_equipments.digilent.toml").read_text() == TEXT.replace("[equipment.digilent]\n", "[equipment.digilent]\nallow_outputs = true\n")
    assert server.run("y\n", name=["digilent"]) == 0 and not server.allowed("digilent")
    assert server.run("y\n", name=["ft2232"]) == 0 and server.allowed("ft2232")


def test_without_a_yes_of_a_person_nothing_changes(server):
    for typed, more in ((("1\n", "n\n"), {}), (("9\n",), {}), (("",), {}), (("1\n", "y\n"), {"tty": False}), (("y\n",), {"name": ["cp210x"]})):
        assert server.run(*typed, **more) == 1
    assert not server.allowed("digilent") and not server.allowed("ft2232")
