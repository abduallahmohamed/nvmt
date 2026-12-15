"""Run every ready setup on a recording that fits it, and print one table.

    python examples/all_setups.py

Setups without a real recording are tried on simulated ones, and say so."""
import sys
from pathlib import Path

import numpy as np

import nvmt
from common import DATA, attitude_errors, drive_errors, errors, load, load_drive, load_turning, take

XSENS = {"imu": {"preset": "industrial", "axes": "FLU"}}          # the sensor of the sample walks


def real():
    """{setup: (what, run, error in metres or degrees)}"""
    out = {}
    imu, gps, ref = load("uliss_walk2")
    walking = ref[:, 0] >= 45.0
    for name, g, i in (("walk_gps", gps, imu),
                       ("low_power", take(gps, (gps["t"] % 10) < 3), take(imu, np.arange(len(imu["t"])) % 2 == 0))):
        tr = nvmt.run(nvmt.Config.setup(name, **XSENS), imu=i, gps=g)
        out[name] = ("real walk" + (", GPS 3 s in 10, IMU 25 Hz" if name == "low_power" else ""),
                     errors(tr, ref)[walking], "m")
    imu, gps, ref = load("uliss_walk")
    baro = nvmt.read_sensor("baro", DATA / "uliss_walk_baro.csv")
    tr = nvmt.run(nvmt.Config.setup("walk_gps_baro", baro={"unit": "Pa"}, **XSENS), imu=imu, gps=gps, baro=baro)
    out["walk_gps_baro"] = ("real walk, hard, with GPS dropouts", errors(tr, ref)[ref[:, 0] >= 117.0], "m")
    f, ref = load_drive()
    out["car_gps"] = ("real drive", drive_errors(nvmt.run("car_gps", imu=f["imu"], gps=f["gps"]), ref), "m")
    out["car_gps_wheels"] = ("real drive", drive_errors(nvmt.run("car_gps_wheels", imu=f["imu"], gps=f["gps"],
                                                                 wheel=f["wheel"]), ref), "m")
    imu, mag, ref = load_turning()
    tr = nvmt.run("orientation_9axis", imu=imu, mag=mag)
    out["orientation_9axis"] = ("real, block turned by hand: heading",
                                attitude_errors(tr, ref, tr.tracker.hard_iron.settled_at + 1)[0], "deg")
    out["orientation_6axis"] = ("real, block turned by hand: tilt",
                                attitude_errors(nvmt.run("orientation_6axis", imu=imu), ref)[1], "deg")
    return out


def simulated():
    """The starting points, on the simulated platforms of the tests (not in an installed copy)."""
    tests = Path(__file__).resolve().parents[1] / "tests"
    if not (tests / "nvmt_sim.py").exists():
        return {}
    sys.path.insert(0, str(tests))
    import nvmt_sim as S
    out = {}
    for name, make in (("robot_gps_wheels", S.robot), ("drone_gps_baro", S.drone), ("boat_gps", S.boat)):
        d = make(0, mount=np.diag([1.0, -1, -1]))
        files = {k: d[k] for k in ("wheel", "baro") if k in d}
        tr = nvmt.run(name, imu=d["imu"], gps=d["gps"], **files)
        out[name] = ("SIMULATED", S.score(tr, d["truth"], raw=True), "m")
    return out


done = {**real(), **simulated()}
print(f"{'setup':<20}{'tried on':<38}{'P50':>7}{'P90':>7}{'max':>7}")
for s in nvmt.setups():
    if s.name in done:
        what, e, unit = done[s.name]
        print(f"{s.name:<20}{what:<38}{np.median(e):>7.2f}{np.percentile(e, 90):>7.2f}{e.max():>7.1f} {unit}")
    else:
        print(f"{s.name:<20}not tried: the simulator is in the book's repository only")
print("\nWhat each was tested on, in full:  nvmt setups")
