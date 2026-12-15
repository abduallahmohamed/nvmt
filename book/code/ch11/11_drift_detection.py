#!/usr/bin/env python3
"""Ch11 `sec:pa-shift`: would a truth-free monitor have noticed the shift?

DETECTION STATISTICS ONLY. This is the binding constraint (CH11-R2) and it is not a
style preference: Ch8 prints, in `sec:mm-capacity`, a named list of cross-source and
mount comparisons that were NEVER RUN. An error number produced here would quietly
falsify that printed statement. So this script computes how DETECTABLE a population
shift is and never how much error it causes. There is no truth term anywhere in it, by
construction rather than by discipline -- none of the three tiers can see one.

POPULATIONS (CH11-R2, and Neo's scan corrects the dispatch here). TWO CORRECTIONS to
an earlier version of this docstring, both of which were FALSE and both of which would
have travelled into prose (comments-are-text rule):
  reference = one Earable mount, chosen as the baseline for this comparison. It is NOT
              "the mount Ch8's model was fitted on": Ch8's model was fitted on ULISS,
              and Earable is EVAL-ONLY under R4.3. Calling it the training mount would
              have implied a training relationship that does not exist and would have
              contradicted R4.3 in the same breath.
  shifted   = the OTHER mounts of the Earable corpus, recorded SIMULTANEOUSLY on the
              same motion. Simultaneity fixes the MOTION, not everything else: the
              mounts differ in device (im948 vs dot vs iphone), in sampling rate, and
              in body location at once, so a detector that fires is responding to the
              whole package and NOT to placement alone. An earlier docstring said "only
              the mount moves", which is not true of this corpus and would have licensed
              a placement-specific reading the data cannot support.
  Earable is EVAL-ONLY under R4.3. A detection demo TRAINS NOTHING, so it complies.
  ULISS CANNOT SERVE HERE and the dispatch's suggestion of "ULISS carry-mode subsets"
  is not available: the cleared ULISS pool is ONE carry mode, so it has no shifted
  population to offer. Neo flagged this in his scan and the canon in `_shared.md`
  agrees; this script follows the canon.

THREE TIERS, all truth-free. NOTE THE HONEST LIMITATION FIRST: this corpus offers no
deployed-model outputs and no model representation, so all three tiers below read THE
SAME eight hand-computed window descriptors. The three-tier PRESCRIPTION is demonstrated
at one level of the stack, not at three, and T1-vs-T2 is a comparison of TESTS, not of
representations.
  T1  the eight input scalars ONE AT A TIME (specific-force percentiles, gyro energy,
      dominant cadence, sample-gap statistics): population stability index plus a
      two-sample Kolmogorov-Smirnov test with a Sidak multiplicity correction.
  T2  THE SAME EIGHT, JOINTLY: maximum mean discrepancy against a permutation null, so
      no distributional assumption. NOT "the model's own feature space" -- no model is
      involved anywhere in this script (nothing is fitted here at all), and Ch8's motion
      model consumes a window of conditioned inertial SAMPLES, not these eight scalars.
      So this is NOT a demonstration of the Rabanser reduce-then-test recipe, which is a
      claim about reducing with a DEPLOYED MODEL'S representation.
  T3  STAND-INS for the output tier: T3_COLS = (0, 3), i.e. two of the same INPUT
      columns. Not model outputs -- the corpus has none.
  RETIRED 2026-08-22 (Nova M3 via Neo): this block described T2 as "the model's own
  feature space" and T3 as "model OUTPUTS: increment magnitude and declared covariance",
  and a prose pass duly printed both, plus a conclusion crediting the reduce-then-test
  recommendation with a result this experiment cannot produce. A docstring is the half a
  prose-writing agent reads; it is checked against the code here (T1_COLS, T3_COLS and
  the MMD call are three lines away) and mirrored into the cache's `definitions.tiers`,
  which is what a consumer without the source sees.

MANDATORY NULL CONTROL: the same detectors on two disjoint halves of the SAME
population must not fire above alpha. Without that row the demo proves nothing -- it is
the same-diet rule applied to a detector rather than to an estimator. If the null
control DOES fire, that is the finding and it is reported as such.

Run:  python3 book/code/ch11/11_drift_detection.py    [NVMT_FAST=1]
Emits: book/figures/data/11_drift_detection{,_fast}.npz + .prov.json
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
sys.path.insert(0, str(CODE))
from sim import cache                                          # noqa: E402
from sim.loaders import earable as E                            # noqa: E402

DATA_DIR = cache.DATA_DIR
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SUFFIX = "_fast" if FAST else ""
SEED = 20260822
ALPHA = 0.05
N_PERM = 2000 if FAST else 10000        # Neo's floor is 10,000 for the shipped arm
WINDOW_S = 2.0
REFERENCE_MOUNT = "dot_a"
DP_EPSILON = 1.0                        # matches the sec:pa-privacy definitionbox
DP_BINS = 10                            # ... and its k. ASSERTED at use, never assumed:
                                        # a NaN-collapsed histogram silently made this 2.
DP_DRAWS = 20 if os.environ.get("NVMT_FAST", "0") == "1" else 200
# draws of the mechanism, for the floor AND for every population. An n=1 draw of a noisy
# quantity is not a measurement, and 20 is not enough either once the floor turns out to
# be strongly right-skewed (median 0.18 against a mean 0.32 with two draws near 1.3 on
# this corpus): the decision threshold is an UPPER QUANTILE of the floor, and a p95 from
# 20 draws is one order statistic.


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(CODE), text=True).strip()
    except Exception:
        return "unknown"


# --------------------------------------------------------------------------
def window_features(t, acc, gyr, fs, window_s=WINDOW_S):
    """Per-window, truth-free descriptors. NOTHING here can see a reference
    trajectory: every column is computable from the inertial stream a device already
    has, which is the whole point of a truth-free monitor."""
    n = int(window_s * fs)
    if n < 8:
        return np.zeros((0, 8))
    rows = []
    for i in range(0, len(t) - n, n):
        a = acc[i:i + n]
        g = gyr[i:i + n]
        am = np.linalg.norm(a, axis=1)
        gm = np.linalg.norm(g, axis=1)
        dt = np.diff(t[i:i + n])
        # dominant cadence from the specific-force magnitude spectrum
        sp = np.abs(np.fft.rfft(am - am.mean()))
        fr = np.fft.rfftfreq(len(am), d=1.0 / fs)
        band = (fr > 0.5) & (fr < 5.0)
        cad = float(fr[band][np.argmax(sp[band])]) if band.any() else 0.0
        rows.append([np.percentile(am, 50), np.percentile(am, 90), am.std(),
                     float(np.mean(gm ** 2)), np.percentile(gm, 90), cad,
                     float(np.median(dt)) if dt.size else 0.0,
                     float(np.max(dt) - np.min(dt)) if dt.size else 0.0])
    return np.asarray(rows, float).reshape(-1, 8)


def drop_nonfinite_windows(rows):
    """Drop feature rows with any non-finite entry; return (clean rows, n dropped).

    THIS IS NOT HOUSEKEEPING. The Earable stream carries short stretches of NaN
    samples, so a handful of windows per mount produce NaN descriptors -- 4 of 2145 in
    the reference mount, 62 of 2255 in im948_a. A single NaN poisons EVERY quantile of
    the column it lives in (`np.quantile` returns NaN for all eleven decile edges),
    which silently turned this script's 10-bin PSI into a TWO-bin one for the five
    accel/gyro columns; and it poisons the MMD kernel, where `nan >= nan` is False, so
    no permutation ever "beats" the observed statistic and the test returns the
    smallest p-value it can produce. Measured before the fix: the tier-2 p-value for
    both im948 mounts was the floor 1/(B+1) with an MMD of NaN, and the mandatory NULL
    CONTROL fired at that same floor whenever its subsample happened to catch a NaN row
    (it passed in the shipped cache by luck of the draw, not by calibration).

    A shipped device cannot report a NaN telemetry scalar either, so dropping the
    window is the operationally honest choice as well as the numerically necessary one.
    The count ships per mount so the drop is never invisible.
    """
    rows = np.asarray(rows, float).reshape(-1, 8)
    keep = np.isfinite(rows).all(axis=1)
    return rows[keep], int((~keep).sum())


FEATURE_NAMES = ("accel_mag_p50", "accel_mag_p90", "accel_mag_std", "gyro_energy",
                 "gyro_mag_p90", "cadence_hz", "sample_dt_median", "sample_dt_range")
T1_COLS = (0, 1, 2, 3, 4, 5, 6, 7)          # tier 1 = the raw-input scalars
T3_COLS = (0, 3)                            # tier 3 stand-ins: accel_mag_p50 +
                                            # gyro_energy. BOTH ARE INPUT COLUMNS;
                                            # this corpus has no model outputs.
                                            # (Said "magnitude + spread" until
                                            # 2026-08-22 -- col 3 is gyro energy,
                                            # the spread column is 2.)


def quantile_edges(ref, bins=10):
    """ONE definition of the reference's quantile bin edges, shared by `psi` and by the
    differential-privacy panel so the two can never disagree about k.

    Returns (edges, k). Two things it does that the inline version did not:
      * NON-FINITE VALUES ARE EXCLUDED FROM THE QUANTILES. One NaN in the column makes
        `np.quantile` return NaN for every edge, and `np.unique` then leaves exactly
        `[-inf, inf, nan]` -- three edges, which passes a `len(edges) < 3` guard and
        silently produces a TWO-bin histogram. That is how a "10-bin PSI" in this
        script became a 2-bin one for five of its eight columns.
      * The EFFECTIVE k is returned, not assumed. Genuine ties (a discrete-ish column
        such as `sample_dt_median`) legitimately collapse deciles, and the number of
        bins a divergence was computed over belongs beside the divergence.
    """
    ref = np.asarray(ref, float)
    ref = ref[np.isfinite(ref)]
    if ref.size < 2:
        return None, 0
    edges = np.quantile(ref, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    edges = np.unique(edges)
    if len(edges) < 3 or not np.isfinite(edges[1:-1]).all():
        return None, 0
    return edges, len(edges) - 1


def psi(ref, cur, bins=10):
    """Population stability index. Reported because it is what fleet telemetry
    dashboards actually use; the KS and permutation tests carry the significance.
    NaN when the reference cannot supply at least two usable bins -- which is a
    RESULT (the column is degenerate), never a silently coarsened histogram."""
    ref, cur = np.asarray(ref, float), np.asarray(cur, float)
    cur = cur[np.isfinite(cur)]
    if ref.size < 2 or cur.size < 2:
        return float("nan")
    edges, k = quantile_edges(ref, bins)
    if edges is None:
        return float("nan")
    r = np.histogram(ref[np.isfinite(ref)], edges)[0].astype(float) / max(
        int(np.isfinite(ref).sum()), 1)
    c = np.histogram(cur, edges)[0].astype(float) / max(len(cur), 1)
    r = np.clip(r, 1e-6, None); c = np.clip(c, 1e-6, None)
    return float(np.sum((c - r) * np.log(c / r)))


def sidak(p_min, k):
    """Sidak correction for taking the MINIMUM of `k` p-values.

    Taking min(p) over eight features and comparing it to alpha is an uncorrected
    multiple comparison: under the null it rejects at roughly 1-(1-alpha)^8 = 34 %, not
    5 %. That is not a subtlety here -- it is precisely what the mandatory null control
    caught on the first run (1 of 9 detectors firing on two halves of the SAME
    population). The fix belongs at the statistic, not in a caveat.
    """
    p_min = float(np.clip(p_min, 0.0, 1.0))
    return float(1.0 - (1.0 - p_min) ** int(k))


def ks_pvalue(a, b):
    """Two-sample Kolmogorov-Smirnov p-value (asymptotic), no SciPy dependency
    needed for the two-sample form at these sizes."""
    a, b = np.sort(np.asarray(a, float)), np.sort(np.asarray(b, float))
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return float("nan")
    allv = np.concatenate([a, b])
    cdfa = np.searchsorted(a, allv, side="right") / na
    cdfb = np.searchsorted(b, allv, side="right") / nb
    d = float(np.max(np.abs(cdfa - cdfb)))
    en = np.sqrt(na * nb / (na + nb))
    lam = (en + 0.12 + 0.11 / en) * d
    # THE SERIES IS BACKWARDS AT SMALL LAMBDA AND EXACTLY INVERTED AT ZERO. Every term
    # of 2*sum (-1)^(k-1) exp(-2 k^2 lam^2) tends to 1 as lam -> 0, so a truncation at
    # an EVEN number of terms sums to ~0 and the function returns p = 0 -- "maximally
    # significant" -- for two samples that are IDENTICAL. That is not a corner case
    # here: a constant or fully tied feature column (a fixed sample interval, say) gives
    # D = 0 exactly, and the mandatory null control duly reported a rejection on two
    # random halves of the SAME population in the fast arm. The true Kolmogorov tail is
    # 1 to within 5e-11 at lam = 0.2, so returning 1 below that is exact at double
    # precision and the truncated series is never evaluated where it does not converge.
    if lam < 0.2:
        return 1.0
    p = 2.0 * sum((-1) ** (k - 1) * np.exp(-2.0 * k * k * lam * lam)
                  for k in range(1, 101))
    return float(min(max(p, 0.0), 1.0))


MMD_MAX_N = 300          # per population, for the permutation test (disclosed in the cache)


def _rbf_kernel(Z, gamma=None):
    d2 = ((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1)
    if gamma is None:
        pos = d2[d2 > 0]
        gamma = 1.0 / max(float(np.median(pos)) if pos.size else 1.0, 1e-12)
    return np.exp(-gamma * d2), gamma


def _mmd2_from_K(K, ia, ib):
    Kaa = K[np.ix_(ia, ia)].sum()
    Kbb = K[np.ix_(ib, ib)].sum()
    Kab = K[np.ix_(ia, ib)].sum()
    m, n = len(ia), len(ib)
    return float(Kaa / (m * m) + Kbb / (n * n) - 2.0 * Kab / (m * n))


def mmd_permutation_pvalue(X, Y, n_perm, rng, max_n=MMD_MAX_N):
    """Permutation test on the MMD statistic, with the kernel computed ONCE.

    The permutation null is the honest one here: it assumes no distribution and it is
    what the shift-detection literature this section cites actually does. The
    implementation matters for whether Neo's B >= 10,000 floor is affordable at all --
    recomputing the kernel inside the loop is O(B n^2) kernel evaluations and simply
    does not finish on this corpus. Building the pooled Gram matrix once and permuting
    INDICES into it is the same test at a fraction of the cost.

    Populations are subsampled to `max_n` windows each (seeded) so the Gram matrix stays
    small; the subsample size ships in the cache, because a p-value from a permutation
    test is a statement about the sample it was computed on.
    """
    X, Y = np.asarray(X, float), np.asarray(Y, float)
    if len(X) > max_n:
        X = X[rng.choice(len(X), max_n, replace=False)]
    if len(Y) > max_n:
        Y = Y[rng.choice(len(Y), max_n, replace=False)]
    # standardise on the POOLED scale so no single large-variance column dominates
    Z = np.vstack([X, Y])
    sd = Z.std(0)
    sd[sd == 0] = 1.0
    Z = (Z - Z.mean(0)) / sd
    K, _gamma = _rbf_kernel(Z)
    m = len(X)
    ia0, ib0 = np.arange(m), np.arange(m, len(Z))
    obs = _mmd2_from_K(K, ia0, ib0)
    ge = 0
    N = len(Z)
    for _ in range(n_perm):
        idx = rng.permutation(N)
        if _mmd2_from_K(K, idx[:m], idx[m:]) >= obs:
            ge += 1
    return float((ge + 1) / (n_perm + 1)), float(obs)


def rr_gamma(epsilon, k):
    """The retention probability of k-ary randomized response, gamma = e^eps/(e^eps+k-1).
    Published as its own key: every other quantity in the privacy panel is a function
    of it, and the debiasing inversion below is exactly its inverse."""
    return float(np.exp(epsilon) / (np.exp(epsilon) + k - 1))


def randomized_response_hist(x, edges, epsilon, rng):
    """Local differential privacy on a per-device HISTOGRAM contribution, exactly the
    randomized-response mechanism the `sec:pa-privacy` definitionbox derives: each
    device reports its true bin with probability gamma = e^eps/(e^eps + k - 1), and
    otherwise a uniformly random one of the k-1 OTHER bins.

    Returns the RAW reported counts. They are BIASED towards uniform by construction
    and must not be compared against anything before `debias_rr_hist` inverts them --
    see that function for what happened when they were.

    THE "OTHER BINS" CLAUSE IS THE MECHANISM, NOT A DETAIL. An earlier version drew the
    replacement bin uniformly from ALL k bins while keeping gamma sized for the k-1
    form. That mechanism has report-probability ratio 1 + k e^eps/(k-1), which at
    eps = 1, k = 10 is 4.02 rather than e^1 = 2.72 -- i.e. it was LESS private than the
    epsilon it was labelled with, so every number derived from it understated the cost
    of the privacy it claimed to buy. The docstring already described the correct
    mechanism; the code did something else.
    """
    k = len(edges) - 1
    true_bin = np.clip(np.digitize(x, edges[1:-1]), 0, k - 1)
    keep = rng.random(len(true_bin)) < rr_gamma(epsilon, k)
    # a uniform draw over the k-1 OTHER bins: pick an offset in 1..k-1 and wrap
    other = (true_bin + rng.integers(1, k, size=len(true_bin))) % k
    noisy = np.where(keep, true_bin, other)
    return np.bincount(noisy, minlength=k).astype(float)


def debias_rr_hist(counts, epsilon):
    """Invert k-ary randomized response: the standard unbiased frequency estimator.

    With gamma = e^eps/(e^eps+k-1) the reported frequency of bin j has expectation
        E[f_j] = pi_j * gamma + (1 - pi_j) * (1 - gamma)/(k - 1)
               = pi_j * (e^eps - 1)/(e^eps + k - 1) + 1/(e^eps + k - 1),
    so the unbiased estimate is
        pi_hat_j = (f_j * (e^eps + k - 1) - 1) / (e^eps - 1).

    WITHOUT THIS INVERSION THE PANEL MEASURES BIAS AND CALLS IT NOISE. Raw randomized
    response pulls every histogram towards uniform, so a raw private histogram of the
    REFERENCE ITSELF sits a fixed distance from the reference no matter how many
    devices report -- a distance that does not shrink with n and therefore is not a
    noise floor at all. Inverting removes that fixed distance and leaves genuine
    sampling noise, inflated by (e^eps + k - 1)/(e^eps - 1) (6.82x per-bin frequency
    standard deviation at eps = 1, k = 10), which is the real price of the mechanism.

    Returns (probabilities, clipped_mass). Debiased estimates can go NEGATIVE -- that
    is normal for an unbiased estimator near zero and is not an error -- so they are
    clipped at zero and renormalised before any divergence is taken, and the total mass
    removed by that clipping ships beside the result so the reader can see how much of
    the estimate was inadmissible.
    """
    counts = np.asarray(counts, float)
    k = len(counts)
    n = max(counts.sum(), 1.0)
    f = counts / n
    e = np.exp(epsilon)
    pi = (f * (e + k - 1) - 1.0) / (e - 1.0)
    clipped = float(np.abs(np.clip(pi, None, 0.0)).sum())
    pi = np.clip(pi, 0.0, None)
    s = pi.sum()
    return (pi / s if s > 0 else np.full(k, 1.0 / k)), clipped


# --------------------------------------------------------------------------
def _binom_pmf(k, n, p):
    from math import comb
    return comb(n, k) * (p ** k) * ((1.0 - p) ** (n - k))


def _mount_features(mount, trials, rng):
    """All windows of all trials for one mount, plus the span text and the count of
    windows dropped as non-finite (see `drop_nonfinite_windows` for why that count is
    load-bearing rather than housekeeping)."""
    feats, used, n_drop = [], [], 0
    for tr in trials:
        try:
            s = E.load_earable_trial(tr["trial"], mount=mount)
        except Exception:
            continue
        im = s["imu"]
        if im.t is None or len(im.t) < 64:
            continue
        f = window_features(np.asarray(im.t, float), np.asarray(im.accel, float),
                            np.asarray(im.gyro, float), float(im.fs_hz))
        f, nd = drop_nonfinite_windows(f)
        n_drop += nd
        if len(f):
            feats.append(f)
            used.append(tr["trial"])
    return (np.vstack(feats) if feats else np.zeros((0, 8))), used, n_drop


def _sessions_to_detect(ref, cur, cols, rng, alpha=ALPHA, kind="ks"):
    """THE HEADLINE: how much telemetry before the monitor fires.

    A "session" here is a fixed block of windows; the detector is re-run on the first
    1, 2, ... blocks of the shifted population against the FULL reference, and the
    answer is the first block count at which it fires at alpha and KEEPS firing. The
    keeps-firing clause matters: a detector that crosses alpha once and comes back is
    not a detector, it is a coin.
    """
    block = max(len(cur) // 10, 4)
    n_blocks = max(len(cur) // block, 1)
    fired_at = None
    for b in range(1, n_blocks + 1):
        sub = cur[: b * block]
        if kind == "ks":
            p = sidak(min(ks_pvalue(ref[:, c], sub[:, c]) for c in cols),
                      len(cols))
        else:
            p, _ = mmd_permutation_pvalue(ref[:, cols], sub[:, cols],
                                          max(200, N_PERM // 20), rng,
                                          max_n=150)
        if p < alpha:
            if fired_at is None:
                fired_at = b
        else:
            fired_at = None
    return float(fired_at) if fired_at is not None else float("nan")


def main():
    rng = np.random.default_rng(SEED)
    print(f"Ch11 drift detection (FAST={FAST}) -- DETECTION STATISTICS ONLY, no error "
          f"number anywhere")
    trials = E.earable_trials(mount=REFERENCE_MOUNT)
    if FAST:
        trials = trials[:6]
    mounts = [m for m in E.MOUNTS]
    print(f"  corpus: Earable, {len(mounts)} mounts recorded SIMULTANEOUSLY, "
          f"{len(trials)} trials, {WINDOW_S:.0f} s windows")

    feats, spans, dropped = {}, {}, {}
    for m in mounts:
        f, used, n_drop = _mount_features(m, trials, rng)
        feats[m] = f
        dropped[m] = n_drop
        spans[m] = (f"Earable mount {m!r}, {len(used)} trials, {len(f)} windows of "
                    f"{WINDOW_S:.0f} s")
        print(f"    {m:>9}: {len(f):5d} windows from {len(used):3d} trials "
              f"({n_drop} dropped as non-finite)")

    ref = feats[REFERENCE_MOUNT]
    if len(ref) < 20:
        raise SystemExit("reference population too small to test")
    shifted = [m for m in mounts if m != REFERENCE_MOUNT and len(feats[m]) >= 20]

    arrays = {}
    P = "11_drift_detection__"
    arrays[P + "alpha"] = np.float64(ALPHA)
    arrays[P + "seed"] = np.float64(SEED)
    arrays[P + "n_permutations"] = np.float64(N_PERM)
    arrays[P + "mmd_subsample_n_per_population"] = np.float64(MMD_MAX_N)
    arrays[P + "reference_population"] = spans[REFERENCE_MOUNT]
    arrays[P + "shifted_populations"] = np.asarray([spans[m] for m in shifted])
    arrays[P + "population_names"] = np.asarray(shifted)
    arrays[P + "feature_names"] = np.asarray(FEATURE_NAMES)
    arrays[P + "window_s"] = np.float64(WINDOW_S)
    arrays[P + "n_windows_by_mount"] = np.asarray(
        [len(feats[m]) for m in E.MOUNTS], float)
    arrays[P + "n_windows_dropped_nonfinite_by_mount"] = np.asarray(
        [dropped[m] for m in E.MOUNTS], float)
    arrays[P + "mount_names"] = np.asarray(list(E.MOUNTS))
    arrays[P + "nan_contamination_note"] = (
        "Windows whose descriptors are non-finite are DROPPED at the source and counted "
        "in `n_windows_dropped_nonfinite_by_mount` (aligned with `mount_names`). This is "
        "not housekeeping and the counts are small precisely because that is the trap: "
        "a single NaN makes np.quantile return NaN for all eleven decile edges, and "
        "np.unique then leaves [-inf, inf, nan] -- three edges, which passes a "
        "'fewer than three edges' guard and yields a TWO-bin histogram. Before this fix "
        "five of the eight tier-1 columns were being compared over 2 bins instead of 10 "
        "and all five returned the identical PSI 0.0696, which is a measure of the "
        "difference in NaN RATE between mounts and not of the feature at all. The same "
        "NaNs entered the MMD kernel, where `nan >= nan` is False, so no permutation "
        "could beat an observed statistic of NaN and the test returned its floor "
        "p = 1/(B+1): two of the four tier-2 'detections' were that artifact, and the "
        "mandatory null control fired at the same floor on two halves of the SAME "
        "population whenever its subsample caught a NaN row. Any pre-2026-08-22 number "
        "from this cache that touches columns 0-4 is affected.")

    # ---------------- NULL CONTROL FIRST -------------------------------------
    # Deliberately before the shifted arms: if the detectors fire on two halves of the
    # SAME population, nothing below means anything and the finding is the null control.
    print(f"\nNULL CONTROL (run FIRST, on purpose): two disjoint halves of the "
          f"reference itself.")
    idx = rng.permutation(len(ref))
    h1, h2 = ref[idx[: len(ref) // 2]], ref[idx[len(ref) // 2:]]
    null_ks_raw = [ks_pvalue(h1[:, c], h2[:, c]) for c in T1_COLS]
    null_ks = [sidak(min(null_ks_raw), len(T1_COLS))]
    null_mmd, _ = mmd_permutation_pvalue(h1, h2, N_PERM, rng)
    n_fire = int(np.sum(np.asarray(null_ks) < ALPHA)) + int(null_mmd < ALPHA)
    n_tests = len(null_ks) + 1
    fire_rate = n_fire / n_tests
    # A COUNT WITHOUT ITS CHANCE EXPECTATION IS NOT EVIDENCE (my own banked rule, and I
    # broke it on the first draft: 1 rejection in 9 tests at alpha=0.05 has an
    # expectation of 0.45 and I called it "the detectors are not calibrated"). The
    # verdict below is the BINOMIAL TAIL, not the raw rate against alpha.
    expected = n_tests * ALPHA
    tail = float(sum(_binom_pmf(k, n_tests, ALPHA) for k in range(n_fire, n_tests + 1)))
    arrays[P + "null_control_fire_rate"] = np.float64(fire_rate)
    arrays[P + "null_control_n_tests"] = np.float64(n_tests)
    arrays[P + "null_control_ks_pvalues"] = np.asarray(null_ks, float)
    arrays[P + "null_control_mmd_pvalue"] = np.float64(null_mmd)
    arrays[P + "null_control_expected_fires"] = np.float64(expected)
    arrays[P + "null_control_binomial_tail_p"] = np.float64(tail)
    print(f"  {n_fire} of {n_tests} detectors fired at alpha={ALPHA} "
          f"(rate {fire_rate:.3f}); CHANCE EXPECTATION {expected:.2f}, "
          f"binomial tail p = {tail:.3f}")
    if tail < ALPHA:
        print(f"  *** THE NULL CONTROL FIRES (binomial tail {tail:.3f} < {ALPHA}). Per the FILL "
              f"block that IS the finding\n      and is reported as such: these detectors "
              f"are not calibrated on this corpus, so a\n      firing on a shifted "
              f"population below cannot be read as evidence of shift.")
        arrays[P + "null_control_verdict"] = (
            f"FIRES: {n_fire} of {n_tests} detectors reject on two halves of the SAME "
            f"population at alpha={ALPHA} against a chance expectation of {expected:.2f} "
            f"(binomial tail p={tail:.3f}). The detectors are not "
            f"calibrated on this corpus. Every shifted-population p-value below must be "
            f"read against this, not against alpha.")
    else:
        arrays[P + "null_control_verdict"] = (
            f"PASSES: {n_fire} of {n_tests} detectors reject on two halves of the same "
            f"population against a chance expectation of {expected:.2f} (binomial tail "
            f"p={tail:.3f}, not significant at alpha={ALPHA}), so a rejection on a "
            f"shifted population is evidence about the shift rather than about the "
            f"detector. The COUNT and its EXPECTATION are both published; the raw rate "
            f"alone would have read as a failure here and it is not one.")

    # ---------------- the three tiers ----------------------------------------
    print(f"\nTHREE TIERS vs reference mount {REFERENCE_MOUNT!r} "
          f"(p-values; PSI is descriptive, the tests carry significance)")
    print(f"{'population':>10} {'T1 PSI':>9} {'T1 KS p':>10} {'T2 MMD p':>10} "
          f"{'T3 PSI':>9} {'sessions(T1)':>13} {'sessions(T2)':>13}")
    t1_psi, t1_ks, t2_p, t3_psi, s_t1, s_t2 = [], [], [], [], [], []
    for m in shifted:
        cur = feats[m]
        p1 = float(np.mean([psi(ref[:, c], cur[:, c]) for c in T1_COLS]))
        k1 = sidak(min(ks_pvalue(ref[:, c], cur[:, c]) for c in T1_COLS),
                   len(T1_COLS))
        p2, _ = mmd_permutation_pvalue(ref, cur, N_PERM, rng)
        p3 = float(np.mean([psi(ref[:, c], cur[:, c]) for c in T3_COLS]))
        n1 = _sessions_to_detect(ref, cur, T1_COLS, rng, kind="ks")
        n2 = _sessions_to_detect(ref, cur, tuple(range(ref.shape[1])), rng, kind="mmd")
        t1_psi.append(p1); t1_ks.append(k1); t2_p.append(p2); t3_psi.append(p3)
        s_t1.append(n1); s_t2.append(n2)
        print(f"{m:>10} {p1:9.3f} {k1:10.3e} {p2:10.3e} {p3:9.3f} "
              f"{n1:13.0f} {n2:13.0f}")

    # AT FLEET VOLUMES A SIGNIFICANCE TEST ALWAYS FIRES, and this run demonstrates it
    # rather than warning about it: the largest tier-1 KS p-value over all populations is
    # tiny even for the population with the SMALLEST PSI -- i.e. the one practically
    # identical to the reference. With thousands of windows the KS statistic detects
    # differences of no operational size. That is not a defect in the detector, it is what
    # a p-value means at large n, and it is why the EFFECT SIZE (PSI) and the p-value must
    # be quoted together. Published as its own keys so the prose cannot report "all
    # populations detected" from the p-values alone.
    #   THIS COMMENT DELIBERATELY CARRIES NO LIVE NUMBERS. It used to state two, and both
    # were PRE-FIX values by the time anyone read them:
    #   RETIRED 2026-08-22: "every T1 KS p-value below is 0 to machine precision" and "a
    #   RETIRED population whose PSI is 0.001".
    # The NaN-window drop moved the minimum PSI and the `ks_small_lambda` branch moved the
    # p-values, so this comment contradicted the `large_sample_caveat` string generated
    # from the same arrays a few lines below it (Neo, 2026-08-22). A comment is text a
    # prose agent reads and no gate reads, so the two literals a re-emission can move live
    # in the GENERATED keys (`large_sample_caveat`, `t1_max_ks_pvalue_over_populations`,
    # `t1_min_psi_over_populations`) and nowhere else. Gated by
    # `test_drift_emitter_comments_carry_no_stale_numbers`, which re-checks any number a
    # comment states against the committed cache and exempts only lines marked RETIRED.
    arrays[P + "t1_min_psi_over_populations"] = np.float64(np.nanmin(t1_psi))
    arrays[P + "t1_max_ks_pvalue_over_populations"] = np.float64(np.nanmax(t1_ks))
    arrays[P + "t1_n_windows_reference"] = np.float64(len(ref))
    arrays[P + "large_sample_caveat"] = (
        f"every tier-1 KS p-value is at or below {np.nanmax(t1_ks):.3g} with "
        f"{len(ref)} reference windows, INCLUDING a population whose PSI is "
        f"{np.nanmin(t1_psi):.4f}. At this sample size the test rejects on differences "
        f"of no operational size, so significance here says 'different', never "
        f"'different enough to matter'. Read the PSI beside every p-value.")
    arrays[P + "t1_input_psi_by_population"] = np.asarray(t1_psi, float)
    arrays[P + "t1_ks_pvalue_by_population"] = np.asarray(t1_ks, float)
    arrays[P + "t2_mmd_pvalue_by_population"] = np.asarray(t2_p, float)
    arrays[P + "t3_output_psi_by_population"] = np.asarray(t3_psi, float)
    arrays[P + "sessions_to_detect_by_tier"] = np.asarray(
        [np.nanmedian(s_t1), np.nanmedian(s_t2)], float)
    arrays[P + "sessions_to_detect_t1_by_population"] = np.asarray(s_t1, float)
    arrays[P + "sessions_to_detect_t2_by_population"] = np.asarray(s_t2, float)
    arrays[P + "sessions_to_detect_tier_names"] = np.asarray(["t1_input_ks", "t2_mmd"])
    arrays[P + "block_definition"] = (
        "a 'session' is one tenth of the shifted population's windows (at least four); "
        "the detector must fire at alpha AND keep firing for every larger block, so a "
        "single lucky crossing does not count as detection.")

    # ---------------- the DP panel -------------------------------------------
    # The only place in this book where a privacy decision gets a NUMBER, which is why
    # it was worth rebuilding from the mechanism up (Judge MF5, 2026-08-22). What was
    # wrong before, all three at once and all three pushing the same way:
    #   (i)   the mechanism's raw reported counts were used directly. Randomized
    #         response pulls every histogram towards uniform, so the "noise floor" was
    #         a fixed BIAS that no amount of telemetry would reduce -- the opposite of
    #         a noise floor, which shrinks with n.
    #   (ii)  those biased counts were compared against the UN-privatized reference
    #         histogram, so the comparison carried the mechanism's bias on one side
    #         only.
    #   (iii) the bin edges came from `np.quantile` on a column containing NaNs, which
    #         returns NaN for all eleven edges; `np.unique` then left [-inf, inf, nan]
    #         and the "10-bin histogram" was a 2-bin one whose reference was 99.8/0.2.
    #         The 0.5866 floor was almost exactly the divergence between that 99.8/0.2
    #         split and the near-uniform histogram randomized response produces from it.
    # Now: non-finite windows are dropped at the source, the edges come from the shared
    # `quantile_edges` and the bin count is ASSERTED rather than assumed, every private
    # histogram is inverted by `debias_rr_hist` before it is compared to anything, and
    # both the floor and every population's private signal are averaged over the same
    # number of draws (an n=1 draw of a noisy quantity is not a measurement).
    print(f"\nDIFFERENTIAL-PRIVACY PANEL (epsilon={DP_EPSILON}): tier 1 through the "
          f"randomized-response\n  histogram of sec:pa-privacy -- what does local DP "
          f"cost the detector?")
    col = T1_COLS[0]
    edges, k_dp = quantile_edges(ref[:, col], DP_BINS)
    if edges is None or k_dp != DP_BINS:
        # LOUD, never a silent coarsening: the whole panel is a statement about a
        # k-bin mechanism, so a k that is not the k in the prose is a different result.
        raise SystemExit(
            f"DP panel: the reference column {FEATURE_NAMES[col]!r} does not yield "
            f"{DP_BINS} usable quantile bins (got {k_dp}). Refusing to publish a "
            f"privacy number under a bin count the prose does not state.")
    gamma = rr_gamma(DP_EPSILON, k_dp)
    ref_h = np.histogram(ref[:, col], edges)[0].astype(float)
    ref_h = ref_h / max(ref_h.sum(), 1)

    def _psi_vs_ref(h):
        h = np.asarray(h, float)
        h = h / max(h.sum(), 1)
        r = np.clip(ref_h, 1e-6, None); c = np.clip(h, 1e-6, None)
        return float(np.sum((c - r) * np.log(c / r)))

    def _private_psi_draws(x, n_draws):
        """One population, `n_draws` independent runs of the mechanism, each DEBIASED
        before the divergence is taken. Returns (psi draws, clipped-mass draws)."""
        out, clip = [], []
        for _ in range(n_draws):
            h_raw = randomized_response_hist(x, edges, DP_EPSILON, rng)
            pi, c = debias_rr_hist(h_raw, DP_EPSILON)
            out.append(_psi_vs_ref(pi))
            clip.append(c)
        return np.asarray(out, float), np.asarray(clip, float)

    # THE FLOOR: the mechanism run on the REFERENCE ITSELF. After debiasing this is a
    # genuine noise floor -- it is what a monitor sees when nothing has shifted -- and
    # unlike the biased version it falls as the reporting population grows.
    floor_draws, floor_clip = _private_psi_draws(ref[:, col], DP_DRAWS)
    dp_floor = float(np.mean(floor_draws))
    dp_floor_sd = float(np.std(floor_draws))
    dp_floor_p95 = float(np.quantile(floor_draws, 0.95))
    arrays[P + "dp_noise_floor_psi"] = np.float64(dp_floor)
    arrays[P + "dp_noise_floor_psi_sd"] = np.float64(dp_floor_sd)
    arrays[P + "dp_noise_floor_psi_median"] = np.float64(np.median(floor_draws))
    arrays[P + "dp_noise_floor_psi_p95"] = np.float64(dp_floor_p95)
    arrays[P + "dp_noise_floor_psi_draws"] = floor_draws
    arrays[P + "dp_noise_floor_clipped_mass_mean"] = np.float64(np.mean(floor_clip))
    arrays[P + "dp_gamma"] = np.float64(gamma)
    arrays[P + "dp_n_bins"] = np.float64(k_dp)
    arrays[P + "dp_sd_inflation_x"] = np.float64(
        (np.exp(DP_EPSILON) + k_dp - 1) / (np.exp(DP_EPSILON) - 1))
    arrays[P + "dp_reference_n_windows"] = np.float64(len(ref))
    print(f"    k = {k_dp} bins, gamma = {gamma:.4f}, per-bin sd inflation "
          f"{float(arrays[P + 'dp_sd_inflation_x']):.2f}x, n_ref = {len(ref)}")
    print(f"    DP noise floor (debiased randomized response on the REFERENCE itself, "
          f"{DP_DRAWS} draws): PSI {dp_floor:.4f} +/- {dp_floor_sd:.4f}")

    # EACH POPULATION IS COMPARED TO A FLOOR AT ITS OWN n, not to the reference's.
    # The floor is sampling noise, so it scales with the size of the reporting
    # population: `iphone` contributes 969 windows against the reference's 2141, and
    # scoring it against a floor built at 2141 would credit it with a signal-to-noise it
    # does not have. The matched floor re-runs the mechanism on a reference subsample of
    # exactly that population's size (with replacement when the population is larger
    # than the reference, which is the only way to match n at all; the `_boot` flag
    # ships).
    dp_clean, dp_priv, dp_priv_sd = [], [], []
    dp_mfloor, dp_mfloor_p95, dp_ratio, dp_fires, dp_boot = [], [], [], [], []
    dp_power, dp_fires_meanrule = [], []
    for m in shifted:
        cur = feats[m]
        n_m = len(cur)
        clean = psi(ref[:, col], cur[:, col])
        draws, _c = _private_psi_draws(cur[:, col], DP_DRAWS)
        priv, priv_sd = float(np.mean(draws)), float(np.std(draws))
        boot = n_m > len(ref)
        sub = ref[rng.choice(len(ref), n_m, replace=boot), col]
        fdraws, _fc = _private_psi_draws(sub, DP_DRAWS)
        mf, mf95 = float(np.mean(fdraws)), float(np.quantile(fdraws, 0.95))
        dp_clean.append(clean); dp_priv.append(priv); dp_priv_sd.append(priv_sd)
        dp_mfloor.append(mf); dp_mfloor_p95.append(mf95); dp_boot.append(float(boot))
        dp_ratio.append(priv / mf if mf > 0 else float("nan"))
        # THE DETECTION RULE COMPARES LIKE WITH LIKE. A deployed monitor sees ONE
        # reporting round, so the statistic under test is a SINGLE draw of the
        # mechanism, and the threshold is the 95th percentile of SINGLE draws of the
        # floor at the same n -- a 5 % false-alarm rate by construction. Testing the
        # 200-draw MEAN against a single-draw p95 would compare a quantity whose
        # variance is 200x smaller against one that is not, which is the same-diet rule
        # broken in favour of detection: it declared four of four detectable where the
        # honest rule declares two. `dp_power_*` is therefore the fraction of single
        # draws that clear the threshold, i.e. empirical power at 5 % false alarm.
        power = float(np.mean(draws > mf95))
        dp_power.append(power)
        dp_fires.append(float(power >= 0.5))
        dp_fires_meanrule.append(float(priv > mf95))
        print(f"    {m:>10} (n={n_m:5d}): PSI clean {clean:8.4f}  private (debiased) "
              f"{priv:8.4f} +/- {priv_sd:6.4f}   matched floor {mf:7.4f} (p95 {mf95:7.4f})"
              f"   signal/floor {dp_ratio[-1]:6.2f}x   power {power:5.2f}   fires: "
              + ("YES" if dp_fires[-1] else "no"))
    arrays[P + "dp_clean_psi_by_population"] = np.asarray(dp_clean, float)
    arrays[P + "dp_private_psi_by_population"] = np.asarray(dp_priv, float)
    arrays[P + "dp_private_psi_sd_by_population"] = np.asarray(dp_priv_sd, float)
    arrays[P + "dp_matched_floor_psi_by_population"] = np.asarray(dp_mfloor, float)
    arrays[P + "dp_matched_floor_psi_p95_by_population"] = np.asarray(dp_mfloor_p95, float)
    arrays[P + "dp_matched_floor_bootstrapped_by_population"] = np.asarray(dp_boot, float)
    arrays[P + "dp_signal_over_matched_floor_by_population_x"] = np.asarray(dp_ratio, float)
    arrays[P + "dp_fires_above_matched_floor_p95_by_population"] = np.asarray(dp_fires, float)
    arrays[P + "dp_power_at_5pct_false_alarm_by_population"] = np.asarray(dp_power, float)
    arrays[P + "dp_n_windows_by_population"] = np.asarray(
        [len(feats[m]) for m in shifted], float)
    arrays[P + "dp_populations"] = np.asarray(shifted)

    # THE HEADLINE OF THIS PANEL: a number on the privacy/utility trade rather than an
    # adjective. The DECISION RULE is a proper one -- a population "fires" when its
    # debiased private index exceeds the 95th percentile of the floor built at ITS OWN
    # sample size, which is a 5 % false-alarm rate under the null by construction -- and
    # the verdict SENTENCE is chosen by the measured outcome rather than written in
    # advance. The mean is reported beside the median and the p95 because the floor is
    # strongly right-skewed and a mean alone would misstate it in both directions.
    max_clean = float(np.nanmax(dp_clean))
    max_priv = float(np.nanmax(dp_priv))
    _best = float(np.nanmax(dp_ratio))
    _n_fire = int(np.nansum(dp_fires))
    _max_power = float(np.nanmax(dp_power))
    _n_fire_mean = int(np.nansum(dp_fires_meanrule))
    arrays[P + "dp_n_populations_firing_mean_rule"] = np.float64(_n_fire_mean)
    arrays[P + "dp_max_power_at_5pct_false_alarm"] = np.float64(_max_power)
    _detects = _n_fire > 0

    # WHICH populations fail, and WHETHER "the smallest shifts fail" is true of this run.
    # The verdict used to end with the hand-written noun phrase "the smallest of the four
    # shifts is the one that does not clear its floor" -- singular, and chosen when the
    # panel had one failure. It is now TWO, and one of them is not small (Neo, 2026-08-22).
    # A verdict string picked by a measured branch still has hand-written nouns inside it,
    # and the branch condition agreeing with the data does not make the nouns agree, so
    # every noun below that names a population or counts one is generated from the arrays.
    _names = [str(m) for m in shifted]
    dp_n_windows_by_pop = np.asarray([len(feats[m]) for m in shifted], float)
    _fire_mask = np.asarray(dp_fires, float) > 0.5
    _nonfire = [m for m, f in zip(_names, _fire_mask) if not f]
    # rank 1 = LARGEST clean (non-private) shift, so "the k smallest" is a rank test.
    _rank_desc = {_names[i]: r + 1 for r, i in enumerate(np.argsort(-np.asarray(dp_clean)))}
    _smallest_k = {m for m in _names if _rank_desc[m] > len(_names) - len(_nonfire)}
    _nonfire_is_smallest = bool(set(_nonfire) == _smallest_k) if _nonfire else True
    # THE TEST IS VACUOUS AT BOTH ENDS: if every population fails (or none does), the
    # failing set trivially IS "the k smallest" and the boolean carries no information
    # about whether shift size predicts survival. It ships as NaN there rather than as a
    # True somebody could quote -- the fast arm is exactly that case.
    _nonfire_informative = 0 < len(_nonfire) < len(_names)
    _nonfire_detail = "; ".join(
        f"{m} (clean PSI {dp_clean[j]:.4f} = rank {_rank_desc[m]} of {len(_names)} by "
        f"shift size, n={int(dp_n_windows_by_pop[j])} windows, matched floor p95 "
        f"{dp_mfloor_p95[j]:.4f}, power {dp_power[j]:.2f})"
        for j, m in enumerate(_names) if not _fire_mask[j])
    arrays[P + "dp_populations_not_firing"] = np.asarray(_nonfire, dtype="<U32")
    arrays[P + "dp_populations_firing"] = np.asarray(
        [m for m, f in zip(_names, _fire_mask) if f], dtype="<U32")
    arrays[P + "dp_clean_psi_rank_by_population"] = np.asarray(
        [_rank_desc[m] for m in _names], float)
    arrays[P + "dp_nonfiring_are_the_smallest_shifts"] = np.float64(
        _nonfire_is_smallest if _nonfire_informative else np.nan)
    if _nonfire_informative and not _nonfire_is_smallest:
        # the LARGEST shift that still fails -- the counterexample to "small shifts fail".
        _cx = min(_nonfire, key=lambda m: _rank_desc[m])
        _cxj = _names.index(_cx)
        _big = int(np.argmax(dp_n_windows_by_pop))
        _why_not_smallest = (
            f"{_cx} is rank {_rank_desc[_cx]} of {len(_names)} by clean shift size and "
            f"still fails: it contributes {int(dp_n_windows_by_pop[_cxj])} windows against "
            f"{int(dp_n_windows_by_pop[_big])} for {_names[_big]}, which lifts its matched "
            f"floor's p95 to {dp_mfloor_p95[_cxj]:.4f} against {dp_mfloor_p95[_big]:.4f}. "
            f"WHAT THE PRIVACY COSTS IN RESOLUTION IS SET BY HOW MANY DEVICES REPORT, not "
            f"by how large the shift is -- so a monitor cannot rank populations by shift "
            f"size and assume the survivors are the big ones. ")
    else:
        _why_not_smallest = ""
    arrays[P + "dp_max_clean_psi"] = np.float64(max_clean)
    arrays[P + "dp_max_private_psi"] = np.float64(max_priv)
    arrays[P + "dp_max_signal_over_matched_floor_x"] = np.float64(_best)
    arrays[P + "dp_n_populations_firing"] = np.float64(_n_fire)
    arrays[P + "dp_n_populations"] = np.float64(len(shifted))
    arrays[P + "dp_floor_over_max_clean_psi_x"] = np.float64(
        dp_floor / max_clean if max_clean > 0 else np.nan)
    arrays[P + "dp_verdict"] = (
        f"At epsilon={DP_EPSILON} over a {k_dp}-bin histogram (gamma={gamma:.4f}; the "
        f"debiasing inversion inflates each bin's frequency standard deviation "
        f"{float(arrays[P + 'dp_sd_inflation_x']):.2f}x), the DEBIASED randomized-response "
        f"NOISE FLOOR -- the mechanism run on the reference population against itself, "
        f"{DP_DRAWS} draws at n={len(ref)} -- is PSI {dp_floor:.4f} +/- {dp_floor_sd:.4f} "
        f"with median {float(np.median(floor_draws)):.4f} and p95 {dp_floor_p95:.4f} "
        f"(strongly right-skewed, so quote the median or the p95, not the mean alone). "
        f"Each population is tested against a floor rebuilt at ITS OWN window count. "
        f"THE DETECTION RULE IS SINGLE-DRAW AGAINST SINGLE-DRAW: a monitor sees one "
        f"reporting round, so a population counts as detectable when a SINGLE private "
        f"draw clears the 95th percentile of single floor draws at the same n more than "
        f"half the time (5 % false alarm by construction). By that rule {_n_fire} of "
        f"{len(shifted)} populations are detectable, the best at power "
        f"{_max_power:.2f}. Comparing the {DP_DRAWS}-draw MEAN against that same "
        f"single-draw threshold would be a variance mismatch of {DP_DRAWS}x in favour of "
        f"the answer; MEASURED rather than assumed, it calls {_n_fire_mean:d} of "
        f"{len(shifted)} detectable against the honest rule's {_n_fire:d}"
        + (" -- the same count on this corpus, which is a fact about this corpus and "
           "not a licence to use the wrong rule. "
           if _n_fire_mean == _n_fire else
           ", so on this corpus the wrong rule changes the answer. ")
        + f"The largest private "
        f"signal is {max_priv:.4f}, {_best:.2f}x its matched floor "
        f"(clean, non-private PSI for the same populations tops out at {max_clean:.4f}). "
        + (f"SO THE PRIVATE INPUT TIER DOES CARRY USABLE EVIDENCE OF THIS SHIFT AT THIS "
           f"EPSILON on this corpus, at a cost in resolution: "
           + (f"{len(_nonfire)} of {len(_names)} populations do not clear their own "
              f"matched floor -- {_nonfire_detail}. "
              + (f"Those are exactly the {len(_nonfire)} smallest clean shifts, so on "
                 f"this corpus the price of the privacy is paid by the smallest shifts. "
                 if _nonfire_is_smallest else _why_not_smallest)
              if _nonfire else
              f"every one of the {len(_names)} populations clears its own matched floor. ")
           if _detects else
           f"So the private input tier does NOT separate any of these {len(_names)} "
           f"shifts from its own noise at this epsilon on this corpus: none of "
           f"{', '.join(_names)} clears its matched floor -- {_nonfire_detail}. ")
        + f"THIS REVERSES THE PREVIOUS VERSION OF THIS KEY AND THE REVERSAL IS THE "
        f"POINT. That version reported a floor of PSI 0.5866 +/- 0.0358, 8.4x the "
        f"largest clean signal, and concluded that the private tier detects nothing. It "
        f"was wrong three ways, all pushing the same direction: the RAW reported counts "
        f"were used with no debiasing inversion, so the 'floor' was the mechanism's "
        f"fixed pull towards uniform -- a BIAS, which no amount of telemetry reduces -- "
        f"rather than sampling noise; those biased counts were compared against the "
        f"UN-privatized reference histogram; and NaN feature windows had collapsed "
        f"np.quantile's decile edges so the 'ten-bin' histogram was a TWO-bin one whose "
        f"reference was 99.8/0.2, which is where a divergence that large came from. The "
        f"0.070 'largest clean signal' it was compared against was an artifact of the "
        f"same 2-bin collapse and measured the difference in NaN RATE between mounts. "
        f"The levers on what remains are epsilon, the bin count, and the number of "
        f"reporting devices: the floor is sampling noise and falls with n, which is "
        f"exactly what the previous bias floor could not do.")
    print(f"    -> DP VERDICT: {_n_fire}/{len(shifted)} populations above their matched "
          f"floor's p95; largest signal {max_priv:.4f} = {_best:.2f}x its floor;\n       "
          f"tier 1 under local DP at eps={DP_EPSILON} "
          + ("DOES" if _detects else "does NOT") + " carry usable evidence here.")
    arrays[P + "dp_epsilon"] = np.float64(DP_EPSILON)
    arrays[P + "dp_feature_used"] = FEATURE_NAMES[col]
    arrays[P + "dp_n_floor_draws"] = np.float64(DP_DRAWS)

    arrays["span"] = (
        f"Earable corpus (CC-BY-4.0, doi 10.5281/zenodo.20594004), EVAL-ONLY under R4.3 "
        f"-- this demonstration TRAINS NOTHING, so it complies. Reference population: "
        f"{spans[REFERENCE_MOUNT]}. Shifted populations: {len(shifted)} other mounts, "
        f"recorded SIMULTANEOUSLY on the same motion, each named in "
        f"`{P}shifted_populations` with its own trial and window count. Windows are "
        f"{WINDOW_S:.0f} s, non-overlapping. Permutation B = {N_PERM}. Seed {SEED}. "
        f"NOT a population claim about mounts in general: one corpus, one operator, one "
        f"set of trial shapes.")
    arrays["definitions"] = json.dumps({
        "detection_only": ("no truth term appears anywhere in this script and none CAN: "
                           "every feature is computable from the inertial stream alone. "
                           "This is CH11-R2's binding constraint and it exists because "
                           "Ch8's sec:mm-capacity prints a list of comparisons that were "
                           "never run; an error number here would falsify that."),
        "why_not_uliss": ("the dispatch suggested ULISS carry-mode subsets. The cleared "
                          "ULISS pool is ONE carry mode, so it has no shifted population "
                          "to offer. Earable does: five mounts recorded simultaneously."),
        "null_control": ("the same detectors on two disjoint random halves of the "
                         "REFERENCE population. Run first and reported first. If it fires "
                         "above alpha the detectors are not calibrated on this corpus and "
                         "every shifted p-value must be read against it. POWER CAVEAT, "
                         "stated because it bounds what this row can prove: after the "
                         "Sidak correction there are only two independent detectors, so "
                         "the control can catch gross miscalibration and not a subtle "
                         "one. The count, the chance expectation and the binomial tail "
                         "all ship so a reader can see that for themselves."),
        "tiers": (
            "ALL THREE TIERS READ THE SAME EIGHT hand-computed window descriptors, "
            "because this corpus has no deployed-model representation and no model "
            "outputs. The three-tier PRESCRIPTION is therefore demonstrated at one "
            "level of the stack, not at three. T1 = the eight input scalars ONE AT A "
            "TIME (PSI + two-sample KS with a Sidak correction). T2 = THE SAME EIGHT, "
            "JOINTLY (MMD against a permutation null, no distributional assumption) -- "
            "so T1-vs-T2 is a comparison of TESTS, not of representations, and it is "
            "NOT the Rabanser reduce-then-test recipe, which is a claim about reducing "
            "with a deployed model's own representation. NO MODEL IS INVOLVED ANYWHERE "
            "IN THIS SCRIPT. T3 = STAND-INS for the output tier: T3_COLS = (0, 3), i.e. "
            "accel_mag_p50 and gyro_energy, two of the same INPUT columns -- not model "
            "outputs. RETIRED 2026-08-22 (Nova M3 via Neo): this key called T2 'the "
            "window feature space' and T3 'output-side scalars (increment magnitude and "
            "spread)', and the prose printed both."),
        "sessions_to_detect": ("the headline. A block is one tenth of the shifted "
                               "population's windows; detection requires firing at alpha "
                               "AND continuing to fire for every larger block. NaN means "
                               "the detector never fired within the corpus, which is a "
                               "result, not missing data."),
        "psi_vs_pvalue": ("PSI is descriptive and is what fleet dashboards use; the KS and "
                          "permutation p-values carry the significance. Neither is quoted "
                          "without the other."),
        "dp_panel": (
            "tier 1 recomputed from a locally-private randomized-response histogram at "
            "the stated epsilon, over `dp_n_bins` quantile bins of the reference. HOW TO "
            "READ IT, in the order the numbers depend on each other. (1) The mechanism "
            "is k-ary randomized response: report the true bin with probability "
            "gamma = e^eps/(e^eps+k-1) (`dp_gamma`), otherwise a uniform draw over the "
            "k-1 OTHER bins. (2) Its raw counts are BIASED towards uniform, so every "
            "private histogram here -- the floor's and every population's -- is put "
            "through the standard unbiased inversion "
            "pi_hat = (f (e^eps+k-1) - 1)/(e^eps - 1) before any divergence is taken. "
            "That inversion multiplies each bin's frequency standard deviation by "
            "`dp_sd_inflation_x`, which is the real price of the privacy. (3) "
            "`dp_noise_floor_psi` +/- `..._sd` is the mechanism run on the REFERENCE "
            "AGAINST ITSELF over `dp_n_floor_draws` draws: it is what the monitor sees "
            "when nothing has shifted. Because the estimate is unbiased this is a NOISE "
            "floor and falls as sqrt(n) in the number of reporting devices; the "
            "pre-2026-08-22 version of this key (0.5866) was a BIAS floor that would not "
            "have fallen with any amount of telemetry. (4) `dp_private_psi_by_population` "
            "is each population's debiased private PSI, averaged over the same number of "
            "draws with its own sd, and `dp_signal_over_floor_by_population_x` divides it "
            "by the floor. Read THAT, not the clean-over-private ratio: the clean PSI and "
            "the private PSI are not in the same units, and the ratio between them came "
            "out below 1 in an earlier version, which reads as 'privacy improves "
            "detection' and is nonsense. (5) `dp_verdict`'s conclusion sentence is CHOSEN "
            "by the measured ratio, not written in advance."),
        "ks_small_lambda": (
            "the two-sample KS p-value uses the asymptotic Kolmogorov series, which is "
            "evaluated only for lambda >= 0.2 and returns exactly 1 below that. The "
            "truncated alternating series 2*sum (-1)^(k-1) exp(-2 k^2 lam^2) has every "
            "term tending to 1 as lambda -> 0, so an even truncation sums to ~0 and the "
            "function returned p = 0 -- maximally significant -- for two IDENTICAL "
            "samples. A constant or fully tied column gives D = 0 exactly, and that is "
            "what made the null control report a spurious rejection on two halves of the "
            "same population in the fast arm. The true tail is 1 to within 5e-11 at "
            "lambda = 0.2, so the branch is exact at double precision rather than a "
            "clamp. The full arm's lambdas all sit above the branch, so its tier-1 "
            "numbers are unchanged by the fix; the fast arm's moved."),
        "dp_bins": (
            f"the panel's k is ASSERTED to be {DP_BINS} and the script refuses to emit if "
            "the reference column does not supply that many usable quantile bins. It is "
            "asserted because it was silently violated: NaN windows collapsed the edges "
            "to two bins while the prose and the definitionbox both said ten, and every "
            "privacy number in the cache was a statement about a mechanism nobody had "
            "described."),
    })
    arrays["source_kind"] = "real (Earable, eval-only)"
    arrays["git_commit"] = _git()

    name = f"11_drift_detection{SUFFIX}"
    cache.require_span(name, arrays)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(DATA_DIR / f"{name}.npz", **arrays)
    headline = {k: float(arrays[k]) for k in sorted(arrays)
                if np.asarray(arrays[k]).dtype.kind in "fiub"
                and np.asarray(arrays[k]).ndim == 0}

    # EVERY PER-POPULATION SERIES, SERIALIZED, WITH THE LABELS IT IS ALIGNED TO.
    # `headline_numbers` takes 0-d scalars only (that is its contract and a test enforces
    # it), so until now every `*_by_population` array in this cache was invisible to an
    # agent who cannot open an npz -- which is most of them. That is how a chapter ends up
    # quoting "the best population" from three independent maxima without being able to
    # check they describe the same row (Judge, 2026-08-22).
    #   A SERIES WITHOUT ITS LABELS IS FOUR NUMBERS IN AN ORDER NOBODY CAN VERIFY, so each
    # list ships with the name array that indexes it, resolved BY SUFFIX and asserted to
    # match in length rather than guessed from a coincidence of sizes -- `dp_populations`
    # (4), `population_names` (4) and `mount_names` (5) all exist here and two of them are
    # the same length. Long series (the 200 floor draws) are deliberately excluded: this
    # block is for quotable rows, not distributions.
    INDEXED_BY = {"_by_population": P + "population_names",
                  "_by_population_x": P + "population_names",
                  "_by_mount": P + "mount_names",
                  "_by_tier": P + "sessions_to_detect_tier_names"}
    MAX_ENTRIES = 16
    h_values, h_index, h_labels = {}, {}, {}
    for k in sorted(arrays):
        a = np.asarray(arrays[k])
        if a.ndim != 1 or a.size == 0 or a.size > MAX_ENTRIES:
            continue
        if a.dtype.kind in "fiub":
            h_values[k] = [float(x) for x in a]
        elif a.dtype.kind in "US":
            h_values[k] = [str(x) for x in a]
        else:
            continue
        for suffix, name_key in INDEXED_BY.items():
            if k.endswith(suffix) and name_key in arrays:
                labels = [str(x) for x in np.asarray(arrays[name_key])]
                assert len(labels) == a.size, (
                    f"{k} has {a.size} entries but {name_key} has {len(labels)}: a series "
                    f"published beside the wrong labels is worse than one with none")
                h_index[k] = name_key
                h_labels[name_key] = labels
                break
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:pa-shift (sec:pa-shift); fills FILL(11_drift_detection)",
        "script": "book/code/ch11/11_drift_detection.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": "real",
        "sources": ["Earable (CC-BY-4.0, doi 10.5281/zenodo.20594004), cite earable2026; "
                    "EVAL-ONLY under R4.3 -- detection trains nothing"],
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "headline_numbers": headline,
        "headline_arrays": {
            "how_to_read": (
                f"every 1-d array in the cache with at most {MAX_ENTRIES} entries, as a "
                f"list. `values` holds the series; `indexed_by` names, for each series, "
                f"the label array it is aligned with; `labels` holds those label arrays "
                f"once each. A series and its labels are the same length by assertion in "
                f"the emitter. `headline_numbers` remains SCALARS ONLY -- it is a separate "
                f"block with a separate contract, not a duplicate of this one. Series "
                f"longer than {MAX_ENTRIES} entries (e.g. the "
                f"{len(arrays[P + 'dp_noise_floor_psi_draws'])} floor draws) are "
                f"deliberately absent: quote their published scalars "
                f"(mean/sd/median/p95), not a hand-reduction of the list."),
            "indexed_by": h_index,
            "labels": h_labels,
            "values": h_values,
        },
        # SERIALIZED for Neo: `sessions_to_detect_by_tier` is an ARRAY in the npz, so it
        # never reached `headline_numbers` (which takes 0-d scalars only) and a no-shell
        # owner could not quote the headline of this demo at all.
        "sessions_to_detect": {
            "tier_names": [str(x) for x in arrays[P + "sessions_to_detect_tier_names"]],
            "median_by_tier": [float(x) for x in arrays[P + "sessions_to_detect_by_tier"]],
            "t1_by_population": [float(x) for x in arrays[P + "sessions_to_detect_t1_by_population"]],
            "t2_by_population": [float(x) for x in arrays[P + "sessions_to_detect_t2_by_population"]],
            "population_names": [str(x) for x in arrays[P + "population_names"]],
            "block_definition": str(arrays[P + "block_definition"]),
            "nan_means": "the detector never fired within the corpus -- a result, not missing data",
        },
        "null_control_verdict": str(arrays[P + "null_control_verdict"]),
        # SERIALIZED for a no-shell owner, and for two reasons that are both defects that
        # actually happened (2026-08-22). (1) The panel publishes THREE independent maxima
        # over populations -- `dp_max_private_psi`, `dp_max_signal_over_matched_floor_x`,
        # `dp_max_power_at_5pct_false_alarm` -- which need not be the same row, so a
        # sentence about "the best population" asserts a row that may not exist; the rows
        # ship so the claim is checkable. (2) A handoff quoted a floor median/p95 pair that
        # existed in no arm on disk: the median was the first 20 of these 200 draws (the
        # pre-bump DP_DRAWS) and the p95 was a per-population MATCHED floor, not the
        # reference floor. Both floors are named here, with their draw counts and their n.
        "dp_panel": {
            "populations": [str(x) for x in arrays[P + "dp_populations"]],
            "n_windows": [int(x) for x in arrays[P + "dp_n_windows_by_population"]],
            "clean_psi": [float(x) for x in arrays[P + "dp_clean_psi_by_population"]],
            "private_psi_debiased": [float(x) for x in arrays[P + "dp_private_psi_by_population"]],
            "private_psi_sd": [float(x) for x in arrays[P + "dp_private_psi_sd_by_population"]],
            "matched_floor_psi": [float(x) for x in arrays[P + "dp_matched_floor_psi_by_population"]],
            "matched_floor_psi_p95": [float(x) for x in arrays[P + "dp_matched_floor_psi_p95_by_population"]],
            "matched_floor_bootstrapped": [bool(x) for x in arrays[P + "dp_matched_floor_bootstrapped_by_population"]],
            "signal_over_matched_floor_x": [float(x) for x in arrays[P + "dp_signal_over_matched_floor_by_population_x"]],
            "power_at_5pct_false_alarm": [float(x) for x in arrays[P + "dp_power_at_5pct_false_alarm_by_population"]],
            "fires": [bool(x) for x in arrays[P + "dp_fires_above_matched_floor_p95_by_population"]],
            "clean_psi_rank_1_is_largest": [int(x) for x in arrays[P + "dp_clean_psi_rank_by_population"]],
            "not_firing": [str(x) for x in arrays[P + "dp_populations_not_firing"]],
            # null (NaN in the npz) = the test is vacuous because every population failed
            # or none did, NOT "false". bool(nan) is True, which is why it is spelled out.
            "nonfiring_are_the_smallest_shifts": (
                bool(arrays[P + "dp_nonfiring_are_the_smallest_shifts"])
                if np.isfinite(arrays[P + "dp_nonfiring_are_the_smallest_shifts"]) else None),
            "reference_floor": {
                "what": ("the mechanism run on the REFERENCE population against itself at "
                         "the reference's own n -- one floor per run, quoted in the prose"),
                "n_draws": int(DP_DRAWS),
                "n_windows": int(len(ref)),
                "mean": float(dp_floor),
                "sd": float(dp_floor_sd),
                "median": float(np.median(floor_draws)),
                "p95": float(dp_floor_p95),
            },
            "WHICH_FLOOR": ("TWO different floors live in this panel and they are not "
                            "interchangeable. `reference_floor` is one number per run, at "
                            "the reference's n. `matched_floor_psi_p95` is one number PER "
                            "POPULATION, rebuilt at that population's own window count, "
                            "and it is the DECISION THRESHOLD the fire/no-fire column "
                            "uses. Quote the reference floor when describing what the "
                            "monitor sees under no shift; quote the matched p95 when "
                            "explaining why a given population did or did not fire."),
            "verdict": str(arrays[P + "dp_verdict"]),
        },
        "CONSTRAINT": ("DETECTION STATISTICS ONLY. No per-mount or cross-source error "
                       "number appears in this cache or sidecar, by construction."),
        "git_commit": arrays["git_commit"],
    }, indent=1))
    print(f"\nCached {DATA_DIR / name}.npz  ({len(arrays)} keys)")
    print("Done.")


if __name__ == "__main__":
    main()
