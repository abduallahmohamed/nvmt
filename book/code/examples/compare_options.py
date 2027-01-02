"""One recording, several methods side by side, next to what the book found.

    python examples/compare_options.py

Only the sample files are needed. The book's own numbers come from more recordings, so they
are shown for the order of things, not to be matched digit by digit."""
import warnings

import numpy as np

import nvmt
from common import (SETUP, attitude_errors, drive_errors, errors, load, load_drive, load_turning, p50_p90, take)


def optional(package):
    try:
        __import__(package)
        return True
    except ImportError:
        return False


def rms(e):
    return float(np.sqrt(np.mean(e ** 2)))


print("1. ATTITUDE FILTERS (Chapter 4), one BROAD recording, compass offset known. RMS error, deg")
print("   Book: the mean over 13 undisturbed recordings, heading / tilt\n")
BOOK = {"madgwick": "2.12 / 2.25", "mahony": "18.52 / 7.96", "mekf": "2.52 / 2.40", "vqf": "0.92 / 0.50"}
imu, mag, ref = load_turning()
print(f"   {'':<12}{'9 axes: heading / tilt':>24}{'6 axes: heading / tilt':>26}{'book, 9 axes':>16}")
for kind in ("madgwick", "mahony", "mekf", "vqf"):
    if kind == "vqf" and not optional("vqf"):
        print("   vqf         skipped: pip install vqf")
        continue
    cell = []
    for setup, m, stage in (("orientation_9axis", mag, {"mag_calibration": "fixed"}), ("orientation_6axis", None, {})):
        tr = nvmt.run(nvmt.Config.setup(setup, stages={**stage, "attitude": kind}), imu=imu, mag=m)
        h, tilt = attitude_errors(tr, ref)
        cell.append(f"{rms(h):.2f} / {rms(tilt):.2f}")
    print(f"   {kind:<12}{cell[0]:>24}{cell[1]:>26}{BOOK[kind]:>16}")

print("\n2. MOTION MODELS (Chapter 7) and the IMU filter, one real drive. P50 / P90, m\n")
f, ref = load_drive()
cut = take(f["gps"], (f["gps"]["t"] < 20) | (f["gps"]["t"] > 30))
print(f"   {'':<34}{'GPS at 10 Hz':>16}{'10 s without GPS':>20}")
for kind in ("cv", "ca", "singer", "ct", "imm", "bicycle", "IMU + GPS"):
    more, cfg = {}, {"stages": {"fusion": "position_only", "motion_model": kind}}
    if kind == "bicycle":
        cfg.update(wheel={}, steering={})
        more = dict(wheel=f["wheel"], steering=f["steering"])
    if kind == "IMU + GPS":
        cfg, more = {}, dict(imu=f["imu"])
    c = nvmt.Config.setup("car_gps", **cfg)
    a, b = (nvmt.run(c, gps=g, output_hz=20, **more) for g in (f["gps"], cut))
    name = {"bicycle": "bicycle, wheels and steering"}.get(kind, kind)
    print(f"   {name:<34}{p50_p90(drive_errors(a, ref)):>16}{p50_p90(drive_errors(b, ref, 20, 30)):>20}")
print("   Book: fed the same state, the plain models land within centimetres of each other on foot;\n"
      "   the measured wheel speed is worth more than any of them.")

print("\n3. LATE GPS (Chapter 11), one real walk, every fix 1 s late. P50 / P90, m\n")
imu, gps, ref = load("uliss_walk2")
walking = ref[:, 0] >= 45.0
base = nvmt.run(SETUP, imu=imu, gps=gps)
print(f"   {'on time':<34}{p50_p90(errors(base, ref)[walking])}")
late = {**gps, "arrival": gps["t"] + 1.0}
for rule in ("rewind", "ignore_delay", "drop"):
    tr = nvmt.run({**SETUP, "stages": {"late_data": rule}}, imu=imu, gps=late)
    if not tr.located.any() or tr.status[-1] == "coasting":
        print(f"   {rule:<34}   no track to speak of: every fix is late")
    else:
        print(f"   {rule:<34}{p50_p90(errors(tr, ref, align_on=base)[walking])}")
print("   Book (3 s history, another delay pattern): rewinding ends exactly where on-time data would; only\n"
      "   the median route error improved over ignoring the delay, not the tail.")

print("\n4. CARRYING A 30 s GPS GAP (Chapters 8 and 10), the same walk. P50 / P90, m\n")
cut = take(gps, (gps["t"] < 120) | (gps["t"] > 150))
inside = (ref[:, 0] >= 120) & (ref[:, 0] <= 150)
ways = [("IMU, no aid", {"gap_aid": "none"}), ("hold_speed (default on foot)", {"gap_aid": "hold_speed"}), ("learned", {"gap_aid": "learned"}),
        ("fixed_lag smoother, looks ahead", {"smoother": "fixed_lag"})]
for name, stages in ways:
    if name == "learned" and not optional("torch"):
        print('   learned     skipped: pip install "nvmt[learned]"')
        continue
    short = (imu["t"] > 60) & (imu["t"] < 170)              # the smoother is slow: 110 s are enough
    g = take(cut, (cut["t"] > 60) & (cut["t"] < 170))
    tr = nvmt.run({**SETUP, "stages": stages, "tuning": {"smoother_lag_s": 5.0}}, imu=take(imu, short), gps=g)
    e = errors(tr, ref, align_on=base)[inside]
    print(f"   {name:<34}{p50_p90(e)}")
print("   Book: holding the speed had the lower median over the outages it tried.")

print("\n5. FORECAST 1 s AND 5 s AHEAD (Chapter 9), median error on the same walk, m. Book: three walks\n")
BOOK = {"cv": "0.33 / 1.70", "singer": "0.34 / 1.75", "learned": "0.44 / 2.88"}
from nvmt.files import feed                                                      # noqa: E402

for kind in ("hold", "cv", "ca", "singer", "ct", "learned"):
    if kind == "learned" and not optional("torch"):
        print("   learned     skipped: needs PyTorch")
        continue
    tracker, miss, said = nvmt.Config({**SETUP, "stages": {"forecast": kind}}).tracker(), {1: [], 5: []}, [50.0]

    def each(x):
        t = x.state.time
        if t - said[0] >= 3.0 and t < 250:
            said[0] = t
            p, now = x.predict([1.0, 5.0]), x.state.position_ned[:2]
            for h, q in zip((1, 5), p.position_ned):
                true = [np.interp(t + h, base.time, base.position_ned[:, i]) - np.interp(
                    t, base.time, base.position_ned[:, i]) for i in (0, 1)]
                miss[h].append(np.linalg.norm(q - now - true))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        feed(tracker, {"imu": imu, "gps": gps}, each)
    print(f"   {kind:<12}{np.median(miss[1]):6.2f} / {np.median(miss[5]):.2f}      book {BOOK.get(kind, '-')}")
print("\nAll choices, with what the book found:  nvmt options")
