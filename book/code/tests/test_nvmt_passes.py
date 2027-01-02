"""Applied measurements in a recording, and final GPS decisions after replay."""
import numpy as np
import pytest

import nvmt
from test_nvmt_regressions import _ranges, start, still_imu, tick


def drive():
    imu = still_imu(np.arange(141) / 20)
    t = np.arange(1., 7.)
    gps = dict(t=t, lat=48 + (t - 1) * 8 / 111000, lon=np.full(6, 2.), alt=np.full(6, 100.),
               vel_ned=np.tile([8., 0., 0.], (6, 1)))
    return dict(imu=imu, gps=gps, mag=dict(t=t + .1, xyz=np.tile([20., 0., 43.], (6, 1))),
                baro=dict(t=t + .1, value=np.zeros(6)),
                wheel=dict(t=imu["t"], wheel=np.full(141, 8.)))


def car(smoother):
    return dict(platform="car", imu=dict(rate_hz=20), gps={}, mag={}, baro={"unit": "m"}, wheel={},
                record=True, stages=dict(smoother=smoother, mag_gate=False),
                tuning=dict(smoother_lag_s=1, gate_chi2=None))


@pytest.mark.parametrize("method", ["batch", "fixed_lag"])
def test_direct_measurements_in_each_pass(method):
    """Freeze GPS membership. Auxiliary sensors can separately affect GPS gating."""
    def run(data):
        with pytest.warns(nvmt.DataWarning, match="Loose smoothing"):
            tr = nvmt.run(car(method), **data)
        assert tr.pass_sensors == {"filter": ("imu", "gps", "mag", "baro", "wheel"),
                                   "smoother": ("imu", "gps")}
        assert "smoother sensors: imu, gps" in tr.summary()
        assert tr.tracker.health()["gps_counts"]["applied"] == 6
        s = tr.tracker.state
        return (np.r_[s.position_ned, s.velocity_ned, s.heading_deg],
                np.c_[tr.position_ned, tr.velocity_ned, tr.heading_deg, tr.position_std_m])

    live, sm = run(drive())
    for kind in ("imu", "gps", "mag", "baro", "wheel"):
        streams = drive()
        if kind == "imu":
            streams[kind]["accel"][50:65, 0] += .5
        elif kind == "gps":
            streams[kind]["lat"][-1] += 1e-5
        elif kind == "mag":
            streams[kind]["xyz"][:, 1] += 2
        elif kind == "baro":
            streams[kind]["value"] += np.arange(6)
        else:
            streams[kind]["wheel"] += .5
        changed, other = run(streams)
        assert np.max(abs(live - changed)) > 1e-5, kind
        if kind in ("imu", "gps"):
            assert np.max(abs(sm - other)) > 1e-5, kind
        else:
            np.testing.assert_array_equal(sm, other, err_msg=kind)


def test_configured_missing_dropped_and_unused_inputs():
    cfg, streams = car("none"), drive()
    tr = nvmt.run(cfg, imu=streams["imu"])
    assert tr.pass_sensors == {"filter": ("imu",)}
    streams["mag"]["xyz"][:] = 0
    streams["wheel"]["wheel"][:] = np.nan
    # One pressure reading only establishes the relative datum.
    streams["baro"] = dict(t=[2.], value=[10.])
    tr = nvmt.run(cfg, **streams)
    assert tr.pass_sensors == {"filter": ("imu", "gps")}
    assert tr.flag_counts["mag_invalid"] == 6 and tr.flag_counts["wheel_invalid"] == 141
    attitude = nvmt.run({"mag": {}}, imu=streams["imu"], mag=drive()["mag"])
    assert attitude.pass_sensors == {"filter": ("imu", "mag")}
    assert not {"coast_fraction", "posfix_reject_rate"} & nvmt.run(
        {"record": True}, imu=streams["imu"]).tracker.session_record().keys()


def test_bicycle_controls_only_when_used():
    cfg = dict(platform="car", gps={}, wheel={}, steering={},
               stages=dict(fusion="position_only", motion_model="bicycle"))
    gps = drive()["gps"]
    ctrl = dict(wheel=dict(t=np.arange(7.), wheel=np.full(7, 8.)),
                steering=dict(t=np.arange(7.), angle=np.zeros(7)))
    assert nvmt.run(cfg, gps=gps).pass_sensors == {"filter": ("gps",)}
    base = nvmt.run(cfg, gps=gps, **ctrl)
    assert base.pass_sensors == {"filter": ("gps", "wheel", "steering")}
    for kind, key in (("wheel", "wheel"), ("steering", "angle")):
        other = nvmt.run(cfg, gps=gps, **{**ctrl, kind: {**ctrl[kind], key: ctrl[kind][key] + 2}})
        assert np.max(abs(base.position_ned - other.position_ned)) > 1e-5


def test_recovery_is_an_applied_fix_until_rewind_changes_the_decision():
    tr = start(tuning={"recover_after": 2, "recover_after_s": 1}, record=True)
    tr.add_gps(1, 48, 2, 100)
    for k in range(11, 36):
        tick(tr, k / 10)
        if k in (20, 30):
            tr.add_gps(k / 10, 48.01, 2, 100)
    assert tr.flag_counts["position_reset_to_gps"] == 1
    assert tr.health()["gps_counts"] == dict(offered=3, applied=2, rejected=1, pending=0)
    assert tr.session_record()["posfix_reject_rate"] == pytest.approx(1 / 3, abs=.002)
    tr.add_gps(2.5, 48, 2, 100)                   # inserts a good fix between the two bad ones
    assert "position_reset_to_gps" not in tr.flag_counts
    assert tr.health()["gps_counts"] == dict(offered=4, applied=2, rejected=2, pending=0)
    assert tr.session_record()["posfix_reject_rate"] == .5


def test_smoother_uses_final_decisions_after_a_late_fix():
    cfg = dict(platform="car", gps={}, stages=dict(smoother="batch"),
               tuning=dict(recover_after=2, recover_after_s=1))
    gps = dict(t=[1., 2., 2.5, 3., 4.], lat=[48, 48.01, 48, 48.01, 48], lon=[2] * 5, alt=[100] * 5)
    imu = still_imu(np.arange(51) / 10)
    ref = nvmt.run(cfg, imu=imu, gps=gps)
    late = nvmt.run(cfg, imu=imu, gps=dict(gps, arrival=[1., 2., 3.5, 3., 4.]))
    np.testing.assert_array_equal(late.time, [1., 2.5, 4.])
    np.testing.assert_array_equal(ref.position_ned, late.position_ned)
    np.testing.assert_array_equal(ref.position_std_m, late.position_std_m)


def test_session_counts_alignment_drops_restarts_and_pending():
    tr = nvmt.Tracker(nvmt.IMU(rate_hz=10), gps=nvmt.GPS(), record=True)
    tr.add_gps(0, 48, 2, 100)                     # superseded during alignment
    tr.add_gps(1, 48, 2, 100)
    for k in range(21):
        tick(tr, k / 10)
    assert tr.add_gps(1, 48, 2, 100) == "gps_duplicate"
    assert tr.add_gps(2, 48, 2, 100, h_acc=5000) == "gps_poor_accuracy"
    assert tr.add_gps(2, np.nan, 2, 100) == "gps_invalid"
    tr.add_gps(3, 48, 2, 100)                     # expires before IMU returns
    tr.add_gps(8, 48, 2, 100)                     # survives the restart
    assert tr.health()["gps_counts"] == dict(offered=7, applied=1, rejected=4, pending=2)
    assert tr.session_record()["posfix_reject_rate"] == pytest.approx(.8)
    for k in range(70, 91):
        tick(tr, k / 10)
    assert tr.flag_counts["restarted_after_imu_gap"] == 1
    assert tr.health()["gps_counts"] == dict(offered=7, applied=2, rejected=5, pending=0)
    assert tr.session_record()["posfix_reject_rate"] == pytest.approx(5 / 7, abs=.002)


def test_outage_and_rejection_have_different_reports():
    cfg = dict(imu={"rate_hz": 10}, gps={}, record=True, platform="car", tuning={"recover_after": 100})
    t = 1_600_000_000. + np.arange(101) / 10
    imu = still_imu(t)
    empty = nvmt.run(cfg, imu=imu).tracker.session_record()
    assert empty["coast_fraction"] == 1 and "posfix_reject_rate" not in empty
    gps = dict(t=t[10::10], lat=[48] + [48.1] * 9, lon=[2] * 10, alt=[100] * 10)
    rec = nvmt.run(cfg, imu=imu, gps=gps).tracker.session_record()
    assert rec["coast_fraction"] == pytest.approx(70 / 101, abs=.002)
    assert rec["posfix_reject_rate"] == .9
    gps["lat"] = [48] * 10
    rec = nvmt.run(cfg, imu=imu, gps=gps).tracker.session_record()
    assert rec["coast_fraction"] == 0 and rec["posfix_reject_rate"] == 0


def raw_epochs(*parts):
    r = {k: np.concatenate([part[k] for part in parts]) for k in parts[0]}
    r["range_rate"][:] = 0.
    return r


def moving_ranges(times, velocity):
    """Constant NED velocity seen by the static satellites in _ranges."""
    from sim.tracker import _ecef_to_ned_rotation, geodetic_to_ecef

    raw = raw_epochs(*(_ranges(t=t) for t in times))
    v = velocity @ _ecef_to_ned_rotation(48, 2)
    los = raw["sat_pos"] - geodetic_to_ecef(48, 2, 100) - (raw["t"] - times[0])[:, None] * v
    raw["pseudorange"] = np.linalg.norm(los, axis=1)
    raw["range_rate"] = -(los @ v) / raw["pseudorange"]
    return raw


@pytest.mark.parametrize("times", [[1., 2., 2.001, 3.], [1.01, 1.03, 1.07, 2., 2.08, 3.]])
def test_tight_filter_updates_between_imu_samples_without_extra_output(times):
    imu = still_imu(np.arange(41) / 10)
    velocity = np.array([20., 0., 0.])
    raw = moving_ranges(times, velocity)
    tr = nvmt.run_tight(nvmt.IMU(), imu, raw)
    native = imu["t"][imu["t"] >= times[0]]
    np.testing.assert_array_equal(tr.time, native)
    np.testing.assert_allclose(tr.position_ned, (native - times[0])[:, None] * velocity, atol=1e-5)
    np.testing.assert_allclose(tr.velocity_ned, np.tile(velocity, (len(native), 1)), atol=1e-5)
    latest = np.asarray(times)[np.searchsorted(times, native, side="right") - 1]
    np.testing.assert_allclose(tr.gps_age_s, native - latest)
    assert tr.tight_diagnostics["epochs_applied"] == len(times)


@pytest.mark.parametrize("method", ["fixed_lag", "batch"])
@pytest.mark.parametrize("third", [2.09999, 2.1])
def test_smoother_propagates_to_fix_and_satellite_times(method, third):
    from sim.tracker import ned_to_geodetic

    imu = still_imu(np.arange(41) / 10)
    times = np.array([1., 2., third, 3.])
    velocity = np.array([20., 0., 0.])
    positions = (times - 1)[:, None] * velocity
    origin = (48, 2, 100)
    lat, lon, alt = ned_to_geodetic(positions, *origin)
    gps = dict(t=times, lat=lat, lon=lon, alt=alt, vel_ned=np.tile(velocity, (4, 1)))
    cfg = dict(gps={}, stages=dict(smoother=method, gap_aid="none"))
    loose = nvmt.run(cfg, imu=imu, gps=gps)

    tight = nvmt.run_tight(nvmt.IMU(), imu, moving_ranges(times, velocity), smoother=method)
    for tr in (loose, tight):
        np.testing.assert_array_equal(tr.time, times)
        np.testing.assert_allclose(tr.position_ned, positions, atol=1e-5)
        np.testing.assert_allclose(tr.velocity_ned, gps["vel_ned"], atol=1e-5)


def test_smoother_reuses_interval_end_reading_for_multiple_fixes():
    imu = still_imu(np.arange(41) / 10)
    imu["accel"][21, 0], imu["gyro"][21, 2] = 2., .8
    t = np.array([1., 2.02, 2.08, 3.])
    gps = dict(t=t, lat=48 + (t - 1) * 20 / 111000, lon=np.full(4, 2.),
               alt=np.full(4, 100.), vel_ned=np.tile([20., 0., 0.], (4, 1)))
    cfg = dict(imu={"rate_hz": 10}, gps={}, stages=dict(smoother="batch", gap_aid="none"))
    # Engine._advance applies the 2.1 s reading throughout (2.0, 2.1].
    explicit = {k: np.concatenate([v[:21], v[[21, 21]], v[21:]]) for k, v in imu.items()}
    explicit["t"][21:23] = t[1:3]
    expected = nvmt.run(cfg, imu=explicit, gps=gps)
    actual = nvmt.run(cfg, imu=imu, gps=gps)
    np.testing.assert_array_equal(actual.time, t)
    for field in ("position_ned", "velocity_ned", "heading_deg", "position_std_m"):
        np.testing.assert_array_equal(getattr(actual, field), getattr(expected, field))


@pytest.mark.parametrize("method", ["none", "fixed_lag", "batch"])
def test_tight_stationary_and_partial_epochs(method):
    def run(perturb):
        sat = raw_epochs(_ranges(t=0), _ranges([0, 1], t=1), _ranges(t=2))
        imu = still_imu(np.arange(61) / 20)
        if perturb == "imu":
            imu["accel"][15:30, 0] += .4
        if perturb == "sat":
            sat["pseudorange"][6] += 2.
        return nvmt.run_tight(nvmt.IMU(), imu, sat, smoother=method)
    tr = run(None)
    assert tr.pass_sensors == {"initialization": ("imu", "sat"),
                               "filter" if method == "none" else "smoother": ("imu", "sat")}
    assert tr.tight_diagnostics["epochs_applied"] == 3
    assert tr.tight_diagnostics["epochs_partial"] == 1
    assert tr.tight_diagnostics["epochs_by_accepted_codes"] == {"2": 1, "6": 1}
    assert tr.tight_diagnostics["longest_run_below_four_accepted"] == 1
    assert tr.tight_diagnostics["heading_observed"] is False
    if method != "none":
        assert tr.heading_std_deg[0] > 100
    for kind in ("sat", "imu"):
        assert np.max(abs(run(kind).position_ned - tr.position_ned)) > 1e-5


@pytest.mark.parametrize("options,accepted", [
    ({}, 12), (dict(tuning={"sequential": False}), 12),
    (dict(tuning={"sequential": True}), 11), (dict(smoother="batch"), 12),
])
def test_tight_satellite_order_and_common_prior(options, accepted):
    imu = still_imu(np.arange(61) / 20)
    raw = raw_epochs(_ranges(), _ranges(t=1), _ranges(t=2))
    # The first code moves the sequential estimate enough to reject the
    # second. Both pass when tested against the same propagated state.
    raw["pseudorange"][6:12] += [25., -25., 10., 0., -3., 3.]
    tr = nvmt.run_tight(nvmt.IMU(), imu, raw, **options)
    assert tr.tight_diagnostics["codes_accepted"] == accepted
    for order in (np.arange(18).reshape(3, 6)[:, ::-1].ravel(),
                  np.random.default_rng(31).permutation(18)):
        permuted = {k: v[order] for k, v in raw.items()}
        other = nvmt.run_tight(nvmt.IMU(), imu, permuted, **options)
        assert other.tight_diagnostics == tr.tight_diagnostics
        for key in ("position_ned", "velocity_ned", "position_std_m"):
            np.testing.assert_array_equal(getattr(other, key), getattr(tr, key))


def test_tight_duplicate_selection_precedes_sorting():
    imu = still_imu(np.arange(41) / 20)
    raw = raw_epochs(_ranges([5, 4, 3, 2, 1, 0, 3, 3]), _ranges(t=1))
    raw["pseudorange"][2] = np.nan
    raw["pseudorange"][7] += 10000.
    cfg = dict(platform="car", stages=dict(fusion="tight"))
    report = nvmt.check(cfg, imu=imu, sat=raw)
    assert report.ok and "sat duplicate" in report.names("warning")
    assert "6 distinct satellites" in str(report)
    tr = nvmt.run(cfg, imu=imu, sat=raw)
    clean = nvmt.run(cfg, imu=imu, sat=raw_epochs(_ranges(), _ranges(t=1)))
    np.testing.assert_array_equal(tr.position_ned, clean.position_ned)
    assert tr.tight_diagnostics == clean.tight_diagnostics


def test_tight_low_support_uses_accepted_codes():
    raw = raw_epochs(_ranges(), _ranges(t=1), _ranges(t=2), _ranges([0, 1], t=3),
                     _ranges(t=4), _ranges(t=5))
    # Accepted after initialization: 3, 0, 2, 6, 1. Only one epoch began partial.
    for stamp, keep in [(1, 3), (2, 0), (5, 1)]:
        raw["pseudorange"][(raw["t"] == stamp) & (raw["sat"] >= keep)] += 10000.
    d = nvmt.run_tight(nvmt.IMU(), still_imu(np.arange(121) / 20), raw).tight_diagnostics
    assert d["initial_codes"] == 6 and d["epochs_partial"] == 1
    assert (d["codes_offered"], d["codes_accepted"], d["codes_rejected"]) == (26, 12, 14)
    assert d["epochs_by_accepted_codes"] == {"0": 1, "1": 1, "2": 1, "3": 1, "6": 1}
    assert d["epochs_below_four_accepted"] == 4 and d["longest_run_below_four_accepted"] == 3


def test_tight_rejected_epochs_do_not_reset_age():
    bad = _ranges(t=2)
    bad["pseudorange"][:] = np.nan
    wild = _ranges(t=3)
    wild["pseudorange"] += 10000
    raw = raw_epochs(_ranges(t=-1), _ranges([1, 2, 3], t=0), _ranges(t=1), bad, wild, _ranges(t=5))
    tr = nvmt.run_tight(nvmt.IMU(), still_imu(np.arange(91) / 20), raw)
    assert tr.pass_sensors == {"initialization": ("imu", "sat"), "filter": ("imu",)}
    assert tr.gps_age_s[-1] == 3.5 and tr.status[-1] == "coasting"
    assert "initial heading unknown" in tr.summary() and "needs an IMU" not in tr.summary()
    assert tr.tight_diagnostics == dict(epochs_before_start=1, epochs_outside_imu=2, epochs_invalid=1,
                                        epochs_partial=0, epochs_rejected=1, epochs_applied=1,
                                        initial_codes=6, codes_offered=6, codes_accepted=0,
                                        codes_rejected=6, epochs_by_accepted_codes={"0": 2},
                                        epochs_below_four_accepted=2, longest_run_below_four_accepted=2,
                                        time_to_first_fix_s=1., tilt_lookahead_s=pytest.approx(.45),
                                        initial_speed_ms=0., heading_observed=False)


def test_tight_initialization_separates_motion_from_tilt_lookahead():
    imu = still_imu(np.arange(21) / 10)
    # The fix falls between two IMU instants. Five samples starting at 0.1
    # establish tilt, so the last input to initialization occurs at 0.5.
    raw = _ranges(t=.04)
    tr = nvmt.run_tight(nvmt.IMU(), imu, raw)
    assert tr.tight_diagnostics["heading_observed"] is True
    assert tr.tight_diagnostics["codes_accepted"] == 0
    assert tr.tight_diagnostics["longest_run_below_four_accepted"] == 0
    assert tr.tight_diagnostics["time_to_first_fix_s"] == pytest.approx(.04)
    assert tr.tight_diagnostics["tilt_lookahead_s"] == pytest.approx(.46)
    assert tr.tight_diagnostics["initial_speed_ms"] == pytest.approx(20)
    raw["range_rate"] *= .001
    slow = nvmt.run_tight(nvmt.IMU(), imu, raw)
    assert slow.tight_diagnostics["heading_observed"] is False
    assert np.max(abs(tr.position_ned - slow.position_ned)) > 30


@pytest.mark.parametrize("east,down,rr_std,platform,observed", [
    (.02, 0., 1e-5, "car", False),                 # overconfident Doppler at rest
    (0., 20., .01, "car", False),                  # pure vertical motion
    (8., 0., .1, "car", True),
    (8., 0., 10., "car", False),                   # speed fails the precision test
    (8., 0., .1, "person", False),                 # course need not be device heading
    (8., 0., .1, {"base": "car", "course_min_ms": 9.}, False),
    (1., 0., .01, {"base": "car", "course_min_ms": .5}, True),
])
def test_tight_heading_needs_resolved_horizontal_motion(east, down, rr_std, platform, observed):
    from sim.tracker import _ecef_to_ned_rotation, geodetic_to_ecef

    raw = _ranges()
    los = (raw["sat_pos"] - geodetic_to_ecef(48, 2, 100)) @ _ecef_to_ned_rotation(48, 2).T
    raw["range_rate"] = -(los @ [0., east, down]) / np.linalg.norm(los, axis=1)
    raw["rr_std"] = np.full(6, rr_std)
    tr = nvmt.run_tight(nvmt.IMU(), still_imu(np.arange(11) / 10), raw, platform=platform)
    assert tr.tight_diagnostics["heading_observed"] is observed
    assert tr.tight_diagnostics["initial_speed_ms"] == pytest.approx(east, abs=1e-7)
    assert tr.heading_deg[0] == pytest.approx(90. if observed else 0., abs=1e-7)
    np.testing.assert_allclose(tr.velocity_ned[0], [0., east, down], atol=1e-7)


@pytest.mark.parametrize("method", ["batch", "fixed_lag"])
def test_tight_unknown_heading_is_about_vertical_even_when_tilted(method):
    imu = still_imu(np.arange(61) / 20)
    imu["accel"][:] = [0, -9.80665, 0]
    tr = nvmt.run_tight(nvmt.IMU(), imu, raw_epochs(_ranges(), _ranges(t=2)), smoother=method)
    assert not tr.tight_diagnostics["heading_observed"]
    assert tr.heading_std_deg[0] > 100


@pytest.mark.parametrize("method", ["batch", "fixed_lag"])
def test_smoothing_cannot_bridge_a_position_reset(method):
    cfg = dict(gps={"position_std_m": 1}, stages=dict(smoother=method, gap_aid="none"))
    gps = dict(t=np.arange(1., 12.), lat=[48] * 2 + [48.01] * 9, lon=[2] * 11)
    with pytest.raises(nvmt.DataError, match=r"GPS position reset at 7.*Split"):
        nvmt.run(cfg, imu=still_imu(np.arange(241) / 20), gps=gps)


@pytest.mark.parametrize("method", ["batch", "fixed_lag"])
def test_late_independent_fix_at_exact_time_of_manual_start(method):
    cfg = dict(gps={}, stages=dict(smoother=method, gap_aid="none"),
               start=dict(lat=48, lon=2, std_m=50), record=True)
    imu = still_imu(np.arange(81) / 20)

    def track(t):
        gps = dict(t=[t, 3], arrival=[1.3, 3], lat=[48.0003, 48.0001], lon=[2, 2])
        return nvmt.run(cfg, imu=imu, gps=gps)

    same, later = track(1.), track(1.00001)
    assert same.tracker.health()["gps_counts"]["applied"] == 2
    np.testing.assert_array_equal(same.time, [1., 3.])
    np.testing.assert_allclose(same.position_ned, later.position_ned[1:], atol=.001)
    assert same.gps_age_s[0] == 0 and np.isnan(later.gps_age_s[0])


@pytest.mark.parametrize("explicit", [False, True])
def test_untimed_fix_is_one_drop_with_or_without_receipt_time(explicit):
    gps = dict(t=[1., np.nan, 3.], lat=[48] * 3, lon=[2] * 3)
    if explicit:
        gps["arrival"] = [1., 2., 3.]
    tr = nvmt.run({"gps": {}, "record": True}, imu=still_imu(np.arange(41) / 10), gps=gps)
    assert tr.flag_counts["gps_invalid"] == 1
    assert tr.tracker.health()["gps_counts"] == dict(offered=3, applied=2, rejected=1, pending=0)


def test_doppler_lever_rate_is_never_silently_disabled():
    from nvmt.tight import make_filter
    args = (nvmt.IMU(), "car", (1, 0, 0))
    opt = dict(include_doppler_lever_rate=True)
    f = make_filter(*args, opt)
    assert f.sequential and f.relinearize_each and f.use_doppler
    for key in ("sequential", "relinearize_each", "use_doppler"):
        with pytest.raises(nvmt.ConfigError, match="include_doppler_lever_rate"):
            make_filter(*args, {**opt, key: False})
    with pytest.raises(nvmt.ConfigError, match="include_doppler_lever_rate"):
        make_filter(*args, opt, "batch")
