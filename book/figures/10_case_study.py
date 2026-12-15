"""Figure: three starts, one route pair, one filter (fig:cs-case-study),
sec:cs-case-study.

VISUALIZE-ONLY. Everything is read from Cody's committed sweep
`book/figures/data/10_init_sweep.npz`, real arm: ULISS S1/TEST_01 and
S2/TEST_06 at Ch6's handheld configuration, against the foot reference.

TWO ARMS ON THE REAL PAIR, NOT THREE, and the chapter already says why: the
real pair was swept over honest and over-confident priors only, so the
uninformative arm is a cell of the SYNTHETIC grid and lives in
fig:cs-wrong-init. Drawing a third arm here would mean drawing a synthetic
curve on a real-data panel.

SPEC DEVIATION, reported: the spec asks for a TRACK OVERLAY against the
reference. The cache ships no track arrays for these arms -- its real-arm
series are horizontal error and reported heading sigma against time -- so
panel (a)/(b) is error against time. Requested from the cache owner if the
overlay is wanted: estimated and reference north/east for each arm.

TWO FINDINGS THAT MOVED THE SUPPLIED CAPTION VERDICT, and BOTH ARE NOW
DISCHARGED IN THE CACHE ITSELF (kept here because the drawing still turns on
them, and because a reviewer who read the flags needs to see them withdrawn):

 1. "never met the settling criterion at all" IS TRUE OF ONE ROUTE, NOT THE
    PAIR. S1/TEST_01's confidently wrong arm never settles (NaN). S2/TEST_06's
    settles at 139.4 s -- late, but it settles. `headline__real_worst_init_
    settle_s` used to be NaN, because a NaN in a two-element summary swallows
    the other element. It is now NaN-AWARE: it reports 139.4 s and publishes
    `..._n_routes_never_settled` = 1 beside it, and the assert below pins the
    corrected behaviour rather than the defect.
 2. The pooled percentiles are the MEAN OF THE TWO ROUTE MEDIANS, not a
    pooled percentile: (4.34 + 0.78)/2 = 2.56 exactly reproduces
    `headline__real_good_init_trans_p50_m`. With n = 2 that average hides a
    5.6x spread between the routes. The cache's `how_to_read` now says so in
    its own words and publishes `headline__real_*_init__<route>__*`; this
    figure prints PER ROUTE either way.

The heading quantity in this cache is the filter's own REPORTED 1-sigma and
never an error, because ULISS carries no attitude reference. NO HEADING COLUMN
IS DRAWN HERE, which is why the disclosure that used to sit in this figure's
footer is the caption's job and not the drawing's: a footer keys what is on the
page. The measured seed offsets are published in the sidecar.

Run:  python3 book/figures/10_case_study.py
"""
import hashlib
import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint)
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "10_case_study"
z = np.load(DATA / "10_init_sweep.npz", allow_pickle=True)
SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]


def S(k):
    return float(z[k])


ROUTES = [("S1_TEST_01", "S1/TEST\\_01"), ("S2_TEST_06", "S2/TEST\\_06")]
ARMS = [("good", "h0_honest_truth", "well initialized", TEAL),
        ("worst", "h180_overconfident_city", "confidently wrong", CORAL)]
TRANSIENT_S = 60.0

# --- asserts -----------------------------------------------------------------
# (1) the two arms differ in their initial condition and in nothing else: same
#     record, same estimator, same gate. The cache states it; the shapes agree.
for r, _ in ROUTES:
    assert len(z[f"fig_{r}_perr_good_init_m"]) == len(z[f"fig_{r}_perr_worst_init_m"])
# (2) the pair "percentile" really is a mean of two route medians (the flag).
pair_good_trans = np.mean([S(f"real__{r}_h0_honest_truth__trans_p50_m")
                           for r, _ in ROUTES])
assert np.isclose(pair_good_trans, S("headline__real_good_init_trans_p50_m"))
# (3) the never-settling verdict belongs to ONE route, not the pair.
s1 = S("real__S1_TEST_01_h180_overconfident_city__settle_s")
s2 = S("real__S2_TEST_06_h180_overconfident_city__settle_s")
assert np.isnan(s1) and np.isfinite(s2), (s1, s2)
# ... and the pooled settle key no longer swallows it. This assert used to pin
# the DEFECT (the key was NaN); the cache owner made it NaN-aware, so it now
# pins the FIX: the pooled key reports the route that did settle, and the count
# of routes that never did travels beside it.
assert np.isclose(S("headline__real_worst_init_settle_s"), s2)
assert int(S("headline__real_worst_init_n_routes_never_settled")) == 1

f = plt.figure(figsize=(5.15, 4.25))
gs = f.add_gridspec(2, 2, height_ratios=[1.0, 0.92], hspace=0.58, wspace=0.16,
                    left=0.105, right=0.975, top=0.905, bottom=0.145)
axes = [f.add_subplot(gs[0, 0]), f.add_subplot(gs[0, 1])]
axl = f.add_subplot(gs[1, :])

# ── (a)/(b) horizontal error against time, one panel per route ───────────────
for k, (ax, (r, rlab)) in enumerate(zip(axes, ROUTES)):
    t = np.asarray(z[f"fig_{r}_t_s"], float)
    ax.axvspan(0, TRANSIENT_S, color=tint(NEUTRAL_GRAY, 0.94), lw=0, zorder=0)
    for key, _, alab, col in ARMS:
        e = np.asarray(z[f"fig_{r}_perr_{key}_init_m"], float)
        ax.plot(t, np.maximum(e, 0.08), "-", color=col, lw=1.15, alpha=0.95,
                zorder=4 if key == "worst" else 3)
    ax.set_yscale("log")
    ax.set_ylim(0.08, 1.2e5)
    ax.set_xlim(0, float(t[-1]))
    ax.tick_params(labelsize=6.8)
    ax.tick_params(axis="both", which="minor", length=0)
    ax.grid(False)
    ax.grid(axis="y", alpha=0.18, lw=0.35)
    ax.set_xlabel("time from power-on (s)", fontsize=7.4)
    ax.text(0.0, 1.045, "(%s) %s" % ("ab"[k], rlab), transform=ax.transAxes,
            fontsize=7.0, color=INK, ha="left", va="bottom")
    if k == 0:
        ax.set_ylabel("horizontal error (m, log)", fontsize=7.4)
        # INSET, not flush. Centred on the band's midpoint the word hung past
        # the left spine and into the y-tick column; left-anchored at t = 3 s it
        # still started 1.4 pt from the spine and read as an overhang at print
        # size. At t = 10 s it clears the spine by 4.5 pt. It runs a little past
        # the band's right edge because "transient" is 32 pt of type and the
        # band is 27 pt of page -- the word cannot fit inside the thing it
        # names, and hanging it off the right is the harmless direction.
        ax.text(10.0, 4.0e4, "transient", fontsize=6.2,
                color=NEUTRAL_GRAY, ha="left", va="center")
    else:
        ax.set_yticklabels([])

# direct labels, on the route where each arm has the clearer stretch of air
# t = 272, not 250: centred at 250 the white bbox reached back to t = 188 and
# ERASED the teal arm's deepest dip of the whole record at t ~ 200. A label may
# sit over empty axis; it may not delete the excursion next to it.
# y = 2.05, not 1.6: at 1.6 the label straddled the 10^0 gridline, so its bbox
# punched a hole in a decade rule (Vista). At 2.05 it sits in the clear decade
# between the gridline and the teal trace above it, and no rule is broken.
axes[0].text(272, 2.05, "well initialized", color=TEAL, fontsize=6.6,
             ha="center", va="top", bbox=WBOX, zorder=8)
axes[0].text(150, 4.0e3, "confidently wrong", color=CORAL, fontsize=6.6,
             ha="center", va="bottom", bbox=WBOX, zorder=8)
# Anchor to the cached initial plateau rather than an empty guessed location.
_plateau_t = np.asarray(z[f"fig_{ROUTES[0][0]}_t_s"], float)
_plateau_e = np.asarray(z[f"fig_{ROUTES[0][0]}_perr_worst_init_m"], float)
_plateau_i = int(np.flatnonzero(_plateau_t > 0)[0])
axes[0].annotate("", xy=(_plateau_t[_plateau_i], _plateau_e[_plateau_i]), xytext=(120, 4.0e3),
                 arrowprops=dict(arrowstyle="->", lw=0.7, color=tint(CORAL, 0.3),
                                 connectionstyle="arc3,rad=0.25", shrinkB=0), zorder=7)
# RIGHT of the coral riser, not across it: at t = 6 s this label began left of
# the spine AND ran through the vertical the coral arm drops down, which is the
# one stroke that shows where "2 km out" is on the axis.
axes[0].text(22, 2.6e2, "starts $2$\\,km out\n(city prior)", color=NEUTRAL_GRAY,
             fontsize=6.0, ha="left", va="center", zorder=8)

# ── (c) the ladder: per-route percentiles and whether the arm ever settled ───
rows = []
for r, rlab in ROUTES:
    for key, cell, alab, col in ARMS:
        p = f"real__{r}_{cell}__"
        rows.append((f"{rlab}, {alab}", S(p + "trans_p50_m"), S(p + "warm_p50_m"),
                     S(p + "settle_s"), col))
y = np.arange(len(rows))[::-1]

for yy, (lab, tr, wa, st, col) in zip(y, rows):
    axl.plot([tr, wa], [yy, yy], "-", color=tint(col, 0.72), lw=1.0, zorder=1)
    axl.plot([tr], [yy], "o", color=col, ms=4.4, mfc="white", mew=1.2, zorder=4)
    axl.plot([wa], [yy], "o", color=col, ms=4.4, zorder=4)
    axl.text(0.30, yy + 0.20, lab, fontsize=6.4, color=INK, ha="left",
             va="bottom")
    txt = "never" if not np.isfinite(st) else ("$<1$\\,s" if st < 1 else f"{st:.0f}\\,s")
    axl.text(1.0, yy, txt, transform=axl.get_yaxis_transform(), fontsize=6.6,
             color=CORAL if not np.isfinite(st) else NEUTRAL_GRAY,
             ha="right", va="center")

axl.set_xscale("log")
axl.set_xlim(0.28, 30.0)
axl.set_ylim(-0.80, len(rows) + 0.05)
axl.set_yticks([])
axl.spines["left"].set_visible(False)
axl.tick_params(axis="x", labelsize=6.8)
axl.tick_params(axis="x", which="minor", length=0)
axl.set_xlabel("median horizontal error (m, log scale)", fontsize=7.4)
axl.grid(False)
axl.grid(axis="x", alpha=0.20, lw=0.35)
axl.text(0.0, 1.045, "(c)", transform=axl.transAxes, fontsize=7.0,
         color=NEUTRAL_GRAY, ha="left", va="bottom")
axl.text(1.0, 1.045, "settles?", transform=axl.transAxes, fontsize=6.6,
         color=NEUTRAL_GRAY, ha="right", va="bottom")
axl.text(0.50, len(rows) - 0.02,
         "open $=$ transient span ($t \\leq 60$\\,s)\\quad filled $=$ warm span",
         fontsize=6.4, color=NEUTRAL_GRAY, ha="left", va="bottom")

# THE FOOTER IS GONE, and its own content is why. It said "every heading column
# here is the filter's own reported sigma" -- and this figure draws NO heading
# column, so it keyed nothing on the drawing; it was chapter context, and the
# caption already carries it word for word (Vista scored this pair "verbatim").
# CAPTION FLAG (Tracer): the caption introduces it with "What the position
# columns cannot show sits in the footer:" and that pointer now has no referent.
# The disclosure itself must stay in the caption; only the pointer changes.
# The two seed angles are still published in the sidecar below.
seed1 = S("real_S1_TEST_01__seed_heading_error_deg")
seed2 = S("real_S2_TEST_06__seed_heading_error_deg")

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS S1/TEST_01 and S2/TEST_06 (Fu 2023), whole record as "
                   "cached, foot reference clipped to the inertial span and "
                   "rigidly aligned ONCE against the GNSS fixes",
        "version": "book/code/ch10/10_init_sweep.py + 10_init_sweep_heading.py -> "
                   "10_init_sweep.npz "
                   "(sim.tracker.LooselyCoupledEKF at ULISS_REAL_CFG)",
        "license": "Etalab Open License 2.0 (ULISS); nvmt code MIT",
        "cached_array": "book/figures/data/10_init_sweep.npz",
        "cache_sha256": hashlib.sha256((DATA / "10_init_sweep.npz").read_bytes()).hexdigest(),
        "producer_provenance": "book/figures/data/10_init_sweep.prov.json",
        "refresh_scope": "2026-09-12 full-PV diagnostic refresh: this real-route figure draws no NEES and all its accuracy/settling arrays are unchanged.",
        "cache_key": "fig_{route}_t_s, fig_{route}_perr_{good,worst}_init_m, "
                     "real__{route}_{cell}__{trans_p50_m,warm_p50_m,settle_s}, "
                     "real_{route}__seed_heading_error_deg",
        "note": "Two arms, one record each, differing ONLY in the state and "
                "covariance handed to the recursion: h0_honest_truth (well "
                "initialized) and h180_overconfident_city (confidently wrong, a "
                "2 km city prior asserted at 1 m). Same stream, same estimator, "
                "same gate. TWO FLAGS TO THE SECTION OWNER, BOTH NOW "
                "DISCHARGED IN THE CACHE: (1) 'never met the settling criterion "
                "at all' holds for S1/TEST_01 only -- S2/TEST_06's confidently "
                "wrong arm settles at 139.4 s; the pooled key used to be NaN "
                "because NaN swallows the other element of a two-element "
                "summary, and it is now NaN-aware and ships "
                "n_routes_never_settled=1 beside it. (2) headline__real_*_p50_m "
                "is the MEAN OF TWO ROUTE MEDIANS, not a pooled percentile, and "
                "with n=2 it hides a 5.6x spread; the cache's how_to_read now "
                "says so and publishes per-route keys. This figure prints per "
                "route either way. Settle criterion: error < 5 m AND reported "
                "1-sigma < 10 m, both held 30 s. Heading is the filter's "
                "REPORTED sigma throughout and NO heading column is drawn here, "
                "so the reported-sigma disclosure belongs to the caption; the "
                "measured seed offsets are in params below. " + str(z["span"]),
    },
    seed=None,
    params={
        "routes": [r for r, _ in ROUTES],
        "arms": {k: c for k, c, _, _ in ARMS},
        "transient_boundary_s": TRANSIENT_S,
        "per_route": {f"{r}_{k}": {
            "trans_p50_m": S(f"real__{r}_{c}__trans_p50_m"),
            "warm_p50_m": S(f"real__{r}_{c}__warm_p50_m"),
            "settle_s": S(f"real__{r}_{c}__settle_s"),
            "frac_rejected_transient": S(f"real__{r}_{c}__frac_rejected_transient"),
        } for r, _ in ROUTES for k, c, _, _ in ARMS},
        "pair_mean_of_route_medians": {
            "good_trans_p50_m": S("headline__real_good_init_trans_p50_m"),
            "good_warm_p50_m": S("headline__real_good_init_warm_p50_m"),
            "worst_trans_p50_m": S("headline__real_worst_init_trans_p50_m"),
            "worst_warm_p50_m": S("headline__real_worst_init_warm_p50_m"),
        },
        "seed_heading_error_deg": {"S1_TEST_01": None if np.isnan(seed1) else seed1,
                                   "S2_TEST_06": None if np.isnan(seed2) else seed2},
        "seed_heading_error_status": {r: str(z[f"real_{r}__seed_heading_error_status"])
                                      for r in ("S1_TEST_01", "S2_TEST_06")},
        "first_moving_t_s": {"S1_TEST_01": S("real_S1_TEST_01__first_moving_t_s"),
                             "S2_TEST_06": S("real_S2_TEST_06__first_moving_t_s")},
    },
)
