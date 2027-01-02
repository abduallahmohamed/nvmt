"""A real drive: GPS alone, then IMU, then wheel speed, and what each is worth when GPS is gone.

    python examples/car_drive.py"""
import numpy as np

import nvmt
from common import drive_errors, load_drive, p50_p90, take

files, ref = load_drive()
imu, gps, wheel, steering = (files[k] for k in ("imu", "gps", "wheel", "steering"))
cut = take(gps, (gps["t"] < 20) | (gps["t"] > 50))
alone = {"stages": {"fusion": "position_only"}}
RUNS = [("GPS only, constant velocity", nvmt.Config.setup("car_gps", **alone), {}),
        ("GPS + wheels + steering angle", nvmt.Config.setup(
            "car_gps_wheels", steering={}, stages={"fusion": "position_only", "motion_model": "bicycle"}),
         dict(wheel=wheel, steering=steering)),
        ("IMU + GPS (car_gps)", nvmt.Config.setup("car_gps"), dict(imu=imu)),
        ("IMU + GPS + wheels (car_gps_wheels)", nvmt.Config.setup("car_gps_wheels"), dict(imu=imu, wheel=wheel))]

print("Horizontal error, P50 / P90 in metres, against the data set's own fused position\n")
print(f"{'':<38}{'GPS all the time':>18}{'GPS gone for 30 s':>20}{'real / stated, RMS':>22}")
for name, cfg, more in RUNS:
    full = nvmt.run(cfg, gps=gps, output_hz=20, **more)
    gap = nvmt.run(cfg, gps=cut, output_hz=20, **more)
    e = drive_errors(gap, ref, 20, 50)                    # real and stated error in the gap, both root mean square
    t = ref[(ref[:, 0] >= 20) & (ref[:, 0] <= 50), 0]
    std = gap.position_std_m[np.searchsorted(gap.time, t + 1e-6, "right") - 1, :2]
    print(f"{name:<38}{p50_p90(drive_errors(full, ref)):>18}{p50_p90(e):>20}"
          f"{f'{np.mean(e ** 2) ** 0.5:.1f} / {np.mean((std ** 2).sum(1)) ** 0.5:.1f}':>22}")
print("\nOne car, one minute. With steady GPS the rest hardly matters; without it, it is everything.")
