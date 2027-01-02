"""The optional stages against the book code they stand on."""
import hashlib
import importlib.util

import numpy as np
import pytest

import nvmt
from nvmt import stages as S
from nvmt_data import CODE, DATA, PERSON, WALKS, T, rows, walk, walk_error
from sim.conditioning import ConditioningConfig, IMUConditioner


def book_script():
    spec = importlib.util.spec_from_file_location("online_mag", CODE / "02_mag_online_calibration.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def turning(seed=0, n=3000, fs=50.0):
    """A field seen while tumbling, with an offset and, later, a magnet nearby."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / fs
    a, b = 0.9 * t, 0.6 * np.sin(0.35 * t) + 0.4 * t
    u = np.c_[np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)]
    m = 48 * u + [15, -10, 8] + rng.normal(0, 0.4, (n, 3))
    m[2200:2400] += [30, 0, 10]
    return t, m, fs


def test_online_hard_iron_is_the_books_with_its_seed_rule():
    B = book_script()
    t, m, fs = turning()
    off = B.online_hard_iron(m)
    i, _, cover = B.seed_index(m, off["bias"], fs)
    ref = B.online_hard_iron(m, gate_uT=B.GATE_UT, warmup=i + 1)
    o = S.OnlineHardIron()
    assert (o.GATE_UT, o.SETTLE_WIN_S, o.SETTLE_TOL_UT, o.COVERAGE_MIN) == (
        B.GATE_UT, B.SETTLE_WIN_S, B.SETTLE_TOL_UT, B.COVERAGE_MIN)
    used = [o.push(*x) for x in zip(t, m)]
    assert o.settled_at == pytest.approx(t[i], abs=1.5 / fs) and o.coverage == pytest.approx(cover, rel=0.02)
    assert not any(used[:i - 1]) and np.mean(used[2200:2400]) < 0.2 and used[-1]
    assert np.array_equal(~np.array(used[i + 2:]), ref["gated"][i + 2:])
    assert np.abs(o.offset - ref["b_final"]).max() < 0.02
    assert np.abs(o.offset - [15, -10, 8]).max() < 0.3


def test_a_device_that_hardly_turns_is_never_called_calibrated():
    """Real walk, real magnetometer: carried upright the sensor sees too little of the
    sphere, so the rule must keep it out of the filter. It does."""
    z = np.load(DATA / "01_mag_calibration_uliss_S1_TEST_02_real.npz")
    _, imu, gps = walk("07_route_S1_T02_real")
    c = {**PERSON, "mag": {"unit": "relative"}, "stages": {"mag_calibration": "online"}}
    tr = nvmt.run(c, imu=imu, gps=gps, mag={"t": z["t"][::4], "xyz": z["mag_raw"][::4]})
    base = nvmt.run(PERSON, imu=imu, gps=gps)
    assert tr.tracker.hard_iron.settled_at is None
    assert "mag_not_calibrated_yet" in tr.tracker.state.flags
    assert np.array_equal(tr.position_ned, base.position_ned, equal_nan=True)


def test_live_conditioning_is_the_books_up_to_its_window():
    _, imu, _ = walk(WALKS[1])
    g, a = imu["gyro"][3000:6000].copy(), imu["accel"][3000:6000]
    g[500, 1] += 20.0
    c = S.Conditioning(spikes=True, notch_hz=12.0)
    live = S.LiveConditioner(c, nvmt.IMU(accel_range=16))
    out = []
    for i in range(len(g)):
        out += live.push(i / 50, g[i], a[i], False)
        assert live.waiting <= c.delay_samples + c.block
    out += live.flush()
    assert [round(r[0] * 50) for r in out] == list(range(len(g)))
    assert abs(out[500][1][1] - g[499, 1]) < 3.0                        # the spike is gone
    # the notch alone has no look-ahead and a short memory: it must equal the whole record
    live = S.LiveConditioner(S.Conditioning(spikes=False, notch_hz=12.0, window=600), nvmt.IMU())
    out = []
    for i in range(len(g)):
        out += live.push(i / 50, g[i], a[i], False)
    ref = IMUConditioner(ConditioningConfig(do_impulse=False, do_vibration=True, notch_f0=12.0)).run(
        a, g, fs=50.0)
    assert np.abs(np.array([r[1] for r in out]) - ref.gyro[:len(out)]).max() < 1e-3


def test_spike_cleaning_cannot_hurt_a_walk_with_gps():
    """It used to: the push was turned by a heading nobody knew, and cleaning changed that wrong push. While
    the heading is unknown the push no longer moves the track, so cleaning must leave it alone. (The two
    tracks still differ a little in their tilt.) This asked for the old harm, med[1] > 1.2 * med[0]."""
    z, imu, gps = walk(WALKS[1])
    med = []
    for st in ({}, {"conditioning": {"spikes": True}}):
        _, e, w, _ = walk_error(z, nvmt.run({**PERSON, "stages": st}, imu=imu, gps=gps))
        med.append(np.median(e[w]))
    assert abs(med[1] / med[0] - 1) < 0.05


def test_satellites_with_one_bad_range():
    from sim.pvt import satellites_from_sky
    az, el = np.array([10, 60, 110, 160, 210, 260, 310, 340.0]), np.array([30, 55, 25, 70, 40, 35, 60, 20.0])
    sat, me = satellites_from_sky(48.0, 2.0, 100.0, el, az, 2.656e7)
    pr = np.linalg.norm(sat - me, axis=1) + 5000.0 + np.random.default_rng(0).normal(0, 1.0, 8)
    pr[2] += 150.0
    lat, lon, alt, h, v, res = S.fix_from_satellites(sat, pr)
    off = T.geodetic_to_ned(lat, lon, alt, 48.0, 2.0, 100.0)
    assert res.n_excluded == 1 and np.hypot(*off[:2]) < 4 and h < 10 < 100 and v >= h * 0.5
    assert S.fix_from_satellites(sat[:3], pr[:3]) is None
    tr = nvmt.Tracker(nvmt.IMU(), gps=nvmt.GPS())
    for i in range(400):
        tr.add_imu(i / 100, (0, 0, 0), (0, 0, -T.G))
    assert tr.add_satellites(3.9, sat, pr) == "used" and tr.flag_counts["satellite_left_out"] == 1
    assert tr.add_satellites(3.95, sat[:3], pr[:3]) == "satellites_no_fix"


def test_tight_fusion_on_the_books_simulated_drive():
    """Simulated only: there is no real raw-range log in the repository."""
    from sim.gnss_scenario import build_scenario, load_scenario
    from sim.tight import TC_SCENARIO_CFG, epochs_from_scenario
    s = build_scenario(load_scenario("tc_urban_drive"))
    here, C = np.array(s.truth["anchor_ecef_m"]), np.array(s.truth["C_ecef_to_ned"])
    eps, _ = epochs_from_scenario(s)
    r = np.array([(e.t, o.sat_id, *(o.pos_ned @ C + here), *(o.vel_ned @ C), o.pseudorange_m,
                   o.range_rate_ms, o.pr_std_m, o.rr_std_ms) for e in eps for o in e.sats])
    raw = dict(t=r[:, 0], sat=r[:, 1], sat_pos=r[:, 2:5], sat_vel=r[:, 5:8], pseudorange=r[:, 8],
               range_rate=r[:, 9], pr_std=r[:, 10], rr_std=r[:, 11])
    tr = nvmt.run_tight(nvmt.IMU.preset("industrial"),
                        dict(t=s.t_imu_s, gyro=s.gyro_rad_s, accel=s.accel_m_s2), raw,
                        tuning=TC_SCENARIO_CFG)
    p = (T.geodetic_to_ecef(tr.lat, tr.lon, tr.alt) - here) @ C.T
    true = np.stack([np.interp(tr.time, s.t_imu_s, s.truth["pos_ned_m"][:, j]) for j in range(3)], 1)
    e = np.hypot(*(p - true)[:, :2].T)
    sats = np.interp(tr.time, s.t_gnss_s, s.n_visible)
    assert np.median(e[sats >= 6]) < 3.0
    assert np.median(e[sats < 4]) < 100.0                  # the loose filter passes 900 m in the book
    with pytest.raises(nvmt.DataError, match="sat_vel"):
        nvmt.run_tight(nvmt.IMU(), {}, {k: v for k, v in raw.items() if k != "sat_vel"})


def test_shipped_numbers_are_the_books():
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()                  # noqa: E731
    assert sha(S.WEIGHTS) == sha(DATA / "07_motion_model.pt")
    assert S.LEARNED_VARIANCE_FACTOR == float(
        np.load(DATA / "07_recal_val.npz")["overconfidence_factor_val"])
    import json
    from nvmt.forecast import HEAD
    from nvmt.platforms import PLATFORMS
    assert sha(HEAD) == sha(DATA / "09p_forecast_head_ped.pt")
    tuning = json.loads((DATA / "09p_horizon.prov.json").read_text())["tuning"]
    for name, key in (("person", "ped"), ("car", "car")):
        p, q = PLATFORMS[name], tuning[key]["bare"]
        assert [p["forecast_q"], p["jerk_q"], p["singer_accel_ms2"], p["singer_tau_s"], p["turn_accel_q"]] == [
            q["cv"]["q_accel"], q["ca"]["q_jerk"], q["singer"]["sigma_accel"], q["singer"]["tau"],
            q["ct"]["q_accel"]]
        assert p["turn_rate_q"] == float(np.load(DATA / "07_switching.npz")["q_omega"])
        cfg = {"person": T.ULISS_REAL_CFG, "car": T.COMMA_CAR_CFG}[name]
        assert all(p[k] == cfg[k] for k in ("gyro_arw", "accel_vrw", "gyro_bias_rw", "accel_bias_rw"))


def test_learned_window_is_the_books_window():
    """Same second of data, same network input as `sim.learned_motion.make_windows`, up to
    the attitude filter used to find "up"."""
    pytest.importorskip("torch")
    m = S.LearnedMotion()
    assert "S2_TEST_06" in m.meta["test_tracks"]
    z, imu, gps = walk(WALKS[1])
    L = m.L
    g, a = (imu[k] * T.ULISS_FLU_TO_FRD for k in ("gyro", "accel"))
    R = L.track_attitude(a[:8000], g[:8000], 50.3)
    i = 6000
    sl = slice(i, i + 52)
    up = np.diag([1.0, -1.0, -1.0])
    quats = [T._quat_from_rotmat(up @ r) for r in R[sl]]                # East-North-Up style to Down
    inc = m.window(imu["t"][sl], g[sl], a[sl], up @ R[i], quats, 0.0)
    yaw = L._yaw_of(R[i])
    x = np.concatenate([np.einsum("nij,nj->ni", R[sl], v[sl]) @ L._rz(-yaw).T for v in (a, g)], 1)[:50]
    ws = L.WindowSet(x.T[None].astype(np.float32), np.zeros((1, 2)), np.zeros(1), np.zeros(1),
                     np.zeros(1), np.array(["x"]), 50.0, 1.0)
    mean, _ = L.predict(m.model, ws, m.norm)
    assert np.allclose(inc.z_m[:2], mean[0], atol=0.05)
    assert 0.5 < np.hypot(*mean[0]) < 2.0


def test_learned_model_helps_on_a_person_it_never_saw():
    pytest.importorskip("torch")
    z, imu, gps = walk(WALKS[1])
    full = nvmt.run(PERSON, imu=imu, gps=gps)
    med = {}
    for aid in ("none", "learned"):
        e = []
        for a in (60.0, 120.0):
            cut = rows(gps, (gps["t"] < a) | (gps["t"] > a + 60))
            tr = nvmt.run({**PERSON, "stages": {"gap_aid": aid}}, imu=imu, gps=cut)
            t, err, _, _ = walk_error(z, tr, on=full)
            e.append(np.median(err[(t > a) & (t < a + 60)]))
        med[aid] = np.mean(e)
    # It was 0.4 while "none" let a push of unknown direction run off for a minute. "none" now holds the
    # speed, a much better opponent (the error of "learned" itself is checked below), so less is left to win.
    assert med["learned"] < 0.6 * med["none"] and med["learned"] < 10.0
