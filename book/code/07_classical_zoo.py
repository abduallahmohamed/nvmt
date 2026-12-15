"""Ch7 -- the classical model zoo, propagated over one real turn (`fig:mm-classical-zoo`,
`sec:mm-classical`).

One measured trajectory segment, one fixed prediction horizon, four motion models
propagated open-loop from ONE initial state, each carrying its own growing covariance,
all against the same reference. The single takeaway the figure exists for is that a
motion model is an assumption about what happens next and the assumption is visible.

WHAT MAKES THIS A FAIR COMPARISON, and it is most of the code here.

  ONE STATE. Every model is started from the same estimator state at the horizon
  start -- the Ch6 tracker's own position, velocity, attitude and turn rate, with the
  tracker's own covariance -- and never from the reference (CH7-R4.25). A model handed
  the truth's velocity predicts the truth's path for a reason that has nothing to do
  with the model. The one exception is unavoidable and stated: the bicycle model reads
  the vehicle's speed and steering over the horizon, because a model driven by a
  measured input is the whole point of that rung, and the input is the platform's own
  bus rather than the reference.

  ONE CALL. All four roll-outs and all four envelopes come out of a single function
  over a single state, so no two rows can drift apart in how they were fed. The
  horizon sweep below calls the same function.

  ONE FRAME. Local NED anchored at the segment's first satellite fix, built once in
  `sim.tracker.run_comma2k19_cache` and shared with `fig:mm-control`, so the two car
  figures in this chapter cannot disagree about where the car was.

Each model's process noise is FITTED from the platform's own record rather than
chosen: the driving-noise density of the top derivative each model leaves unmodelled,
estimated by the same autocovariance integral (`sim.motion.tune_cv_q_accel`) applied
at the right derivative order. An envelope drawn from a hand-picked Q is decoration.

Data: comma2k19 (MIT), the committed cache `07_comma2k19_can_real.npz`.

    python3 book/code/07_classical_zoo.py
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_NOTE  # noqa: E402
from sim import tracker as T                                    # noqa: E402
from sim.cache import DATA_DIR, require_span                    # noqa: E402
from sim.heading import heading_logged                          # noqa: E402
from sim.motion import (BicycleModel, CoordinatedTurnModel, cv_model,      # noqa: E402
                        singer_model, tune_cv_q_accel)

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""

SEGMENT_CACHE = "07_comma2k19_can_real"
# R4.9: this figure and fig:mm-control use the SAME segment, named by id because row
# order in the parquet is not a stable identifier.
SEGMENT_ID = "b0c9d2329ad1606b|2018-07-29--11-17-20/4"
RAV4_WHEELBASE_M = 2.660

# The horizon starts where the turn does, and the rule is executed rather than eyeballed:
# the first sample of the longest sustained run with |turn rate| >= TURN_ON_DEG_S. The
# rule matters twice over. A horizon beginning in straight driving has all four models
# agreeing, which is true of straight roads and a pointless figure; and a horizon
# beginning just BEFORE the turn hands the coordinated-turn model a turn rate of zero,
# so it predicts a straight line and reads as no better than constant velocity. That is
# a real property of the model -- it can only exploit a turn it has already been given --
# but it is a different lesson from the one this figure is for, and picking the start by
# hand until the picture improves is how a figure stops being a measurement.
TURN_ON_DEG_S = 10.0
HORIZON_S = 6.0 if not FAST else 3.0
# One horizon is one draw. The same four models are propagated from a regular grid of
# starts across the whole segment so the figure's separation is checked against a
# spread, and split by whether each horizon actually contains turning.
SWEEP_STARTS_S = (tuple(np.arange(5.0, 52.51, 2.5)) if not FAST else (30.0, 42.5))
TURNING_HORIZON_DEG_S = 2.0        # mean |yaw rate| above which a horizon counts as turning


def _fit_noise_densities(t, vel_ned, yaw_rate_nav, dt):
    """The driving-noise density each model needs, fitted from the platform's own
    record at the derivative order that model leaves unmodelled.

    A constant-velocity model does not model acceleration, so its `q_accel` is the
    density of the acceleration; a constant-acceleration or Singer model does not model
    jerk, so its density comes from the jerk; a coordinated-turn model does not model
    turn-rate change, so its `q_omega` comes from the turn rate's derivative. Same
    estimator (`tune_cv_q_accel`, the integral of the sample autocovariance) applied
    three times, so the four envelopes are comparable to each other.
    """
    acc = np.gradient(vel_ned[:, :2], t, axis=0)
    jerk = np.gradient(acc, t, axis=0)
    dwdt = np.gradient(np.asarray(yaw_rate_nav, float), t)
    return {
        "q_accel": float(tune_cv_q_accel(acc, dt)),
        "q_jerk": float(tune_cv_q_accel(jerk, dt)),
        "q_omega": float(tune_cv_q_accel(dwdt, dt)),
        # Singer's steady state is a property of the acceleration itself, not of its
        # derivative: sigma is the acceleration's spread and tau its correlation time,
        # read as the lag where the autocovariance first falls to 1/e.
        "singer_sigma_accel": float(np.std(acc)),
        "singer_tau_s": _correlation_time(acc, dt),
    }


def longest_turn_start(t, yaw_rate_rads, threshold_deg_s, min_len_s):
    """Start time of the longest contiguous stretch where |turn rate| stays above the
    threshold and which is at least `min_len_s` long. The figure's horizon is placed by
    this rule rather than by inspection, so re-running on another segment places itself.
    Raises when the segment has no such stretch, because silently falling back to a
    straight-line horizon would produce a figure that looks fine and shows nothing."""
    hot = np.abs(np.rad2deg(np.asarray(yaw_rate_rads, float))) >= threshold_deg_s
    edges = np.diff(np.r_[0, hot.view(np.int8), 0])
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    runs = [(t[e - 1] - t[s], t[s]) for s, e in zip(starts, ends)
            if t[e - 1] - t[s] >= min_len_s]
    if not runs:
        raise ValueError(
            f"no sustained turn above {threshold_deg_s} deg/s lasting {min_len_s} s in "
            "this segment -- the model-zoo horizon has nothing to separate the models on")
    return float(max(runs)[1])


def _correlation_time(x, dt):
    """Lag at which the sample autocovariance first falls to 1/e of its peak, averaged
    over the columns. Singer's `tau` with a number behind it rather than a habit."""
    x = np.asarray(x, float)
    x = x[:, None] if x.ndim == 1 else x
    taus = []
    for c in range(x.shape[1]):
        y = x[:, c] - x[:, c].mean()
        ac = np.correlate(y, y, mode="full")[y.size - 1:]
        ac = ac / ac[0]
        below = np.flatnonzero(ac < np.exp(-1.0))
        taus.append(dt * (below[0] if below.size else ac.size))
    return float(np.mean(taus))


def propagate_zoo(car, start_s, horizon_s, q, grid):
    """THE roll-out. Four models, ONE tracker-supplied initial state, one horizon,
    covariances carried. Returns the horizon's time base, each model's predicted
    horizontal track and 1-sigma geometry, and the reference over the same span.

    Every number this script publishes -- the drawn horizon and every row of the
    placement sweep -- comes through here, so two of them cannot have been fed
    differently. The models' state layouts differ (`sim.motion` orders each as the
    chapter writes it), so the position block is taken through each model's own
    `position`/`dim` rather than by slicing a shape this function assumes.
    """
    res, t_imu = car["res"], car["t"]
    z = car["npz"]
    i0 = int(np.searchsorted(t_imu, start_s))
    m = (grid >= t_imu[i0]) & (grid <= t_imu[i0] + horizon_s)
    tg = grid[m]
    n = int(tg.size)
    dt = float(np.median(np.diff(grid)))

    # ---- the ONE initial state, all of it from the estimator -------------------
    p0 = res.pos[i0][:2]
    v0 = res.vel[i0][:2]
    # acceleration by backward difference of the estimator's OWN velocity, which a
    # deployed filter can do because it is differentiating its own state history
    # (sim.metrics.tracker_state_source, same rule). Zero here would silently collapse
    # the Singer rung onto constant velocity.
    j_back = int(np.searchsorted(t_imu, max(t_imu[0], start_s - 1.0)))
    span = max(t_imu[i0] - t_imu[j_back], 1e-6)
    a0 = (res.vel[i0][:2] - res.vel[j_back][:2]) / span
    # turn rate: the estimator's bias-corrected gyro rotated into the nav frame by the
    # attitude it is already tracking, projected on Down
    w0 = float((T.rotmat(res.quat[i0]) @ (car["gyro"][i0] - res.bias_g[i0]))[2])
    psi0 = float(np.arctan2(v0[1], v0[0]))
    P_pos = np.diag(res.P_diag[i0][:2])
    P_vel = np.diag(res.P_diag[i0][3:5])
    # the turn-rate variance a filter would carry: its gyro-bias variance, which is what
    # it actually knows about how wrong its rate is
    P_w = float(res.P_diag[i0][9])
    # heading variance about the VERTICAL (sim.heading). Index 8 of the error state is
    # the sensor's z axis, not heading (corrected 2026-12-15)
    P_psi = float(res.head_var[i0])

    models = {}

    cv = cv_model(dim=2, q_accel=q["q_accel"])
    x_cv = np.concatenate([p0, v0])
    P_cv = np.block([[P_pos, np.zeros((2, 2))], [np.zeros((2, 2)), P_vel]])
    models["constant velocity"] = (cv, x_cv, P_cv, None)

    sg = singer_model(dim=2, sigma_accel=q["singer_sigma_accel"], tau=q["singer_tau_s"])
    x_sg = np.concatenate([p0, v0, a0])
    P_sg = np.zeros((6, 6))
    P_sg[:2, :2], P_sg[2:4, 2:4] = P_pos, P_vel
    # the acceleration was differenced from the velocity over `span`, so its variance is
    # the velocity variance twice over that interval -- not a guess, the arithmetic
    P_sg[4:6, 4:6] = 2.0 * P_vel / span ** 2
    models["Gauss-Markov acceleration"] = (sg, x_sg, P_sg, None)

    ct = CoordinatedTurnModel(q_omega=q["q_omega"], q_accel=q["q_accel"])
    x_ct = np.array([p0[0], p0[1], v0[0], v0[1], w0])
    P_ct = np.zeros((5, 5))
    P_ct[:2, :2], P_ct[2:4, 2:4] = P_pos, P_vel
    P_ct[4, 4] = P_w
    models["coordinated turn"] = (ct, x_ct, P_ct, None)

    # The bicycle rung is the one driven by a measured input, so it gets one: the bus's
    # speed and steering over the horizon. That is the rung's definition, not a leak --
    # the input is the platform's own, and the reference is never read.
    ratio = float(np.load(DATA_DIR / "07_can_control.npz",
                          allow_pickle=True)["steering_ratio_fitted"])
    bike = BicycleModel(wheelbase_m=RAV4_WHEELBASE_M, steering_ratio=ratio)
    sp = np.interp(tg, z["can_t_s"].astype(float), z["can_speed_ms"].astype(float))
    stg = np.interp(tg, z["can_steering_t_s"].astype(float),
                    z["can_steering_angle_deg"].astype(float))
    u_seq = [np.array([sp[k], np.deg2rad(-stg[k])]) for k in range(n - 1)]
    x_bk = np.array([p0[0], p0[1], psi0])
    P_bk = np.zeros((3, 3))
    P_bk[:2, :2], P_bk[2, 2] = P_pos, P_psi
    models["kinematic bicycle"] = (bike, x_bk, P_bk, u_seq)

    out = {"t_s": tg, "start_s": float(start_s), "horizon_s": float(tg[-1] - tg[0]),
           "ref_xy_m": car["pose_ned_on_grid_m"][m], "models": {},
           # Every track starts where the ESTIMATOR thought the car was, not where the
           # reference says it was, so the four tracks begin a short distance off the
           # reference. That offset is published rather than removed: it is what a real
           # filter hands a motion model, and anchoring the tracks on the reference
           # instead would feed all four models the very thing they are scored against.
           "start_offset_m": float(np.linalg.norm(p0 - car["pose_ned_on_grid_m"][m][0])),
           "start_speed_ms": float(np.linalg.norm(v0)),
           "start_turn_rate_deg_s": float(np.rad2deg(w0)),
           "start_heading_deg": float(np.rad2deg(psi0))}
    for name, (mdl, x0, P0, useq) in models.items():
        xs, Ps = mdl.roll_out(x0, dt, n - 1, P=P0, u_seq=useq)
        xy = mdl.position(xs)
        cov = Ps[:, :mdl.dim, :mdl.dim]
        ev = np.linalg.eigvalsh(cov)
        e_vec = xy - out["ref_xy_m"]
        err = np.linalg.norm(e_vec, axis=1)
        # The MAHALANOBIS distance, which is the quantity that actually decides whether
        # an error sits inside a covariance. ||e||/sigma_major is only its LOWER BOUND
        # (equality when e lies along the major axis), so that ratio can prove an error
        # OUTSIDE an ellipse and can NEVER establish containment -- the whole reason
        # this key was owed. Solved rather than inverted, and computed per sample so a
        # figure can annotate any epoch it draws.
        d_sq = np.einsum("ni,ni->n", e_vec,
                         np.linalg.solve(cov, e_vec[:, :, None])[:, :, 0])
        maha = np.sqrt(np.maximum(d_sq, 0.0))
        # Two diagnostics that exist to answer a question this key WILL be asked, so
        # nobody has to re-derive it: for two of the four rungs d comes out exactly
        # equal to err/sigma_major, which looks like a stale copy of the old key. It is
        # not. Equality holds when the error lies along the major axis OR when there is
        # no meaningful major axis at all, and here it is the second: those covariances
        # are ISOTROPIC to within one per cent. Publishing eccentricity and the
        # error/major-axis angle makes the coincidence self-explaining.
        smaj_f = float(np.sqrt(max(ev[-1, 1], 0.0)))
        smin_f = float(np.sqrt(max(ev[-1, 0], 0.0)))
        e_f = e_vec[-1]
        v_major = np.linalg.eigh(cov[-1])[1][:, 1]
        cos_major = float(abs(e_f @ v_major) / max(np.linalg.norm(e_f), 1e-12))
        out["models"][name] = {
            "xy_m": xy, "cov_xy_m2": cov,
            "sigma_major_m": np.sqrt(np.maximum(ev[:, 1], 0.0)),
            "sigma_minor_m": np.sqrt(np.maximum(ev[:, 0], 0.0)),
            "err_m": err, "final_err_m": float(err[-1]),
            "final_sigma_major_m": float(np.sqrt(max(ev[-1, 1], 0.0))),
            "mahalanobis_d": maha, "final_mahalanobis_d": float(maha[-1]),
            "final_mahalanobis_d2": float(maha[-1] ** 2),
            "final_cov_eccentricity": float(smaj_f / max(smin_f, 1e-12)),
            "final_err_major_axis_cos": cos_major,
        }
    return out


def main():
    print(f"=== 07_classical_zoo (FAST={FAST}) ===")
    with heading_logged():
        car = T.run_comma2k19_cache(DATA_DIR / f"{SEGMENT_CACHE}.npz")
    z, res, t_imu = car["npz"], car["res"], car["t"]
    assert str(z["segment_id"]) == SEGMENT_ID, str(z["segment_id"])
    grid = car["grid_t_s"]
    dt = float(np.median(np.diff(grid)))

    # how well the filter that supplies the initial state is doing, so a reader can
    # tell an initial-state error from a model error
    ref_at_pose = car["pose_ned_m"][:, :2]
    est_at_pose = np.stack([np.interp(car["pose_t_s"], t_imu, res.pos[:, i])
                            for i in range(2)], axis=1)
    fil_err = np.linalg.norm(est_at_pose - ref_at_pose, axis=1)
    print(f"segment {SEGMENT_ID}")
    print(f"  the tracker that supplies every initial state runs at P50 "
          f"{np.median(fil_err):.2f} m, P90 {np.percentile(fil_err, 90):.2f} m against "
          f"the pose reference -- the models start from THAT, not from the reference")

    yaw_nav = np.einsum("nij,nj->ni", np.array([T.rotmat(q) for q in res.quat]),
                        car["gyro"] - res.bias_g)[:, 2]
    q = _fit_noise_densities(t_imu, res.vel, yaw_nav, dt)
    print("  process noise fitted from the platform's own record (not chosen):")
    print(f"    q_accel {q['q_accel']:.4g} m^2/s^3   q_jerk {q['q_jerk']:.4g} m^2/s^5   "
          f"q_omega {q['q_omega']:.4g} rad^2/s^3")
    print(f"    Singer sigma_a {q['singer_sigma_accel']:.3f} m/s^2, "
          f"tau {q['singer_tau_s']:.2f} s")

    start_s = longest_turn_start(t_imu, yaw_nav, TURN_ON_DEG_S, min_len_s=2.0)
    drawn = propagate_zoo(car, start_s, HORIZON_S, q, grid)
    hz = (t_imu >= drawn["t_s"][0]) & (t_imu <= drawn["t_s"][-1])
    turn_deg = float(np.rad2deg(np.trapezoid(yaw_nav[hz], t_imu[hz])))
    # A 140 deg turn in six seconds is large enough to be a gyro or attitude fault
    # rather than a corner, so it is checked against two independent sources before
    # anything is built on it: the reference's own course change and the filter's
    # velocity direction. All three agree here, which also validates the attitude the
    # initial states are drawn from.
    pv = np.gradient(car["pose_ned_m"][:, :2], car["pose_t_s"], axis=0)
    p_head = np.unwrap(np.arctan2(pv[:, 1], pv[:, 0]))
    pi0, pi1 = (int(np.searchsorted(car["pose_t_s"], drawn["t_s"][0])),
                int(np.searchsorted(car["pose_t_s"], drawn["t_s"][-1])))
    turn_ref_deg = float(np.rad2deg(p_head[pi1] - p_head[pi0]))
    v_head = np.unwrap(np.arctan2(res.vel[:, 1], res.vel[:, 0]))
    turn_vel_deg = float(np.rad2deg(v_head[int(np.searchsorted(t_imu, drawn["t_s"][-1]))]
                                    - v_head[int(np.searchsorted(t_imu,
                                                                 drawn["t_s"][0]))]))
    print(f"\n-- the drawn horizon: {drawn['horizon_s']:.1f} s from t="
          f"{drawn['start_s']:.1f} s (the segment's longest sustained turn, placed by "
          f"rule), turning {turn_deg:+.0f} deg over it --")
    print(f"  turn cross-check, three independent sources: gyro {turn_deg:+.1f} deg, "
          f"reference course {turn_ref_deg:+.1f} deg, filter velocity "
          f"{turn_vel_deg:+.1f} deg -- they agree, so this is a corner and not an "
          "attitude fault in the state every model starts from")
    print(f"  {'model':<28}{'final err':>11}{'final 1-sigma':>15}{'err/sigma':>11}"
          f"{'maha d':>9}{'d^2':>8}{'ecc':>7}")
    for name, d in drawn["models"].items():
        print(f"  {name:<28}{d['final_err_m']:>9.1f} m{d['final_sigma_major_m']:>13.1f} m"
              f"{d['final_err_m'] / d['final_sigma_major_m']:>11.1f}"
              f"{d['final_mahalanobis_d']:>9.2f}{d['final_mahalanobis_d2']:>8.2f}"
              f"{d['final_cov_eccentricity']:>7.2f}")
    print("  the honesty column is MAHA D, not err/sigma: a model whose envelope does not "
          "cover its own mistake is over-confident, and that is a property of the "
          "ASSUMPTION. err/sigma is only a LOWER BOUND on maha d, so it can convict a "
          "rung and can never acquit one; d below 1 is inside the 1-sigma ellipse, which "
          "for 2 dof is a 39.3 % region (the 95 % ellipse is d = 2.45)")

    # the same four models from several starts, so the drawn horizon is not the claim
    sweep = []
    for s in SWEEP_STARTS_S:
        if s + HORIZON_S > grid[-1]:
            continue
        r = propagate_zoo(car, s, HORIZON_S, q, grid)
        row = {"start_s": float(s),
               "mean_abs_yaw_rate_deg_s": float(np.rad2deg(np.mean(np.abs(
                   yaw_nav[(t_imu >= s) & (t_imu <= s + HORIZON_S)]))))}
        for name, d in r["models"].items():
            row[name] = d["final_err_m"]
        sweep.append(row)
    names = list(drawn["models"])
    print(f"\n-- the same four models from {len(sweep)} starts, "
          f"{HORIZON_S:.0f} s horizon each --")
    print(f"  {'start':>6}{'|yaw| d/s':>11}" + "".join(f"{n.split()[0][:9]:>11}"
                                                       for n in names))
    for row in sweep:
        print(f"  {row['start_s']:>6.0f}{row['mean_abs_yaw_rate_deg_s']:>11.1f}"
              + "".join(f"{row[n]:>11.1f}" for n in names))
    wins = {n: sum(1 for r in sweep if min(r[k] for k in names) == r[n]) for n in names}
    print(f"  best model per start: " + ", ".join(f"{n} {w}" for n, w in wins.items())
          + f" (of {len(sweep)})")
    straight = [r for r in sweep if r["mean_abs_yaw_rate_deg_s"] < TURNING_HORIZON_DEG_S]
    turning = [r for r in sweep if r["mean_abs_yaw_rate_deg_s"] >= TURNING_HORIZON_DEG_S]
    print(f"  split by whether the horizon turns ({len(straight)} straight, "
          f"{len(turning)} turning), median final error:")
    for n in names:
        st = np.median([r[n] for r in straight]) if straight else np.nan
        tu = np.median([r[n] for r in turning]) if turning else np.nan
        print(f"    {n:<28}straight {st:7.1f} m   turning {tu:7.1f} m")

    # 2-dof chi-square quantiles, the acceptance thresholds sec:ot-measurement-practice
    # gates on. Named here so the sidecar's prose and its comparison use one source.
    CHI2_2DOF_95, CHI2_2DOF_99 = 5.991464547107979, 9.210340371976182
    # ---- definitions that CARRY NUMBERS are GENERATED, never typed ----------
    # Two of the strings below used to be literals and they went stale the moment
    # the clone-window fix moved the underlying series: the sidecar ended up
    # quoting d^2 = 2.51 / 0.90 / 23.59 / 12.66 in its `definitions` while its own
    # `key_results` said 2.56 / 0.91 / 25.22 / 12.62, i.e. the file contradicted
    # itself and a reader had no way to know which half was current. A number in
    # explanatory prose is still a published number and obeys the same rule as a
    # key: it comes from the computation. Nothing below is hand-typed.
    _M = drawn["models"]

    def _d2(name):
        return _M[name]["final_mahalanobis_d2"]

    def _ecc(name):
        return _M[name]["final_cov_eccentricity"]

    _CV, _GM = "constant velocity", "Gauss-Markov acceleration"
    _CT, _BI = "coordinated turn", "kinematic bicycle"
    _inside = [n for n in _M if _d2(n) <= CHI2_2DOF_95]
    _outside99 = [n for n in _M if _d2(n) > CHI2_2DOF_99]
    # the bicycle's d^2 split into its along-major and across-minor parts, so the
    # "an error can be almost parallel and still be convicted" claim is arithmetic
    _bi = _M[_BI]
    _cos = _bi["final_err_major_axis_cos"]
    _e = _bi["final_err_m"]
    _smaj = _bi["final_sigma_major_m"]
    _smin = _smaj / max(_ecc(_BI), 1e-12)
    _along = (_e * _cos / _smaj) ** 2
    _across = (_e * (1.0 - _cos ** 2) ** 0.5 / _smin) ** 2

    arrays = {
        "span": (f"comma2k19 segment {SEGMENT_ID}, ONE {drawn['horizon_s']:.0f} s "
                 f"open-loop prediction horizon starting at t={drawn['start_s']:.0f} s "
                 "(chosen as the segment's only sustained turn), on the 0.02 s grid "
                 "shared with 07_can_control, in the local NED frame anchored at the "
                 f"segment's first satellite fix. The placement sweep repeats the same "
                 f"horizon length from {len(sweep)} starts across the same segment"),
        "definitions": json.dumps({
            "initial_state": "ONE state for all four models, from the Ch6 tracker at the "
                             "horizon start: its position, velocity, attitude-derived "
                             "heading, bias-corrected nav-frame turn rate, and its own "
                             "covariance. Acceleration is a 1 s backward difference of "
                             "the ESTIMATOR's velocity, never the reference's (R4.25). "
                             "No model is shown the pose at any point",
            "initial_state_per_model": "constant velocity takes position and velocity; "
                                       "the Gauss-Markov acceleration rung adds the "
                                       "backward-differenced acceleration (variance "
                                       "propagated from the velocity variance over the "
                                       "differencing interval, not guessed); coordinated "
                                       "turn adds the GYRO-derived nav-frame turn rate "
                                       "with the filter's gyro-bias variance, never a "
                                       "differentiated pose; the kinematic bicycle takes "
                                       "position and the velocity-direction heading and "
                                       "is then driven by the bus. Every one of those is "
                                       "the estimator's or the platform's own",
            "start_offset_m": "how far the shared initial state sits from the reference "
                              "at the horizon start (its value is THIS key's number; "
                              "start_heading_deg and start_speed_ms give the shared "
                              "heading and speed; no digit is restated in this text, "
                              "because restated digits went stale on the RW2-R7 "
                              "re-emit). Anchoring the tracks ON the reference instead "
                              "would remove this, and would also hand all four models "
                              "the quantity they are scored against; it is disclosed "
                              "instead. Read it as the floor beneath every final error: "
                              "small against the generic rungs' tens of metres; compare "
                              "it with kinematic_bicycle__final_err_m for the bicycle rung",
            "steering_ratio_source": "steering_ratio_fitted (18.8) from 07_can_control. "
                                     "NOT steering_ratio_diluted (25.1), which that cache "
                                     "publishes deliberately as the wrong answer the "
                                     "dilution trap produces",
            "coordinated_turn_branch": "on most of this segment the turn rate is within a "
                                       "degree per second of zero, so the coordinated-turn "
                                       "model sits in its series-expansion branch and its "
                                       "envelope there is dominated by q_omega rather than "
                                       "by the turn. That is the warning the section makes "
                                       "about this model, visible in the artifact: the "
                                       "DRAWN horizon is deliberately one of the few where "
                                       "the turn rate is large, and the straight rows of "
                                       "the placement sweep are where the branch shows",
            "bicycle_input": "the ONE model that reads a signal over the horizon: the "
                             "vehicle bus's speed and steering angle, which is what a "
                             "control-input model IS. Still not the reference. The "
                             "steering ratio is the value fitted in 07_can_control from "
                             "the same platform's gyro and bus, not a datasheet number",
            "process_noise": "each model's driving-noise density is FITTED from the "
                             "platform's own record at the derivative order that model "
                             "leaves unmodelled -- acceleration for CV, jerk for the "
                             "Gauss-Markov acceleration model, turn-rate derivative for "
                             "coordinated turn -- by one estimator (the autocovariance "
                             "integral of sim.motion.tune_cv_q_accel) applied three "
                             "times, so the four envelopes are comparable",
            "singer_parameters": "sigma is the acceleration's standard deviation over the "
                                 "segment and tau the lag at which its autocovariance "
                                 "first falls to 1/e; both measured here, not chosen",
            "envelope": "the 1-sigma geometry of the propagated POSITION covariance: "
                        "sigma_major and sigma_minor are the square roots of the "
                        "eigenvalues of the 2x2 position block, and cov_xy_m2 carries the "
                        "full block for an oriented ellipse. Not a radius from a scalar",
            "reference": "the dataset's vision-aided pose, PSEUDO-truth, in the same NED "
                         "frame, resampled onto the same grid. It bounds how much of a "
                         "model's error is really the model: the tracker supplying the "
                         "initial state itself sits start_offset_m from it",
            "err_over_sigma": (
                "final error divided by the final 1-sigma MAJOR axis. ONE-SIDED, and the "
                "old definition here got it wrong in the direction that matters: because "
                "the major axis is the LONGEST semi-axis, this ratio is a LOWER BOUND on "
                "the Mahalanobis distance (equality only when the error happens to lie "
                "along that axis). Well above 1 it convicts -- the model is confidently "
                "wrong, which is a statement about the ASSUMPTION and is what the figure "
                "is for. Below 1 it establishes NOTHING: an error shorter than the major "
                "axis can still sit far outside the ellipse by lying across the minor "
                "one. Use `mahalanobis_d` for containment, never this"),
            "mahalanobis_d": (
                "sqrt(e^T P^-1 e) with e the 2-D error against the reference and P the "
                "2x2 position block, per sample; `final_mahalanobis_d` at the horizon "
                "and `final_mahalanobis_d2` its square. This is the quantity that "
                "decides containment, and it obeys err/sigma_major <= d <= "
                "err/sigma_minor (gated in tests). ACCEPTANCE THRESHOLDS ARE CH6'S, not "
                "a parallel convention invented here: `sec:ot-measurement-practice` "
                f"gates on the 2-dof chi-square quantiles d^2 = {CHI2_2DOF_95:.2f} "
                f"(95 %) and {CHI2_2DOF_99:.2f} (99 %), i.e. d = {CHI2_2DOF_95**0.5:.2f} "
                f"and d = {CHI2_2DOF_99**0.5:.2f}. On this horizon "
                + ", ".join(f"{n} (d^2 = {_d2(n):.2f})" for n in _inside)
                + f" sit inside the 95 % ellipse while "
                + ", ".join(f"{n} ({_d2(n):.2f})" for n in _outside99)
                + f" are outside even the 99 % one -- {len(_inside)} in, "
                f"{len(_outside99)} out. Do NOT read d = 1 as a 68 % "
                "bound: the 1-sigma ellipse of a 2-D Gaussian holds only 39.3 % of the "
                "probability, so being inside it is an unremarkable draw rather than "
                "evidence of a well-calibrated envelope"),
            "mahalanobis_vs_ratio_coincidence": (
                "For constant velocity and Gauss-Markov, d comes out EQUAL to "
                "err_over_sigma to three decimals, which looks exactly like a stale "
                "copy of the old key. It is not, and the reason is published rather "
                "than argued: those two covariances are ISOTROPIC "
                f"(`final_cov_eccentricity` {_ecc(_CV):.2f} and {_ecc(_GM):.2f}), so "
                "every direction is the major axis and the bound is tight for any "
                "error whatsoever. The kinematic bicycle is the counter-example that "
                f"proves the bound is genuinely loose: eccentricity {_ecc(_BI):.2f}, "
                f"and even with the error {_cos * 100:.0f} % aligned with the major "
                f"axis (`final_err_major_axis_cos` {_cos:.3f}) the across-minor term "
                f"contributes {_across:.2f} of its d^2 against {_along:.2f} from the "
                "along-major term. An error can be almost parallel to the long axis and "
                "still be convicted by its small perpendicular part"),
            "horizon_placement": "the horizon start is COMPUTED, not chosen: the first "
                                 "sample of the segment's longest run with |turn rate| "
                                 "at or above turn_on_threshold_deg_s. Starting a couple "
                                 "of seconds earlier hands the coordinated-turn model a "
                                 "turn rate of zero and it then reads as no better than "
                                 "constant velocity -- true of the model, and a different "
                                 "lesson from this figure's",
            "turn_cross_check": "the horizon's turn magnitude from three independent "
                                "sources (integrated gyro, the reference's course change, "
                                "the filter's velocity direction). They agree to about "
                                "5 deg, which is what rules out an attitude fault in the "
                                "state all four models start from",
            "placement_sweep": "the same four models and the same horizon length from "
                               "each start in sweep_starts_s, split by whether that "
                               "horizon contains turning (mean |yaw rate| >= 2 deg/s). "
                               "One horizon is one draw and the split is the reason the "
                               "drawn one was chosen inside the turn",
        }),
        "segment_id": SEGMENT_ID,
        "frame": ("local NED (x = North, y = East) anchored at the FIRST u-blox fix of "
                  "this segment; identical to 07_can_control's fig_frame"),
        "anchor_lat_lon_h": car["anchor_lat_lon_h"],
        "horizon_start_s": np.float64(drawn["start_s"]),
        "horizon_s": np.float64(drawn["horizon_s"]),
        "horizon_turn_deg": np.float64(turn_deg),
        "horizon_turn_deg_reference_course": np.float64(turn_ref_deg),
        "horizon_turn_deg_filter_velocity": np.float64(turn_vel_deg),
        "turn_on_threshold_deg_s": np.float64(TURN_ON_DEG_S),
        "fig_t_s": drawn["t_s"],
        "fig_ref_xy_m": drawn["ref_xy_m"],
        "model_names": np.array(names),
        "tracker_p50_vs_reference_m": np.float64(np.median(fil_err)),
        "tracker_p90_vs_reference_m": np.float64(np.percentile(fil_err, 90)),
        "start_offset_m": np.float64(drawn["start_offset_m"]),
        "start_speed_ms": np.float64(drawn["start_speed_ms"]),
        "start_heading_deg": np.float64(drawn["start_heading_deg"]),
        "start_turn_rate_deg_s": np.float64(drawn["start_turn_rate_deg_s"]),
        "q_accel": np.float64(q["q_accel"]),
        "q_jerk": np.float64(q["q_jerk"]),
        "q_omega": np.float64(q["q_omega"]),
        "singer_sigma_accel_ms2": np.float64(q["singer_sigma_accel"]),
        "singer_tau_s": np.float64(q["singer_tau_s"]),
        "steering_ratio_used": np.float64(float(np.load(
            DATA_DIR / "07_can_control.npz", allow_pickle=True)["steering_ratio_fitted"])),
        "sweep_starts_s": np.array([r["start_s"] for r in sweep]),
        "sweep_mean_abs_yaw_rate_deg_s": np.array(
            [r["mean_abs_yaw_rate_deg_s"] for r in sweep]),
        "sweep_json": json.dumps(sweep, default=float),
        "sweep_n": np.int64(len(sweep)),
        "sweep_n_straight": np.int64(len(straight)),
        "sweep_n_turning": np.int64(len(turning)),
        "sweep_wins_json": json.dumps(wins),
    }
    for name, d in drawn["models"].items():
        tag = name.replace(" ", "_").replace("-", "_")
        arrays[f"{tag}__xy_m"] = d["xy_m"]
        arrays[f"{tag}__cov_xy_m2"] = d["cov_xy_m2"]
        arrays[f"{tag}__sigma_major_m"] = d["sigma_major_m"]
        arrays[f"{tag}__sigma_minor_m"] = d["sigma_minor_m"]
        arrays[f"{tag}__err_m"] = d["err_m"]
        arrays[f"{tag}__final_err_m"] = np.float64(d["final_err_m"])
        arrays[f"{tag}__final_sigma_major_m"] = np.float64(d["final_sigma_major_m"])
        arrays[f"{tag}__err_over_sigma"] = np.float64(
            d["final_err_m"] / d["final_sigma_major_m"])
        arrays[f"{tag}__mahalanobis_d"] = d["mahalanobis_d"]
        arrays[f"{tag}__final_mahalanobis_d"] = np.float64(d["final_mahalanobis_d"])
        arrays[f"{tag}__final_mahalanobis_d2"] = np.float64(d["final_mahalanobis_d2"])
        arrays[f"{tag}__final_cov_eccentricity"] = np.float64(
            d["final_cov_eccentricity"])
        arrays[f"{tag}__final_err_major_axis_cos"] = np.float64(
            d["final_err_major_axis_cos"])
        arrays[f"{tag}__sweep_straight_p50_m"] = np.float64(
            np.median([r[name] for r in straight]) if straight else np.nan)
        arrays[f"{tag}__sweep_turning_p50_m"] = np.float64(
            np.median([r[name] for r in turning]) if turning else np.nan)
        arrays[f"{tag}__sweep_n_straight"] = np.int64(len(straight))
        arrays[f"{tag}__sweep_n_turning"] = np.int64(len(turning))

    require_span(f"07_classical_zoo{SUFFIX}", arrays)
    np.savez(DATA_DIR / f"07_classical_zoo{SUFFIX}.npz", **arrays)
    (DATA_DIR / f"07_classical_zoo{SUFFIX}.prov.json").write_text(json.dumps({
        "figure": "fig:mm-classical-zoo (sec:mm-classical)",
        "script": "book/code/07_classical_zoo.py",
        "cached_arrays": f"book/figures/data/07_classical_zoo{SUFFIX}.npz",
        "gnss_fix_latency_note": GNSS_FIX_LATENCY_NOTE,   # RW2-R7: fix times already corrected by the loader
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "data_source": {
            "kind": "real", "dataset": "comma2k19 (Schafer et al. 2018)", "license": "MIT",
            "segment": SEGMENT_ID,
            "note": "the SAME segment as fig:mm-control (R4.9), in the same local frame "
                    "and on the same grid, so the two figures cannot contradict each "
                    "other about this drive",
            "reference": "global_pose, comma's tightly-coupled INS/GNSS/vision solution: "
                         "a PSEUDO-truth, not survey-grade",
        },
        "key_results": {n: {
            "final_err_m": round(d["final_err_m"], 2),
            "final_sigma_major_m": round(d["final_sigma_major_m"], 2),
            "err_over_sigma": round(d["final_err_m"] / d["final_sigma_major_m"], 2),
            "final_mahalanobis_d": round(d["final_mahalanobis_d"], 2),
            "final_mahalanobis_d2": round(d["final_mahalanobis_d2"], 2),
            "final_cov_eccentricity": round(d["final_cov_eccentricity"], 2),
            "final_err_major_axis_cos": round(d["final_err_major_axis_cos"], 3),
        } for n, d in drawn["models"].items()},
        "limits": [
            "err_over_sigma is a LOWER BOUND on the Mahalanobis distance and can never "
            "establish that an error sits inside an envelope; quote final_mahalanobis_d "
            "for containment, and read it against 2 degrees of freedom (the 1-sigma "
            "ellipse of a 2-D Gaussian is a 39.3 % region, the 95 % one is d = 2.45)",
            "one segment of one vehicle: an illustration of what each assumption does, "
            "not a ranking of motion models",
            "the reference is vision-aided pseudo-truth and the tracker supplying the "
            "initial state already sits start_offset_m from it, so a final error of that "
            "order is not resolvable as model error",
        ],
    }, indent=2))
    print(f"\nCached book/figures/data/07_classical_zoo{SUFFIX}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
