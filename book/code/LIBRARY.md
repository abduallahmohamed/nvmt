# The nvmt library

Track a device from its sensors: IMU, GPS, compass, barometer, wheel speed. You describe your sensors once, then feed it a recording or
a live stream. It is the tracker built in [The Field Guide to Non-Visual Motion Tracking](https://abduallahmohamed.com/nvmt/), and
the book's choices are its settings.

This is version 0.4.1, for learning and prototypes. Test it on your own device before you rely on it. It is not for flight control or safety.

[Install](#install) · [Ready setups](#ready-setups) · [Describe your sensors](#describe-your-sensors) · [Live use](#live-use) · [Different and changing rates](#different-and-changing-rates) · [How good is it?](#how-good-is-it) · [Options by chapter](#options-by-chapter) · [Reference](#reference) · [Limits](#limits)

## Install

```bash
pip install nvmt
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

| Setup | Sensors | For | Tested on |
|---|---|---|---|
| `car_gps_wheels` | imu, gps, wheel | As car_gps, with wheel speed to carry the track through GPS gaps. | 1 real one-minute drive with wheel speed (comma2k19): P90 in a 30 s GPS gap 9 m instead of 23 m. The speed scale and delay below were measured on that same car. |
| `car_gps` | imu, gps | A car with a fixed IMU and GPS, no link to the car itself. | 22 real one-minute drives (comma2k19, one car): P50 0.3 to 1.9 m against the data set's own fused position, which used the same GPS. In a 30 s GPS gap the P90 was 42 m in the middle drive and 778 m in the worst: use wheel speed. |
| `low_power` | imu, gps | A hand-held device that saves power. IMU rate changes, GPS on for a few seconds at a time. | 6 real walks (ULISS) thinned on purpose: IMU 25 Hz, GPS 3 s in every 10 s and 0.7 s late. Walking P50 1.5 to 11.4 m. Not tried on a device that really sleeps. |
| `orientation_6axis` | imu | Roll and pitch from the IMU alone, and how far it has turned since the start. | 14 real BROAD recordings against optical truth, 1 to 6 minutes long: tilt P50 1.4 deg, 2.0 in the disturbed ones. HEADING DRIFTS, without limit, and North is never known. |
| `orientation_9axis` | imu, mag | Roll, pitch and heading from IMU and compass. No GPS, no position. | 14 real BROAD recordings against optical truth, after the compass offset settled (44 to 78 s; in 1 of 14 it never did). Tilt P50 1.2 deg, 2.4 next to magnets; heading P50 1.6 and 3.0, after one constant difference is taken out. With a magnet 1 cm from the sensor heading was 16 deg off and did not say so. |
| `walk_gps_baro` | imu, gps, baro | As walk_gps, with a barometer to steady the height. | 1 real walk with a BMP280 (ULISS): horizontal error unchanged, height moves less from second to second. There is NO height truth in that recording; that the height gets better is shown in simulation only. |
| `walk_gps` | imu, gps | A person walking outdoors, device in the hand, IMU and GPS. | 6 real walks (ULISS, 2 people, one Xsens sensor): while walking P50 0.7 to 6.4 m against a foot-mounted reference. Not tried in a pocket, running, or with a phone's own sensors. |
| `boat_gps` | imu, gps | A small boat, IMU fixed to it, and GPS. It rolls, drifts sideways and never lies still. | simulation only, not tried on a real one |
| `drone_gps_baro` | imu, gps, baro | A small multicopter outdoors, IMU, GPS and barometer. Not for flight control. | simulation only, not tried on a real one |
| `robot_gps_wheels` | imu, gps, wheel | A small wheeled robot outdoors, IMU fixed to it, GPS and wheel speed. | simulation only, not tried on a real one |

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

## How good is it?

Horizontal error in metres. P50 is the middle error, P90 is the error it stays under 90% of the time. Lower is better.

| Recording | Setup | P50 | P90 | Compared with |
|---|---|---:|---:|---|
| 6 walks | `walk_gps` | 2.1 | 4.3 (worst 24) | foot-mounted system |
| 6 walks | GPS only, simple filter | 2.1 | 4.3 (worst 24) | foot-mounted system |
| 6 walks, thinned | `low_power` | 2.8 | 6.0 (worst 27) | foot-mounted system |
| 22 car drives, GPS on | `car_gps` | 1.2 | 1.5 (worst 5) | the dataset's own position |
| 22 car drives, GPS on | GPS only, simple filter | 1.2 | 1.5 (worst 5) | the dataset's own position |
| 22 car drives, 30 s without GPS | `car_gps` | 9.2 | 41.7 (worst 778) | the dataset's own position |
| 22 car drives, 30 s without GPS | GPS only, simple filter | 27.7 | 115.8 (worst 377) | the dataset's own position |
| 1 car drive, 30 s without GPS | `car_gps_wheels` | 4.7 | 8.8 (worst 9) | the dataset's own position |

Orientation, on 14 recordings of the BROAD dataset against optical cameras, in degrees. One constant heading difference is taken out:

| Setup | Heading, calm | Tilt, calm | Heading, near magnets | Tilt, near magnets |
|---|---:|---:|---:|---:|
| `orientation_9axis` | 1.6 | 1.3 | 3.0 | 2.4 |
| `orientation_6axis` (heading drifts) | 1.3 | 1.4 | 2.0 | 2.0 |

Three things to know about these numbers:

- **With steady GPS, the IMU adds almost no position accuracy.** A simple filter on GPS alone does as well. The IMU pays off in gaps, at high
  rate, and for orientation.
- **The car numbers are not against survey truth.** That dataset's own position used the same GPS. Wheel speed was available for one drive only.
- **Some faults were found on these same recordings and then fixed.** No setting was tuned to them here, but expect a little worse on your own data.

Full results: [`examples/results/benchmark.json`](examples/results/benchmark.json).

## Options by chapter

Each row is a choice the book compares. Set it in the setup file, or list them with `nvmt options --chapter 4`.

| Ch. | Setting | Choices (default first) | What the book found | Status |
|---|---|---|---|---|
| 1 | `calibrate accel --fit` | full, six_position | Six faces give offset and scale in closed form; misalignment needs more poses and the fit. | tested in simulation |
| 1 | `calibrate mag --fit` | sphere, ellipsoid | Soft iron stays fixed, so one careful ellipsoid fit is enough; it needs all directions. | tested on real data |
| 2 | `stages.gyro_bias` | still, none | A stand-still of a second or more pins the offset far better than the datasheet does. | tested on real data |
| 2 | `stages.mag_calibration` | fixed, online | The running fit reaches the batch answer once the device was turned enough; starting the gate earlier locks in a wrong offset. | tested on real data |
| 2 | `stages.mag_gate` | true, false | A passing magnet is not an offset. Gate it, or it poisons the calibration and the heading. | tested on real data |
| 3 | `stages.conditioning.spikes` | none, hampel, median | Right for taps, but it flagged many good gyro samples for no consistent benefit. On the real walks it made the track worse, so nvmt leaves it off. | tested on real data |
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
| 6 | `stages.fusion` | loose, tight, position_only | Loose is the working default with a few metres of median error. Tight still helps with one to three satellites in view (Chapter 10), shown in simulation only. | tested on real data |
| 6 | `tuning.gate_chi2` | 100.0, or a number | How surprising a fix must be to be refused; null never refuses. A tight gate on an over-confident filter starved it of the fixes that would have saved it. | tested on real data |
| 6 | `tuning.recover_after` | 5, or a number | Refused fixes in a row that agree with each other before the track moves to them. Not in the book's tracker: added here because of the failure above. | tested on real data |
| 6 | `baro` | absent, present | Steadier height, no horizontal gain, and no absolute height of its own. There is no height truth in the real recording, only in simulation. | tested in simulation |
| 6 | `tuning.zero_velocity` | none, true, false | Hold the speed at zero while lying still. Not in the book's tracker; on for a person only. | tested on real data |
| 7 | `stages.motion_model` | cv, stationary, ca, singer, ct, bicycle, imm | For `fusion: position_only`. Fed the same state the models land within 5 cm of each other on foot. Start with constant velocity; the bank beat the worst single model, not the best. | tested on real data |
| 7 | `wheel` | absent, present | Almost nothing at 5 s without GPS, nearly a factor of three at 30 s. | tested on real data |
| 7 | `steering` | absent, present | Fit the steering ratio where the car really turns; over a straight road it comes out about twice too large. | tested on real data |
| 8 | `stages.gap_aid` | none, hold_speed, learned | Holding the speed had the lower median over the outages tried; the network is ahead at best in the tail, and only for the one way of walking it was trained on. In a car holding the speed is worse than nothing (22 drives, 30 s gaps, median P90 about 72 m against 42): use wheel speed. | tested on real data |
| 9 | `stages.forecast` | auto, hold, cv, ca, singer, ct, learned | On foot constant velocity had the lowest median from 1 s on (0.33 m at 1 s, 1.70 m at 5 s; the network 0.44 and 2.88). In the car Singer led (0.11 and 3.17 m). | tested on real data |
| 10 | `stages.smoother` | none, fixed_lag, batch | It looks ahead, so it is never the live answer. It pays in GPS gaps: on two real walks the P90 in a 20 s gap fell from 41 and 24 m to 7 and 2. With steady GPS it changes nothing. Slow: a minute for a few minutes of walking. | file use only |
| 11 | `stages.late_data` | rewind, ignore_delay, drop | Rewinding ends exactly where on-time data would. Treating a late fix as new shifts the track by speed times delay. | tested on real data |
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
| imu | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | when it was measured, one clock for all files |
| imu | `gx, gy, gz` or `gyro_x, gyro_y, gyro_z` or `wx, wy, wz` | imu.gyro_unit | yes | turn rate |
| imu | `ax, ay, az` or `accel_x, accel_y, accel_z` or `acc_x, acc_y, acc_z` | imu.accel_unit | yes | acceleration with gravity, about +1 g on the axis that points up |
| gps | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | when it was measured, one clock for all files |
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
| mag | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | when it was measured, one clock for all files |
| mag | `mx, my, mz` or `mag_x, mag_y, mag_z` or `x, y, z` | mag.unit | yes | magnetic field |
| baro | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | when it was measured, one clock for all files |
| baro | `pressure` or `pressure_hpa` or `pressure_pa` or `baro` or `height_m` or `value` | baro.unit | yes | pressure, or height |
| wheel | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | when it was measured, one clock for all files |
| wheel | `speed` or `wheel_speed` or `speed_ms` | wheel.unit | yes | speed of the vehicle |
| steering | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | when it was measured, one clock for all files |
| steering | `angle` or `steering` or `steering_angle` or `steering_angle_deg` | steering.unit | yes | steering wheel angle |
| sat | `t` or `time` or `time_s` or `timestamp` or `t_s` or `seconds` | s (or time_unit) | yes | when it was measured, one clock for all files |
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

- The stated position error is too small when the GPS error wanders slowly (near walls, or with the same satellites for minutes). The filter takes each fix as a fresh reading. The book's Chapter 10 explains the cure, a separate state for that error, but has no code for it, so there is no setting.
- Without GPS the IMU alone carries the track for seconds, not minutes. On the real car drives the stated error then grew on the safe side. On foot it did not: with GPS in bursts or off, the real error was several times the stated one (examples/changing_rates.py). Wheel speed is the best cure for a vehicle (`wheel:`), also for a robot.
- Heading of the DEVICE needs a compass, `start:` with heading_deg, or a vehicle that goes where it points (platform course_heading). From motion alone it is a guess: on all six real walks the filter ended more than 90 deg apart when started from different guesses, each time sure to about 10 deg. So it is stated as unknown (104 deg). Position, speed and course do not suffer while GPS is there.
- A car that stands still when GPS stops and then drives off has no heading: the book's data holds one such drive and the track is useless until GPS returns. The stated error says so. Give `start:` a heading, or add a compass.
- `nvmt check` cannot see a mount turned about the vertical unless the vehicle changes speed and turns, and never on a hand-held device.
- **Not tried on real hardware:** the robot, drone and boat setups, raw satellite tracking, and the vibration and clipping repairs were tested in
  simulation only. The phone app loader (`nvmt phone`) has never been tried on a real export.
