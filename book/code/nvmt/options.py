"""Every choice the book compares, in one table: what you may set, what the book found, which
code runs. `nvmt options` prints it, the config check reads it, and
`tests/test_nvmt_options.py` runs every value and checks the chapter and section titles.

You do not need any of this to track something. Pick a setup and go.

`setting` is the place in the YAML file. Status is one of
    REAL   tested on real recordings
    SIM    tested in simulation only
    FILE   works on whole recordings only, not live (the note says what it was tested on)"""
from __future__ import annotations

import difflib
from dataclasses import dataclass
from typing import Optional

from .errors import ConfigError

REAL, SIM, FILE = "tested on real data", "tested in simulation", "file use only"
CHAPTERS = {
    1: ("01-imu-eye-view", "Inside the IMU"),
    2: ("02-imu-mag-online-calibration", "Online Calibration"),
    3: ("04-signal-conditioning", "Conditioning the Signal"),
    4: ("03-attitude-filters", "Attitude Filters"),
    5: ("05-gnss", "GNSS: The Signal from Space"),
    6: ("06-outdoor-tracking", "Outdoor Tracking: Fusing IMU and GPS"),
    7: ("07-classical-motion-models", "Classical Motion Models"),
    8: ("08-learned-motion-models", "Learned Motion Models"),
    9: ("09-motion-prediction", "Motion Prediction"),
    10: ("09-gnss-imu-fusion", "Tightly-Coupled Fusion: One Filter, All the States"),
    11: ("10-multirate-delayed-fusion", "Multirate Fusion and Delayed Measurements"),
    12: ("10-cold-start-problem", "Cold Start: The Art of the First Estimate"),
    13: ("11-production-assessment", "Production Assessment: What the Field Tells You"),
}
ON_OFF = {True: "on", False: "off"}


@dataclass(frozen=True)
class Option:
    """One choice. `values` maps each allowed value to what it means; None means any number
    of the described kind. `name` is the last part of `setting`."""
    setting: str
    values: Optional[dict]
    default: object
    chapter: int
    section: str
    module: str
    found: str
    status: str

    @property
    def name(self) -> str:
        return self.setting.rsplit(".", 1)[-1]


@dataclass(frozen=True)
class Unavailable:
    """A method of the book that nvmt does not offer, and why."""
    what: str
    chapter: int
    section: str
    reason: str


OPTIONS = [
    # ---------------------------------------------------------------- 1, 2 calibration
    Option("calibrate accel --fit", {
        "full": "offset, scale and axis misalignment, least squares over all poses",
        "six_position": "offset and scale only, from the six faces"},
        "full", 1, "Manual Calibration: The Multi-Position Method", "01_accel_calibration.py",
        "Six faces give offset and scale in closed form; misalignment needs more poses and the fit.",
        SIM),
    Option("calibrate mag --fit", {
        "sphere": "offset only (hard iron)",
        "ellipsoid": "offset and a 3x3 correction (hard and soft iron)"},
        "sphere", 1, "Manual Calibration: The Sphere Fit", "sim.pipeline, 01_mag_calibration.py",
        "Soft iron stays fixed, so one careful ellipsoid fit is enough; it needs all directions.",
        REAL),
    Option("stages.gyro_bias", {
        "still": "the mean reading while the device lies still is the offset",
        "none": "start from zero and leave it to the filter"},
        "still", 2, "Gyroscope: Bias from a Stand-Still Moment", "sim.tracker bias state",
        "A stand-still of a second or more pins the offset far better than the datasheet does.",
        REAL),
    Option("stages.mag_calibration", {
        "fixed": "use mag.hard_iron as given",
        "online": "find the offset while running; nothing is used before it has settled"},
        "fixed", 2, "Online Calibration: Tracking the Hard-Iron Bias That Drifts",
        "02_mag_online_calibration.py",
        "The running fit reaches the batch answer once the device was turned enough; starting the "
        "gate earlier locks in a wrong offset.", REAL),
    Option("stages.mag_gate", {
        True: "leave out compass readings whose size or dip is wrong",
        False: "use every reading"},
        True, 2, "Calibratable Bias vs.\\ Transient Disturbance", "02_mag_online_calibration.py",
        "A passing magnet is not an offset. Gate it, or it poisons the calibration and the heading.",
        REAL),
    # ---------------------------------------------------------------- 3 conditioning
    Option("stages.conditioning.spikes", {
        "none": "leave them", "hampel": "replace only samples far from the local median",
        "median": "replace every sample by the median of three"},
        "none", 3, "Detecting and repairing impulses", "sim.conditioning.hampel, running_median",
        "Right for taps, but it flagged many good gyro samples for no consistent benefit. On two "
        "real walks it hardly changed the track, so nvmt leaves it off.", REAL),
    Option("stages.conditioning.vibration", {
        "none": "leave it", "notch": "remove one steady line at notch_hz",
        "lms": "follow a drifting line near notch_hz (whole recordings only)",
        "spectral": "subtract the spectrum of the first quiet_s seconds (whole recordings only)"},
        "none", 3, "Fixed and adaptive notches",
        "sim.conditioning.notch_filter, lms_canceler, spectral_subtraction",
        "Look at the spectrum first. A notch is enough for a steady line and costs delay near it; "
        "spectral subtraction is the fragile one. The line itself was only tested simulated.", SIM),
    Option("stages.conditioning.clipping", {
        False: "only flag samples at the range limit and trust them less",
        True: "also rebuild short clipped stretches"},
        False, 3, "Reconstruction and its limits", "sim.conditioning.detect_rail, reconstruct_gaps",
        "Always detect; rebuild only a short, smooth gap. A long one is lost for good.", SIM),
    # ---------------------------------------------------------------- 4 attitude
    Option("stages.attitude", {
        "madgwick": "gradient descent", "mahony": "complementary", "mekf": "error-state Kalman",
        "vqf": "VQF, needs `pip install \"nvmt[vqf]\"`"},
        "madgwick", 4, "Benchmarking on Real Data: A Method Bake-Off", "sim.attitude, vqf",
        "VQF was best by far: 1.1 deg mean RMSE undisturbed against 3.1 (Madgwick), 3.6 (Kalman) and "
        "20.2 (Mahony). It is an extra package, so the default is the best of the book's own.", REAL),
    Option("mag", {
        "absent": "6 axes: heading is the turn since the start, and drifts",
        "present": "9 axes: heading from North"},
        "absent", 4, "6DOF vs 9DOF: What the Magnetometer Buys and Costs", "sim.attitude",
        "Without a compass tilt is just as good, but heading drifts without limit: 6.5 deg a minute "
        "for Madgwick, 31 for the Kalman filter.", REAL),
    Option("stages.attitude_gate", None, None, 4,
        "Designing for Magnetic Disturbance Rejection", "sim.attitude acc_gate",
        "A number such as 0.1: ignore gravity while the push differs from 1 g by more than that "
        "share. None: never ignore it, as in the book's benchmark.", REAL),
    Option("stages.attitude_start", {
        "sensors": "level on gravity and turn to the first good compass reading",
        "flat": "assume level and North, and let the filter find out"},
        "sensors", 4, "Cold Start: Initializing the Filter", "sim.attitude",
        "Starting from the sensors is right at once; starting flat takes the filter many seconds.",
        REAL),
    # ---------------------------------------------------------------- 5 satellites
    *[Option(f"stages.satellites.{k}", ON_OFF, True, 5, "A ladder of defenses",
             "sim.gnss_conditioning", what + " The checks only matter for `add_satellites`.", SIM)
      for k, what in (
          ("mask", "Leave out satellites low in the sky or weak."),
          ("weights", "Trust high and strong satellites more."),
          ("raim", "Find and drop a range that disagrees; needs five in view, six to drop one."),
          ("robust", "Limit the pull of any one range."),
          ("hdop_gate", "Refuse a fix with poor geometry."))],
    # ---------------------------------------------------------------- 6 fusion
    Option("stages.fusion", {
        "loose": "IMU and ready GPS fixes, in one Kalman filter",
        "tight": "IMU and raw satellite ranges (whole recordings only)",
        "position_only": "fixes and a motion model, no IMU"},
        "loose", 6, "The Loosely-Coupled EKF", "sim.tracker, sim.tight, sim.imm",
        "Loose is the working default with a few metres of median error. Tight still helps with one "
        "to three satellites in view (Chapter 10), shown in simulation only.", REAL),
    Option("tuning.gate_chi2", None, 100.0, 6,
        "Trusting the Fix: Modeling Its Noise and Rejecting Outliers", "sim.tracker",
        "How surprising a fix must be to be refused; null never refuses. A tight gate on an "
        "over-confident filter starved it of the fixes that would have saved it.", REAL),
    Option("tuning.recover_after", None, 5, 6,
        "Trusting the Fix: Modeling Its Noise and Rejecting Outliers", "nvmt.engine",
        "Refused fixes in a row that agree with each other before the track moves to them. Not in "
        "the book's tracker: added here because of the failure above.", REAL),
    Option("baro", {"absent": "height from GPS alone", "present": "pressure steadies the height"},
        "absent", 6, "Barometric Height: A Second Aid for the Vertical Channel", "sim.baro",
        "Steadier height, no horizontal gain, and no absolute height of its own. There is no height "
        "truth in the real recording, only in simulation.", SIM),
    Option("tuning.zero_velocity", {None: "what the platform says", **ON_OFF}, None, 6,
        "What the Fix Can and Cannot See", "nvmt.engine",
        "Hold the speed at zero while lying still. Not in the book's tracker; on for a person only.",
        REAL),
    # ---------------------------------------------------------------- 7 motion models
    Option("stages.motion_model", {
        "stationary": "does not move", "cv": "constant velocity", "ca": "constant acceleration",
        "singer": "acceleration that fades", "ct": "coordinated turn",
        "bicycle": "car driven by wheel speed and steering angle",
        "imm": "a bank that switches between four of them"},
        "cv", 7, "What the Catalogue Actually Scores", "sim.motion, sim.imm",
        "For `fusion: position_only`. Fed the same state the models land within 5 cm of each other on "
        "foot. Start with constant velocity; the bank beat the worst single model, not the best.",
        REAL),
    Option("wheel", {"absent": "coast on the IMU", "present": "wheel speed carries the gaps"},
        "absent", 7, "The Road Vehicle: the Bus Already Knows", "prediction.increments",
        "Almost nothing at 5 s without GPS, nearly a factor of three at 30 s.", REAL),
    Option("steering", {"absent": "no steering angle", "present": "used by motion_model: bicycle"},
        "absent", 7, "Road Vehicles: the Kinematic Bicycle", "sim.motion.BicycleModel",
        "Fit the steering ratio where the car really turns; over a straight road it comes out about "
        "twice too large.", REAL),
    # ---------------------------------------------------------------- 8 gaps
    Option("stages.gap_aid", {
        "auto": "what the platform says: hold_speed on foot, none in a car or beside wheel speed",
        "none": "no motion aid, coast straight if heading is unknown", "hold_speed": "keep the last speed, turn with the gyro",
        "learned": "the book's network, hand-held walking only, needs PyTorch"},
        "auto", 8, "Case Study: Tracking Through a Satellite Dropout",
        "prediction.increments, sim.learned_motion",
        "Holding the speed had the lower median over the outages tried; the network is ahead at best "
        "in the tail, and only for the one way of walking it was trained on. In a car holding the speed is "
        "much worse than no aid (22 drives, 30 s gaps, median P90 73 m against 17), so auto uses none there: the "
        "rule that a car does not move sideways (platform no_sideslip) carries the gap. Add wheel speed if you have it.", REAL),
    # ---------------------------------------------------------------- 9 forecast
    Option("stages.forecast", {
        "auto": "what the platform says: cv on foot, singer in a car",
        "hold": "stay where you are (its stated error is only right at rest)", "cv": "constant velocity", "ca": "constant acceleration",
        "singer": "acceleration that fades", "ct": "coordinated turn",
        "learned": "the book's trained head, hand-held walking only, needs PyTorch"},
        "auto", 9, "The Families on This Book's Recordings", "prediction.core, prediction.head",
        "On foot constant velocity had the lowest median from 1 s on (0.33 m at 1 s, 1.70 m at 5 s; "
        "the network 0.44 and 2.88). In the car Singer led (0.11 and 3.17 m).", REAL),
    # ---------------------------------------------------------------- 10 smoothing
    Option("stages.smoother", {
        "none": "each row uses only what was known by then",
        "fixed_lag": "each row also uses the next tuning.smoother_lag_s seconds",
        "batch": "each row uses the whole recording (short ones only)"},
        "none", 10, "What each estimator keeps, and what it costs to keep it", "sim.smoother",
        "It looks ahead, so it is never the live answer. It can pay in GPS gaps: over six 20 s gaps on two "
        "real walks the middle P90 fell from 13 to 7 m, but one gap got worse. With steady GPS it changes nothing. Slow: a minute for a "
        "few minutes of walking.", FILE),
    # ---------------------------------------------------------------- 11 late data
    Option("stages.late_data", {
        "rewind": "go back, put it at its own time, replay",
        "ignore_delay": "use it as if measured now (the naive way, for comparison)",
        "drop": "do not use it"},
        "rewind", 11, "Choose the Method by Its Contract", "timing.core rules in nvmt.engine",
        "Rewind replays eligible readings within the history window. Treating a late fix as new shifts the "
        "track by speed times delay.", REAL),
    Option("tuning.history_s", None, 3.0, 11, "How Much History Can the System Afford?",
        "nvmt.engine", "Seconds a measurement may be late. Size it from the oldest data you want to "
        "use; memory and work grow with it.", REAL),
    # ---------------------------------------------------------------- 12 start
    Option("stages.start_heading", {
        "auto": "compass if there is one, else motion: the direction of travel if the platform looks where it "
                "goes, or the push the IMU feels against the GPS velocity when they clearly line up",
        "compass": "compass only", "motion": "motion only, and the direction of travel counts on every platform",
        "unknown": "neither: it stays unknown, and the push is not used for the track, until `start` says it"},
        "auto", 12, "Starting the Attitude: One Vector Short of an Orientation",
        "sim.tracker, nvmt.engine",
        "Gravity cannot show heading and waiting does not help. Use a compass you trust, or speed, or "
        "say it is unknown.", REAL),
    Option("start", {"absent": "wait for the first GPS fix",
                     "present": "lat, lon and std_m (and heading_deg) you already know"},
        "absent", 12, "Any External Prior, Whatever Its Source", "nvmt.Tracker.start_at",
        "A prior is a position WITH its honest error, gated like any other. One that is usually "
        "right and sometimes wrong can be worse than none.", REAL),
    # ---------------------------------------------------------------- 13 health
    Option("record", {False: "off", True: "keep the samples, then `session_record()`"},
        False, 13, "Telemetry: Serious Measurement Through a Narrow Pipe", "sim.telemetry",
        "Numbers about quality that need no truth and hold no position. `nvmt.compare_sessions` "
        "tells whether two groups of sessions differ; below 30 sessions it says nothing.", REAL),
]

UNAVAILABLE = [
    Unavailable("temperature tables for the gyro offset", 2,
                "Temperature: Adapt to the Rate, Not Just the Value",
                "needs a die temperature with every sample; no recording here tests it in a tracker"),
    Unavailable("gyro and magnetometer calibrating each other", 2, "Gyroscope--Magnetometer Duality",
                "shown on one clean rotation in a chapter script; not proven while running"),
    Unavailable("sliding-window attitude optimisation", 4, "Sliding-Window and Batch Optimization",
                "explained in the book, not built in its code"),
    Unavailable("differential GNSS, RTK, PPP", 5, "Differential GNSS",
                "explained, not built; a receiver that does it can be fed in with its own accuracy"),
    Unavailable("counting steps", 7, "Pedestrians: Step-Based Models",
                "the step length constant must be fitted to each person against a known distance"),
    Unavailable("differential-drive and quadrotor models", 7,
                "Two-Wheeled and Differential-Drive Robots",
                "no recording with wheel rates or thrust; use wheel speed or the plain models"),
    Unavailable("the model bank inside the IMU filter", 7,
                "When One Model Cannot Cover the Sequence",
                "with an IMU the IMU drives the motion; the bank is there for position_only"),
    Unavailable("the learned forecast in a car", 9, "The Families on This Book's Recordings",
                "the book found it not usable: 5.2 m median at 1 s against 0.11"),
    Unavailable("feeding the forecast back into the filter", 9,
                "Prediction as a Prior Inside the Filter",
                "it only repeats what the filter already knows and makes it over-confident"),
    Unavailable("other filter families (unscented, particle, invariant)", 10,
                "One axis, not a catalogue", "compared in words, not built in the book's code"),
    Unavailable("a state for GPS error that wanders slowly", 10,
                "Per-Satellite Integrity and Correlated Errors",
                "explained, but the book's filters have no such state; so stated errors are then too small"),
    Unavailable("carrier phase", 10, "A Glimpse of Carrier Phase",
                "a glimpse only; no data and no code"),
    Unavailable("which side of the street", 12, "The Side of the Street",
                "needs raw satellites and a city model; shown on one simulated street"),
]

# agents and the loop (Chapters 14 and 15) are about how the system is built, not a stage of it


def find(name: str) -> Option:
    """The option with this setting, or with this last part of it."""
    for o in OPTIONS:
        if name in (o.setting, o.name):
            return o
    raise KeyError(name)


def _show(v) -> str:
    return str(v).lower() if isinstance(v, bool) else "none" if v is None else str(v)


def choice(name: str, value):
    """`value` if the option allows it; otherwise an error that lists what is allowed."""
    o = find(name)
    for v in o.values:
        if type(v) is type(value) and v == value:
            return value
    words = [_show(v) for v in o.values]
    near = difflib.get_close_matches(str(value), words, 1)
    raise ConfigError(f"{o.setting}: {value!r} is not a choice." + (f" Did you mean {near[0]}?" if near else "")
                      + f" Use one of: {', '.join(words)}. `nvmt options --chapter {o.chapter}` "
                        "explains them.")


def describe(chapter: Optional[int] = None) -> str:
    """The table in plain words, for one printed chapter or for all."""
    if chapter is not None and chapter not in CHAPTERS:
        raise ConfigError(f"Chapter {chapter} has no tracker options. Use one of: "
                          f"{', '.join(map(str, CHAPTERS))}.")
    out = []
    for n, (_, title) in CHAPTERS.items():
        if chapter not in (None, n):
            continue
        out.append(f"Chapter {n}. {title}")
        for o in (o for o in OPTIONS if o.chapter == n):
            section = o.section.replace("\\ ", " ").replace("--", "-")
            out.append(f"\n  {o.setting}   (default {_show(o.default)}; {o.status})")
            for v, what in (o.values or {}).items():
                out.append(f"    {'*' if v == o.default and type(v) is type(o.default) else ' '} {_show(v):<14} {what}")
            out += [f"      {o.found}", f"      section \"{section}\"; code: {o.module}"]
        for u in (u for u in UNAVAILABLE if u.chapter == n):
            out.append(f"\n  not offered: {u.what}\n      {u.reason}")
        out.append("")
    return "\n".join(out)


def markdown() -> str:
    """The same table for the documentation."""
    rows = ["| Ch. | Setting | Choices (default first) | What the book found | Status |",
            "|---|---|---|---|---|"]
    for o in OPTIONS:
        vals = sorted((o.values or {}), key=lambda v: v != o.default)
        shown = ", ".join(_show(v) for v in vals) or f"{_show(o.default)}, or a number"
        rows.append(f"| {o.chapter} | `{o.setting}` | {shown} | {o.found} | {o.status} |")
    return "\n".join(rows)
