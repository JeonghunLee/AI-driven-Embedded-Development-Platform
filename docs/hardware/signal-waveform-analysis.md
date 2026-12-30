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

!!! warning "Analog signals: Surfer and GTKWave show them only roughly"
    Both are made for **digital** signals, with 0 and 1. They draw two voltages one below the other, **each with its own scale**: two lines of the same height can be different voltages. So the link of a voltage opens a graph of this site, with all channels on **one** axis.

| Link | What it does |
|---|---|
| **open in the browser** | Shows all samples. Nothing has to be installed, and no file has to be opened. **Digital:** in [Surfer](https://surfer-project.org/), a page of another project, which reads the file from this public site. **Voltage:** in the graph of this site. Wheel: zoom, drag: move, double-click: show all |
| **download for GTKWave** | The `.vcd` file, for GTKWave on your own computer |

Results from before v0.28.0 have only the picture.

??? info "Open in the browser: `real` opens the graph, `wire` opens Surfer"
    **Only the `.vcd` file decides.** There is no setting for it. The file names the kind of each signal, and the site reads it when it is built:

    | Kind in the file | Signal | The link opens |
    |---|---|---|
    | **`real`** | A voltage, such as 1.003 V | **The graph of this site:** all channels on one axis, in V or mV |
    | **`wire`**, `reg` | Digital: 0 and 1, or a bus of several bits | **Surfer:** each signal in its own row |
    | Both in one file | Voltages and digital signals | **Surfer** |

    The kind is in the first lines of the file, after `$var`:

    ```text
    $var real 64 ! Channel_1 $end    a voltage
    $var wire 1 ! DIO_0 $end         a digital signal
    ```

    **The test does not need the picture.** It compares the measured values with its limits, and passes or fails without anybody looking. The picture is for people who want to know why.

??? example "Screen: all signals in the browser, with Surfer"
    **Result page → a test with a picture → All samples: open in the browser**

    ![Surfer with the signals of the FIFO: the clock at the top, below it the counters, the data, and the states](../imgs/surfer_fifo.png)

    | On the screen | Meaning |
    |---|---|
    | **Left** | Name of each signal. `[7:0]` is a bus of 8 bits |
    | **Right** | The signals over the time. A voltage is drawn as a line |
    | **Numbers** in a bus | Its value, in hexadecimal |
    | **Purple**, `zz` | Nothing drives this signal at this time (high impedance) |

    | You want to | Do this |
    |---|---|
    | See a short time | `Ctrl` + mouse wheel, at the place that you want to see |
    | See everything again | The button **Zoom to fit** in the bar at the top |
    | Remove a signal | Click its name, then `Delete` |
    | Choose signals yourself | Key `B` opens the list at the left. Click the **scope**, then the signal below **Variables**. The button `+` adds all of them |

    **No signals, only the start page of Surfer?** The file is loaded, but no signal is chosen: click the scope at the left, then `+` next to **Variables**.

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
