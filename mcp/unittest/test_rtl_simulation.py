"""run_rtl_simulation and get_waveform with the real Icarus Verilog, through the Build MCP."""

import asyncio
import os
import shutil
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not shutil.which("iverilog") and "CI" not in os.environ, reason="not installed: iverilog")

COUNTER = """
module counter(input wire clk, input wire reset, output reg [3:0] count);
    always @(posedge clk) count <= reset ? 4'd0 : count + 4'd1;
endmodule
"""
BENCH = """
`timescale 1ns/1ps
module bench;
    reg clk = 0, reset = 1;
    wire [3:0] count;
    counter dut(.clk(clk), .reset(reset), .count(count));
    always #5 clk = ~clk;
    initial begin
        #12 reset = 0;
        #100 if (count !== 4'd10) $display("ERROR: count is %0d", count);
        END
    end
endmodule
"""


@pytest.fixture
def simulate(tmp_path, connect):
    path = tmp_path / "target_boards.toml"
    path.write_text(f'result_dir = "{tmp_path}/result"\n{path.read_text()}')

    def _simulate(bench, *more, **arguments):
        """Return the result of the simulation, and of the calls of get_waveform after it."""
        (tmp_path / "counter.v").write_text(COUNTER)
        (tmp_path / "bench.v").write_text(bench)

        async def scenario():
            async with connect("claude") as client:
                sources = [str(tmp_path / "counter.v"), str(tmp_path / "bench.v")]
                results = [await client.call_tool("run_rtl_simulation", {"sources": sources, "top": "bench", **arguments})]
                for call in more:
                    results.append(await client.call_tool("get_waveform", {"file": results[0].structured_content["waveform"], **call}))
                return [result.content[0].text if result.is_error else result.structured_content for result in results]

        return asyncio.run(scenario())

    return _simulate


def test_a_counter_and_its_waveform(simulate):
    result, some, part, wrong, late = simulate(
        BENCH.replace("END", "$finish;"), {}, {"signals": ["count", "clk"], "start_ns": 20, "end_ns": 40}, {"signals": ["nothing"]}, {"start_ns": 500}
    )
    assert result["passed"] and not result["failure"], result
    assert "count" in some["all_signals"] and some["end_ns"] == 112
    assert part["signals"]["count"] == [{"time_ns": 20, "value": 1}, {"time_ns": 25, "value": 2}, {"time_ns": 35, "value": 3}]
    assert part["signals"]["clk"][0] == {"time_ns": 20, "value": 0} and "<svg" in Path(part["svg"]).read_text()
    assert "No signal 'nothing'" in wrong and "clk" in wrong and "ends at 112 ns" in late


def test_a_wrong_logic_fails(simulate):
    [result] = simulate(BENCH.replace("4'd10", "4'd9").replace("END", "$finish;"))
    assert not result["passed"] and result["failure"] == "ERROR: count is 10" and result["waveform"]
    [result] = simulate(BENCH.replace("END", '$fatal(1, "stop here");'))
    assert not result["passed"] and "stop here" in result["output"]
    [result] = simulate(BENCH.replace("reg clk", "regg clk"))
    assert result["failure"] == "It could not be compiled." and result["issues"] and result["waveform"] is None


def test_an_early_error_before_a_long_output_fails(simulate):
    long = 'repeat (30000) $display("ok, one more line of a long output of the testbench"); $display("the end"); $finish;'
    [result] = simulate(BENCH.replace("END", f'$display("ERROR: early"); {long}'))
    assert not result["passed"] and result["failure"] == "ERROR: early" and [issue["text"] for issue in result["issues"]] == ["ERROR: early"]
    assert "ERROR" not in result["output"] and "the end" in result["output"] and len(result["output"]) == 4000
    assert simulate(BENCH.replace("END", long))[0]["passed"]


def test_unknown_and_not_driven_signals(simulate):
    bench = "`timescale 1ns/1ps\nmodule bench;\n reg a = 0;\n initial begin #10 a = 1'bx; #10 a = 1; #10 a = 1'bz; #10 a = 0; #10 $finish; end\nendmodule\n"
    _, wave = simulate(bench, {})
    assert [(change["time_ns"], change["value"]) for change in wave["signals"]["a"]] == [(0, 0), (10, "x"), (20, 1), (30, "z"), (40, 0)]
    svg = Path(wave["svg"]).read_text()
    assert ">X</text>" in svg and ">Z</text>" in svg


def test_a_testbench_without_an_end(simulate):
    [result] = simulate(BENCH.replace("always #5", "always #5000000").replace("END", ""), timeout_seconds=1)
    assert "did not end within 1 seconds" in result["failure"]


def test_what_is_refused(simulate, tmp_path):
    assert "name of a Verilog module" in simulate(BENCH, top="bench; rm")[0]
    assert "absolute path" in simulate(BENCH, sources=["bench.v"])[0]
    good = BENCH.replace("END", "$finish;")
    secret = tmp_path / "secret.vcd"
    secret.write_text("$timescale 1 ns $end $enddefinitions $end")
    assert "not a .vcd file in result/<BOARD_ID>/captures" in simulate(good, {"file": str(secret)})[1]
