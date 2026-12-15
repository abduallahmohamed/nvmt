"""Figure: what the predictor did to the tracker (fig:mp-case-study),
sec:mp-case-study of the motion-prediction chapter.

REAL DATA, and the end-to-end result only. Reads the committed cache
`book/figures/data/09p_case_study.npz`. This script VISUALISES: every value is
a cache scalar read by key, and nothing is recomputed here.

WHAT AN ARM IS HERE, and it is NOT what it is in fig:mp-horizon. The cache's own
arm_denotes says it in as many words: here an arm is a FILTER RUN fed by a
forecaster, scored by POSITION error over a gap; in 09p_horizon the same tokens
denote a FORECASTER scored by DISPLACEMENT error over a horizon. No number
crosses between the two figures, and neither does an axis.

THE ENCODING is the book's benchmark ladder (fig:af-benchmark, 03_benchmark.py),
reused deliberately so the reader recognises it: one row per arm, a P50 dot, a
P50-to-P90 bar, a DOTTED P90-to-max whisker and a tick at the worst case. Row identity is carried by direct
labels at the left, so the figure has no legend.

TWO ROWS OF PANELS, because the section's honesty turns on the difference:
  row 1  during the dropout      -- where a prior can help or hurt
  row 2  over the whole record   -- where the same difference is diluted away
A figure that showed only row 1 would let a reader carry a dropout-window
separation into a claim about the tracker. Row 2 is what stops that.

⚠ `gate` IS BYTE-IDENTICAL TO `baseline` ON EVERY STATISTIC, and that is an
identity by construction rather than a result: the gate arm discards every
packet after the test (arm_design.outside_the_grid), so the filter it leaves
behind is the baseline. MP-R18 item 7 confirms it. Both rows are drawn, because
both are in the roster, and the identity is STATED on the figure with a bracket
-- two identical bars with no explanation would invite the reader to read a
measured agreement where there is a definition. The script ASSERTS the identity
rather than trusting this comment.

NO CROSS-CORPUS AXIS. The two columns are different recordings, different gap
lengths (60 s pedestrian, 10 s car), different truth grades and different error
scales. They get independent x limits and are never bridged.

LAYOUT PLAN (elements / z-order / label anchors):
  2 columns (corpus) x 2 rows (dropout, whole record). Arms run down the y axis
  in roster order, drawn from the bottom so the roster reads top-to-bottom.
  Direct row labels on column 0 only; the y ticks of column 1 are blank because
  the rows are the same categories in the same order.
  log x on every panel: each corpus spans more than a decade of position error.
  Every P50 dot has a labelled 1-2-5 tick at or below it (the axis extends down
  one ladder step only when a panel's smallest median would otherwise sit left
  of its first tick).
  (No metre range is written here: the car range moved under the RW2-R7 re-emit
  and a hard-coded span in the plan went stale with it.)
  z-order: the baseline's P50 is carried across each panel as a thin scaffold
  rule so every other arm is read against it; bars and dots sit above it.

Run:  python3 book/figures/09p_case_study.py              (FULL arm -> out/)
      FIG_ARM=fast python3 book/figures/09p_case_study.py  (FAST cache -> scratch dir)
"""
import hashlib
import os
import tempfile
from pathlib import Path

import numpy as np
from matplotlib.ticker import FixedFormatter, NullFormatter, NullLocator

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       scaffold)
from provenance import write_prov
import plotstyle

NAME = "09p_case_study"
ARM = os.environ.get("FIG_ARM", "full")
assert ARM in ("full", "fast"), ARM
if ARM == "fast":        # smoke render: never overwrite the book PDF or its sidecar
    plotstyle.OUT = Path(os.environ.get("FIG_FAST_OUT", tempfile.mkdtemp()))
CACHE = DATA / ("09p_case_study" + ("_fast" if ARM == "fast" else "") + ".npz")
c = np.load(CACHE, allow_pickle=True)

SLATE, CORAL, TEAL, AMBER, SAGE = (WARM_PALETTE[0], WARM_PALETTE[1],
                                   WARM_PALETTE[2], WARM_PALETTE[3],
                                   WARM_PALETTE[4])

# roster order is the protocol's; colour is by ROLE, not by rank
# The gate arm's IDENTITY with baseline is carried in its own row label, which
# is where the reader meets the two equal bars. A bracket and a floating note
# were tried first and both landed on the bars they were explaining.
ARMS = [
    ("baseline",  NEUTRAL_GRAY, 1.0, "baseline, no prior"),
    ("gate",      NEUTRAL_GRAY, 1.0, "gate $=$ baseline"),
    ("cv",        SLATE,        1.0, "CV, raw $R$"),
    ("classical", SLATE,        1.0, "classical, raw $R$"),
    ("selfcond",  SAGE,         1.0, "self, inflated $R$"),
    ("naive",     AMBER,        1.0, "head, raw $R$"),
    ("pseudo",    CORAL,        1.6, "head, inflated $R$"),
]
COLUMNS = [("ped", "pedestrian", 24), ("car", "car", 18)]
ROWS = [("dropout_pos_err", "during the dropout"),
        ("record_pos_err", "over the whole record")]


# a 1-2-5 decade ladder: log panels here span anything from half a metre
# to nine hundred, and matplotlib's own locator drops to a single tick on
# the narrow whole-record ranges
_LADDER = [0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]


def sc(key):
    return float(c[key])


# ---------------------------------------------------------------- assertions
for corpus, _, _ in COLUMNS:
    for stat in ("dropout_pos_err__p50_m", "dropout_pos_err__p90_m",
                 "dropout_pos_err__max_m", "record_pos_err__p50_m",
                 "reported_sigma__p50_m"):
        assert sc(f"{corpus}_gate__{stat}") == sc(f"{corpus}_baseline__{stat}"), (
            f"{corpus}: gate is no longer the by-construction identity with "
            "baseline that this figure states on the page (MP-R18 item 7)")

# the caption's two claims about which way the end-to-end result went. They bind
# on the FULL arm; the FAST smoke cache (2 pedestrian dropouts) has never carried
# them (checked 2026-09-22, identical before and after the RW2-R7 re-emit), so the
# fast arm renders with a warning. The gate identity above binds on BOTH arms.
for _ok, _msg in [
        (sc("ped_cv__dropout_pos_err__p50_m") < sc("ped_baseline__dropout_pos_err__p50_m"),
         "ped: CV beats the baseline in the dropout"),
        (sc("ped_naive__dropout_pos_err__p50_m") > sc("ped_baseline__dropout_pos_err__p50_m"),
         "ped: the raw-R head is worse than the baseline in the dropout"),
        (sc("car_pseudo__dropout_pos_err__p50_m") < sc("car_baseline__dropout_pos_err__p50_m"),
         "car: the inflated-R head beats the baseline in the dropout"),
        (sc("car_classical__dropout_pos_err__p50_m") > sc("car_baseline__dropout_pos_err__p50_m"),
         "car: classical is worse than the baseline in the dropout")]:
    if ARM == "full":
        assert _ok, _msg
    elif not _ok:
        print(f"WARNING ({ARM} arm, smoke only): caption claim not carried: {_msg}")

N_DROP = {k: int(c[f"{k}_n_dropouts"]) for k in ("ped", "car")}
GAP_S = {k: sc(f"{k}_gap_s") for k in ("ped", "car")}

# ------------------------------------------------------------------- drawing
f, AX = fig(2, 2, figsize=(6.25, 4.6),
            gridspec_kw=dict(hspace=0.46, wspace=0.10))

Y = np.arange(len(ARMS))[::-1]          # roster reads top to bottom

for col, (corpus, corpus_name, _) in enumerate(COLUMNS):
    for row, (stat, row_title) in enumerate(ROWS):
        ax = AX[row][col]
        base = sc(f"{corpus}_baseline__{stat}__p50_m")
        ax.axvline(base, **scaffold(lw=0.8, ls=":", alpha=0.9))
        for y, (arm, colr, lw_mul, _lab) in zip(Y, ARMS):
            p50 = sc(f"{corpus}_{arm}__{stat}__p50_m")
            p90 = sc(f"{corpus}_{arm}__{stat}__p90_m")
            # the house ladder, whole (03_benchmark.py:64-70): P50-to-P90 body,
            # DOTTED P90-to-max whisker, median dot, worst-case tick. The whisker
            # was missing from the first draft while the docstring claimed this
            # encoding -- Vista's gate caught the mismatch between the two.
            ax.plot([p50, p90], [y, y], "-", color=colr, lw=2.6 * lw_mul,
                    solid_capstyle="round", alpha=0.9, zorder=3)
            if stat == "dropout_pos_err":          # the tail, row 1 only
                mx = sc(f"{corpus}_{arm}__{stat}__max_m")
                ax.plot([p90, mx], [y, y], ":", color=colr, lw=1.0, alpha=0.8,
                        zorder=2)
                ax.plot([mx], [y], "|", color=colr, ms=7.0, mew=1.4, zorder=4)
            ax.plot([p50], [y], "o", color=colr, ms=4.2 * lw_mul, zorder=5)
        ax.set_xscale("log")
        ax.set_ylim(-0.7, len(ARMS) - 0.3)
        ax.set_yticks(Y)
        ax.yaxis.set_minor_locator(NullLocator())   # rows are categories (Vista3)
        ax.grid(False)
        ax.grid(axis="x", alpha=0.16, lw=0.35)
        # plain numbers on every log x axis: the narrow whole-record range
        # otherwise prints "6 x 10^-1", which no reader wants to decode
        ax.xaxis.set_major_formatter(FixedFormatter([]))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.xaxis.set_minor_locator(NullLocator())
        lo, hi = ax.get_xlim()
        # every P50 dot must have a labelled ladder tick at or below it: after the
        # RW2-R7 re-emit the car whole-record medians (~0.26 m) sat left of the
        # first tick (0.5). Extend down to the next ladder value ONLY in that case,
        # so panels whose medians are already bracketed keep their limits.
        pmin = min(sc(f"{corpus}_{a[0]}__{stat}__p50_m") for a in ARMS)
        if not any(lo <= v <= pmin for v in _LADDER):
            lo = max(v for v in _LADDER if v <= pmin) * 0.92
            ax.set_xlim(lo, hi)
        ticks = [v for v in _LADDER if lo <= v <= hi]
        ax.set_xticks(ticks)
        ax.xaxis.set_major_formatter(
            FixedFormatter([("%g" % t) for t in ticks]))
        ax.tick_params(labelsize=6.6)
        if col == 0:
            ax.set_yticklabels([a[3] for a in ARMS], fontsize=6.3)
        else:
            ax.set_yticklabels([])
        ax.set_xlabel("position error (m)", fontsize=7.2)
        if col == 0:
            ax.text(0.0, 1.06, row_title, transform=ax.transAxes, fontsize=7.4,
                    color=INK, ha="left", va="bottom", fontweight="bold")

    AX[0][col].text(0.5, 1.30,
                    f"{corpus_name}\\quad{{\\footnotesize {N_DROP[corpus]} dropouts "
                    f"of {GAP_S[corpus]:.0f}\\,s}}",
                    transform=AX[0][col].transAxes, fontsize=8.2, color=INK,
                    ha="center", va="bottom")

f.text(0.5, 0.020,
       "dot P50, bar to P90, tick at the worst dropout;\n"
       "dotted rule is the baseline's P50. The columns do not compare.",
       linespacing=1.35,
       fontsize=6.2, color=NEUTRAL_GRAY, ha="center", va="bottom")
f.subplots_adjust(top=0.865, bottom=0.145, left=0.255, right=0.99)

save(f, NAME)

if ARM == "full":
  write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "note": "REAL. Reads book/figures/data/09p_case_study.npz. Two "
                "recordings at equal weight: pedestrian ULISS (subject-held-out, "
                "2-D foot-mounted reference, no NEES claimed) and car comma2k19 "
                "(drive-held-out; the reference is PSEUDO-TRUTH from the "
                "vision-aided INS/GNSS pose, which used the very satellite stream "
                "a dropout masks, so no independence claim is available). The "
                "carshift corpus is in the cache and is NOT plotted. Each arm is "
                "a FILTER RUN scored by position error over a gap, which is a "
                "different quantity from the forecaster errors in fig:mp-horizon "
                "under the same arm tokens; no number or axis is shared between "
                "the two figures. gate is byte-identical to baseline by "
                "construction (it discards every packet after the gate test) and "
                "the script asserts that identity, which is stated on the figure "
                "rather than left to look like a measured agreement.",
        "cache": "book/figures/data/09p_case_study.npz",
        "cache_sha256": hashlib.sha256(Path(CACHE).read_bytes()).hexdigest(),
        "head_checkpoint_ped": str(c["ped_head_checkpoint"]) if "ped_head_checkpoint" in c.files else "n/a",
        "head_checkpoint_car": str(c["car_head_checkpoint"]) if "car_head_checkpoint" in c.files else "n/a",
        "truth_grade_ped": str(c["ped_truth_grade"]),
        "truth_grade_car": str(c["car_truth_grade"]),
    },
    seed=None,
    params={
        "arms": [a[0] for a in ARMS],
        "rows": [r[1] for r in ROWS],
        "encoding": "benchmark ladder reused from 03_benchmark in full: P50 "
                    "dot, P50-to-P90 bar, dotted P90-to-max whisker, tick at the "
                    "worst dropout; the baseline's P50 is a dotted scaffold rule "
                    "in every panel",
        "n_dropouts": N_DROP,
        "gap_s": GAP_S,
        "holdout": {"ped": str(c["ped_holdout_level"]),
                    "car": str(c["car_holdout_level"])},
        "not_drawn": ["carshift corpus (in the cache, disclosed in caption only)"],
        "no_cross_corpus_axis": True,
    },
)
