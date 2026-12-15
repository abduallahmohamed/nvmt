"""Scenario builders: turn (truth trajectory + IMUErrorParams) into an
IMUSample via `imu_model.apply_measurement_model`. Every function returns
the injected ground truth in `IMUSample.truth` so a chapter script can
report recovered-vs-injected error, per the book's non-naive-metrics /
reproducibility convention.

Covers the four modes CH1's CODE-REQUESTs need:
  - static_log            : long stationary log for Allan-variance analysis.
  - six_position          : 6-face (+ tilted) static poses for accel cal.
  - known_rate_rotation   : rate-table-style known-rate spin for gyro cal
                             (+ closed-loop 360-degree integration check).
  - tumble_sequence       : random static poses linked by KNOWN constant-rate
                             transitions, for gyro accel-aided self-calibration.
  - temperature_sweep     : wraps any of the above with a T(t) curve driving
                             the TCO terms in imu_model.

Ch4 (advanced signal conditioning) adds one more:
  - stress_event_log      : a DOCUMENTED-SYNTHETIC mid-log mechanical-stress
                             ("board-flex") event -- a simultaneous step in
                             accel bias, gyro bias, mag hard-iron AND soft-iron,
                             the last breaking the norm+inclination invariants
                             (Ch2 signature) as a stress FAILURE mode. No
                             commercial-safe real IMU+mag-under-stress dataset
                             exists (Gate A beat c); this is a clearly-labeled
                             synthetic fallback, disclosed in every downstream
                             caption/prov.json.
"""
from typing import Callable, Optional, Sequence
import numpy as np

from . import units
from .imu_model import IMUErrorParams, apply_measurement_model
from .mag_model import MagErrorParams, apply_mag_model
from .schema import IMUSample
from .rotations import constant_rate_transition, orientation_at, random_orientations, random_unit_vectors

G_REF_DEFAULT = np.array([0.0, 0.0, units.G0])  # world-frame gravity REACTION vector: a
                                                 # level, still device reads [0,0,g] on its
                                                 # vertical axis (Ch1 sec:imu-assessment).


def _truth_dict(params: IMUErrorParams) -> dict:
    return {
        "accel_bias": params.accel.bias.copy(),
        "accel_scale": params.accel.scale.copy(),
        "accel_misalignment": params.accel.misalignment.copy(),
        "accel_noise_density": params.accel.noise_density.copy(),
        "accel_bias_instability": params.accel.bias_instability.copy(),
        "accel_rate_random_walk": params.accel.rate_random_walk.copy(),
        "accel_vrw": units.noise_density_to_random_walk(params.accel.noise_density),
        "gyro_bias": params.gyro.bias.copy(),
        "gyro_scale": params.gyro.scale.copy(),
        "gyro_misalignment": params.gyro.misalignment.copy(),
        "gyro_noise_density": params.gyro.noise_density.copy(),
        "gyro_bias_instability": params.gyro.bias_instability.copy(),
        "gyro_rate_random_walk": params.gyro.rate_random_walk.copy(),
        "gyro_arw": units.noise_density_to_random_walk(params.gyro.noise_density),
        "g_sensitivity": params.g_sensitivity.copy(),
    }


def static_log(params: IMUErrorParams, duration_s: float, fs_hz: float, seed: int,
               g_ref: Optional[np.ndarray] = None,
               T_series: Optional[np.ndarray] = None) -> IMUSample:
    """Long stationary log, device level (z-axis up) unless `g_ref` given.
    Primary generator for Allan-variance validation (fixed seed)."""
    g_ref = G_REF_DEFAULT if g_ref is None else np.asarray(g_ref, dtype=float)
    n = int(round(duration_s * fs_hz))
    t = np.arange(n) / fs_hz
    f_true = np.tile(g_ref, (n, 1))
    w_true = np.zeros((n, 3))
    accel, gyro, comps = apply_measurement_model(f_true, w_true, params, fs_hz, seed, T_series)
    return IMUSample(
        t=t, accel=accel, gyro=gyro, temperature_C=T_series, fs_hz=fs_hz,
        static_mask=np.ones(n, dtype=bool), pose_id=np.zeros(n, dtype=int),
        truth=_truth_dict(params), meta={"scenario": "static_log", "components": comps},
    )


def six_position(params: IMUErrorParams, fs_hz: float, dwell_s: float = 20.0,
                  seed: int = 0, n_tilted: int = 6) -> IMUSample:
    """6 axis-aligned static poses (+x,-x,+y,-y,+z,-z) + `n_tilted` random
    tilted static poses, each held `dwell_s`. True rate is 0 throughout;
    true specific force is the pose's gravity projection -- exactly
    eq:sixpos's r_k^+ / r_k^- setup, generalized with tilted poses for the
    full eq:accel-cal-lsq misalignment fit."""
    g = units.G0
    axis_poses = [
        np.array([0, 0, g]), np.array([0, 0, -g]),
        np.array([0, g, 0]), np.array([0, -g, 0]),
        np.array([g, 0, 0]), np.array([-g, 0, 0]),
    ]
    tilted = list(random_unit_vectors(n_tilted, seed + 777) * g) if n_tilted > 0 else []
    poses = axis_poses + tilted

    n_per = int(round(dwell_s * fs_hz))
    n_total = n_per * len(poses)
    t = np.arange(n_total) / fs_hz
    f_true = np.repeat(np.stack(poses), n_per, axis=0)
    w_true = np.zeros((n_total, 3))
    pose_id = np.repeat(np.arange(len(poses)), n_per)

    accel, gyro, comps = apply_measurement_model(f_true, w_true, params, fs_hz, seed)
    truth = _truth_dict(params)
    truth["pose_f_true"] = np.stack(poses)
    truth["n_axis_poses"] = 6
    truth["n_tilted_poses"] = n_tilted
    return IMUSample(
        t=t, accel=accel, gyro=gyro, fs_hz=fs_hz,
        static_mask=np.ones(n_total, dtype=bool), pose_id=pose_id,
        truth=truth, meta={"scenario": "six_position", "components": comps},
    )


def known_rate_rotation(params: IMUErrorParams, fs_hz: float, seed: int = 0,
                         axis: Sequence[float] = (0.0, 0.0, 1.0), rate_dps: float = 60.0,
                         n_turns: float = 3.0, static_before_s: float = 5.0,
                         static_after_s: float = 5.0,
                         g_ref: Optional[np.ndarray] = None) -> IMUSample:
    """Rate-table-style scenario: static, then a constant KNOWN body rate
    `rate_dps` about `axis` for `n_turns` full turns, then static again.
    Enables both (a) scale/misalignment-from-known-rate and (b) the
    360-degree closed-loop integration check described in sec:gyro-manual-cal.
    """
    g_ref = G_REF_DEFAULT if g_ref is None else np.asarray(g_ref, dtype=float)
    axis = np.asarray(axis, dtype=float); axis = axis / np.linalg.norm(axis)
    rate = units.dps_to_radps(rate_dps)
    total_angle = n_turns * 2 * np.pi
    duration = total_angle / rate

    n_before = int(round(static_before_s * fs_hz))
    n_spin = int(round(duration * fs_hz))
    n_after = int(round(static_after_s * fs_hz))
    n = n_before + n_spin + n_after
    t = np.arange(n) / fs_hz

    from scipy.spatial.transform import Rotation
    t_spin = np.arange(n_spin) / fs_hz
    R_spin = Rotation.from_rotvec(np.outer(t_spin, axis * rate))
    f_spin = R_spin.inv().apply(g_ref)

    f_true = np.vstack([
        np.tile(g_ref, (n_before, 1)),
        f_spin,
        np.tile(f_spin[-1] if n_spin > 0 else g_ref, (n_after, 1)),
    ])
    w_true = np.vstack([
        np.zeros((n_before, 3)),
        np.tile(axis * rate, (n_spin, 1)),
        np.zeros((n_after, 3)),
    ])
    static_mask = np.concatenate([
        np.ones(n_before, dtype=bool), np.zeros(n_spin, dtype=bool), np.ones(n_after, dtype=bool),
    ])

    accel, gyro, comps = apply_measurement_model(f_true, w_true, params, fs_hz, seed)
    truth = _truth_dict(params)
    truth.update({
        "axis": axis, "rate_dps": rate_dps, "rate_rad_s": rate,
        "n_turns": n_turns, "total_angle_rad": total_angle, "duration_s": duration,
        "spin_slice": (n_before, n_before + n_spin),
    })
    return IMUSample(
        t=t, accel=accel, gyro=gyro, fs_hz=fs_hz, static_mask=static_mask,
        truth=truth, meta={"scenario": "known_rate_rotation", "components": comps},
    )


def tumble_sequence(params: IMUErrorParams, fs_hz: float, seed: int = 0, n_poses: int = 8,
                     rate_dps: float = 45.0, dwell_s: float = 8.0,
                     g_ref: Optional[np.ndarray] = None) -> IMUSample:
    """Random static poses linked by EXACT constant-body-rate transitions.
    Ground truth for gyro accelerometer-aided self-calibration
    (sec:gyro-manual-cal): between two static poses the true rotation is
    known exactly (`truth['transitions']`), so a self-cal fit's recovered
    scale/misalignment/bias can be checked against truth without a rate
    table. Also usable as a richer accel multi-position dataset."""
    g_ref = G_REF_DEFAULT if g_ref is None else np.asarray(g_ref, dtype=float)
    rate = units.dps_to_radps(rate_dps)
    R_poses = random_orientations(n_poses, seed + 42)

    f_list, w_list, pose_id_list, static_list = [], [], [], []
    n_dwell = int(round(dwell_s * fs_hz))
    transitions = []
    for i in range(n_poses):
        R_i = R_poses[i]
        f_pose = R_i.inv().apply(g_ref)
        f_list.append(np.tile(f_pose, (n_dwell, 1)))
        w_list.append(np.zeros((n_dwell, 3)))
        pose_id_list.append(np.full(n_dwell, i))
        static_list.append(np.ones(n_dwell, dtype=bool))

        if i < n_poses - 1:
            R_ip1 = R_poses[i + 1]
            omega_body, duration = constant_rate_transition(R_i, R_ip1, rate)
            n_trans = max(int(round(duration * fs_hz)), 1) if duration > 0 else 0
            if n_trans > 0:
                t_trans = np.arange(n_trans) / fs_hz
                R_t = orientation_at(R_i, omega_body, t_trans)
                f_trans = R_t.inv().apply(g_ref)
                f_list.append(f_trans)
                w_list.append(np.tile(omega_body, (n_trans, 1)))
                pose_id_list.append(np.full(n_trans, -1))
                static_list.append(np.zeros(n_trans, dtype=bool))
            transitions.append({
                "from_pose": i, "to_pose": i + 1, "omega_body": omega_body,
                "duration_s": duration, "n_samples": n_trans,
            })

    f_true = np.concatenate(f_list, axis=0)
    w_true = np.concatenate(w_list, axis=0)
    pose_id = np.concatenate(pose_id_list, axis=0)
    static_mask = np.concatenate(static_list, axis=0)
    n = f_true.shape[0]
    t = np.arange(n) / fs_hz

    accel, gyro, comps = apply_measurement_model(f_true, w_true, params, fs_hz, seed)
    truth = _truth_dict(params)
    truth["pose_quat"] = R_poses.as_quat()  # (n_poses,4), scalar-last (scipy convention)
    truth["pose_f_true"] = R_poses.inv().apply(g_ref)
    truth["transitions"] = transitions
    return IMUSample(
        t=t, accel=accel, gyro=gyro, fs_hz=fs_hz, static_mask=static_mask, pose_id=pose_id,
        truth=truth, meta={"scenario": "tumble_sequence", "components": comps},
    )


def warmup_curve(t: np.ndarray, T_start_C: float = 20.0, T_end_C: float = 45.0,
                  tau_s: float = 120.0) -> np.ndarray:
    """Default thermal warm-up curve: exponential approach from T_start to
    T_end with time constant tau_s (self-heating transient, sec:imu-thermal)."""
    return T_end_C + (T_start_C - T_end_C) * np.exp(-np.asarray(t) / tau_s)


def chamber_cycle_curve(t: np.ndarray, T_lo_C: float = -10.0, T_hi_C: float = 60.0,
                         ramp_s: float = 1800.0, dwell_s: float = 300.0,
                         n_cycles: int = 1, start_direction: str = "heat") -> np.ndarray:
    """Piecewise-linear thermal-CHAMBER profile: dwell at the start
    temperature, ramp to one extreme, dwell, ramp to the other extreme,
    dwell, repeated `n_cycles` full round trips. Produces a genuine
    heating-leg + cooling-leg round trip (sec:imu-case-study
    sec:case-study-sweep), so binning bias-vs-measured-T separately by
    np.gradient(T)-sign reveals a hysteresis loop if the underlying
    `IMUErrorParams` carries `bias_hysteresis`/`thermal_die_lag_tau_s`
    (see `imu_model.py` module docstring). The dwell-ramp-dwell sawtooth
    SHAPE mirrors real thermal-cycling test protocols (e.g. the -40/+85 C,
    10-minute-ramp/20-minute-dwell profile in the NASA NEPP COTS-MEMS-
    accelerometer thermal-cycling study, Ghaffarian et al., found during
    the commercial-safe dataset search for this figure -- see
    agent-system/memory/simulation-expert.md); the loop AMPLITUDE itself is
    a documented synthetic model, not measured from any real device.

    start_direction: "heat" starts at T_lo_C and ramps up first; "cool"
    starts at T_hi_C and ramps down first.
    """
    t = np.asarray(t, dtype=float)
    if start_direction not in ("heat", "cool"):
        raise ValueError("start_direction must be 'heat' or 'cool'")
    first, second = (T_lo_C, T_hi_C) if start_direction == "heat" else (T_hi_C, T_lo_C)

    bp_times = [0.0]
    bp_temps = [first]
    cursor = dwell_s
    bp_times.append(cursor); bp_temps.append(first)
    cur_target = second
    for _ in range(2 * n_cycles):
        cursor += ramp_s
        bp_times.append(cursor); bp_temps.append(cur_target)
        cursor += dwell_s
        bp_times.append(cursor); bp_temps.append(cur_target)
        cur_target = first if cur_target == second else second

    return np.interp(t, bp_times, bp_temps)


def temperature_sweep(params: IMUErrorParams, fs_hz: float, duration_s: float, seed: int = 0,
                       T_curve: Optional[Callable[[np.ndarray], np.ndarray]] = None,
                       g_ref: Optional[np.ndarray] = None) -> IMUSample:
    """Static log with a temperature profile T(t) driving the TCO terms in
    `params` (sec:accel-manual-cal 'why one calibration is not enough',
    sec:gyro-errors Temperature paragraph). Default T_curve = `warmup_curve`.
    """
    n = int(round(duration_s * fs_hz))
    t = np.arange(n) / fs_hz
    T_curve = T_curve or warmup_curve
    T_series = T_curve(t)
    sample = static_log(params, duration_s, fs_hz, seed, g_ref=g_ref, T_series=T_series)
    sample.meta["scenario"] = "temperature_sweep"
    sample.truth["T_ref_C"] = params.T_ref_C
    return sample


def stress_event_log(imu_params: IMUErrorParams, mag_params: MagErrorParams, *,
                      duration_s: float, fs_hz: float, seed: int,
                      event_time_s: Optional[float],
                      accel_bias_step: Sequence[float] = (0.0, 0.0, 0.0),
                      gyro_bias_step: Sequence[float] = (0.0, 0.0, 0.0),
                      mag_hard_iron_step: Sequence[float] = (0.0, 0.0, 0.0),
                      mag_soft_iron_delta: Optional[np.ndarray] = None,
                      rate_dps: float = 18.0, axis: Sequence[float] = (1.0, 1.0, 1.0),
                      F_uT: Optional[float] = None,
                      inclination_deg: float = 68.0, declination_deg: float = 0.0,
                      g_ref: Optional[np.ndarray] = None) -> IMUSample:
    """DOCUMENTED-SYNTHETIC mechanical board-flex / stress-strain event
    (Ch4 sec:sc-stress, "data collection gone wrong").

    The device rotates slowly about a fixed tilted `axis` at `rate_dps` so the
    geomagnetic field sweeps the body axes (making the field-norm + inclination
    invariants checkable across orientation) and the IMU sees genuine
    orientation change. At `event_time_s` a mechanical stress hits and steps,
    SIMULTANEOUSLY and permanently from that sample on:
      - the accelerometer bias  (+`accel_bias_step`, m/s^2),
      - the gyroscope bias       (+`gyro_bias_step`, rad/s),
      - the magnetometer hard-iron (+`mag_hard_iron_step`, uT),
      - the magnetometer soft-iron (+`mag_soft_iron_delta`, 3x3).
    The soft-iron step TILTS the field, so correcting with the pre-event
    calibration breaks the INCLINATION invariant even where the norm is roughly
    preserved -- the Ch2 broken-invariant signature (agent-system/memory/
    _shared.md), here recast as a stress FAILURE mode rather than a mis-cal.

    !!! SYNTHETIC, NOT MEASURED. No commercial-safe REAL dataset of a 9-axis
    IMU+magnetometer under controlled mechanical stress/strain exists (dataset
    hunt: agent-system/memory/simulation-expert.md 2026-07-14, Gate A beat c);
    only vendor PCB-stress app-notes (TDK AN-000393, ST TN1383) and a gyro-
    quadrature stress-compensation patent describe the mechanism. Step
    magnitudes are ORDER-OF-MAGNITUDE, literature-grounded (accel zero-g offset
    & gyro zero-rate-offset shift under board/mount stress; magnetostriction /
    ferrous-stress hard-iron shift), NOT datasheet values. Every figure/number
    built from this MUST disclose "synthetic (documented model, not measured)"
    in its caption + .prov.json (Maestro figure-provenance ruling, 2026-07-05).

    All step args are SI (m/s^2, rad/s, uT); `config.stress_event_from_yaml`
    converts them from mg/dps/uT in `configs/stress_event.yaml`. Passing
    `event_time_s=None` (or all-zero steps) yields a clean rotation log with no
    discontinuity -- the undisturbed baseline. The `truth` dict carries the
    event (time, index, every step magnitude), the per-sample
    `orientation_quat`, the world field, and the PRE-event calibration, so a
    downstream script can reconstruct the clean signal, recover the injected
    step, and show the invariant break. This function adds NO fields to any
    shared dataclass, so every existing scenario/figure is bit-identical.
    """
    g_ref = G_REF_DEFAULT if g_ref is None else np.asarray(g_ref, dtype=float)
    axis = np.asarray(axis, dtype=float); axis = axis / np.linalg.norm(axis)
    accel_bias_step = np.asarray(accel_bias_step, dtype=float)
    gyro_bias_step = np.asarray(gyro_bias_step, dtype=float)
    mag_hard_iron_step = np.asarray(mag_hard_iron_step, dtype=float)
    soft_delta = (np.zeros((3, 3)) if mag_soft_iron_delta is None
                  else np.asarray(mag_soft_iron_delta, dtype=float))

    F = float(mag_params.F_uT if F_uT is None else F_uT)
    incl, decl = np.radians(inclination_deg), np.radians(declination_deg)
    # world field in the SAME frame as g_ref (Down = +z, book NED): North, East, Down.
    m_world = F * np.array([np.cos(incl) * np.cos(decl),
                            np.cos(incl) * np.sin(decl), np.sin(incl)])

    n = int(round(duration_s * fs_hz))
    t = np.arange(n) / fs_hz
    rate = units.dps_to_radps(rate_dps)

    from scipy.spatial.transform import Rotation
    R = Rotation.from_rotvec(np.outer(t, axis * rate))
    f_true = R.inv().apply(g_ref)               # gravity reaction in body axes
    w_true = np.tile(axis * rate, (n, 1))       # constant known body rate
    m_E_body = R.inv().apply(m_world)           # Earth field in body axes

    accel, gyro, comps = apply_measurement_model(f_true, w_true, imu_params, fs_hz, seed)
    m_tilde, mag_comps = apply_mag_model(m_E_body, mag_params, seed + 7)
    accel, gyro, m_tilde = accel.copy(), gyro.copy(), m_tilde.copy()

    if event_time_s is not None:
        ev = int(round(event_time_s * fs_hz))
        ev = max(0, min(ev, n))
        accel[ev:] += accel_bias_step
        gyro[ev:] += gyro_bias_step
        # a step in the APPLIED soft+hard iron == an additive delta on the raw mag
        m_tilde[ev:] += m_E_body[ev:] @ soft_delta.T + mag_hard_iron_step
    else:
        ev = None

    disclosure = "synthetic (documented board-flex/stress model, not measured)"
    truth = _truth_dict(imu_params)
    truth.update({
        "event_time_s": event_time_s, "event_idx": ev,
        "accel_bias_step": accel_bias_step, "gyro_bias_step": gyro_bias_step,
        "mag_hard_iron_step": mag_hard_iron_step, "mag_soft_iron_delta": soft_delta,
        "F_uT": F, "inclination_deg": inclination_deg, "declination_deg": declination_deg,
        "m_world": m_world, "g_ref": g_ref.copy(),
        "orientation_quat": R.as_quat(), "w_true_const": axis * rate,
        "base_hard_iron": np.asarray(mag_params.hard_iron, dtype=float).copy(),
        "base_soft_iron": np.asarray(mag_params.soft_iron, dtype=float).copy(),
        "synthetic": True, "disclosure": disclosure,
    })
    return IMUSample(
        t=t, accel=accel, gyro=gyro, mag=m_tilde, fs_hz=fs_hz,
        static_mask=np.zeros(n, dtype=bool), pose_id=np.full(n, -1, dtype=int),
        truth=truth,
        meta={"scenario": "stress_event_log", "synthetic": True, "disclosure": disclosure,
              "components": {"accel": comps["accel"], "gyro": comps["gyro"], "mag": mag_comps}},
    )


def low_freq_accel_disturbance(*, duration_s: float, fs_hz: float, seed: int,
                               tilt_amp_deg: float = 8.0, tilt_freq_hz: float = 0.05,
                               disturb_amp_ms2: float = 0.0, disturb_freq_hz: float = 0.2,
                               disturb_axis: int = 0, accel_noise_ms2: float = 0.02,
                               g_ref: Optional[np.ndarray] = None) -> IMUSample:
    """DOCUMENTED-SYNTHETIC slow-tilt log with a near-gravity-band specific-force
    disturbance injected on one horizontal axis (Ch4 sec:sc-recovery-limits).

    The device rolls slowly about its body-x axis, roll angle
    ``phi(t) = tilt_amp_deg * sin(2*pi*tilt_freq_hz*t)``. Because the tilt is slow, the
    TRUE gravity direction in the body frame -- the attitude reference an accel-only
    tilt estimate reads off the specific force -- is itself a LOW-FREQUENCY signal,
    concentrated near DC. A spurious low-frequency specific force
    ``d(t) = disturb_amp_ms2 * sin(2*pi*disturb_freq_hz*t)`` added on horizontal axis
    ``disturb_axis`` therefore lands in the SAME band as that reference. No linear
    filter can separate the two: a high-pass sharp enough to remove the disturbance
    also strips the gravity reference it shares a band with. That inseparability is
    the recovery LIMIT the section teaches -- it is demonstrated here, not overclaimed.

    Everything is analytic + a small white-noise floor (fixed ``seed`` via
    ``numpy.random.default_rng``); the sensor bias/Allan machinery is deliberately
    left out so the disturbance-vs-reference band overlap is the ONLY effect on show.
    ``disturb_amp_ms2 = 0.0`` (the default) yields the clean, undisturbed baseline.

    !!! SYNTHETIC, NOT MEASURED. The injected disturbance IS the point (its truth is
    known exactly), so no real dataset applies; disclose "synthetic (documented model,
    not measured)" in every downstream caption + .prov.json (Maestro provenance ruling).

    ``truth`` carries the per-sample true gravity-reaction direction
    (``grav_dir_true``, unit), the roll angle (``tilt_angle_rad``), the injected
    disturbance series (``disturbance_ms2``) and its axis/frequency/amplitude, so a
    script can score any recovery pipeline against the exact injected quantities.
    """
    g_ref = G_REF_DEFAULT if g_ref is None else np.asarray(g_ref, dtype=float)
    from scipy.spatial.transform import Rotation

    n = int(round(duration_s * fs_hz))
    t = np.arange(n) / fs_hz
    phi = np.radians(tilt_amp_deg) * np.sin(2 * np.pi * tilt_freq_hz * t)
    R = Rotation.from_euler("x", phi)                 # slow roll about body-x
    f_true = R.inv().apply(g_ref)                     # gravity reaction in body axes (n,3)

    disturbance = np.zeros((n, 3))
    disturbance[:, int(disturb_axis)] = disturb_amp_ms2 * np.sin(2 * np.pi * disturb_freq_hz * t)

    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, accel_noise_ms2, size=(n, 3))
    accel = f_true + disturbance + noise
    gyro = np.zeros((n, 3))                           # rate irrelevant to the accel demo
    gyro[:, 0] = np.gradient(phi, 1.0 / fs_hz)        # the true roll rate, for completeness

    grav_dir_true = f_true / np.linalg.norm(f_true, axis=1, keepdims=True)
    disclosure = "synthetic (documented low-frequency-disturbance model, not measured)"
    truth = {
        "grav_dir_true": grav_dir_true, "tilt_angle_rad": phi,
        "f_true": f_true, "disturbance_ms2": disturbance,
        "disturb_axis": int(disturb_axis), "disturb_freq_hz": float(disturb_freq_hz),
        "disturb_amp_ms2": float(disturb_amp_ms2), "tilt_freq_hz": float(tilt_freq_hz),
        "tilt_amp_deg": float(tilt_amp_deg), "accel_noise_ms2": float(accel_noise_ms2),
        "g_ref": g_ref.copy(), "synthetic": True, "disclosure": disclosure,
    }
    return IMUSample(
        t=t, accel=accel, gyro=gyro, fs_hz=fs_hz,
        static_mask=np.zeros(n, dtype=bool), pose_id=np.full(n, -1, dtype=int),
        truth=truth,
        meta={"scenario": "low_freq_accel_disturbance", "synthetic": True,
              "disclosure": disclosure},
    )
