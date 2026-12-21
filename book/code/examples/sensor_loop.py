"""The full loop on a real walk: three sensors, three rates, and GPS that reports late.

    pip install nvmt
    python examples/sensor_loop.py

A hand-held device recorded an IMU at 50 Hz, a barometer at 5 Hz and GPS at 1 Hz. This script
replays them in the order a device would deliver them: each GPS fix reaches the tracker 0.3 s
after it was measured, and ten seconds of fixes are lost on the way. The tracker rewinds for
the late fixes, carries on through the gap, and says how sure it is at every step.
"""
import heapq
from pathlib import Path

import nvmt

DATA = Path(__file__).resolve().parent / "data"
imu = nvmt.read_sensor("imu", DATA / "uliss_walk_imu.csv")      # 50 Hz
gps = nvmt.read_sensor("gps", DATA / "uliss_walk_gps.csv")      # 1 Hz
baro = nvmt.read_sensor("baro", DATA / "uliss_walk_baro.csv")   # 5 Hz

tracker = nvmt.Config({
    "platform": "person",
    "imu": {"preset": "industrial", "axes": "FLU", "rate_hz": 50},
    "gps": {},
    "baro": {"unit": "Pa"},
}).tracker()

LATE, GAP = 0.3, (200.0, 210.0)   # GPS delay in seconds, and a stretch with no GPS at all
events = heapq.merge(                                 # (arrival time, sensor, row)
    ((t, "imu", i) for i, t in enumerate(imu["t"])),
    ((t, "baro", i) for i, t in enumerate(baro["t"])),
    ((t + LATE, "gps", i) for i, t in enumerate(gps["t"]) if not GAP[0] <= t <= GAP[1]))

said = 0.0
for now, sensor, i in events:
    if sensor == "imu":
        tracker.add_imu(imu["t"][i], imu["gyro"][i], imu["accel"][i])
    elif sensor == "baro":
        tracker.add_baro(baro["t"][i], baro["value"][i])
    else:   # the time given is when the fix was MEASURED, so the tracker puts it back there
        tracker.add_gps(gps["t"][i], gps["lat"][i], gps["lon"][i], gps["alt"][i],
                        h_acc=gps["h_acc"][i], v_acc=gps["v_acc"][i],
                        vel_ned=gps["vel_ned"][i], speed_acc=gps["speed_acc"][i])
    s = tracker.state
    if now - said >= 15.0 and s.lat is not None:
        said = now
        ahead = tracker.predict(2.0)
        print(f"{now:5.0f} s  {s.status:<9} {s.lat:.6f} {s.lon:.6f}  speed {s.speed:3.1f} m/s  "
              f"position +-{max(s.position_std_m[:2]):4.1f} m  2 s ahead +-{ahead.std_m.max():.1f} m")

print("\nwhat the tracker flagged:", tracker.flag_counts)
