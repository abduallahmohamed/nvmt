"""Figure: six-position (+ tilted) accelerometer calibration (fig:accel-sixpos).

Data: SYNTHETIC, already generated + fit by coder-expert
(`book/code/01_accel_calibration.py`, `sim.scenarios.six_position`,
config `book/code/sim/configs/accel_calibration.yaml`, seed 20260705) --
this script only REPLOTS the committed cached arrays, no recompute.

Left: the raw accelerometer signature across the 12 static poses (6
axis-aligned + 6 tilted) -- each axis-aligned pose puts one axis at +/-g and
the other two at ~0, per eq:sixpos. Right: recovered-vs-injected bias
(parity) from the closed-form six-position fit + full nonlinear least
squares, per axis.

Run:  python3 figures/01_accel_sixpos.py
"""
import numpy as np
from plotstyle import (fig, save, cache, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       context)
from provenance import write_prov

RAW_NPZ = DATA / "01_accel_sixpos.npz"
FIT_NPZ = DATA / "01_accel_sixpos_fit.npz"


def compute():
    zr = np.load(RAW_NPZ, allow_pickle=True)
    zf = np.load(FIT_NPZ, allow_pickle=True)
    pose_id = zr["pose_id"]
    change = np.where(np.diff(pose_id) != 0)[0]
    bounds = np.concatenate([[0], change + 1, [len(pose_id)]])
    err_pct = 100.0 * np.abs(zf["bias_hat"] - zf["bias_true"]) / (np.abs(zf["bias_true"]) + 1e-12)
    gram_err = np.linalg.norm(zf["C_hat"].T @ zf["C_hat"]
                                - np.linalg.inv(zf["SM_true"].T @ zf["SM_true"]))
    return {
        "t": zr["t"], "accel": zr["accel"], "pose_id": pose_id, "bounds": bounds,
        "bias_true_mg": zf["bias_true"] / zf["g"] * 1000.0,
        "bias_hat_mg": zf["bias_hat"] / zf["g"] * 1000.0,
        "bias_err_pct": err_pct, "gram_err": float(gram_err), "g": float(zf["g"]),
        # R4.18 span. Bare `str`: a 0-d ndarray passes the npz test but fails
        # `sim.cache.require_span`'s isinstance check (sim/cache.py:46-48).
        "span": (
            "DERIVED from TWO parents that must both be named because the "
            "figure puts them in one frame: the RAW six-position record "
            "`01_accel_sixpos.npz` (%d samples over %d poses, plotted whole -- "
            "no clip, no decimation, and the pose boundaries are recomputed "
            "here from its own `pose_id` rather than assumed) and the FIT "
            "`01_accel_sixpos_fit.npz`, from which only the per-axis true and "
            "estimated biases are taken, converted to mg. The Gram residual is "
            "computed here from the fit's own matrices. RAW parent span: %s "
            "FIT parent span: %s"
            % (len(pose_id), int(np.unique(pose_id).size),
               (str(zr["span"]) if "span" in zr.files else "parent records no span"), (str(zf["span"]) if "span" in zf.files else "parent records no span"))),
    }


d = cache("01_accel_sixpos_fig", compute)

f, (axL, axR) = fig(1, 2, figsize=(5.882, 2.900), gridspec_kw={"width_ratios": [1.8, 1]})

# ---- (a) raw signature across the 12 poses ----
# x/y/z axis triad -> slate-blue/teal/amber (same convention as fig:bias-vs-temp)
colors = [WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]]
t, accel, bounds = d["t"], d["accel"], d["bounds"]
# DERIVE the pose ribbon labels FROM the cache (which axis is at +/-g per pose),
# so the label always matches the plotted trace. NOTE: the six axis-aligned poses
# run in the order +Z,-Z,+Y,-Y,+X,-X here -- the old hardcoded ["+X","-X",...]
# list was mislabeled (X/Z swapped); flagged to Ivy. Tilts stay t1..t6 (index).
seg = np.array([accel[bounds[i]:bounds[i + 1]].mean(axis=0) / d["g"]
                for i in range(len(bounds) - 1)])
RIBBON = []
for i in range(len(bounds) - 1):
    if i < 6:
        dom = int(np.argmax(np.abs(seg[i])))
        RIBBON.append(("+" if seg[i][dom] > 0 else "-") + "XYZ"[dom])
    else:
        RIBBON.append("t%d" % (i - 5))
plus_pose = {k: int(np.argmax(seg[:6, k])) for k in range(3)}   # +g pose per axis

# faint alternating pose BANDS delineate the poses (a lightweight ribbon), no
# hard separator lines
for i in range(len(bounds) - 1):
    if i % 2 == 1:
        axL.axvspan(t[bounds[i]], t[min(bounds[i + 1], len(t) - 1)],
                    color=NEUTRAL_GRAY, alpha=0.05, lw=0, zorder=0)
for k in range(3):
    axL.plot(t, accel[:, k] / d["g"], **context(colors[k], lw=1.0))
axL.set_ylim(-1.5, 1.82)
axL.set_xlim(t[0], t[-1])
# horizontal pose labels in a top ribbon (no rotation, no crowding)
for i in range(len(bounds) - 1):
    ctr = 0.5 * (t[bounds[i]] + t[min(bounds[i + 1], len(t) - 1)])
    axL.text(ctr, 1.52, RIBBON[i], fontsize=6.2, ha="center", va="bottom",
             color=NEUTRAL_GRAY)
# direct axis labels sitting ON each axis's +g plateau (color-keyed, no legend)
for k, name in enumerate(["x", "y", "z"]):
    pose = plus_pose[k]
    ctr = 0.5 * (t[bounds[pose]] + t[bounds[pose + 1]])
    axL.text(ctr, 1.04, name, fontsize=8.5, color=colors[k], ha="center",
             va="bottom", fontweight="bold")
axL.set_xlabel("time (s)"); axL.set_ylabel(r"specific force $f/g$")
axL.text(0.02, 0.05, "(a)", transform=axL.transAxes, fontsize=9,
         fontweight="bold", va="bottom")

# ---- (b) recovered-vs-injected bias, direct-labeled (no legend) ----
x = np.arange(3); w = 0.36
axR.bar(x - w / 2, d["bias_true_mg"], width=w, color=NEUTRAL_GRAY, alpha=0.45, zorder=2)
axR.bar(x + w / 2, d["bias_hat_mg"], width=w, color=WARM_PALETTE[0], zorder=3)
axR.set_xticks(x); axR.set_xticklabels(["$x$", "$y$", "$z$"])
axR.set_ylabel("bias (mg)")
ymax = max(np.max(d["bias_true_mg"]), np.max(d["bias_hat_mg"]))
axR.set_ylim(top=ymax * 1.75)
axR.text(0.04, 0.96, "(b)", transform=axR.transAxes, fontsize=9,
         fontweight="bold", va="top")
# direct labels over the first group's two bars (color-keyed, no legend box)
axR.text(0 - w / 2, d["bias_true_mg"][0] + ymax * 0.10, "injected", fontsize=6.6,
         color=NEUTRAL_GRAY, ha="center", va="bottom", rotation=90)
axR.text(0 + w / 2, d["bias_hat_mg"][0] + ymax * 0.10, "recovered", fontsize=6.6,
         color=WARM_PALETTE[0], ha="center", va="bottom", rotation=90)
# the ONE takeaway: recovery is tight (Gram/misalignment err demoted to
# caption). TWO LINES, right-aligned: as one line it spanned 97 % of the
# panel width and printed straight through the "(b)" tag ("rec(b)ered" --
# Vista 2026-08-26 blocker).
axR.text(0.96, 0.96, "recovered within\n" + r"%.1f\%% of injected" % np.max(d["bias_err_pct"]),
         transform=axR.transAxes, fontsize=6.4, va="top", ha="right", color=INK)

f.tight_layout()
save(f, "01_accel_sixpos")

write_prov(
    "01_accel_sixpos",
    script="book/figures/01_accel_sixpos.py",
    data_source={
        "kind": "synthetic",
        "generator": "sim.scenarios.six_position via book/code/01_accel_calibration.py",
        "config": "book/code/sim/configs/accel_calibration.yaml",
        "cached_arrays": [
            "book/figures/data/01_accel_sixpos.npz",
            "book/figures/data/01_accel_sixpos_fit.npz",
        ],
    },
    seed=20260705,
    params={
        "n_axis_poses": 6, "n_tilted_poses": 6, "dwell_s": 20.0,
        "bias_err_pct_max": float(np.max(d["bias_err_pct"])),
        "gram_err": d["gram_err"],
    },
)
