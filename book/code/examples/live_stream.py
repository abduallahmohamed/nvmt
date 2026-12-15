"""Live tracking, fed from a file at the pace the sensors ran.

    python examples/live_stream.py             # 20 times faster than real
    python examples/live_stream.py --speed 1   # real time
"""
import argparse
import heapq
import time

import nvmt
from common import SETUP, load

args = argparse.ArgumentParser(description=__doc__)
args.add_argument("--speed", type=float, default=20.0, help="1 = real time, 0 = no waiting")
args.add_argument("--seconds", type=float, default=90.0, help="how much of the recording")
a = args.parse_args()

imu, gps, _ = load("uliss_walk2")
tracker = nvmt.Config(SETUP).tracker()
print(tracker.system(), "\n")

# One queue in time order, as a device would deliver it. GPS is 0.2 s late here.
events = heapq.merge(((t + 0.2, 0, i) for i, t in enumerate(gps["t"])),
                     ((t, 1, i) for i, t in enumerate(imu["t"])))
start, said = time.perf_counter(), -1.0
for now, kind, i in events:
    if now > a.seconds:
        break
    if a.speed > 0:
        time.sleep(max(0.0, now / a.speed - (time.perf_counter() - start)))
    if kind == 1:
        tracker.add_imu(imu["t"][i], imu["gyro"][i], imu["accel"][i])
    else:
        # t is when the fix was MEASURED: the tracker goes back and puts it there
        tracker.add_gps(gps["t"][i], gps["lat"][i], gps["lon"][i], gps["alt"][i],
                        h_acc=gps["h_acc"][i], v_acc=gps["v_acc"][i],
                        vel_ned=gps["vel_ned"][i], speed_acc=gps["speed_acc"][i])
    if now - said >= 5.0:
        said, s = now, tracker.state
        if s.lat is None:
            print(f"{now:6.1f} s  {s.status}  {' '.join(s.flags)}")
        else:
            ahead = tracker.predict(2.0)
            print(f"{now:6.1f} s  {s.status:<9} {s.lat:.6f} {s.lon:.6f}  {s.speed:4.1f} m/s  "
                  f"error ~{max(s.position_std_m[:2]):.1f} m  heading {s.heading_deg:3.0f} "
                  f"+-{s.heading_std_deg:.0f} deg  in 2 s: {ahead.lat[0]:.6f} {ahead.lon[0]:.6f}")
print("\nflags:", tracker.flag_counts)
