# The nvmt library

Track a device from its sensors: IMU, GPS, compass, barometer, wheel speed. You describe your sensors once, then feed it a recording or
a live stream. It is the tracker built in [The Field Guide to Non-Visual Motion Tracking](https://abduallahmohamed.com/nvmt/), with settings for selected methods from the book. See [chapter coverage and remaining tests](COVERAGE.md).

This is version 0.6.0, for learning and prototypes. Test it on your own device before you rely on it. It is not for flight control or safety.

[Install](#install) · [Ready setups](#ready-setups) · [Describe your sensors](#describe-your-sensors) · [Live use](#live-use) · [Different and changing rates](#different-and-changing-rates) · [Tracker review](#tracker-review) · [How good is it?](#how-good-is-it) · [What changed](#what-changed-in-060) · [Options by chapter](#options-by-chapter) · [Reference](#reference) · [Limits](#limits)

## Install

```bash
python -m pip install --upgrade nvmt==0.6.0
```

The examples and the short real recordings they use live in the repository, so get them too:

```bash
git clone https://github.com/abduallahmohamed/nvmt.git
cd nvmt/book/code
```

Run it on a real walk that comes with the repository:

```bash
nvmt run examples/uliss_walk.yaml \
    --imu examples/data/uliss_walk_imu.csv \
    --gps examples/data/uliss_walk_gps.csv -o track.csv --plot track.png
```

`track.csv` has one row per IMU sample: status, position, speed, course, roll, pitch, heading, and the error it expects. `--gpx` and
`--geojson` write files for map programs.

## Ready setups

The setup descriptions quote the 0.6.0 release tests. The [tracker review](#tracker-review) expands BROAD coverage to 39 recordings.

| Setup | Sensors | For | Tested on |
|---|---|---|---|
| `car_gps_wheels` | imu, gps, wheel | As car_gps, with wheel speed to carry the track through GPS gaps. | 1 real one-minute drive with wheel speed (comma2k19), seen during development: P90 in a 30 s GPS gap 9 m instead of 14 m. The speed scale and delay below were measured on that same car. |
| `car_gps` | imu, gps | A car with a fixed IMU and GPS, no link to the car itself. | 22 one-minute development segments and 42 originally held out for 0.5.0 (13 drives, now regression data, same car): P50 0.2 to 1.9 m, held out 0.3 to 2.7 m, against the data set's own fused position, which used the same GPS. In a 30 s GPS gap the P90 was 17 m in the middle drive, held out 16 m. Worst 401 and 273 m: cars that had not moved before GPS was lost. |
| `low_power` | imu, gps | A hand-held device that saves power. IMU rate changes, GPS on for a few seconds at a time. | 6 real walks (ULISS), seen during development, thinned on purpose: IMU 25 Hz, GPS 3 s in every 10 s and 0.7 s late. Walking P50 1.0 to 6.3 m. Not tried on a device that really sleeps. |
| `orientation_6axis` | imu | Roll and pitch from the IMU alone, and how far it has turned since the start. | 39 real BROAD recordings against optical truth. Median tilt P50 was 1.6 deg undisturbed and 2.1 deg disturbed. Heading drifts without an absolute reference. |
| `orientation_9axis` | imu, mag | Roll, pitch and heading from IMU and compass. No GPS, no position. | Online compass calibration settled on 28 of 39 real BROAD recordings (36 to 78 s). Median tilt P50 was 1.5 deg undisturbed and 2.6 deg disturbed. Heading P50 was 1.6 and 3.4 deg after removing one constant offset. The other 11 recordings lacked sufficient rotation. |
| `walk_gps_baro` | imu, gps, baro | As walk_gps, with a barometer to steady the height. | 1 real walk with a BMP280 (ULISS): horizontal error unchanged, height moves less from second to second. There is NO height truth in that recording; that the height gets better is shown in simulation only. |
| `walk_gps` | imu, gps | A person walking outdoors, device in the hand, IMU and GPS. | 6 real walks (ULISS, 2 people, one Xsens sensor), seen during development: while walking P50 0.7 to 6.4 m against a foot-mounted reference. In 30 s GPS gaps the P90 was 8 m in the middle walk and 29 m in the worst. Not tried in a pocket, running, or with a phone's own sensors. |
| `boat_gps` | imu, gps | A small boat, IMU fixed to it, and GPS. It rolls, drifts sideways and never lies still. | Experimental. Simulation and two PX4 boat logs below the heading threshold. No independent position truth. |
| `drone_gps_baro` | imu, gps, baro | A small multicopter outdoors, IMU, GPS and barometer. Not for flight control. | Experimental. Simulation and one PX4 quadrotor log with large drift in the first GPS gap. No independent position truth. |
| `robot_gps_wheels` | imu, gps, wheel | A small wheeled robot outdoors, IMU fixed to it, GPS and wheel speed. | Experimental. Simulation and one NCLT Segway log with a separate receiver of uncertain accuracy. No independent position truth. |

Use one by name, or start from it and change only what differs:

```bash
nvmt setups                       # this list
nvmt run car_gps_wheels --imu imu.csv --gps gps.csv --wheel wheel.csv -o track.csv
nvmt init my_device.yaml          # a commented setup file to edit
```

```yaml
# my_device.yaml
setup: car_gps
imu:
  axes: FLU
  gyro_unit: deg/s
```

## Describe your sensors

Four things matter most.

| What | Why | Setting |
|---|---|---|
| Which way x, y and z point | A wrong axis ruins everything | `imu.axes` |
| Units | deg/s read as rad/s is 57 times too fast | `imu.gyro_unit`, `imu.accel_unit` |
| Noise, from the datasheet | Decides how much the IMU is trusted | `imu.preset`, or the numbers |
| When each sample was **measured** | GPS often arrives late | one clock for all sensors |

**Axes.** Pick a name, or write a 3x3 matrix:

```text
Inside nvmt everything is Forward, Right, Down, as seen from the device.
`axes` says where the sensor's own x, y and z point:
  FRD    x forward, y right, z down
  FLU    x forward, y left,  z up      (most robot boards, Xsens)
  RFU    x right,   y forward, z up
  phone  x right,   y to the top edge, z out of the screen (Android and iOS)
  or a 3x3 matrix M with   (Forward, Right, Down) = M times (x, y, z)
Each ROW of M says which sensor axes make up that direction. Example: the board stands on edge,
with x pointing right, y down and z forward:
  Forward = z          M = [[0, 0, 1],
  Right   = x               [1, 0, 0],
  Down    = y               [0, 1, 0]]
Check it at rest: the axis that points UP reads +1 g, so here y must read -1 g.
The transposed matrix is also a rotation, so nvmt cannot refuse it. `nvmt check` finds it on a
vehicle that speeds up, slows down and turns.
```

**Then let it check your data.** Do this before you trust a track:

```bash
nvmt check my_device.yaml --imu imu.csv --gps gps.csv
```

It looks for wrong units, axes, gaps and clocks. When the data cannot show something, it says `NOT CHECKED` instead of `OK`.

`nvmt calibrate` works out offsets and scales from a recording.

## Live use

Call `add_imu` and `add_gps` as samples arrive, and read `state` whenever you want:

```python
import nvmt

imu = nvmt.IMU(gyro_noise=0.01, accel_noise=300, axes="FLU", gyro_unit="deg/s", accel_unit="g")
tracker = nvmt.Tracker(imu, gps=nvmt.GPS(position_std_m=3.0), platform="person")

# in your sensor loop; t is in seconds
tracker.add_imu(t, (gx, gy, gz), (ax, ay, az))
tracker.add_gps(t, lat, lon, alt, h_acc=2.0)

s = tracker.state
print(s.status, s.lat, s.lon, s.speed, s.position_std_m, s.flags)
ahead = tracker.predict(2.0)      # where it will be in 2 seconds
```

Examples to copy, all in [`examples/`](examples):

| File | Shows |
|---|---|
| `your_own_device.py` | The starting point for your own hardware, with a serial port version |
| `live_stream.py` | Real-time tracking with late GPS |
| `changing_rates.py` | Sensors that slow down, pause and come back |
| `car_drive.py` | What wheel speed is worth when GPS goes away |
| `which_way.py` | Orientation only, with and without a compass |
| `full_system.py` | Every stage of the book in one pipeline |
| `compare_options.py` | The book's methods against each other on your data |
| `benchmark.py` | The numbers below |

## Different and changing rates

You do not set a rate. The tracker goes by the time stamps, so each sensor can run at its own speed and change it while running.

- **A late GPS fix** is put back at the time it was measured, and the track is replayed from there. `tuning.history_s` says how late a fix may be (3 s).
- **A hole in the IMU data** widens the stated error. After a long one the tracker starts again.
- **GPS off** gives the status `coasting`, and the stated error grows.

## Tracker review

**2 January 2027 · nvmt 0.6.0.** Compare the [0.5.0 benchmark](examples/results/benchmark-0.5.0.json) with the [0.6.0 benchmark](examples/results/benchmark-0.6.0.json). The [pre-release review](examples/results/tracker-2027-01-02.json) contains additional uncertainty checks and matched compass comparisons. Source hashes in each file identify the corresponding build.

The review ran 118 tasks. Six ULISS walks each had a continuous run and an outage sweep. One also supplied pressure data. The car tests used 22 development segments, two higher-rate repeats and 42 one-minute segments from 13 drives in the same vehicle. All 39 BROAD recordings supplied optical orientation references. The 42 segments now serve as regression data.

### Walking without GPS

Median of six per-walk P90 horizontal errors in metres, measured throughout the gaps. The same foot route was used for each method on a walk. Repeated gaps on one recording are correlated.

| GPS outage | Gaps | 0.5.0 default | 0.6.0 default | 0.6.0 learned aid | GPS only |
|---|---:|---:|---:|---:|---:|
| 30 seconds | 24 | 12.32 | 8.04 | 10.95 | 28.92 |
| 60 seconds | 15 | 25.55 | 18.55 | 23.83 | 49.48 |

The default holds speed and turns with the gyro. The revised tracker includes the turn since the last accepted fix and stops carrying forward an old speed after sustained rest. On S2/TEST_06, 30-second P90 rose from 4.12 to 7.48 m. On S1/TEST_02, 60-second P90 rose from 4.54 to 6.59 m.

Compare the learned aid with holding speed to isolate the model. Both 30-second wins for the learned aid were on training routes. On the three S2 walks outside training and tuning it won 0/3 at 30 seconds and 1/3 at 60 seconds. In 0.6.0, disabling the aid also disables gyro turns when heading is unknown.

### Position, orientation and uncertainty

- **Steady GPS.** Walking P90 was 4.34 m with the tracker and 4.33 m with GPS alone. On one walk, pressure reduced the RMS change in height per second from 0.703 to 0.282 m. There was no independent height reference.
- **Driving.** Across the 42 former holdout segments, median P90 during a 30-second outage was 15.92 m versus 110.52 m with GPS alone. The worst tracker P90 was 272.93 m when the car drove away without an established heading. The reference shares GPS with the tracker. Wheel data were available on only one recording.
- **Compass.** Online calibration settled on 28 of 39 trials. Nine translation trials, one tapping trial and one vibration trial never covered enough orientations. On the 14 undisturbed and 14 disturbed trials with a fit, median heading P90 was 4.62° and 5.87° online, versus 2.70° and 3.01° with fixed calibration. These scores use matching instants after settlement and remove a constant heading offset.
- **Reported uncertainty.** Raw horizontal RMS on the six walks was 2.80 m against 1.89 m stated. During the 42 car outages it was 9.62 m against 41.40 m stated. These are medians of per-recording values. A separate optional correction changes only the reported horizontal spread. It leaves the estimates and filter covariance unchanged.

The correction was fitted on 12 simulated drives and tested on 48 other simulations. Coverage within 1.96 standard deviations averaged 98.5% with fresh fixes and 97.0% in outages, down from 100% in both. A separate road fit on 22 segments gave 93.7% and 96.7% on 42 and 39 eligible segments, respectively. Coverage is per axis, averaged over recordings. Only times with heading uncertainty at most 45° and GPS age up to 30 seconds qualified. Validate on separate recordings with independent truth before using any correction.

### When sensors disagree about time

Supply timestamps in seconds for dictionaries. For CSV input, set `time_unit` for the two timestamp columns. Use matched events in **seconds** for all clock anchors. The measurement and arrival clocks can have independent origins and rates.

```python
import nvmt

cfg = nvmt.Config.setup("car_gps", files={"gps": {
    "time_unit": "ms",
    "clock": {"sensor_s": [300, 400.01, 500.02], "reference_s": [0, 100, 200]},
    "arrival_clock": {"sensor_s": [900], "reference_s": [0]},
}})
gps = nvmt.read_sensor("gps", "gps.csv", cfg.columns("gps"))
report = nvmt.check(cfg, imu="imu.csv", gps=gps)
track = nvmt.run(cfg, imu="imu.csv", gps=gps)
```

For position-only tracking, use either measurement times plus explicit arrivals or arrival stamps with `gps.delay_s`. Both apply the history deadline, including per-fix output. If you want offline reconstruction on measurement time alone, subtract the known delay first and omit both delay and arrival fields.

Here a GPS measurement at 350005 ms maps to 50 s. Receipt at 950100 ms maps to 50.1 s. Omit `arrival_clock` if arrival is already on the reference clock. If supplied, the arrival column must have a finite value for every measurement.

Use one matched event for offset, two to fit a rate and three or more to check consistency. For live use, fit `nvmt.ClockSync.fit(sensor_s, reference_s)` on events known before tracking and call the result on each device timestamp. Split at device restarts. Corrected arrays returned by `read_sensor` retain the mapping through copies and slices. If you export corrected timestamps and read them back, remove the mappings and specify the new units.

- **Delayed controls.** Wheel lag is applied before the history check. Replaying a 0.6-second delay reproduced the on-time bicycle endpoint and reported spread. With a three-second history, controls arriving 3.4 seconds late were rejected with per-fix output and at 1, 10 and 100 Hz. Already delivered positions remain unchanged.
- **Calibration and smoothing.** Recalibration uses raw sensor units. Loose offline smoothing rebuilds from IMU and GPS. Wheel, pressure and compass measurements can help the live pass without entering that smoother.

## How good is it?

**Release benchmark for 0.6.0.** See the [tracker review](#tracker-review) for the comparison with 0.5.0.

Horizontal error in metres, lower is better. Each cell holds three numbers: the middle error (P50) and the error it stays under 90% of
the time (P90), both for the middle recording, and the worst P90 of all recordings. "GPS only" is the same Kalman filter without the IMU. At every
instant it knows only the fixes that had arrived by then.

| Situation | Recordings | Setup | nvmt: P50 / P90 / worst | GPS only: P50 / P90 / worst |
|---|---|---|---:|---:|
| On foot, GPS on | 6 walks, seen | `walk_gps` | 2.1 / 4.3 / 24 | 2.1 / 4.3 / 24 |
| On foot, 30 s without GPS | 6 walks, seen | `walk_gps` | 4.4 / 8.0 / 29 | 5.8 / 29 / 46 |
| On foot, 30 s without GPS | 6 walks, seen | `walk_gps`, learned model | 5.3 / 11 / 27 | 5.8 / 29 / 46 |
| On foot, GPS 3 s in every 10 s | 6 walks, seen | `low_power` | 2.2 / 4.6 / 22 | 2.4 / 5.6 / 22 |
| Car, GPS on | 22 segments, seen | `car_gps` | 1.1 / 1.5 / 6.0 | 1.1 / 1.4 / 6.1 |
| Car, GPS on | 42 segments, former holdout | `car_gps` | 1.1 / 1.4 / 3.7 | 1.1 / 1.4 / 3.6 |
| Car, 30 s without GPS | 22 segments, seen | `car_gps` | 5.1 / 17 / 401 | 29 / 124 / 401 |
| Car, 30 s without GPS | 42 segments, former holdout | `car_gps` | 5.6 / 16 / 273 | 40 / 111 / 429 |
| Car, one fix every 10 s | 22 segments, seen | `car_gps` | 1.7 / 7.9 / 23 | 5.9 / 28 / 47 |
| Car, one fix every 10 s | 42 segments, former holdout | `car_gps` | 1.6 / 6.2 / 27 | 3.7 / 26 / 47 |
| Car, 30 s without GPS | 1 drive, seen | `car_gps_wheels` | 4.5 / 8.6 | 31 / 133 |

- **With steady GPS the IMU adds almost nothing to position.** GPS only does as well, and in about half the recordings slightly better. The IMU
  pays off in gaps, with sparse fixes, at high rate, and for orientation.
- **What it cannot do.** The worst car gaps are cars that had not moved before GPS was lost: with no heading, the track cannot follow them. On foot,
  heading stays unknown without a compass.
- **How sure it says it is**, as root mean square of both: on foot 1.9 m stated, 2.8 m real (too sure); car 2.9 m stated, 1.2 m real; car in a 30 s gap 41 m stated, 9.6 m real (too cautious).
- **Which data was seen.** Development recordings helped shape the tracker. The 42 one-minute segments originally held out for 0.5.0 now serve as regression data. They come from 13 drives by one driver in the same vehicle. The learned model trained on two walks and used a third for tuning.
- **What it is compared with.** Walks: a separate foot-mounted system. Cars: the data set's own position, which used the same GPS, so it is not survey truth.

Orientation on 39 BROAD trials against optical cameras. Entries are medians of per-trial P50 errors in degrees after removing a constant heading offset. The six-axis row covers all 39 trials. The online nine-axis row covers 28 trials after calibration. For comparisons at matching instants, see the [tracker review](#tracker-review).

The book and library use different startup and compass checks. On BROAD trial 31 with a stationary magnet, fixed-calibration heading RMSE was 2.36° versus 1.58° in the book. This was the only one of 44 comparable heading and tilt errors more than 30% above the book value.

| Setup | Heading, calm | Tilt, calm | Heading, disturbed | Tilt, disturbed |
|---|---:|---:|---:|---:|
| `orientation_9axis` | 1.6 | 1.5 | 3.4 | 2.6 |
| `orientation_6axis` (heading drifts) | 1.1 | 1.6 | 2.2 | 2.1 |

Full results: [`examples/results/benchmark-0.6.0.json`](examples/results/benchmark-0.6.0.json).

## Source preview after 0.6.0

**0.6.1.dev0** is in the repository. The examples here require that checkout. The PyPI instructions above install 0.6.0. See the [field review](FIELD-REVIEW.md) and [development benchmark](examples/results/benchmark.json).

```bash
# From book/code in the current source checkout
python -m pip install -e .
nvmt check car_gps_wheels --gps fixes.csv --imu imu.csv --wheel wheel.csv
```

- `nvmt.check` and `nvmt check` now check GPS-only, wheel, steering and raw range files. They share parsing and clock corrections with replay. Loose fusion checks receipt deadlines for GPS, wheel, compass and pressure. Position-only mode checks GPS, wheel and steering. These checks do not predict filter rejection or startup decisions. A near-vertical vehicle forward axis deserves a mounting check. Limited turns can leave the steering unit unresolved.
- `track.pass_sensors` lists direct inputs by pass. Both smoothers and the raw satellite filter now split IMU steps at the actual correction times. The unsmoothed raw filter still reports at IMU sample times. Loose smoothing uses IMU and accepted GPS fixes. Other inputs can change fix acceptance. A position reset now stops smoothing. Split the recording there or disable smoothing. `track.tracker` holds the forward state.
- With `record=True`, `tracker.health()["gps_counts"]` separates offered, applied, rejected and pending fixes. `session_record()` summarizes final decisions. It does not export the raw event log.
- For offline tight fusion, inspect `track.tight_diagnostics` for time to first fix, tilt lookahead, heading at initialization and epoch counts. Five usable IDs and solvable geometry are needed to start. Motion is optional for position. A course-based heading requires a platform that uses course and horizontal speed above both its configured minimum and three times the solved speed uncertainty. The filter sorts observations by time and satellite ID after keeping the first valid duplicate. By default each epoch uses the same prior state for all satellite gates. Use `tuning={"sequential": True}` for one satellite at a time. The optional Doppler lever-rate calculation selects sequential updates with relinearization and requires Doppler and an unsmoothed run. Startup uses the first gyro sample at or after the fix to account for antenna rotation. An ambiguous course leaves heading unknown. The diagnostics count offered and accepted codes after startup. Epochs below four accepted codes include timestamps with no usable rows but exclude times absent from the input. Filtering supplies no per-row heading standard deviation. Tight smoothing uses valid observations without the forward outlier gate.

Review `longest_run_below_four_accepted` even when observations arrive continuously. On one phone the filter accepted fewer than four codes for 28 consecutive epochs. A drift adjustment helped that phone and hurt every other trace in the [clock study](FIELD-REVIEW.md#why-the-worst-phone-lost-support).

On the quadrotor log, removing pressure reduced horizontal P90 disagreement in the first gap from 19.28 m to 5.60 m but increased it in the second. Check pressure timing and exposure. Compare `start_heading="unknown"` when heading is uncertain. The [flight study](FIELD-REVIEW.md#what-changed-on-the-quadrotor) uses withheld GPS as a proxy.

## What changed in 0.6.0

- **Tight fusion.** Use integer satellite IDs and measurement times. Tight fusion rejects nonzero `gps.delay_s` and explicit `output_hz`. It reports at IMU times or, with smoothing, satellite epochs.
- **Session reports.** Set `imu.rate_hz` to the expected sample rate. The session compares the delivered rate with that nominal rate. A deliberate rate change can look like missing samples. Magnetic checks are omitted when the field record is incomplete.

- **Clocks and controls.** The tracker accepts separate measurement and arrival clock mappings. It accounts for wheel lag before checking history, replays eligible bicycle controls and weights GPS course observations in measurement order. Rate limits for pressure and magnetic observations follow measurement time.
- **Walking.** Automatic handheld tracking separates travel direction from device heading. The default gap aid follows gyro turns and can recognize a stop after motion. Quiet motion at constant velocity can still look like rest.
- **Sensor fits.** Accelerometer recalibration starts from raw units. The calibration commands reject unusable readings. Tight fusion checks satellite row shapes and invalid duplicates.
- **Optional uncertainty calibration.** Fit on independent position references for the same setup, with at least three contributing recordings each for fresh GPS and outages. Supply one North/East pair in metres per output timestamp, relative to that track’s origin. Validate on other runs before use.

```python
# calibration_pairs contains (track, reference_ne_m) pairs from separate drives.
cal = nvmt.PositionCalibration.fit(calibration_pairs, max_age_s=30)
adjusted_std_m = cal.position_std_m(track)
```

The correction leaves vertical spread and the original track unchanged. It never shrinks horizontal uncertainty beyond the fitted gap length or with unknown heading. The marginal checks above do not guarantee joint containment.

## What changed in 0.5.0

You will notice these when you come from 0.4.1:

- **On foot the tracker now holds the speed in a GPS gap.** `stages.gap_aid` is `auto` by default: `hold_speed` for a person, nothing for a car. It was `none`.
  In 30 s gaps on the six walks the P90 went from 45 to 12 m. Those figures describe 0.5.0. In 0.6.0, `none` coasts straight with unknown heading.
- **A car is taken to go where it points.** The new platform setting `no_sideslip` is on for `car`. It finds how the sensor is mounted while you drive. In 30 s gaps the
  P90 went from 39 to 16 m on the held-out segments. In 8 of the 42 the rule itself made the gap worse, at most 38 m instead of 12. In a bend the track can move by several metres when it learns how far it went. Set it to false if the
  sensor is not fixed to the car, or the car slides.
- **It no longer guesses north.** Until a heading is known, the push of the IMU does not move the track. Before, a car that drove off without GPS was sent in a made-up
  direction, and results were better on roads that ran north.
- **`stages.start_heading`**: `auto` also learns heading from motion, but only when the push and the GPS speed clearly line up. `compass` and `unknown` no longer use motion at all.
- **The stated error is larger with GPS on.** GPS errors last, so fixes that agree no longer count as fresh proof each time. The platform setting `slow_gps_s` (60 s) says how
  long they last; 0 counts every fix as fresh proof, as before. If you have a limit on `position_std_m`, check it again.
- **Default GPS accuracy in the car setups is 2.1 m per axis**, was 5. It is used only for fixes that report none. It comes from the
  [u-blox NEO-M8 data sheet](https://content.u-blox.com/sites/default/files/NEO-M8-FW3_DataSheet_UBX-15031086.pdf): 2.5 m CEP. Between tall buildings set 7 or more.
- **Not better everywhere.** With 3 m of noise added to GPS the held-out segments got about 2 % worse. With one fix every 5 s the middle drive is the same.
- **The published numbers are scored anew.** GPS only used to be drawn with straight lines to the next fix, so it knew the future. Numbers from 0.4.1 and 0.5.0 in this section
  come from one scoring, for both versions.

## Options by chapter

Each row is a choice the book compares. Set it in the setup file, or list them with `nvmt options --chapter 4`.

| Ch. | Setting | Choices (default first) | What the book found | Status |
|---|---|---|---|---|
| 1 | `calibrate accel --fit` | full, six_position | Six faces give offset and scale in closed form; misalignment needs more poses and the fit. | tested in simulation |
| 1 | `calibrate mag --fit` | sphere, ellipsoid | Soft iron stays fixed, so one careful ellipsoid fit is enough; it needs all directions. | tested on real data |
| 2 | `stages.gyro_bias` | still, none | A stand-still of a second or more pins the offset far better than the datasheet does. | tested on real data |
| 2 | `stages.mag_calibration` | fixed, online | The running fit reaches the batch answer once the device was turned enough; starting the gate earlier locks in a wrong offset. | tested on real data |
| 2 | `stages.mag_gate` | true, false | A passing magnet is not an offset. Gate it, or it poisons the calibration and the heading. | tested on real data |
| 3 | `stages.conditioning.spikes` | none, hampel, median | Right for taps, but it flagged many good gyro samples for no consistent benefit. On two real walks it hardly changed the track, so nvmt leaves it off. | tested on real data |
| 3 | `stages.conditioning.vibration` | none, notch, lms, spectral | Look at the spectrum first. A notch is enough for a steady line and costs delay near it; spectral subtraction is the fragile one. The line itself was only tested simulated. | tested in simulation |
| 3 | `stages.conditioning.clipping` | false, true | Always detect; rebuild only a short, smooth gap. A long one is lost for good. | tested in simulation |
| 4 | `stages.attitude` | madgwick, mahony, mekf, vqf | VQF was best by far: 1.1 deg mean RMSE undisturbed against 3.1 (Madgwick), 3.6 (Kalman) and 20.2 (Mahony). It is an extra package, so the default is the best of the book's own. | tested on real data |
| 4 | `mag` | absent, present | Without a compass tilt is just as good, but heading drifts without limit: 6.5 deg a minute for Madgwick, 31 for the Kalman filter. | tested on real data |
| 4 | `stages.attitude_gate` | none, or a number | A number such as 0.1: ignore gravity while the push differs from 1 g by more than that share. None: never ignore it, as in the book's benchmark. | tested on real data |
| 4 | `stages.attitude_start` | sensors, flat | Starting from the sensors is right at once; starting flat takes the filter many seconds. | tested on real data |
| 5 | `stages.satellites.mask` | true, false | Leave out satellites low in the sky or weak. The checks only matter for `add_satellites`. | tested in simulation |
| 5 | `stages.satellites.weights` | true, false | Trust high and strong satellites more. The checks only matter for `add_satellites`. | tested in simulation |
| 5 | `stages.satellites.raim` | true, false | Find and drop a range that disagrees; needs five in view, six to drop one. The checks only matter for `add_satellites`. | tested in simulation |
| 5 | `stages.satellites.robust` | true, false | Limit the pull of any one range. The checks only matter for `add_satellites`. | tested in simulation |
| 5 | `stages.satellites.hdop_gate` | true, false | Refuse a fix with poor geometry. The checks only matter for `add_satellites`. | tested in simulation |
| 6 | `stages.fusion` | loose, tight, position_only | Loose is the working default with a few metres of median error. Chapter 10 studies partial satellite coverage. The source preview also replays restricted GPS L1 phone data. | tested on real data |
| 6 | `tuning.gate_chi2` | 100.0, or a number | How surprising a fix must be to be refused; null never refuses. A tight gate on an over-confident filter starved it of the fixes that would have saved it. | tested on real data |
| 6 | `tuning.recover_after` | 5, or a number | Refused fixes in a row that agree with each other before the track moves to them. Not in the book's tracker: added here because of the failure above. | tested on real data |
| 6 | `baro` | absent, present | Steadier height, no horizontal gain, and no absolute height of its own. There is no height truth in the real recording, only in simulation. | tested in simulation |
| 6 | `tuning.zero_velocity` | none, true, false | Hold the speed at zero while lying still. Not in the book's tracker; on for a person only. | tested on real data |
| 7 | `stages.motion_model` | cv, stationary, ca, singer, ct, bicycle, imm | For `fusion: position_only`. Fed the same state the models land within 5 cm of each other on foot. Start with constant velocity; the bank beat the worst single model, not the best. | tested on real data |
| 7 | `wheel` | absent, present | Almost nothing at 5 s without GPS, nearly a factor of three at 30 s. | tested on real data |
| 7 | `steering` | absent, present | Fit the steering ratio where the car really turns; over a straight road it comes out about twice too large. | tested on real data |
| 8 | `stages.gap_aid` | auto, none, hold_speed, learned | Holding the speed had the lower median over the outages tried; the network is ahead at best in the tail, and only for the one way of walking it was trained on. In a car holding the speed is much worse than no aid (22 drives, 30 s gaps, median P90 73 m against 17), so auto uses none there: the rule that a car does not move sideways (platform no_sideslip) carries the gap. Add wheel speed if you have it. | tested on real data |
| 9 | `stages.forecast` | auto, hold, cv, ca, singer, ct, learned | On foot constant velocity had the lowest median from 1 s on (0.33 m at 1 s, 1.70 m at 5 s; the network 0.44 and 2.88). In the car Singer led (0.11 and 3.17 m). | tested on real data |
| 10 | `stages.smoother` | none, fixed_lag, batch | It looks ahead, so it is never the live answer. It can pay in GPS gaps: over six 20 s gaps on two real walks the middle P90 fell from 13 to 7 m, but one gap got worse. With steady GPS it changes nothing. Slow: a minute for a few minutes of walking. | file use only |
| 11 | `stages.late_data` | rewind, ignore_delay, drop | Rewind replays eligible readings within the history window. Treating a late fix as new shifts the track by speed times delay. | tested on real data |
| 11 | `tuning.history_s` | 3.0, or a number | Seconds a measurement may be late. Size it from the oldest data you want to use; memory and work grow with it. | tested on real data |
| 12 | `stages.start_heading` | auto, compass, motion, unknown | Gravity cannot show heading and waiting does not help. Use a compass you trust, or speed, or say it is unknown. | tested on real data |
| 12 | `start` | absent, present | A prior is a position WITH its honest error, gated like any other. One that is usually right and sometimes wrong can be worse than none. | tested on real data |
| 13 | `record` | false, true | Numbers about quality that need no truth and hold no position. `nvmt.compare_sessions` tells whether two groups of sessions differ; below 30 sessions it says nothing. | tested on real data |

`nvmt options` also lists the book's methods that are **not** offered here, with the reason.

## Reference

<details>
<summary><b>Status</b>: what the tracker is doing</summary>

| Status | Meaning |
|---|---|
| `waiting_imu` | No IMU sample yet. |
| `aligning` | Finding which way is down, 1 s lying still, 3 s at most if it moves. |
| `waiting_gps` | Attitude is known; the track starts with the first usable fix. |
| `tracking` | A fix was accepted in the last 3 s (tuning.coast_after_s). |
| `coasting` | No accepted fix lately: the track goes on with the IMU and its error grows. |
| `orienting` | This setup has no GPS: roll, pitch and heading only. |
| `imu_lost` | The IMU has been silent for 2 s while other sensors go on. The answer is as old as the last IMU sample. Check the sensor or its driver. |
| `smoothed` | Only in the result of a smoother: the row also used later data. |

</details>

<details>
<summary><b>Return values</b> of add_imu, add_gps and the others</summary>

| Returned | Meaning |
|---|---|
| `used` | Taken. A GPS fix can still be refused as an outlier: see gps_outlier_refused. |
| `queued` | Kept until the IMU reaches its time, or until the track starts. |
| `thinned` | Not needed: the compass is used once a second, the barometer five times. |
| `waiting_for_gps` | Compass or barometer before the first fix: not used yet, nothing is wrong. |
| `waiting_for_imu` | Compass before the attitude is known: not used yet, nothing is wrong. |
| `duplicate` | Motion windows only; a reading given twice returns the flag, such as gps_duplicate. |
| `too_old` | Measured longer ago than tuning.history_s. |
| `before_start` | Measured before the track began. Normal for the first seconds. |

</details>

<details>
<summary><b>Flags</b>: what it noticed in your data</summary>

| Flag | | Meaning |
|---|---|---|
| `imu_silent` | problem | Other sensors go on, the IMU does not. |
| `imu_gap` | problem | A hole in the IMU data; the stated error was widened. |
| `restarted_after_imu_gap` | problem | The hole was longer than tuning.max_gap_s: started again. |
| `imu_invalid_sample` | problem | Not three numbers each, or not a time. Skipped. |
| `imu_repeated_time` | note | Same time as the sample before. Skipped. |
| `imu_clipped` | note | A reading at the limit of the sensor's range; trusted less. |
| `aligned_while_moving` | note | It never lay still at the start, so tilt and gyro offset begin less certain. |
| `heading_unknown` | note | Heading error above 45 deg, or nothing but motion has shown it. Add a compass; normal for a hand-held device without one. |
| `heading_taken_from_course` | info | First heading taken from the direction of travel. |
| `heading_taken_from_motion` | info | First heading taken from how the push the IMU felt and the change of the GPS velocity line up. Only when they clearly do. |
| `rolling_refused` | note | The car seemed to move sideways or out of its floor far beyond what tyres and springs allow, so "it goes where it points" was not used. Skidding, or the IMU was moved. |
| `imu_time_jump` | problem | More than an hour ahead of the stream: a broken or foreign clock (milliseconds? 1970 against start-up?). Not used. If the next one agrees with it, it is believed. |
| `gps_time_jump` | problem | More than an hour ahead of the stream: a broken or foreign clock (milliseconds? 1970 against start-up?). Not used. If the next one agrees with it, it is believed. |
| `mag_time_jump` | problem | More than an hour ahead of the stream: a broken or foreign clock (milliseconds? 1970 against start-up?). Not used. |
| `baro_time_jump` | problem | More than an hour ahead of the stream: a broken or foreign clock (milliseconds? 1970 against start-up?). Not used. |
| `wheel_time_jump` | problem | More than an hour ahead of the stream: a broken or foreign clock (milliseconds? 1970 against start-up?). Not used. |
| `steering_time_jump` | problem | More than an hour ahead of the stream: a broken or foreign clock (milliseconds? 1970 against start-up?). Not used. |
| `mag_duplicate` | note | A reading with this time was given before. |
| `baro_duplicate` | note | A reading with this time was given before. |
| `wheel_duplicate` | note | A reading with this time was given before. |
| `steering_duplicate` | note | A reading with this time was given before. |
| `gps_invalid` | problem | No usable time, latitude or longitude. |
| `gps_not_on_earth` | problem | Latitude beyond 90 or longitude beyond 360: swapped, or not degrees. |
| `gps_poor_accuracy` | note | The fix says it is worse than gps.max_horizontal_accuracy_m. |
| `gps_no_altitude` | note | The fix has no height; height is unknown. |
| `gps_speed_without_course` | note | Speed without a direction cannot be used. |
| `gps_velocity_invalid` | note | Velocity is not three numbers; position was used. |
| `gps_outlier_refused` | note | The fix contradicts the track far beyond both errors. |
| `position_reset_to_gps` | problem | Refused fixes agreed with each other, so the track moved to them. There is a jump. |
| `gps_duplicate` | note | A fix with this time was there already. |
| `gps_too_old` | note | Came later than tuning.history_s allows. |
| `gps_before_start` | info | Measured before the track began. Normal in the first seconds. |
| `gps_ahead_of_imu` | problem | More than 10 s newer than the IMU: are both on one clock? |
| `gps_late_dropped` | note | Late, and late_data is drop. |
| `queue_full` | problem | Thousands of readings wait for the IMU; the oldest were let go. |
| `started_from_given_position` | info | Started from `start`, not yet confirmed by GPS. |
| `satellites_no_fix` | note | Too few or too poor satellites for a fix. |
| `satellite_left_out` | info | One satellite disagreed and was dropped. |
| `mag_invalid` | problem | Not three numbers, or a zero field. |
| `mag_disturbed` | note | Size or dip of the field is not the Earth's: metal or a magnet nearby. |
| `mag_not_calibrated_yet` | info | Online calibration has not settled. Turn the device about. |
| `mag_outlier_refused` | note | The compass contradicts a heading that is known better. |
| `mag_waits_for_heading` | info | start_heading does not let the compass set the first heading. |
| `mag_late_dropped` | note | Late, and late_data is drop. |
| `mag_too_old` | note | More than 0.2 s late; the attitude is not rewound without GPS. |
| `compass_model_uses_todays_date` | info | Your times do not count from 1970, so the Earth field is looked up for today. |
| `baro_invalid` | problem | Not a number. |
| `baro_out_of_range` | problem | Not an air pressure between 300 and 1100 hPa: check baro.unit. |
| `baro_outlier_refused` | note | A pressure jump the track does not show. |
| `baro_reset` | note | Ten refusals in a row: the pressure zero was set again. |
| `baro_late_dropped` | note | Late, and late_data is drop. |
| `wheel_invalid` | problem | Not a number. |
| `wheel_no_data` | note | No wheel speed for this second. |
| `wheel_late_dropped` | note | Late, and late_data is drop. |
| `wheel_too_old` | note | Wheel measurement precedes the retained history after lag correction. |
| `steering_too_old` | note | Steering measurement precedes the retained history. |
| `steering_late_dropped` | note | Late, and late_data is drop. |
| `steering_invalid` | problem | Not a number. |
| `window_overlap` | note | Two motion windows met; the later one was skipped. |
| `window_dropped` | note | A motion window was cut short by a jump. |
| `window_refused` | note | Wheel speed or gap aid contradicts the track. |
| `learned_needs_25_hz` | note | The learned model needs 25 IMU samples a second. |
| `stillness_contradicts_track` | note | The IMU looks still while the track moves; not used. |

</details>

<details>
<summary><b>CSV files</b>: columns and units</summary>

| File | Columns | Unit | Needed | Meaning |
|---|---|---|---|---|
| imu | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | time of measurement, mapped to the common clock |
| imu | `gx, gy, gz` or `gyro_x, gyro_y, gyro_z` or `wx, wy, wz` | imu.gyro_unit | yes | turn rate |
| imu | `ax, ay, az` or `accel_x, accel_y, accel_z` or `acc_x, acc_y, acc_z` | imu.accel_unit | yes | acceleration with gravity, about +1 g on the axis that points up |
| gps | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | time of measurement, mapped to the common clock |
| gps | `lat` or `latitude` or `lat_deg` | deg | yes | latitude |
| gps | `lon` or `lng` or `longitude` or `lon_deg` | deg | yes | longitude |
| gps | `alt` or `altitude` or `height` or `alt_m` | m | no | height |
| gps | `h_acc` or `hacc` or `horizontal_accuracy` or `horizontalaccuracy` | m | no | horizontal error along each axis, 1 sigma; if yours is a radius that holds 68 %, divide it by 1.5 |
| gps | `v_acc` or `vacc` or `vertical_accuracy` or `verticalaccuracy` | m | no | vertical error, 1 sigma |
| gps | `speed` or `speed_ms` | m/s | no | ground speed; negative: not known |
| gps | `course` or `bearing` or `heading_of_motion` | deg from North | no | direction of travel; negative: not known |
| gps | `speed_acc` or `sacc` or `speed_accuracy` or `speedaccuracy` | m/s | no | speed error, 1 sigma |
| gps | `vn, ve, vd` or `vel_n, vel_e, vel_d` | m/s | no | velocity North, East, Down; instead of speed and course |
| gps | `t_arrival` or `arrival` | s (or time_unit) | no | when the fix reached the device, if late |
| mag | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | time of measurement, mapped to the common clock |
| mag | `mx, my, mz` or `mag_x, mag_y, mag_z` or `x, y, z` | mag.unit | yes | magnetic field |
| mag | `t_arrival` or `arrival` | s (or time_unit) | no | when the sample reached the device, if late |
| baro | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | time of measurement, mapped to the common clock |
| baro | `pressure` or `pressure_hpa` or `pressure_pa` or `baro` or `height_m` or `value` | baro.unit | yes | pressure, or height |
| baro | `t_arrival` or `arrival` | s (or time_unit) | no | when the sample reached the device, if late |
| wheel | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | time of measurement, mapped to the common clock |
| wheel | `speed` or `wheel_speed` or `speed_ms` | wheel.unit | yes | speed of the vehicle |
| wheel | `t_arrival` or `arrival` | s (or time_unit) | no | when the sample reached the device, if late |
| steering | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | time of measurement, mapped to the common clock |
| steering | `angle` or `steering` or `steering_angle` or `steering_angle_deg` | steering.unit | yes | steering wheel angle |
| steering | `t_arrival` or `arrival` | s (or time_unit) | no | when the sample reached the device, if late |
| sat | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | time of measurement, mapped to the common clock |
| sat | `sat` or `satellite` or `prn` or `svid` | number | yes | satellite number |
| sat | `sat_x, sat_y, sat_z` | m, Earth-fixed | yes | satellite position when the signal left |
| sat | `sat_vx, sat_vy, sat_vz` | m/s, Earth-fixed | yes | satellite velocity |
| sat | `pseudorange` or `pseudorange_m` | m | yes | range, corrected for satellite clock and atmosphere |
| sat | `range_rate` or `range_rate_ms` | m/s | yes | range rate |
| sat | `pr_std` or `pseudorange_std` | m | no | range error, 1 sigma |
| sat | `rr_std` or `range_rate_std` | m/s | no | range rate error, 1 sigma |

</details>

`nvmt platforms` shows every assumption made for a person, a car or your own platform, and how to change one.

## Limits

- On foot the stated position error is too small when the GPS itself is off for a long time, as near walls: 1.9 m stated, 2.8 m real with GPS on. Nothing in the fixes shows such an error. The platform setting `slow_gps_s` says how long a GPS error lasts.
- In a car the stated error is on the large side: 2.9 m stated, 1.2 m real with GPS on, 41 m stated, 9.6 m real in a 30 s gap. With GPS on that is the assumed 2.1 m per axis; if your receiver reports its accuracy, pass it on.
- Without GPS the track holds for seconds, not minutes. On foot the middle P90 is 8.0 m in 30 s gaps and 19 m in 60 s gaps. Wheel speed helped on the one drive with wheel data.
- A vehicle that has not moved before GPS is lost has no heading, so the track cannot follow it when it drives off. The stated error grows. Give `start:` a heading, or add a compass.
- The default walking setup does not infer device heading from motion. Use a compass or supply a heading. GPS can provide position, speed and course without device heading.
- `nvmt check` cannot see a mount turned about the vertical unless the vehicle changes speed and turns, and never on a hand-held device.
- The phone loader read four PedROAM Android exports using TotalAcceleration, Gyroscope, Location and Metadata. Check optional sensors and other formats separately.
- Vibration and clipping repairs have simulation evidence only. The source preview adds raw GPS replays and experimental robot, drone and boat logs. These platform logs lack independent position truth.
