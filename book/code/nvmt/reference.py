"""Tables a user needs while wiring things up: statuses, return values, flags, file formats and
the axis convention. `nvmt flags` and `nvmt formats` print them, and the docs are made from them.
`tests/test_nvmt_reference.py` checks that nothing the code can say is missing here."""
from __future__ import annotations

STATUS = {
    "waiting_imu": "No IMU sample yet.",
    "aligning": "Finding which way is down, 1 s lying still, 3 s at most if it moves.",
    "waiting_gps": "Attitude is known; the track starts with the first usable fix.",
    "tracking": "A fix was accepted in the last 3 s (tuning.coast_after_s).",
    "coasting": "No accepted fix lately: the track goes on with the IMU and its error grows.",
    "orienting": "This setup has no GPS: roll, pitch and heading only.",
    "imu_lost": "The IMU has been silent for 2 s while other sensors go on. The answer is as old as "
                "the last IMU sample. Check the sensor or its driver.",
    "smoothed": "Only in the result of a smoother: the row also used later data.",
}

RETURNS = {
    "used": "Taken. A GPS fix can still be refused as an outlier: see gps_outlier_refused.",
    "queued": "Kept until the IMU reaches its time, or until the track starts.",
    "thinned": "Not needed: the compass is used once a second, the barometer five times.",
    "waiting_for_gps": "Compass or barometer before the first fix: not used yet, nothing is wrong.",
    "waiting_for_imu": "Compass before the attitude is known: not used yet, nothing is wrong.",
    "duplicate": "Motion windows only; a reading given twice returns the flag, such as gps_duplicate.",
    "too_old": "Measured longer ago than tuning.history_s.",
    "before_start": "Measured before the track began. Normal for the first seconds.",
}

# flag: (how bad: info, note or problem; what it means)
FLAGS = {
    "imu_silent": ("problem", "Other sensors go on, the IMU does not."),
    "imu_gap": ("problem", "A hole in the IMU data; the stated error was widened."),
    "restarted_after_imu_gap": ("problem", "The hole was longer than tuning.max_gap_s: started again."),
    "imu_invalid_sample": ("problem", "Not three numbers each, or not a time. Skipped."),
    "imu_repeated_time": ("note", "Same time as the sample before. Skipped."),
    "imu_clipped": ("note", "A reading at the limit of the sensor's range; trusted less."),
    "aligned_while_moving": ("note", "It never lay still at the start, so tilt and gyro offset begin "
                                     "less certain."),
    "heading_unknown": ("note", "Heading error above 45 deg, or nothing but motion has shown it. Add a "
                                "compass; normal for a hand-held device without one."),
    "heading_taken_from_course": ("info", "First heading taken from the direction of travel."),
    "heading_taken_from_motion": ("info", "First heading taken from how the push the IMU felt and the change of "
                                  "the GPS velocity line up. Only when they clearly do."),
    "rolling_refused": ("note", "The car seemed to move sideways or out of its floor far beyond what tyres and "
                        "springs allow, so \"it goes where it points\" was not used. Skidding, or the IMU was moved."),
    **{f"{k}_time_jump": ("problem", "More than an hour ahead of the stream: a broken or foreign clock "
                                    "(milliseconds? 1970 against start-up?). Not used"
                          + (". If the next one agrees with it, it is believed." if k in ("imu", "gps") else "."))
       for k in ("imu", "gps", "mag", "baro", "wheel", "steering")},
    **{f"{k}_duplicate": ("note", "A reading with this time was given before.")
       for k in ("mag", "baro", "wheel", "steering")},
    "gps_invalid": ("problem", "No usable time, latitude or longitude."),
    "gps_not_on_earth": ("problem", "Latitude beyond 90 or longitude beyond 360: swapped, or not degrees."),
    "gps_poor_accuracy": ("note", "The fix says it is worse than gps.max_horizontal_accuracy_m."),
    "gps_no_altitude": ("note", "The fix has no height; height is unknown."),
    "gps_speed_without_course": ("note", "Speed without a direction cannot be used."),
    "gps_velocity_invalid": ("note", "Velocity is not three numbers; position was used."),
    "gps_outlier_refused": ("note", "The fix contradicts the track far beyond both errors."),
    "position_reset_to_gps": ("problem", "Refused fixes agreed with each other, so the track moved to "
                                         "them. There is a jump."),
    "gps_duplicate": ("note", "A fix with this time was there already."),
    "gps_too_old": ("note", "Came later than tuning.history_s allows."),
    "gps_before_start": ("info", "Measured before the track began. Normal in the first seconds."),
    "gps_ahead_of_imu": ("problem", "More than 10 s newer than the IMU: are both on one clock?"),
    "gps_late_dropped": ("note", "Late, and late_data is drop."),
    "queue_full": ("problem", "Thousands of readings wait for the IMU; the oldest were let go."),
    "started_from_given_position": ("info", "Started from `start`, not yet confirmed by GPS."),
    "satellites_no_fix": ("note", "Too few or too poor satellites for a fix."),
    "satellite_left_out": ("info", "One satellite disagreed and was dropped."),
    "mag_invalid": ("problem", "Not three numbers, or a zero field."),
    "mag_disturbed": ("note", "Size or dip of the field is not the Earth's: metal or a magnet nearby."),
    "mag_not_calibrated_yet": ("info", "Online calibration has not settled. Turn the device about."),
    "mag_outlier_refused": ("note", "The compass contradicts a heading that is known better."),
    "mag_waits_for_heading": ("info", "start_heading does not let the compass set the first heading."),
    "mag_late_dropped": ("note", "Late, and late_data is drop."),
    "mag_too_old": ("note", "More than 0.2 s late; the attitude is not rewound without GPS."),
    "compass_model_uses_todays_date": ("info", "Your times do not count from 1970, so the Earth field is "
                                               "looked up for today."),
    "baro_invalid": ("problem", "Not a number."),
    "baro_out_of_range": ("problem", "Not an air pressure between 300 and 1100 hPa: check baro.unit."),
    "baro_outlier_refused": ("note", "A pressure jump the track does not show."),
    "baro_reset": ("note", "Ten refusals in a row: the pressure zero was set again."),
    "baro_late_dropped": ("note", "Late, and late_data is drop."),
    "wheel_invalid": ("problem", "Not a number."),
    "wheel_no_data": ("note", "No wheel speed for this second."),
    "wheel_late_dropped": ("note", "Late, and late_data is drop."),
    "wheel_too_old": ("note", "Wheel measurement precedes the retained history after lag correction."),
    "steering_too_old": ("note", "Steering measurement precedes the retained history."),
    "steering_late_dropped": ("note", "Late, and late_data is drop."),
    "steering_invalid": ("problem", "Not a number."),
    "window_overlap": ("note", "Two motion windows met; the later one was skipped."),
    "window_dropped": ("note", "A motion window was cut short by a jump."),
    "window_refused": ("note", "Wheel speed or gap aid contradicts the track."),
    "learned_needs_25_hz": ("note", "The learned model needs 25 IMU samples a second."),
    "stillness_contradicts_track": ("note", "The IMU looks still while the track moves; not used."),
}
COUNTERS = {
    "sat_invalid": "Satellite rows left out: not numbers (fusion tight).",
    "sat_duplicate": "Satellite rows left out: the same satellite at the same instant (fusion tight).",                       # in `flag_counts` only: they say how often something helped
    "window_used": "Seconds carried by wheel speed or a gap aid.",
    "zero_velocity_used": "Times the speed was held at zero.",
    "rolling_used": "Times \"a car goes where it points\" corrected the track.",
    "spikes_cleaned": "Samples repaired by conditioning.",
    "gyro_bias_updated_at_rest": "Times the gyro offset was measured again at rest (no GPS).",
    "vibration_lms": "Samples cleaned by the LMS canceller.",
    "vibration_spectral": "Samples cleaned by spectral subtraction.",
}

AXES = """\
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
vehicle that speeds up, slows down and turns."""

# file: (column key, unit, needed?, meaning); accepted names come from nvmt.files.ALIASES
_T = ("time", "s (or time_unit)", True, "time of measurement, mapped to the common clock")
_ARRIVAL = ("arrival", "s (or time_unit)", False, "when the sample reached the device, if late")
FORMATS = {
    "imu": [_T, ("gyro", "imu.gyro_unit", True, "turn rate"),
            ("accel", "imu.accel_unit", True, "acceleration with gravity, about +1 g on the axis that "
                                              "points up")],
    "gps": [_T, ("lat", "deg", True, "latitude"), ("lon", "deg", True, "longitude"),
            ("alt", "m", False, "height"),
            ("h_acc", "m", False, "horizontal error along each axis, 1 sigma; if yours is a radius that "
                                  "holds 68 %, divide it by 1.5"),
            ("v_acc", "m", False, "vertical error, 1 sigma"),
            ("speed", "m/s", False, "ground speed; negative: not known"),
            ("course", "deg from North", False, "direction of travel; negative: not known"),
            ("speed_acc", "m/s", False, "speed error, 1 sigma"),
            ("vel_ned", "m/s", False, "velocity North, East, Down; instead of speed and course"),
            ("arrival", "s (or time_unit)", False, "when the fix reached the device, if late")],
    "mag": [_T, ("xyz", "mag.unit", True, "magnetic field"), _ARRIVAL],
    "baro": [_T, ("value", "baro.unit", True, "pressure, or height"), _ARRIVAL],
    "wheel": [_T, ("wheel", "wheel.unit", True, "speed of the vehicle"), _ARRIVAL],
    "steering": [_T, ("angle", "steering.unit", True, "steering wheel angle"), _ARRIVAL],
    "sat": [_T, ("sat", "number", True, "satellite number"),
            ("sat_pos", "m, Earth-fixed", True, "satellite position when the signal left"),
            ("sat_vel", "m/s, Earth-fixed", True, "satellite velocity"),
            ("pseudorange", "m", True, "range, corrected for satellite clock and atmosphere"),
            ("range_rate", "m/s", True, "range rate"), ("pr_std", "m", False, "range error, 1 sigma"),
            ("rr_std", "m/s", False, "range rate error, 1 sigma")],
}

LIMITS = [                         # what a user must know before trusting the numbers
    "GPS errors last: near walls, or with the same satellites for minutes, fix after fix is off the same way. The "
    "stated position error allows for that (platform setting slow_gps_s), but it is only as honest as the accuracy "
    "of the fixes. On foot with GPS on it is still too small: 1.9 m stated, 2.8 m real. A receiver that reports no "
    "accuracy gets gps.position_std_m, in the car setups 2.1 m per axis from the u-blox M8 data sheet, measured under "
    "open sky. In a city that is far too sure: set it higher there.",
    "Without GPS the track holds for seconds, not minutes: on foot the middle P90 is 8 m in 30 s gaps and 19 m in "
    "60 s gaps. The stated error in a 30 s gap is usually too large, so too cautious: on foot 13.3 m stated, 5.2 m real; "
    "in a car 41 m stated, 9.6 m real, over 4 times. Wheel speed helped on the one drive with wheel data.",
    "Heading of the DEVICE is unknown (stated as 104 deg) until a compass, `start:` with heading_deg, or motion shows "
    "it. Until then the push the IMU feels does not move the track. Motion counts only when the data support it: a vehicle that goes "
    "where it points (platform course_heading), or a push that clearly lines up with the GPS velocity. The default walking setup does not "
    "infer device heading from motion. Use a compass or supply a heading. Position, speed and course do not need it while GPS is there.",
    "A car that stands still until GPS is lost and then drives off has no heading, so the track cannot follow it "
    "until GPS returns. These are the worst gaps measured: P90 up to 401 m. The stated error grows. Give "
    "`start:` a heading, or add a compass.",
    "`nvmt check` cannot see a mount turned about the vertical unless the vehicle changes speed and turns, "
    "and never on a hand-held device.",
]


def _names(key):
    from .files import ALIASES
    return " | ".join(o if isinstance(o, str) else ", ".join(o) for o in ALIASES[key])


def flags() -> str:
    """Statuses, return values and flags in plain words."""
    out = ["STATUS (state.status)"] + [f"  {k:<16}{v}" for k, v in STATUS.items()]
    out += ["", "RETURNED BY add_gps, add_mag, add_baro, add_wheel_speed (or the name of a flag)"]
    out += [f"  {k:<16}{v}" for k, v in RETURNS.items()]
    out += ["", "FLAGS (state.flags for 2 s, flag_counts for ever). problem: look at it; note: good to know; "
            "info: normal"]
    out += [f"  {k:<31}{lv:<9}{v}" for k, (lv, v) in FLAGS.items()]
    out += ["", "COUNTERS (flag_counts only)"] + [f"  {k:<31}{v}" for k, v in COUNTERS.items()]
    return "\n".join(out)


def formats() -> str:
    """The axis convention and the columns of every file."""
    out = [AXES, "", "FILES: CSV with a header row. Any order, capitals ignored.",
           "If supplied, arrival must be finite on every row. Set custom names in files.<sensor>.",
           "For different clocks, set clock and arrival_clock separately under files.<sensor>.",
           "Give sensor_s and reference_s as matching event times in seconds."]
    for kind, cols in FORMATS.items():
        out.append(f"\n{kind}")
        for key, unit, need, what in cols:
            out.append(f"  {'needed  ' if need else 'optional'}  {what} [{unit}]\n              {_names(key)}")
    return "\n".join(out)


def markdown() -> dict:
    """The same tables for the docs: {"status", "returns", "flags", "formats"} as Markdown."""
    two = lambda head, d: "\n".join([f"| {head} | Meaning |", "|---|---|"]                  # noqa: E731
                                    + [f"| `{k}` | {v} |" for k, v in d.items()])
    flag = ["| Flag | | Meaning |", "|---|---|---|"] + [f"| `{k}` | {a} | {b} |" for k, (a, b) in FLAGS.items()]
    form = ["| File | Columns | Unit | Needed | Meaning |", "|---|---|---|---|---|"]
    for kind, cols in FORMATS.items():
        for key, unit, need, what in cols:
            form.append(f"| {kind} | `{_names(key).replace(' | ', '` or `')}` | {unit} | "
                        f"{'yes' if need else 'no'} | {what} |")
    return {"status": two("Status", STATUS), "returns": two("Returned", RETURNS), "flags": "\n".join(flag),
            "formats": "\n".join(form)}
