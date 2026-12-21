"""A full worked example on a real walk: accuracy, honesty of the stated error, an ablation,
late GPS, and a GPS outage with and without the learned walking model. Writes four charts.

    pip install "nvmt[learned]" matplotlib      # the learned model needs torch
    python examples/walkthrough.py              # charts go to examples/results/

Every number is measured against a foot-mounted reference system that did not use this GPS.
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import nvmt
from common import SETUP, errors, load, route, take

try:
    from sim.tracker import align_trajectory_2d
except ImportError:
    from nvmt._sim.tracker import align_trajectory_2d
try:
    import torch  # noqa: F401
    AIDS = ["none", "hold_speed", "learned"]
except ImportError:
    AIDS = ["none", "hold_speed"]

a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
a.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "results")
OUT = a.parse_args().out
OUT.mkdir(parents=True, exist_ok=True)
INK, TEAL, AMBER, CORAL, SLATE, GRAY = "#2B2B2B", "#2A9D8F", "#E9A23B", "#E76F51", "#4A6FA5", "#9A9A9A"
COL = {"none": CORAL, "hold_speed": AMBER, "learned": TEAL}
NAME = {"none": "IMU alone", "hold_speed": "hold the last speed", "learned": "learned walking model"}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": INK, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "figure.dpi": 150, "savefig.bbox": "tight"})


def p(e):
    return np.percentile(e, 50), np.percentile(e, 90)


imu, gps, ref = load("uliss_walk2")
walking = ref[:, 0] >= 45.0                      # the person stands still before that
full = nvmt.run(SETUP, imu=imu, gps=gps)
e_full = errors(full, ref)

# ---- 1. accuracy, and whether the stated error is honest ----------------------------------
std = np.interp(ref[:, 0], full.time[full.located],
                np.hypot(*full.position_std_m[full.located, :2].T))
inside = np.mean(e_full[walking] <= 2 * std[walking])
print("1. All sensors, the whole walk")
print(f"   horizontal error: P50 {p(e_full[walking])[0]:.2f} m, P90 {p(e_full[walking])[1]:.2f} m")
print(f"   the true error is inside twice the stated error {100 * inside:.0f}% of the time")
fig, ax = plt.subplots(figsize=(7.2, 2.8))
ax.plot(ref[:, 0], 2 * std, color=TEAL, lw=0.6, alpha=0.9, label="twice the error the tracker states")
ax.plot(ref[:, 0], e_full, color=INK, lw=1.0, label="true error, against the reference")
ax.axvspan(0, 45, color=GRAY, alpha=0.12, lw=0)
ax.text(22, ax.get_ylim()[1] * 0.9, "standing", ha="center", va="top", fontsize=8, color=GRAY)
ax.set(xlabel="time (s)", ylabel="horizontal error (m)", xlim=(0, ref[-1, 0]), ylim=(0, None))
ax.legend(frameon=False, loc="upper right", fontsize=8)
fig.savefig(OUT / "walk-error.png"); plt.close(fig)

# ---- 2. ablation: what each stage and each timing choice changes --------------------------
ROWS = [("plain:\nIMU + GPS", dict(setup={**SETUP, "tuning": {"zero_velocity": False}})),
        ("+ zero velocity\n(default)", dict(setup=SETUP)),
        ("+ spike\ncleaning", dict(setup={**SETUP, "stages": {"conditioning": {"spikes": True}}})),
        ("+ 12 Hz\nnotch", dict(setup={**SETUP, "stages": {"conditioning": {"spikes": False, "notch_hz": 12.0}}})),
        ("GPS 2 s late,\nrewound", dict(setup=SETUP, late="arrival")),
        ("GPS 2 s late,\nnot told", dict(setup=SETUP, late="t"))]
print("\n2. Ablation, P50 / P90 in metres while walking")
res = []
for label, r in ROWS:
    g = gps if "late" not in r else {**gps, r["late"]: gps["t"] + 2.0}
    res.append(p(errors(nvmt.run(r["setup"], imu=imu, gps=g), ref)[walking]))
    print(f"   {label.replace(chr(10), ' '):<28}{res[-1][0]:5.2f} / {res[-1][1]:5.2f}")
fig, ax = plt.subplots(figsize=(7.2, 2.9))
x = np.arange(len(ROWS))
ax.bar(x - 0.19, [r[0] for r in res], 0.38, color=SLATE, label="P50 (typical)")
ax.bar(x + 0.19, [r[1] for r in res], 0.38, color=SLATE, alpha=0.45, label="P90 (bad moments)")
for i, r in enumerate(res):
    ax.text(i - 0.19, r[0] + 0.04, f"{r[0]:.2f}", ha="center", fontsize=7.5)
    ax.text(i + 0.19, r[1] + 0.04, f"{r[1]:.2f}", ha="center", fontsize=7.5)
ax.set_xticks(x, [l for l, _ in ROWS], fontsize=8)
ax.set(ylabel="horizontal error (m)")
ax.legend(frameon=False, fontsize=8, loc="upper left")
fig.savefig(OUT / "walk-ablation.png"); plt.close(fig)

# ---- 3. a 60 s GPS outage, three ways to get through it -----------------------------------
STARTS = (60.0, 100.0, 140.0, 180.0)
print("\n3. GPS off for 60 s: P50 / P90 error inside the gap, and the error the tracker stated at its end")
print(f"   {'gap starts at':<16}" + "".join(f"{NAME[k]:>32}" for k in AIDS))
gap = {k: [] for k in AIDS}
tracks = {}
for start in STARTS:
    cut = take(gps, (gps["t"] < start) | (gps["t"] > start + 60))
    m = (ref[:, 0] >= start) & (ref[:, 0] <= start + 60)
    row = ""
    for k in AIDS:
        tr = nvmt.run({**SETUP, "stages": {"gap_aid": k}}, imu=imu, gps=cut)
        e = errors(tr, ref, align_on=full)[m]
        said = np.hypot(*tr.position_std_m[np.searchsorted(tr.time, start + 59)][:2])
        gap[k].append((*p(e), said))
        row += f"{p(e)[0]:8.1f} /{p(e)[1]:6.1f} m (says {said:4.0f} m)".rjust(32)
        if start == 100.0:
            tracks[k] = tr
    print(f"   {start:<16.0f}{row}")
fig, ax = plt.subplots(figsize=(7.2, 2.9))
w = 0.8 / len(AIDS)
for j, k in enumerate(AIDS):
    xs = np.arange(len(STARTS)) + (j - (len(AIDS) - 1) / 2) * w
    ax.bar(xs, [g[1] for g in gap[k]], w * 0.92, color=COL[k], label=NAME[k])
    for xx, g in zip(xs, gap[k]):
        ax.text(xx, g[1] * 1.08, f"{g[1]:.0f}", ha="center", fontsize=7.5)
ax.set_yscale("log")
ax.set_xticks(np.arange(len(STARTS)), [f"gap at {s:.0f} s" for s in STARTS])
ax.set(ylabel="P90 error in the gap (m, log scale)", ylim=(5, 600))
ax.legend(frameon=False, fontsize=8, ncol=len(AIDS), loc="upper right")
fig.savefig(OUT / "walk-gap.png"); plt.close(fig)

# ---- 4. the map: the same outage, drawn ----------------------------------------------------
est = route(full, ref)
truth = align_trajectory_2d(ref[:, 1:], est)      # the reference, turned and shifted onto the track
m = (ref[:, 0] >= 100.0) & (ref[:, 0] <= 160.0)
fig, ax = plt.subplots(figsize=(7.2, 4.0))
ax.plot(truth[:, 1], truth[:, 0], color=INK, lw=2.2, label="reference (foot-mounted system)", zorder=3)
ax.plot(truth[m, 1], truth[m, 0], color=INK, lw=5, alpha=0.18, zorder=2, label="where GPS was switched off (60 s)")
for k in AIDS:
    r = route(tracks[k], ref)
    ax.plot(r[m, 1], r[m, 0], color=COL[k], lw=1.6, label=f"in the gap: {NAME[k]}", zorder=4)
for k, part in enumerate((ref[:, 0] < 100.0, ref[:, 0] > 160.0)):      # before and after the gap
    ax.plot(est[part, 1], est[part, 0], color=SLATE, lw=1.0, ls=(0, (3, 2)), zorder=5,
            label="tracker with GPS" if k == 0 else None)
lim_e = (truth[:, 1].min() - 25, truth[:, 1].max() + 25)
lim_n = (truth[:, 0].min() - 25, truth[:, 0].max() + 25)
ax.set(xlabel="east (m)", ylabel="north (m)", xlim=lim_e, ylim=lim_n)
ax.set_aspect("equal")
ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1.02, 0.5))
fig.savefig(OUT / "walk-map.png"); plt.close(fig)

print(f"\ncharts: {OUT}/walk-error.png, walk-ablation.png, walk-gap.png, walk-map.png")
