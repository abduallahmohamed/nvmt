"""Which way does it point? Attitude from IMU and compass, no GPS, on a real recording.

    python examples/which_way.py"""
import numpy as np

import nvmt
from common import attitude_errors, load_turning

imu, mag, ref = load_turning()

# live: feed samples, read roll, pitch and heading at any time
tracker = nvmt.Config.setup("orientation_9axis").tracker()
k, said = 0, -10.0
for i, t in enumerate(imu["t"]):
    while k < len(mag["t"]) and mag["t"][k] <= t:
        tracker.add_mag(mag["t"][k], mag["xyz"][k])
        k += 1
    tracker.add_imu(t, imu["gyro"][i], imu["accel"][i])
    if t - said >= 10:
        said, s = t, tracker.state
        if s.roll_deg is not None:
            print(f"{t:5.0f} s  roll {s.roll_deg:6.1f}  pitch {s.pitch_deg:6.1f}  heading {s.heading_deg:5.1f} "
                  f"+-{s.heading_std_deg:.0f} deg from {s.heading_from}  {' '.join(s.flags)}")
settled = tracker.hard_iron.settled_at
print(f"\nThe compass offset settled after {settled:.0f} s. Errors from then on, in degrees, against "
      "optical cameras:\n")
print(f"{'':<40}{'heading P50 / P90':>20}{'tilt P50 / P90':>18}{'says':>7}")
for name, setup, m, stages in (("IMU + compass", "orientation_9axis", mag, {}),
                               ("IMU + compass, offset already known", "orientation_9axis", mag,
                                {"mag_calibration": "fixed"}),
                               ("IMU only: heading drifts", "orientation_6axis", None, {})):
    tr = nvmt.run(nvmt.Config.setup(setup, stages=stages), imu=imu, mag=m)
    h, tilt = attitude_errors(tr, ref, settled + 1)
    print(f"{name:<40}{np.median(h):>11.1f} /{np.percentile(h, 90):5.1f}  {np.median(tilt):>9.1f} /"
          f"{np.percentile(tilt, 90):5.1f}{tr.heading_drift_deg[-1]:>7.0f}")
print("\nThe heading of the IMU alone is the turn since the start; here the true start was given to it.")
