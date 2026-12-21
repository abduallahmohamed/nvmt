"""A full worked example on a real walk: accuracy, honesty of the stated error, an ablation,
late GPS, and a GPS outage with and without the learned walking model. Writes four charts.

    pip install "nvmt[learned]" matplotlib      # the learned model needs torch
    python examples/walk_walkthrough.py              # charts go to examples/results/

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
plt.rcParams.update({"font.size": 11, "axes.titlesize": 12.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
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
p50, p90 = p(e_full[walking])
print("1. All sensors, the whole walk")
print(f"   horizontal error: P50 {p50:.2f} m, P90 {p90:.2f} m")
print(f"   the true error is inside twice the stated error {100 * inside:.0f}% of the time")


def smooth(y, n=50):                               # five-second average (the reference is 10 Hz)
    return np.convolve(y, np.ones(n) / n, mode="same")


t = ref[:, 0]
fig, ax = plt.subplots(figsize=(7.6, 3.3))
k = slice(50, -50)                                # the average is not valid at the two ends
ax.fill_between(t[k], 0, smooth(2 * std)[k], color=TEAL, alpha=0.20, lw=0)
ax.plot(t[k], smooth(e_full)[k], color=INK, lw=1.8)
ax.axvline(45, color=GRAY, lw=0.8, ls=":")
ax.text(22, 2.42, "standing still", ha="center", fontsize=9, color=GRAY)
ax.text(150, 2.42, "walking", ha="center", fontsize=9, color=GRAY)
ax.text(255, 1.72, "what the tracker says\nits error could be", ha="right", va="bottom", fontsize=9.5, color="#1F776C")
ax.annotate("its real error", xy=(118, smooth(e_full)[np.searchsorted(t, 118)]), xytext=(128, 1.15),
            fontsize=9.5, color=INK, arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
ax.set(xlabel="time (s)", ylabel="error (m)", xlim=(0, t[-1]), ylim=(0, 2.6),
       title=f"Typical error {p50:.2f} m, and the tracker never claims to be better than it is")
fig.savefig(OUT / "walk-error.png"); plt.close(fig)

# ---- 2. ablation: what each stage and each timing choice changes --------------------------
ROWS = [("IMU + GPS (the baseline)", dict(setup={**SETUP, "tuning": {"zero_velocity": False}})),
        ("+ zero-velocity updates", dict(setup=SETUP)),
        ("+ 12 Hz notch filter", dict(setup={**SETUP, "stages": {"conditioning": {"spikes": False, "notch_hz": 12.0}}})),
        ("+ spike cleaning", dict(setup={**SETUP, "stages": {"conditioning": {"spikes": True}}})),
        ("GPS 2 s late, tracker told", dict(setup=SETUP, late="arrival")),
        ("GPS 2 s late, tracker not told", dict(setup=SETUP, late="t"))]
print("\n2. Ablation, P50 / P90 in metres while walking")
res = []
for label, r in ROWS:
    g = gps if "late" not in r else {**gps, r["late"]: gps["t"] + 2.0}
    res.append(p(errors(nvmt.run(r["setup"], imu=imu, gps=g), ref)[walking]))
    print(f"   {label:<32}{res[-1][0]:5.2f} / {res[-1][1]:5.2f}")
base = res[0][0]
fig, ax = plt.subplots(figsize=(7.6, 3.3))
y = np.arange(len(ROWS))[::-1]
for yy, (label, _), r in zip(y, ROWS, res):
    same = abs(r[0] / base - 1) < 0.05
    ax.barh(yy, r[0], 0.62, color=GRAY if same else CORAL)
    note = "the baseline" if yy == y[0] else "no change" if same else f"{r[0] / base:.1f} times worse"
    ax.text(r[0] + 0.04, yy, f"{r[0]:.2f} m   {note}", va="center", fontsize=9.5, color=INK if same else "#B4442A")
ax.axvline(base, color=INK, lw=0.8, ls=":")
ax.set_yticks(y, [l for l, _ in ROWS])
ax.set(xlabel="typical error while walking (m)", xlim=(0, 3.6),
       title="Extra stages did not help here, and hiding a GPS delay hurt most")
ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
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
mid = {k: float(np.median([g[1] for g in gap[k]])) for k in AIDS}       # middle of the four gaps
print("   middle of the four gaps (P90): " + ", ".join(f"{NAME[k]} {mid[k]:.0f} m" for k in AIDS))
fig, ax = plt.subplots(figsize=(7.6, 2.6))
y = np.arange(len(AIDS))[::-1]
for yy, k in zip(y, AIDS):
    ax.barh(yy, mid[k], 0.6, color=COL[k])
    ax.text(mid[k] + 2.5, yy, f"{mid[k]:.0f} m", va="center", fontsize=11, fontweight="bold")
ax.set_yticks(y, [{"none": "IMU alone", "hold_speed": "+ hold the last speed", "learned": "+ learned walking model"}[k] for k in AIDS])
ax.set(xlabel="error after up to 60 s without GPS (m)", xlim=(0, max(mid.values()) * 1.15),
       title="Without GPS the IMU alone drifts far; a simple aid keeps it close")
ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
fig.savefig(OUT / "walk-gap.png"); plt.close(fig)

# ---- 4. the map: the same outage, drawn ----------------------------------------------------
est = route(full, ref)
truth = align_trajectory_2d(ref[:, 1:], est)      # the reference, turned and shifted onto the track
m = (ref[:, 0] >= 100.0) & (ref[:, 0] <= 160.0)
fig, ax = plt.subplots(figsize=(7.6, 4.6))
ax.plot(truth[:, 1], truth[:, 0], color="#C9C9C9", lw=5, solid_capstyle="round", zorder=1)
ax.plot(truth[m, 1], truth[m, 0], color=INK, lw=2.6, zorder=3)
a0, a1 = truth[m][0], truth[m][-1]
ax.plot(*a0[::-1], "o", color=INK, ms=7, zorder=6); ax.plot(*a1[::-1], "o", color=INK, ms=7, zorder=6)
ax.annotate("GPS lost", xy=a0[::-1], xytext=(a0[1] + 14, a0[0] - 9), fontsize=10,
            arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
ax.annotate("GPS back", xy=a1[::-1], xytext=(a1[1] + 12, a1[0] + 8), fontsize=10,
            arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
LAB = {"none": "IMU alone:\ndrifts off the map", "hold_speed": "hold the last speed", "learned": "learned walking model"}
for k in AIDS:
    r = route(tracks[k], ref)[m]
    ax.plot(r[:, 1], r[:, 0], color=COL[k], lw=2.0, zorder=4)
lim_e = (truth[:, 1].min() - 42, truth[:, 1].max() + 48)
lim_n = (truth[m, 0].min() - 26, truth[m, 0].max() + 30)
ax.text(lim_e[0] + 3, 76, LAB["none"], color="#B4442A", fontsize=10, va="center")
r = route(tracks["hold_speed"], ref)[m]; j = np.argmin(r[:, 1])
ax.annotate(LAB["hold_speed"], xy=(r[j, 1], r[j, 0]), xytext=(lim_e[0] + 3, 44), color="#A26A12", fontsize=10,
            va="center", arrowprops=dict(arrowstyle="-", color="#A26A12", lw=0.8))
if "learned" in tracks:
    r = route(tracks["learned"], ref)[m]; j = len(r) // 2
    ax.annotate(LAB["learned"], xy=(r[j, 1], r[j, 0]), xytext=(lim_e[0] + 3, 30), color="#1F776C", fontsize=10,
                va="center", arrowprops=dict(arrowstyle="-", color="#1F776C", lw=0.8))
ax.text(truth[:, 1].max() + 6, truth[:, 0].max() - 55, "the true path\n(dark: the minute\nwithout GPS)", fontsize=9.5, color="#555555", va="top")
ax.set(xlabel="east (m)", ylabel="north (m)", xlim=lim_e, ylim=lim_n,
       title="One minute without GPS, on the map")
ax.set_aspect("equal")
fig.savefig(OUT / "walk-map.png"); plt.close(fig)

print(f"\ncharts: {OUT}/walk-error.png, walk-ablation.png, walk-gap.png, walk-map.png")
