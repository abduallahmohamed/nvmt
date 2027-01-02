"""What nvmt assumes about the thing that carries the sensors.

Every assumption is a named number here, shown by `nvmt platforms`, and can be changed one by
one: `platform: {base: car, top_speed_ms: 60}`. Nothing else in the package looks at the name
of the platform.
"""
from __future__ import annotations

from sim.tracker import COMMA_CAR_CFG, ULISS_REAL_CFG

from .errors import ConfigError

# setting: (what it changes, unit)
HELP = {
    "gyro_arw": "filter: gyro noise, floor under your datasheet (rad/s per sqrt(Hz))",
    "accel_vrw": "filter: accelerometer noise, floor under your datasheet (m/s^2 per sqrt(Hz))",
    "gyro_bias_rw": "filter: how fast the gyro offset wanders (rad/s^2 per sqrt(Hz))",
    "accel_bias_rw": "filter: how fast the accelerometer offset wanders (m/s^3 per sqrt(Hz))",
    "top_speed_ms": "speed assumed possible before the first fix (m/s)",
    "course_heading": "the Forward axis points where it travels, so the first moving fix gives "
                      "the heading, and wheel speed may be used (true or false)",
    "course_min_ms": "below this GPS speed nothing is concluded about the heading (m/s)",
    "course_std_deg": "allowance for a mount that is not straight, or for sideways drift (deg)",
    "travel_min_ms": "speed above which GPS gives the direction of travel to the motion aids "
                     "(m/s)",
    "vertical_std_ms": "how sure it is that the height does not change when a fix has only "
                       "speed and course (m/s)",
    "slope": "how steep the ground usually is, rise per metre of way, 1 sigma: added to the above",
    "slope_m": "a slope lasts about this far, so fixes closer together do not each confirm level ground (m)",
    "gap_rate_rads": "turning allowed for inside a hole in the IMU data (rad/s)",
    "gap_accel_ms2": "speed change allowed for inside such a hole, and between two refused "
                     "fixes that still agree (m/s^2)",
    "no_sideslip": "wheels: it does not move sideways or out of its floor, so its motion keeps the heading "
                   "right, also without GPS. How the sensor is mounted is found while driving (true or "
                   "false; not used beside wheel speed, which already says so)",
    "hold_in_gaps": "what stages.gap_aid auto means: keep the speed and turn with the gyro while GPS is "
                    "missing (true), or leave it to the IMU (false)",
    "slow_gps_s": "how long a GPS error lasts: it makes the stated position error honest and "
                  "hardly moves the track (centimetres, in a gap); 0 counts every fix as a fresh reading (s)",
    "zero_velocity": "hold the speed at zero while the IMU is really still (true or false)",
    "still_max_ms": "a GPS speed above this overrules 'it lies still' (m/s)",
    "forecast_model": "what `predict` uses when stages.forecast is auto",
    "forecast_q": "constant velocity model: how unsteady the speed is (m^2/s^3)",
    "jerk_q": "constant acceleration model: how unsteady the acceleration is (m^2/s^5)",
    "singer_accel_ms2": "Singer model: typical acceleration (m/s^2)",
    "singer_tau_s": "Singer model: how long an acceleration lasts (s)",
    "turn_accel_q": "turn model: how unsteady the speed is (m^2/s^3)",
    "turn_rate_q": "turn model: how unsteady the turn rate is (rad^2/s^3)",
}

NOT_ZERO = ("top_speed_ms", "course_std_deg", "vertical_std_ms", "singer_tau_s")       # used as divisors
_LOOK = ("gyro_arw", "accel_vrw", "gyro_bias_rw", "accel_bias_rw")
_PERSON = {k: ULISS_REAL_CFG[k] for k in _LOOK}        # fitted in the book on real walks
_CAR = {k: COMMA_CAR_CFG[k] for k in _LOOK}            # fitted in the book on real drives

# Motion models: tuned in the book's Chapter 9 on training records (09p_horizon, "bare").
# turn_rate_q: the book's fit on one walk (07_switching), used for both; on foot no value of
# it made the turn model useful. Checked by tests/test_nvmt_stages.py.
_WALK = dict(forecast_model="cv", forecast_q=0.09923944284579772, jerk_q=36.38727062994312,
             singer_accel_ms2=1.1238882932854657, singer_tau_s=0.5,
             turn_accel_q=0.09381362977187926, turn_rate_q=0.16085165476774546)
_DRIVE = dict(forecast_model="singer", forecast_q=1.0645171249068244, jerk_q=4.568082485593008,
              singer_accel_ms2=0.6242128321875025, singer_tau_s=5.0,
              turn_accel_q=1.9812778621667753, turn_rate_q=0.16085165476774546)
PLATFORMS = {
    "person": dict(_PERSON, **_WALK, top_speed_ms=2.0, course_heading=False, course_min_ms=0.5,
                   course_std_deg=20.0, travel_min_ms=0.5, vertical_std_ms=0.5, slope=0.0, slope_m=0.0,
                   gap_rate_rads=1.0, gap_accel_ms2=2.0, no_sideslip=False, hold_in_gaps=True,
                   slow_gps_s=60.0, zero_velocity=True, still_max_ms=0.7),
    "car": dict(_CAR, **_DRIVE, top_speed_ms=30.0, course_heading=True, course_min_ms=3.0,
                course_std_deg=20.0, travel_min_ms=5.0, vertical_std_ms=0.5,
                slope=0.03, slope_m=300.0,        # main roads: 6 % is the usual most, taken as 2 sigma
                gap_rate_rads=0.3, gap_accel_ms2=3.0, no_sideslip=True, hold_in_gaps=False,
                slow_gps_s=60.0, zero_velocity=False, still_max_ms=0.7),
    # assumes as little as possible: the looser of the two fitted noise sets, any direction,
    # any climb, no rest. It costs some accuracy against a platform that fits.
    "custom": dict({k: max(_PERSON[k], _CAR[k]) for k in _LOOK}, **{**_DRIVE, "forecast_model": "cv"}, top_speed_ms=30.0,
                   course_heading=False, course_min_ms=1.0, course_std_deg=20.0,
                   travel_min_ms=1.0, vertical_std_ms=1000.0, slope=0.0, slope_m=0.0, gap_rate_rads=2.0,
                   gap_accel_ms2=5.0, no_sideslip=False, hold_in_gaps=False, slow_gps_s=60.0, zero_velocity=False, still_max_ms=0.7),
}


def resolve(platform) -> tuple:
    """(name, settings) from a name, or from {"base": name, setting: value, ...}."""
    changes = {}
    name = platform
    if isinstance(platform, dict):
        changes = dict(platform)
        name = changes.pop("base", "custom")
    if not isinstance(name, str) or name not in PLATFORMS:
        raise ConfigError(f"platform={name!r}. Use one of: {', '.join(PLATFORMS)}, or "
                          "{base: one of them, setting: value}. `nvmt platforms` lists them.")
    out = dict(PLATFORMS[name])
    for k, v in changes.items():
        if k not in out:
            raise ConfigError(f"platform has no setting {k!r}. Known: {', '.join(out)}.")
        if k == "forecast_model":
            from .options import choice
            if v == "auto":
                raise ConfigError("platform.forecast_model must name a model, not auto.")
            out[k] = choice("forecast", v)
            continue
        if isinstance(out[k], bool) != isinstance(v, bool):
            raise ConfigError(f"platform.{k} must be {'true or false' if isinstance(out[k], bool) else 'a number'}.")
        if not isinstance(v, (bool, int, float)) or not 0 <= v < float("inf"):
            raise ConfigError(f"platform.{k} must be a number, zero or more, got {v!r}.")
        if k in NOT_ZERO and v == 0:
            raise ConfigError(f"platform.{k} must be above zero.")
        out[k] = v
    return (f"{name} (changed: {', '.join(changes)})" if changes else name), out


def table() -> str:
    """All settings of all platforms, side by side."""
    names = list(PLATFORMS)
    rows = [f"{'':<17}" + "".join(f"{n:>10}" for n in names) + "   what it changes"]
    for k, what in HELP.items():
        cell = [PLATFORMS[n][k] for n in names]
        rows.append(f"{k:<17}" + "".join(f"{format(v, '.3g') if isinstance(v, float) else str(v).lower():>10}"
                                         for v in cell) + f"   {what}")
    return "\n".join(rows)
