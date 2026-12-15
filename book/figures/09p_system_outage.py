"""fig:mp-outage -- pedestrian cross-track error at gap end against outage length.

READS ONLY the promoted cache book/figures/data/09p_system_outage.npz (emitter
book/code/09p_system_outage.py). Nothing is computed here beyond reading
scalars and rounding them half-up for labels.

Argument (five seconds): the system closes most of the gap to coast at every
outage length, the re-issued forecast on top barely moves it, and how much the
system buys depends on the heading it is given.

Design (rulings: pedestrian only; three heading framings side by side, RW3-R12,
refcourse never the hero):
  * small multiples, one panel per heading framing, shared LOG y, log x at the
    four outage lengths G in {10, 30, 60, 120} s;
  * panel order = information diet: tracker course, gyro-carried course
    (both deployable, full weight), reference course (uses truth; drawn muted
    and titled "upper bound");
  * per panel: coast (gray context, identical in every panel because the coast
    has no increments to frame), system (hero, terracotta), system + re-issued
    forecast (teal, dashed, drawn ON TOP so its near-coincidence is the
    message); P50 solid/dashed with markers, P90 as a thin dotted companion
    of the same hue (coast and system only: the forecast's P90 sits on the
    system's and would only thicken the line);
  * end-value labels at G = 120 s read from cache scalars;
  * "3 records, one walker" stated in the figure.
Arm tokens: tracker course = ped_system / ped_system_pseudo_rx_ci;
gyro = *_gyroframe; reference = *_refcourse (definitions.increment_frame).
"""
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator

from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, tint
from provenance import write_prov

NAME = "09p_system_outage"
CACHE = DATA / f"{NAME}.npz"
SIDECAR = DATA / f"{NAME}.prov.json"
c = np.load(CACHE, allow_pickle=True)
side = json.loads(Path(SIDECAR).read_text())

GAPS = ["g10p0s", "g30p0s", "g60p0s", "g120p0s"]
G_S = np.array([10.0, 30.0, 60.0, 120.0])

FRAMINGS = [  # (suffix, title, subtitle, muted)
    ("", "tracker course", "deployable", False),
    ("_gyroframe", "gyro-carried course", "deployable", False),
    ("_refcourse", "reference course", "upper bound (truth)", True),
]

COAST_C = NEUTRAL_GRAY
SYS_C = WARM_PALETTE[1]     # terracotta: the hero
FC_C = WARM_PALETTE[2]      # teal: the forecast on top


def series(arm, q):
    return np.array([float(c[f"ped_{arm}__{g}__err_end_cross__{q}_m"]) for g in GAPS])


def n_placements(arm):
    return [int(c[f"ped_{arm}__{g}__n_placements"]) for g in GAPS]


def fmt_m(v):
    d = Decimal(repr(float(v)))
    if v >= 10:
        return f"{d.quantize(Decimal('1'), rounding=ROUND_HALF_UP)} m"
    return f"{d.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)} m"


# --- data + sanity checks on what the drawing asserts ------------------------
n_rec = {side["populations"]["ped"][g]["n_records"] for g in GAPS}
assert n_rec == {3}, n_rec
assert "S2" in side["span"] and "ONE subject" in side["span"]
assert "refcourse = reference-course frame" in str(c["definitions"]) or \
    "refcourse" in side["definitions"]["increment_frame"]

coast50, coast90 = series("coast", "p50"), series("coast", "p90")
DATA_ = {}
for suf, *_ in FRAMINGS:
    s50, s90 = series(f"system{suf}", "p50"), series(f"system{suf}", "p90")
    f50 = series(f"system_pseudo_rx_ci{suf}", "p50")
    assert n_placements(f"system{suf}") == n_placements("coast")
    # caption claims: system below coast at every G; forecast within a
    # factor of the system (barely moves it).
    assert np.all(s50 < coast50), (suf, s50, coast50)
    assert np.all(np.abs(np.log(f50 / s50)) < np.log(1.1)), (suf, f50 / s50)
    DATA_[suf] = (s50, s90, f50)

# --- figure ------------------------------------------------------------------
f, AX = fig(1, 3, figsize=(3.84, 2.55), sharey=True)
YLIM = (0.8, 3000.0)
FS_T, FS_L, FS_K = 7.0, 6.8, 6.5

for ax, (suf, title, sub, muted) in zip(AX, FRAMINGS):
    s50, s90, f50 = DATA_[suf]
    a = 0.5 if muted else 1.0
    sc = tint(SYS_C, 0.45) if muted else SYS_C
    fc = tint(FC_C, 0.45) if muted else FC_C

    cc = tint(COAST_C, 0.45) if muted else COAST_C
    ax.plot(G_S, coast90, color=cc, lw=0.7, ls=(0, (1, 1.6)), alpha=0.75, zorder=2)
    ax.plot(G_S, coast50, color=cc, lw=1.1, marker="o", ms=2.6, zorder=3)
    ax.plot(G_S, s90, color=sc, lw=0.7, ls=(0, (1, 1.6)), alpha=0.9 * a + 0.1, zorder=4)
    ax.plot(G_S, s50, color=sc, lw=1.9 if not muted else 1.3, marker="o",
            ms=3.0, solid_capstyle="round", zorder=5)
    ax.plot(G_S, f50, color=fc, lw=0.9, ls=(0, (3, 1.6)), marker="o", ms=2.6,
            mfc="white", mew=0.7, zorder=6)

    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(7.5, 300)
    ax.set_ylim(*YLIM)
    ax.xaxis.set_major_locator(FixedLocator(G_S))
    ax.xaxis.set_major_formatter(FixedFormatter(["10", "30", "60", "120"]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.tick_params(labelsize=FS_K, length=2.2, pad=1.5)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)

    # end-value labels at G = 120 s, from cache scalars
    ax.text(140, coast50[-1], fmt_m(coast50[-1]), fontsize=FS_K, color=cc,
            va="center", ha="left")
    ax.text(140, s50[-1], fmt_m(s50[-1]), fontsize=FS_K,
            color=SYS_C if not muted else tint(SYS_C, 0.2), va="center", ha="left")

    ax.set_title(title, fontsize=FS_T, color=INK if not muted else NEUTRAL_GRAY,
                 pad=9, loc="left", x=0.0)
    ax.text(0.0, 1.015, sub, transform=ax.transAxes, fontsize=FS_K,
            color=NEUTRAL_GRAY, style="italic" if muted else "normal",
            ha="left", va="bottom")

AX[0].yaxis.set_major_locator(FixedLocator([1, 10, 100, 1000]))
AX[0].yaxis.set_major_formatter(FixedFormatter(["1", "10", "100", "1000"]))
AX[0].yaxis.set_minor_locator(NullLocator())
AX[0].set_ylabel("cross-track error at gap end (m)", fontsize=FS_L, labelpad=2)
AX[1].set_xlabel("outage length (s)", fontsize=FS_L, labelpad=2)

# direct rung labels, first panel only (same encoding in every panel)
a0 = AX[0]
a0.text(17, 60, "coast", fontsize=FS_L, color=COAST_C, ha="center", va="bottom")
a0.text(48, 9.0, "system", fontsize=FS_L, color=SYS_C, ha="center", va="top",
        fontweight="bold")
a0.text(48, 4.6, "+ forecast\n(dashed)", fontsize=FS_K, color=FC_C,
        ha="center", va="top", linespacing=1.05)
a0.text(0.03, 0.97, "3 records,\none walker", transform=a0.transAxes,
        fontsize=FS_K, color=INK, ha="left", va="top", linespacing=1.1)

f.text(0.56, 0.008, "median over placements; dotted line above each is the P90",
       fontsize=FS_K, color=NEUTRAL_GRAY, ha="center", va="bottom")
f.subplots_adjust(left=0.135, right=0.985, top=0.84, bottom=0.175, wspace=0.12)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "note": "REAL. Reads book/figures/data/09p_system_outage.npz (emitter "
                "book/code/09p_system_outage.py). Pedestrian only: masked GNSS "
                "gaps on held-out records S2_TEST_04/05/06, ONE subject (S2), "
                "G in {10,30,60,120} s, cross-track error at gap end in the "
                "2 s-smoothed reference-course frame, P50 and P90 over pooled "
                "placements. Rungs coast / system / system_pseudo_rx_ci under "
                "three increment framings (RW3-R11/R12): tracker course "
                "(bare tokens), gyro-carried course (*_gyroframe) and reference "
                "course (*_refcourse, uses truth, drawn muted as upper bound). "
                "oracle_route, per-record medians, car arms and the tier-hold "
                "curve are in the cache and NOT drawn (ruling amends the "
                "chapter FIGURE-REQUEST).",
        "cache": "book/figures/data/09p_system_outage.npz",
        "cache_sha256": hashlib.sha256(Path(CACHE).read_bytes()).hexdigest(),
        "cache_sidecar": "book/figures/data/09p_system_outage.prov.json",
        "cache_emission_id": side["emission"]["emission_id"],
        "cache_git_tree_dirty": side["emission"]["git_tree_dirty"],
        "preregistration": side["preregistration"],
    },
    seed=None,
    params={
        "keys": "ped_{coast,system{,_gyroframe,_refcourse},"
                "system_pseudo_rx_ci{,_gyroframe,_refcourse}}__g{10,30,60,120}p0s"
                "__err_end_cross__{p50,p90}_m",
        "n_placements": dict(zip(GAPS, n_placements("coast"))),
        "seed_note": "no RNG in this figure; upstream seeds live in the cache "
                     "sidecar (route offsets rng([20261113, crc32(label)]), "
                     "used only by oracle_route which is not drawn)",
    },
)
