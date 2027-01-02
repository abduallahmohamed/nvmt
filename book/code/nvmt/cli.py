"""The `nvmt` command."""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path


def _outputs(p):
    p.add_argument("-o", "--out", metavar="CSV", help="write the track here")
    p.add_argument("--gpx", metavar="FILE", help="also write a GPX file for map programs")
    p.add_argument("--geojson", metavar="FILE", help="also write GeoJSON")
    p.add_argument("--plot", metavar="PNG", help="also draw the track")
    p.add_argument("--rate", type=float, metavar="HZ", help="rows per second (default: all)")


def build_parser():
    p = argparse.ArgumentParser(prog="nvmt", description="Track a device from its IMU and GPS.",
                                epilog="Start with:  nvmt init setup.yaml   then   nvmt check "
                                       "setup.yaml --imu imu.csv --gps gps.csv")
    p.add_argument("--version", action="store_true", help="print the version")
    s = p.add_subparsers(dest="cmd")
    r = s.add_parser("run", help="track a recording")
    r.add_argument("config", help="setup file (YAML), or the name of a ready setup")
    for k in ("imu", "gps", "mag", "baro", "wheel", "steering", "sat"):
        r.add_argument(f"--{k}", metavar="CSV")
    _outputs(r)
    f = s.add_parser("phone", help="track a recording of the phone app Sensor Logger")
    f.add_argument("recording", help=".zip export, or its unpacked folder")
    f.add_argument("--platform", default="person", choices=("person", "car", "custom"))
    f.add_argument("--config", metavar="YAML", help="settings that replace the ones for phones, "
                   "such as imu: {accel_unit: g}; also the name of a ready setup")
    f.add_argument("--no-check", action="store_true", help="do not stop when the check finds errors")
    _outputs(f)
    c = s.add_parser("check", help="find wrong units, axes, gaps and clocks")
    c.add_argument("config")
    c.add_argument("--imu", required=True, metavar="CSV")
    for x in ("gps", "mag", "baro"):
        c.add_argument(f"--{x}", metavar="CSV")
    k = s.add_parser("calibrate", help="work out sensor settings from a recording")
    k.add_argument("what", choices=("mag", "gyro", "accel"), help="mag: turn it through every "
                   "direction, away from metal; gyro: leave it lying still for minutes; accel: lay it on "
                   "each of its six faces, 2 s each, more poses are better")
    k.add_argument("file", metavar="CSV")
    k.add_argument("--fit", help="mag: sphere or ellipsoid; accel: full or six_position")
    k.add_argument("--time-unit", default="s", choices=("s", "ms", "us", "ns"))
    k.add_argument("--gyro-unit", default="rad/s", choices=("rad/s", "deg/s"))
    k.add_argument("--accel-unit", default="m/s^2", choices=("m/s^2", "g", "mg"))
    i = s.add_parser("init", help="write a commented setup file")
    i.add_argument("path", nargs="?", default="nvmt.yaml")
    i.add_argument("-o", "--out", metavar="YAML", help="the same as the path")
    i.add_argument("--setup", metavar="NAME", help="start from a ready setup (see: nvmt setups)")
    s.add_parser("setups", help="list the ready setups and what they were tested on")
    o = s.add_parser("options", help="list every choice the book compares, and what it found")
    o.add_argument("--chapter", type=int, metavar="N", help="one printed chapter only")
    s.add_parser("platforms", help="list what each platform assumes")
    s.add_parser("flags", help="explain every status, return value and flag")
    s.add_parser("formats", help="axis convention, and the columns of every file")
    return p


def _write(track, a):
    for path, fn in ((a.out, track.to_csv), (a.gpx, track.to_gpx), (a.geojson, track.to_geojson),
                     (a.plot, track.plot)):
        if path:
            print("wrote", fn(path))
    print(track.summary())
    return 0 if track.located.any() or track.status[-1] == "orienting" else 1


def _matrix(m):
    return "[" + ", ".join("[" + ", ".join("%.6f" % x for x in row) + "]" for row in m) + "]"


def _go(a):
    import nvmt
    if a.cmd in ("setups", "options", "platforms", "flags", "formats"):
        from . import options, platforms, reference
        from .setups import table
        print({"setups": table, "options": lambda: options.describe(a.chapter), "flags": reference.flags,
               "platforms": platforms.table, "formats": reference.formats}[a.cmd]())
        return 0
    if a.cmd == "run":
        files = {k: getattr(a, k) for k in ("imu", "gps", "mag", "baro", "wheel", "steering", "sat")}
        return _write(nvmt.run(a.config, output_hz=a.rate, **files), a)
    if a.cmd == "phone":
        rec = nvmt.load_sensor_logger(a.recording)
        for n in rec.pop("notes"):
            print("note:", n)
        cfg = {"platform": a.platform, "imu": {"preset": "phone"}, "gps": {}}
        if "baro" in rec:
            cfg["baro"] = {}
        if "mag" in rec:
            cfg["mag"] = {}
            cfg["stages"] = {"mag_calibration": "online"}
        if a.config:
            from .config import Config, merge
            cfg = merge(cfg, Config.load(a.config).data)
        report = nvmt.check(cfg, rec["imu"], rec.get("gps"), mag=rec.get("mag"), baro=rec.get("baro"))
        print(report)
        if not report.ok and not a.no_check:
            print("Stopped. Put the settings named above into a YAML file and add --config that.yaml, or add "
                  "--no-check to run anyway.")
            return 1
        return _write(nvmt.run(cfg, output_hz=a.rate, **rec), a)
    if a.cmd == "check":
        report = nvmt.check(a.config, a.imu, a.gps, mag=a.mag, baro=a.baro)
        print(report)
        return 0 if report.ok else 1
    if a.cmd == "calibrate":
        from .calibrate import calibrate_accel, calibrate_gyro, calibrate_mag
        if a.what == "accel":
            d = nvmt.read_sensor("imu", a.file, {"time_unit": a.time_unit})
            c = calibrate_accel(d["t"], d["accel"], d["gyro"], nvmt.IMU(
                gyro_unit=a.gyro_unit, accel_unit=a.accel_unit), fit=a.fit or "full")
            print(f"# {c['poses']} still poses, fit {c['fit']}, left over {c['residual_mg']:.2f} milli-g\nimu:\n"
                  f"  accel_unit: {a.accel_unit}\n  accel_offset: [{', '.join('%.6f' % x for x in c['accel_offset'])}]\n"
                  f"  accel_matrix: {_matrix(c['accel_matrix'])}")
        elif a.what == "mag":
            c = calibrate_mag(nvmt.read_sensor("mag", a.file)["xyz"], fit=a.fit or "sphere")
            print(f"# field {c['field']:.1f}, roundness error {c['residual_percent']:.1f}%, coverage "
                  f"{c['coverage']:.3f}\nmag:\n  hard_iron: [{', '.join('%.3f' % x for x in c['hard_iron'])}]")
            if "soft_iron" in c:
                print(f"  soft_iron: {_matrix(c['soft_iron'])}")
            if c["residual_percent"] > 5:
                print("# WARNING: not round. There was metal nearby, or the sensor needs a soft_iron "
                      "matrix too: try --fit ellipsoid.")
        else:
            from .files import ALIASES, _TIME_UNIT, read_table
            t = read_table(a.file)
            names = [g for g in ALIASES["gyro"] if all(x in t for x in g)]
            time = [n for n in ALIASES["time"] if n in t]
            if not names or not time:
                raise nvmt.DataError(f"{a.file} needs columns t, gx, gy, gz. It has: {', '.join(t)}.")
            import numpy as np
            c = calibrate_gyro(t[time[0]] * _TIME_UNIT[a.time_unit], np.stack([t[x] for x in names[0]], 1),
                               nvmt.IMU(gyro_unit=a.gyro_unit))
            big = max(abs(x) for x in c["gyro_bias_dps"])
            print(f"# offset per axis, deg/s: {', '.join('%.4f' % x for x in c['gyro_bias_dps'])} "
                  f"(the tracker estimates this at a still start)\nimu:\n"
                  f"  gyro_unit: {a.gyro_unit}\n  gyro_noise: "
                  f"{c['gyro_noise']:.6g}   # deg/s per sqrt(Hz)\n  gyro_bias: {max(2 * big, 0.05):.3f}"
                  "       # deg/s, twice the largest offset seen")
        return 0
    if a.cmd == "init":
        from .config import TEMPLATE
        path = Path(a.out or a.path)
        if path.exists():
            print(f"{path} already exists; not touched.")
            return 1
        text = TEMPLATE
        if a.setup:
            nvmt.Config.setup(a.setup)                    # a clear error for an unknown name
            text = next(x.path for x in nvmt.setups() if x.name == a.setup).read_text(encoding="utf-8")
        path.write_text(text, encoding="utf-8")
        gps = "" if a.setup and "gps" not in nvmt.Config.setup(a.setup).data else " --gps gps.csv"
        print(f"wrote {path}. Edit it, then: nvmt check {path} --imu imu.csv{gps}")
        return 0
    raise AssertionError(a.cmd)


def main(argv=None) -> int:
    p = build_parser()
    a = p.parse_args(argv)
    if a.version:
        from . import __version__
        print(__version__)
        return 0
    if a.cmd is None:
        p.print_help()
        return 2
    from .errors import DataWarning, NvmtError
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("always", DataWarning)
            plain = warnings.showwarning
            warnings.showwarning = lambda m, c, *rest: (
                print(f"nvmt: note: {m}", file=sys.stderr) if issubclass(c, DataWarning) else plain(m, c, *rest))
            return _go(a)
    except NvmtError as e:
        print(f"nvmt: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
