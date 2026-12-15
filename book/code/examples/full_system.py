"""The whole chain on real walks: what each stage changes, for better or worse."""
import numpy as np

import nvmt
from common import DATA, SETUP, errors, load, p50_p90, take

try:
    import torch  # noqa: F401
    HAVE_TORCH = True
except ImportError:
    HAVE_TORCH = False

print(nvmt.Config({**SETUP, "baro": {"unit": "Pa"}}).tracker(record=True).system())

WALKS = {"walk 1": ("uliss_walk", 117.0), "walk 2": ("uliss_walk2", 45.0)}
STAGES = [("plain: IMU + GPS", {"tuning": {"zero_velocity": False}}),
          ("+ zero velocity (default)", {}),
          ("+ spike cleaning", {"stages": {"conditioning": {"spikes": True}}}),
          ("+ 12 Hz notch", {"stages": {"conditioning": {"spikes": False, "notch_hz": 12.0}}})]

print("\nHorizontal error while walking, P50 / P90 in metres. Change is against the row 'plain'.")
for label, (name, t0) in WALKS.items():
    imu, gps, ref = load(name)
    walking = ref[:, 0] >= t0
    base = None
    print(f"\n{label}")
    for what, extra in STAGES:
        tr = nvmt.run({**SETUP, **extra}, imu=imu, gps=gps)
        e = errors(tr, ref)[walking]
        m = np.median(e)
        base = base or m
        word = "" if what.startswith("plain") else ("no real change" if abs(m / base - 1) < 0.05 else
                                                    "BETTER" if m < base else "WORSE")
        print(f"  {what:<28}{p50_p90(e)}   {word}")
    for delay in (0.5, 2.0):
        r = nvmt.run(SETUP, imu=imu, gps={**gps, "arrival": gps["t"] + delay})
        w = nvmt.run(SETUP, imu=imu, gps={**gps, "t": gps["t"] + delay})
        print(f"  {f'GPS {delay:g} s late, rewound':<28}{p50_p90(errors(r, ref)[walking])}")
        print(f"  {f'GPS {delay:g} s late, not told':<28}{p50_p90(errors(w, ref)[walking])}")
    if label == "walk 1":
        pa = nvmt.read_sensor("baro", DATA / "uliss_walk_baro.csv")
        a = nvmt.run(SETUP, imu=imu, gps=gps)
        b = nvmt.run({**SETUP, "baro": {"unit": "Pa"}}, imu=imu, gps=gps, baro=pa)
        print(f"  {'+ barometer':<28}{p50_p90(errors(b, ref)[walking])}   height: stated error "
              f"{np.nanmedian(a.position_std_m[:, 2]):.2f} -> {np.nanmedian(b.position_std_m[:, 2]):.2f} m"
              " (no height reference to check it against)")

imu, gps, ref = load("uliss_walk2")
full = nvmt.run(SETUP, imu=imu, gps=gps)
aids = ["none", "hold_speed"] + ["learned"] * HAVE_TORCH
print("\nGPS switched off for 60 s on walk 2: error during the gap, and what the tracker said.")
print("(The learned model never saw this person. It was trained on two walks of another one.)")
print(f"  {'gap starts':<12}" + "".join(f"{a:>28}" for a in aids))
for start in (60.0, 100.0, 140.0, 180.0):
    cut = take(gps, (gps["t"] < start) | (gps["t"] > start + 60))
    m = (ref[:, 0] >= start) & (ref[:, 0] <= start + 60)
    row = ""
    for aid in aids:
        tr = nvmt.run({**SETUP, "stages": {"gap_aid": aid}}, imu=imu, gps=cut)
        std = np.hypot(*tr.position_std_m[np.searchsorted(tr.time, start + 59)][:2])
        row += f"{p50_p90(errors(tr, ref, align_on=full)[m])} (says {std:4.0f})".rjust(28)
    print(f"  {start:<12.0f}{row}")
if not HAVE_TORCH:
    print('  learned: skipped, needs  pip install "nvmt[learned]"')

tracker = nvmt.Config(SETUP).tracker(record=True)
nvmt.run(tracker, imu=imu, gps=gps)
p = tracker.predict([1.0, 2.0, 5.0])
print("\nForecast from the last instant:", ", ".join(
    f"{h:g} s ahead +-{s.max():.1f} m" for h, s in zip(p.seconds, p.std_m)))
print("Session record (no position, no time of day):")
for k, v in tracker.session_record().items():
    if k in ("duration_s", "still_fraction", "acc_correction_p90_deg", "gyro_bias_norm_dps",
             "posfix_reject_rate", "gyro_norm_p99_rad_s"):
        print(f"  {k:<26}{v}")
