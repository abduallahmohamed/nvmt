"""Tests for the real-data loaders added for Ch4 (vehicle vibration) and Ch6
(outdoor loose EKF): the self-contained UBX / NAV-PVT parser, the ULISS GNSS
extension, and the comma2k19 segment loader.

Three tiers, so the suite stays green OFFLINE:
  1. UBX parser -- deterministic unit tests on hand-built synthetic frames (no
     data download; exercises frame scanning, checksum rejection, NAV-PVT decode).
  2. Committed-cache checks -- assert the REAL numbers the loaders produced, read
     back from the small derived caches under book/figures/data/ (offline).
  3. Live-data checks -- re-run the loaders against the raw datasets when present
     (ULISS at $ULISS_ROOT; comma2k19 via Hugging Face); skipped otherwise.
"""
import json
import os
import struct
from pathlib import Path

import numpy as np
import pytest

CODE_DIR = Path(__file__).resolve().parent.parent
FIGDATA = CODE_DIR.parent / "figures" / "data"

from sim.loaders import ubx  # noqa: E402


# ----------------------------------------------------------------------------
# 1. UBX parser -- synthetic frames, fully offline + deterministic
# ----------------------------------------------------------------------------
def _ubx_frame(cls, mid, payload):
    """Wrap a payload in a UBX B5-62 frame with a correct Fletcher checksum."""
    head = struct.pack("<BBH", cls, mid, len(payload))
    body = head + payload
    ck_a = ck_b = 0
    for b in body:
        ck_a = (ck_a + b) & 0xFF
        ck_b = (ck_b + ck_a) & 0xFF
    return b"\xb5\x62" + body + bytes([ck_a, ck_b])


def _nav_pvt_payload(iTOW=100000, fixType=3, numSV=12, lon_deg=-1.6452,
                     lat_deg=47.154, height_m=85.4, hMSL_m=37.3, hAcc_m=1.5,
                     vAcc_m=2.0, velN=0.5, velE=-0.3, velD=0.1, gSpeed=0.6,
                     sAcc_ms=0.2, pdop=1.3, nano=0):
    """Pack a 92-byte NAV-PVT payload from physical values (inverse of the loader)."""
    body = struct.pack(
        ubx._NAV_PVT_FMT,
        iTOW, 2022, 4, 13, 13, 4, 8, 0, 30, nano, fixType, 0, 0, numSV,
        int(round(lon_deg * 1e7)), int(round(lat_deg * 1e7)),
        int(round(height_m * 1e3)), int(round(hMSL_m * 1e3)),
        int(round(hAcc_m * 1e3)), int(round(vAcc_m * 1e3)),
        int(round(velN * 1e3)), int(round(velE * 1e3)), int(round(velD * 1e3)),
        int(round(gSpeed * 1e3)), 0, int(round(sAcc_ms * 1e3)), 0,
        int(round(pdop * 100)))
    return body + b"\x00" * (ubx.NAV_PVT_LEN - len(body))   # pad to 92 bytes


def test_ubx_nav_pvt_roundtrip():
    stream = (_ubx_frame(0x01, 0x07, _nav_pvt_payload(iTOW=100000, lat_deg=47.10,
                                                      hAcc_m=1.5, velN=0.5))
              + _ubx_frame(0x01, 0x07, _nav_pvt_payload(iTOW=101000, lat_deg=47.20,
                                                        hAcc_m=9.0, velN=-2.0)))
    pvt = ubx.parse_nav_pvt(stream)
    assert pvt["lat_deg"].shape == (2,)
    assert np.allclose(pvt["lat_deg"], [47.10, 47.20], atol=1e-6)
    assert np.allclose(pvt["t_gps_s"], [100.0, 101.0], atol=1e-6)
    assert np.allclose(pvt["hacc_m"], [1.5, 9.0], atol=1e-3)
    assert np.allclose(pvt["vel_ned_ms"][:, 0], [0.5, -2.0], atol=1e-3)
    assert list(pvt["fix_type"]) == [3, 3]
    assert pvt["utc0"] == (2022, 4, 13, 13, 4, 8)


def test_ubx_count_and_junk_tolerance():
    # NAV-PVT, a fake RXM-RAWX, NAV-DOP, with random junk bytes interleaved.
    stream = (b"\x00\xb5\x11junk"
              + _ubx_frame(0x01, 0x07, _nav_pvt_payload())
              + b"\xff\xff"
              + _ubx_frame(0x02, 0x15, b"\x00" * 40)     # RXM-RAWX (contents ignored)
              + _ubx_frame(0x01, 0x04, b"\x00" * 18)     # NAV-DOP
              + b"\xb5\x62\x99")                          # truncated frame at the end
    counts = ubx.count_messages(stream)
    assert counts["NAV-PVT"] == 1
    assert counts["RXM-RAWX"] == 1
    assert counts["NAV-DOP"] == 1
    # NAV-PVT still decodes despite the surrounding junk.
    assert ubx.parse_nav_pvt(stream)["lat_deg"].shape == (1,)


def test_ubx_rejects_bad_checksum():
    frame = bytearray(_ubx_frame(0x01, 0x07, _nav_pvt_payload()))
    frame[-1] ^= 0xFF   # corrupt the checksum
    assert ubx.parse_nav_pvt(bytes(frame))["lat_deg"].shape == (0,)
    assert ubx.count_messages(bytes(frame)) == {}


# ----------------------------------------------------------------------------
# 2. Committed-cache checks -- the REAL numbers, offline
# ----------------------------------------------------------------------------
def test_uliss_gnss_cache_real_numbers():
    """The ULISS S1/TEST_01 NAV-PVT cache the parser produced from the real
    gnss.ubx (message mix matches simulation-expert's verified counts)."""
    p = FIGDATA / "06_uliss_gnss_fixes_real.npz"
    if not p.exists():
        pytest.skip("06_uliss_gnss_fixes_real.npz not built (run dataset_groundwork.py)")
    z = np.load(p, allow_pickle=True)
    assert int(z["n_navpvt"]) == 349                    # Sable: 349 NAV-PVT
    assert int(z["rxm_rawx_count"]) == 1746             # Sable: 1746 RXM-RAWX
    counts = json.loads(str(z["message_counts_json"]))
    assert counts["NAV-SAT"] == 350 and counts["NAV-DOP"] == 349
    assert z["lat_deg"].shape == (349,)
    assert 47.0 < z["lat_deg"].mean() < 47.3            # Nantes, France
    assert -1.7 < z["lon_deg"].mean() < -1.6
    assert set(np.unique(z["fix_type"]).tolist()) <= {0, 2, 3}
    assert (z["fix_type"] == 3).sum() > 300             # mostly 3D
    assert 1.0 < np.percentile(z["hacc_m"], 50) < 2.0   # p50 hAcc ~1.3 m
    assert z["vel_ned_ms"].shape == (349, 3)
    assert np.all(z["hacc_m"] >= 0) and np.all(z["sacc_ms"] >= 0)


def test_comma2k19_cache_real_numbers():
    """The comma2k19 highway-segment cache (real vehicle vibration + GNSS + pose)."""
    p = FIGDATA / "04_comma2k19_vehicle_seg_real.npz"
    if not p.exists():
        pytest.skip("04_comma2k19_vehicle_seg_real.npz not built (run dataset_groundwork.py)")
    z = np.load(p, allow_pickle=True)
    accel = z["imu_accel_ms2"]
    assert accel.ndim == 2 and accel.shape[1] == 3
    anorm = np.linalg.norm(accel, axis=1)
    assert 9.5 < np.median(anorm) < 10.5                # ~1 g
    assert np.std(accel[:, 2]) > 0.1                    # real road vibration present
    assert 90 < float(z["imu_fs_hz"]) < 120             # ~100 Hz ODR
    if "imu_mag_uT" in z.files:                          # microtesla, NOT Tesla
        mnorm = np.linalg.norm(z["imu_mag_uT"], axis=1)
        assert 30.0 < np.median(mnorm) < 90.0
    assert 30 < z["gnss_lat_deg"].mean() < 40           # California I-280
    assert -125 < z["gnss_lon_deg"].mean() < -120
    pose_r = np.linalg.norm(z["pose_pos_ecef_m"], axis=1)
    assert np.all((6.0e6 < pose_r) & (pose_r < 6.6e6))  # ECEF, ~Earth radius


# ----------------------------------------------------------------------------
# 3. Live-data checks -- re-run the loaders on the raw data when present
# ----------------------------------------------------------------------------
def test_uliss_gnss_live_parse():
    root = os.environ.get("ULISS_ROOT")
    if not root or not Path(root).exists():
        pytest.skip("set ULISS_ROOT to the extracted Geoloc_ds022023 dir")
    from sim.loaders import load_uliss_track
    g = load_uliss_track(root, "S1", "TEST_01")["gnss"]
    assert g is not None
    assert g["meta"]["n_navpvt"] == 349
    assert g["message_counts"]["RXM-RAWX"] == 1746
    assert g["t_s"].shape == g["lat_deg"].shape         # IMU-aligned time present


def test_comma2k19_live_loader():
    from sim.schema import DatasetNotFoundError
    from sim.loaders import load_comma2k19_segment
    try:
        seg = load_comma2k19_segment()
    except DatasetNotFoundError:
        pytest.skip("comma2k19 demo parquet not available (offline)")
    imu = seg["imu"]
    assert imu.accel.shape == (len(imu), 3) and imu.gyro.shape == (len(imu), 3)
    assert 9.5 < np.median(np.linalg.norm(imu.accel, axis=1)) < 10.5
    assert 30 < seg["gnss"]["lat_deg"].mean() < 40
    assert seg["pose"]["pos_ecef_m"].shape[1] == 3


# ----------------------------------------------------------------------------
# Mobile-GVIO: the dataset ships NO truth/IMU time alignment, and its seven
# sequences come from four sessions up to 28 days apart -- so both the
# alignment and the crossed-pair guard are load-bearing, not cosmetic.
def test_mobile_gvio_truth_alignment_and_crossed_pair_guard(tmp_path):
    from sim.schema import DatasetNotFoundError
    from sim.loaders import load_mobile_gvio_sequence, mobile_gvio_cache_dir
    import shutil
    cdir = mobile_gvio_cache_dir()
    try:
        d = load_mobile_gvio_sequence("Indoor-2")
    except DatasetNotFoundError:
        pytest.skip("Mobile-GVIO Indoor-2 streams not cached (needs a multi-GB stream)")
    imu, g, tr = d["imu"], d["gnss"], d["truth"]
    assert 80.0 < imu.fs_hz < 130.0
    assert 8.5 < np.median(np.linalg.norm(imu.accel, axis=1)) < 11.5     # SI, ~1 g

    # the GNSS log is far longer than the inertial window; the mask is required
    assert "in_imu_window" in g
    assert 0 < int(g["in_imu_window"].sum()) < g["lat_deg"].size

    if tr is None or "t_imu_s" not in tr:
        pytest.skip("no truth file cached for Indoor-2")
    # raw stamp windows do NOT overlap, so alignment must do real work
    assert tr["align_corr"] > 0.4
    assert tr["peak_sharpness"] > 0.05          # a sharp lock, not a flat maximum
    lo = max(tr["t_imu_s"].min(), imu.t.min())
    hi = min(tr["t_imu_s"].max(), imu.t.max())
    assert hi - lo > 0.5 * (tr["t_s"][-1] - tr["t_s"][0])

    # crossed pair (one sequence's streams + another's truth) must be REFUSED
    gt_other = cdir / "IO-3_ground_truth.txt"
    if not gt_other.exists():
        return
    shutil.copy(cdir / "Indoor-2_streams.npz", tmp_path / "XSEQ_streams.npz")
    shutil.copy(gt_other, tmp_path / "XSEQ_ground_truth.txt")
    from sim.loaders import mobile_gvio as mg
    mg.SEQUENCES["XSEQ"] = ("x.zip", 0.0, 0.0, "test")
    try:
        bad = mg.load_mobile_gvio_sequence("XSEQ", cache_dir=tmp_path)
        assert "align_warning" in bad["truth"]
        assert "t_imu_s" not in bad["truth"]        # alignment withheld
    finally:
        mg.SEQUENCES.pop("XSEQ", None)
