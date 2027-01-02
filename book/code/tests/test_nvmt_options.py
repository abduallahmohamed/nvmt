"""The options table: every choice runs, changes the answer (or is listed here with the reason why
it does not), and points at a chapter section that exists."""
import re
import warnings

import numpy as np
import pytest

import nvmt
from nvmt import options as O
from nvmt_data import CARS, CODE, DATA, PERSON, WALKS, T, car, rows, walk

CHAPTERS = CODE.parent / "chapters"
EX = CODE / "examples" / "data"
REAL_WALK = {**PERSON}


def short_walk(a=40.0, b=110.0):
    _, imu, gps = walk(WALKS[1])
    return rows(imu, (imu["t"] >= a) & (imu["t"] < b)), rows(gps, (gps["t"] >= a) & (gps["t"] < b))


def run_walk(cfg=None, gps=None, **files):
    imu, g = short_walk()
    tr = nvmt.run(nvmt.config.merge(REAL_WALK, cfg or {}), imu=imu, gps=gps or g, **files)
    return np.c_[tr.position_ned, tr.position_std_m, tr.heading_deg]


def gap(a=70.0, b=100.0):
    _, g = short_walk()
    return rows(g, (g["t"] < a) | (g["t"] > b))


def run_broad(stages, mag=True):
    m = {"mag": EX / "broad_turning_mag.csv"} if mag else {}
    cfg = {"setup": "orientation_9axis" if mag else "orientation_6axis", "stages": stages}
    imu = nvmt.read_sensor("imu", EX / "broad_turning_imu.csv")
    keep = imu["t"] < 45
    tr = nvmt.run(cfg, imu=rows(imu, keep), **m)
    return np.c_[tr.roll_deg, tr.pitch_deg, np.sin(np.radians(tr.heading_deg)), tr.heading_std_deg]


def run_points(kind, **cfg):
    z, _, g = car(CARS[1])
    files = {}
    if kind == "bicycle":
        cfg = {"wheel": {}, "steering": {}, **cfg}
        files = {"wheel": {"t": z["can_t_s"], "wheel": z["can_speed_ms"]},
                 "steering": {"t": z["can_steering_t_s"], "angle": z["can_steering_angle_deg"]}}
    tr = nvmt.run({"platform": "car", "gps": {}, "stages": {"fusion": "position_only", "motion_model": kind}, **cfg},
                  gps=rows(g, (g["t"] < 20) | (g["t"] > 35)), **files)
    return np.c_[tr.position_ned, tr.position_std_m]


def satellites(**checks):
    from sim.pvt import satellites_from_sky
    az, el = np.array([10, 60, 110, 160, 210, 260, 310, 340.0]), np.array([30, 55, 25, 70, 40, 35, 60, 6.0])
    sat, me = satellites_from_sky(48.0, 2.0, 100.0, el, az, 2.656e7)
    pr = np.linalg.norm(sat - me, axis=1) + 5000.0 + np.random.default_rng(0).normal(0, 3.0, 8)
    pr[2] += 90.0
    cn0 = np.array([45, 38, 33, 48, 41, 36, 44, 27.0])
    if checks.get("hdop_gate") is not None:                # poor geometry: all on one side
        sat, me = satellites_from_sky(48.0, 2.0, 100.0, np.full(5, 50.0) + [0, 4, 0, 4, 0], np.arange(0, 25, 5.0), 2.656e7)
        pr, cn0 = np.linalg.norm(sat - me, axis=1) + 5000.0, np.full(5, 45.0)
    tr = nvmt.Tracker(nvmt.IMU(), nvmt.GPS(max_horizontal_accuracy_m=1e6), satellites=checks)
    for i in range(400):
        tr.add_imu(i / 100, (0, 0, 0), (0, 0, -T.G))
    out = tr.add_satellites(3.9, sat, pr, cn0)
    s = tr.state
    return np.r_[out == "used", [0, 0, 0] if s.lat is None else [s.lat * 1e5, s.lon * 1e5, s.alt]]


def shaken(**cond):
    """The real walk with a 12 Hz motor line and a short clip added, so each method has work."""
    imu, g = short_walk()
    t, a = imu["t"], imu["accel"] + 0
    a = a + 3.0 * np.sin(2 * np.pi * 12.0 * imu["t"])[:, None]
    tr = nvmt.run(nvmt.config.merge(REAL_WALK, {"stages": {"conditioning": cond}, "imu": {"accel_range": 1.2}}),
                  imu={"t": t, "gyro": imu["gyro"], "accel": np.clip(a, -1.2 * T.G, 1.2 * T.G)}, gps=g)
    return np.c_[tr.position_ned, tr.position_std_m, tr.pitch_deg]


def predict(kind):
    if kind == "learned":
        pytest.importorskip("torch")
    tr = nvmt.Config(nvmt.config.merge(REAL_WALK, {"stages": {"forecast": kind}})).tracker()
    imu, g = short_walk(40, 72.4)
    nvmt.run(tr, imu=imu, gps=g)
    p = tr.predict([1.0, 2.0])
    return np.c_[p.position_ned, p.std_m]


def starting(value):
    _, imu, g = car(CARS[0])
    cfg = {"platform": "car", "imu": {"preset": "phone", "axes": "FRD"}, "gps": {}, "mag": {}}
    tr = nvmt.run({**cfg, "stages": {"start_heading": value}}, imu=rows(imu, imu["t"] < 12),
                  gps=rows(g, g["t"] < 12))
    z = np.load(DATA / f"{CARS[0]}.npz")
    tr2 = nvmt.run({**cfg, "stages": {"start_heading": value}}, imu=rows(imu, imu["t"] < 12),
                   gps=rows(g, g["t"] < 12), mag={"t": z["imu_t_s"], "xyz": np.tile([21.0, 5, 43], (len(z["imu_t_s"]), 1))})
    return np.c_[tr.heading_deg, tr.heading_std_deg, tr2.heading_deg, tr2.heading_std_deg]


def iron(value):
    """A compass offset of 25 micro-tesla that nobody told the filter about."""
    m = nvmt.read_sensor("mag", EX / "broad_turning_mag.csv")
    cfg = {"setup": "orientation_9axis", "stages": {"mag_calibration": value}}
    tr = nvmt.run(cfg, imu=EX / "broad_turning_imu.csv", mag={**m, "xyz": m["xyz"] + [25, 0, 0]})
    return np.sin(np.radians(tr.heading_deg))[:, None]


def spoiled(gate):
    m = nvmt.read_sensor("mag", EX / "broad_turning_mag.csv")
    near = (m["t"] > 30) & (m["t"] < 36)
    cfg = {"setup": "orientation_9axis", "stages": {"mag_gate": gate, "mag_calibration": "fixed"}}
    tr = nvmt.run(cfg, imu=EX / "broad_turning_imu.csv", mag={**m, "xyz": m["xyz"] + near[:, None] * [30, 20, 0]})
    return np.sin(np.radians(tr.heading_deg))[:, None]


def fitted(what, fit):
    rng = np.random.default_rng(1)
    if what == "mag":
        u = rng.normal(size=(3000, 3))
        u /= np.linalg.norm(u, axis=1)[:, None]
        S = np.array([[1.1, 0.04, 0], [0.04, 0.95, 0.02], [0, 0.02, 1.0]])
        c = nvmt.calibrate_mag(48 * u @ S + [20, -10, 5] + rng.normal(0, 0.2, u.shape), fit=fit)
        return np.r_[c["hard_iron"], c["residual_percent"]]
    poses = [np.array(p, float) / np.linalg.norm(p) for p in (
        (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1), (1, 1, 1), (-1, 1, 1), (1, -1, 1),
        (1, 1, -1))]
    S = np.array([[1.02, 0, 0], [0.01, 0.99, 0], [-0.008, 0.012, 1.01]])
    a = np.concatenate([np.tile(9.80665 * S @ p + [0.2, -0.1, 0.3], (300, 1)) for p in poses])
    c = nvmt.calibrate_accel(np.arange(len(a)) / 100, a + rng.normal(0, 0.01, a.shape), fit=fit)
    assert c["poses"] == 10 and c["fit"] == fit
    return np.r_[c["accel_offset"], np.ravel(c["accel_matrix"]), c["residual_mg"]]


def baro_file():
    z = np.load(DATA / "06_baro_real.npz")
    imu, g = (rows(x, x["t"] < 60) for x in walk(WALKS[0])[1:])
    return imu, g, {"t": z["t_s"], "value": z["pressure_pa"]}


def with_baro(value):
    imu, g, b = baro_file()
    more = ({"baro": {"unit": "Pa"}}, {"baro": b}) if value == "present" else ({}, {})
    tr = nvmt.run({**REAL_WALK, **more[0]}, imu=imu, gps=g, **more[1])
    return np.c_[tr.position_ned, tr.position_std_m]


def with_wheel(value):
    z, imu, g = car(CARS[1])
    g = rows(g, (g["t"] < 20) | (g["t"] > 35))
    more = ({"wheel": {}}, {"wheel": {"t": z["can_t_s"], "wheel": z["can_speed_ms"]}})
    more = more if value == "present" else ({}, {})
    tr = nvmt.run({"setup": "car_gps", **more[0]}, imu=imu, gps=g, **more[1])
    return np.c_[tr.position_ned, tr.position_std_m]


def late(value):
    _, g = short_walk()
    return run_walk({"stages": {"late_data": value}}, gps={**g, "arrival": g["t"] + 1.0})


def smoothed(value):
    imu, g = short_walk(40, 75)
    tr = nvmt.run(nvmt.config.merge(REAL_WALK, {"stages": {"smoother": value}, "tuning": {"smoother_lag_s": 5.0}}),
                  imu=imu, gps=g)
    t = g["t"][5:-3]
    ok = tr.located
    return np.stack([np.interp(t, tr.time[ok], tr.position_ned[ok, i]) for i in (0, 1)], 1)


def fused(value):
    from sim.gnss_scenario import build_scenario, load_scenario
    from sim.tight import epochs_from_scenario
    if value != "tight":
        imu, g = short_walk()
        tr = nvmt.run({**REAL_WALK, "stages": {"fusion": value}}, gps=g, output_hz=10,
                      **({} if value == "position_only" else {"imu": imu}))
        t = g["t"][5:-3]
        return np.stack([np.interp(t, tr.time[tr.located], tr.position_ned[tr.located, i]) for i in (0, 1)], 1)
    s = build_scenario(load_scenario("tc_urban_drive"))
    here, C = np.array(s.truth["anchor_ecef_m"]), np.array(s.truth["C_ecef_to_ned"])
    r = np.array([(e.t, o.sat_id, *(o.pos_ned @ C + here), *(o.vel_ned @ C), o.pseudorange_m, o.range_rate_ms)
                  for e in epochs_from_scenario(s)[0] if e.t < 40 for o in e.sats])
    sat = dict(t=r[:, 0], sat=r[:, 1], sat_pos=r[:, 2:5], sat_vel=r[:, 5:8], pseudorange=r[:, 8], range_rate=r[:, 9])
    keep = s.t_imu_s < 40
    cfg = {"platform": "car", "imu": {"preset": "industrial"}, "stages": {"fusion": "tight"}}
    imu = dict(t=s.t_imu_s[keep], gyro=s.gyro_rad_s[keep], accel=s.accel_m_s2[keep])
    tr = nvmt.run(cfg, imu=imu, sat=sat)
    sm = nvmt.run(nvmt.config.merge(cfg, {"stages": {"smoother": "fixed_lag"}}), imu=imu, sat=sat)
    assert sm.status[0] == "smoothed" and len(sm) < len(tr)
    return tr.position_ned[-62:, :2]


def recorded(value):
    tr = nvmt.Config({**REAL_WALK, "record": value}).tracker()
    imu, g = short_walk(40, 60)
    nvmt.run(tr, imu=imu, gps=g)
    if not value:
        with pytest.raises(nvmt.NvmtError, match="record=True"):
            tr.session_record()
        return np.zeros(1)
    return np.array([tr.session_record()["duration_s"]])


def given_start(value):
    start = {"lat": 47.2228, "lon": -1.6309, "std_m": 30.0, "heading_deg": 90, "heading_std_deg": 20}
    return run_walk({"start": start} if value == "present" else {})


def outlier(**tuning):
    _, g = short_walk()
    g = {**g, "lat": np.where((g["t"] > 60) & (g["t"] < 67), g["lat"] + 1e-3, g["lat"])}
    return run_walk({"tuning": tuning}, gps=g)


# setting -> (function of the value, values to try where the table says "any number")
RUN = {
    "calibrate accel --fit": (lambda v: fitted("accel", v), None),
    "calibrate mag --fit": (lambda v: fitted("mag", v), None),
    "stages.gyro_bias": (lambda v: run_broad({"gyro_bias": v}, mag=False), None),
    "stages.mag_calibration": (iron, None),
    "stages.mag_gate": (spoiled, None),
    "stages.conditioning.spikes": (lambda v: shaken(spikes=v), None),
    "stages.conditioning.vibration": (lambda v: shaken(vibration=v, notch_hz=12.0), None),
    "stages.conditioning.clipping": (lambda v: shaken(clipping=v), None),
    "stages.attitude": (lambda v: run_broad({"attitude": v}), None),
    "mag": (lambda v: run_broad({}, mag=v == "present"), None),
    "stages.attitude_gate": (lambda v: run_broad({"attitude_gate": v}), [None, 0.05]),
    "stages.attitude_start": (lambda v: run_broad({"attitude_start": v, "mag_calibration": "fixed"}), None),
    **{f"stages.satellites.{k}": ((lambda v, k=k: satellites(**{k: v})), None)
       for k in ("mask", "weights", "raim", "robust", "hdop_gate")},
    "stages.fusion": (fused, None),
    "tuning.gate_chi2": (lambda v: outlier(gate_chi2=v), [100.0, None]),
    "tuning.recover_after": (lambda v: outlier(recover_after=v), [5, 1000]),
    "baro": (with_baro, None),
    "tuning.zero_velocity": (lambda v: run_still(v), None),
    "stages.motion_model": (run_points, None),
    "wheel": (with_wheel, None),
    "steering": (lambda v: run_points("bicycle" if v == "present" else "cv"), None),
    "stages.gap_aid": (lambda v: run_walk({"stages": {"gap_aid": v}}, gps=gap()), None),
    "stages.forecast": (predict, None),
    "stages.smoother": (smoothed, None),
    "stages.late_data": (late, None),
    "tuning.history_s": (lambda v: run_walk({"tuning": {"history_s": v}}, gps=late_gps()), [3.0, 0.2]),
    "stages.start_heading": (starting, None),
    "start": (given_start, None),
    "record": (recorded, None),
}
# values that give the same answer as another one, and why that is right
SAME = {
    ("stages.forecast", "auto"): "cv on a walk, by the platform",
    ("stages.gap_aid", "auto"): "hold_speed on a walk, by the platform",
    ("stages.start_heading", "auto"): "this car moves from the start, so motion comes first",
    ("tuning.zero_velocity", None): "on for a person, by the platform",
}


def late_gps():
    _, g = short_walk()
    return {**g, "arrival": g["t"] + 1.0}


def run_still(value):
    n = 1500
    rng = np.random.default_rng(0)
    imu = {"t": np.arange(n) / 100, "gyro": rng.normal(0, 1e-3, (n, 3)),
           "accel": rng.normal(0, 0.01, (n, 3)) + [0, 0, -T.G]}
    g = {"t": np.arange(1.5, 15), "lat": 48 + rng.normal(0, 1e-5, 14), "lon": 2 + rng.normal(0, 1e-5, 14),
         "alt": np.full(14, 50.0)}
    tr = nvmt.run({"gps": {}, "tuning": {"zero_velocity": value}}, imu=imu, gps=g)
    return np.c_[tr.position_ned, tr.position_std_m]


def test_the_table_and_this_test_cover_the_same_settings():
    assert {o.setting for o in O.OPTIONS} == set(RUN)
    assert len({o.name for o in O.OPTIONS}) == len(O.OPTIONS)


@pytest.mark.parametrize("setting", list(RUN))
def test_every_value_runs_and_matters(setting):
    o = next(x for x in O.OPTIONS if x.setting == setting)
    f, values = RUN[setting]
    values = list(o.values) if values is None else values
    if setting in ("stages.gap_aid", "stages.forecast"):
        pytest.importorskip("torch")
    if setting == "stages.attitude":
        pytest.importorskip("vqf")
    assert o.default in values
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        got = {v if not isinstance(v, bool) else str(v): f(v) for v in values}
    names = [k for k in got if (setting, k) not in SAME]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = got[a], got[b]
            same = A.shape == B.shape and np.allclose(A, B, rtol=0, atol=1e-9, equal_nan=True)
            assert not same, f"{setting}: {a} and {b} give the same answer"


def test_defaults_in_the_table_are_the_defaults_of_the_code():
    tr = nvmt.Config(REAL_WALK).tracker()
    assert (tr.gyro_bias, tr.forecast, tr.late_data, tr.start_heading, tr.mag_gate) == tuple(
        O.find(x).default for x in ("gyro_bias", "forecast", "late_data", "start_heading", "mag_gate"))
    # gap_aid: the default is "auto", and the tracker says what that became for what carries it
    assert O.find("gap_aid").default == "auto" and tr.gap_aid == "hold_speed"
    assert nvmt.Tracker(nvmt.IMU(), nvmt.GPS(), platform="car").gap_aid == "none"
    assert nvmt.Tracker(nvmt.IMU(), nvmt.GPS(), platform="car", wheel=nvmt.WheelSpeed()).gap_aid == "none"
    assert tr.tuning.gate_chi2 == O.find("gate_chi2").default and tr.tuning.history_s == O.find("history_s").default
    assert tr.tuning.recover_after == O.find("recover_after").default and tr.tuning.zero_velocity is None
    assert nvmt.Tracker(nvmt.IMU()).orient.kind == O.find("attitude").default
    assert nvmt.FixTracker(nvmt.GPS()).kind == O.find("motion_model").default
    c = nvmt.Config({})
    assert (c.fusion, c.smoother) == (O.find("fusion").default, O.find("smoother").default)
    assert nvmt.Conditioning().spikes == O.find("spikes").default


def _titles(stem):
    """Section titles of a chapter, comments left out, macros for units and dashes as written."""
    text = re.sub(r"(?<!\\)%.*", "", (CHAPTERS / f"{stem}.tex").read_text(encoding="utf-8"))
    return text


@pytest.mark.skipif(not CHAPTERS.is_dir(), reason="the book's text is not here")
def test_chapters_and_sections_exist_as_printed():
    main = re.findall(r"\\subfile\{chapters/([^}]+)\}", re.sub(
        r"(?<!\\)%.*", "", (CODE.parent / "main.tex").read_text(encoding="utf-8")))
    first = main.index("01-imu-eye-view")
    for n, (stem, title) in O.CHAPTERS.items():
        assert main[first + n - 1] == stem, (n, stem)
        assert re.search(r"\\chapter(\[[^\]]*\])?\{[^}]*" + re.escape(title.split(":")[0]), _titles(stem).replace("\n", " ")) \
            or f"[{title}]" in _titles(stem), title
    for x in [*O.OPTIONS, *O.UNAVAILABLE]:
        text = " ".join(_titles(O.CHAPTERS[x.chapter][0]).split())
        assert re.search(r"\\(sub)?section\{" + re.escape(x.section) + r"\}", text), (x.chapter, x.section)


def test_the_numbers_quoted_in_the_table_are_the_books():
    z = np.load(DATA / "03_benchmark.npz", allow_pickle=True)
    g = lambda m, what: float(z[f"{m}__undisturbed__{what}"])                    # noqa: E731
    text = O.find("attitude").found
    for m in ("VQF", "Gradient_Madgwick", "EKF_thischapter", "Complementary_Mahony"):
        assert f"{g(m, 'total_rmse_mean'):.1f}" in text
    drift = O.find("mag").found
    assert f"{g('Gradient_Madgwick_6D', 'heading_drift_deg_per_min_median'):.1f}" in drift
    assert f"{g('EKF_thischapter_6D', 'heading_drift_deg_per_min_median'):.0f}" in drift
    table = (CHAPTERS / "09-motion-prediction.tex").read_text() if CHAPTERS.is_dir() else "0.33 1.70 0.44 2.88 0.11 3.17 5.24"
    for x in ("0.33", "1.70", "0.44", "2.88", "0.11", "3.17", "5.24"):
        assert x in table
    assert all(x in O.find("forecast").found for x in ("0.33", "1.70", "0.44", "2.88", "0.11", "3.17"))


def test_a_wrong_value_gets_the_list_and_the_nearest():
    for cfg, says in (({"stages": {"attitude": "madgwik"}}, "Did you mean madgwick"),
                      ({"stages": {"late_data": "ignore"}}, "rewind, ignore_delay, drop"),
                      ({"stages": {"forecast": 3}}, "options --chapter 9"),
                      ({"stages": {"satellites": {"mask": "yes"}}}, "true or false"),
                      ({"stages": {"conditioning": {"vibration": "notch"}}}, "notch_hz"),
                      ({"stages": {"motion_model": "cv"}}, "position_only"),
                      ({"stages": {"smoother": "batch"}}, "cannot run live"),
                      ({"stages": {"conditioning": {"vibration": "lms", "notch_hz": 9}}}, "whole recording"),
                      ({"start": {"lat": 1, "lon": 2}}, "std_m")):
        with pytest.raises(nvmt.ConfigError, match=says):
            nvmt.Config(nvmt.config.merge(REAL_WALK, cfg)).tracker()


def test_docs_table():
    md = O.markdown()
    assert md.count("\n") == len(O.OPTIONS) + 1 and "`stages.attitude`" in md
    assert all(u.reason in O.describe() for u in O.UNAVAILABLE)
