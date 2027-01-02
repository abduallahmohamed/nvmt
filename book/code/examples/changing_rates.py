"""Sensor rates that change while running, on a real walk.

The IMU drops from 50 to 25 and 12.5 samples per second and back, to save power. GPS goes
from every second to a burst every 10 s, then off. Every fix arrives 0.7 s late. Nothing
is told to the tracker: it goes by the time stamps."""
import numpy as np

import nvmt
from common import SETUP, errors, load, p50_p90, real_and_stated, take

imu, gps, ref = load("uliss_walk2")
#          start  end  IMU keep 1 in   GPS seconds on / every   what
PHASES = [(0, 60, 1, (1, 1), "all sensors full rate"),
          (60, 110, 2, (1, 1), "IMU 25 Hz"),
          (110, 160, 4, (1, 1), "IMU 12.5 Hz"),
          (160, 200, 1, (3, 10), "GPS 3 s in every 10 s"),
          (200, 215, 1, (0, 1), "GPS off"),
          (215, 260, 2, (1, 1), "IMU 25 Hz, GPS back")]

keep_i, keep_g = np.zeros(len(imu["t"]), bool), np.zeros(len(gps["t"]), bool)
n = np.arange(len(imu["t"]))
for a, b, every, (on, of), _ in PHASES:
    keep_i |= (imu["t"] >= a) & (imu["t"] < b) & (n % every == 0)
    keep_g |= (gps["t"] >= a) & (gps["t"] < b) & ((gps["t"] - a) % of < on)
late = take(gps, keep_g)
late["arrival"] = late["t"] + 0.7

full = nvmt.run(SETUP, imu=imu, gps=gps)
cut = nvmt.run(SETUP, imu=take(imu, keep_i), gps=late)
bare = nvmt.run({**SETUP, "stages": {"gap_aid": "none"}}, imu=take(imu, keep_i), gps=late)
# the reference is placed once, on the full run, so a bad stretch cannot hide itself
e_full, e_cut, e_bare = (errors(x, ref, align_on=full) for x in (full, cut, bare))

print("Horizontal error, P50 / P90 in metres. real and says: the error, and what the tracker stated, both root mean square.\n")
print(f"{'phase':<24}{'all data':>15}{'cut and late':>16}{'real':>7}{'says':>7}{'gap_aid: none':>17}{'real':>7}{'says':>7}"
      f"{'coasting':>10}")
for a, b, _, _, name in PHASES:
    r = (ref[:, 0] >= a) & (ref[:, 0] < b) & (ref[:, 0] >= max(x.time[x.located][0] for x in (cut, bare)))
    c = (cut.time >= a) & (cut.time < b)
    print(f"{name:<24}{p50_p90(e_full[r]):>15}"
          f"{p50_p90(e_cut[r]):>16}{'%7.1f%7.1f' % real_and_stated(e_cut, cut, ref, r)}"
          f"{p50_p90(e_bare[r]):>17}{'%7.1f%7.1f' % real_and_stated(e_bare, bare, ref, r)}"
          f"{100 * np.mean(cut.status[c] == 'coasting'):>9.0f}%")
print("\nOn foot the tracker holds the speed while GPS is away (gap_aid: auto). gap_aid: none leaves it to the IMU.")
print(f"\nIMU samples {len(imu['t'])} -> {keep_i.sum()}, GPS fixes {len(gps['t'])} -> {keep_g.sum()}")
print("flags:", cut.flag_counts)
