# Signal & Waveform Analysis

<br/>

!!! abstract "Signal & Waveform Analysis"
    Measure the **signals** of a board with an oscilloscope or a logic analyzer, and look at the recording in **GTKWave**. GTKWave also shows the signals of a **simulation**, because both are `.vcd` files.
    [Electrical Verification](electrical-verification.md) · [RTL Verification](rtl-verification.md) · [Test Equipment](../test-framework/test-equipment.md)

The tests work with `mock`, so you can prepare them before the instrument is there. The column **Tried** is about real hardware.

## Signals

<br/>

!!! danger "Board wiring: wrong wires can destroy the board"
    Check the voltage of each pin first, and connect ground before anything else. Outputs of an instrument stay off until you allow them, see [Protect the Hardware](../test-framework/test-equipment.md#protect-the-hardware).

| Question | Equipment | Test | AI agent | Tried |
|---|---|---|---|---|
| **Does a pin change, and how fast?** | [Saleae](../test-framework/test-equipment.md#saleae), [Digilent](../test-framework/test-equipment.md#digilent) | `CT-BENCH-002` | `capture_logic` | Only the Digilent, without a board |
| **How long from power on to the first signal?** | Power supply and Saleae or Digilent | `CT-BENCH-003` | - | No |
| **Is the level right, such as 3.3 V?** | Digilent oscilloscope | `CT-BENCH-004` | `capture_waveform` | Only the Digilent, without a board |
| **Are the bits of the UART right?** | Digilent logic analyzer | `CT-UART-005` | `capture_logic` | No |
| What was sent on the bus? | Saleae, with its program Logic 2 | `CT-SALEAE-*` | `decode_protocol` | No |

## Look at a Waveform

<br/>

Tests with an oscilloscope, a logic analyzer, or a simulation save the files of this table for each waveform in the folder of the job. The tool `capture_waveform` saves `.csv`, `.mat`, and `.vcd` in `result/<BOARD_ID>/captures/`, and an `.svg` only if the signal changes. For a test:

| File | Shows | Open it with |
|---|---|---|
| `CT-DIGILENT-004-1.svg` | The important part, also in the published result | A browser |
| **`CT-DIGILENT-004-1.vcd`** | All samples, to zoom and to measure times | **GTKWave** |

**Without the server:** the result page has two links below each picture.

| Link | What it does |
|---|---|
| **open in the browser** | Shows all samples in [Surfer](https://surfer-project.org/), a free viewer. Nothing has to be installed. It is a page of another project, and reads the file from this public site |
| **download for GTKWave** | The `.vcd` file, for GTKWave on your own computer |

Results from before v0.28.0 have only the picture.

```bash
sudo apt install gtkwave
gtkwave ~/workspace/result/<BOARD_ID>/<RUN_ID>/run-001-test-CT-DIGILENT-004-1.vcd
```

In VS Code Remote (Linux server), the extension **VaporView** (`lramseyer.vaporview`) opens the same file without GTKWave. This was not tried yet. The tool `run_rtl_simulation` shows no waveform over 50 MB: open the file in GTKWave, or simulate a shorter time.

In GTKWave, double-click a signal to show it. For voltages, select `Data Format`, then `Analog` and `Step` in its context menu.

!!! example "Screen: a waveform"
    The picture of `CT-DIGILENT-004` with `mock`: the signal is **simulated**, but a real device gives the same kind of picture.

    ![Square wave of 10 kHz on DIO 0, with equally long high and low parts](../imgs/digilent_pattern.svg)

    | On the screen | Meaning |
    |---|---|
    | **Name** at the signal | The pin that was measured |
    | **High and low parts** | Equally long, so the duty is 50% |
    | **Time axis** | One period takes 0.1 ms at 10 kHz |

    If the periods are different, look at the clock of the sender. If the line stays high or low, look at the wire first.

??? question "Waveform result: why it has no DV number"
    It gives no result: a person looks at it. The tests that decide are `DV-RTL-*` and `CT-*`.

!!! note "Waveform checks: Python decides, GTKWave only shows"
    GTKWave needs a screen and cannot tell whether a signal is right. So a test never waits for it. For MATLAB, `capture_waveform` also saves a `.mat` file.

!!! success "Next"
    The signals are right, but the board still behaves strangely: [Firmware Analysis](../analysis/firmware-analysis.md).
