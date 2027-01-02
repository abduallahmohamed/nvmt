# Field checks and reproducibility · 2 January 2027

The [release benchmark](examples/results/benchmark-0.6.0.json) covers the recordings used in development. These additional checks ask how the same settings behave on other devices, whether forecasts improve on constant velocity and which sensors influence the result. The phone, forecast and orientation checks used **0.6.0**. The raw-satellite and hardware checks used **0.6.1.dev0**, available from source.

P90 is the horizontal distance in metres that contains 90% of the errors. A median of recording P90s gives each recording equal weight. **Coverage** counts north and east errors within 1.96 reported standard deviations separately. It is not a circular confidence region.

## How the checks fit together

The [source benchmark](examples/results/benchmark.json) uses [the frozen preview](https://github.com/abduallahmohamed/nvmt/commit/0887d89859b8a4d8e3c645b96b24d3ba345bb246). The 118 jobs cover six walks with and without outages, one pressure replay, 39 BROAD trials and 66 vehicle replays including two high-rate repeats. They share recordings. All 118 jobs completed without omissions. All scores and summaries matched 0.6.0 exactly. The raw GPS and platform studies below are separate checks. Run `python examples/benchmark.py` with the full data cache to score them again.

The benchmark does not exercise every input path. [Integration tests](tests/test_nvmt_passes.py) check that smoothing reaches the exact correction time even between IMU ticks. On a straight 20 m/s track, a fix just short of 2.1 seconds should put the vehicle about 22 m north of its position at 1 second. The old smoothed output briefly moved backwards. [Startup tests](tests/test_nvmt_lever.py) separate velocity caused by a rotating offset antenna from motion of the IMU. [Receipt tests](tests/test_nvmt_check_edges.py) cover stale sensor readings and duplicate fixes delivered out of order.

## Walking on a new phone

Two participants carried Pixel 10 Pro phones on each of two Hong Kong routes from [PedROAM](https://github.com/IPNL-POLYU/PedROAM-Dataset). We withheld system location for 30 seconds starting at second 60 and every 120 seconds thereafter. Both methods received identical fixes and reported accuracy. Only the walking tracker also received the IMU. We scored both at the same valid reference epochs after startup. All four runs started.

| Recording | Location only in gaps | Walk tracker in gaps | Walk tracker outside gaps | Walk coverage in gaps |
|---|---:|---:|---:|---:|
| 0422-AM2 · P02 | 6.57 | 6.76 | 8.97 | 99.6% |
| 0422-AM2 · P04 | 7.37 | 8.00 | 5.79 | 99.0% |
| 0423-PM · P02 | 28.42 | 27.30 | 24.13 | 86.5% |
| 0423-PM · P04 | 34.04 | 35.80 | 30.67 | 84.6% |

The IMU reduced gap P90 on one of four recordings. The location service may already use inertial information. The reference is on the person's back, without a correction for the distance to the phone. The offline loader interpolates acceleration onto the gyro clock. [Walking results](examples/results/pedestrian-review.json)

## Forecasting from a common state

All six predictors saw the same tracker state before the next observation. Errors include uncertainty in the starting position. We used continuous location updates between forecasts. These figures answer a different question from the outage tests.

| Model | PedROAM 0.5 s | 1 s | 2 s | 5 s | ULISS 5 s |
|---|---:|---:|---:|---:|---:|
| Stay in place | 16.38 | 16.39 | 16.42 | 17.48 | 7.82 |
| Constant velocity | 16.59 | 16.65 | 16.82 | 17.09 | 4.32 |
| Constant acceleration | 16.59 | 16.65 | 16.80 | 17.04 | 4.28 |
| Singer | 16.59 | 16.65 | 16.82 | 16.99 | 4.28 |
| Coordinated turn | 16.59 | 16.65 | 16.81 | 17.05 | 4.20 |
| Learned | 16.58 | 16.46 | 16.47 | 17.14 | 5.24 |

Each entry is the median recording P90. [PedROAM](examples/results/external-forecast.json) supplied 1,171 launch times on recordings outside model development. We used the latest available acceleration, assumed samples arrived at measurement time and skipped launches whose endpoints required interpolation across a reference gap longer than 1.2 seconds. The small differences do not establish a winner.

[ULISS](examples/results/forecast-review.json) supplied 189 launches on three S2 walks. The foot trajectory was placed on GPS once for scoring. S2 was excluded from gradient fitting, but the underlying motion network was selected using S2 error. The forecast head used validation scores. Treat ULISS as a development comparison.

## Vehicle mounting and uncertainty

We evaluated the frozen car setup against a separate SPAN receiver on [GSDC 2021](https://www.kaggle.com/competitions/google-smartphone-decimeter-challenge-2021/data). Eight of eleven traces included IMU samples. Inputs were phone IMU and competition position fixes without speed or course. We took first, middle and last minutes of the longest continuous overlap and withheld fixes from second 20 through 50. A phone's top edge is a poor stand-in for the vehicle's forward axis when the mount points it upward.

After observing large errors, we estimated each mounting rotation using gravity and Doppler speed in the first 120 seconds. Fourteen later windows allowed a paired comparison. Median gap P90 fell from **986.53 m with mismatched axes to 52.83 m with fitted rotation**. The worst mounted window still reached 497.60 m. All 14 produced positions, but one had heading uncertainty above 45° just before the gap. This is an exploratory mounting check.

Applying uncertainty scales from another car and receiver reduced median gap coverage across those 14 mounted windows from 100% to 75.7%. With fresh fixes it fell from 95.4% to 75.3%. The fresh subset uses age up to 1.5 seconds and can overlap the start of a gap. Do not combine their counts. Fit and validate on separate recordings from the intended installation. [Window results and frozen scales](examples/results/road-review.json)

## Raw GNSS and startup

Three GSDC traces lacked IMU and one lacked an eligible moving start. Seven one-minute windows across three drives remained. We used GPS L1 ranges and range rates, with a separate 120-second mounting interval. The competition position solution enters satellite geometry preprocessing. The independent SPAN trajectory is reserved for evaluation.

The source preview keeps the first valid reading for each satellite and timestamp. It orders the retained readings by time and satellite ID. By default the filter judges each satellite against the same predicted state before applying the epoch together. Sequential updates are still available. We changed the method after seeing order sensitivity on these same drives, so the results need replication.

Median window P90 was 3.14 m for tight fusion and 3.79 m for the competition baseline, which uses more signals. On SF-1 Pixel4, tight fusion reached **56.28 m** against 8.52 m for the baseline. The filter rejected 388 of 506 post-start codes on that trace. Seven epochs lost every code and 28 consecutive epochs had fewer than four accepted codes. Treat sustained low support as degraded tracking even when measurements keep arriving. First fixes were timestamped 0.089–0.100 seconds after the selected IMU start, but tilt initialization read about 0.50 seconds ahead. These timestamps do not measure live startup latency.

In the middle 20 seconds, median P90 was 3.13 m with all eligible observations, 6.19 m with at most three satellites and 160.32 m with none. Three beat none on all seven windows. Removing observations after preprocessing tests the filter with restricted inputs. It cannot reproduce a receiver losing and reacquiring lock. [Raw range results](examples/results/field-review-gsdc.json)

### Why the worst phone lost support

On SF-1 Pixel4 the fitted slope of the receiver clock bias from code measurements was −0.11 m/s. Median clock drift from Doppler was +0.85 m/s. An inconsistency between these two estimates could explain the repeated rejections. The recordings cannot establish the cause.

We tried two changes after seeing the failure. Turning off rejection reduced that phone’s P90 from 56.28 m to 3.04 m but worsened two other traces. Subtracting the estimated common Doppler drift at each solvable epoch reduced it to 2.62 m but worsened all six other traces. On MTV-2 Pixel4XL, P90 increased from 2.66 m to **3,404.59 m**. Neither experiment changed the defaults. Inspect sustained rejection and clock consistency before relying on the solution. [Clock results](examples/results/clock-review.json)

### Starting from rest

Eight windows began with five low-speed Doppler estimates. The other three traces lacked IMU. None of the eight claimed an observed heading at startup. Median horizontal P90 was 7.76 m at rest and 5.22 m in motion. When we withheld 20 seconds of updates at departure, the moving P90 rose to 90.07 m. Over just the matched 20 seconds, P90 rose from 4.85 m to 153.81 m and worsened in every pair. SPAN course during motion is a proxy for heading. [Stationary results](examples/results/stationary-review.json)

## Robot, quadrotor and boat logs

We withheld GPS from seconds 40 to 60. Each value is the P90 discrepancy from a reference receiver across that interval. Smaller discrepancies do not establish better true positions.

| Hardware | Tracker | GPS-only tracker | Reference |
|---|---:|---:|---|
| NCLT Segway | 18.99 | 18.99 | Separate NovAtel receiver |
| PX4 quadrotor | 19.28 | 4.11 | Withheld onboard GPS |
| PX4 boat 1 | 12.41 | 12.42 | Withheld onboard GPS |
| PX4 boat 2 | 7.19 | 7.20 | Withheld onboard GPS |

The [Michigan NCLT](https://robots.engin.umich.edu/nclt/) run began with unresolved heading. Two later exploratory gaps also favored GPS alone. The [PX4 Flight Review](https://logs.px4.io/browse) boats stayed below 2 m/s. The quadrotor result warrants investigation before relying on inertial coasting. These replays confirm that the setups accept hardware logs. None supplies independent ground truth for an accuracy claim. [Hardware results](examples/results/field-review-platforms.json)

### What changed on the quadrotor

We varied pressure and heading policy on the same flight after seeing the first result. All columns measure horizontal P90 disagreement with withheld onboard GPS, in metres.

| Gap in seconds | Auto heading and pressure | Auto without pressure | Unknown heading and pressure | GPS only |
|---|---:|---:|---:|---:|
| 40–60 | 19.28 | 5.60 | 4.11 | 4.11 |
| 80–100 | 4.97 | 6.10 | 4.24 | 4.23 |
| 140–160 | 9.48 | 9.59 | 1.00 | 1.00 |

Pressure only before the first gap gave 5.74 m. Pressure only during it gave 19.06 m. An offline height check first flagged sustained disagreement at 84.10 s, too late to warn about the first gap. Inspect pressure exposure, drift, timing and GPS quality. If heading has weak support, compare `start_heading="unknown"` against automatic startup and GPS alone. The unknown setting also disables ongoing motion-based heading matching. These three intervals from one flight cannot establish a better default. [Sensitivity results](examples/results/field-sensitivity.json)

## Why BROAD 31 differs from the chapter

The book's Madgwick implementation scored 1.58° heading RMSE over 27,045 movement samples. With the same physical starting attitude, re-expressing the inputs in Forward-Right-Down and rotating the output back gave 2.50°. Using midpoint gyro samples then gave 2.51°. The live tracker's rest bias correction reduced that to 2.36°. Switching magnetic gating off did not change this trial.

The implementation normalizes the quaternion gradient before removing its radial component. This makes the effective step depend on the body axes. Projecting onto the tangent plane before normalization gave 2.20° in both frames. It restored frame agreement in the experiment, but did not improve on both original results. We kept the shipped algorithm and the printed values. [Matched initialization and ablations](examples/results/attitude-review.json)

## Reproduction

Run from `book/code` with the dependencies and data described in the [guide](LIBRARY.md). The scripts in [examples](examples/) give commands and data sources. Use the 0.6.0 runtime for the first five scripts and the development source for the raw and platform checks. Keep recording ZIPs outside the source tree. Give the release checkout access to the same data caches, including the GSDC subset for the driving check. Replace the two ZIP arguments with the PedROAM paths for 0422-AM2-2026 and 0423-PM-2026 in that order.

```sh
# Keep the new scripts here and import the release from a second checkout.
stable="$(mktemp -d)/nvmt"
git worktree add --detach "$stable" 018611a9fab7df9c8e511ee18a810e5ab250d28f
export PYTHONPATH="$stable/book/code"
(cd examples && python -c 'import nvmt; assert nvmt.__version__ == "0.6.0"')
python examples/forecast_review.py
python examples/attitude_review.py
python examples/road_review.py
python examples/pedestrian_review.py light.zip harsh.zip
python examples/external_forecast.py light.zip harsh.zip
# Switch back to the preview for the remaining five runs.
export PYTHONPATH=.
python -c 'import nvmt; assert nvmt.__version__ == "0.6.1.dev0"'
python examples/field_review_gsdc.py
python examples/clock_review.py
python examples/stationary_review.py
python examples/field_review_platforms.py --root /tmp/nvmt-field --fetch
python examples/field_sensitivity.py --root /tmp/nvmt-field --fetch
```

### Chapters 14 and 15

From a clean public checkout of v0.6.0 we scored 300 archived responses without sending new prompts. Each arm had 50 responses per model. Generic, placebo and specialized pass counts were 23, 22 and 27 for Claude and 21, 23 and 33 for Kimi. A candidate changing the initial position uncertainty recovered the failed starts but failed the 60-second regression gate. An unchanged candidate failed the recovery and tail-improvement requirements.

```sh
python ch12/12_ab_score.py
python -m pytest -q tests/test_ch12_ab.py::test_the_shipped_column_reproduces_the_cache_it_claims_to tests/test_ch13_loop.py::test_the_gate_convicts_a_real_regression_and_a_no_op
```

This checks the archived grading and gate logic. It does not reproduce a live agent session or establish that an automatic update would be safe to deploy.
