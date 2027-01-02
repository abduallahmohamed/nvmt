"""fig:mp-outage -- pedestrian total error at gap end against outage length.

READS ONLY the promoted cache book/figures/data/09p_system_outage.npz (emitter
book/code/09p_system_outage.py). Nothing is computed here beyond reading
scalars and rounding them half-up for labels.

REDRAWN 2027-01 (errata 10). The first edition drew three log-log panels of
cross-track error, coast against system and system plus forecast. Every arm in
it beats the coast, so it could not show that simple rules do too. This one
draws the missing arms.

One message: what keeps the error small is turning with the gyro, and the
simplest rule that does so is the lowest line. One panel, linear axes, total
error (the statistic in which the simple rules were verified), the takeaway as
the title, every line named at its own right end, no legend. The two lines that
use the gyro's course are drawn heavy; the four that do not are thin and gray.

The coast leaves the panel between 60 and 120 s. Its line is cut at the top
edge and the label says where it ends; nothing else is clipped.
"""
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
from matplotlib.ticker import FixedLocator, NullLocator

from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, tint
from provenance import write_prov

NAME = "09p_system_outage"
CACHE = DATA / f"{NAME}.npz"
SIDECAR = DATA / f"{NAME}.prov.json"
c = np.load(CACHE, allow_pickle=True)
side = json.loads(Path(SIDECAR).read_text())

GAPS = ["g10p0s", "g30p0s", "g60p0s", "g120p0s"]
G_S = np.array([10.0, 30.0, 60.0, 120.0])
YTOP = 175.0
CORAL, SLATE = WARM_PALETTE[1], WARM_PALETTE[0]
GRAY = tint(NEUTRAL_GRAY, 0.35)


def p50(arm):
    return np.array([float(c[f"ped_{arm}__{g}__err_end__p50_m"]) for g in GAPS])


def n_placements(arm):
    return [int(c[f"ped_{arm}__{g}__n_placements"]) for g in GAPS]


def m(v):
    return f"{Decimal(repr(float(v))).quantize(Decimal('1'), rounding=ROUND_HALF_UP)} m"


# arm, label, colour, weight
ARMS = [
    ("hold_velocity", "hold the last velocity", GRAY, 1.1),
    ("system", "learned, tracker's course", GRAY, 1.1),
    ("system_cvinc", "constant speed, tracker's course", GRAY, 1.1),
    ("system_gyroframe", "learned, gyro's course", SLATE, 2.0),
    ("hold_speed_gyro", "hold the last speed,\nturn with the gyro", CORAL, 2.4),
]
Y = {a: p50(a) for a, *_ in ARMS}
coast = p50("coast")

# --- what the title and caption assert ---------------------------------------
n_rec = {side["populations"]["ped"][g]["n_records"] for g in GAPS}
assert n_rec == {3}, n_rec
assert all(n_placements(a) == n_placements("coast") for a in Y)
for a in Y:
    if a != "hold_speed_gyro":
        assert np.all(Y["hold_speed_gyro"] < Y[a]), a
for a in ("hold_velocity", "system", "system_cvinc"):
    assert np.all(Y["system_gyroframe"][1:] < Y[a][1:]), a      # from 30 s on
assert max(v.max() for v in Y.values()) < YTOP < coast[-1]

f, ax = fig(figsize=(5.0, 3.05))
# the coast, cut where it crosses the top edge
xc = G_S[2] + (YTOP - coast[2]) / (coast[3] - coast[2]) * (G_S[3] - G_S[2])
ax.plot(np.r_[G_S[:3], xc], np.r_[coast[:3], YTOP], color=GRAY, lw=1.1, zorder=3)
ax.plot(G_S[:3], coast[:3], "o", color=GRAY, ms=2.8, zorder=3)
ax.text(xc + 2.5, YTOP - 2, f"coast, {m(coast[-1])} at 120 s", fontsize=6.9,
        color=NEUTRAL_GRAY, ha="left", va="top")
for a, label, col, lw in ARMS:
    heavy = lw > 1.5
    ax.plot(G_S, Y[a], color=col, lw=lw, marker="o", ms=3.6 if heavy else 2.8,
            zorder=5 if heavy else 3, solid_capstyle="round", clip_on=False)
    ax.text(123.5, Y[a][-1], label, fontsize=6.9,
            color=col if heavy else NEUTRAL_GRAY, ha="left", va="center",
            linespacing=1.15, fontweight="bold" if heavy else "normal")

# the 60 s values, where the chapter's table reads
ax.text(60, Y["hold_speed_gyro"][2] - 5, m(Y["hold_speed_gyro"][2]), fontsize=6.9,
        color=CORAL, ha="center", va="top")
ax.text(60, Y["system_gyroframe"][2] + 4, m(Y["system_gyroframe"][2]), fontsize=6.9,
        color=SLATE, ha="center", va="bottom")

ax.set_xlim(0, 120)
ax.set_ylim(0, YTOP)
ax.xaxis.set_major_locator(FixedLocator(G_S))
ax.xaxis.set_minor_locator(NullLocator())
ax.yaxis.set_major_locator(FixedLocator([0, 50, 100, 150]))
ax.yaxis.set_minor_locator(NullLocator())
ax.tick_params(labelsize=7.0, length=2.2, pad=2)
ax.grid(False)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.tick_params(top=False, right=False)
ax.set_xlabel("outage length (s)", fontsize=7.4, labelpad=2)
ax.set_ylabel("median error at the end (m)", fontsize=7.4, labelpad=3)
f.text(0.02, 0.975, "Turning with the gyro keeps the error small, and the simple rule is lowest",
       fontsize=8.4, color=INK, ha="left", va="top")
f.subplots_adjust(left=0.095, right=0.60, top=0.88, bottom=0.135)
save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "note": "REAL. Reads book/figures/data/09p_system_outage.npz (emitter "
                "book/code/09p_system_outage.py). Pedestrian only: masked GNSS "
                "gaps on held-out records S2_TEST_04/05/06, ONE subject (S2), "
                "G in {10,30,60,120} s, TOTAL horizontal error at gap end, P50 "
                "over pooled placements. Redrawn 2027-01 (errata 10) with the "
                "arms the first edition left out: hold_velocity, system_cvinc, "
                "hold_speed_gyro. The forecast, the reference course, the route, "
                "the P90 and the car arms are in the cache and NOT drawn.",
        "cache": "book/figures/data/09p_system_outage.npz",
        "cache_sha256": hashlib.sha256(Path(CACHE).read_bytes()).hexdigest(),
        "cache_sidecar": "book/figures/data/09p_system_outage.prov.json",
        "cache_emission_id": side["emission"]["emission_id"],
        "cache_git_tree_dirty": side["emission"]["git_tree_dirty"],
        "preregistration": side["preregistration"],
    },
    seed=None,
    params={
        "keys": "ped_{coast,hold_velocity,system,system_cvinc,system_gyroframe,"
                "hold_speed_gyro}__g{10,30,60,120}p0s__err_end__p50_m",
        "n_placements": dict(zip(GAPS, n_placements("coast"))),
        "seed_note": "no RNG in this figure; upstream seeds live in the cache sidecar",
    },
)
