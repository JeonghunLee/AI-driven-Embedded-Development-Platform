"""The Equipment MCP with a Digilent device and an SCPI power supply, both without hardware."""

import asyncio
import csv
import json
import os
import shutil
import socketserver
import struct
import subprocess
import sys
import threading
from pathlib import Path
from xml.etree import ElementTree

import pytest

from conftest import RUN_WITH_ALL_CHANNELS
from main_mcp.config import ToolError, _parse_step, load_config
from sub_mcp.equipment import digilent_bus
from sub_mcp.equipment.capture_files import important_part
from sub_mcp.equipment.digilent import describe
from test_bench import SALEAE

pytestmark = pytest.mark.skipif(not shutil.which("gcc") and "CI" not in os.environ, reason="not installed: gcc")


METER = {"answer": ""}  # of the multimeter


class Supply(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            command = line.decode().strip()
            self.server.commands.append(command)
            answers = {"SYST:ERR?": "0,No error", "MEAS:VOLT?": "+5.01E+00", "MEAS:CURR?": "0.25", "MEAS:VOLT:DC?": METER["answer"]}
            if command in answers:
                self.wfile.write(answers[command].encode() + b"\n")


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sdk")
    source = Path(__file__).with_name("fake_dwf.c")
    subprocess.run(["gcc", "-shared", "-fPIC", "-o", folder / "libdwf.so", source, "-lm"], check=True)
    return folder


@pytest.fixture
def bench(tmp_path, connect, library, monkeypatch):
    """Returns the folder that controls the fake device, and the commands that the power supply got."""
    supply = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Supply)
    supply.daemon_threads, supply.commands = True, []
    threading.Thread(target=supply.serve_forever, daemon=True).start()
    path = tmp_path / "target_boards.toml"
    path.write_text(
        f'result_dir = "{tmp_path}/result"\n{path.read_text()}\n[devices.scope]\ndigilent = "auto"\n'
        f'[devices.second]\ndigilent = "TEST1"\n[devices.psu]\nscpi = "127.0.0.1:{supply.server_address[1]}"\n'
        f'[devices.dmm]\nscpi = "127.0.0.1:{supply.server_address[1]}"\nquery = "MEAS:VOLT:DC?"\n'
        '[devices.saleae]\nlogic2 = "127.0.0.1:10430"\ncapture_seconds = 0.5\n'
    )
    # The Main MCP of the test gives its environment to the Equipment MCP.
    monkeypatch.setenv("LD_LIBRARY_PATH", str(library))
    monkeypatch.setenv("FAKE_DWF", str(tmp_path))
    package = tmp_path / "python" / "saleae"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (package / "automation.py").write_text(f"LOG = {str(tmp_path / 'saleae.log')!r}\n{SALEAE}")
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(filter(None, [str(package.parent), os.environ.get("PYTHONPATH")])))
    METER["answer"] = "+1.80000E+00"
    yield tmp_path, supply.commands
    supply.shutdown()
    supply.server_close()


async def ok(client, tool, **arguments):
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content
    return result.structured_content


async def refused(client, tool, **arguments):
    result = await client.call_tool(tool, arguments)
    assert result.is_error, result.structured_content
    return result.content[0].text


def read_mat(path):
    """Read a MAT-file of level 4, as its description says."""
    data, position, variables = Path(path).read_bytes(), 0, {}
    while position < len(data):
        kind, rows, columns, imaginary, length = struct.unpack_from("<5i", data, position)
        assert (kind, columns, imaginary) == (0, 1, 0)
        position += 20
        name = data[position : position + length - 1].decode()
        variables[name] = list(struct.unpack_from(f"<{rows}d", data, position + length))
        position += length + 8 * rows
    return variables


def test_measure_and_capture(connect, bench, main_mcp):
    folder, _ = bench

    async def scenario():
        async with connect("claude") as client:
            assert "not locked" in await refused(client, "measure_voltage", device="scope")
            assert not (folder / "calls").exists()
            await ok(client, "lock_device", device="scope", purpose="test")
            assert not (folder / "calls").exists()  # a lock alone does not touch the device
            voltage = await ok(client, "measure_voltage", device="scope")
            assert voltage == {"volts": 3.3, "minimum": 3.3, "maximum": 3.3, "out_of_range": False}
            assert main_mcp.sub_mcps.boards["scope"].process._process.poll() is None

            waveform = await ok(
                client, "capture_waveform", device="scope", channels=[1, 2], trigger_channel=2, trigger_level=1.5
            )
            first, second = waveform["channels"]
            assert first["frequency_hz"] is None and first["mean"] == 3.3
            assert second["frequency_hz"] == 1000 and (second["minimum"], second["maximum"]) == (0, 3)
            with open(waveform["file"], newline="") as file:
                rows = list(csv.reader(file))
            assert rows[0] == ["Time (s)", "Channel 1 (V)", "Channel 2 (V)"] and len(rows) == 8001
            assert rows[1] == ["0", "3.3", "3"]
            picture = ElementTree.parse(waveform["svg"]).getroot()
            assert picture.tag.endswith("svg") and len(picture.findall("{*}polyline")) == 2
            assert "Time (ms)" in Path(waveform["svg"]).read_text()
            variables = read_mat(waveform["mat"])
            assert list(variables) == ["sample_rate_hz", "seconds", "channel_1_volt", "channel_2_volt"]
            assert variables["sample_rate_hz"] == [1_000_000] and variables["seconds"][:2] == [0, 1e-6]
            assert len(variables["channel_2_volt"]) == 8000 and variables["channel_2_volt"][0] == 3

            lines = Path(waveform["vcd"]).read_text().splitlines()
            assert "$var real 64 ! Channel_1_(V) $end" in lines and lines[lines.index("#0") + 1 :][:2] == ["r3.3 !", 'r3 "']
            assert lines[-1] == "#8000000" and lines.count("r3.3 !") == 1  # nanoseconds, and only changes

            small = await ok(client, "capture_waveform", device="scope", range_volts=5)
            assert small["channels"][0]["out_of_range"]
            assert small["svg"] is None and Path(small["mat"]).exists()  # nothing to see in a constant voltage
            assert (folder / "calls").read_text().split("\n") == ["open 0", ""]  # it stays open
            await ok(client, "unlock_device", device="scope")
            assert (folder / "calls").read_text().split("\n") == ["open 0", "close", ""]

    asyncio.run(scenario())
    assert (folder / "sub_mcp" / "equipment" / "scope" / "log.txt").exists() and not (folder / "sub_mcp" / "boards" / "scope").exists()


def test_what_cannot_be_measured(connect, bench):
    folder, _ = bench

    async def scenario():
        async with connect("claude") as client:
            await ok(client, "lock_device", device="scope", purpose="test")
            for name, reason in (("absent", "No Digilent"), ("used", "Another program"), ("two", "Set the serial number")):
                (folder / name).touch()
                assert reason in await refused(client, "measure_voltage", device="scope")
                (folder / name).unlink()
            assert not (folder / "calls").exists()

            for arguments, reason in (
                ({"trigger_level": 1.5, "trigger_timeout_seconds": 0.1}, "no rising edge at 1.5 V"),
                ({"channels": [3]}, "channels 1 to 2"),
                ({"samples": 9000}, "16 to 8192 samples"),
                ({"channels": [1, 1]}, "once"),
                ({"channels": [1], "trigger_channel": 2, "trigger_level": 1}, "one of channels"),
                ({"sample_rate": 10}, "at most 15 seconds"),
            ):
                assert reason in await refused(client, "capture_waveform", device="scope", **arguments)
            assert "Only instruments with scpi" in await refused(client, "measure_current", device="scope")

            (folder / "broken").touch()
            assert "device lost" in await refused(client, "measure_voltage", device="scope")
            (folder / "broken").unlink()
            assert (await ok(client, "measure_voltage", device="scope"))["volts"] == 3.3  # opened again
            assert (folder / "calls").read_text().split() == ["open", "0", "close", "open", "0"]

            await ok(client, "lock_device", device="board-a", purpose="test")
            assert "not an instrument" in await refused(client, "capture_waveform", device="board-a")

    asyncio.run(scenario())


def test_serial_number(connect, bench):
    folder, _ = bench
    (folder / "two").touch()

    async def scenario():
        async with connect("claude") as client:
            await ok(client, "lock_device", device="second", purpose="test")
            await ok(client, "measure_voltage", device="second", channel=2)
            assert (folder / "calls").read_text() == "open 1\n"

    asyncio.run(scenario())


def test_a_power_supply_is_only_measured(connect, bench):
    _, commands = bench

    async def scenario():
        async with connect("claude") as client:
            await ok(client, "lock_device", device="psu", purpose="test")
            assert (await ok(client, "measure_voltage", device="psu", channel=2))["volts"] == 5.01
            assert (await ok(client, "measure_current", device="psu"))["result"] == 0.25

    asyncio.run(scenario())
    assert "INST:NSEL 2" in commands and not any(command.startswith("OUTP") for command in commands)


def test_a_multimeter_answers_its_query(connect, bench):
    async def scenario():
        async with connect("claude") as client:
            for name in ("dmm", "psu"):
                await ok(client, "lock_device", device=name, purpose="test")
            assert (await ok(client, "measure_value", device="dmm"))["result"] == 1.8
            for answer, reason in (("+9.90000000E+37", "out of its range"), ("nan", "out of its range"), ("hello", "instead of a number")):
                METER["answer"] = answer
                assert reason in await refused(client, "measure_value", device="dmm")
            assert "needs scpi and a query" in await refused(client, "measure_value", device="psu")

    asyncio.run(scenario())


def test_logic_of_a_digilent(connect, bench):
    async def scenario():
        async with connect("claude") as client:
            await ok(client, "lock_device", device="scope", purpose="test")
            found = await ok(client, "capture_logic", device="scope", digital=[0, 3, 5])
            assert found["values"]["D0_hertz"] == pytest.approx(1000, rel=0.01) and found["seconds"] == pytest.approx(0.01, rel=0.01)
            assert found["values"]["D3_edges"] == found["values"]["D5_edges"] == 0 and found["sample_rate"] > 400_000
            assert "<svg" in Path(found["svg"]).read_text() and "$var wire 1" in Path(found["vcd"]).read_text()
            assert "Use capture_waveform" in await refused(client, "capture_logic", device="scope", analog=[0])
            assert "each one once" in await refused(client, "capture_logic", device="scope", digital=[1, 1])
            assert "Only a Saleae" in await refused(client, "decode_protocol", device="scope", protocol="uart", signals={"data": 0})
            assert (await ok(client, "measure_voltage", device="scope"))["volts"] == 3.3  # the oscilloscope still works

    asyncio.run(scenario())


def test_a_saleae_records_and_decodes(connect, bench):
    folder, _ = bench

    async def scenario():
        async with connect("claude") as client:
            await ok(client, "lock_device", device="saleae", purpose="test")
            found = await ok(client, "capture_logic", device="saleae", digital=[0], analog=[1])
            assert found["values"]["D0_hertz"] == pytest.approx(1000) and found["values"]["A1_max"] == 3.3
            assert Path(found["analog_svg"]).exists() and found["seconds"] == 0.5
            rows = (await ok(client, "decode_protocol", device="saleae", protocol="uart", signals={"data": 0}))["result"]
            assert [row["data"] for row in rows] == ["0x4F", "0x4B"]
            assert "needs clock" in await refused(client, "decode_protocol", device="saleae", protocol="spi", signals={"mosi": 0})

    asyncio.run(scenario())
    assert (folder / "saleae.log").read_text().count("manager closed") == 2


SCRIPT = """
step supply --measure psu --min volts=4.9 --max amperes=0.5
step core --measure dmm --max value=1.9
step rail --measure scope --channels 1,2 --min volts_1=3.2 --max volts_max_2=3.1
step clock --measure scope --channels D0 --min D0_hertz=990 --max D0_hertz=1010
step reset --measure saleae --channels D0,A1 --min A1_max=3
step again --measure dmm --min value=2
"""


def test_steps_of_a_pipeline_measure(connect, bench, monkeypatch):
    """Without a board: the instruments of "uses" are locked by the run, and a value outside of its limit fails the step."""
    folder, _ = bench
    config = folder / "target_boards.toml"
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))
    config.write_text(f'pipelines_dir = "{folder}/pipelines"\n{config.read_text()}')
    job = folder / "pipelines" / "rails"
    job.mkdir(parents=True)
    (job / "rails.toml").write_text(f'directory = "{folder}"\nuses = ["psu", "dmm", "scope", "saleae"]\n')
    (job / "rails.sh").write_text(SCRIPT)

    def run(*arguments):
        command = [*RUN_WITH_ALL_CHANNELS, "run", "rails", "--json", *arguments]
        return subprocess.run(command, capture_output=True, text=True, timeout=90, stdin=subprocess.DEVNULL)

    assert "Ask the user for approval" in run().stderr
    result = run("--approved")
    assert result.returncode == 1, result.stdout + result.stderr
    steps = {step["name"]: step for step in json.loads(result.stdout)["runs"][0]["steps"]}
    assert [step["status"] for step in steps.values()] == ["passed"] * 5 + ["failed"], steps
    assert steps["supply"]["values"] == {"volts": 5.01, "amperes": 0.25} and steps["again"]["failure"] == "value is 1.8, below 2."
    assert (folder / "calls").read_text().split("\n") == ["open 0", "close"] * 2 + [""]  # free for a script in between

    (job / "rails.toml").write_text(f'directory = "{folder}"\nuses = ["psu"]\n')
    assert "needs uses = " in run("--approved").stdout


BUS = """
step id --spi scope --channels D0,D1,D2,D3 --send "9f 00 00 00" --expect "ef 40" --max byte_3=24
step who --i2c scope --channels D4,D5 --address 0x68 --send 75 --read 1 --expect 68
step wake --i2c scope --channels D4,D5 --address 0x68 --send "6b 00"
step other --i2c scope --channels D4,D5 --address 0x50 --read 1
step wrong --spi scope --channels D0,D1,D2,D3 --send "9f 00 00 00" --expect "c2 20"
"""


def test_steps_send_on_spi_and_i2c(connect, bench, monkeypatch):
    folder, _ = bench
    config = folder / "target_boards.toml"
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))
    text = f'pipelines_dir = "{folder}/pipelines"\n{config.read_text()}'
    config.write_text(text)
    job = folder / "pipelines" / "bus"
    job.mkdir(parents=True)
    (job / "bus.toml").write_text(f'directory = "{folder}"\nuses = ["scope"]\n')
    (job / "bus.sh").write_text(BUS)

    def run():
        command = [*RUN_WITH_ALL_CHANNELS, "run", "bus", "--json", "--approved"]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        assert result.stdout, result.stderr
        return {step["name"]: step for step in json.loads(result.stdout)["runs"][0]["steps"]}

    assert "set allow_outputs = true" in run()["id"]["failure"] and not (folder / "calls").exists()
    config.write_text(text.replace('[devices.scope]\n', '[devices.scope]\nallow_outputs = true\ninput_only_pins = { DIO3 = "the board drives it" }\n'))
    assert "must not drive DIO3: the board drives it" in run()["id"]["failure"] and not (folder / "calls").exists()
    config.write_text(text.replace('[devices.scope]\n', '[devices.scope]\nallow_outputs = true\n'))
    steps = run()
    assert [step["status"] for step in steps.values()] == ["passed"] * 3 + ["failed"], steps  # the first failure ends the run
    assert steps["id"]["values"] == {"byte_3": 24} and "0x50 has not acknowledged" in steps["other"]["failure"]
    assert (folder / "calls").read_text().split() == ["open", "0", "drive", "free", "close"] * 4
    (job / "bus.sh").write_text("\n".join([BUS.splitlines()[-1], "step after true"]))
    assert run()["wrong"]["failure"] == "Received 00 ef 40 18, expected c2 20."
    (folder / "no-pull-up").touch()
    (job / "bus.sh").write_text("\n".join([BUS.splitlines()[2], "step after true"]))
    assert "pull-up" in run()["who"]["failure"]


@pytest.mark.parametrize(
    "entry, reason",
    [
        ({"spi": "scope", "channels": ["D0"], "send": "9f"}, "clock, MOSI, MISO"),
        ({"spi": "scope", "channels": ["D0", "D0", "D1", "D2"], "send": "9f"}, "clock, MOSI, MISO"),
        ({"spi": "scope", "channels": ["D0", "D1", "D2", "D3"]}, "needs send"),
        ({"spi": "scope", "channels": ["D0", "D1", "D2", "D3"], "send": "9f0"}, "must be bytes"),
        ({"i2c": "scope", "channels": ["D4", "D16"], "address": "0x68", "read": 1}, "SCL and SDA"),
        ({"i2c": "scope", "channels": ["D4", "D5"], "address": "0xD0", "read": 1}, "7-bit address"),
        ({"i2c": "scope", "channels": ["D4", "D5"], "address": "0x68"}, "needs send, read"),
        ({"expect": "x", "read": 1}, "needs spi or i2c"),
    ],
)
def test_wrong_bus_steps(entry, reason):
    with pytest.raises(ToolError, match=reason):
        _parse_step("test.a", "a", entry)


@pytest.mark.parametrize("entry", ['digilent = "a b"', "digilent = 210321", 'digilent = "auto"\nserial = "/dev/x"', 'digilent = "auto"\nopenocd = "x.cfg"'])
def test_wrong_configuration(tmp_path, monkeypatch, entry):
    path = tmp_path / "target_boards.toml"
    path.write_text(f"[devices.scope]\n{entry}\n")
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(path))
    with pytest.raises(ToolError, match="digilent|Digilent"):
        load_config()


def test_noise_has_no_frequency():
    noise = [0.01 * (-1) ** index for index in range(100)]
    assert describe(1, noise, 1000, 5).frequency_hz is None
    result = describe(1, [2.0, 2.0, 0.0, 0.0] * 25, 1000, 5)
    assert (result.frequency_hz, result.mean, result.rms) == (250, 1, 1.4142)


def test_only_the_important_part_is_drawn():
    def part(*columns, frequencies=(None,)):
        return important_part(list(columns), list(frequencies), 1000, 0.1)

    flat = [3.3 + 0.01 * (index % 2) for index in range(2000)]
    square = [float(index // 50 % 2) for index in range(2000)]
    assert part(flat) is None
    assert part(square, frequencies=(10.0,)) == range(400)  # four periods
    assert part(flat, square, frequencies=(None, 10.0)) == range(400)

    peak = list(flat)
    peak[1500:1504] = [5.0] * 4
    drop = [3.3] * 700 + [0.0] * 1300
    for values, place in ((peak, 1500), (drop, 700), ([3.3] * 1995 + [0.0] * 5, 1995)):
        found = part(values)
        assert len(found) == 200 and place in found and found.stop <= 2000
    assert part([index / 2000 for index in range(2000)]) == range(2000)  # a slow change
    assert len(part([0.0, 1.0] * 8, frequencies=(1.0,))) == 16  # not more than there is


@pytest.mark.parametrize("broken, message", [("FDwfDigitalSpiWriteRead", "WriteRead"), ("FDwfDigitalI2cReset", "I2cReset")])
def test_pins_are_released_after_an_error(broken, message):
    called = []

    class Unplugged:
        _handle = None

        def _call(self, function, *arguments):
            called.append(function)
            if function in (broken, "FDwfDigitalI2cReset"):
                raise ToolError(function)

    with pytest.raises(ToolError, match=message):
        digilent_bus.spi(Unplugged(), 0, 1, 2, 3, b"a", 1e6)
    assert called[-4:] == ["FDwfDigitalSpiReset", "FDwfDigitalI2cReset", "FDwfDigitalOutReset", "FDwfDigitalOutConfigure"]
