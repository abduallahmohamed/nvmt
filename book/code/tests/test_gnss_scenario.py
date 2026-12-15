"""Tests for `sim.gnss_scenario` and the `09_scenario_*` caches.

The module's `_selftest` prints the shape of a run. These are the checks that
would fail if the scenario were quietly generating something other than what it
claims, which is the only way a scenario generator can do damage: a filter
scored against a wrong reference looks like a wrong filter.

Five things are worth a discriminating test, and they are the five where a
plausible-looking artifact can still be wrong:

  1. the observables are generated at the ANTENNA, not at the inertial sensor.
     A lever arm that silently does not apply makes the whole of the
     `sec:tc-unified` observability experiment vacuous while every number stays
     believable.
  2. the receiver clock truth obeys the SAME two-state model `eq:tc-clockq`
     gives the estimator. If the generator's process noise differs from the
     filter's, the filter's consistency statistic measures the disagreement
     between two models rather than the filter.
  3. the fault channel corrupts the pseudorange and LEAVES THE DOPPLER ALONE.
     `sec:tc-measurement` makes a mechanistic claim out of that asymmetry, and
     a generator that biased both would make the claim untestable.
  4. the visibility schedule delivers the satellite counts it advertises, and a
     schedule with a hole REFUSES to build rather than dropping epochs.
  5. the observability arms differ in the yaw program and IN NOTHING ELSE, and
     the same-diet guard is not decorative -- it must actually fire.
"""
import copy
import json
from pathlib import Path

import numpy as np
import pytest

from sim import gnss_scenario as gs
from sim.cache import DATA_DIR
from sim.gnss_constellation import (Constellation, anchor_frame,
                                    horizontal_information_geometry,
                                    transmit_geometry)


@pytest.fixture(scope="module")
def drive():
    return gs.build_scenario(gs.load_scenario("tc_urban_drive"))


# ---------------------------------------------------------------------------
# 1. the observables are generated at the antenna
# ---------------------------------------------------------------------------
def test_observables_are_generated_at_the_antenna_not_the_sensor(drive):
    """Recompute one epoch's geometry from the antenna and from the inertial
    sensor. Only the antenna reproduces the cached truth range.

    This is the test that makes the lever arm real. Without it a scenario in
    which `lever_arm_frd_m` is ignored passes everything else in this file.
    """
    cfg = drive.cfg
    const = Constellation(**cfg.constellation)
    anchor_ecef, C_e_n = anchor_frame(cfg.anchor["lat_deg"], cfg.anchor["lon_deg"],
                                      cfg.anchor["h_m"])
    C_n_e = C_e_n.T
    tr = drive.truth
    k = 50                                            # an open-sky epoch
    i = tr["epoch_imu_index"][k]
    sl = drive.epoch_slice(k)
    sats = drive.obs_sat[sl]

    from_antenna = transmit_geometry(
        const, cfg.epoch_s + float(drive.t_gnss_s[k]),
        anchor_ecef + C_n_e @ tr["antenna_pos_ned_m"][i], C_e_n=C_e_n)
    from_sensor = transmit_geometry(
        const, cfg.epoch_s + float(drive.t_gnss_s[k]),
        anchor_ecef + C_n_e @ tr["pos_ned_m"][i], C_e_n=C_e_n)

    assert np.allclose(from_antenna.range_m[sats], drive.obs_range_true_m[sl],
                       atol=1e-6)
    # and the two are genuinely different: the offset is the lever arm projected
    # on each line of sight, which for a 1.8 m arm is decimetres to metres.
    delta = np.abs(from_sensor.range_m[sats] - drive.obs_range_true_m[sl])
    arm = np.linalg.norm(tr["lever_arm_frd_m"])
    assert delta.max() > 0.1 * arm, delta
    assert delta.max() <= arm + 1e-9


def test_antenna_velocity_carries_the_rotational_term(drive):
    """`v_ant = v + C^n_b (omega x l)`. On the straight leg the extra term is
    zero; once the vehicle turns it is not, and its size is |omega| |l|."""
    tr = drive.truth
    extra = tr["antenna_vel_ned_m_s"] - tr["vel_ned_m_s"]
    straight = tr["leg_index"] == 0                   # `open_straight`, no yaw rate
    assert np.abs(extra[straight]).max() < 1e-12
    turning = np.abs(tr["yaw_rate_rad_s"]) > np.radians(1.0)
    assert turning.any()
    l_perp = np.linalg.norm(np.cross(np.array([0.0, 0.0, 1.0]),
                                     tr["lever_arm_frd_m"]))
    expect = np.abs(tr["yaw_rate_rad_s"][turning]) * l_perp
    assert np.allclose(np.linalg.norm(extra[turning], axis=1), expect, atol=1e-9)


# ---------------------------------------------------------------------------
# 2. the clock truth obeys eq:tc-clockq
# ---------------------------------------------------------------------------
def test_clock_process_noise_matches_a_numerical_integration():
    """`eq:tc-clockq` against van Loan integration of the continuous system.

    The continuous model is xdot = [[0,1],[0,0]] x + w with spectral density
    diag(S_b, S_d); its discrete covariance is the integral over dt of
    Phi(s) diag(S_b,S_d) Phi(s)^T. Quadrature is an independent oracle for the
    closed form the chapter prints.
    """
    S_b, S_d = 4.2e-3, 6.7e-3
    for dt in (0.1, 1.0, 5.0):
        s = np.linspace(0.0, dt, 20001)
        # Phi(s) = [[1, s],[0, 1]] acting on the noise injected s seconds before
        q11 = np.trapezoid(S_b + S_d * s ** 2, s)
        q12 = np.trapezoid(S_d * s, s)
        q22 = np.trapezoid(np.full_like(s, S_d), s)
        num = np.array([[q11, q12], [q12, q22]])
        assert np.allclose(gs.clock_process_noise(S_b, S_d, dt), num, rtol=1e-6)


def test_simulated_clock_has_the_covariance_the_model_promises():
    """Statistical, not structural: the increments of the generated clock must
    have the covariance `clock_process_noise` predicts. A generator that used a
    different Q would produce a filter that looks inconsistent for a reason no
    amount of tuning could fix."""
    cfg = gs.load_scenario("tc_urban_drive")
    t = np.arange(20001, dtype=float)                 # 1 s steps
    b, d, (S_b, S_d) = gs.simulate_clock(cfg, t)
    # remove the deterministic propagation: w_k = x_k - F x_{k-1}
    wb = b[1:] - (b[:-1] + d[:-1] * 1.0)
    wd = d[1:] - d[:-1]
    emp = np.cov(np.stack([wb, wd]))
    exp = gs.clock_process_noise(S_b, S_d, 1.0)
    assert np.allclose(emp, exp, rtol=0.12), (emp, exp)


def test_clock_spectral_densities_scale_as_c_squared():
    """The h0/h_-2 conversion carries fractional-frequency units into metres via
    c^2. That factor is the whole reason the clock states are commensurate with
    a range residual (CH9-R6(iv)), so it is worth pinning."""
    S_b, S_d = gs.clock_spectral_densities(1e-19, 1e-21)
    from sim.gnss_constellation import C_LIGHT_M_S as c
    assert S_b == pytest.approx(0.5 * c ** 2 * 1e-19)
    assert S_d == pytest.approx(2 * np.pi ** 2 * c ** 2 * 1e-21)


def test_clock_bias_appears_in_every_pseudorange_at_full_size(drive):
    """A pseudorange is range + clock + noise. Strip the first two and what is
    left must be the configured noise, not a residual clock."""
    resid = np.zeros(len(drive.obs_epoch))
    for k in range(len(drive.t_gnss_s)):
        sl = drive.epoch_slice(k)
        resid[sl] = (drive.obs_pseudorange_m[sl] - drive.obs_range_true_m[sl]
                     - drive.clock_bias_m[k])
    clean = ~drive.obs_is_faulted
    z = resid[clean] / drive.obs_sigma_pr_m[clean]
    assert abs(z.mean()) < 0.1
    assert 0.9 < z.std() < 1.1
    # and the clock is NOT small compared to what we just removed
    assert np.abs(drive.clock_bias_m).min() > 10.0


def test_doppler_is_range_rate_plus_clock_drift(drive):
    resid = np.zeros(len(drive.obs_epoch))
    for k in range(len(drive.t_gnss_s)):
        sl = drive.epoch_slice(k)
        resid[sl] = (drive.obs_doppler_m_s[sl] - drive.obs_range_rate_true_m_s[sl]
                     - drive.clock_drift_m_s[k])
    z = resid / drive.obs_sigma_doppler_m_s
    assert abs(z.mean()) < 0.1
    assert 0.9 < z.std() < 1.1


# ---------------------------------------------------------------------------
# 3. the fault channel
# ---------------------------------------------------------------------------
def test_fault_biases_the_range_and_leaves_the_doppler_alone(drive):
    """`sec:tc-measurement` argues that a reflection corrupts a range far more
    readily than a rate of change, and `sec:tc-integrity` rests on it. The
    generator has to honour that asymmetry or the argument is untestable."""
    f = drive.obs_is_faulted
    assert f.sum() > 0
    cfg = drive.cfg
    bias = cfg.faults[0].bias_m

    pr_resid = np.zeros(len(drive.obs_epoch))
    do_resid = np.zeros(len(drive.obs_epoch))
    for k in range(len(drive.t_gnss_s)):
        sl = drive.epoch_slice(k)
        pr_resid[sl] = (drive.obs_pseudorange_m[sl] - drive.obs_range_true_m[sl]
                        - drive.clock_bias_m[k])
        do_resid[sl] = (drive.obs_doppler_m_s[sl] - drive.obs_range_rate_true_m_s[sl]
                        - drive.clock_drift_m_s[k])

    # the pseudorange residual on faulted rows sits at +bias, within a few sigma
    assert np.abs(pr_resid[f].mean() - bias) < 3 * drive.obs_sigma_pr_m[f].mean()
    # a reflection LENGTHENS the path; the bias is one-signed
    assert bias > 0
    # the Doppler residual on the SAME rows is indistinguishable from the clean ones
    z_f = do_resid[f] / drive.obs_sigma_doppler_m_s[f]
    assert abs(z_f.mean()) < 0.6, "the fault leaked into the Doppler channel"


def test_fault_touches_exactly_one_satellite_inside_exactly_its_window(drive):
    log = drive.truth["faults"]
    assert len(log) == 1
    entry = log[0]
    f = drive.obs_is_faulted
    assert set(np.unique(drive.obs_sat[f]).tolist()) == {entry["sat_index"]}
    t_of_obs = drive.t_gnss_s[drive.obs_epoch]
    assert t_of_obs[f].min() >= entry["t0_s"] - 1e-9
    assert t_of_obs[f].max() < entry["t1_s"]
    # every epoch in the window in which that satellite was used IS faulted
    inside = (t_of_obs >= entry["t0_s"]) & (t_of_obs < entry["t1_s"])
    on_sat = drive.obs_sat == entry["sat_index"]
    assert np.array_equal(f, inside & on_sat)


def test_faulted_satellite_reads_weaker(drive):
    """The C/N0 drop is what makes the fault detectable by the cheap defence as
    well as the statistical one; a fault that did not weaken the signal would
    quietly make elevation/C-N0 weighting look useless."""
    f = drive.obs_is_faulted
    sat = drive.obs_sat[f][0]
    same_sat_elsewhere = (drive.obs_sat == sat) & ~f
    assert same_sat_elsewhere.any()
    # compare at similar elevation by regressing out the elevation model
    cfg = drive.cfg
    z, h = cfg.observables["cn0_zenith_dbhz"], cfg.observables["cn0_horizon_dbhz"]
    model = lambda m: h + (z - h) * np.clip(drive.obs_elev_deg[m], 0, 90) / 90.0
    drop = (drive.obs_cn0_dbhz[same_sat_elsewhere] - model(same_sat_elsewhere)).mean() \
        - (drive.obs_cn0_dbhz[f] - model(f)).mean()
    assert drop == pytest.approx(cfg.faults[0].cn0_drop_db, abs=1.0)


# ---------------------------------------------------------------------------
# 4. the visibility schedule
# ---------------------------------------------------------------------------
def test_visibility_windows_deliver_the_counts_they_advertise(drive):
    cfg = drive.cfg
    for w in cfg.visibility:
        m = (drive.t_gnss_s >= w.t0_s) & (drive.t_gnss_s < w.t1_s)
        n = drive.n_visible[m]
        if w.policy == "outage":
            assert n.max() == 0
        elif w.policy in ("canyon", "keep_n"):
            assert n.max() <= w.n_keep
            assert n.min() >= 1, "a canyon window that empties is an outage in disguise"
        else:
            assert n.min() >= 4


def test_a_visibility_schedule_with_a_hole_refuses_to_build():
    """Non-vacuous: the guard must actually fire. A gap would silently drop
    epochs, which is the defect class this scenario layer must be incapable of."""
    d = gs.sim_config.load_yaml(gs.CONFIG_FILE)
    assert d["scenarios"]["tc_urban_drive"]["visibility"][1]["t0_s"] == 240.0
    cfg = gs.load_scenario("tc_urban_drive")
    cfg.visibility[1].t0_s = 250.0                    # open a 10 s hole
    with pytest.raises(ValueError, match="do not tile"):
        gs._check_visibility_tiles(cfg)


def test_the_canyon_leaves_a_clustered_sky_and_the_open_window_does_not(drive):
    """The point of the canyon policy is not that it removes satellites but that
    the survivors share an azimuth. Horizontal information is the statistic that
    survives below four satellites, where dilution of precision does not."""
    def ratio(mask):
        out = []
        for k in np.flatnonzero(mask):
            sl = drive.epoch_slice(k)
            if sl.stop - sl.start < 2:
                continue
            major, minor, _ = horizontal_information_geometry(drive.obs_los_ned[sl])
            if minor > 0:
                out.append(major / minor)
        return np.median(out)
    canyon = ratio(drive.window_policy == "canyon")
    openn = ratio(drive.window_policy == "all")
    assert canyon > 3 * openn, (canyon, openn)


def test_horizontal_information_names_its_fields_and_its_anisotropy():
    """The return type must make the anisotropy REACHABLE BY NAME.

    A consumer guessed this signature, read the last element as the anisotropy,
    got an azimuth in degrees, and published a number of plausible magnitude that
    reversed the direction of the claim it supported. Nothing caught it except
    that the same quantity existed elsewhere and the two disagreed. A type error
    returning a float is invisible to every gate, so the guard lives in the type.
    """
    from sim.gnss_constellation import HorizontalInformation
    az, el = np.radians([28.0, 34.0]), np.radians([40.0, 55.0])
    u = np.stack([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az),
                  -np.sin(el)], axis=1)
    g = horizontal_information_geometry(u)
    assert isinstance(g, HorizontalInformation)
    major, minor, azim = g                       # unpacking must still work
    assert (major, minor, azim) == (g.major, g.minor, g.azimuth_deg)
    assert g.anisotropy == pytest.approx(g.major / g.minor)
    # the trap: the last element is an ANGLE, never the anisotropy
    assert 0.0 <= g.azimuth_deg < 180.0
    assert g.anisotropy > 100.0 and g.azimuth_deg < 100.0

    # one satellite leaves a direction genuinely unconstrained -> infinity, not a
    # large finite number produced by a 1e-17 eigenvalue
    assert horizontal_information_geometry(u[:1]).anisotropy == np.inf
    assert horizontal_information_geometry(np.zeros((0, 3))).major == 0.0


def test_dilution_of_precision_is_infinite_exactly_when_it_is_undefined(drive):
    """A sentinel that is not flagged is a number waiting to be averaged."""
    assert np.array_equal(np.isfinite(drive.hdop), drive.n_visible >= 4)


# ---------------------------------------------------------------------------
# 5. the observability triple
# ---------------------------------------------------------------------------
def test_observability_arms_share_everything_but_the_yaw_program():
    tri = gs.observability_triple()
    ref = tri["obs_straight"]
    paths = {}
    for name, sc in tri.items():
        assert np.allclose(sc.truth["speed_m_s"], ref.truth["speed_m_s"])
        assert np.array_equal(sc.n_visible, ref.n_visible)
        assert np.array_equal(sc.t_gnss_s, ref.t_gnss_s)
        paths[name] = np.linalg.norm(np.diff(sc.truth["pos_ned_m"], axis=0),
                                     axis=1).sum()
    assert max(paths.values()) - min(paths.values()) < 0.01, paths


def test_the_same_diet_guard_actually_fires(monkeypatch):
    """Non-vacuous. Edit one arm's speed and the triple must refuse to build,
    rather than returning a comparison that measures two things at once."""
    real_load = gs.load_scenario

    def patched(name, path=None, **kw):
        cfg = real_load(name, path, **kw)
        if name == "obs_changing_turn":
            cfg = copy.deepcopy(cfg)
            cfg.legs[0].speed_ms += 1.0
        return cfg

    monkeypatch.setattr(gs, "load_scenario", patched)
    with pytest.raises(ValueError, match="speed profile"):
        gs.observability_triple()


def test_the_three_arms_separate_on_angular_acceleration_and_only_there():
    """The axis the experiment varies must be the axis it claims. Straight and
    constant-turn both have EXACTLY zero angular acceleration; only the third
    arm has any. That is what makes the constant-turn arm a falsifier for the
    `hong2005observability` claim rather than a second copy of the first."""
    tri = gs.observability_triple()
    dt = 1.0 / float(tri["obs_straight"].cfg.receiver["imu_fs_hz"])
    accel = {n: np.abs(np.diff(sc.truth["yaw_rate_rad_s"]) / dt).max()
             for n, sc in tri.items()}
    assert accel["obs_straight"] == 0.0
    assert accel["obs_constant_turn"] == 0.0
    assert accel["obs_changing_turn"] > np.radians(1.0)
    # but the constant-turn arm DOES move the attitude, which is exactly why it
    # is the interesting arm and not a duplicate of the straight one
    span = {n: np.ptp(np.degrees(sc.truth["yaw_rad"])) for n, sc in tri.items()}
    assert span["obs_straight"] == 0.0
    assert span["obs_constant_turn"] > 360.0


def test_the_two_turning_arms_sweep_the_same_total_yaw():
    """Coverage matching, so the turning comparison varies ONE thing.

    A pure oscillation gave the changing-turn arm 129 degrees of yaw against the
    constant arm's 1800, which means the two arms differed in angular
    acceleration AND in how much of the yaw circle the attitude ever visited. A
    difference between them could then be attributed to either, which is the
    same-diet failure one level down from the one `observability_triple` already
    guards. Non-vacuous: this test fails on the pre-2026-07-29 config.
    """
    tri = gs.observability_triple()
    total = {n: np.degrees(sc.truth["yaw_rad"][-1] - sc.truth["yaw_rad"][0])
             for n, sc in tri.items()}
    assert total["obs_straight"] == 0.0
    assert abs(total["obs_constant_turn"] - total["obs_changing_turn"]) < 1.0, total
    assert abs(total["obs_constant_turn"]) > 1000.0, total


def test_yaw_only_motion_leaves_the_vertical_lever_arm_unexcited():
    """Every arm rotates about Down only, so the Down component of `C^n_b l` is
    constant in all three and NO arm can estimate it.

    This is not a gap being papered over. It reproduces the result the chapter
    already cites for odometer calibration -- ordinary driving never produces the
    vertical motion that would reveal a vertical offset -- and it bounds what any
    conclusion from these arms may say: the horizontal two components, never the
    third. Pinning it here stops a future reader reading a flat vertical estimate
    as a filter failure.
    """
    tri = gs.observability_triple()
    for name, sc in tri.items():
        offset = sc.truth["antenna_pos_ned_m"] - sc.truth["pos_ned_m"]
        assert np.ptp(offset[:, 2]) == 0.0, name
        assert offset[0, 2] == pytest.approx(sc.truth["lever_arm_frd_m"][2])


def test_satellite_state_is_published_and_reconstructs_the_geometry(drive):
    """Cody's ephemeris-class input. It must be consistent with the line of
    sight and the true range WITHOUT anyone consulting a truth array, which is
    the entire reason it exists."""
    assert drive.obs_sat_pos_ned_m.shape == (len(drive.obs_epoch), 3)
    assert drive.obs_sat_vel_ned_m_s.shape == (len(drive.obs_epoch), 3)
    tr = drive.truth
    for k in (10, 300, 550):
        sl = drive.epoch_slice(k)
        if sl.stop <= sl.start:
            continue
        i = tr["epoch_imu_index"][k]
        d = drive.obs_sat_pos_ned_m[sl] - tr["antenna_pos_ned_m"][i]
        rng = np.linalg.norm(d, axis=1)
        assert np.allclose(rng, drive.obs_range_true_m[sl], rtol=1e-9)
        assert np.allclose(d / rng[:, None], drive.obs_los_ned[sl], atol=1e-9)
    # a satellite is ~20 000 km up: the Down component must be strongly negative
    assert drive.obs_sat_pos_ned_m[:, 2].max() < -1e6


def test_lever_arm_in_the_navigation_frame_is_constant_only_without_rotation():
    """The mechanism `sec:tc-unified` describes, as data: while the attitude
    holds still a lever-arm error is indistinguishable from a position error,
    because `C^n_b l` does not move."""
    tri = gs.observability_triple()
    for name, sc in tri.items():
        offset = sc.truth["antenna_pos_ned_m"] - sc.truth["pos_ned_m"]
        span = np.ptp(offset, axis=0).max()
        if name == "obs_straight":
            assert span < 1e-12
        else:
            assert span > 1.0


# ---------------------------------------------------------------------------
# determinism and stream independence
# ---------------------------------------------------------------------------
def test_two_builds_of_one_config_are_bit_identical():
    a = gs.build_scenario(gs.load_scenario("obs_straight"))
    b = gs.build_scenario(gs.load_scenario("obs_straight"))
    for name in ("obs_pseudorange_m", "obs_doppler_m_s", "obs_cn0_dbhz",
                 "clock_bias_m", "gyro_rad_s", "accel_m_s2"):
        assert np.array_equal(getattr(a, name), getattr(b, name)), name


def test_changing_the_fault_does_not_reshuffle_the_other_noise_channels():
    """Sub-streams exist so that a change to one part of a scenario does not
    silently move every other number in it. Without this, a re-published cache
    looks like a new experiment."""
    cfg = gs.load_scenario("tc_urban_drive")
    base = gs.build_scenario(cfg)
    cfg2 = gs.load_scenario("tc_urban_drive")
    cfg2.faults[0].bias_m += 25.0
    other = gs.build_scenario(cfg2)
    assert np.array_equal(base.clock_bias_m, other.clock_bias_m)
    assert np.array_equal(base.gyro_rad_s, other.gyro_rad_s)
    assert np.array_equal(base.accel_m_s2, other.accel_m_s2)
    clean = ~base.obs_is_faulted
    assert np.array_equal(base.obs_pseudorange_m[clean],
                          other.obs_pseudorange_m[clean])


def test_trajectory_position_is_consistent_with_its_own_velocity():
    cfg = gs.load_scenario("tc_urban_drive")
    coarse = gs.build_trajectory(cfg)
    fine = gs.build_trajectory(cfg, fs_hz=float(cfg.receiver["imu_fs_hz"]) * 10)
    err = np.linalg.norm(fine["pos_ned_m"][::10] - coarse["pos_ned_m"], axis=1)
    assert err.max() < 1e-3, err.max()


def test_specific_force_matches_the_book_sign_convention():
    """A level, still platform reads (0, 0, -g) in Forward-Right-Down. Getting
    this backwards is the sign trap Ch1 names, and it would make every filter
    built on this scenario wrong in a way that still looks like a filter bug."""
    cfg = gs.load_scenario("obs_straight")
    cfg.legs[0].speed_ms = 0.0
    cfg.legs[0].speed_end_ms = 0.0
    traj = gs.build_trajectory(cfg)
    assert np.allclose(traj["f_body_m_s2"], np.array([0.0, 0.0, -9.80665]), atol=1e-9)


# ---------------------------------------------------------------------------
# the published caches
# ---------------------------------------------------------------------------
CACHES = ("09_scenario_drive", "09_scenario_observability")


@pytest.mark.parametrize("name", CACHES)
def test_cache_records_its_span_and_definitions(name):
    p = DATA_DIR / f"{name}.npz"
    if not p.exists():
        pytest.skip(f"{name} not built")
    z = np.load(p, allow_pickle=True)
    span = str(z["span"])
    assert "SYNTHETIC" in span
    assert len(span) > 80, "a span names a population, not a duration"
    defs = json.loads(str(z["definitions"]))
    assert "kind" in defs and "synthetic" in defs["kind"].lower()


@pytest.mark.parametrize("name", CACHES)
def test_sidecar_declares_synthetic_and_carries_its_headline_numbers(name):
    p = DATA_DIR / f"{name}.prov.json"
    if not p.exists():
        pytest.skip(f"{name} sidecar not built")
    prov = json.loads(p.read_text())
    assert prov["data_source"]["kind"] == "synthetic"
    assert prov["data_source"]["measured_inputs"] == "none"
    assert prov["script"] == "book/code/09_scenario.py"
    hn = prov["headline_numbers"]
    assert len(hn) >= 6
    # every headline key names its statistic or its units, so a number cannot be
    # quoted downstream without its definition travelling with it
    tokens = ("_m", "_s", "_deg", "_p50", "_p90", "_max", "_min", "_epochs",
              "_ratio", "_dbhz", "_h", "n_", "_count", "_spread")
    bad = [k for k in hn if not any(t in k for t in tokens)]
    assert not bad, bad


def test_drive_sidecar_conditions_its_satellite_counts():
    """UNSTATED CONDITIONING (playbook §12): a satellite count from a
    24-satellite single-constellation idealization is not a satellite count a
    reader can carry to their own receiver, and the cache has to say so."""
    p = DATA_DIR / "09_scenario_drive.prov.json"
    if not p.exists():
        pytest.skip("not built")
    prov = json.loads(p.read_text())
    n_vis = prov["definitions"]["n_visible"]
    assert "idealized" in n_vis
    assert "multi-constellation" in n_vis


def test_drive_cache_agrees_with_a_fresh_build(drive):
    """The cache is the published copy of exactly this scenario. If a parameter
    moves and the cache is not refreshed, this fails instead of a chapter
    quoting a number that no longer exists."""
    p = DATA_DIR / "09_scenario_drive.npz"
    if not p.exists():
        pytest.skip("not built")
    z = np.load(p, allow_pickle=True)
    assert int(z["n_epochs"]) == len(drive.t_gnss_s)
    assert int(z["n_observations"]) == len(drive.obs_epoch)
    assert np.allclose(z["obs_pseudorange_m"], drive.obs_pseudorange_m)
    assert np.allclose(z["clock_bias_m"], drive.clock_bias_m)


def test_measurement_noise_grows_toward_the_horizon(drive):
    """A low satellite drags its signal through more atmosphere and more
    multipath, so its pseudorange sigma must be LARGER than a high satellite's.

    This is a blind spot every other test in this file shares, by construction:
    they standardise residuals as resid/sigma, and a residual drawn with sigma
    gives z ~ N(0, 1) for ANY sigma(elevation) -- including one that runs
    backwards. An inverted weighting therefore passes every consistency check
    here while telling a filter to trust precisely the measurements a receiver
    should distrust. Only a direct assertion on the shape of sigma(elevation)
    catches it.
    """
    clean = ~drive.obs_is_faulted
    e = drive.obs_elev_deg[clean]
    s = drive.obs_sigma_pr_m[clean]
    assert np.ptp(e) > 30.0, "need a spread of elevations to test the weighting"
    assert np.corrcoef(e, s)[0, 1] < -0.5, np.corrcoef(e, s)[0, 1]

    low, high = s[e < 25.0], s[e > 55.0]
    if low.size > 5 and high.size > 5:
        assert low.mean() > 1.5 * high.mean(), (low.mean(), high.mean())

    # the Doppler weighting must not run the other way either
    sd = drive.obs_sigma_doppler_m_s[clean]
    if np.ptp(sd) > 0:
        assert np.corrcoef(e, sd)[0, 1] < 0.0
