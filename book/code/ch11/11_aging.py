#!/usr/bin/env python3
"""Ch11 U4 -- sensor aging and hardware revisions: DISCLOSED-SYNTHETIC injection
on a REAL carrier, bounded by published datasheet lifetime limits.

DISCLOSURE, up front and repeated in every cache, every sidecar and every caption
this feeds: no commercial-safe public dataset carries repeated calibrations of one
device across months or years, so the AGING here is a documented model, not a
measurement. What is real is (a) the carrier -- a 5.7 h stationary log from TUM VI
`imu-static` (Schubert et al. 2018, CC-BY-4.0), so all noise, bias instability and
temperature behaviour are a real MEMS part's; (b) the BOUNDS -- Bosch BMI270
datasheet BST-BMI270-DS000, which publishes its zero-g offset and zero-rate offset
as OVER-LIFETIME figures; and (c) the session-to-session variance scale in D2,
which is measured from BROAD, not assumed. The PATH between epochs, and the size
of the noise-floor rise in D3, are modelling choices and are labelled as such.

Datasheet quantities used (units as published, via Ivy's scan of BST-BMI270-DS000):
    Off_A,life    zero-g offset over lifetime      +/- 20   mg
    Omega_oL      zero-rate offset over lifetime   +/- 0.5  dps
    Off_PSRR_A    accel PSRR                       <  8     mg per 50 mV
    Off_PSRR_G    gyro PSRR                           0.40  dps per 50 mV
    n_A,rms       accel RMS noise                     1.51  mg-rms
    n_G,rms       gyro RMS noise                      0.09  dps-rms

Three demonstrations:

D1 `11_aging_lifetime` -- aging is invisible to the tool Ch1 taught.
    Four lifetime epochs (factory / production / year 1 / year 2), each carried by
    its OWN non-overlapping slice of the real static log, with a bounded bias walk
    injected. Allan deviation is computed for every epoch WITH and WITHOUT the
    injection -- a paired, same-diet contrast, because the honest question is not
    "do the curves look alike" but "does the injection move them at all against
    the segment-to-segment sampling spread that is there anyway". Then the Ch2
    stillness-gated bias estimate is asked the same question and recovers the walk.

D2 `11_aging_hw_revision` -- accuracy telemetry does not find hardware regressions.
    The coupling from a supply-ripple offset to end-to-end attitude error is
    MEASURED, not assumed: the rev-B offset is injected into real BROAD trials and
    the book's own filter is re-run. Session accuracy is then compared against the
    REAL trial-to-trial spread, and the per-device stillness bias scalar against
    the same population. The script asserts that the accuracy metric FAILS to
    separate -- if a future change makes it separate, the figure's claim has died
    and the run says so loudly (after writing the cache, so the disproof survives).

D3 `11_aging_noise_floor` -- a rising noise floor is a good, rare flag.
    The white-noise term is estimated under the D1 bias aging (flat) and under an
    injected noise-floor rise (moves proportionally). That contrast is why a noise
    floor is worth telemetering: it is quiet under the common failure and loud
    under the rare one.

Run:
    TUMVI_STATIC_NPY=~/.cache/nvmt/tumvi/dataset-calib-imu-static2_prefix.npy \\
        python3 book/code/ch11/11_aging.py
    (the loader also accepts the full 4.8 GB file; a byte-range prefix from byte 0
     works, see sim/loaders/tumvi.py STATIC_INSTRUCTIONS)
Emits: book/figures/data/11_aging_{lifetime,hw_revision,noise_floor}.npz (+ .prov.json)
"""
import json
import os
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(HERE))

from sim import cache                                   # noqa: E402
from sim.allan import overlapping_allan_deviation, fit_allan_slopes   # noqa: E402
from sim.attitude import MEKF                           # noqa: E402
from sim.loaders.tumvi import load_tumvi_imu_static     # noqa: E402
from sim.schema import DatasetNotFoundError             # noqa: E402
import broad_population as pop                          # noqa: E402

FIGDATA = cache.DATA_DIR
REPO_FIGDATA = CODE_DIR.parent / "figures" / "data"
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260822

G_MS2 = 9.80665
MG = 1e-3 * G_MS2                    # 1 mg in m/s^2
DPS = np.pi / 180.0                  # 1 deg/s in rad/s

# --- published BMI270 limits (BST-BMI270-DS000; `bosch2026bmi270` in refs.bib) ---
OFF_A_LIFE_MG = 20.0                 # zero-g offset over lifetime, +/-
OMEGA_OL_DPS = 0.5                   # zero-rate offset over lifetime, +/-
PSRR_A_MG_PER_50MV = 8.0
PSRR_G_DPS_PER_50MV = 0.40
N_A_RMS_MG = 1.51
N_G_RMS_DPS = 0.09
RIPPLE_MV = 50.0                     # the rev-B in-band supply ripple

EPOCHS = ["factory", "production", "year1", "year2"]
# Fraction of the LIFETIME budget realised at each epoch. This schedule is a
# MODELLING CHOICE (nothing published gives a path, only an endpoint); it is
# monotone, starts at zero and ends at the datasheet bound.
EPOCH_FRACTION = np.array([0.0, 0.20, 0.70, 1.00])

SEG_HOURS = 1.0                      # per-epoch carrier slice
NOISE_RISE_FACTORS = [1.0, 1.25, 1.5, 2.0]

DISCLOSURE = (
    "DISCLOSED-SYNTHETIC AGING on a REAL carrier. Carrier: TUM VI imu-static "
    "(Schubert et al. 2018, CC-BY-4.0), a real stationary MEMS log -- all noise, "
    "bias instability and temperature behaviour are measured. INJECTED: a bounded "
    "lifetime bias walk whose ENDPOINT is the Bosch BMI270 published over-lifetime "
    "zero-g offset (+/-20 mg) and zero-rate offset (+/-0.5 dps); the PATH between "
    "epochs is a modelling choice. No dataset of repeated calibrations across a "
    "device's life exists under a commercial-safe licence, so no result here is a "
    "measurement of real aging."
)


def _static_path():
    p = os.environ.get("TUMVI_STATIC_NPY") or str(
        Path.home() / ".cache" / "nvmt" / "tumvi" / "dataset-calib-imu-static2_prefix.npy")
    p = Path(os.path.expanduser(p))
    if not p.exists():
        raise DatasetNotFoundError(p, (
            "TUM VI imu-static not found. It is the REAL CARRIER for the aging demo and "
            "there is no substitute on disk -- this emitter will not fall back to a "
            "synthetic carrier, because that would make the whole artifact synthetic "
            "without saying so. Fetch a prefix (CC-BY-4.0):\n"
            "  mkdir -p ~/.cache/nvmt/tumvi && curl -L -r 0-259999999 -o \\\n"
            "    ~/.cache/nvmt/tumvi/dataset-calib-imu-static2_prefix.npy \\\n"
            "    https://cdn2.vision.in.tum.de/tumvi/imu_static/dataset-calib-imu-static2.npy"))
    return p


def _carrier():
    s = load_tumvi_imu_static(_static_path())
    return s


def _epoch_bias(rng):
    """Per-axis bias at each epoch, in SI. Endpoint drawn uniformly inside the
    datasheet lifetime bound (sign included, since a part may age either way);
    intermediate epochs follow EPOCH_FRACTION."""
    a_end = rng.uniform(-OFF_A_LIFE_MG, OFF_A_LIFE_MG, 3) * MG
    g_end = rng.uniform(-OMEGA_OL_DPS, OMEGA_OL_DPS, 3) * DPS
    return (EPOCH_FRACTION[:, None] * a_end[None, :],
            EPOCH_FRACTION[:, None] * g_end[None, :])


# ==========================================================================
# D1
# ==========================================================================
def compute_lifetime():
    s = _carrier()
    fs = s.fs_hz
    n_seg = int(SEG_HOURS * 3600 * fs) if not FAST else int(600 * fs)
    if len(s.t) < n_seg * len(EPOCHS):
        n_seg = len(s.t) // len(EPOCHS)
    rng = np.random.default_rng(SEED)
    ab, gb = _epoch_bias(rng)

    tau_ref = None
    sig_aged_g, sig_clean_g = [], []
    sig_aged_a, sig_clean_a = [], []
    est_a, est_g = [], []
    arw_aged, arw_clean = [], []
    for k in range(len(EPOCHS)):
        sl = slice(k * n_seg, (k + 1) * n_seg)
        acc, gyr = s.accel[sl].copy(), s.gyro[sl].copy()
        acc_aged, gyr_aged = acc + ab[k], gyr + gb[k]
        # Allan on axis 0 (arbitrary but FIXED; the claim is about the curve's
        # response to the injection, and the same axis carries both arms).
        for arr, out in ((gyr[:, 0], sig_clean_g), (gyr_aged[:, 0], sig_aged_g),
                         (acc[:, 0], sig_clean_a), (acc_aged[:, 0], sig_aged_a)):
            tau, sg = overlapping_allan_deviation(arr, 1.0 / fs, n_taus=60)
            tau_ref = tau if tau_ref is None else tau_ref
            out.append(sg)
        arw_clean.append(fit_allan_slopes(tau_ref, sig_clean_g[-1])["white_noise_at_1s"])
        arw_aged.append(fit_allan_slopes(tau_ref, sig_aged_g[-1])["white_noise_at_1s"])
        # Ch2's stillness-gated bias estimate: the mean over a genuinely still
        # window. The whole log is stationary, so the whole slice is the window.
        est_a.append(acc_aged.mean(axis=0) - acc.mean(axis=0))
        est_g.append(gyr_aged.mean(axis=0) - gyr.mean(axis=0))

    sig_aged_g = np.array(sig_aged_g); sig_clean_g = np.array(sig_clean_g)
    sig_aged_a = np.array(sig_aged_a); sig_clean_a = np.array(sig_clean_a)
    est_a = np.array(est_a); est_g = np.array(est_g)

    # THE TWO NUMBERS THE CLAIM RESTS ON, side by side:
    #   (1) how much the INJECTION moves an epoch's own Allan curve (paired);
    #   (2) how much the four epochs' curves differ from each other ANYWAY,
    #       purely because they are different hours of the same log.
    inj_rel = np.abs(sig_aged_g - sig_clean_g) / sig_clean_g
    seg_rel = (sig_clean_g.max(axis=0) - sig_clean_g.min(axis=0)) / sig_clean_g.mean(axis=0)

    # bias recovery error, in datasheet units
    rec_a_mg = np.abs(est_a - ab) / MG
    rec_g_dps = np.abs(est_g - gb) / DPS

    return {
        "span": (f"TUM VI imu-static, the first {len(EPOCHS)} non-overlapping "
                 f"{n_seg/fs/3600:.2f} h slices of a {len(s.t)/fs/3600:.2f} h stationary "
                 f"log ({len(s.t)} samples at {fs:.3f} Hz), one slice per lifetime epoch. "
                 "Allan deviation on gyro/accel AXIS 0 only. Each epoch is computed TWICE, "
                 "with and without the injected bias, on the SAME slice -- a paired "
                 "contrast, so the injection is the only difference between the arms."),
        "seed": np.array(SEED),
        "disclosure": DISCLOSURE,
        "definitions": json.dumps({
            "epochs": "factory / production / year1 / year2, at the fractions of the "
                      "datasheet lifetime budget in `epoch_fraction`. The FRACTIONS are a "
                      "modelling choice; the ENDPOINT is the published bound.",
            "injection_relative_change": "|sigma_A(aged) - sigma_A(clean)| / sigma_A(clean) "
                                         "at each tau, PAIRED within an epoch. This is what "
                                         "the injection does to the curve.",
            "segment_relative_spread": "(max - min) / mean of sigma_A(clean) ACROSS the four "
                                       "epochs at each tau. This is what different hours of "
                                       "the same stationary log do to the curve anyway. The "
                                       "claim is that the first is far below the second.",
            "bias_recovery_error": "|stillness-gated estimate - injected bias|, in the "
                                   "datasheet's own units (mg, dps). The estimator is the "
                                   "plain mean over the still window (Ch2's gate, with the "
                                   "gate trivially satisfied because the log is stationary).",
            "carrier_caveat": "TUM VI's accelerometer is uncalibrated raw output: the "
                              "stationary |a| is about 10.6 m/s^2, not g. Every quantity here "
                              "is a DIFFERENCE against the same carrier, so the scale error "
                              "cancels; no absolute accelerometer number should be read off.",
        }),
        # HOW_TO_READ (added 2026-08-22 on imu-mems-expert's flag, and it is a GUARD rather
        # than a note). Two of the three families of scalar in this cache are IDENTITIES BY
        # CONSTRUCTION, not measurements, and both are near-zero, which is exactly the shape a
        # reader mistakes for an impressive experimental result. Encoding the constraint in the
        # ARTIFACT rather than in one consumer's prose is the banked rule: a prose guard
        # protects one sentence, an artifact guard protects every future consumer.
        "how_to_read": json.dumps({
            "allan_injection_rel_change_*": (
                "NOT A MEASUREMENT, AND NOT A FINDING. The injected quantity is a CONSTANT "
                "bias and the Allan deviation is built on DIFFERENCES of averaged samples, so "
                "a constant cancels identically. This number is therefore near zero as a "
                "matter of arithmetic and would be near zero for any constant, any carrier and "
                "any injection magnitude. Never quote it as evidence that 'aging is invisible "
                "to Allan variance' on its own: the only quotable form pairs it with "
                "`allan_segment_rel_spread_*`, which is the MEASURED repeatability of the same "
                "curve across different hours of the same undisturbed stationary log and is "
                "the bar any claimed effect has to clear. The contrast is the result; this "
                "number alone is the definition of the estimator."),
            "bias_recovery_err_*": (
                "NOT A MEASUREMENT, AND NOT A FINDING. The estimator is the plain mean over a "
                "still window and the log is stationary, so recovering an injected CONSTANT to "
                "numerical precision is the same identity read the other way round. A small "
                "value here says the arithmetic is right; it says nothing about whether a "
                "fielded device could recover a real bias, which depends on the still window "
                "existing, on temperature, and on the drift not being constant. Do not print "
                "it as an accuracy claim for the calibrator."),
            "WHAT IS ACTUALLY MEASURED HERE": (
                "`allan_segment_rel_spread_*` (the curve's own repeatability across four real "
                "hours of one stationary log) and, in the companion cache "
                "11_aging_noise_floor, the ASYMMETRY between what a bias does to the "
                "white-noise term and what a raised noise floor does to it. Those two are "
                "experimental content. The two families above are not."),
        }),
        "epochs": np.array(EPOCHS),
        "epoch_fraction": EPOCH_FRACTION,
        "fs_hz": np.array(fs),
        "n_samples_per_epoch": np.array(n_seg),
        "segment_hours": np.array(n_seg / fs / 3600.0),
        "tau_s": tau_ref,
        "sigma_gyro_clean_rad_s": sig_clean_g, "sigma_gyro_aged_rad_s": sig_aged_g,
        "sigma_accel_clean_ms2": sig_clean_a, "sigma_accel_aged_ms2": sig_aged_a,
        "injected_accel_bias_mg": ab / MG, "injected_gyro_bias_dps": gb / DPS,
        "estimated_accel_bias_mg": est_a / MG, "estimated_gyro_bias_dps": est_g / DPS,
        "bias_recovery_err_accel_mg": rec_a_mg, "bias_recovery_err_gyro_dps": rec_g_dps,
        "arw_clean_rad_s": np.array(arw_clean), "arw_aged_rad_s": np.array(arw_aged),
        # headline scalars
        "allan_injection_rel_change_max": np.array(float(np.max(inj_rel))),
        "allan_injection_rel_change_p50": np.array(float(np.percentile(inj_rel, 50))),
        "allan_segment_rel_spread_max": np.array(float(np.max(seg_rel))),
        "allan_segment_rel_spread_p50": np.array(float(np.percentile(seg_rel, 50))),
        "arw_rel_change_max": np.array(float(np.max(
            np.abs(np.array(arw_aged) - np.array(arw_clean)) / np.array(arw_clean)))),
        "bias_recovery_err_accel_mg_max": np.array(float(np.max(rec_a_mg))),
        "bias_recovery_err_gyro_dps_max": np.array(float(np.max(rec_g_dps))),
        "injected_accel_bias_mg_max_abs": np.array(float(np.max(np.abs(ab / MG)))),
        "injected_gyro_bias_dps_max_abs": np.array(float(np.max(np.abs(gb / DPS)))),
        "datasheet_off_a_life_mg": np.array(OFF_A_LIFE_MG),
        "datasheet_omega_ol_dps": np.array(OMEGA_OL_DPS),
    }


# ==========================================================================
# D2
# ==========================================================================
HW_TRIALS = ["01_undisturbed_slow_rotation_A", "06_undisturbed_fast_rotation_A",
             "10_undisturbed_slow_translation_A", "15_undisturbed_fast_translation_A",
             "19_undisturbed_slow_combined_240s", "21_undisturbed_fast_combined",
             "04_undisturbed_slow_rotation_with_breaks_A",
             "13_undisturbed_slow_translation_with_breaks_A"]


def compute_hw_revision():
    """Inject the rev-B supply-ripple offset into REAL trials and MEASURE what it
    costs end to end, instead of assuming a coupling constant."""
    from sim.wmm import berlin_field                       # noqa: F401 (documents the site)
    import importlib.util
    u2_spec = importlib.util.spec_from_file_location(
        "ch11_u2", HERE / "11_notruth_metrics.py")
    u2 = importlib.util.module_from_spec(u2_spec)
    u2_spec.loader.exec_module(u2)

    trials = HW_TRIALS[:3] if FAST else HW_TRIALS
    rng = np.random.default_rng(SEED + 1)
    # rev B = one extra in-band ripple rail; per the datasheet's PSRR figures that
    # buys a FIXED offset. Sign is a per-device draw (the datasheet gives magnitude).
    off_a = PSRR_A_MG_PER_50MV * MG
    off_g = PSRR_G_DPS_PER_50MV * DPS

    rows = []
    for name in trials:
        g, a, m, mv, opt, fs = pop.load(name)
        if FAST:
            i0 = int(np.argmax(mv)); i1 = min(len(g), i0 + 20000)
            g, a, m, mv, opt = g[i0:i1], a[i0:i1], m[i0:i1], mv[i0:i1], opt[i0:i1]
        sgn_a = rng.choice([-1.0, 1.0], 3)
        sgn_g = rng.choice([-1.0, 1.0], 3)
        for rev, da, dg in (("A", np.zeros(3), np.zeros(3)),
                            ("B", sgn_a * off_a, sgn_g * off_g)):
            aa, gg = a + da, g + dg
            q = MEKF().run(gg, aa, m, fs)
            tot, hdg, inc, valid = pop.broad_errors_deg(q, opt, mv)
            rmse = float(np.sqrt(np.nanmean(tot[valid] ** 2)))
            # per-device HEALTH scalar: mean gyro over IMU-detected still episodes
            sm = u2.still_mask(gg, aa)
            eps = u2.episodes(sm, fs)
            if eps:
                idx = np.concatenate([np.arange(i0_, i1_) for i0_, i1_ in eps])
                health_g = float(np.linalg.norm(gg[idx].mean(axis=0)) / DPS)
                health_a = float(np.linalg.norm(aa[idx].mean(axis=0) - a[idx].mean(axis=0)) / MG)
            else:
                health_g = float("nan"); health_a = float("nan")
            rows.append((name, rev, rmse, health_g, health_a, int(sm.sum())))
            print(f"  {name:44s} rev{rev}  RMSE {rmse:6.2f} deg  "
                  f"still-gyro {health_g:6.3f} dps", flush=True)

    revs = np.array([r[1] for r in rows])
    rmse = np.array([r[2] for r in rows])
    hg = np.array([r[3] for r in rows])
    A, B = revs == "A", revs == "B"

    def auc(x, ma, mb):
        """Mann-Whitney AUC over ALL rev-A x rev-B pairs: P(a rev-B session scores
        above a rev-A session), ties counted as a half. 0.5 = the two revisions are
        indistinguishable on this metric; 1.0 = perfectly separated.

        Deliberately POOLED rather than paired. The paired difference within one
        trial is the exact coupling and would separate trivially; what a fleet
        operator actually sees is one population of rev-A sessions against another
        of rev-B sessions, with trial-to-trial variance in between. That is the
        comparison the accuracy-telemetry claim is about."""
        xa = x[ma][np.isfinite(x[ma])]
        xb = x[mb][np.isfinite(x[mb])]
        if len(xa) == 0 or len(xb) == 0:
            return float("nan")
        gt = (xb[None, :] > xa[:, None]).astype(float) + \
             0.5 * (xb[None, :] == xa[:, None]).astype(float)
        return float(gt.mean())

    auc_acc = auc(rmse, A, B)
    auc_health = auc(hg, A, B)
    # The REAL scale the accuracy metric has to beat: BROAD's own trial-to-trial
    # spread for this filter, from U1. Not assumed -- measured.
    u1 = np.load(REPO_FIGDATA / "11_lab_vs_field.npz", allow_pickle=True)
    pop_rmse = np.asarray(u1["EKF_thischapter__per_trial_total_rmse_deg"], float)
    session_spread = float(np.std(pop_rmse))
    effect = float(np.mean(rmse[B]) - np.mean(rmse[A]))

    return {
        "span": (f"{len(trials)} undisturbed BROAD trials, each run TWICE through the "
                 "book's MEKF: rev A = the trial as recorded, rev B = the same trial with "
                 "a fixed per-axis offset added to accel and gyro (sign drawn per device, "
                 "magnitude from the BMI270 PSRR figures at 50 mV). Same trials, same "
                 "filter, same gains, same error metric -- the rail is the only difference. "
                 "The session-to-session spread it is compared against is the measured "
                 "spread of the same filter over all 39 BROAD trials (11_lab_vs_field)."),
        "seed": np.array(SEED + 1),
        "disclosure": DISCLOSURE + " In D2 the CARRIER TRIALS and the trial-to-trial "
                                   "spread are real BROAD measurements; the injected rev-B "
                                   "offset is the datasheet PSRR figure, applied as a "
                                   "constant.",
        "definitions": json.dumps({
            "rev_B": f"a constant offset of {PSRR_A_MG_PER_50MV} mg (accel) and "
                     f"{PSRR_G_DPS_PER_50MV} dps (gyro) per axis, the BMI270 PSRR figures "
                     f"for {RIPPLE_MV} mV of in-band supply ripple. Sign per axis per "
                     "device; the datasheet publishes a magnitude, not a sign.",
            "auc": "Mann-Whitney AUC = P(a rev-B session scores above a rev-A session). "
                   "0.5 means the two revisions are indistinguishable on that metric.",
            "accuracy_metric": "per-session total attitude RMSE (deg) -- what an accuracy "
                               "telemetry series carries.",
            "health_metric": "NORM of the mean gyro over IMU-detected still episodes, in "
                             "dps -- what a per-sensor health telemetry series carries. "
                             "CAVEAT, stated because the AUC looks better than the evidence: "
                             "a random-sign offset added on top of a smaller baseline inflates "
                             "a NORM almost by construction, and n is 8 per arm, so this "
                             "supports 'the health scalar separates the revisions cleanly' and "
                             "NOT a quoted AUC of 1.0 as an achievable operating point. The "
                             "norm is nonetheless the operationally honest choice: a fleet "
                             "monitor thresholds |bias|, it does not know the sign it should "
                             "have expected.",
            "session_spread": "std of the per-trial RMSE of the SAME filter across all 39 "
                              "BROAD trials. The number the hardware effect must beat to be "
                              "visible in an accuracy series. MEASURED, not assumed.",
            "MIXED_KIND_WARNING": "the DC supply-drift coefficient (0.5 mg/V) and the AC "
                                  "rejection figure (8 mg/50 mV) are different quantities "
                                  "and their ratio is meaningless; only the AC figure is "
                                  "used here.",
        }),
        # HOW_TO_READ (added 2026-08-22 on the figure author's flag, verified in this file
        # before writing: the accel health scalar at the `health_a` line above is computed as
        # a DIFFERENCE against the same trial's UNMODIFIED accelerometer). Same class of guard
        # as the one in D1: a key that is an identity by construction, sitting in a table of
        # keys that are measurements, is a trap for the next consumer.
        "how_to_read": json.dumps({
            "row_still_accel_mg": (
                "NOT A MEASUREMENT AND NOT A HEALTH SIGNAL. It is computed as the norm of "
                "(this arm's still-window mean accel MINUS the same trial's unmodified "
                "still-window mean accel), so the carrier cancels exactly and what is left is "
                "the injection itself. It is therefore identically 0.0 on every rev-A row and "
                f"identically {PSRR_A_MG_PER_50MV * 3 ** 0.5:.3f} mg on every rev-B row, which "
                f"is the norm of a {PSRR_A_MG_PER_50MV} mg per-axis offset on three axes. It "
                "varies across NO trial because it cannot. Read it as a ROUND-TRIP CHECK that "
                "the injection landed at the intended magnitude, which is the only thing it "
                "can tell you. Quoting it as evidence that the revisions separate would be "
                "quoting the experiment's own input back as its output."),
            "row_still_gyro_dps": (
                "THIS one is the measurement, and the asymmetry with the accel row is "
                "deliberate rather than an oversight. It is the ABSOLUTE norm of the mean gyro "
                "over the still episodes, not a difference, so it carries the trial's own "
                "gyroscope bias plus the injection and it varies from trial to trial in both "
                "arms. `auc_health_still_gyro` is computed from THIS key and never from the "
                "accel one. The accel scalar has to be differenced because gravity dominates "
                "the accelerometer's still-window mean, which is exactly why it ends up with "
                "no measurement content left."),
            "WHERE THE SEPARATION CLAIM COMES FROM": (
                "`auc_health_still_gyro` (from `row_still_gyro_dps`) against `auc_accuracy` "
                "(from `row_rmse_deg`), both over 8 real trials per arm, with the caveat in "
                "`definitions.health_metric` attached: a random-sign offset on a smaller "
                "baseline inflates a norm almost by construction, so this supports 'the health "
                "scalar separates the revisions cleanly' and NEVER a quoted AUC of 1.0 as an "
                "achievable operating point."),
        }),
        "trials": np.array(trials),
        "row_trial": np.array([r[0] for r in rows]),
        "row_rev": revs, "row_rmse_deg": rmse,
        "row_still_gyro_dps": hg,
        "row_still_accel_mg": np.array([r[4] for r in rows]),
        "row_still_samples": np.array([r[5] for r in rows]),
        "auc_accuracy": np.array(auc_acc),
        "auc_health_still_gyro": np.array(auc_health),
        "rev_effect_on_rmse_deg": np.array(effect),
        "session_spread_rmse_deg": np.array(session_spread),
        "effect_over_spread": np.array(effect / session_spread if session_spread else np.nan),
        "mean_rmse_revA_deg": np.array(float(np.mean(rmse[A]))),
        "mean_rmse_revB_deg": np.array(float(np.mean(rmse[B]))),
        "mean_still_gyro_revA_dps": np.array(float(np.nanmean(hg[A]))),
        "mean_still_gyro_revB_dps": np.array(float(np.nanmean(hg[B]))),
        "psrr_accel_mg_per_50mv": np.array(PSRR_A_MG_PER_50MV),
        "psrr_gyro_dps_per_50mv": np.array(PSRR_G_DPS_PER_50MV),
        "claim_accuracy_fails_to_separate": np.array(bool(abs(auc_acc - 0.5) < 0.25)),
        "claim_health_separates": np.array(bool(auc_health > 0.85)),
    }


# ==========================================================================
# D3
# ==========================================================================
def compute_noise_floor():
    s = _carrier()
    fs = s.fs_hz
    n = int((600 if FAST else 3600) * fs)
    n = min(n, len(s.t))
    gyr = s.gyro[:n, 0].copy()
    rng = np.random.default_rng(SEED + 2)

    tau, sig0 = overlapping_allan_deviation(gyr, 1.0 / fs, n_taus=60)
    base = fit_allan_slopes(tau, sig0)["white_noise_at_1s"]

    # arm 1: the D1 lifetime bias aging, at the full datasheet bound
    aged = gyr + OMEGA_OL_DPS * DPS
    tau_a, sig_a = overlapping_allan_deviation(aged, 1.0 / fs, n_taus=60)
    arw_aged = fit_allan_slopes(tau_a, sig_a)["white_noise_at_1s"]

    # arm 2: a noise-FLOOR rise. Modelled as extra white noise raising the total
    # RMS by the stated factor -- the substrate/hermeticity signature, whose SIZE
    # is a modelling choice (the datasheet publishes the healthy floor, not a
    # degraded one).
    sigma_base = float(np.std(gyr))
    arws, sigs = [], []
    for f in NOISE_RISE_FACTORS:
        extra = np.sqrt(max(f ** 2 - 1.0, 0.0)) * sigma_base
        noisy = gyr + rng.normal(0.0, extra, size=n) if extra > 0 else gyr.copy()
        t2, s2 = overlapping_allan_deviation(noisy, 1.0 / fs, n_taus=60)
        arws.append(fit_allan_slopes(t2, s2)["white_noise_at_1s"])
        sigs.append(s2)

    arws = np.array(arws)
    return {
        "span": (f"TUM VI imu-static, the first {n/fs/3600:.2f} h of the stationary log, "
                 "gyro axis 0. One arm adds the full datasheet lifetime zero-rate offset "
                 "(a pure bias); the other adds white noise raising the RMS by each factor "
                 "in `noise_rise_factors`. Same carrier, same estimator, same tau grid."),
        "seed": np.array(SEED + 2),
        "disclosure": DISCLOSURE + " In D3 the SIZE of the noise-floor rise is a modelling "
                                   "choice: the datasheet publishes the healthy noise floor "
                                   "(0.09 dps-rms gyro), not a degraded one.",
        "definitions": json.dumps({
            "white_noise_at_1s": "sigma_A(tau=1 s) from the Allan curve -- the angle-random-"
                                 "walk / white-noise term, in rad/s.",
            "noise_rise_factor": "the factor by which the total sample RMS is raised by "
                                 "added white noise. 1.0 is the untouched carrier.",
            "the_contrast": "a bias at the full lifetime bound must leave this estimate "
                            "essentially unmoved, while a noise-floor rise must move it "
                            "roughly proportionally. That asymmetry is the whole reason a "
                            "noise floor is a low-false-positive flag.",
        }),
        "tau_s": tau,
        "sigma_base_rad_s": sig0,
        "sigma_aged_rad_s": sig_a,
        "sigma_noisy_rad_s": np.array(sigs),
        "noise_rise_factors": np.array(NOISE_RISE_FACTORS),
        "arw_base_rad_s": np.array(base),
        "arw_aged_rad_s": np.array(arw_aged),
        "arw_noisy_rad_s": arws,
        "arw_rel_change_under_aging": np.array(float(abs(arw_aged - base) / base)),
        "arw_rel_change_under_noise_x2": np.array(float(abs(arws[-1] - base) / base)),
        "gyro_rms_dps_carrier": np.array(float(np.std(gyr) / DPS)),
        "datasheet_gyro_rms_dps": np.array(N_G_RMS_DPS),
    }


# ==========================================================================
def _emit(name, fn, unit, extra_prov=None):
    d = cache.cache(name, fn)
    prov = {
        "unit": unit,
        "script": "book/code/ch11/11_aging.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "data_source": {
            "kind": "real carrier + disclosed-synthetic injection",
            "dataset": "TUM VI imu-static (Schubert et al. 2018) and/or BROAD "
                       "(Laidig et al. 2021)",
            "citation": "Schubert, Goll, Demmel, Usenko, Stueckler, Cremers, IROS 2018 "
                        "(TUM VI, CC-BY-4.0); Laidig, Caruso, Cereatti, Seel, Data 6(7):72, "
                        "2021, doi:10.3390/data6070072 (BROAD, CC-BY-4.0)",
            "license": "CC-BY-4.0",
            "injection_bounds": "Bosch BMI270 datasheet BST-BMI270-DS000 "
                                "(`bosch2026bmi270`): Off_A,life +/-20 mg, Omega_oL "
                                "+/-0.5 dps, PSRR 8 mg / 0.40 dps per 50 mV",
            "disclosure": str(d["disclosure"]),
        },
        "seed": int(np.asarray(d["seed"])),
        "span": str(d["span"]),
        "definitions": json.loads(str(d["definitions"])),
        # Surfaced in the sidecar too, not only inside the .npz: a reader auditing a printed
        # number opens the sidecar, and a guard that only exists in the binary is a guard that
        # only fires for readers who already knew to look.
        **({"how_to_read": json.loads(str(d["how_to_read"]))} if "how_to_read" in d else {}),
        "headline_numbers": {k: float(np.asarray(d[k])) for k in sorted(d)
                             if np.asarray(d[k]).shape == () and
                             np.asarray(d[k]).dtype.kind in "fiub"},
        "git_commit": _git_commit(),
    }
    if extra_prov:
        prov.update(extra_prov)
    (FIGDATA / f"{name}.prov.json").write_text(json.dumps(prov, indent=2))
    return d


def main():
    print(f"=== 11_aging (FAST={FAST}) ===")
    print(DISCLOSURE + "\n")

    print("-- D1: lifetime bias aging vs the Allan curve --")
    d1 = _emit("11_aging_lifetime", compute_lifetime, "Ch11 U4/D1 (lifetime bias aging)")

    def s1(k):
        return float(np.asarray(d1[k]))
    print(f"  injected bias, max |.|      {s1('injected_accel_bias_mg_max_abs'):6.2f} mg  /  "
          f"{s1('injected_gyro_bias_dps_max_abs'):6.3f} dps   "
          f"(datasheet bound {OFF_A_LIFE_MG:.0f} mg / {OMEGA_OL_DPS} dps)")
    print(f"  Allan curve moved BY THE INJECTION   P50 {s1('allan_injection_rel_change_p50'):.2e}"
          f"   max {s1('allan_injection_rel_change_max'):.2e}   (relative)")
    print(f"  Allan curve differs BETWEEN EPOCHS   P50 {s1('allan_segment_rel_spread_p50'):.2e}"
          f"   max {s1('allan_segment_rel_spread_max'):.2e}   (relative, no injection)")
    print(f"  white-noise term, relative change under aging  {s1('arw_rel_change_max'):.2e}")
    print(f"  stillness-gated bias RECOVERY error, max       "
          f"{s1('bias_recovery_err_accel_mg_max'):.3e} mg  /  "
          f"{s1('bias_recovery_err_gyro_dps_max'):.3e} dps")
    print("  READING IT: the injection moves the Allan curve by far less than different")
    print("  hours of the same stationary log move it anyway, so nothing in that plot is")
    print("  attributable to aging -- while the stillness-gated estimate recovers the")
    print("  injected bias essentially exactly. The monitor you already built is the")
    print("  aging monitor; the Allan plot is not.\n")

    print("-- D2: a hardware revision, seen by accuracy telemetry vs by health telemetry --")
    d2 = _emit("11_aging_hw_revision", compute_hw_revision,
               "Ch11 U4/D2 (hardware revision visibility)")

    def s2(k):
        return float(np.asarray(d2[k]))
    print(f"  mean session RMSE   rev A {s2('mean_rmse_revA_deg'):6.3f} deg   "
          f"rev B {s2('mean_rmse_revB_deg'):6.3f} deg   "
          f"effect {s2('rev_effect_on_rmse_deg'):+.3f} deg")
    print(f"  measured session-to-session spread (39 BROAD trials) "
          f"{s2('session_spread_rmse_deg'):.3f} deg  "
          f"=> effect is {abs(s2('effect_over_spread')):.3f} of one spread")
    print(f"  AUC on the ACCURACY metric        {s2('auc_accuracy'):.3f}   (0.5 = invisible)")
    print(f"  AUC on the HEALTH metric          {s2('auc_health_still_gyro'):.3f}")
    print(f"  mean still-gyro   rev A {s2('mean_still_gyro_revA_dps'):.4f} dps   "
          f"rev B {s2('mean_still_gyro_revB_dps'):.4f} dps")

    print("\n-- D3: the noise floor is quiet under aging and loud under degradation --")
    d3 = _emit("11_aging_noise_floor", compute_noise_floor,
               "Ch11 U4/D3 (noise-floor signature)")

    def s3(k):
        return float(np.asarray(d3[k]))
    print(f"  white-noise term, relative change under a full-bound BIAS   "
          f"{s3('arw_rel_change_under_aging'):.2e}")
    print(f"  white-noise term, relative change under a 2x NOISE floor    "
          f"{s3('arw_rel_change_under_noise_x2'):.2e}")
    for f, a in zip(np.asarray(d3["noise_rise_factors"]), np.asarray(d3["arw_noisy_rad_s"])):
        print(f"     rise x{float(f):.2f}  ->  ARW {float(a):.3e} rad/s "
              f"({float(a)/s3('arw_base_rad_s'):.3f}x baseline)")

    # ---- the claim checks, AFTER the caches are on disk ----
    print("\n-- CLAIM CHECKS (the cache is already written; a failure here means the")
    print("   figure's claim died, not that the data is unusable) --")
    ok_acc = bool(np.asarray(d2["claim_accuracy_fails_to_separate"]))
    ok_health = bool(np.asarray(d2["claim_health_separates"]))
    print(f"   D2(a) accuracy telemetry FAILS to separate the revisions : {ok_acc}")
    print(f"   D2(b) health  telemetry DOES  separate the revisions     : {ok_health}")
    problems = []
    if not ok_acc:
        problems.append(f"D2(a) SEPARATED (AUC {s2('auc_accuracy'):.3f}): the claim that an "
                        "accuracy series cannot find a hardware regression no longer holds "
                        "on this data. The figure and its prose must change.")
    if not ok_health:
        problems.append(f"D2(b) did NOT separate (AUC {s2('auc_health_still_gyro'):.3f}): the "
                        "health-telemetry half of the claim failed. The figure and its prose "
                        "must change.")
    if problems:
        raise AssertionError("\n  ".join(["Ch11 U4/D2 claim check FAILED:"] + problems))
    print("\nDone.")


def _git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(CODE_DIR),
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


if __name__ == "__main__":
    main()
