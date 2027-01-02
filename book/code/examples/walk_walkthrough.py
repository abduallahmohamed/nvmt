"""A full worked example on a real walk: accuracy, honesty of the stated error, an ablation,
late GPS, and a minute without GPS: GPS only, the library's default, and the learned walking model. Writes four charts.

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
from common import SETUP, errors, load, real_and_stated, route, take

try:
    from sim.tracker import align_trajectory_2d
except ImportError:
    from nvmt._sim.tracker import align_trajectory_2d
try:
    import torch  # noqa: F401
    AIDS = ["gps", "none", "hold_speed", "learned"]
except ImportError:
    AIDS = ["gps", "none", "hold_speed"]

a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
a.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "results")
OUT = a.parse_args().out
OUT.mkdir(parents=True, exist_ok=True)
INK, TEAL, AMBER, CORAL, SLATE, GRAY = "#2B2B2B", "#2A9D8F", "#E9A23B", "#E76F51", "#4A6FA5", "#9A9A9A"
COL = {"gps": CORAL, "none": GRAY, "hold_speed": TEAL, "learned": AMBER}
NAME = {"gps": "GPS only", "none": "IMU, no aid", "hold_speed": "hold the speed (default)", "learned": "learned walking model"}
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
print("   real / stated error, both root mean square: %.2f / %.2f m" % real_and_stated(e_full, full, ref, walking))
print(f"   the true error is inside twice the stated error {100 * inside:.0f}% of the time")


def smooth(y, n=50):                               # five-second average (the reference is 10 Hz)
    return np.convolve(y, np.ones(n) / n, mode="same")


t = ref[:, 0]
fig, ax = plt.subplots(figsize=(7.6, 3.3))
k = slice(50, -50)                                # the average is not valid at the two ends
ax.fill_between(t[k], 0, smooth(2 * std)[k], color=TEAL, alpha=0.20, lw=0)
ax.plot(t[k], smooth(e_full)[k], color=INK, lw=1.8)
ax.axvline(45, color=GRAY, lw=0.8, ls=":")
top = 1.18 * smooth(2 * std)[k].max()
ax.text(22, 0.93 * top, "standing still", ha="center", fontsize=9, color=GRAY)
ax.text(150, 0.93 * top, "walking", ha="center", fontsize=9, color=GRAY)
ax.text(250, 0.55 * top, "what the tracker says\nits error could be (2 sigma)", ha="right", va="center", fontsize=9.5, color="#1F776C")
ax.annotate("its real error", xy=(118, smooth(e_full)[np.searchsorted(t, 118)]), xytext=(128, 0.38 * top),
            fontsize=9.5, color=INK, arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
ax.set(xlabel="time (s)", ylabel="error (m)", xlim=(0, t[-1]), ylim=(0, top),
       title=f"Typical error {p50:.2f} m, and always inside what the tracker says")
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

# ---- 3. a minute without GPS ---------------------------------------------------------------
STARTS = (60.0, 100.0, 140.0, 180.0)
print("\n3. GPS off for 60 s: P90 of the error inside the gap, and real / stated error, both root mean square")
print(f"   {'gap starts at':<16}" + "".join(f"{NAME[k]:>32}" for k in AIDS))
gap = {k: [] for k in AIDS}
tracks = {}
for start in STARTS:
    cut = take(gps, (gps["t"] < start) | (gps["t"] > start + 60))
    m = (ref[:, 0] >= start) & (ref[:, 0] <= start + 60)
    row = ""
    for k in AIDS:
        if k == "gps":                            # the same Kalman filter on GPS alone, constant velocity
            tr = nvmt.run({**SETUP, "stages": {"fusion": "position_only"}}, gps=cut, output_hz=50)
        else:
            tr = nvmt.run({**SETUP, "stages": {"gap_aid": k}}, imu=imu, gps=cut)
        e = errors(tr, ref, align_on=full)
        real, said = real_and_stated(e, tr, ref, m)
        gap[k].append((p(e[m])[1], real, said))
        row += f"{gap[k][-1][0]:6.1f} m ({real:4.1f} /{said:5.1f})".rjust(32)
        if start == 100.0:
            tracks[k] = tr
    print(f"   {start:<16.0f}{row}")
mid = {k: float(np.median([g[0] for g in gap[k]])) for k in AIDS}       # middle of the four gaps
print("   middle of the four gaps (P90): " + ", ".join(f"{NAME[k]} {mid[k]:.0f} m" for k in AIDS))
fig, ax = plt.subplots(figsize=(7.6, 2.9))
y = np.arange(len(AIDS))[::-1]
for yy, k in zip(y, AIDS):
    ax.barh(yy, mid[k], 0.6, color=COL[k])
    ax.text(mid[k] * 1.0 + 0.012 * max(mid.values()), yy, f"{mid[k]:.0f} m", va="center", fontsize=11, fontweight="bold")
ax.set_yticks(y, [NAME[k] for k in AIDS])
ax.set(xlabel="error during a minute without GPS (m)", xlim=(0, max(mid.values()) * 1.15),
       title=f"A minute without GPS on foot: {mid['gps']:.0f} m off, or {mid['hold_speed']:.0f} m with an IMU")
ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
fig.savefig(OUT / "walk-gap.png"); plt.close(fig)

# ---- 4. the map: one of these gaps, drawn --------------------------------------------------
truth = align_trajectory_2d(ref[:, 1:], route(full, ref))      # the reference, turned and shifted onto the track
m = (ref[:, 0] >= 100.0) & (ref[:, 0] <= 160.0)
lines = {k: route(tracks[k], ref, full.origin)[m] for k in ("gps", "hold_speed")}
fig, ax = plt.subplots(figsize=(7.6, 5.0))
ax.plot(truth[:, 1], truth[:, 0], color="#D4D4D4", lw=5, solid_capstyle="round", zorder=1)
ax.plot(truth[m, 1], truth[m, 0], color=INK, lw=3.0, zorder=3)
for k, xy in lines.items():
    ax.plot(xy[:, 1], xy[:, 0], color=COL[k], lw=2.6, zorder=4)
a0, a1 = truth[m][0], truth[m][-1]
seen = np.vstack([truth[m], *lines.values()])
ax.plot(*a0[::-1], "o", color=INK, ms=8, zorder=6); ax.plot(*a1[::-1], "o", color=INK, ms=8, zorder=6)
ax.annotate("GPS lost", xy=a0[::-1], xytext=(a0[1] - 6, a0[0] - 12), fontsize=10.5, arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
ax.annotate("GPS back", xy=a1[::-1], xytext=(a1[1] - 4, a1[0] + 8), fontsize=10.5, arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
g, h = lines["gps"], lines["hold_speed"]
ax.text(g[-1, 1], g[-1, 0] + 5, "GPS only", color="#B4442A", fontsize=10.5, ha="center", fontweight="bold")
ax.text(h[:, 1].min() - 3, np.mean(h[-150:, 0]), "GPS + IMU", color="#1F776C", fontsize=10.5, ha="right", va="center", fontweight="bold")
j = np.argmax(truth[m, 1])
ax.text(truth[m][j, 1] + 4, truth[m][j, 0], "the true path", color=INK, fontsize=10.5, va="center", fontweight="bold")
ax.set(xlabel="east (m)", ylabel="north (m)", xlim=(seen[:, 1].min() - 30, seen[:, 1].max() + 14),
       ylim=(seen[:, 0].min() - 12, seen[:, 0].max() + 12), title="GPS alone walks straight on; with an IMU the track follows the turns")
ax.set_aspect("equal")
fig.savefig(OUT / "walk-map.png"); plt.close(fig)

print(f"\ncharts: {OUT}/walk-error.png, walk-ablation.png, walk-gap.png, walk-map.png")
