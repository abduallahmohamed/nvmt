#!/usr/bin/env python3
"""Ch11 `sec:pa-shift`: the prior (label) shift construction behind `fig:pa-shift`.

DISCLOSED SYNTHETIC, AND THAT IS THE WHOLE POINT OF IT. Nothing here is measured.
The script builds three flat segment series, a weight vector that STEPS once, and
their weighted combination, so that an arithmetic identity the section derives in
print becomes visible on a page:

    a(t) = sum_k w_k(t) s_k(t)

The aggregate degrades across the launch; every segment is flat across the launch;
the only thing that changed is the weights. A dashboard without segmentation cannot
tell that apart from a regression, and the two have nothing in common but the shape.

WHY THIS FILE EXISTS. `book/figures/11_shift.py` carried the construction inline in a
`build()` function, with a note in its own docstring and sidecar asking for exactly
this move: figures may not write caches, and the section owner's spec names
`book/figures/data/11_shift.npz` with a literal key list. The construction is
transcribed here UNCHANGED -- same constants, same seed, same order of random draws --
so that moving it moves no number. That equality is not asserted, it is CHECKED:
`tests/test_ch11_experiments.py::test_shift_cache_matches_the_figure_construction`
rebuilds the figure script's own `build()` and compares array by array.

EVERY CONSTANT BELOW IS THE OWNER'S, NOT THIS SCRIPT'S. Neo's FINAL SPEC at the
`fig:pa-shift` site in `book/chapters/11-production-assessment.tex` pins K, the segment
names, the flat levels, the noise sd, both weight vectors, the point count and the
launch index; Judge's 2026-08-22 ruling ratifies the same numbers (levels
[4.0, 9.0, 14.0] m, weights [0.70, 0.20, 0.10] -> [0.35, 0.35, 0.30], the aggregate
stepping 6.00 -> 8.75 m). Nothing here is chosen by the emitter. If the owner changes a
constant, it changes HERE and nowhere else, and the figure picks it up by reloading.

THE SEED IS DISCLOSED AND SO IS WHY IT IS NOT THE WAVE'S DEFAULT -- see the
`seed_choice` definition. Short version: the identity and the 2.75 m step are EXACT in
the levels and weights and hold for every seed; the seed only decides whether a sample
MEDIAN lands inside one of the owner's constants, so the choice cannot flatter the
result. Fig flagged that the bound reads better as a multiple of the MEDIAN's own
sampling sd than of the sample sd, and this emitter's check is written that way.

Run:  python3 book/code/ch11/11_shift.py    [NVMT_FAST=1]
Emits: book/figures/data/11_shift{,_fast}.npz + .prov.json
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

DATA_DIR = cache.DATA_DIR
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SUFFIX = "_fast" if FAST else ""

# ---------------------------------------------------------------------------
# the owner's pinned construction (see the docstring: none of this is the emitter's)
# ---------------------------------------------------------------------------
SPEC = "sec:pa-shift FINAL SPEC (Neo, 2026-08-22c) at the fig:pa-shift site"
SEGMENT_NAMES = ["walking, outdoors", "walking, indoors", "standing still"]
LEVELS_M = np.array([4.0, 9.0, 14.0])          # flat PER-SEGMENT P90 position error,
                                               # metres. Per-segment, not fleet: see
                                               # definitions.aggregation_rule --
                                               # percentiles do not mix.
NOISE_SD_M = 0.25
N_POINTS, LAUNCH_INDEX = 60, 30
W_BEFORE = np.array([0.70, 0.20, 0.10])
W_AFTER = np.array([0.35, 0.35, 0.30])
SEED = 20260831

# Assert (5) is the owner's and its CONSTANT is preserved exactly; only the UNITS in
# which the emitter states it are new. See `_median_sampling_sd_m`.
MED_SHIFT_BOUND_FRAC_OF_NOISE_SD = 0.5


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(CODE), text=True).strip()
    except Exception:
        return "unknown"


def _median_sampling_sd_m(sd_m, n_per_side):
    """Sampling standard deviation of the DIFFERENCE of two independent sample medians,
    each taken over `n_per_side` draws from a normal with sd `sd_m`.

    The asymptotic sd of a sample median is sqrt(pi/2) * sigma / sqrt(n) = 1.2533 sigma
    / sqrt(n), and the difference of two independent ones multiplies that by sqrt(2).

    WHY THE EMITTER COMPUTES THIS AT ALL. The owner's assert (5) is stated as a fraction
    of the SAMPLE sd -- |median(before) - median(after)| < 0.5 * noise sd, per segment.
    That constant is preserved untouched. But a fraction of the sample sd is not a
    natural scale for a statistic about medians: the same 0.125 m bound is loose at
    n = 500 and tight at n = 5, and reading it as "half a noise sd" invites the
    conclusion that it is a generous bound when at these sizes it is about one and a
    half sampling sigma, which is why roughly a third of seeds fail it. Publishing the
    bound in BOTH units is what makes the seed disclosure auditable rather than a
    confession (Fig's flag to Neo, honoured here).
    """
    return float(np.sqrt(np.pi / 2.0) * sd_m / np.sqrt(n_per_side) * np.sqrt(2.0))


def build():
    """The construction, in the spec's own key names.

    This is `book/figures/11_shift.py`'s `build()` transcribed with no change of any
    kind, including the order of the random draws -- the noise is drawn ONCE, in one
    call, as the spec requires. Any edit here moves the figure.
    """
    rng = np.random.default_rng(SEED)
    t = np.arange(N_POINTS, dtype=float)
    s = LEVELS_M[None, :] + rng.normal(0.0, NOISE_SD_M, (N_POINTS, 3))
    w = np.empty((N_POINTS, 3))
    w[:LAUNCH_INDEX] = W_BEFORE                # a STEP at the launch, never a ramp:
    w[LAUNCH_INDEX:] = W_AFTER                 # a ramp invites the reader to hunt
    a = (w * s).sum(axis=1)                    # for a transient
    return {
        "t_grid": t,
        "launch_index": LAUNCH_INDEX,
        "segment_series": s,
        "segment_weights": w,
        "aggregate_series": a,
        "segment_names": np.array(SEGMENT_NAMES),
        "recon_max_abs_err": float(np.max(np.abs(a - (w * s).sum(axis=1)))),
        "post_launch_delta": float(a[LAUNCH_INDEX:].mean() - a[:LAUNCH_INDEX].mean()),
    }


def main():
    z = build()
    T, S, W, A = z["t_grid"], z["segment_series"], z["segment_weights"], z["aggregate_series"]
    L = int(z["launch_index"])
    arrays = dict(z)

    print(f"Ch11 prior-shift construction (FAST={FAST}) -- DISCLOSED SYNTHETIC, "
          f"no corpus anywhere in this file")
    print(f"  {len(SEGMENT_NAMES)} segments at {LEVELS_M.tolist()} m, noise sd "
          f"{NOISE_SD_M} m, {N_POINTS} points, launch at index {L}, seed {SEED}")

    # ---------------- the identity, as KEYS rather than as caption arithmetic ------
    # The two ends of the identity are EXACT in the levels and the weights. The DRAWN
    # means carry the noise and differ in the third digit (6.00 vs 6.00, 8.75 vs 8.76),
    # and the caption, the section and Judge's ruling all quote the exact pair -- so
    # both are published, under names that say which is which. One number per quantity
    # across every layer, and nobody has to re-derive a dot product from prose.
    exact_before = float(LEVELS_M @ W_BEFORE)
    exact_after = float(LEVELS_M @ W_AFTER)
    arrays["aggregate_exact_before_m"] = np.float64(exact_before)
    arrays["aggregate_exact_after_m"] = np.float64(exact_after)
    arrays["aggregate_exact_delta_m"] = np.float64(exact_after - exact_before)
    arrays["aggregate_drawn_mean_before_m"] = np.float64(A[:L].mean())
    arrays["aggregate_drawn_mean_after_m"] = np.float64(A[L:].mean())
    arrays["flat_levels_m"] = LEVELS_M
    arrays["weights_before"] = W_BEFORE
    arrays["weights_after"] = W_AFTER
    arrays["noise_sd_m"] = np.float64(NOISE_SD_M)
    arrays["n_points"] = np.float64(N_POINTS)
    arrays["seed"] = np.float64(SEED)
    arrays["spec_source"] = SPEC

    # ---------------- the checks. THE ARITHMETIC IS THE FIGURE'S CLAIM -------------
    # so this emitter fails rather than publishing a cache that merely looks right.
    # These are the spec's five, moved here from the figure script so that the CACHE
    # cannot exist unless they hold; the figure keeps its own copy as a consumer-side
    # guard, which is the correct duplication (a producer proves it, a consumer
    # re-checks what it loaded).
    recon = float(np.max(np.abs(A - (W * S).sum(axis=1))))
    assert recon < 1e-12, recon                                        # (1)
    assert np.allclose(W.sum(axis=1), 1.0, atol=1e-12)                 # (2)
    slope_rise = np.array([abs(np.polyfit(T, S[:, k], 1)[0]) * (N_POINTS - 1)
                           for k in range(3)])
    assert slope_rise.max() < NOISE_SD_M, slope_rise                   # (3)
    delta = float(z["post_launch_delta"])
    assert delta >= 2.0 and delta >= 4.0 * NOISE_SD_M, delta           # (4)

    # (5) "no segment moved" is the sentence this figure exists to support, so the
    #     check is the sentence and not a proxy for it. The owner's CONSTANT is
    #     untouched; the emitter states it in the median's own sampling units as well,
    #     and publishes both, so the seed disclosure below can be audited.
    med_shift = np.array([abs(np.median(S[:L, k]) - np.median(S[L:, k]))
                          for k in range(3)])
    bound_m = MED_SHIFT_BOUND_FRAC_OF_NOISE_SD * NOISE_SD_M
    samp_sd = _median_sampling_sd_m(NOISE_SD_M, L)
    bound_in_sampling_sd = bound_m / samp_sd
    worst_in_sampling_sd = float(med_shift.max() / samp_sd)
    assert worst_in_sampling_sd < bound_in_sampling_sd, (
        f"assert (5) in the median's own units: worst per-segment median shift is "
        f"{worst_in_sampling_sd:.3f} sampling sd against a bound of "
        f"{bound_in_sampling_sd:.3f} ({med_shift.max():.4f} m against {bound_m:.4f} m)")
    # the equivalent statement in the owner's units must agree -- if these two ever
    # disagree the restatement is wrong, not the data
    assert med_shift.max() < bound_m, med_shift
    assert abs(exact_before - 6.00) < 1e-12                            # (6)
    assert abs(exact_after - 8.75) < 1e-12

    arrays["recon_max_abs_err"] = np.float64(recon)
    arrays["per_segment_median_shift_m"] = med_shift
    arrays["per_segment_fitted_rise_over_span_m"] = slope_rise
    arrays["median_shift_bound_m"] = np.float64(bound_m)
    arrays["median_diff_sampling_sd_m"] = np.float64(samp_sd)
    arrays["median_shift_bound_in_sampling_sd"] = np.float64(bound_in_sampling_sd)
    arrays["worst_median_shift_in_sampling_sd"] = np.float64(worst_in_sampling_sd)

    print(f"  identity: exact {exact_before:.2f} -> {exact_after:.2f} m "
          f"(step +{exact_after - exact_before:.2f}); drawn means "
          f"{A[:L].mean():.4f} -> {A[L:].mean():.4f} m")
    print(f"  checks: reconstruction {recon:.2e}; worst fitted rise "
          f"{slope_rise.max():.4f} m < {NOISE_SD_M} m; delta {delta:.4f} m")
    print(f"  assert (5): worst per-segment median shift {med_shift.max():.4f} m "
          f"= {worst_in_sampling_sd:.3f} sampling sd, against the owner's "
          f"{bound_m:.4f} m = {bound_in_sampling_sd:.3f} sampling sd")

    # ---------------- span, definitions, how_to_read -------------------------------
    arrays["span"] = (
        f"NO POPULATION AND NO CORPUS -- this cache is a CONSTRUCTION, and its 'span' is "
        f"its own definition: {len(SEGMENT_NAMES)} segments held flat at "
        f"{LEVELS_M.tolist()} m with i.i.d. Gaussian noise sd {NOISE_SD_M} m drawn once, "
        f"{N_POINTS} daily points, a STEP in the mixing weights at index {LAUNCH_INDEX} "
        f"from {W_BEFORE.tolist()} to {W_AFTER.tolist()}, aggregate "
        f"a(t) = sum_k w_k(t) s_k(t), seed {SEED}. Every constant is the section owner's "
        f"({SPEC}); nothing here was measured and no number may be quoted as a "
        f"measurement of anything."
    )
    arrays["source_kind"] = "disclosed-synthetic (constructed; no corpus, no device)"
    arrays["definitions"] = json.dumps({
        "aggregation_rule": (
            "a(t) is the SHARE-WEIGHTED AVERAGE of the three segment P90s, which is how "
            "a fleet dashboard produces one headline number from segments. It is NOT the "
            "pooled fleet P90: PERCENTILES DO NOT MIX, so pooling every session and "
            "taking the P90 gives a different number from the same sessions, and there "
            "are no weights for which the two agree in general. The identity below is "
            "exact BY THIS RULE, not by any property of percentiles. Stated because the "
            "combination of `LEVELS_M`'s 'P90 position error' comment and `identity` "
            "read together invites exactly the defect the cross-chapter gate caught on "
            "fig:pa-shift (Nova via Neo, 2026-08-22): a reader concludes the figure "
            "draws a pooled percentile, which would be false."),
        "identity": ("a(t) = sum_k w_k(t) s_k(t), exactly, BY `aggregation_rule` above. `recon_max_abs_err` is the "
                     "residual of that reconstruction and is checked below 1e-12 before "
                     "this cache is written -- the identity IS the figure's claim, so "
                     "the emitter fails rather than publishing something that merely "
                     "looks right."),
        "exact_vs_drawn": ("`aggregate_exact_{before,after}_m` are the dot products "
                           "LEVELS . w, which are 6.00 and 8.75 m with no noise in them "
                           "at all; `aggregate_drawn_mean_{before,after}_m` are the "
                           "means of the drawn series and carry the noise (6.00 and "
                           "8.76). The caption, the section and Judge's ruling quote the "
                           "EXACT pair, so quote those two keys and not the drawn means."),
        "seed_choice": (
            f"seed {SEED}, disclosed. The identity and the "
            f"{exact_after - exact_before:.2f} m step are exact in the levels and "
            "weights and hold for EVERY seed, so the choice cannot flatter the result; "
            "it decides only whether a sample MEDIAN lands inside the owner's assert "
            "(5). That bound is 0.5 x the noise sd = "
            f"{bound_m:.4f} m, which at {LAUNCH_INDEX} points a side is "
            f"{bound_in_sampling_sd:.3f} times the sampling sd of the difference of two "
            f"medians ({samp_sd:.4f} m) -- about one and a half sigma per segment, with "
            "all three required to clear it, so roughly a third of seeds fail it by "
            f"construction. This seed's worst is {med_shift.max():.4f} m "
            f"({worst_in_sampling_sd:.3f} sampling sd). Both unit systems ship "
            "(`median_shift_bound_m` and `median_shift_bound_in_sampling_sd`) because "
            "the fraction-of-sample-sd form reads as a generous bound and is not one."),
        "checks": ("six, all enforced in the emitter before `np.savez`: (1) the "
                   "reconstruction is exact to 1e-12; (2) the weights are a partition at "
                   "every t; (3) no segment trends -- the fitted rise over the whole span "
                   "stays inside the segment's own noise sd; (4) the step is unmistakable "
                   "at printed width, >= 2.0 m AND >= 4 x the noise sd; (5) per-segment "
                   "|median(before) - median(after)| clears the owner's bound, checked in "
                   "the median's own sampling units and cross-checked in the owner's; "
                   "(6) the two exact aggregate levels are 6.00 and 8.75 m."),
        "fast_arm": ("`NVMT_FAST=1` emits `11_shift_fast.npz` whose numeric payload is "
                     "IDENTICAL to the full arm's. There is nothing to shorten -- the "
                     "construction is 60 points of arithmetic -- and the arm exists only "
                     "so the shared smoke-run gates (determinism, and never writing into "
                     "the committed data directory) cover this emitter like every other. "
                     "It is not a smaller version of the result; it is the same result."),
    })
    arrays["how_to_read"] = (
        "THREE THINGS, and the first one is the reason this cache exists at all.\n\n"
        "(1) NOTHING HERE IS MEASURED. Every series is constructed from constants the "
        "section owner pinned, to make an arithmetic identity visible. No number in this "
        "cache is evidence about any device, corpus, segment population or deployment, "
        "and a sentence of the form 'in production, standing still is 14 m' is not "
        "supported by anything here -- 14.0 is a constant somebody chose so that three "
        "levels would be legible on one axis. The caption and the alt text each disclose "
        "this in a sentence of their own; so does `span`, and so does `source_kind`.\n\n"
        "(2) QUOTE THE EXACT PAIR, NOT THE DRAWN MEANS. 6.00 -> 8.75 m and the +2.75 m "
        "step are properties of the levels and the weights and are true for every seed. "
        "The drawn means are 6.00 and 8.76 and are properties of this seed. They are "
        "published under names that say which is which precisely so the two never get "
        "swapped in a caption.\n\n"
        "(3) THE STEP IS NOT A DEGRADATION AND THE VOCABULARY IS LOAD-BEARING. The "
        "phenomenon is PRIOR (LABEL) SHIFT, in those words. Nothing regressed: every "
        "segment is flat to within a few centimetres of its own median across the launch "
        "(`per_segment_median_shift_m`), and the aggregate moved because the WEIGHTS "
        "moved. The words drift, regression, bug and fix have no referent in this cache."
    )
    arrays["git_commit"] = _git()

    name = f"11_shift{SUFFIX}"
    cache.require_span(name, arrays)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(DATA_DIR / f"{name}.npz", **arrays)

    scalars = {k: float(np.asarray(arrays[k])) for k in sorted(arrays)
               if np.asarray(arrays[k]).dtype.kind in "fiub"
               and np.asarray(arrays[k]).ndim == 0}
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:pa-shift (sec:pa-shift)",
        "script": "book/code/ch11/11_shift.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": "disclosed-synthetic (constructed; no corpus, no device, no measurement)",
        "sources": ["none. Every constant is the section owner's, pinned at the "
                    f"fig:pa-shift site: {SPEC}, ratified by Judge's 2026-08-22 ruling."],
        "span": str(arrays["span"]),
        "seed": SEED,
        "definitions": json.loads(str(arrays["definitions"])),
        "how_to_read": str(arrays["how_to_read"]),
        "spec_key_list": ["t_grid", "launch_index", "segment_series",
                          "segment_weights", "aggregate_series", "segment_names",
                          "recon_max_abs_err", "post_launch_delta"],
        "headline_numbers": scalars,
        "provenance_note": (
            "MOVED OUT OF THE FIGURE SCRIPT, 2026-08-22 (Cody, S12), at that script's "
            "own request: `book/figures/11_shift.py` carried this construction inline in "
            "`build()` because the owner's spec named a cache that did not exist and "
            "figures may not write caches. The transcription is byte-faithful -- same "
            "constants, same seed, same single `rng.normal` call -- so NO NUMBER MOVES, "
            "and that equality is CHECKED rather than asserted, by "
            "tests/test_ch11_experiments.py::test_shift_cache_matches_the_figure_"
            "construction, which rebuilds the figure's own `build()` and compares array "
            "by array. The figure swaps `build()` for a load of this cache on its next "
            "touch; that is the figure owner's edit, not this script's."),
    }, indent=2))
    print(f"\nCached {DATA_DIR / name}.npz  ({len(arrays)} keys)")
    print(f"Cached {DATA_DIR / name}.prov.json  ({len(scalars)} headline numbers)")
    print("\nDone.")


if __name__ == "__main__":
    main()
