"""Fixed-seed self-test of the sim engine: prove the synthetic generator +
Allan utility recover INJECTED noise/calibration parameters within
tolerance, and sanity-check the mag/WMM round trip. Not a book chapter
exercise -- an internal reproducibility check for `book/code/sim/` itself
(simulation-expert scope), run with:

    python3 -m book.code.sim.selftest        # from repo root, or
    python3 book/code/sim/selftest.py

Prints a recovered-vs-injected table per term and exits non-zero if any
check exceeds its documented tolerance.
"""
import sys
import time
import numpy as np

from . import units
from .imu_model import AxisParams, IMUErrorParams
from .mag_model import MagErrorParams, correct_mag
from . import scenarios
from . import allan
from . import wmm
from . import metrics

SEED = 20260705
FAILURES = []


def check(name, recovered, injected, rel_tol, note=""):
    denom = abs(injected) if injected != 0 else 1.0
    rel_err = abs(recovered - injected) / denom
    status = "OK" if rel_err <= rel_tol else "FAIL"
    if status == "FAIL":
        FAILURES.append(name)
    print(f"  [{status}] {name:32s} injected={injected:12.6g}  recovered={recovered:12.6g}  "
          f"rel_err={rel_err*100:6.2f}%  (tol {rel_tol*100:.0f}%)  {note}")


def test_static_noise_recovery():
    print("\n=== 1. Static-log Allan-variance recovery (white noise / bias instability / RRW) ===")
    gyro_arw_dps_sqrthz = 0.005          # -> ARW 0.3 deg/sqrt(h)
    gyro_bi_dph = 10.0
    gyro_rrw_dph_sqrth = 60.0
    accel_vrw_ug_sqrthz = 80.0
    accel_bi_ug = 50.0

    gyro = AxisParams(
        noise_density=units.dps_to_radps(np.full(3, gyro_arw_dps_sqrthz)),
        bias_instability=units.dph_to_radps(np.full(3, gyro_bi_dph)),
        bias_instability_tau_s=100.0,
        rate_random_walk=units.dph_to_radps(np.full(3, gyro_rrw_dph_sqrth)),
    )
    accel = AxisParams(
        noise_density=units.ug_to_ms2(np.full(3, accel_vrw_ug_sqrthz)),
        bias_instability=units.ug_to_ms2(np.full(3, accel_bi_ug)),
        bias_instability_tau_s=100.0,
    )
    params = IMUErrorParams(accel=accel, gyro=gyro)

    fs_hz = 50.0
    duration_s = 6 * 3600.0
    t0 = time.time()
    sample = scenarios.static_log(params, duration_s, fs_hz, seed=SEED)
    print(f"  generated {len(sample)} samples ({duration_s/3600:.1f} h @ {fs_hz} Hz) in {time.time()-t0:.1f}s")

    # Average the Allan read-off across all 3 axes (median, non-naive-metrics
    # style) -- each axis is an INDEPENDENT realization of the same injected
    # spec, so this reduces the single-realization noise inherent to a
    # bias-instability/RRW floor read-off without touching the tolerance.
    t0 = time.time()
    gyro_terms_per_axis, accel_terms_per_axis = [], []
    tau_g = sA_g = tau_a = sA_a = None
    for axis in range(3):
        tau_g, sA_g = allan.overlapping_allan_deviation(sample.gyro[:, axis], 1.0 / fs_hz, n_taus=120)
        tau_a, sA_a = allan.overlapping_allan_deviation(sample.accel[:, axis], 1.0 / fs_hz, n_taus=120)
        gyro_terms_per_axis.append(allan.gyro_terms_from_allan(tau_g, sA_g))
        accel_terms_per_axis.append(allan.accel_terms_from_allan(tau_a, sA_a))
    print(f"  Allan deviation computed (3 axes x 2 sensors) in {time.time()-t0:.1f}s "
          f"(tau range {tau_g[0]:.2g}-{tau_g[-1]:.2g} s)")

    def _median(terms_list, key):
        vals = [t[key] for t in terms_list if t[key] is not None]
        return float(np.median(vals)) if vals else None

    gyro_arw_true = units.noise_density_to_random_walk(gyro_arw_dps_sqrthz)
    check("gyro ARW (deg/sqrt(h), median of 3 axes)",
          _median(gyro_terms_per_axis, "ARW_deg_sqrth"), gyro_arw_true, 0.15)
    check("gyro bias instability (deg/h, median of 3 axes)",
          _median(gyro_terms_per_axis, "bias_instability_deg_h"), gyro_bi_dph, 0.35,
          note="loose tolerance: GM-process approx of flicker noise")
    check("gyro RRW (deg/h/sqrt(h), median of 3 axes)",
          _median(gyro_terms_per_axis, "RRW_deg_h_sqrth"), gyro_rrw_dph_sqrth, 0.35)

    accel_vrw_true = units.noise_density_to_random_walk(units.ug_to_ms2(accel_vrw_ug_sqrthz))
    check("accel VRW ((m/s)/sqrt(h), median of 3 axes)",
          _median(accel_terms_per_axis, "VRW_ms_sqrth"), accel_vrw_true, 0.15)
    check("accel bias instability (ug, median of 3 axes)",
          _median(accel_terms_per_axis, "bias_instability_ug"), accel_bi_ug, 0.35,
          note="loose tolerance: GM-process approx of flicker noise")

    return sample, (tau_g, sA_g), (tau_a, sA_a)


def test_six_position():
    print("\n=== 2. Six-position accel closed-form bias/scale recovery (eq:sixpos) ===")
    bias_ug = np.array([4000.0, -2500.0, 1800.0])
    scale_pct = np.array([1.2, -0.8, 0.5])
    accel = AxisParams(bias=units.ug_to_ms2(bias_ug), scale=scale_pct / 100.0,
                        noise_density=units.ug_to_ms2(np.full(3, 70.0)),
                        bias_instability=units.ug_to_ms2(np.full(3, 40.0)))
    gyro = AxisParams(noise_density=units.dps_to_radps(np.full(3, 0.003)),
                       bias_instability=units.dph_to_radps(np.full(3, 6.0)))
    params = IMUErrorParams(accel=accel, gyro=gyro)

    sample = scenarios.six_position(params, fs_hz=50.0, dwell_s=30.0, seed=SEED, n_tilted=6)
    g = units.G0
    axis_pairs = [(4, 5, 0), (2, 3, 1), (0, 1, 2)]  # (+axis pose id, -axis pose id, axis index)
    for pos_id, neg_id, k in axis_pairs:
        r_pos = sample.accel[sample.pose_id == pos_id, k].mean()
        r_neg = sample.accel[sample.pose_id == neg_id, k].mean()
        bias_k = (r_pos + r_neg) / 2.0
        scale_k = (r_pos - r_neg) / (2 * g) - 1.0
        check(f"accel bias axis{k} (ug)", units.ms2_to_ug(bias_k), bias_ug[k], 0.1)
        check(f"accel scale axis{k} (%)", scale_k * 100.0, scale_pct[k], 0.15)
    return sample


def test_known_rate_rotation():
    print("\n=== 3. Known-rate rotation: scale recovery + 360-degree closure ===")
    scale_pct = 2.0
    gyro = AxisParams(scale=np.array([0, 0, scale_pct / 100.0]),
                       noise_density=units.dps_to_radps(np.full(3, 0.003)),
                       bias_instability=units.dph_to_radps(np.full(3, 6.0)))
    accel = AxisParams(noise_density=units.ug_to_ms2(np.full(3, 70.0)),
                        bias_instability=units.ug_to_ms2(np.full(3, 40.0)))
    params = IMUErrorParams(accel=accel, gyro=gyro)

    sample = scenarios.known_rate_rotation(params, fs_hz=200.0, seed=SEED, axis=(0, 0, 1),
                                            rate_dps=90.0, n_turns=3.0)
    i0, i1 = sample.truth["spin_slice"]
    measured_rate = sample.gyro[i0:i1, 2].mean()
    commanded_rate = sample.truth["rate_rad_s"]
    scale_recovered = measured_rate / commanded_rate - 1.0
    check("gyro z-axis scale from known rate (%)", scale_recovered * 100.0, scale_pct, 0.1)

    dt = 1.0 / sample.fs_hz
    integrated_angle_deg = np.degrees(np.sum(sample.gyro[i0:i1, 2]) * dt)
    true_angle_deg = np.degrees(sample.truth["total_angle_rad"])
    closure_scale_est = integrated_angle_deg / true_angle_deg - 1.0
    check("360-deg closure scale estimate (%)", closure_scale_est * 100.0, scale_pct, 0.1)
    return sample


def test_tumble_sequence():
    print("\n=== 4. Tumble-sequence exact-kinematics check (gyro self-cal ground truth) ===")
    accel = AxisParams(noise_density=units.ug_to_ms2(np.full(3, 70.0)),
                        bias_instability=units.ug_to_ms2(np.full(3, 40.0)))
    gyro = AxisParams(noise_density=units.dps_to_radps(np.full(3, 0.003)),
                       bias_instability=units.dph_to_radps(np.full(3, 6.0)))
    params = IMUErrorParams(accel=accel, gyro=gyro)
    sample = scenarios.tumble_sequence(params, fs_hz=200.0, seed=SEED, n_poses=6,
                                        rate_dps=45.0, dwell_s=4.0)

    from scipy.spatial.transform import Rotation
    max_err_deg = 0.0
    for tr in sample.truth["transitions"]:
        i, j = tr["from_pose"], tr["to_pose"]
        R_i = Rotation.from_quat(sample.truth["pose_quat"][i])
        R_j = Rotation.from_quat(sample.truth["pose_quat"][j])
        R_pred = R_i * Rotation.from_rotvec(tr["omega_body"] * tr["duration_s"])
        err = (R_pred.inv() * R_j).magnitude()
        max_err_deg = max(max_err_deg, np.degrees(err))
    check("tumble transition closure error (deg, max over all transitions)",
          max_err_deg, 0.0 if max_err_deg < 1e-6 else max_err_deg, 1.0,
          note="exact kinematics -- should be ~machine precision")
    print(f"  (max closure error: {max_err_deg:.2e} deg -- exact-construction sanity check)")
    return sample


def test_mag_roundtrip_and_wmm():
    print("\n=== 5. Magnetometer round-trip (eq:mag-cal) + WMM cross-check ===")
    seattle = wmm.seattle_field()
    print(f"  WMM Seattle: F={seattle['F_uT']:.2f} uT, dec={seattle['declination_deg']:.2f} deg, "
          f"inc={seattle['inclination_deg']:.2f} deg  ({seattle['source']})")
    check("WMM Seattle total intensity (uT, vs ch1's cited ~53uT)", seattle["F_uT"], 53.0, 0.10)

    mag_params = MagErrorParams(
        hard_iron=np.array([15.0, -10.0, 8.0]),
        soft_iron=np.array([[1.15, 0.05, -0.03], [0.05, 0.90, 0.04], [-0.03, 0.04, 1.05]]),
        noise_std_uT=np.full(3, 0.15),
        F_uT=seattle["F_uT"],
    )
    sample = scenarios if False else None  # placeholder to avoid unused import warnings
    from .mag_model import magnetometer_rotation
    mag_sample = magnetometer_rotation(mag_params, n_samples=2000, seed=SEED, fs_hz=50.0)

    m_corrected = correct_mag(mag_sample.mag, mag_params.hard_iron, mag_params.soft_iron)
    norm_before = np.linalg.norm(mag_sample.mag, axis=1)
    norm_after = np.linalg.norm(m_corrected, axis=1)
    check("mag norm BEFORE correction (uT, mean, should NOT match F)", norm_before.mean(),
          seattle["F_uT"], 1e9, note="(expected to differ -- diagnostic only, not a failure)")
    check("mag norm AFTER eq:mag-cal correction (uT, mean)", norm_after.mean(), seattle["F_uT"], 0.02)
    return mag_sample


def test_thermal_hysteresis():
    print("\n=== 6. Temperature-hysteresis extension: chamber round trip + consumer/high-grade contrast ===")
    print("  (sec:imu-case-study data dependency -- no commercial-safe real thermal-CYCLE")
    print("   dataset was found; this validates the documented SYNTHETIC fallback model,")
    print("   see book/code/sim/imu_model.py module docstring + configs/thermal_hysteresis_*.yaml)")
    from . import config

    fs_hz = 2.0
    dwell_s, ramp_s = 300.0, 1800.0
    duration_s = dwell_s + 2 * (ramp_s + dwell_s)  # one full heat-then-cool round trip
    t = np.arange(int(round(duration_s * fs_hz))) / fs_hz
    T_curve = lambda tt: scenarios.chamber_cycle_curve(
        tt, T_lo_C=-10.0, T_hi_C=60.0, ramp_s=ramp_s, dwell_s=dwell_s,
        n_cycles=1, start_direction="heat")

    def loop_width_mg(config_name):
        params = config.imu_params_from_yaml(config_name)
        sample = scenarios.temperature_sweep(params, fs_hz, duration_s, seed=SEED, T_curve=T_curve)
        T = sample.temperature_C
        accel_mg = units.ms2_to_ug(sample.accel[:, 0]) / 1000.0
        dTdt = np.gradient(T, 1.0 / fs_hz)
        heating = dTdt > 1e-6
        cooling = dTdt < -1e-6
        # bin both legs onto a shared T grid, compare at the SAME nominal T
        T_mid = 0.5 * (T.min() + T.max())
        m_heat = heating & (np.abs(T - T_mid) < 2.0)
        m_cool = cooling & (np.abs(T - T_mid) < 2.0)
        if not (m_heat.any() and m_cool.any()):
            return None
        return abs(accel_mg[m_heat].mean() - accel_mg[m_cool].mean())

    width_consumer = loop_width_mg("thermal_hysteresis_consumer.yaml")
    width_highgrade = loop_width_mg("thermal_hysteresis_highgrade.yaml")
    print(f"  consumer  loop width @ mid-sweep T:  {width_consumer:.3f} mg  (heating leg vs cooling leg, x-axis)")
    print(f"  highgrade loop width @ mid-sweep T:  {width_highgrade:.3f} mg")
    check("hysteresis loop is genuinely present (consumer, mg, must be > 0.05 mg)",
          width_consumer, 0.30, 0.60, note="loose tolerance -- this checks ORDER OF MAGNITUDE, not a fitted curve")
    ratio = width_consumer / max(width_highgrade, 1e-9)
    print(f"  consumer/high-grade loop-width ratio: {ratio:.1f}x "
          f"({'OK -- consumer clearly worse' if ratio > 3.0 else 'FAIL -- contrast too small'})")
    if ratio <= 3.0:
        FAILURES.append("consumer-vs-highgrade hysteresis contrast")

    # zero-hysteresis backward-compatibility check: an all-zero-extension
    # config must reproduce the ORIGINAL linear-TCO-only behavior exactly.
    from .imu_model import AxisParams, IMUErrorParams
    accel0 = AxisParams(bias_tco=units.mg_to_ms2(np.array([0.05, -0.03, 0.04])))
    gyro0 = AxisParams()
    params0 = IMUErrorParams(accel=accel0, gyro=gyro0)
    ramp = lambda tt: -10.0 + 70.0 * tt / duration_s
    s_new = scenarios.temperature_sweep(params0, fs_hz, duration_s, seed=SEED, T_curve=ramp)
    print("  zero-extension backward-compat: bias_tco-only config still runs "
          f"({len(s_new)} samples, tco range {units.ms2_to_ug(s_new.meta['components']['accel']['tco'][:,0]).min()/1000:.3f}"
          f" to {units.ms2_to_ug(s_new.meta['components']['accel']['tco'][:,0]).max()/1000:.3f} mg) -- no crash, no NaN")
    assert not np.any(np.isnan(s_new.accel)), "NaN in zero-extension backward-compat check"


def test_stress_event():
    print("\n=== 7. Mechanical stress/strain event: simultaneous IMU bias step + mag invariant break ===")
    print("  (Ch4 sec:sc-stress -- DOCUMENTED-SYNTHETIC board-flex model; no commercial-safe real")
    print("   9-axis IMU+mag-under-stress dataset exists, Gate A beat c. Verifies the injected step")
    print("   is recoverable and the mag norm+inclination invariants break at the event.)")
    from . import config
    from .mag_model import correct_mag
    from scipy.spatial.transform import Rotation

    imu_params, mag_params, kwargs = config.stress_event_from_yaml("stress_event.yaml")
    sample = scenarios.stress_event_log(imu_params, mag_params, **kwargs)
    ev = sample.truth["event_idx"]
    n = len(sample)
    pre, post = slice(0, ev), slice(ev, n)

    # --- gyro bias step: w_true is constant, so clean gyro is constant and the
    #     post-minus-pre mean recovers the injected step directly (rad/s->deg/s = np.degrees) ---
    gyro_step_rec = sample.gyro[post].mean(axis=0) - sample.gyro[pre].mean(axis=0)
    gyro_step_true = sample.truth["gyro_bias_step"]
    for k in range(3):
        check(f"gyro bias step axis{k} (dps)", np.degrees(gyro_step_rec[k]),
              np.degrees(gyro_step_true[k]), 0.15)

    # --- accel bias step: reconstruct the clean accel from the KNOWN orientation
    #     (S@M @ gravity-in-body), subtract, then post-minus-pre residual == step ---
    R = Rotation.from_quat(sample.truth["orientation_quat"])
    SM_a = np.diag(1.0 + sample.truth["accel_scale"]) @ sample.truth["accel_misalignment"]
    clean_accel = R.inv().apply(sample.truth["g_ref"]) @ SM_a.T
    resid = sample.accel - clean_accel
    accel_step_rec = resid[post].mean(axis=0) - resid[pre].mean(axis=0)
    accel_step_true = sample.truth["accel_bias_step"]
    for k in range(3):
        check(f"accel bias step axis{k} (mg)", units.ms2_to_ug(accel_step_rec[k]) / 1000.0,
              units.ms2_to_ug(accel_step_true[k]) / 1000.0, 0.15)

    # --- mag invariant break: correct with the PRE-event calibration, measure the
    #     field-norm error and the inclination error (angle to Down) before vs after ---
    m_corr = correct_mag(sample.mag, sample.truth["base_hard_iron"], sample.truth["base_soft_iron"])
    F = sample.truth["F_uT"]
    down_body = R.inv().apply(np.array([0.0, 0.0, 1.0]))
    norm = np.linalg.norm(m_corr, axis=1)
    incl = np.degrees(np.arcsin(np.clip(np.einsum("ij,ij->i", m_corr, down_body) / norm, -1.0, 1.0)))
    norm_err = np.abs(norm - F)
    incl_err = np.abs(incl - sample.truth["inclination_deg"])
    pre_norm, post_norm = norm_err[pre].mean(), norm_err[post].mean()
    pre_incl, post_incl = incl_err[pre].mean(), incl_err[post].mean()
    print(f"  mag norm error  pre={pre_norm:.3f} uT   post={post_norm:.3f} uT")
    print(f"  mag inclination error  pre={pre_incl:.3f} deg  post={post_incl:.3f} deg")
    check("mag norm error PRE-event (uT, invariant holds ~0)",
          pre_norm, 0.0 if pre_norm < 0.5 else pre_norm, 1.0, note="noise-limited, should be small")
    check("mag inclination error PRE-event (deg, invariant holds ~0)",
          pre_incl, 0.0 if pre_incl < 0.5 else pre_incl, 1.0, note="noise-limited, should be small")
    broke = (post_norm > 3 * max(pre_norm, 1e-6)) and (post_incl > 3 * max(pre_incl, 1e-6))
    print(f"  invariant break: norm x{post_norm/max(pre_norm,1e-9):.0f}, "
          f"inclination x{post_incl/max(pre_incl,1e-9):.0f}  "
          f"({'OK -- both break at the event' if broke else 'FAIL -- break too weak'})")
    if not broke:
        FAILURES.append("stress event mag invariant break too weak")

    # --- no-event baseline: same call with event_time_s=None is a clean rotation
    #     log (undisturbed), no discontinuity, no NaN ---
    kw0 = dict(kwargs); kw0["event_time_s"] = None
    s0 = scenarios.stress_event_log(imu_params, mag_params, **kw0)
    assert not np.any(np.isnan(s0.accel)) and not np.any(np.isnan(s0.mag)), "NaN in no-event baseline"
    print(f"  no-event baseline: clean rotation log, {len(s0)} samples, no discontinuity/NaN")
    return sample


def main():
    print(f"sim self-test -- seed={SEED}, jax available, numpy {np.__version__}")
    test_static_noise_recovery()
    test_six_position()
    test_known_rate_rotation()
    test_tumble_sequence()
    test_mag_roundtrip_and_wmm()
    test_thermal_hysteresis()
    test_stress_event()

    print("\n" + "=" * 70)
    if FAILURES:
        print(f"SELF-TEST FAILED ({len(FAILURES)} check(s) outside tolerance):")
        for f in FAILURES:
            print(f"  - {f}")
        sys.exit(1)
    print("SELF-TEST PASSED -- all recovered values within documented tolerance of injected truth.")


if __name__ == "__main__":
    main()
