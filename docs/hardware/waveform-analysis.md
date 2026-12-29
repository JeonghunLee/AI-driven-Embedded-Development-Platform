# Waveform Analysis

<br/>

!!! abstract "Waveform Analysis"
    **GTKWave** shows the signals of a **simulation**, so that you can zoom and measure times. It also opens the recordings of an oscilloscope or a logic analyzer, because they are `.vcd` files as well.
    [Hardware Verification](overview.md) · [RTL Verification](rtl-verification.md) · [Test Equipment](../test-framework/test-equipment.md)

Tests with an oscilloscope, a logic analyzer, or a simulation save two files for each waveform in the folder of the job. The tool `capture_waveform` saves `.csv`, `.mat`, and `.vcd` in `result/<BOARD_ID>/captures/`, and an `.svg` only if the signal changes. For a test:

| File | Shows | Open it with |
|---|---|---|
| `CT-DIGILENT-004-1.svg` | The important part, also in the published result | A browser |
| **`CT-DIGILENT-004-1.vcd`** | All samples, to zoom and to measure times | **GTKWave** |

```bash
sudo apt install gtkwave
gtkwave ~/workspace/result/<BOARD_ID>/<RUN_ID>/run-001-test-CT-DIGILENT-004-1.vcd
```

In the VS Code window of the server, the extension **VaporView** (`lramseyer.vaporview`) opens the same file without GTKWave. This was not tried yet.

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

!!! question "Why it has no DV number"
    It gives no result: a person looks at it. The tests that decide are `DV-RTL-*` and `CT-*`.

!!! note "Python decides, GTKWave only shows"
    GTKWave needs a screen and cannot tell whether a signal is right. So a test never waits for it. For MATLAB, `capture_waveform` also saves a `.mat` file.

!!! success "Next"
    Order the design and test it: [Order and Finished Board](order-and-finished-board.md).
