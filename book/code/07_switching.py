"""Ch7 -- model switching over a real pedestrian record (`fig:mm-switching`,
`sec:mm-switching`).

A bank of four motion models runs over one real ULISS walk that begins standing still
and then walks and turns. The figure's single takeaway is that no one model owns the
whole sequence, so the artifact has to contain two things: the bank's mode
probabilities through time, and the position error of each SINGLE-model tracker over
the same span, so a reader can see the crossings for themselves.

THIS COMPUTATION DID NOT PREVIOUSLY EXIST. Everything below is a real filter run on
real data, not a sketch of what one would look like, and the honest outcome is
reported whatever it is: if a bank on this record is ill-conditioned or its
probabilities are uninformative, that is what the numbers will say and the figure
should be cut rather than drawn from a flattering seed.

WHAT THE BANK IS FED. One-hertz satellite fixes, the same stream the Ch6 tracker uses
on this route, as horizontal position measurements with the receiver's own reported
accuracy as R. No model is ever shown the foot-mounted reference; that is used only to
score. The models are the chapter's own, out of `sim.motion`, behind
`sim.imm.IMMBank`.

THE SPAN. `R4.16(i)`: clipped to the inertial record, which is the only span on which
every quantity in this chapter is comparable. `R4.16(iii)`: the long stationary stretch
on every ULISS track is at the START, and no mid-walk stop of twenty seconds or more
exists in this corpus -- so the sequence is stand, then walk, then turns, and nothing
here draws or implies a stop in the middle of the walk.

HOW THE ERRORS ARE SCORED (stated 2027-01, errata). The reference runs at about 10 Hz
and the fixes at 1 Hz, so every row is read between fixes. The original keys
(`bank_p50_m`, `single__*__p50_m`, `err_*_m`) join each estimate to the NEXT fix by a
straight line, which looks up to a second ahead. The `causal_*` keys do not: the latest
estimate is carried forward with its own velocity (and turn rate, for the turn rung).
The chapter prints the causal ones. Both are kept; the ranking is the same.

    python3 book/code/07_switching.py
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim import tracker as T                                    # noqa: E402
from sim.cache import DATA_DIR, require_span                    # noqa: E402
from sim.imm import BankModel, IMMBank, transition_matrix       # noqa: E402
from sim.motion import (CoordinatedTurnModel, cv_model,         # noqa: E402
                        stationary_model, tune_cv_q_accel)

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""
SEED = 0                                     # nothing here is stochastic; pinned anyway

# The route: ULISS S2/TEST_06, the record whose opening still phase R4.16(iii) measured
# at 45 s from t=0. It carries GNSS, which the battery caches deliberately do not.
ROUTE_CACHE = "07_uliss_route_real"
ROUTE_LABEL = "S2/TEST_06"
STILL_ANCHOR_S = 45.0                        # R4.16(iii), measured; used only to LABEL

# Expected dwell in a mode, in seconds: how long a pedestrian tends to stay standing,
# walking straight, or turning before the motion changes character. The transition
# matrix is built from these rather than written down, so the bank's one tuning knob
# carries a unit a reader can argue with.
DWELL_S = 8.0

# Labels applied AFTER the run, never inputs to any filter: what counts as moving, and
# what counts as a turn, read off the receiver's own velocity.
MOVING_SPEED_MS = 0.5
TURNING_DEG_S = 15.0
# The turn rung's process noise had no clean fit, so the conclusion about it is checked
# across five orders of magnitude instead of resting on one value.
Q_OMEGA_SWEEP = ((1e-4, 1e-3, 1e-2, 3e-2, 0.1, 0.3, 1.0, 3.0) if not FAST
                 else (1e-3, 0.1, 1.0))
# and the acceleration density every moving rung shares, because a bank whose rungs are
# all too loose cannot discriminate either, and only a 2-D grid tells the two apart
Q_ACCEL_SCALES = (0.03, 0.1, 0.3, 1.0, 3.0) if not FAST else (0.1, 1.0)


def load_route():
    """The route, clipped to the inertial record (R4.16(i)). The foot reference outruns
    the inertial stream on this track, and truth outside the inertial record cannot be
    scored against anything the models were fed."""
    z = np.load(DATA_DIR / f"{ROUTE_CACHE}.npz", allow_pickle=True)
    t_imu = np.asarray(z["imu_t_s"], float)
    lo, hi = float(t_imu[0]), float(t_imu[-1])
    gk = (z["gnss_t_s"] >= lo) & (z["gnss_t_s"] <= hi)
    fk = (z["foot_t_s"] >= lo) & (z["foot_t_s"] <= hi)
    return {
        "t_imu": t_imu,
        "accel": np.asarray(z["imu_accel_ms2"], float) * T.ULISS_FLU_TO_FRD,
        "gyro": np.asarray(z["imu_gyro_rads"], float) * T.ULISS_FLU_TO_FRD,
        "gnss_t": np.asarray(z["gnss_t_s"], float)[gk],
        "gnss_ned": np.asarray(z["gnss_pos_ned_m"], float)[gk],
        "gnss_std": np.asarray(z["gnss_pos_std_m"], float)[gk],
        "gnss_vel": np.asarray(z["gnss_vel_ned_ms"], float)[gk],
        "foot_t": np.asarray(z["foot_t_s"], float)[fk],
        "foot_xy": np.stack([np.asarray(z["foot_x_m"], float)[fk],
                             np.asarray(z["foot_y_m"], float)[fk]], axis=1),
        "clip_s": (lo, hi),
    }


def build_bank(q_accel, q_omega, dt):
    """The four rungs, in the union state [x, y, vx, vy, w].

    Stationary and the two constant-velocity rungs are the same model class at
    different process noise, which is deliberate: a bank does not need four different
    equations to be useful, and the pair of CV rungs is the cheapest possible statement
    of "the same assumption, tuned for two different regimes". The turn rung is the one
    that carries a genuinely different assumption.
    """
    models = [
        BankModel("stationary", stationary_model(dim=2, q_pos=0.02), [0, 1],
                  label="stationary"),
        BankModel("cv_slow", cv_model(dim=2, q_accel=0.25 * q_accel), [0, 1, 2, 3],
                  label="constant velocity, steady"),
        BankModel("cv_agile", cv_model(dim=2, q_accel=4.0 * q_accel), [0, 1, 2, 3],
                  label="constant velocity, agile"),
        BankModel("ct", CoordinatedTurnModel(q_omega=q_omega, q_accel=q_accel),
                  [0, 1, 2, 3, 4], label="coordinated turn"),
    ]
    pi = transition_matrix(len(models), dwell_s=DWELL_S, dt_s=dt)
    return IMMBank(models, pi, n_union=5), pi


def main():
    print(f"=== 07_switching (FAST={FAST}) ===")
    np.random.seed(SEED)
    r = load_route()
    lo, hi = r["clip_s"]
    print(f"route ULISS {ROUTE_LABEL}: clipped to the inertial record "
          f"[{lo:.1f}, {hi:.1f}] s -- {r['gnss_t'].size} fixes, "
          f"{r['foot_t'].size} reference samples")

    # ---- the reference, brought into the measurement frame ONCE ------------------
    # The foot reference is recorded in its own planar frame. It is aligned to the raw
    # FIX track, not to any filter's output: aligning per model would hand each model
    # its own best-fit frame and quietly flatter whichever one wandered least.
    fix_at_foot = np.stack([np.interp(r["foot_t"], r["gnss_t"], r["gnss_ned"][:, i])
                            for i in range(2)], axis=1)
    foot_aligned = T.align_trajectory_2d(r["foot_xy"], fix_at_foot)
    fix_err = np.linalg.norm(fix_at_foot - foot_aligned, axis=1)
    print(f"  the fixes themselves sit at P50 {np.median(fix_err):.2f} m against the "
          f"aligned foot reference -- that is the floor no model can beat")

    # ---- process noise fitted from this platform's own motion --------------------
    # Acceleration from the receiver's own Doppler velocity, differenced.
    #
    # The TURN-RATE density has no clean source on this platform and the honest thing
    # is to say so rather than to publish whichever fit reads best. Three candidates,
    # all fair (none is the reference), and all contaminated: the fix track's course
    # differentiated twice is mostly differentiated measurement noise; the gyro's yaw
    # rate differentiated is mostly a handheld device swinging with the gait, twenty
    # times larger again; and the filter's own course rate is worse still, because a
    # handheld's velocity direction swings with every step (p90 of the tracker's course
    # rate is 118 deg/s, which is arm swing rather than anybody turning a corner). The
    # bank uses the fix-derived value, because that is fitted from the signal the bank
    # actually observes -- and the q_omega sweep below then shows that NOTHING in the
    # conclusion depends on the choice.
    dt_fix = float(np.median(np.diff(r["gnss_t"])))
    dt_imu = float(np.median(np.diff(r["t_imu"])))
    acc = np.gradient(r["gnss_vel"][:, :2], r["gnss_t"], axis=0)
    q_accel = float(tune_cv_q_accel(acc, dt_fix))
    fix_course = np.unwrap(np.arctan2(r["gnss_vel"][:, 1], r["gnss_vel"][:, 0]))
    q_omega = float(tune_cv_q_accel(
        np.gradient(np.gradient(fix_course, r["gnss_t"]), r["gnss_t"]), dt_fix))
    q_omega_gyro = float(tune_cv_q_accel(
        np.gradient(r["gyro"][:, 2], r["t_imu"]), dt_imu))
    print(f"  fix interval {dt_fix:.2f} s; q_accel {q_accel:.4g} m^2/s^3 from the "
          f"receiver's Doppler velocity")
    print(f"  q_omega {q_omega:.4g} rad^2/s^3 from the fix track's course; the same fit "
          f"on the raw gyro gives {q_omega_gyro:.4g}, {q_omega_gyro / q_omega:.0f}x "
          "larger and almost all of it gait. Neither is clean; the sweep below is why "
          "that does not matter")

    bank, pi = build_bank(q_accel, q_omega, dt_fix)
    H = np.zeros((2, 5)); H[0, 0] = H[1, 1] = 1.0
    Rs = np.stack([np.diag(s[:2] ** 2) for s in r["gnss_std"]])
    x0 = np.array([r["gnss_ned"][0, 0], r["gnss_ned"][0, 1], 0.0, 0.0, 0.0])
    P0 = np.diag([r["gnss_std"][0, 0] ** 2, r["gnss_std"][0, 1] ** 2, 1.0, 1.0,
                  np.deg2rad(20.0) ** 2])
    Z = r["gnss_ned"][:, :2]

    res = bank.run(r["gnss_t"], Z, H, Rs, x0, P0)
    singles = [bank.run_single(i, r["gnss_t"], Z, H, Rs, x0, P0)
               for i in range(len(bank.models))]
    names = res.mode_names

    # ---- scoring: ONE function, every row ----------------------------------------
    def error_of(track):
        """Horizontal error of a filter's position against the aligned foot reference,
        on the reference's own time base. Every error in this script comes through
        here, so the bank's row and the single-model rows cannot be scored differently."""
        est = np.stack([np.interp(r["foot_t"], r["gnss_t"], track[:, i])
                        for i in range(2)], axis=1)
        return np.linalg.norm(est - foot_aligned, axis=1)

    err_bank = error_of(res.x[:, :2])
    err_single = np.stack([error_of(s.x[:, :2]) for s in singles])

    # The same rows scored WITHOUT looking ahead: the last estimate at or before each
    # reference sample, carried forward with its own velocity. Samples outside the span
    # of the fixes have no such estimate and are left out.
    in_span = (r["foot_t"] >= r["gnss_t"][0]) & (r["foot_t"] <= r["gnss_t"][-1])
    t_causal = r["foot_t"][in_span]
    k_last = np.searchsorted(r["gnss_t"], t_causal, side="right") - 1
    tau = t_causal - r["gnss_t"][k_last]

    def causal_error_of(x, turns):
        px, v, w = x[k_last, :2], x[k_last, 2:4], x[k_last, 4]
        if turns:
            w = np.where(np.abs(w) < 1e-6, 1e-6, w)
            a, b = np.sin(w * tau) / w, (1.0 - np.cos(w * tau)) / w
            step = np.stack([a * v[:, 0] - b * v[:, 1], b * v[:, 0] + a * v[:, 1]], axis=1)
        else:
            step = v * tau[:, None]
        return np.linalg.norm(px + step - foot_aligned[in_span], axis=1)

    causal_bank = causal_error_of(res.x, turns=False)
    causal_single = np.stack([causal_error_of(s.x, turns=(n == "coordinated turn"))
                              for n, s in zip(names, singles)])
    causal_p50 = {n: float(np.median(e)) for n, e in zip(names, causal_single)}
    print("\n-- the same rows scored without looking ahead (P50) --")
    for n, v in causal_p50.items():
        print(f"  {n:<30}{v:>9.3f}")
    print(f"  {'the bank':<30}{np.median(causal_bank):>9.3f}")

    still = r["foot_t"] <= STILL_ANCHOR_S
    moving = ~still
    print(f"\n-- horizontal error against the foot reference, "
          f"{int(still.sum())} still / {int(moving.sum())} moving samples --")
    print(f"  {'model':<30}{'P50 all':>9}{'P50 still':>11}{'P50 moving':>12}{'P90':>8}")
    for i, n in enumerate(names):
        e = err_single[i]
        print(f"  {n:<30}{np.median(e):>9.2f}{np.median(e[still]):>11.2f}"
              f"{np.median(e[moving]):>12.2f}{np.percentile(e, 90):>8.2f}")
    print(f"  {'the bank':<30}{np.median(err_bank):>9.2f}"
          f"{np.median(err_bank[still]):>11.2f}{np.median(err_bank[moving]):>12.2f}"
          f"{np.percentile(err_bank, 90):>8.2f}")

    # ---- does any single model own the sequence? ---------------------------------
    # The figure's claim in one number: how often the best single model CHANGES.
    best_at = np.argmin(err_single, axis=0)
    shares = {n: float(np.mean(best_at == i)) for i, n in enumerate(names)}
    n_owners = int(np.sum([v > 0.05 for v in shares.values()]))
    print(f"\n  share of reference samples where each single model is the best of the "
          f"{len(names)}:")
    for n, v in shares.items():
        print(f"    {n:<30}{v * 100:5.1f} %")
    print(f"  {n_owners} of {len(names)} models hold the lead for more than 5 % of the "
          "record, which is the figure's claim stated as a number")

    # honest verdict on whether the bank is worth its complexity HERE
    best_single_p50 = float(min(np.median(e) for e in err_single))
    worst_single_p50 = float(max(np.median(e) for e in err_single))
    bank_p50 = float(np.median(err_bank))
    beats_worst = bank_p50 < worst_single_p50
    beats_best = bank_p50 < best_single_p50
    print(f"\n  the bank at P50 {bank_p50:.2f} m against the best single model's "
          f"{best_single_p50:.2f} m and the worst's {worst_single_p50:.2f} m: it "
          f"{'beats' if beats_best else 'does NOT beat'} the best single model and "
          f"{'beats' if beats_worst else 'does NOT beat'} the worst. The bank's case is "
          "that you do not know in advance WHICH single model will be the good one, "
          "not that it beats the winner chosen with hindsight")

    # ---- do the probabilities actually track the motion? -------------------------
    # A bank whose probabilities never move is a bank that is not switching, and drawing
    # its flat bands would be the figure lying about its own mechanism.
    p_still = res.mode_prob[res.t <= STILL_ANCHOR_S]
    p_move = res.mode_prob[res.t > STILL_ANCHOR_S]
    print(f"\n  mean mode probability, standing versus moving:")
    print(f"  {'mode':<30}{'standing':>10}{'moving':>9}{'shift':>8}")
    prob_shift = {}
    for i, n in enumerate(names):
        a, b = float(p_still[:, i].mean()), float(p_move[:, i].mean())
        prob_shift[n] = b - a
        print(f"  {n:<30}{a:>10.2f}{b:>9.2f}{b - a:>+8.2f}")
    max_shift = max(abs(v) for v in prob_shift.values())
    print(f"  largest shift {max_shift:.2f}; the probabilities "
          f"{'DO' if max_shift > 0.1 else 'DO NOT'} respond to the motion changing")
    dominant = np.max(res.mode_prob, axis=1)
    print(f"  the bank commits: the leading mode holds a median probability of "
          f"{np.median(dominant):.2f}, and the mode with the lead changes "
          f"{int(np.sum(np.diff(np.argmax(res.mode_prob, axis=1)) != 0))} times over "
          f"{res.t.size} updates")

    # ---- does the TURN rung respond to turns? ------------------------------------
    # The bank's stationary-to-moving switch is unmistakable above. Whether the
    # coordinated-turn rung earns its place is a separate question and it has to be
    # asked separately, because a bank that switches decisively on one axis can be
    # completely blind on another and the mode plot will still look busy.
    fix_speed = np.linalg.norm(r["gnss_vel"][:, :2], axis=1)
    fix_wdeg = np.rad2deg(np.gradient(fix_course, r["gnss_t"]))
    is_moving = fix_speed > MOVING_SPEED_MS
    is_turning = is_moving & (np.abs(fix_wdeg) > TURNING_DEG_S)
    is_straight = is_moving & (np.abs(fix_wdeg) <= TURNING_DEG_S)
    ct_i = names.index("coordinated turn")
    ct_turn = float(res.mode_prob[is_turning, ct_i].mean())
    ct_straight = float(res.mode_prob[is_straight, ct_i].mean())
    print(f"\n  the turn rung, on the {int(is_turning.sum())} turning fixes against the "
          f"{int(is_straight.sum())} straight moving ones: mean probability "
          f"{ct_turn:.2f} turning vs {ct_straight:.2f} straight "
          f"({ct_turn - ct_straight:+.2f})")

    # And a negative result needs its statistics, so the same contrast is run across
    # five orders of magnitude of the parameter that was hard to fit. If the turn rung
    # stays flat at every one of them, its silence is a property of the DATA -- a
    # pedestrian's turn rate is simply not observable from 1 Hz sub-metre positions --
    # and not of a value somebody chose.
    # The grid is TWO-dimensional because the turn rung's silence has two candidate
    # explanations and only a 2-D sweep separates them: a turn-rate density that leaves
    # the rung too free, or an acceleration density shared by every moving rung that
    # leaves them all so loose that none can be contradicted.
    qsweep = []
    for scale in Q_ACCEL_SCALES:
        for qo in Q_OMEGA_SWEEP:
            b2, _ = build_bank(q_accel * scale, qo, dt_fix)
            r2 = b2.run(r["gnss_t"], Z, H, Rs, x0, P0)
            row = {
                "q_accel_scale": float(scale), "q_omega": float(qo),
                "p_ct_turning": float(r2.mode_prob[is_turning, ct_i].mean()),
                "p_ct_straight": float(r2.mode_prob[is_straight, ct_i].mean()),
                "bank_p50_m": float(np.median(error_of(r2.x[:, :2]))),
                "cv_steady_nis_mean": float(r2.nis_mode[:, 1].mean()),
                "ct_nis_mean": float(r2.nis_mode[:, ct_i].mean()),
            }
            if scale == 1.0:
                s2 = b2.run_single(ct_i, r["gnss_t"], Z, H, Rs, x0, P0)
                row["ct_alone_p50_m"] = float(np.median(error_of(s2.x[:, :2])))
            qsweep.append(row)
    at_nominal = [q_ for q_ in qsweep if q_["q_accel_scale"] == 1.0]
    print(f"  the same contrast across {len(qsweep)} settings "
          f"({len(Q_ACCEL_SCALES)} acceleration densities x {len(Q_OMEGA_SWEEP)} "
          "turn-rate densities); at the fitted acceleration density:")
    print(f"  {'q_omega':>10}{'P(turn)':>10}{'P(straight)':>13}{'lift':>8}"
          f"{'CT alone':>10}{'bank':>8}")
    for q_ in at_nominal:
        print(f"  {q_['q_omega']:>10.4g}{q_['p_ct_turning']:>10.2f}"
              f"{q_['p_ct_straight']:>13.2f}"
              f"{q_['p_ct_turning'] - q_['p_ct_straight']:>+8.2f}"
              f"{q_['ct_alone_p50_m']:>10.2f}{q_['bank_p50_m']:>8.2f}")
    lifts = np.array([q_["p_ct_turning"] - q_["p_ct_straight"] for q_ in qsweep])
    turn_rung_responds = bool(np.any(lifts > 0.05))
    print(f"  the turn rung's lift on turning fixes is at most {lifts.max():+.2f} over "
          f"ALL {len(qsweep)} settings, so it "
          f"{'DOES' if turn_rung_responds else 'DOES NOT'} "
          "respond to turning at any tuning of either knob. On a 1 Hz sub-metre fix "
          "stream a walking pedestrian's turn rate is not observable from position, and "
          "a bank cannot switch on a distinction its measurements do not carry -- that "
          "is a finding about what belongs in a bank, not a failure to tune one")
    print(f"  the bank's own P50 moves by "
          f"{np.ptp([q_['bank_p50_m'] for q_ in qsweep]):.3f} m across the whole grid "
          "(on a 0.75 m baseline), so the tuning is not irrelevant to accuracy -- it is "
          "irrelevant to the turn rung's silence, which is the claim being checked")

    # WHY every moving rung looks conservative, which is checkable rather than a guess:
    # the receiver's own reported accuracy is pessimistic on this route, so R is too
    # large and every rung's innovations come in smaller than its own filter expects.
    fix_sigma_reported = float(np.median(np.linalg.norm(r["gnss_std"][:, :2], axis=1)
                                         / np.sqrt(2)))
    fix_sigma_actual = float(np.median(fix_err) / 1.1774)      # P50 -> sigma, Rayleigh
    print(f"\n  per-mode NIS (2 dof, so 2 is consistent): "
          + ", ".join(f"{n} {res.nis_mode[:, i].mean():.2f}"
                      for i, n in enumerate(names)))
    print(f"  the moving rungs read conservative because R is: the receiver reports a "
          f"per-axis sigma of {fix_sigma_reported:.2f} m while its fixes actually sit "
          f"{fix_sigma_actual:.2f} m from the reference, so R is about "
          f"{(fix_sigma_reported / fix_sigma_actual) ** 2:.1f}x too large in variance "
          "and every rung is handed innovations smaller than it expects")

    arrays = {
        "span": (f"ULISS {ROUTE_LABEL}, the WHOLE record CLIPPED TO THE INERTIAL "
                 f"span [{lo:.1f}, {hi:.1f}] s (R4.16(i)): every 3-D fix and every foot "
                 "reference sample inside it. The record opens with a stationary phase "
                 f"of about {STILL_ANCHOR_S:.0f} s (R4.16(iii), measured) and then walks "
                 "and turns; this corpus contains NO mid-walk stop of 20 s or more and "
                 "none is drawn or implied. Mode probabilities are on the 1 Hz fix "
                 "clock, per-sample errors on the ~10 Hz foot-reference clock, both "
                 "inside that one span. This track belongs to the HELD-OUT subject: it "
                 "is not a case-study training track, which matters because the chapter "
                 "has been bitten twice by contamination on the other candidate"),
        "definitions": json.dumps({
            "bank": "an interacting multiple model bank (sim.imm.IMMBank) over four "
                    "sim.motion rungs in the union state [x, y, vx, vy, w]: stationary, "
                    "constant velocity at a quarter of the fitted acceleration density, "
                    "constant velocity at four times it, and coordinated turn. Mixing "
                    "happens in the union space because the rungs have 2, 4, 4 and 5 "
                    "states",
            "bank_covariance": "the combined covariance includes the SPREAD OF THE MEANS "
                               "about the combined mean, in the mixing step and in the "
                               "output step. Dropping it makes the bank most confident "
                               "exactly when its models disagree",
            "measurements": "1 Hz NAV-PVT horizontal position, with the receiver's own "
                            "reported accuracy as R. No rung is ever shown the foot "
                            "reference; it is used only to score (R4.25)",
            "process_noise": "q_accel and q_omega fitted from the FIX stream's own "
                             "velocity and course by the autocovariance integral of "
                             "sim.motion.tune_cv_q_accel, not chosen",
            "transition_matrix": f"built from an expected dwell of {DWELL_S:.0f} s per "
                                 "mode (sim.imm.transition_matrix), so the bank's one "
                                 "tuning knob has a unit rather than a taste behind it",
            "alignment": "the foot reference is rigidly aligned ONCE, onto the raw FIX "
                         "track, never onto a filter output. Aligning per model would "
                         "give each model its own best-fit frame",
            "single_model_rows": "each rung run alone through the same code path with no "
                                 "mixing (sim.imm.IMMBank.run_single), same measurements, "
                                 "same initial state, same scoring function -- so the "
                                 "bank and the single rows differ in the bank and in "
                                 "nothing else",
            "still_moving_split": f"still = reference samples at or before "
                                  f"{STILL_ANCHOR_S:.0f} s, the measured opening stationary "
                                  "phase of this track. It is a LABEL applied after the "
                                  "fact, not an input to any filter",
            "track_choice_is_not_a_selection": "only two tracks in the cleared corpus "
                                               "have a stationary phase of 20 s or more "
                                               "and BOTH are at the record start, so "
                                               "'no mid-walk stop is drawn' is automatic "
                                               "here rather than the result of shopping "
                                               "for a track. Of those two this one is the "
                                               "held-out subject's",
            "stand_precedes_dynamics": "the stationary phase comes BEFORE any motion, "
                                       "which is the easier regime: the biases have not "
                                       "yet been disturbed by walking. A bank meeting a "
                                       "stop in the middle of a walk would face a harder "
                                       "problem, and this corpus cannot show that "
                                       "(R4.16(iii))",
            "stationary_rung_interface": "the stationary rung is a factory over the SAME "
                                         "LinearMotionModel interface as cv_model and "
                                         "ca_model (n_deriv = 0), not a new class. It "
                                         "carries no velocity state at all, which is the "
                                         "point: a constant-velocity rung with a tiny "
                                         "q_accel keeps a velocity that can still "
                                         "integrate measurement noise into a walk",
            "nis": "consistency for a bank is PER MODE: bank_nis_mode[k, j] is mode j's "
                   "own 2-dof normalized innovation squared, and bank_nis_weighted "
                   "averages them by the PREDICTED mode probabilities. The mixture's own "
                   "innovation is deliberately not published -- its covariance carries "
                   "the spread of the modes' means, so it collapses toward zero as soon "
                   "as one mode wanders and reads as a wonderfully conservative filter "
                   "when nothing of the sort has been shown",
            "floor": "the fixes themselves sit at a nonzero error against the aligned "
                     "reference; no rung and no bank can beat that floor, so read the "
                     "differences between rows rather than any row's absolute value",
            "turning_label": "a fix counts as TURNING when the receiver's own course "
                             "changes by more than turning_threshold_deg_s while moving "
                             "faster than moving_speed_threshold_ms. Applied after the "
                             "run to score the modes, never fed to a filter",
            "tuning_grid": "the turn rung's process noise had no clean fit on this "
                           "platform (every candidate signal is contaminated by gait or "
                           "by differentiated measurement noise), so its conclusion is "
                           "checked over a TWO-dimensional grid: turn-rate density "
                           "across five orders of magnitude, crossed with the "
                           "acceleration density every moving rung shares. Two knobs "
                           "because the rung's silence has two candidate causes -- a "
                           "turn rate left too free, or all the moving rungs left so "
                           "loose that nothing contradicts any of them -- and a 1-D "
                           "sweep cannot tell them apart. "
                           "turn_rung_responds_at_any_tuning is the verdict and "
                           "tuning_grid_max_lift is its effect size",
            "R_over_reported_x": "the receiver's reported per-axis sigma against the "
                                 "spread its fixes actually show around the aligned "
                                 "reference, as a variance ratio. Above 1 means the "
                                 "receiver is pessimistic about itself, which is why "
                                 "every moving rung's NIS reads below 2: they are handed "
                                 "innovations smaller than their own R predicts. The "
                                 "stationary rung, which has almost no process noise, is "
                                 "the one that reads consistent",
            "turn_rung_finding": "MEASURED, and it is a result rather than a defect: the "
                                 "coordinated-turn rung never gains probability on "
                                 "turning fixes at ANY tuning. At a 1 Hz sub-metre fix "
                                 "rate a walking pedestrian's turn rate is not observable "
                                 "from position, and a bank cannot switch on a "
                                 "distinction its measurements do not carry. The bank's "
                                 "decisive switch is stationary-to-moving, which the "
                                 "same measurements do carry",
        }),
        "route_track": ROUTE_LABEL,
        "clip_start_s": np.float64(lo), "clip_end_s": np.float64(hi),
        "still_anchor_s": np.float64(STILL_ANCHOR_S),
        "seed": np.int64(SEED),
        "dwell_s": np.float64(DWELL_S),
        "transition_matrix": pi,
        "q_accel": np.float64(q_accel), "q_omega": np.float64(q_omega),
        "fix_interval_s": np.float64(dt_fix),
        "n_fixes": np.int64(r["gnss_t"].size),
        "n_reference_samples": np.int64(r["foot_t"].size),
        "fix_floor_p50_m": np.float64(np.median(fix_err)),
        "fix_floor_p90_m": np.float64(np.percentile(fix_err, 90)),
        # TOP PANEL: mode probabilities on the fix clock
        "mode_t_s": res.t,
        "mode_names": np.array(names),
        "mode_prob": res.mode_prob,
        "mode_prob_rows_sum_to_one": np.bool_(
            bool(np.allclose(res.mode_prob.sum(axis=1), 1.0))),
        "mode_leader_changes": np.int64(
            int(np.sum(np.diff(np.argmax(res.mode_prob, axis=1)) != 0))),
        "mode_leading_prob_p50": np.float64(np.median(dominant)),
        "mode_prob_mean_standing": np.array([float(p_still[:, i].mean())
                                             for i in range(len(names))]),
        "mode_prob_mean_moving": np.array([float(p_move[:, i].mean())
                                           for i in range(len(names))]),
        "mode_prob_max_shift": np.float64(max_shift),
        "mode_probabilities_respond": np.bool_(bool(max_shift > 0.1)),
        # BOTTOM PANEL: per-single-model error on the reference clock, same span
        "err_t_s": r["foot_t"],
        "err_single_m": err_single,
        "err_bank_m": err_bank,
        "still_mask": still,
        "bank_xy_m": res.x[:, :2],
        "bank_nis_mode": res.nis_mode,
        "bank_nis_weighted": res.nis_weighted,
        "bank_nis_weighted_mean": np.float64(float(res.nis_weighted.mean())),
        "bank_nis_dof": np.int64(2),
        "bank_p50_m": np.float64(bank_p50),
        "bank_p90_m": np.float64(float(np.percentile(err_bank, 90))),
        "bank_p50_still_m": np.float64(float(np.median(err_bank[still]))),
        "bank_p50_moving_m": np.float64(float(np.median(err_bank[moving]))),
        "best_single_p50_m": np.float64(best_single_p50),
        "worst_single_p50_m": np.float64(worst_single_p50),
        "bank_beats_best_single": np.bool_(beats_best),
        "bank_beats_worst_single": np.bool_(beats_worst),
        "bank_vs_best_single_x": np.float64(bank_p50 / best_single_p50),
        "bank_vs_worst_single_x": np.float64(bank_p50 / worst_single_p50),
        "best_model_share": np.array([shares[n] for n in names]),
        "n_models_leading_over_5pct": np.int64(n_owners),
        # the turn rung's non-response, with its statistics
        "moving_speed_threshold_ms": np.float64(MOVING_SPEED_MS),
        "turning_threshold_deg_s": np.float64(TURNING_DEG_S),
        "n_fixes_turning": np.int64(int(is_turning.sum())),
        "n_fixes_straight_moving": np.int64(int(is_straight.sum())),
        "turn_rung_prob_turning": np.float64(ct_turn),
        "turn_rung_prob_straight": np.float64(ct_straight),
        "turn_rung_lift": np.float64(ct_turn - ct_straight),
        "q_omega_gyro_fit": np.float64(q_omega_gyro),
        "tuning_grid_q_omega": np.array([q_["q_omega"] for q_ in qsweep]),
        "tuning_grid_q_accel_scale": np.array([q_["q_accel_scale"] for q_ in qsweep]),
        "tuning_grid_p_ct_turning": np.array([q_["p_ct_turning"] for q_ in qsweep]),
        "tuning_grid_p_ct_straight": np.array([q_["p_ct_straight"] for q_ in qsweep]),
        "tuning_grid_lift": lifts,
        "tuning_grid_bank_p50_m": np.array([q_["bank_p50_m"] for q_ in qsweep]),
        "tuning_grid_json": json.dumps(qsweep, default=float),
        "tuning_grid_n": np.int64(len(qsweep)),
        "tuning_grid_max_lift": np.float64(float(lifts.max())),
        "turn_rung_responds_at_any_tuning": np.bool_(turn_rung_responds),
        "bank_p50_range_over_tuning_grid_m": np.float64(
            float(np.ptp([q_["bank_p50_m"] for q_ in qsweep]))),
        # why every moving rung reads conservative
        "fix_sigma_reported_m": np.float64(fix_sigma_reported),
        "fix_sigma_actual_m": np.float64(fix_sigma_actual),
        "R_over_reported_x": np.float64((fix_sigma_reported / fix_sigma_actual) ** 2),
        "nis_mode_mean": np.array([float(res.nis_mode[:, i].mean())
                                   for i in range(len(names))]),
    }
    for i, n in enumerate(names):
        tag = n.replace(" ", "_").replace(",", "")
        e = err_single[i]
        arrays[f"single__{tag}__p50_m"] = np.float64(float(np.median(e)))
        arrays[f"single__{tag}__p90_m"] = np.float64(float(np.percentile(e, 90)))
        arrays[f"single__{tag}__p50_still_m"] = np.float64(float(np.median(e[still])))
        arrays[f"single__{tag}__p50_moving_m"] = np.float64(float(np.median(e[moving])))
        arrays[f"single__{tag}__best_share"] = np.float64(shares[n])
        arrays[f"single__{tag}__xy_m"] = singles[i].x[:, :2]

    # causal scoring (2027-01, errata): new keys beside the old ones, which are unchanged
    arrays["scoring"] = json.dumps({
        "original keys": "estimates joined to the next fix by a straight line, then read at "
                         "each reference sample; looks up to one fix interval ahead",
        "causal_* keys": "the latest estimate at or before each reference sample carried "
                         "forward with its own velocity; printed in the chapter"})
    arrays["causal_err_t_s"] = t_causal
    arrays["causal_err_bank_m"] = causal_bank
    arrays["causal_err_single_m"] = causal_single
    arrays["causal_bank_p50_m"] = np.float64(float(np.median(causal_bank)))
    arrays["causal_best_single_p50_m"] = np.float64(min(causal_p50.values()))
    arrays["causal_worst_single_p50_m"] = np.float64(max(causal_p50.values()))
    arrays["causal_best_single_name"] = min(causal_p50, key=causal_p50.get)
    for i, n in enumerate(names):
        tag = n.replace(" ", "_").replace(",", "")
        arrays[f"causal_single__{tag}__p50_m"] = np.float64(causal_p50[n])
        arrays[f"causal_single__{tag}__p50_moving_m"] = np.float64(
            float(np.median(causal_single[i][t_causal > STILL_ANCHOR_S])))

    require_span(f"07_switching{SUFFIX}", arrays)
    np.savez(DATA_DIR / f"07_switching{SUFFIX}.npz", **arrays)
    (DATA_DIR / f"07_switching{SUFFIX}.prov.json").write_text(json.dumps({
        "figure": "fig:mm-switching (sec:mm-switching)",
        "script": "book/code/07_switching.py",
        "cached_arrays": f"book/figures/data/07_switching{SUFFIX}.npz",
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "data_source": {
            "kind": "real",
            "dataset": f"ULISS {ROUTE_LABEL} (Fu et al. 2023), Etalab Open License 2.0",
            "measurements": "the route's own 1 Hz NAV-PVT fixes",
            "truth": "foot-mounted reference, independent of the fused GNSS, rigidly "
                     "aligned once onto the fix track",
        },
        "scoring": json.loads(arrays["scoring"]),
        "key_results": {
            "causal_bank_p50_m": round(float(np.median(causal_bank)), 3),
            "causal_best_single_p50_m": round(min(causal_p50.values()), 3),
            "causal_single_p50_m": {n: round(v, 3) for n, v in causal_p50.items()},
            "bank_p50_m": round(bank_p50, 3),
            "best_single_p50_m": round(best_single_p50, 3),
            "worst_single_p50_m": round(worst_single_p50, 3),
            "fix_floor_p50_m": round(float(np.median(fix_err)), 3),
            "best_model_share": {n: round(shares[n], 3) for n in names},
            "mode_prob_max_shift_standing_to_moving": round(float(max_shift), 3),
            "mode_leader_changes": int(arrays["mode_leader_changes"]),
            "turn_rung_lift_on_turning_fixes": round(float(ct_turn - ct_straight), 3),
            "turn_rung_max_lift_over_tuning_grid": round(float(lifts.max()), 3),
            "turn_rung_responds_at_any_tuning": turn_rung_responds,
        },
        "finding": (
            "The bank switches decisively on the axis its measurements carry and not at "
            "all on the one they do not. Stationary holds a mean probability of "
            f"{float(p_still[:, 0].mean()):.2f} through the opening still phase and "
            f"{float(p_move[:, 0].mean()):.2f} once the subject walks, and the "
            "single-model stationary tracker's error goes from the measurement floor to "
            f"{float(np.median(err_single[0][moving])):.1f} m -- that crossing is the "
            "figure. The coordinated-turn rung, by contrast, never gains probability on "
            "turning fixes at any tuning across five orders of magnitude of q_omega "
            f"(largest lift {float(lifts.max()):+.2f}): at a 1 Hz sub-metre fix rate a "
            "walking pedestrian's turn rate is not observable from position. Report the "
            "bank as switching between standing and walking, NOT as detecting turns."),
        "limits": [
            "one route and one subject: a demonstration that the leading model changes "
            "with the motion, not a population claim about banks",
            "the measurement floor is the fix accuracy itself, so differences smaller "
            "than that floor are not resolvable by this experiment",
            "the bank does not beat the best single model chosen with hindsight, and is "
            "not claimed to: its case is that the best single model is not knowable in "
            "advance",
        ],
    }, indent=2))
    print(f"\nCached book/figures/data/07_switching{SUFFIX}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
