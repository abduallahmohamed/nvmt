# What ships in nvmt 0.6.0 and what is in development

The table describes PyPI 0.6.0. The [field review](FIELD-REVIEW.md) also covers tests and features of the 0.6.1.dev0 source preview. For a first run, follow the [library guide](LIBRARY.md). The installed package includes ten setups. The chapter experiments, example recordings, training code and test suite live in this repository. Some directory numbers predate the final chapter order.

## Chapter map

| Chapter | In the installed package | Evidence and boundaries |
|---|---|---|
| 0 · Introduction | `nvmt.setups()`, `Config.setup`, `run` | [Examples](examples/) replay files and stream samples. |
| 1 · Inside the IMU | `IMU`, `calibrate_accel`, `calibrate_gyro`, `calibrate_mag` | Tests cover units, bad fits and repeating a fit. Allan variance experiments use [repository code](sim/allan.py). |
| 2 · Online calibration | Gyro bias, compass calibration and field gating | Online calibration settled in 28 of 39 BROAD trials. Temperature tables and joint gyro–compass calibration are outside the tracker. |
| 3 · Conditioning | `Conditioning` handles spikes, vibration and clipping | Whole-record processing can use future samples. Evaluate streaming separately. |
| 4 · Attitude | Six- and nine-axis setups, initialization and attitude gating | BROAD provides optical truth. Heading drifts without an absolute reference. Trial 31 fixed-calibration heading RMSE rose from 1.58° in the book to 2.36°. |
| 5 · GNSS | `Tracker.add_satellites` computes a position fix with satellite screening | Synthetic geometry tests. A receiver can supply corrected fixes. The package does not calculate RTK or PPP corrections. |
| 6 · Outdoor tracking | `Tracker`, `FixTracker`, GPS gating, pressure, stationary updates, `PositionCalibration` | Six ULISS walks, pressure on one. Fit uncertainty on separate reference sessions. Corrections change reported spread only. |
| 7 · Classical motion | Position-only model bank, wheel speed, bicycle steering | One real wheel-speed drive. Delayed steering is tested by replay. Robot, drone and boat setups shipped with simulation evidence. The source preview adds hardware replays with limited references. |
| 8 · Learned motion | Optional learned walking aid during GPS gaps | The default had lower median per-walk P90 at both outage lengths. Individual routes varied. Training and ablations are repository experiments. |
| 9 · Prediction | `predict`, classical forecasts and optional learned walking forecast | Outage tracking error does not measure forecasting accuracy. Learned car forecasting and forecast feedback are excluded. |
| 10 · Tight fusion | Offline `run_tight`, fixed-lag and batch smoothing | Synthetic raw observations. Start with five usable satellites and motion. Initial tilt uses 0.5 s of IMU data. No carrier phase. Loose smoothing rebuilds from IMU and GPS and warns about excluded aids. |
| 11 · Timing | `ClockSync.fit`, explicit receipt times, late-data policies and replay | Offset and drift require matched events. Tests cover delayed fixes, pressure and controls with different output rates. |
| 12 · Cold start | Initial state and compass, motion or unknown heading | A car moving away without established heading reached 272.93 m P90 in a 30 s outage. Street-side inference is a [chapter experiment](ch10/). |
| 13 · Assessment | `session_record()` and `compare_sessions` | Sample loss is relative to the configured nominal rate. Fleet comparison defaults to 30 sessions per group. See [assessment experiments](ch11/). |
| 14 · Specialized agents | No runtime agent | [Repository evaluation harness](ch12/) and recorded judgments. |
| 15 · Self-improvement | No automatic deployment or tuning in the tracker | [Repository experiments and decision gates](ch13/). |
| 16 · Conclusion | No additional API | Choose a setup with evidence for your sensors and verify it on your device. |

## What the checks establish

All 177 distinct Python file references found in the chapter text resolve in the published source tree. The 175 matching files compile. Some references use both a short and a full path. For the integrity seed sweep use [the experiment](09_integrity.py), and for its figure use [the plot script](../figures/09_integrity.py). Compilation checks syntax only.

[Public API checks](tests/test_nvmt_reference.py) verify 34 exports including the version, then load, serialize, reload and validate all ten setups.

[Option tests](tests/test_nvmt_options.py) exercise all 33 settings, compare defaults and check the printed section references when the manuscript is available. Some automatic choices deliberately resolve to the same mode as an explicit setting. The [guide](LIBRARY.md#options-by-chapter) lists 13 unavailable topics. [Component tests](tests/test_nvmt_component_contracts.py) and [integration tests](tests/test_nvmt_integration_review.py) check interactions. These tests sample combinations and cannot establish correctness for every mounting, platform and clock.

[Benchmark data](examples/results/benchmark-0.6.0.json) report per-recording results. The 42 former holdout segments now serve as regression data. All car segments come from one vehicle and share GPS with the reference. Repeated gaps from one walk are correlated.

## What changed after the release

The [field review](FIELD-REVIEW.md) reports the failed cases alongside the results. New APIs below are available in **0.6.1.dev0 from source**. The [0.6.0 benchmark](examples/results/benchmark-0.6.0.json) remains available alongside the [development benchmark](examples/results/benchmark.json).

| Area | Completed | Remaining evidence |
|---|---|---|
| Input validation | Shared file and clock parsing, GPS-only, wheel, steering and range checks. [Input tests](tests/test_nvmt_input_review.py) and [edge cases](tests/test_nvmt_check_edges.py). | Controlled hardware recordings of deliberate scale and timestamp faults. Unit checks can be inconclusive during low motion. |
| Smoothing and reporting | [Tests](tests/test_nvmt_passes.py) cover sensor use by pass, accepted fixes after replay, resets, outages and withheld measurements. | A joint offline solution with direct auxiliary sensor factors. Loose smoothing still uses IMU and GPS only. |
| Accuracy | Matched BROAD experiment isolates the coordinate effect. External walking and driving results include tails and interval coverage. | Validate a frame-invariant update across every trial before replacing the chapter implementation. Repeat uncertainty calibration on independent devices. |
| Raw GNSS | Moving and stationary phone starts, real SPAN reference, restricted satellite counts and withheld epochs. | Real loss and reacquisition, independent trips and independent confirmation of the suspected code and Doppler clock mismatch on SF-1 Pixel4. |
| Forecasts | Matched launches on two external PedROAM routes and three development walks, four horizons and six models. | More participants, devices and environments before recommending a different default. |
| Platforms | NCLT robot and PX4 quadrotor and boat logs, GPS-only comparisons, disclosed reference limitations. | Independent ground truth, stops, motion, real outages and boats above the heading threshold. |
| Research workflows | Archived scores reproduced and a harmful change rejected by the frozen gate. | Repeat on prospectively frozen trials before any deployment decision. |

A method discussed in the book can remain outside the runtime. Adding an estimator requires an input contract, a baseline and repeatable evidence that it helps.
