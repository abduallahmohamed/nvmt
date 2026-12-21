"""A full worked example on a real drive: accuracy, a 30 s GPS outage with four sets of
sensors, whether the stated error is honest, and what late GPS costs. Writes three charts.

    pip install nvmt matplotlib
    python examples/walkthrough.py              # charts go to examples/results/

The sensor is fixed in the car. Errors are against the data set's own fused position, which
used the same GPS, so read them as agreement with a good reference and not as survey truth.
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import nvmt
from common import load_drive, route, take

try:
    from sim.tracker import geodetic_to_ned
except ImportError:
    from nvmt._sim.tracker import geodetic_to_ned

a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
a.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "results")
OUT = a.parse_args().out
OUT.mkdir(parents=True, exist_ok=True)
INK, TEAL, AMBER, CORAL, SLATE, GRAY = "#2B2B2B", "#2A9D8F", "#E9A23B", "#E76F51", "#4A6FA5", "#9A9A9A"
plt.rcParams.update({"font.size": 11, "axes.titlesize": 12.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
                     "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": INK, "text.color": INK,
                     "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "figure.dpi": 150,
                     "savefig.bbox": "tight"})

files, ref = load_drive()
imu, gps, wheel, steering = (files[k] for k in ("imu", "gps", "wheel", "steering"))
G0, G1 = 20.0, 50.0                                       # GPS is switched off between these times
cut = take(gps, (gps["t"] < G0) | (gps["t"] > G1))
alone = {"stages": {"fusion": "position_only"}}
RUNS = [("GPS only", CORAL, nvmt.Config.setup("car_gps", **alone), {}),
        ("GPS + IMU", AMBER, nvmt.Config.setup("car_gps"), dict(imu=imu)),
        ("GPS + IMU + wheel speed", TEAL, nvmt.Config.setup("car_gps_wheels"), dict(imu=imu, wheel=wheel)),
        ("GPS + wheel speed + steering", SLATE, nvmt.Config.setup(
            "car_gps_wheels", steering={}, stages={"fusion": "position_only", "motion_model": "bicycle"}),
         dict(wheel=wheel, steering=steering))]


def error(track):
    """(time, horizontal error in metres) at the reference times where the track has a position."""
    true = geodetic_to_ned(ref[:, 1], ref[:, 2], ref[:, 3], *track.origin)[:, :2]
    ok = ref[:, 0] >= track.time[track.located][0]
    return ref[ok, 0], np.linalg.norm(route(track, ref)[ok] - true[ok], axis=1), true


# ---- 1 and 2. steady GPS, then 30 s without it --------------------------------------------
print("Horizontal error in metres, against the data set's own fused position\n")
print(f"{'':<32}{'GPS all the time':>18}{'30 s without GPS':>20}{'it said, at the end':>22}")
rows = []
for name, colour, cfg, more in RUNS:
    full = nvmt.run(cfg, gps=gps, output_hz=20, **more)
    gap = nvmt.run(cfg, gps=cut, output_hz=20, **more)
    t, e, true = error(gap)
    inside = (t >= G0) & (t <= G1)
    said = float(np.hypot(*gap.position_std_m[gap.time < G1][-1][:2]))
    rows.append(dict(name=name, colour=colour, steady=np.percentile(error(full)[1], 50),
                     p50=np.percentile(e[inside], 50), p90=np.percentile(e[inside], 90), end=e[inside][-1],
                     said=said, t=t, e=e, track=gap))
    r = rows[-1]
    print(f"{name:<32}{r['steady']:>14.1f} m{r['p50']:>10.1f} /{r['p90']:6.1f} m{f'+-{said:.0f} m':>22}")

fig, ax = plt.subplots(figsize=(7.6, 3.0))
y = np.arange(len(rows))[::-1]
for yy, r in zip(y, rows):
    ax.barh(yy, r["p90"], 0.6, color=r["colour"])
    ax.text(r["p90"] + 2, yy, f"{r['p90']:.0f} m", va="center", fontsize=11, fontweight="bold")
ax.set_yticks(y, [r["name"] for r in rows])
ax.set(xlabel="error during 30 s without GPS (m)", xlim=(0, rows[0]["p90"] * 1.15),
       title="In a tunnel, wheel speed is worth more than anything else")
ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
fig.savefig(OUT / "drive-gap.png"); plt.close(fig)

# ---- 3. the error through the outage, second by second ------------------------------------
fig, ax = plt.subplots(figsize=(7.6, 3.4))
ax.axvspan(G0, G1, color=GRAY, alpha=0.13, lw=0)
ax.text(G0 + 0.6, 57, "GPS lost", fontsize=10, color="#666666")
ax.text(G1 + 0.6, 57, "GPS back", fontsize=10, color="#666666")
for r in rows:
    ax.plot(r["t"], r["e"], color=r["colour"], lw=2.2)
top = rows[0]["e"][(rows[0]["t"] >= G0) & (rows[0]["t"] <= G1)].max()
ax.text(36.5, 50, f"GPS only\n(peaks at {top:.0f} m)", color="#B4442A", fontsize=10, ha="right", va="center", fontweight="bold")
ax.text(49.2, 39, "GPS + IMU", color="#A26A12", fontsize=10, ha="right", va="center", fontweight="bold")
ax.text(G1 + 0.6, 14, "with wheel speed\n(both setups):\nunder 10 m", color="#1F776C", fontsize=10, va="center", fontweight="bold")
ax.set(xlabel="time (s)", ylabel="error (m)", xlim=(0, 66), ylim=(0, 62), xticks=range(0, 61, 10),
       title="With GPS all four agree; without it they separate within seconds")
fig.savefig(OUT / "drive-error.png"); plt.close(fig)

# ---- 4. does the tracker know how wrong it is? ---------------------------------------------
print("\nAt the end of the gap: true error, and the error the tracker stated")
for r in rows:
    ok = r["said"] >= r["end"]
    print(f"   {r['name']:<32}true {r['end']:6.1f} m   stated +-{r['said']:5.0f} m   {'covered' if ok else 'TOO CONFIDENT'}")

# ---- 5. late GPS ---------------------------------------------------------------------------
cfg, more = RUNS[2][2], RUNS[2][3]
late = [("GPS on time", gps), ("GPS 0.5 s late, tracker told", {**gps, "arrival": gps["t"] + 0.5}),
        ("GPS 0.5 s late, tracker not told", {**gps, "t": gps["t"] + 0.5})]
print("\nLate GPS, with GPS + IMU + wheel speed: typical error")
res = []
for name, g in late:
    res.append(float(np.percentile(error(nvmt.run(cfg, gps=g, output_hz=20, **more))[1], 50)))
    print(f"   {name:<34}{res[-1]:5.1f} m")
fig, ax = plt.subplots(figsize=(7.6, 2.4))
yy = np.arange(len(late))[::-1]
for k, (name, _) in enumerate(late):
    worse = res[k] > 1.3 * res[0]
    ax.barh(yy[k], res[k], 0.6, color=CORAL if worse else GRAY)
    ax.text(res[k] + 0.12, yy[k], f"{res[k]:.1f} m" + (f"   {res[k] / res[0]:.1f} times worse" if worse else ""),
            va="center", fontsize=10, color="#B4442A" if worse else INK)
ax.set_yticks(yy, [n for n, _ in late])
ax.set(xlabel="typical error (m)", xlim=(0, max(res) * 1.45),
       title="At driving speed, a GPS delay nobody reports costs metres")
ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
fig.savefig(OUT / "drive-late.png"); plt.close(fig)

print(f"\ncharts: {OUT}/drive-gap.png, drive-error.png, drive-late.png")
