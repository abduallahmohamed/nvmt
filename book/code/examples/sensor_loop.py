"""The full loop on a real drive: three sensors, three rates, and GPS that reports late.

    pip install nvmt
    python examples/sensor_loop.py

A car recorded an IMU at 100 Hz, wheel speed at 20 Hz and GPS at 10 Hz. This script replays
them in the order a device would deliver them: each GPS fix reaches the tracker 0.2 s after
it was measured, and GPS disappears for 30 s, as in a tunnel. The tracker rewinds for the late
fixes, carries on through the gap on the IMU and the wheels, and says how sure it is.
"""
import heapq
from pathlib import Path

import nvmt

DATA = Path(__file__).resolve().parent / "data"
imu = nvmt.read_sensor("imu", DATA / "comma_drive_imu.csv")        # 100 Hz
wheel = nvmt.read_sensor("wheel", DATA / "comma_drive_wheel.csv")  # 20 Hz
gps = nvmt.read_sensor("gps", DATA / "comma_drive_gps.csv")        # 10 Hz

tracker = nvmt.Config.setup("car_gps_wheels").tracker()   # a ready setup: IMU + GPS + wheel speed

LATE, GAP = 0.2, (20.0, 50.0)     # GPS delay in seconds, and a stretch with no GPS at all
events = heapq.merge(             # (arrival time, sensor, row): every sample in the order it ARRIVES
    ((t, "imu", i) for i, t in enumerate(imu["t"])),
    ((t, "wheel", i) for i, t in enumerate(wheel["t"])),
    ((t + LATE, "gps", i) for i, t in enumerate(gps["t"]) if not GAP[0] <= t <= GAP[1]))

said = 0.0
for now, sensor, i in events:
    if sensor == "imu":
        tracker.add_imu(imu["t"][i], imu["gyro"][i], imu["accel"][i])
    elif sensor == "wheel":
        tracker.add_wheel_speed(wheel["t"][i], wheel["wheel"][i])
    else:   # the time given is when the fix was MEASURED, so the tracker puts it back there
        tracker.add_gps(gps["t"][i], gps["lat"][i], gps["lon"][i], gps["alt"][i],
                        speed=gps["speed"][i], course=gps["course"][i])
    s = tracker.state
    if now - said >= 5.0 and s.lat is not None:
        said = now
        ahead = tracker.predict(2.0)
        print(f"{now:4.0f} s  {s.status:<9} {s.lat:.6f} {s.lon:.6f}  speed {s.speed:4.1f} m/s  "
              f"position +-{max(s.position_std_m[:2]):4.1f} m  2 s ahead +-{ahead.std_m.max():.1f} m")

print("\nwhat the tracker flagged:", tracker.flag_counts)
