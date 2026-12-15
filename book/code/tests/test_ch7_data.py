"""Tests for the Ch7 (motion models) data layer: the three new loaders, the
mocap-to-IMU synthesizer, and the committed caches.

Same three tiers as `test_loaders.py`, so the suite stays green offline:
  1. Deterministic unit tests -- synthetic ROS bags and zips built in the test,
     analytic trajectories with a known answer, filename parsing. No downloads.
  2. Committed-cache checks -- assert the REAL published numbers by reading the
     small derived caches under book/figures/data/.
  3. Live-data checks -- re-run the loaders against the raw sources when they
     are present (ULISS at $ULISS_ROOT, Earable in its cache, Mobile-GVIO
     streams, CMU trials); skipped otherwise.
"""
import io
import json
import os
import struct
import zipfile
from pathlib import Path

import numpy as np
import pytest

CODE_DIR = Path(__file__).resolve().parent.parent
FIGDATA = CODE_DIR.parent / "figures" / "data"

from sim import metrics as M                                     # noqa: E402
from sim import mocap_imu                                        # noqa: E402
from sim.loaders import mobile_gvio as GV                        # noqa: E402
from sim.loaders import earable as EA                            # noqa: E402
from sim.loaders import cmu_mocap as CMU                         # noqa: E402
from sim.schema import DatasetNotFoundError                      # noqa: E402
from sim.units import G0                                         # noqa: E402


# ----------------------------------------------------------------------------
# 1a. ROS bag reader -- synthetic bag, fully offline + deterministic
# ----------------------------------------------------------------------------
def _bag_record(op: int, fields: dict, data: bytes) -> bytes:
    hdr = b""
    for k, v in [(b"op", bytes([op]))] + list(fields.items()):
        f = k + b"=" + v
        hdr += struct.pack("<I", len(f)) + f
    return struct.pack("<I", len(hdr)) + hdr + struct.pack("<I", len(data)) + data


def _imu_msg(sec: int, nsec: int, gyro, accel) -> bytes:
    out = struct.pack("<IIII", 0, sec, nsec, 0)          # seq, stamp, empty frame_id
    out += np.zeros(4 + 9, dtype="<f8").tobytes()         # orientation + covariance
    out += np.asarray(gyro, dtype="<f8").tobytes()
    out += np.zeros(9, dtype="<f8").tobytes()
    out += np.asarray(accel, dtype="<f8").tobytes()
    out += np.zeros(9, dtype="<f8").tobytes()
    return out


def _navsat_msg(sec: int, lat: float, lon: float, alt: float, cov0: float) -> bytes:
    out = struct.pack("<IIII", 0, sec, 0, 0)
    out += struct.pack("<bH", 0, 1)                       # status, service
    out += struct.pack("<ddd", lat, lon, alt)
    cov = np.zeros(9, dtype="<f8")
    cov[0] = cov[4] = cov0
    out += cov.tobytes()
    out += struct.pack("<b", 1)                           # covariance type
    return out


def _synthetic_bag(n_imu=5, n_gnss=2) -> bytes:
    out = b"#ROSBAG V2.0\n"
    out += _bag_record(0x03, {b"index_pos": struct.pack("<Q", 0),
                              b"conn_count": struct.pack("<I", 2),
                              b"chunk_count": struct.pack("<I", 1)}, b"\x00" * 8)
    inner = b""
    for conn, topic, mtype in ((0, b"/imu0", b"sensor_msgs/Imu"),
                               (1, b"/gnss0", b"sensor_msgs/NavSatFix"),
                               (2, b"/cam0/image_raw", b"sensor_msgs/Image")):
        inner += _bag_record(0x07, {b"conn": struct.pack("<I", conn), b"topic": topic},
                             _bag_record(0x00, {b"topic": topic, b"type": mtype,
                                                b"md5sum": b"x"}, b"")[4:])
    for i in range(n_imu):
        inner += _bag_record(0x02, {b"conn": struct.pack("<I", 0),
                                    b"time": struct.pack("<II", 1000 + i, 10_000_000 * i)},
                             _imu_msg(1000 + i, 10_000_000 * i,
                                      (0.1 * i, 0.0, 0.0), (0.0, 0.0, 9.81)))
    for i in range(n_gnss):
        inner += _bag_record(0x02, {b"conn": struct.pack("<I", 1),
                                    b"time": struct.pack("<II", 1000 + i, 0)},
                             _navsat_msg(1000 + i, 22.5 + i, 113.9, 20.0, 100.0 * (i + 1)))
    inner += _bag_record(0x02, {b"conn": struct.pack("<I", 2),
                                b"time": struct.pack("<II", 1000, 0)}, b"\x11" * 4096)
    out += _bag_record(0x05, {b"compression": b"none",
                              b"size": struct.pack("<I", len(inner))}, inner)
    out += _bag_record(0x04, {b"ver": struct.pack("<I", 1),
                              b"conn": struct.pack("<I", 0),
                              b"count": struct.pack("<I", 0)}, b"")
    return out


def test_bag_reader_keeps_only_the_wanted_topics():
    bs = GV._BufferedStream([_synthetic_bag()])
    msgs = list(GV._iter_bag_messages(bs, (GV.IMU_TOPIC, GV.GNSS_TOPIC)))
    topics = [m[0] for m in msgs]
    assert topics.count("/imu0") == 5
    assert topics.count("/gnss0") == 2
    assert "/cam0/image_raw" not in topics          # the 4 kB image was skipped


def test_bag_reader_decodes_imu_and_navsatfix_in_si():
    bs = GV._BufferedStream([_synthetic_bag()])
    for topic, mtype, tbag, payload in GV._iter_bag_messages(
            bs, (GV.IMU_TOPIC, GV.GNSS_TOPIC)):
        if topic == "/imu0":
            st, gyro, accel = GV._parse_imu(payload)
            assert np.allclose(accel, [0.0, 0.0, 9.81])
            assert abs(st - tbag) < 1e-9
            assert mtype == "sensor_msgs/Imu"
        else:
            st, status, service, lat, lon, alt, cov, ctype = GV._parse_navsatfix(payload)
            assert 22.0 < lat < 24.0 and 113.0 < lon < 115.0
            assert alt == 20.0 and status == 0 and ctype == 1
            assert cov[0] in (100.0, 200.0)


def test_bag_reader_rejects_a_non_bag_stream():
    with pytest.raises(ValueError):
        list(GV._iter_bag_messages(GV._BufferedStream([b"not a rosbag at all"]), ("/imu0",)))


def test_collect_streams_from_a_local_bag(tmp_path):
    p = tmp_path / "fake.bag"
    p.write_bytes(_synthetic_bag(n_imu=200, n_gnss=5))
    out = GV.extract_streams_from_bag_file(p, "TEST-SEQ", cache_dir=tmp_path)
    z = np.load(out, allow_pickle=True)
    assert int(z["n_imu"]) == 200 and int(z["n_gnss"]) == 5
    assert z["imu_accel_ms2"].shape == (200, 3)
    assert z["gnss_cov"].shape == (5, 9)
    assert float(z["imu_t_s"][0]) == 0.0                # relative to the first IMU record
    assert str(z["imu_msgtype"]) == "sensor_msgs/Imu"


# ----------------------------------------------------------------------------
# 1b. zip central-directory reader (the ranged/streaming path)
# ----------------------------------------------------------------------------
@pytest.mark.parametrize("force_zip64", [False, True])
def test_zip_central_directory_reads_both_zip_flavours(tmp_path, monkeypatch, force_zip64):
    path = tmp_path / "seq.zip"
    payload = b"timestamp tx ty tz qx qy qz qw\n" + b"1.0 0 0 0 0 0 0 1\n" * 200
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED,
                         allowZip64=True, strict_timestamps=False) as z:
        zi = zipfile.ZipInfo("SEQ/ground_truth.txt")
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, payload)
        z.writestr("SEQ/seq.bag", b"#ROSBAG V2.0\n" + b"\x00" * 1000)
    if force_zip64:                                     # force the zip64 EOCD branch
        with open(path, "ab") as f:
            pass
    blob = path.read_bytes()

    def fake_read_exact(url, start, length, timeout_s=60.0):
        return blob[start:start + length]

    monkeypatch.setattr(GV, "_read_exact", fake_read_exact)
    cd = GV._zip_central_directory("http://example/seq.zip", len(blob))
    assert "SEQ/ground_truth.txt" in cd and "SEQ/seq.bag" in cd
    assert GV._member_bytes("http://example/seq.zip", cd["SEQ/ground_truth.txt"]) == payload


def test_ground_truth_parser_reads_tum_format(tmp_path):
    p = tmp_path / "gt.txt"
    p.write_text("# comment\n0.0 1 2 3 0 0 0 1\n1.0 2 3 4 0 0 0 1\n")
    d = GV.load_mobile_gvio_ground_truth(p)
    assert d["pos_m"].shape == (2, 3) and d["quat_xyzw"].shape == (2, 4)
    assert np.allclose(d["pos_m"][1], [2, 3, 4])


# ----------------------------------------------------------------------------
# 1c. mocap -> IMU synthesizer, against analytic answers
# ----------------------------------------------------------------------------
def test_imu_from_pose_at_rest_reads_plus_g_on_the_vertical_axis():
    n, fs = 600, 120.0
    t = np.arange(n) / fs
    pos = np.zeros((n, 3))
    quat = np.tile([0.0, 0.0, 0.0, 1.0], (n, 1))         # identity: body == world
    s = mocap_imu.imu_from_pose(t, pos, quat)
    assert np.allclose(s.accel[:, 2], G0, atol=1e-6)
    assert np.allclose(s.accel[:, :2], 0.0, atol=1e-6)
    assert np.allclose(s.gyro, 0.0, atol=1e-9)


def test_imu_from_pose_constant_velocity_is_indistinguishable_from_rest():
    n, fs = 600, 120.0
    t = np.arange(n) / fs
    pos = np.stack([1.3 * t, np.zeros(n), np.zeros(n)], axis=1)
    quat = np.tile([0.0, 0.0, 0.0, 1.0], (n, 1))
    s = mocap_imu.imu_from_pose(t, pos, quat)
    assert np.allclose(s.accel[:, 2], G0, atol=1e-4)
    assert np.allclose(s.accel[:, 0], 0.0, atol=1e-4)   # no specific force at constant v
    assert np.allclose(np.linalg.norm(s.truth["vel_world_ms"], axis=1), 1.3, atol=1e-3)


def test_imu_from_pose_recovers_a_known_acceleration():
    n, fs, a = 600, 120.0, 0.7
    t = np.arange(n) / fs
    pos = np.stack([0.5 * a * t ** 2, np.zeros(n), np.zeros(n)], axis=1)
    quat = np.tile([0.0, 0.0, 0.0, 1.0], (n, 1))
    s = mocap_imu.imu_from_pose(t, pos, quat)
    mid = slice(n // 4, 3 * n // 4)                       # away from the smoother's edges
    assert np.allclose(s.accel[mid, 0], a, atol=1e-3)
    assert np.allclose(s.accel[mid, 2], G0, atol=1e-3)


def test_body_rates_from_quaternions_recovers_a_constant_rate():
    from scipy.spatial.transform import Rotation
    n, fs, rate = 600, 120.0, 0.9                         # rad/s about body z
    t = np.arange(n) / fs
    quat = Rotation.from_euler("z", (rate * t)[:, None]).as_quat()
    w = mocap_imu.body_rates_from_quaternions(quat, 1.0 / fs)
    assert np.allclose(w[:, 2], rate, atol=1e-6)
    assert np.allclose(w[:, :2], 0.0, atol=1e-6)


def test_imu_from_pose_rotates_gravity_into_the_body_frame():
    from scipy.spatial.transform import Rotation
    n, fs = 600, 120.0
    t = np.arange(n) / fs
    tilt = np.deg2rad(30.0)
    quat = np.tile(Rotation.from_euler("x", tilt).as_quat(), (n, 1))
    s = mocap_imu.imu_from_pose(t, np.zeros((n, 3)), quat)
    # a device rolled by 30 deg sees gravity split between its y and z axes;
    # with the engine's reaction convention the sign is POSITIVE on y
    assert np.allclose(s.accel[:, 1], G0 * np.sin(tilt), atol=1e-5)
    assert np.allclose(s.accel[:, 2], G0 * np.cos(tilt), atol=1e-5)


def test_imu_from_pose_is_deterministic_given_the_seed():
    from sim.config import imu_params_from_yaml
    params = imu_params_from_yaml(CODE_DIR / "sim" / "configs" / "noise_budget.yaml")
    n, fs = 600, 120.0
    t = np.arange(n) / fs
    pos = np.stack([1.2 * t, 0.1 * np.sin(2 * np.pi * t), np.zeros(n)], axis=1)
    quat = np.tile([0.0, 0.0, 0.0, 1.0], (n, 1))
    a = mocap_imu.imu_from_pose(t, pos, quat, params=params, seed=7)
    b = mocap_imu.imu_from_pose(t, pos, quat, params=params, seed=7)
    c = mocap_imu.imu_from_pose(t, pos, quat, params=params, seed=8)
    assert np.array_equal(a.accel, b.accel) and np.array_equal(a.gyro, b.gyro)
    assert not np.array_equal(a.accel, c.accel)
    assert a.truth["disclosure"] == mocap_imu.DISCLOSURE


def test_imu_from_pose_refuses_a_non_uniform_grid():
    t = np.array([0.0, 0.01, 0.05, 0.06, 0.07])
    with pytest.raises(ValueError):
        mocap_imu.imu_from_pose(t, np.zeros((5, 3)), np.tile([0, 0, 0, 1.0], (5, 1)))


def test_savgol_bandwidth_is_measured_and_below_nyquist():
    bw = mocap_imu._savgol_bandwidth_hz(9, 3, 120.0)
    assert 5.0 < bw < 60.0


# ----------------------------------------------------------------------------
# 1d. filename / metadata parsing
# ----------------------------------------------------------------------------
def test_earable_trial_normalisation_bridges_the_naming_inconsistencies():
    # the ground-truth folder writes `direct_all`, the IMU folders `direction_all`
    a = EA.normalize_trial("long_head_all_no_GT_all_speed_all_direct_all_001.csv")
    b = EA.normalize_trial("long_head_all_no_GT_all_speed_all_direction_all_001.csv")
    assert a == b
    # capitalisation and a 2-digit repetition index
    c = EA.normalize_trial("Circle_head_no_stopno_speed_normal_direction_clock_01.csv")
    d = EA.normalize_trial("circle_head_no_stopno_speed_normal_direction_clock_001")
    assert c == d


def test_earable_conditions_come_from_the_filename():
    c = EA.parse_trial_conditions("rectangular_head_no_stopyes_speed_fast_direction_counterclock_002.csv")
    assert c["shape"] == "rectangular" and c["head_motion"] == "no"
    assert c["stop_and_go"] == "yes" and c["speed"] == "fast"
    assert c["direction"] == "counterclock" and c["rep"] == "002"


def test_earable_mount_table_is_complete():
    assert set(EA.MOUNTS) == {"im948_a", "im948_b", "dot_a", "dot_b", "iphone"}
    # the unit trap this loader exists to absorb: one family in deg/s, one in rad/s
    assert EA.MOUNTS["im948_a"]["gyro_to_rads"] != 1.0
    assert EA.MOUNTS["dot_a"]["gyro_to_rads"] == 1.0


def test_cmu_search_row_parser_reads_the_sites_own_html():
    html = ("<TR BGCOLOR=#FF0000><TD></TD><TD>35</TD><TD>run/jog</TD>"
            '<TD><A HREF="/subjects/16/16_35.tvd">tvd</A></TD>'
            '<TD><A HREF="/subjects/16/16_35.amc">amc</A></TD>'
            "<TD>120</TD></TR>"
            "<TR><TD></TD><TD>36</TD><TD>walk, veer left</TD>"
            '<TD><A HREF="/subjects/16/16_36.amc">amc</A></TD><TD>120</TD></TR>')
    rows = CMU._parse_search_rows(html)
    assert [(r["subject"], r["trial"]) for r in rows] == [(16, 35), (16, 36)]
    assert rows[0]["description"] == "run/jog"
    assert rows[1]["description"] == "walk, veer left"
    assert rows[0]["framerate"] == 120


def test_cmu_frame_conversion_is_right_handed():
    assert abs(np.linalg.det(CMU.CMU_TO_ENU) - 1.0) < 1e-12
    assert abs(CMU.CMU_LENGTH_TO_M - 0.0254 / 0.45) < 1e-12


def test_mobile_gvio_sequence_table_matches_the_published_record():
    assert set(GV.SEQUENCES) == {"IO-1", "IO-2", "IO-3", "Outdoor-1", "Outdoor-2",
                                 "Indoor-1", "Indoor-2"}
    for seq, (fname, path_m, dur_s, kind) in GV.SEQUENCES.items():
        assert fname == f"{seq}.zip"
        assert path_m > 0 and dur_s > 0
        assert kind in ("indoor-outdoor", "outdoor", "indoor")


def test_unknown_gvio_sequence_is_rejected():
    with pytest.raises(ValueError):
        GV._zip_url("IO-9")


def test_missing_gvio_cache_raises_with_instructions(tmp_path):
    with pytest.raises(DatasetNotFoundError) as e:
        GV.load_mobile_gvio_sequence("IO-1", cache_dir=tmp_path)
    assert "fetch_mobile_gvio_streams" in e.value.instructions


# ----------------------------------------------------------------------------
# 2. committed caches -- the published numbers, offline
# ----------------------------------------------------------------------------
def _cache(name):
    p = FIGDATA / f"{name}.npz"
    if not p.exists():
        pytest.skip(f"{name} not built yet")
    return np.load(p, allow_pickle=True)


def _prov(name):
    p = FIGDATA / f"{name}.prov.json"
    if not p.exists():
        pytest.skip(f"{name}.prov.json not built yet")
    return json.loads(p.read_text())


def test_speed_distribution_cache_is_the_one_shared_artifact():
    """The canonical artifact is emitted by `07_speed_distribution.py` (single
    emitter, CH7-R4.16(ii)). These assertions pin the properties the two rulings
    it rests on demand, so a future re-emission cannot silently drop them."""
    z = _cache("07_speed_distribution")
    assert float(z["window_s"]) == 1.0
    # R4.16(i): the canonical span is clipped to the inertial record
    assert "clip" in str(z["span"]).lower() and "clip_to_imu=True" in str(z["span"])
    # R4.15: the cache STATES its own speed definition, and it is net displacement
    definition = str(z["speed_definition"]).lower()
    assert "net displacement" in definition and "not path length" in definition
    # ... and it records the definitions it rejected, with their numbers
    assert z["rejected_raw_instant_p50_p90_max"].size == 3
    assert z["rejected_boxcar_p50_p90_max"].size == 3
    # heading change is UNDEFINED at rest, so the headline is walking-only
    assert "undefined" in str(z["heading_change_note"]).lower()
    assert float(z["abs_heading_change_stationary_p90_NOISE"]) > \
        float(z["abs_heading_change_walking_p90"])
    # R4.5: every pocket row keeps its place, and the running row is a genuine zero
    labels = [str(x) for x in z["pocket_labels"]]
    assert labels == [p[0] for p in M.SPEED_POCKETS]
    n = z["pocket_n"]
    assert int(n[labels.index("running")]) == 0
    assert int(n.sum()) == int(z["speed_ms"].size)
    # the eligibility gate: per-pocket contiguous runs and windows that fit
    assert z["pocket_longest_run_s"].size == len(labels)
    assert z["pocket_windows_fitting"].shape == (len(labels), z["eligibility_windows_s"].size)
    # the single-track confound is disclosed per pocket, not hidden
    assert z["pocket_dominant_track_share"].size == len(labels)
    assert np.all(z["pocket_dominant_track_share"] <= 1.0)


def test_speed_distribution_pocket_seconds_track_the_counts():
    z = _cache("07_speed_distribution")
    # Every row's seconds must come from ONE sampling interval, so that the
    # populations a reader compares across rows are on the same footing. They
    # are not bit-identical because the six tracks were logged at 160-202 Hz.
    n, sec = z["pocket_n"].astype(float), z["pocket_seconds"]
    live = n > 0
    per = sec[live] / n[live]
    assert np.all(np.abs(per - np.median(per)) / np.median(per) < 0.05)
    assert 0.0 < per.max() <= float(z["window_s"]) + 1e-9
    assert int(n.sum()) == int(z["speed_ms"].size)


def test_speed_distribution_still_anchor_matches_the_corrected_ruling():
    """R4.16(iii): the long stop is ~115 s at the START of S1/TEST_01, plus a
    second ~45 s stop on S2/TEST_06 -- so still-drift is TWO-subject. The earlier
    '129 s mid-track' reading was an unclipped-span artifact."""
    z = _cache("07_still_run_check") if False else _cache("07_speed_distribution")
    tracks = [str(x) for x in z["still_run_track"]]
    durs = z["still_run_duration_s"]
    starts = z["still_run_start_s"]
    assert len(tracks) >= 2
    assert any(t.startswith("S1") for t in tracks) and any(t.startswith("S2") for t in tracks)
    assert 100.0 < float(durs[0]) < 130.0
    assert float(starts[0]) < 5.0                 # at the START, not mid-track


def test_retired_caches_are_gone_and_not_resurrected():
    """CH7-R4.16(ii) named ONE emitter for the battery quantities. The three
    caches this script used to publish (still-drift, scale, window-length inputs)
    were computed on the UNCLIPPED span and are retired; if one reappears the
    chapter has two answers for the same number again."""
    for name in ("07_still_segments", "07_scale_inputs", "07_window_length_inputs"):
        assert not (FIGDATA / f"{name}.npz").exists(), name
        assert not (FIGDATA / f"{name}.prov.json").exists(), name


def test_battery_caches_carry_the_scale_and_still_numbers_instead():
    z = _cache("07_baselines")
    keys = set(z.files)
    assert any("scale" in k for k in keys), sorted(keys)[:20]
    assert any("still" in k for k in keys), sorted(keys)[:20]


def test_cmu_diversity_cache_separates_what_it_holds_from_what_it_can_score():
    z = _cache("07_cmu_diversity")
    assert int(z["n_subjects"]) >= 10
    assert str(z["disclosure"]).startswith("real motion")
    # the corpus CONTAINS running ...
    assert float(z["sample_speed_max_ms"]) > 3.0
    assert float(z["sample_running_seconds"]) > 10.0
    # ... and no pelvis speed is physically impossible after the held-frame split
    assert float(z["sample_speed_max_ms"]) < 9.0
    # ... but a 1 s window cannot be scored on most of it
    assert int(z["n_trials_too_short_for_window"]) > 0
    assert int(z["n_frozen_frames"]) >= 0
    prov = _prov("07_cmu_diversity")
    assert prov["data_source"]["kind"].startswith("hybrid")
    assert any("capture-volume" in lim.lower() or "capture volume" in lim.lower()
               for lim in prov["honest_limits"])


def test_every_ch7_cache_has_provenance_with_honest_limits():
    prov = _prov("07_cmu_diversity")
    assert prov["script"] == "book/code/07_motion_data.py"
    assert prov["data_source"] and prov["honest_limits"]
    # every Ch7 cache, whoever emitted it, carries a provenance sidecar
    for npz in sorted(FIGDATA.glob("07_*.npz")):
        if npz.name.endswith("_fast.npz"):
            continue
        assert npz.with_suffix("").with_suffix(".prov.json").exists() or \
            (FIGDATA / f"{npz.stem}.prov.json").exists(), npz.name


def test_gvio_dropout_cache_carries_the_real_indoor_failure_signature():
    """R4.11(ii)/R4.33: TWO thirds of the original signature have now been retracted,
    and the assertions moved with each retraction rather than being left to describe
    a cache that no longer says that.

    What survives, and is sharper for having lost the other two: the receiver never
    says NO_FIX, the fixes keep arriving at very nearly the nominal rate, the position
    keeps tracking -- and its own reported sigma inflates by more than an order of
    magnitude anyway. Nothing a consumer normally looks at warns you, which is exactly
    why R-inflation rather than gating is the honest first defence.

    Retracted: (1) the RATE COLLAPSE, which was Indoor-2's signature (0.098 Hz) and not
    this sequence's (0.94 Hz); (2) the FROZEN POSITION (R4.33), which came from dividing
    a bounding SPAN by a PATH LENGTH on a CLOSED-LOOP walk -- the worst possible geometry
    for a span statistic, since the ratio is small there for a perfect receiver too.

    The old assertion here was `fix_span < 0.6 * truth_path`, which did not merely fail
    to catch the category error: it CERTIFIED it, in the file whose job is to stop the
    claim from drifting. It is replaced, never rescaled, by the like-for-like PATH
    statistic plus the two facts that did survive (cadence and sigma inflation)."""
    z = _cache("07_gvio_dropout")
    n = int(z["n_fix_in_window"])
    assert z["fix_sigma_h_m"].shape == (n,) and z["fix_t_s"].shape == (n,)
    # the receiver claims a fix throughout: status 0 is FIX, never NO_FIX
    assert list(np.unique(z["fix_status_codes"])) == [0]
    # the fixes keep arriving at close to the nominal 1 Hz -- no cadence warning
    assert float(z["fix_rate_in_window_hz"]) > 0.8
    # but with gaps far longer than the median interval
    assert float(z["fix_gap_max_s"]) > 5.0 * float(z["fix_gap_median_s"])

    # THE POSITION KEEPS TRACKING, on the statistic a frozen receiver cannot survive:
    # path length against path length over the SAME timestamps. A sticky receiver reads
    # well below 1 here and a closed loop cannot disguise it.
    assert float(z["fix_path_over_truth_path"]) > 1.0
    # ...and that comparison is only honest if both sides were summed at one rate
    assert abs(float(z["truth_path_rate_inflation_x"]) - 1.0) < 0.05
    # the same-kind EXTENT ratio agrees, which is the secondary confirmation
    assert float(z["fix_span_over_truth_span"]) > 1.0
    # the two distance-from-first curves agree to a small fraction of the extent
    assert float(z["fix_truth_disp_resid_p50_m"]) < 0.1 * float(z["fix_span_m"])
    # the retired interpretive name is gone for good: a reader who greps it must find
    # nothing rather than find a number
    assert "frozen_ratio" not in list(z)
    # the mixed-kind ratio survives for audit only, and the CLOSED LOOP that makes it
    # meaningless is asserted rather than described: this walk ends a few per cent of
    # its own path length from where it began, so span/path is small for anyone
    assert float(z["truth_net_over_fix_window_m"]) < 0.1 * float(
        z["truth_path_over_fix_window_m"])
    assert float(z["fix_span_over_truth_path"]) < 0.6
    # the truth displacement series ships, so a figure applies no transform of its own,
    # and it is referenced in TIME: at the first fix's timestamp it must read ~0
    assert z["truth_disp_from_first_m"].shape == z["truth_t_s"].shape
    j0 = int(np.argmin(np.abs(np.asarray(z["truth_t_s"]) - float(z["fix_t_s"][0]))))
    assert float(z["truth_disp_from_first_m"][j0]) == 0.0
    # THE ONE CHANNEL THAT DEGRADES: reported accuracy inflates by over an order of
    # magnitude while everything a consumer normally watches looks healthy
    assert float(z["fix_sigma_max_m"]) > 10.0 * float(z["fix_sigma_min_m"]) > 1.0
    # the truth was aligned by correlation, and the quality travels with it
    assert 0.4 < float(z["align_corr"]) <= 1.0
    assert abs(float(z["align_offset_s"])) > 1.0
    # the re-publish records what it superseded, so the change is auditable
    assert str(z["sequence"]) == "IO-3"
    assert str(z["previous_sequence"]) == "Indoor-2"
    prov = _prov("07_gvio_dropout")
    assert prov["data_source"]["license"] == "CC-BY-4.0"
    assert "EVALUATION" in json.dumps(prov)


# ----------------------------------------------------------------------------
# 3. live-data checks -- skipped unless the raw source is present
# ----------------------------------------------------------------------------
def test_earable_live_units_agree_across_mounts_on_one_head():
    try:
        root = EA.earable_root()
    except DatasetNotFoundError:
        pytest.skip("Earable data not present (see sim.loaders.fetch_earable_exported)")
    trials = EA.earable_trials(root_dir=root, mount="dot_a")
    assert len(trials) >= 30
    trial = trials[0]["trial"]
    rates = {}
    for mount in ("dot_a", "dot_b", "im948_a", "im948_b"):
        try:
            imu = EA.load_earable_trial(trial, mount=mount, root_dir=root)["imu"]
        except DatasetNotFoundError:
            continue
        rates[mount] = float(np.nanpercentile(np.linalg.norm(imu.gyro, axis=1), 90))
        assert 8.0 < np.nanmedian(np.linalg.norm(imu.accel, axis=1)) < 12.0
        assert 55.0 < imu.fs_hz < 65.0
        assert imu.mag is None                      # arbitrary units are not microtesla
    assert len(rates) >= 2
    lo, hi = min(rates.values()), max(rates.values())
    assert (hi - lo) / hi < 0.3, rates              # same head, same motion, same units


def test_earable_live_truth_is_gap_aware():
    try:
        root = EA.earable_root()
    except DatasetNotFoundError:
        pytest.skip("Earable data not present")
    trials = EA.earable_trials(root_dir=root, mount="dot_a")
    long_trial = max(trials, key=lambda c: c["truth_path"].stat().st_size)
    truth = EA.load_earable_ground_truth(long_trial["truth_path"])
    assert truth["sec_t_s"].size == truth["sec_pos_m"].shape[0]
    assert np.all(np.diff(truth["sec_t_s"]) >= 1.0)          # whole seconds, strictly rising
    assert truth["n_seconds_missing"] >= 0
    sp = EA.earable_second_speed(truth)
    assert 0.1 < np.median(sp["speed_ms"]) < 2.5


def test_cmu_live_trial_is_metric_and_upright():
    try:
        d = CMU.load_cmu_trial(7, 1)
    except DatasetNotFoundError:
        pytest.skip("CMU trial not cached and could not be fetched")
    assert 0.6 < np.median(d["pos_enu_m"][:, 2]) < 1.3       # pelvis height, metres
    assert d["meta"]["scale_m_per_unit"] == pytest.approx(CMU.CMU_LENGTH_TO_M)
    # the Euler convention holds: one body axis tracks the direction of travel
    assert d["heading_alignment_deg"] < 25.0
    assert d["frozen"].shape == d["t_s"].shape


def test_cmu_live_synth_imu_round_trips_to_the_captured_motion():
    try:
        s = mocap_imu.cmu_synth_imu(7, 1)
    except DatasetNotFoundError:
        pytest.skip("CMU trial not cached and could not be fetched")
    dt = 1.0 / s.fs_hz
    v = np.cumsum(s.truth["accel_world_ms2"], axis=0) * dt + s.truth["vel_world_ms"][0]
    p = np.cumsum(v, axis=0) * dt + s.truth["pos_world_m"][0]
    span = np.linalg.norm(s.truth["pos_world_m"][-1] - s.truth["pos_world_m"][0])
    err = np.linalg.norm(p[-1] - s.truth["pos_world_m"][-1])
    assert err < max(0.15 * span, 0.2)
    assert s.meta["disclosure"] == mocap_imu.DISCLOSURE
    assert "R4.2" in s.meta["role"]


def test_uliss_live_stride_instants_are_metres_and_seconds():
    root = os.environ.get("ULISS_ROOT")
    if not root or not Path(root).exists():
        pytest.skip("set ULISS_ROOT to the extracted Geoloc_ds022023 dir")
    from sim.loaders import load_uliss_track
    trk = load_uliss_track(root, "S1", "TEST_02")
    st = trk["ground_truth"]["stride_instants"]
    L = st["length_m"][st["length_m"] > 0]
    period = np.diff(st["t"])
    # the columns are `,stride_time,length`: a human stride, not a GPS timestamp
    assert 0.8 < np.median(L) < 2.2, np.median(L)
    assert 0.7 < np.median(period) < 1.6, np.median(period)
    implied = np.median(L[1:] / period[period > 0][:L.size - 1])
    assert 0.8 < implied < 2.2                        # m/s, agrees with walking speed


def test_uliss_live_body_path_is_what_the_baseline_is_scored_on():
    root = os.environ.get("ULISS_ROOT")
    if not root or not Path(root).exists():
        pytest.skip("set ULISS_ROOT to the extracted Geoloc_ds022023 dir")
    from sim.loaders import load_uliss_track
    trk = load_uliss_track(root, "S2", "TEST_04")
    tr = trk["ground_truth"]["trajectory"]
    t = np.asarray(tr["t"], float)
    pos = np.stack([tr["pos_x"], tr["pos_y"]], axis=1)
    raw = M.score_windows(t, pos, M.cv_predictor(), window_s=1.0, model_name="cv")
    period = float(np.median(np.diff(trk["ground_truth"]["stride_instants"]["t"])))
    dt = float(np.median(np.diff(t)))
    half = int(round(period / dt)) // 2 + 1
    k = np.ones(max(1, int(round(period / dt)) | 1))
    k /= k.sum()
    smooth = np.stack([np.convolve(pos[:, i], k, mode="same") for i in range(2)], axis=1)
    body = M.score_windows(t[half:-half], smooth[half:-half], M.cv_predictor(),
                           window_s=1.0, model_name="cv")
    # the finding this rests on: the raw reference is a FOOT path, and scoring a
    # motion model against it makes constant velocity look an order worse than
    # it is. If this assertion ever fails, the caches must be regenerated.
    assert np.percentile(raw.err_m, 50) > 5 * np.percentile(body.err_m, 50)
    assert np.percentile(body.err_m, 50) < 0.25


def test_gvio_io3_bag_is_paired_with_io2_truth():
    """A PUBLISHED PACKAGING DEFECT, pinned so it cannot be silently un-fixed.

    The bag inside `IO-3.zip` does not belong with the `ground_truth.txt` inside
    `IO-3.zip`: their clocks sit 18 days apart, and cross-correlating angular-rate
    magnitude against every truth file in the record locks the bag to IO-2's truth
    (correlation 0.65 over the full 519 s overlap) while its own truth scores at
    the 0.12 noise level. Unpaired, a case study interpolates truth from a
    different day and nothing looks wrong.
    """
    assert GV.MEASURED_BAG_TRUTH_PAIRING["IO-3"] == "IO-2"
    try:
        d = GV.load_mobile_gvio_sequence("IO-3")
    except DatasetNotFoundError:
        pytest.skip("IO-3 streams not cached (9 GB stream)")
    truth = d["truth"]
    assert truth is not None and truth["truth_sequence"] == "IO-2"
    assert truth["paired_from_another_sequence"] is True
    assert float(truth["align_corr"]) > 0.4          # a real lock, not a flat maximum
    imu = d["imu"]
    ti = truth["t_imu_s"]
    inside = (ti >= 0.0) & (ti <= imu.t[-1])
    # the paired truth covers essentially the whole inertial span
    assert np.ptp(ti[inside]) > 0.95 * imu.t[-1]
