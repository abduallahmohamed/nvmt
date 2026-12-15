"""How the car and orientation samples in this folder were cut from the originals. You do not
need to run it. It needs the book's data folder and, for BROAD, fetches one 4 MB file.

    python examples/data/make_samples.py"""
from pathlib import Path

import numpy as np

from nvmt.tracker import angles_deg
from sim.attitude import _quat_from_rotmat, rotmat
from sim.loaders.broad import load_broad_trial
from sim.metrics import antialias_decimate
from sim.tracker import ecef_to_geodetic

HERE = Path(__file__).resolve().parent
BOOK = HERE.parents[2] / "figures" / "data"


def save(name, head, fmt, *cols):
    np.savetxt(HERE / name, np.column_stack(cols), delimiter=",", header=head, comments="", fmt=fmt)


def car():
    z = np.load(BOOK / "07_comma2k19_can_real.npz")
    save("comma_drive_imu.csv", "t,gx,gy,gz,ax,ay,az", "%.4f,%.5f,%.5f,%.5f,%.4f,%.4f,%.4f", z["imu_t_s"],
         z["imu_gyro_rads"], z["imu_accel_ms2"])
    save("comma_drive_gps.csv", "t,lat,lon,alt,speed,course", "%.4f,%.8f,%.8f,%.3f,%.3f,%.2f", z["gnss_t_s"],
         z["gnss_lat_deg"], z["gnss_lon_deg"], z["gnss_alt_m"], z["gnss_speed_ms"], z["gnss_bearing_deg"])
    k = slice(None, None, 4)                               # about 22 a second are plenty
    save("comma_drive_wheel.csv", "t,speed", "%.4f,%.4f", z["can_t_s"][k], z["can_speed_ms"][k])
    save("comma_drive_steering.csv", "t,angle", "%.4f,%.1f", z["can_steering_t_s"][k],
         z["can_steering_angle_deg"][k])
    k = slice(None, None, 2)
    save("comma_drive_reference.csv", "t,lat,lon,alt", "%.4f,%.8f,%.8f,%.3f", z["pose_t_s"][k],
         *(x for x in ecef_to_geodetic(z["pose_pos_ecef_m"][k])))


def orientation(trial="20_undisturbed_slow_combined_360s"):
    s = load_broad_trial(trial)
    fs, n = s.fs_hz, 4                                     # 286 to 71 samples a second, low-passed first
    t = np.arange(len(s.accel)) / fs
    first = int(np.argmax(s.truth["movement"])) - int(6 * fs)       # six seconds lying still
    keep = slice(first, int(first + 100 * fs))
    g, a = (antialias_decimate(x[keep], fs, fs / n)[0] for x in (s.gyro, s.accel))
    tt = t[keep][::n][:len(g)] - t[first]
    save("broad_turning_imu.csv", "t,gx,gy,gz,ax,ay,az", "%.4f,%.5f,%.5f,%.5f,%.4f,%.4f,%.4f", tt, g, a)
    m = slice(first, int(first + 100 * fs), 12)            # the chip itself gives about 100 a second
    save("broad_turning_mag.csv", "t,mx,my,mz", "%.4f,%.2f,%.2f,%.2f", t[m] - t[first], s.mag[m])
    r = np.arange(first, int(first + 100 * fs), 14)
    q = s.truth["opt_quat_wxyz"][r]
    ok = np.isfinite(q).all(1) & s.truth["movement"][r].astype(bool)
    ned, frd = np.array([[0.0, 1, 0], [1, 0, 0], [0, 0, -1]]), np.diag([1.0, -1, -1])
    ang = np.array([angles_deg(_quat_from_rotmat(ned @ rotmat(x) @ frd)) for x in q[ok]])
    save("broad_turning_reference.csv", "t,roll_deg,pitch_deg,heading_deg", "%.4f,%.2f,%.2f,%.2f",
         t[r][ok] - t[first], ang)


if __name__ == "__main__":
    car()
    orientation()
