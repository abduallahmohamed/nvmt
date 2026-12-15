"""Files in, files out: CSV, YAML, the command line, and the phone app's export."""
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import pytest
import yaml

import nvmt
from nvmt.cli import main
from nvmt.config import TEMPLATE
from nvmt_data import CODE, PERSON, WALKS, rows, walk

EX = CODE / "examples"
IMU, GPS = (EX / "data" / f"uliss_walk2_{k}.csv" for k in ("imu", "gps"))


@pytest.fixture(scope="module")
def track():
    return nvmt.run(EX / "uliss_walk.yaml", imu=IMU, gps=GPS)


def test_sample_files_are_small_and_are_the_real_walk():
    assert sum(p.stat().st_size for p in (EX / "data").iterdir()) < 3e6
    _, imu, gps = walk(WALKS[1])
    d, g = nvmt.read_sensor("imu", IMU), nvmt.read_sensor("gps", GPS)
    n = len(d["t"])
    assert np.abs(d["accel"] - imu["accel"][:n]).max() < 1e-4
    assert np.abs(d["gyro"] - imu["gyro"][:n]).max() < 1e-5
    assert np.abs(g["lat"] - gps["lat"][:len(g["t"])]).max() < 1e-8
    assert "Etalab" in (EX / "data" / "SOURCE.txt").read_text()


def test_track_files(track, tmp_path):
    a = np.genfromtxt(track.to_csv(tmp_path / "t.csv"), delimiter=",", names=True, dtype=None,
                      encoding="utf-8")
    assert len(a) == len(track) and a["lat_deg"][-1] == pytest.approx(track.lat[-1], abs=1e-7)
    assert np.isnan(a["lat_deg"][0]) and a["status"][0] == "aligning"
    g = ET.parse(track.to_gpx(tmp_path / "t.gpx")).getroot()
    pts = g.findall(".//{*}trkpt")
    assert 200 < len(pts) < 300 and float(pts[-1].get("lon")) == pytest.approx(track.lon[-1], abs=1e-4)
    line = json.loads(Path(track.to_geojson(tmp_path / "t.json")).read_text())["geometry"]["coordinates"]
    assert line[0][0] == pytest.approx(-1.6308, abs=1e-3) and len(line) == len(pts)
    assert Path(track.plot(tmp_path / "t.png")).stat().st_size > 10_000
    assert "tracking" in track.summary()


def test_gpx_has_times_only_for_real_dates(tmp_path):
    d, g = nvmt.read_sensor("imu", IMU), nvmt.read_sensor("gps", GPS)
    d, g = rows(d, d["t"] < 10), {k: v[g["t"] < 10] for k, v in g.items() if v is not None}
    tr = nvmt.run(PERSON, imu={**d, "t": d["t"] + 1.7e9}, gps={**g, "t": g["t"] + 1.7e9})
    assert "<time>2023-11-14T22:13" in Path(tr.to_gpx(tmp_path / "a.gpx")).read_text()
    assert "<time>" not in Path(nvmt.run(PERSON, imu=d, gps=g).to_gpx(tmp_path / "b.gpx")).read_text()


def test_own_column_names_and_units(tmp_path):
    d = rows(nvmt.read_sensor("imu", IMU), slice(0, 500))
    np.savetxt(tmp_path / "i.csv", np.c_[d["t"] * 1e3, np.degrees(d["gyro"]), d["accel"] / 9.80665],
               delimiter=",", header="stamp,wx,wy,wz,a1,a2,a3", comments="")
    cfg = {**PERSON, "files": {"imu": {"time": "stamp", "time_unit": "ms", "accel": ["a1", "a2", "a3"]}}}
    cfg["imu"] = {**cfg["imu"], "gyro_unit": "deg/s", "accel_unit": "g"}
    a = nvmt.run(cfg, imu=tmp_path / "i.csv")
    b = nvmt.run(PERSON, imu=d)
    assert np.allclose(a.pitch_deg[-1], b.pitch_deg[-1], atol=1e-6)
    assert not a.located.any()
    with pytest.raises(nvmt.DataError, match="no column for time.*files.imu"):
        nvmt.run(PERSON, imu=tmp_path / "i.csv")


@pytest.mark.parametrize("text,says", [
    ("1,2,3\n4,5,6\n", "no header"), ("", "empty"), ("t,gx\n1\n", "has 1 columns"),
    ("t,gx,gy,gz,ax,ay,az\n", "no data")])
def test_broken_csv(tmp_path, text, says):
    p = tmp_path / "x.csv"
    p.write_text(text)
    with pytest.raises(nvmt.DataError, match=says):
        nvmt.read_sensor("imu", p)


@pytest.mark.parametrize("cfg,says", [
    ({"platfrom": "person"}, "platform"), ({"imu": {"gyro_nose": 1}}, "gyro_noise"),
    ({"imu": {"axes": "XYZ"}}, "FRD"), ({"imu": {"gyro_unit": "rpm"}}, "deg/s"),
    ({"imu": {"axes": [[1, 0, 0], [0, 1, 0], [0, 0, -1]]}}, "mirror"),
    ({"imu": {"preset": "toaster"}}, "industrial"), ({"gps": {"position_std_m": -1}}, "above zero"),
    ({"tuning": {"gate": 3}}, "gate_chi2"), ({"platform": "boat"}, "custom"),
    ({"stages": {"gap_aid": "magic"}}, "hold_speed"),
    ({"platform": "car", "gps": {}, "stages": {"gap_aid": "learned"}}, "person"),
    ({"wheel": {}}, "car"), ({"mag": {"hard_iron": [1, 2]}}, "three numbers"),
    ({"gps": {"lever_arm_m": 3}}, "three numbers")])
def test_wrong_settings_name_the_fix(cfg, says):
    with pytest.raises(nvmt.ConfigError, match=says):
        nvmt.Config(cfg).tracker()


def test_a_file_without_its_section_is_not_ignored():
    with pytest.raises(nvmt.ConfigError, match="no 'gps:' section"):
        nvmt.run({"imu": {"axes": "FLU"}}, imu=IMU, gps=GPS)


def test_template_is_valid_also_with_every_comment_opened():
    nvmt.Config(yaml.safe_load(TEMPLATE)).tracker()
    lines = []
    for line in TEMPLATE.splitlines():
        body = line.lstrip()
        if body.startswith("# ") and ":" in body.split("#")[1] and not body[2].isupper():
            line = line.replace("# ", "", 1)
        lines.append(line)
    d = yaml.safe_load("\n".join(x for x in lines if not x.lstrip().startswith("#")))
    assert {"mag", "baro", "wheel", "stages", "tuning", "files"} <= set(d)
    d["platform"] = "person"
    d.pop("wheel")
    nvmt.Config(d).tracker()


# -- command line --------------------------------------------------------------------------
def test_command_line(tmp_path, capsys):
    cfg = str(EX / "uliss_walk.yaml")
    out = tmp_path / "o.csv"
    assert main(["run", cfg, "--imu", str(IMU), "--gps", str(GPS), "-o", str(out), "--gpx",
                 str(tmp_path / "o.gpx"), "--rate", "5"]) == 0
    assert 1200 < len(out.read_text().splitlines()) < 1400
    assert main(["check", cfg, "--imu", str(IMU), "--gps", str(GPS)]) == 0
    assert "gravity is 9.81" in capsys.readouterr().out
    new = tmp_path / "n.yaml"
    assert main(["init", str(new)]) == 0 and main(["init", str(new)]) == 1
    nvmt.Config.load(new)
    assert main(["run", str(tmp_path / "none.yaml"), "--imu", str(IMU)]) == 1
    assert "nvmt init" in capsys.readouterr().err
    assert main([]) == 2


def test_calibrate_command(tmp_path, capsys):
    rng = np.random.default_rng(0)
    u = rng.normal(size=(2000, 3))
    m = 48 * u / np.linalg.norm(u, axis=1)[:, None] + [20, -35, 5] + rng.normal(0, 0.3, (2000, 3))
    np.savetxt(tmp_path / "m.csv", np.c_[np.arange(2000) / 50, m], delimiter=",", header="t,mx,my,mz",
               comments="")
    assert main(["calibrate", "mag", str(tmp_path / "m.csv")]) == 0
    iron = yaml.safe_load(capsys.readouterr().out)["mag"]["hard_iron"]
    assert np.allclose(iron, [20, -35, 5], atol=0.1)
    flat = m[np.abs(m[:, 2] - 5) < 2]
    np.savetxt(tmp_path / "f.csv", np.c_[np.arange(len(flat)) / 50, flat], delimiter=",",
               header="t,mx,my,mz", comments="")
    assert main(["calibrate", "mag", str(tmp_path / "f.csv")]) == 1
    assert "turned enough" in capsys.readouterr().err
    g = np.radians(0.01 * np.sqrt(100) * rng.normal(size=(60000, 3)) + [0.5, -0.1, 0.2])
    np.savetxt(tmp_path / "g.csv", np.c_[np.arange(60000) / 100, g], delimiter=",", header="t,gx,gy,gz",
               comments="")
    assert main(["calibrate", "gyro", str(tmp_path / "g.csv")]) == 0
    d = yaml.safe_load(capsys.readouterr().out)["imu"]
    assert d["gyro_noise"] == pytest.approx(0.01, rel=0.2) and d["gyro_bias"] == pytest.approx(1.0, rel=0.02)


# -- Sensor Logger ---------------------------------------------------------------------------
def phone_files(ios=False, standard=False, total=False):
    """An export built to the app's documentation from the real walk: phone axes, ns times,
    gravity apart from acceleration, opposite acceleration sign on iOS."""
    _, imu, gps = walk(WALKS[1])
    imu, gps = rows(imu, imu["t"] < 90), rows(gps, gps["t"] < 90)
    to_phone = lambda x: np.stack([-x[:, 1], x[:, 0], x[:, 2]], 1)               # noqa: E731
    acc, gyr = to_phone(imu["accel"]), to_phone(imu["gyro"])
    sign = -1.0 if ios and not standard else 1.0
    grav = np.tile(acc.mean(0), (len(acc), 1))
    ns = lambda t: [1700000000 * 10**9 + int(round(x * 1e9)) for x in t]          # noqa: E731

    def table(t, cols):
        # columns in a deliberately odd order: the loader must go by name
        head = [*cols, "seconds_elapsed", "time"]
        body = [",".join([*(repr(float(c[i])) for c in cols.values()), repr(float(t[i])), str(k)])
                for i, k in enumerate(ns(t))]
        return ",".join(head) + "\n" + "\n".join(body) + "\n"

    xyz = lambda a: {"z": a[:, 2], "y": a[:, 1], "x": a[:, 0]}                    # noqa: E731
    f = {"Gyroscope.csv": table(imu["t"], xyz(gyr)),
         "Metadata.csv": "version,device name,platform,standardisation\n3,X,"
                         f"{'ios' if ios else 'android'},{str(standard).lower()}\n"}
    if total:
        f["TotalAcceleration.csv"] = table(imu["t"], xyz(acc))
    else:
        f["Accelerometer.csv"] = table(imu["t"], xyz(sign * (acc - grav)))
        f["Gravity.csv"] = table(imu["t"], xyz(sign * grav))
    v = gps["vel_ned"]
    sp, br = np.hypot(v[:, 0], v[:, 1]), np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360
    slow = sp < 0.3
    f["Location.csv"] = table(gps["t"], {
        "bearingAccuracy": 0 * sp, "speedAccuracy": gps["speed_acc"], "verticalAccuracy": gps["v_acc"],
        "horizontalAccuracy": gps["h_acc"], "speed": np.where(slow, -1.0, sp),
        "bearing": np.where(slow, -1.0, br), "altitude": gps["alt"], "longitude": gps["lon"],
        "latitude": gps["lat"]})
    f["Barometer.csv"] = table(gps["t"], {"relativeAltitude": 0 * sp, "pressure": 1013 + 0 * sp})
    return f


@pytest.mark.parametrize("kw", [{}, {"ios": True}, {"ios": True, "standard": True}, {"total": True}],
                         ids=["android", "ios", "ios standardised", "total acceleration"])
def test_phone_recording(tmp_path, kw):
    p = tmp_path / "walk.zip"
    with zipfile.ZipFile(p, "w") as z:
        for k, v in phone_files(**kw).items():
            z.writestr("2026-01-01/" + k, v)
    rec = nvmt.load_sensor_logger(p)
    _, imu, gps = walk(WALKS[1])
    n = len(rec["imu"]["t"])
    si = nvmt.IMU.preset("phone")
    assert np.abs(si.accel_si(rec["imu"]["accel"]) - imu["accel"][:n] * [1, -1, -1]).max() < 1e-5
    assert rec["imu"]["t"][0] == 1.7e9 and np.isnan(rec["gps"]["speed"][0])
    assert rec["baro"]["value"][0] == 1013
    rec.pop("notes")
    tr = nvmt.run({"imu": {"preset": "phone"}, "gps": {}, "baro": {}}, imu=rec["imu"], gps=rec["gps"],
                  baro=rec["baro"])
    ref = nvmt.run(PERSON, imu=rows(imu, imu["t"] < 90), gps=rows(gps, gps["t"] < 90))
    assert np.linalg.norm((tr.position_ned - ref.position_ned)[-1][:2]) < 1.0


def test_phone_folder_missing_parts_and_cli(tmp_path, capsys):
    d = tmp_path / "rec"
    d.mkdir()
    f = phone_files()
    f.pop("Barometer.csv"), f.pop("Metadata.csv")
    for k, v in f.items():
        (d / k).write_text(v)
    rec = nvmt.load_sensor_logger(d)
    assert "baro" not in rec and any("assumed Android" in n for n in rec["notes"])
    assert main(["phone", str(d), "-o", str(tmp_path / "t.csv")]) == 0
    (d / "Gravity.csv").unlink()
    with pytest.raises(nvmt.DataError, match="Gravity.csv"):
        nvmt.load_sensor_logger(d)
    (d / "Gyroscope.csv").unlink()
    assert main(["phone", str(d)]) == 1
    assert "gyroscope on" in capsys.readouterr().err


def test_wrong_phone_sign_is_caught_by_check():
    """What the loader guards against: an iOS file read as Android."""
    _, imu, gps = walk(WALKS[1])
    r = nvmt.check(PERSON, {**imu, "accel": -imu["accel"]}, gps)
    assert "gravity direction" in r.names("warning")


def test_phone_settings_can_be_corrected_from_a_file(tmp_path, capsys):
    """What the check advises must be possible: here the app wrote g instead of m/s^2."""
    d = tmp_path / "rec"
    d.mkdir()
    f = phone_files(total=True)
    head, *body = f["TotalAcceleration.csv"].splitlines()
    n = head.split(",").index("seconds_elapsed")
    f["TotalAcceleration.csv"] = "\n".join([head] + [",".join(
        [repr(float(c) / 9.80665) for c in x.split(",")[:n]] + x.split(",")[n:]) for x in body]) + "\n"
    for k, v in f.items():
        (d / k).write_text(v)
    assert main(["phone", str(d)]) == 1
    out = capsys.readouterr().out
    assert "imu.accel_unit: g" in out and "--config" in out
    (tmp_path / "fix.yaml").write_text("imu: {accel_unit: g}\n")
    assert main(["phone", str(d), "--config", str(tmp_path / "fix.yaml")]) == 0


def test_a_stray_comma_in_metadata_does_not_hide_the_phone_type(tmp_path):
    d = tmp_path / "rec"
    d.mkdir()
    for k, v in phone_files(ios=True).items():
        (d / k).write_text(v.replace("3,X,", "3,Anna's, old iPhone,") if k == "Metadata.csv" else v)
    rec = nvmt.load_sensor_logger(d)
    assert any("iOS" in n for n in rec["notes"])
    assert nvmt.IMU.preset("phone").accel_si(rec["imu"]["accel"]).mean(0)[2] < -8


# -- calibration fits against the book's scripts -----------------------------------------------
def book_script(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, CODE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_fits_are_the_books(tmp_path, capsys):
    from types import SimpleNamespace

    from nvmt.calibrate import _size_fit
    rng = np.random.default_rng(2)
    u = rng.normal(size=(1500, 3))
    u /= np.linalg.norm(u, axis=1)[:, None]
    m = 48 * u @ np.array([[1.1, 0.04, 0], [0.04, 0.95, 0.02], [0, 0.02, 1.0]]) + [20, -10, 5] + rng.normal(
        0, 0.3, u.shape)
    mine = nvmt.calibrate_mag(m, fit="ellipsoid")
    ref = book_script("01_mag_calibration").ellipsoid_fit(m, mine["field"])
    assert np.allclose(mine["hard_iron"], ref["b_hat"], atol=2e-3)
    assert np.allclose(mine["soft_iron"], ref["C_hat"], atol=2e-4)
    A = book_script("01_accel_calibration")
    g = 9.80665
    poses = np.array([(0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0), (1, 1, 1), (-1, 1, 1),
                      (1, -1, 1), (1, 1, -1)], float)
    poses /= np.linalg.norm(poses, axis=1)[:, None]
    S = np.array([[1.02, 0, 0], [0.01, 0.99, 0], [-0.008, 0.012, 1.01]])
    n = 300
    a = np.repeat(g * poses @ S.T + [0.2, -0.1, 0.3], n, axis=0) + rng.normal(0, 0.01, (10 * n, 3))
    sample = SimpleNamespace(accel=a, pose_id=np.repeat(np.arange(10), n))
    b0, s0 = A.six_position_closed_form(sample)
    six = nvmt.calibrate_accel(np.arange(len(a)) / 100, a, fit="six_position")
    assert np.allclose(six["accel_offset"], b0, atol=2e-3) and np.allclose(
        np.diag(six["accel_matrix"]), 1 / (1 + s0), atol=2e-4)
    ref = A.full_lsq_fit(sample, b0, s0)
    cells = [[(0, 0)], [(1, 0)], [(1, 1)], [(2, 0)], [(2, 1)], [(2, 2)]]
    C, b, _ = _size_fit(a.reshape(10, n, 3).mean(1), g, np.diag(1 / (1 + s0)), b0, cells)
    assert np.allclose(C, ref["C_hat"], atol=1e-5) and np.allclose(b, ref["b_hat"], atol=1e-4)
    # and through the command line into a setup that corrects the sensor
    np.savetxt(tmp_path / "a.csv", np.c_[np.arange(len(a)) / 100, 0 * a, a], delimiter=",",
               header="t,gx,gy,gz,ax,ay,az", comments="")
    assert main(["calibrate", "accel", str(tmp_path / "a.csv")]) == 0
    imu = nvmt.Config(yaml.safe_load(capsys.readouterr().out)).imu
    size = np.linalg.norm(imu.accel_si(a), axis=1)
    assert abs(size.mean() - g) < 0.005 < abs(np.linalg.norm(a, axis=1).mean() - g)
    with pytest.raises(nvmt.DataError, match="six faces"):
        nvmt.calibrate_accel(np.arange(n) / 100, a[:n])
