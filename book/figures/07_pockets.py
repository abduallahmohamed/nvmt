"""Figure: per-speed-pocket error, learned model vs the constant-velocity
baseline, on BOTH folds (fig:mm-pockets), sec:mm-assessment.

VISUALIZE-ONLY. Every number is read from the committed cache
`book/figures/data/07_window_autocorr.npz`.

THE IN-FILE FIGREQ AT ~07:3392 IS SUPERSEDED (Maestro intercept, 2026-07-28;
the rulings tail R4.15-R4.31 is the authority and the in-file spec predates it):
 1. SOURCE. `pockets_shared_json` for the forward fold and
    `reverse_fold_json["pockets_shared"]` for the reverse one -- and nothing
    else. The `pockets_json` + `cv_baseline_pockets_json` pairing the old spec
    named is FORBIDDEN: different windowings (1015 vs 1011) AND different
    information diets, and a live test now fails any figure whose two arms ate
    different diets.
 2. TAKEAWAY. The "the two orderings cross" story is a RETRACTED truth-fed
    artifact and is not drawn. What the fair data shows, and what this panel
    shows, is that the classical arm leads in every adequately populated bucket
    ON BOTH FOLDS, with `pockets_shared_learned_wins` EMPTY in both.
 3. BOTH FOLDS PRINT (R4.30/R4.31): a single-fold pocket panel is banned, so
    the two folds sit side by side on shared axes.

The one bucket the learned arm leads is the forward fold's 0.2-0.8 m/s row, and
it holds 15 windows -- below the chapter's own 30-window floor. In the reverse
fold that same bucket is well populated (117 windows) and the classical arm
wins it, which is the cleanest possible answer to the question the thin row
raises. Below-floor rows are drawn thin and marked; a bucket with no windows in
a fold is stated rather than left blank.

Run:  python3 book/figures/07_pockets.py
"""
import json

import numpy as np
import matplotlib.pyplot as plt

from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, tint
from provenance import write_prov

NPZ = DATA / "07_window_autocorr.npz"
z = np.load(NPZ, allow_pickle=True)

FWD = json.loads(str(z["pockets_shared_json"]))
_REVERSE = json.loads(str(z["reverse_fold_json"]))
REV = _REVERSE["pockets_shared"]
REV_WINS = _REVERSE["pockets_shared_learned_wins"]
EDGES = {r["label"]: (r["lo_ms"], r["hi_ms"]) for r in json.loads(str(z["pockets_json"]))}
WINDOW_S = float(z["window_s"])
FLOOR_N = 30            # the chapter's own population floor

# both folds must be clean before the panel is allowed to assert it
assert len(z["pockets_shared_learned_wins"]) == 0, "the forward fold now has a win"
assert len(REV_WINS) == 0, "the reverse fold now has a win"

CV, LEARNED = WARM_PALETTE[0], WARM_PALETTE[1]      # slate, coral
ORDER = ["stationary", "slow walk", "walk", "brisk walk", "running"]
FOLDS = [
    ("(a)  train on S1, test on S2", FWD),
    ("(b)  train on S2, test on S1", REV),
]


def edge_label(name):
    lo, hi = EDGES[name]
    return rf"$\geq {lo:.1f}$" if np.isinf(hi) else rf"{lo:.1f}--{hi:.1f}"


f, axes = fig(1, 2, figsize=(5.55, 3.15), sharex=True, sharey=True,
              gridspec_kw={"wspace": 0.075, "left": 0.185, "right": 0.985,
                           "top": 0.885, "bottom": 0.165})

DY = 0.20                                  # arm offset inside a bucket row
for ax, (title, pockets) in zip(axes, FOLDS):
    for i, name in enumerate(ORDER):
        y = len(ORDER) - 1 - i             # slowest bucket at the top
        row = pockets.get(name)

        if name == "stationary":           # the called-out bucket, in both folds
            ax.axhspan(y - 0.44, y + 0.44, color=tint(WARM_PALETTE[3], 0.90),
                       zorder=0)
        if i < len(ORDER) - 1:
            ax.axhline(y - 0.5, color=NEUTRAL_GRAY, lw=0.35, alpha=0.28, zorder=0)

        if row is None:                    # stated, never left blank
            ax.text(0.5, y, "no windows in this fold",
                    transform=ax.get_yaxis_transform(), ha="center", va="center",
                    fontsize=6.2, style="italic", color=NEUTRAL_GRAY)
            continue

        n = int(row["n"])
        thin = not bool(row["adequately_populated"])
        for (p50, p90), col, hero in (
                ((row["learned_p50_m"], row["learned_p90_m"]), LEARNED, True),
                ((row["cv_fair_p50_m"], row["cv_fair_p90_m"]), CV, False)):
            yy = y + (DY if hero else -DY)
            lw = (3.2 if hero else 2.2) if not thin else (1.3 if hero else 1.0)
            c = col if not thin else tint(col, 0.42)
            if p90 > p50:
                ax.plot([p50, p90], [yy, yy], "-", color=c, lw=lw,
                        zorder=3 if hero else 2, solid_capstyle="round",
                        alpha=1.0 if hero else 0.9)
            ax.plot(p50, yy, "o", color=c, ms=6.0 if hero else 5.0,
                    zorder=5 if hero else 4)

        ax.text(0.993, y, str(n), transform=ax.get_yaxis_transform(), ha="right",
                va="center", fontsize=6.5,
                color=WARM_PALETTE[3] if thin else NEUTRAL_GRAY)

    ax.set_xscale("log")
    ax.set_xlim(0.017, 5.4)
    ax.set_ylim(-0.62, len(ORDER) - 0.30)
    ax.set_yticks([])
    ax.tick_params(axis="x", labelsize=7.4)
    ax.grid(False)
    ax.grid(axis="x", alpha=0.22, lw=0.35)
    ax.text(0.0, 1.015, title, transform=ax.transAxes, fontsize=7.4,
            color=NEUTRAL_GRAY, ha="left", va="bottom")

_TICKS = {0.02: "0.02", 0.1: "0.1", 0.5: "0.5", 1.0: "1", 5.0: "5"}
_fmt = plt.FuncFormatter(lambda v, _: _TICKS.get(round(v, 3), ""))
for ax in axes:
    ax.xaxis.set_major_formatter(_fmt)
    ax.xaxis.set_minor_formatter(_fmt)
    ax.tick_params(axis="x", which="minor", labelsize=7.4)

# bucket names, by EDGES (R4.12), once in the shared left margin
for i, name in enumerate(ORDER):
    y = len(ORDER) - 1 - i
    axes[0].text(-0.035, y, edge_label(name) + r"\,m/s",
                 transform=axes[0].get_yaxis_transform(), ha="right", va="center",
                 fontsize=7.5, color=INK)

f.text(0.585, 0.035, "window displacement error (m, log scale)", fontsize=8.5,
       ha="center", va="bottom", color=INK)
f.text(0.985, 0.995, "the count at the right of each row is that bucket's windows;\n"
       "amber marks a row below the 30-window floor", fontsize=6.1,
       color=NEUTRAL_GRAY, ha="right", va="top", linespacing=1.35)

# direct labels on the two arms, on the stationary row: both bars are short
# there, so the whole right of that row is clear air
ist = ORDER.index("stationary")
yst = len(ORDER) - 1 - ist
axes[0].text(FWD["stationary"]["learned_p90_m"] * 1.30, yst + DY, "learned model",
             color=LEARNED, fontsize=7.2, va="center", ha="left")
axes[0].text(FWD["stationary"]["cv_fair_p90_m"] * 1.22, yst - DY, "constant velocity",
             color=CV, fontsize=7.2, va="center", ha="left")

# THE one takeaway: the thin row's lead does not survive the other fold
isw = ORDER.index("slow walk")
ysw = len(ORDER) - 1 - isw
axes[0].text(FWD["slow walk"]["learned_p50_m"] * 0.82, ysw + DY,
             "the learned arm\nleads here",
             fontsize=6.4, color=NEUTRAL_GRAY, ha="right", va="center",
             linespacing=1.35)
axes[1].text(REV["slow walk"]["cv_fair_p50_m"] * 0.82, ysw - DY,
             "and loses here, with\n117 windows behind it",
             fontsize=6.4, color=NEUTRAL_GRAY, ha="right", va="center",
             linespacing=1.35)

save(f, "07_pockets")

write_prov(
    "07_pockets",
    script="book/figures/07_pockets.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS (Fu 2023), both subject-disjoint folds (S1-train/S2-test "
                   "and S2-train/S1-test), truth clipped to the inertial record "
                   "(R4.16(i))",
        "version": "book/code/07_learned_model.py -> 07_window_autocorr.npz",
        "license": "Etalab Open License 2.0 (doi 10.57745/ZCBIIB)",
        "cached_array": "book/figures/data/07_window_autocorr.npz",
        "cache_key": "pockets_shared_json (forward) + "
                     "reverse_fold_json['pockets_shared'] (reverse) and NOTHING "
                     "else; bucket edges from pockets_json rows; window_s scalar",
        "note": "The in-file FIGREQ is superseded by the Maestro intercept of "
                "2026-07-28: the pockets_json + cv_baseline_pockets_json pairing "
                "it named is forbidden (different windowings AND different "
                "diets), and its 'the two orderings cross' takeaway is a "
                "RETRACTED truth-fed artifact that is not drawn. Both folds "
                "print (R4.30/R4.31); pockets_shared_learned_wins is EMPTY in "
                "both and the script asserts it before drawing. Within each fold "
                "both arms are scored in ONE pass over ONE window set on ONE "
                "diet. Buckets named by edges (R4.12); speed = net displacement "
                "over the window (R4.15). " + str(z["span"]),
    },
    seed=int(z["seeds"][int(z["median_seed_by_test_p50"])]) if "seeds" in z.files else None,
    params={
        "model_seed_forward": int(z["median_seed_by_test_p50"]),
        "reverse_fold_seed": int(_REVERSE["seed"]),
        "window_s": WINDOW_S,
        "population_floor_windows": FLOOR_N,
        "buckets_by_edges_ms": {n: list(EDGES[n]) for n in ORDER},
        "forward_fold": {k: {"n": v["n"], "cv_fair_p50_m": v["cv_fair_p50_m"],
                             "learned_p50_m": v["learned_p50_m"],
                             "adequately_populated": v["adequately_populated"],
                             "learned_wins": v["learned_wins"]}
                         for k, v in FWD.items()},
        "reverse_fold": {k: {"n": v["n"], "cv_fair_p50_m": v["cv_fair_p50_m"],
                             "learned_p50_m": v["learned_p50_m"],
                             "adequately_populated": v["adequately_populated"],
                             "learned_wins": v["learned_wins"]}
                         for k, v in REV.items()},
        "learned_wins_above_floor_either_fold": 0,
        "folds_agree_pockets_shared_diet": [str(s) for s in
                                            z["folds_agree_pockets_shared_diet"]],
    },
)
