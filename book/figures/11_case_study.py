"""Figure: a fleet read without truth, then checked against it
(fig:pa-case-study), sec:pa-case-study.

VISUALIZE-ONLY, from the committed `11_notruth_metrics.npz`: BROAD (Laidig
2021, CC BY 4.0), all 39 real recorded sessions, 23 ordinary and 16 with a
deliberate disturbance.

TWO SPANS IN ONE FIGURE, AND THEY ARE NOT THE SAME SPAN. Rows (a) and (b) are
truth-free rungs read over the WHOLE SESSION -- every sample of each trial;
BROAD's `movement` mask is loaded by the emitter and deliberately left
unapplied. Row (c)'s hidden truth is the OptiTrack-referenced RMSE computed
over that movement mask. This file said "on the corpus's own movement mask" of
the whole figure until 2026-08-22, which was true of (c) only.

The cache was re-emitted 2026-08-22: its `span` now reads WHOLE SESSION and it
carries `movement_mask_frac_*`, so the cache and this docstring agree.

ONE POPULATION IN ONE ORDER ACROSS ALL THREE ROWS. The x axis is the session,
in the cache's `trials` order, so a reader can follow a single session from
what the fleet could have seen down to what the grader held. That is the whole
design: three rows, one ordering, no re-sorting anywhere.

THE PAIR IS THE POINT, AND WHAT IT SHOWS IS A DETECTION CONTRAST. The gate
rate flags 0.75 of the disturbed sessions and the innovation statistic 0.25, at
the SAME realized false-alarm rate, so that comparison is fair and decisive.
THE RANKING COMPARISON IS NOT. Graded against this book's own filter the two
rank correlations are 0.20 [-0.13, 0.50] and 0.68 [0.43, 0.84]: the intervals
OVERLAP, and the gate's spans zero. Under VQF they were disjoint, which is why
this figure used to say "the one that flags better ranks worse" -- **that
sentence was a supported claim under one grading arm and an overclaim under the
other, and re-keying ARM did not by itself retire it.** The annotation now
states the detection contrast and says in words that the ranking comparison
decides nothing; two asserts hold the overlap and the zero-crossing, so a
regenerated cache that separates them breaks the render instead of leaving a
retired sentence on the page.

THE THRESHOLD IS RECOMPUTED, NOT COPIED: the 90th percentile over the 23
undisturbed sessions, and the script asserts that the false-alarm rate it
produces equals the cache's own `far__` value to 1e-9. It is labelled with the
REALIZED 13 %, never with a nominal 10 %.

FOUR THINGS DELIBERATELY NOT DRAWN, all on the section owner's instruction:
the magnet dose ladder (n = 1 per dose; a five-point line would assert the
trend the prose explicitly denies), any area-under-curve value (theirs is 1.0 on
n = 8 and quoting it as an operating point is the defect the caveat exists to
prevent), any per-kind comparison (4- and 5-trial groups drawn as
distributions overstate them), and the degenerate dose p-value.

Run:  python3 book/figures/11_case_study.py
"""
import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint)
from provenance import write_prov

NAME = "11_case_study"
z = np.load(DATA / "11_notruth_metrics.npz", allow_pickle=True)
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

TRIALS = [str(t) for t in z["trials"]]
DIST = np.asarray(z["trial_is_disturbed"], bool)
N = len(TRIALS)
N_D, N_U = int(DIST.sum()), int((~DIST).sum())
X = np.arange(1, N + 1)

GATE = "r3_magnorm_gate_rate_selfref"
NIS = "r1_mag_nis_p50"
ARM = "EKF_thischapter"          # THIS BOOK'S filter, and panel (c) plots its
#                                  hidden error, so every rho/CI/n on the page
#                                  is graded against the row the page shows.


def rung(k):
    return np.asarray(z[f"rung__{k}"], float)


def stat(prefix, k):
    return float(z[f"{prefix}__{ARM}__{k}"])


HIDDEN = np.asarray(z[f"hidden_truth__{ARM}_total_rmse_deg"], float)

ROWS = []
for key, title in ((GATE, "field-magnitude\ngate rate (median)"),
                   (NIS, "normalized innovation\nstatistic (median)")):
    v = rung(key)
    thr = float(np.percentile(v[~DIST], 90))
    flagged = v > thr
    far = float(flagged[~DIST].sum()) / N_U
    det = float(flagged[DIST].sum()) / N_D
    ROWS.append(dict(key=key, title=title, v=v, thr=thr, flagged=flagged,
                     far=far, det=det, rho=stat("rho", key),
                     lo=stat("rho_ci_lo", key), hi=stat("rho_ci_hi", key),
                     n=int(stat("rho_n", key))))

# --- the four asserts the spec requires --------------------------------------
for r in ROWS:
    # (1) the drawn threshold IS the 90th percentile over the undisturbed subset
    assert np.isclose(r["thr"], np.percentile(r["v"][~DIST], 90))
    # (3) the realized false-alarm rate equals the cached value
    assert abs(r["far"] - stat("far", r["key"])) < 1e-9, r["key"]
    assert abs(r["det"] - stat("det", r["key"])) < 1e-9, r["key"]
# (2) the flagged disturbed count is recomputed, not asserted
assert int(ROWS[0]["flagged"][DIST].sum()) == round(stat("det", GATE) * N_D) == 12
# (4) the disagreement that IS the figure
assert ROWS[0]["rho"] < ROWS[1]["rho"], "rank order flipped"
assert ROWS[0]["det"] > ROWS[1]["det"], "detection order flipped"
assert np.isclose(ROWS[0]["far"], ROWS[1]["far"]), "the two are not comparable"

f, axes = fig(3, 1, figsize=(5.35, 4.45), sharex=True,
              gridspec_kw={"hspace": 0.40, "left": 0.115, "right": 0.985,
                           "top": 0.925, "bottom": 0.095})

for ax, r in zip(axes[:2], ROWS):
    top = r["v"].max() * 1.70
    ax.axhline(r["thr"], color=NEUTRAL_GRAY, lw=0.8, ls=(0, (3, 2)), zorder=2)
    for i in range(N):
        col = CORAL if DIST[i] else TEAL
        ax.plot([X[i], X[i]], [0, r["v"][i]], "-", color=tint(col, 0.70),
                lw=0.9, zorder=3)
        ax.plot([X[i]], [r["v"][i]], "o", ms=3.6, color=col, zorder=5)
        if r["flagged"][i]:
            ax.plot([X[i]], [r["v"][i]], "o", ms=6.6, mfc="none",
                    mec=tint(col, 0.10), mew=0.9, zorder=6)
    ax.set_ylim(0, top)
    ax.set_ylabel(r["title"], fontsize=6.8)
    ax.tick_params(labelsize=6.8)
    ax.grid(False)
    for sp in ("right", "top"):
        ax.spines[sp].set_visible(False)
    ax.text(N + 0.4, top * 0.97,
            "flags %d of %d disturbed\nrank corr.\\ with (c) %.2f [%.2f, %.2f], $n=%d$"
            % (int(r["flagged"][DIST].sum()), N_D, r["rho"], r["lo"], r["hi"],
               r["n"]),
            fontsize=6.4, color=INK, ha="right", va="top", linespacing=1.45,
            zorder=8)

# ── the row the telemetry never had ─────────────────────────────────────────
axh = axes[2]
axh.set_facecolor(tint(NEUTRAL_GRAY, 0.965))
top = HIDDEN.max() * 1.34
for i in range(N):
    col = CORAL if DIST[i] else TEAL
    axh.plot([X[i], X[i]], [0, HIDDEN[i]], "-", color=tint(col, 0.70), lw=0.9,
             zorder=3)
    axh.plot([X[i]], [HIDDEN[i]], "o", ms=3.6, color=col, zorder=5)
axh.set_ylim(0, top)
axh.set_ylabel("attitude error,\nthis book's own filter (deg)", fontsize=6.8)
# ONE offset for all three rotated labels: at the default they sat at three
# different distances from their spines, which reads as a drawing error.
for _ax in axes:
    _ax.yaxis.set_label_coords(-0.078, 0.5)
axh.tick_params(labelsize=6.8)
axh.grid(False)
for sp in ("right", "top"):
    axh.spines[sp].set_visible(False)
axh.set_xlabel("session, in the corpus's own order "
               "(teal: ordinary \\quad coral: a deliberate disturbance)",
               fontsize=7.4)
axh.set_xlim(0.2, N + 0.8)

for ax, tag, title in zip(axes, ("(a)", "(b)", "(c)"),
                          ("what the fleet could see, without truth",
                           "what the fleet could see, without truth",
                           "what the truth said")):
    ax.text(0.0, 1.02, tag, transform=ax.transAxes, fontsize=7.2,
            color=NEUTRAL_GRAY, ha="left", va="bottom")
axes[0].text(0.055, 1.02, "what a fleet could see, without truth",
             transform=axes[0].transAxes, fontsize=7.2, color=INK,
             ha="left", va="bottom")
# the threshold rule is IDENTICAL in definition and in realized false-alarm
# rate across both rows, so it is stated once instead of twice on top of data
axes[0].text(1.0, ROWS[0]["v"].max() * 1.34 * 0.80,
             "dashed rule in both rows: the 90th percentile over the %d ordinary\n"
             "sessions, %.0f\\,\\%% false alarms realized, and a ring marks a session\n"
             "above it. Here the rule is at %.5f, which at this scale lies on the\n"
             "baseline; in (b) it is at %.4f."
             % (N_U, 100 * ROWS[0]["far"], ROWS[0]["thr"], ROWS[1]["thr"]),
             fontsize=6.4, color=NEUTRAL_GRAY, ha="left", va="top",
             linespacing=1.45, zorder=8)
axes[2].text(0.055, 1.02, "what the grader held back: no shipped fleet has this row",
             transform=axes[2].transAxes, fontsize=7.2, color=INK,
             ha="left", va="bottom")

# THE FINDING CHANGED WHEN THE GRADING ARM DID, and this annotation is why the
# arm fix was not finished by re-keying ARM. Under VQF the two intervals were
# DISJOINT ([0.10, 0.68] against [0.69, 0.92]), so "the one that flags better
# ranks worse" was a supported claim. Under this book's own filter they OVERLAP
# on [0.43, 0.50] and the gate's own interval SPANS ZERO -- so the ranking
# comparison decides nothing, and the sentence became an overclaim the moment
# the arm was corrected. What survives is the DETECTION contrast, which is
# large and is measured at one realized false-alarm rate.
_ov_lo, _ov_hi = max(ROWS[0]["lo"], ROWS[1]["lo"]), min(ROWS[0]["hi"], ROWS[1]["hi"])
assert _ov_lo <= _ov_hi, "the rank intervals no longer overlap; restate the finding"
assert ROWS[0]["lo"] < 0.0 < ROWS[0]["hi"], "the gate interval no longer spans zero"
axes[1].text(1.0, ROWS[1]["v"].max() * 1.34 * 0.95,
             # the counts stay OUT of this block: each row's header already
             # prints "flags N of 16", and repeating them here made the lines
             # long enough to run under (b)'s own header. Three lines of at most
             # 44 characters is what clears it on this measure.
             "detection separates them; ranking does not:\n"
             "the two intervals overlap, and the gate's\n"
             "own includes zero.",
             fontsize=6.4, color=INK, ha="left", va="top", linespacing=1.45,
             bbox=WBOX, zorder=9)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD magnetic-disturbance attitude corpus (Laidig 2021, "
                   "CC BY 4.0), all %d trials: %d ordinary + %d with a "
                   "deliberate disturbance. Rows (a) and (b) read WHOLE "
                   "SESSIONS; row (c)'s hidden truth is over BROAD's movement mask"
                   % (N, N_U, N_D),
        "version": "book/code/ch11 -> 11_notruth_metrics.npz",
        "license": "CC BY 4.0 (BROAD); nvmt code MIT",
        "cached_array": "book/figures/data/11_notruth_metrics.npz",
        "cache_key": "trials, trial_is_disturbed, rung__%s, rung__%s, "
                     "hidden_truth__EKF_thischapter_total_rmse_deg, "
                     "{far,det,rho,rho_ci_lo,rho_ci_hi,rho_n}__%s__*"
                     % (GATE, NIS, ARM),
        "note": "ONE POPULATION IN ONE ORDER across all three rows, so a "
                "session can be traced from what the fleet could see down to "
                "what the grader held. RANKING AND DETECTING ARE DIFFERENT "
                "JOBS and the pair is drawn to show them disagreeing: the gate "
                "rate flags 12 of 16 and ranks at 0.20; the innovation "
                "statistic flags 4 of 16 and ranks at 0.68 -- at the SAME "
                "realized false-alarm rate, which is what makes the comparison "
                "fair. THE GRADING ARM IS NAMED ON THE DRAWING, and the "
                "reason is a defect no value-level audit could see: this "
                "script used to read rho/far/det for VQF while panel (c) "
                "plotted EKF_thischapter's hidden error, so every drawn digit "
                "was correct and the annotation boxes still reported rank "
                "correlations against a DIFFERENT filter's error than the row "
                "beneath them. A PER-ARM KEY PREFIX IS PART OF A NUMBER'S "
                "IDENTITY, like a span or a denominator. Resolved to "
                "EKF_thischapter chapter-wide (Sable): the R1 rungs are that "
                "filter's own innovations and the case study reveals that "
                "filter's errors. det/far are byte-identical under either arm "
                "for both drawn rungs, so only the rank correlations moved "
                "(0.41 -> 0.20, 0.84 -> 0.68), and all four asserts still hold. "
                "Both rank correlations are printed WITH their intervals "
                "and n, never one without the other. The threshold is "
                "RECOMPUTED as the 90th percentile over the ordinary sessions "
                "and asserted to reproduce the cache's own far/det to 1e-9; it "
                "is labelled with the REALIZED 13 %, never a nominal 10 %. "
                "NOT DRAWN, on the section owner's instruction: the magnet dose "
                "ladder (n = 1 per dose), any area-under-curve value, any "
                "per-kind comparison, and the degenerate dose p-value. Four "
                "asserts, including both inequalities that ARE the figure, so a "
                "regenerated cache that flips either breaks the render rather "
                "than quietly arguing the opposite. TWO SPANS IN ONE FIGURE: "
                "rows (a) and (b) read WHOLE SESSIONS, row (c)'s hidden truth "
                "is over BROAD's movement mask. Upstream span: "
                + str(z["span"])[:320],
    },
    seed=int(z["seed"]) if "seed" in z.files else None,
    params={
        "n_sessions": N,
        "n_ordinary": N_U,
        "n_disturbed": N_D,
        "arm_for_published_statistics": ARM,
        # the span this figure did NOT use, machine-readable: the emitter
        # publishes the mask's coverage precisely so "whole session" is a
        # checkable claim and not merely a denial.
        "movement_mask_frac_mean_NOT_APPLIED_TO_ROWS_AB":
            float(z["movement_mask_frac_mean"]),
        "rows": [{"key": r["key"], "threshold": r["thr"],
                  "n_flagged_disturbed": int(r["flagged"][DIST].sum()),
                  "n_flagged_ordinary": int(r["flagged"][~DIST].sum()),
                  "false_alarm_rate": r["far"], "detection_rate": r["det"],
                  "rank_corr": r["rho"], "rank_corr_ci": [r["lo"], r["hi"]],
                  "n": r["n"]} for r in ROWS],
        "hidden_key": "hidden_truth__EKF_thischapter_total_rmse_deg",
        "not_drawn": ["magnet dose ladder", "any AUC", "per-kind comparison",
                      "the degenerate dose Spearman p-value"],
    },
)
