"""A starting point for your own sensors. Copy it and change the four marked places.

Runs as it is, with a made-up device lying on a table, so you can see it work first."""
import numpy as np

import nvmt

# 1. Describe the sensors. Numbers come from the datasheet; units are in help(nvmt.IMU).
imu = nvmt.IMU(gyro_noise=0.01, accel_noise=300, gyro_bias=3.0, accel_bias=60,
               gyro_range=1000, accel_range=4, axes="FLU", gyro_unit="deg/s", accel_unit="g")
gps = nvmt.GPS(position_std_m=3.0, lever_arm_m=(0.10, 0.0, 0.05))
tracker = nvmt.Tracker(imu, gps=gps, platform="person")


# 2. Read your device. Yield ("imu", t, gyro, accel) or ("gps", t, lat, lon, alt, h_acc).
#    t is seconds on ONE clock for all sensors, taken when the sample was measured.
def read_device(seconds=20.0):
    rng = np.random.default_rng(1)
    for i in range(int(seconds * 100)):
        t = i / 100
        yield "imu", t, rng.normal(0, 0.1, 3) + [0.5, -0.2, 0.1], rng.normal(0, 0.004, 3) + [0, 0, 1]
        if i % 100 == 50:
            yield "gps", t, 48.8584 + rng.normal(0, 1e-5), 2.2945 + rng.normal(0, 1e-5), 35.0, 2.0


# A serial port instead (needs `pip install pyserial`; lines like "I,ms,gx,gy,gz,ax,ay,az"
# and "G,ms,lat,lon,alt,h_acc"):
#
# import serial
# def read_device():
#     with serial.Serial("/dev/ttyUSB0", 115200, timeout=1) as port:
#         while True:
#             kind, *x = port.readline().decode("ascii", "ignore").strip().split(",")
#             try:
#                 x = [float(v) for v in x]
#             except ValueError:
#                 continue                      # a broken line
#             if kind == "I" and len(x) == 7:
#                 yield "imu", x[0] / 1000, x[1:4], x[4:7]
#             elif kind == "G" and len(x) == 5:
#                 yield "gps", x[0] / 1000, *x[1:]

# 3. Feed the tracker.
last = None
for kind, t, *x in read_device():
    if kind == "imu":
        tracker.add_imu(t, *x)
    else:
        tracker.add_gps(t, x[0], x[1], x[2], h_acc=x[3])
    s = tracker.state
    # 4. Use the answer.
    if s.status != last:
        print(f"{t:6.2f} s  {s.status}")
        last = s.status
print(f"lat {s.lat:.6f}  lon {s.lon:.6f}  speed {s.speed:.2f} m/s  "
      f"error ~{max(s.position_std_m[:2]):.1f} m")
print("heading:", "not known yet, stand-still GPS cannot show it" if "heading_unknown" in s.flags
      else f"{s.heading_deg:.0f} deg")
