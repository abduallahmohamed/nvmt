"""Tests for `sim.loaders.gsdc` (GSDC-2021 Android raw GNSS + phone IMU).

TWO LAYERS, and the split is deliberate.

The FIRST layer runs anywhere, including CI, on a SYNTHETIC FIXTURE written in
GSDC's own on-disk format by `_write_fixture` at a fixed seed. Nothing is
downloaded and nothing of Google's is redistributed -- which also means the
fixture can carry a geometry whose exact answer is known, so these tests check
the loader against arithmetic rather than against a plausible-looking number.
The fixture deliberately reproduces every trap the real files contain:

  * `derived.csv`'s epoch label is ONE SECOND LATE while `ground_truth.csv` and
    `baseline_locations_train.csv` are on the true grid;
  * QZSS is numbered 2 in `derived.csv` and 194 in the raw log;
  * GLONASS carries an FDMA carrier frequency, so its band is a RANGE;
  * `CodeType` is a letter in a file whose other columns are numbers;
  * one satellite sits below the elevation floor;
  * one epoch has no satellites at all.

The SECOND layer is one smoke test, skipped unless the real subset is on disk.

Fixed seed 20260822 throughout; every random draw is `np.random.default_rng(SEED)`.
"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pytest

CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from sim.loaders import gsdc                                    # noqa: E402
from sim.schema import DatasetNotFoundError                     # noqa: E402

SEED = 20260822
FIX_COLLECTION = "2020-01-02-US-FIX-1"
FIX_PHONE = "PixelFixture"
N_EPOCHS = 60
IMU_HZ = 50.0
CLOCK_BIAS0_M = 1000.0            # receiver clock bias at epoch 0, metres
CLOCK_DRIFT_MS = 0.5              # metres per second
T0_GPS_S = 1283274652.0           # arbitrary but fixed
LAT0, LON0, H0 = 37.0, -122.0, 30.0
SPEED_MS = 25.0                   # due North
# degrees of latitude per 1 s epoch at SPEED_MS (meridian radius at LAT0)
DLAT_PER_EPOCH = 25.0 / 111132.0
LEAP_S = 18                       # what the fixture's clock fields imply

# (constellation, derived svid, signalType, carrier Hz, elevation_target_deg)
FIX_SATS = [
    (1, 5, "GPS_L1", 1575.42e6, 70.0),
    (1, 13, "GPS_L1", 1575.42e6, 45.0),
    (1, 13, "GPS_L5", 1176.45e6, 45.0),
    (3, 24, "GLO_G1", 1602.5625e6, 55.0),      # FDMA channel, not 1575.42
    (6, 7, "GAL_E1", 1575.42e6, 30.0),
    (5, 21, "BDS_B1I", 1561.098e6, 20.0),
    (4, 2, "QZS_J1", 1575.42e6, 62.0),         # raw log calls this svid 194
    (1, 30, "GPS_L1", 1575.42e6, 2.0),         # BELOW the 5 deg floor
    (1, 18, "GPS_L1", 1575.42e6, 38.0),
    (1, 22, "GPS_L1", 1575.42e6, 26.0),
    (6, 11, "GAL_E1", 1575.42e6, 66.0),
    (6, 19, "GAL_E1", 1575.42e6, 15.0),
]
EMPTY_EPOCH = 17                  # this epoch gets no satellites at all
SAT_CLK_BIAS_M = -1234.5
ISRB_BY_CON = {1: 0.0, 3: 1148.797, 4: 12.5, 5: -33.25, 6: 7.75}
IONO_M, TROPO_M = 2.5, 3.75
PR_UNC_M = 3.6
RR_UNC_MS = 0.118
CN0_DBHZ = 34.5

# The device->FRD rotation the fixture's IMU is built with. Recovering it is what
# `test_estimate_device_to_frd_recovers_the_injected_mounting` asserts.
_YAW, _PITCH = math.radians(35.0), math.radians(12.0)


def _fixture_rotation() -> np.ndarray:
    """A fixed, non-trivial device->FRD rotation (yaw then pitch)."""
    cy, sy = math.cos(_YAW), math.sin(_YAW)
    cp, sp = math.cos(_PITCH), math.sin(_PITCH)
    rz = np.array([[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]])
    ry = np.array([[cp, 0.0, sp], [0.0, 1.0, 0.0], [-sp, 0.0, cp]])
    return ry @ rz


# --------------------------------------------------------------------------
# fixture construction
# --------------------------------------------------------------------------
def _receiver_llh(k: int):
    """Receiver at epoch k. Defined in GEODETIC coordinates so that writing
    `ground_truth.csv` and reading it back is an EXACT round trip -- an earlier
    version defined the trajectory in ECEF and inverted it approximately, which
    put a 3.9 m inversion error into every test that compared against truth and
    looked exactly like a loader defect."""
    return LAT0 + k * DLAT_PER_EPOCH, LON0, H0


def _receiver_ecef(k: int) -> np.ndarray:
    return gsdc.llh_to_ecef(*_receiver_llh(k))


def _receiver_vel_ecef(k: int) -> np.ndarray:
    """Central difference of the trajectory: the velocity the Doppler test must
    reproduce, taken from the SAME definition the positions come from."""
    return (_receiver_ecef(k + 1) - _receiver_ecef(k - 1)) / 2.0


def _sat_state(i: int, k: int, rng_dirs):
    """Satellite i at epoch k: placed at the target elevation, moving steadily."""
    _, _, _, _, elev = FIX_SATS[i]
    az = rng_dirs[i]
    rx = _receiver_ecef(0)
    rot = gsdc.ned_rotation(LAT0, LON0)
    e, a = math.radians(elev), math.radians(az)
    los_ned = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), -math.sin(e)])
    pos = rx + rot.T @ (los_ned * 22.0e6)
    vel = rot.T @ np.array([900.0 * math.cos(a), -900.0 * math.sin(a), 400.0])
    return pos + vel * k, vel


def _write_fixture(root: Path, *, with_status: bool = True, with_imu: bool = True,
                   with_bias_columns: bool = True) -> Path:
    """Write a complete GSDC-shaped trace under `root`. Returns `root`."""
    rng = np.random.default_rng(SEED)
    rng_dirs = rng.uniform(0.0, 360.0, size=len(FIX_SATS))
    tdir = root / "train" / FIX_COLLECTION / FIX_PHONE
    (tdir / "supplemental").mkdir(parents=True, exist_ok=True)
    (root / "metadata").mkdir(parents=True, exist_ok=True)
    (root / "metadata" / "constellation_type_mapping.csv").write_text(
        "constellationType,constellationName\n"
        + "".join(f"{k},{v}\n" for k, v in sorted(gsdc.CONSTELLATION_NAMES.items())))

    # --- truth + baseline (the TRUE grid)
    gt = ["collectionName,phoneName,millisSinceGpsEpoch,latDeg,lngDeg,"
          "heightAboveWgs84EllipsoidM,timeSinceFirstFixSeconds,hDop,vDop,speedMps,courseDegree"]
    bl = ["collectionName,phoneName,millisSinceGpsEpoch,latDeg,lngDeg,"
          "heightAboveWgs84EllipsoidM,phone"]
    for k in range(N_EPOCHS):
        lat, lon, h = _receiver_llh(k)
        ms = int(round((T0_GPS_S + k) * 1000))
        gt.append(f"{FIX_COLLECTION},{FIX_PHONE},{ms},{lat:.10f},{lon:.10f},{h:.3f},"
                  f"{k}.0,0.7,1.0,{SPEED_MS:.2f},0.00")
        # baseline is deliberately a few metres off truth: it is a WLS fix, not truth
        bl.append(f"{FIX_COLLECTION},{FIX_PHONE},{ms},{lat + 2e-5:.10f},{lon:.10f},"
                  f"{h + 1.0:.3f},{FIX_COLLECTION}_{FIX_PHONE}")
    (tdir / "ground_truth.csv").write_text("\n".join(gt) + "\n")
    (root / "baseline_locations_train.csv").write_text("\n".join(bl) + "\n")

    # --- derived + raw log, built from ONE geometry so the two agree by construction
    der = ["collectionName,phoneName,millisSinceGpsEpoch,constellationType,svid,"
           "signalType,receivedSvTimeInGpsNanos,xSatPosM,ySatPosM,zSatPosM,xSatVelMps,"
           "ySatVelMps,zSatVelMps,satClkBiasM,satClkDriftMps,rawPrM,rawPrUncM,isrbM,"
           "ionoDelayM,tropoDelayM"]
    raw_rows, status_rows = [], []
    for k in range(N_EPOCHS):
        if k == EMPTY_EPOCH:
            continue
        t_true = T0_GPS_S + k
        clk_m = CLOCK_BIAS0_M + CLOCK_DRIFT_MS * k
        rx = _receiver_ecef(k)
        v_rx = _receiver_vel_ecef(k)
        for i, (con, svid, sig, cf, _elev) in enumerate(FIX_SATS):
            pos, vel = _sat_state(i, k, rng_dirs)
            pos_rx = gsdc.sagnac_rotate(pos[None, :], rx)[0]
            d = pos_rx - rx
            rng_m = float(np.linalg.norm(d))
            u = d / rng_m
            corrected = rng_m + clk_m
            isrb = ISRB_BY_CON[con]
            raw_pr = corrected - SAT_CLK_BIAS_M + isrb + IONO_M + TROPO_M
            recv_ns = int(round((t_true - raw_pr / gsdc.C_LIGHT) * 1e9))
            label_ms = int(round(t_true * 1000)) + 1000        # THE TRAP
            rr = float(u @ (vel - v_rx)) + CLOCK_DRIFT_MS
            der.append(
                f"{FIX_COLLECTION},{FIX_PHONE},{label_ms},{con},{svid},{sig},{recv_ns},"
                f"{pos[0]:.3f},{pos[1]:.3f},{pos[2]:.3f},"
                f"{vel[0]:.3f},{vel[1]:.3f},{vel[2]:.3f},"
                f"{SAT_CLK_BIAS_M:.3f},0.000,{raw_pr:.3f},{PR_UNC_M},{isrb},"
                f"{IONO_M},{TROPO_M}")
            # the raw log's own clock: TimeNanos - FullBiasNanos - BiasNanos == t_true
            time_nanos = 1_000_000_000_000_000
            full_bias = time_nanos - int(round(t_true * 1e9))
            utc_ms = int(round(t_true * 1000)) + gsdc.GPS_UTC_EPOCH_OFFSET_MS - LEAP_S * 1000
            raw_svid = svid + gsdc.QZSS_SVID_OFFSET if con == 4 else svid
            elev_t, azim_t = gsdc.elevation_azimuth_deg(pos_rx[None, :], rx, *_receiver_llh(k)[:2])
            raw_rows.append(
                f"Raw,{utc_ms},{time_nanos},{LEAP_S},100,{full_bias},0.0,10.0,"
                f"1.0,0.5,0,{raw_svid},0.0,16383,{recv_ns},20,{CN0_DBHZ},{rr:.4f},"
                f"{RR_UNC_MS},1,123.456,0.05,{cf},,,,0,,{con},-20.5,{CN0_DBHZ},"
                f"0.0,0.0,0.0,0.0,C,{time_nanos}")
            if with_status:
                status_rows.append(
                    f"Status,{utc_ms},{len(FIX_SATS)},{i},{con},{raw_svid},{cf},"
                    f"{CN0_DBHZ},{azim_t[0]:.1f},{elev_t[0]:.1f},1,1,1")
    (tdir / f"{FIX_PHONE}_derived.csv").write_text("\n".join(der) + "\n")

    header = [
        "# Header Description:",
        "# Version: v2.0.4.2 Platform: 10 Manufacturer: Fixture Model: Pixel Fixture",
        "# Raw,utcTimeMillis,TimeNanos,LeapSecond,TimeUncertaintyNanos,FullBiasNanos,"
        "BiasNanos,BiasUncertaintyNanos,DriftNanosPerSecond,DriftUncertaintyNanosPerSecond,"
        "HardwareClockDiscontinuityCount,Svid,TimeOffsetNanos,State,ReceivedSvTimeNanos,"
        "ReceivedSvTimeUncertaintyNanos,Cn0DbHz,PseudorangeRateMetersPerSecond,"
        "PseudorangeRateUncertaintyMetersPerSecond,AccumulatedDeltaRangeState,"
        "AccumulatedDeltaRangeMeters,AccumulatedDeltaRangeUncertaintyMeters,"
        "CarrierFrequencyHz,CarrierCycles,CarrierPhase,CarrierPhaseUncertainty,"
        "MultipathIndicator,SnrInDb,ConstellationType,AgcDb,BasebandCn0DbHz,"
        "FullInterSignalBiasNanos,FullInterSignalBiasUncertaintyNanos,"
        "SatelliteInterSignalBiasNanos,SatelliteInterSignalBiasUncertaintyNanos,"
        "CodeType,ChipsetElapsedRealtimeNanos",
        "# UncalAccel,utcTimeMillis,elapsedRealtimeNanos,UncalAccelXMps2,UncalAccelYMps2,"
        "UncalAccelZMps2" + (",BiasXMps2,BiasYMps2,BiasZMps2" if with_bias_columns else ""),
        "# UncalGyro,utcTimeMillis,elapsedRealtimeNanos,UncalGyroXRadPerSec,"
        "UncalGyroYRadPerSec,UncalGyroZRadPerSec"
        + (",DriftXRadPerSec,DriftYRadPerSec,DriftZRadPerSec" if with_bias_columns else ""),
        "# UncalMag,utcTimeMillis,elapsedRealtimeNanos,UncalMagXMicroT,UncalMagYMicroT,"
        "UncalMagZMicroT" + (",BiasXMicroT,BiasYMicroT,BiasZMicroT" if with_bias_columns else ""),
        "# Status,UnixTimeMillis,SignalCount,SignalIndex,ConstellationType,Svid,"
        "CarrierFrequencyHz,Cn0DbHz,AzimuthDegrees,ElevationDegrees,UsedInFix,"
        "HasAlmanacData,HasEphemerisData",
    ]
    imu_rows = []
    if with_imu:
        rot = _fixture_rotation()               # device -> FRD
        n = int(N_EPOCHS * IMU_HZ)
        a_bias = np.array([0.01, -0.02, 0.03])
        g_drift = np.array([1e-4, -2e-4, 3e-4])
        m_bias = np.array([5.0, -3.0, 2.0])
        for j in range(n):
            tt = T0_GPS_S + j / IMU_HZ
            # FRD specific force: forward acceleration + gravity on +Down
            a_fwd = 1.5 * math.sin(2.0 * math.pi * j / (IMU_HZ * 40.0))
            f_frd = np.array([a_fwd, 0.0, -9.80665])
            w_frd = np.array([0.0, 0.0, 0.02 * math.cos(2.0 * math.pi * j / (IMU_HZ * 30.0))])
            m_frd = np.array([22.0, 5.0, 42.0])
            f_dev = rot.T @ f_frd
            w_dev = rot.T @ w_frd
            m_dev = rot.T @ m_frd
            utc_ms = int(round(tt * 1000)) + gsdc.GPS_UTC_EPOCH_OFFSET_MS - LEAP_S * 1000
            ern = int(round(tt * 1e9))
            u = f_dev + a_bias
            tail = f",{a_bias[0]},{a_bias[1]},{a_bias[2]}" if with_bias_columns else ""
            imu_rows.append(f"UncalAccel,{utc_ms},{ern},{u[0]:.6f},{u[1]:.6f},{u[2]:.6f}{tail}")
            u = w_dev + g_drift
            tail = f",{g_drift[0]},{g_drift[1]},{g_drift[2]}" if with_bias_columns else ""
            imu_rows.append(f"UncalGyro,{utc_ms},{ern},{u[0]:.8f},{u[1]:.8f},{u[2]:.8f}{tail}")
            u = m_dev + m_bias
            tail = f",{m_bias[0]},{m_bias[1]},{m_bias[2]}" if with_bias_columns else ""
            imu_rows.append(f"UncalMag,{utc_ms},{ern},{u[0]:.4f},{u[1]:.4f},{u[2]:.4f}{tail}")
    (tdir / f"{FIX_PHONE}_GnssLog.txt").write_text(
        "\n".join(header + raw_rows + status_rows + imu_rows) + "\n")

    # a two-sentence NMEA truth file so the 10 Hz path has something to parse
    nmea = []
    for k in range(N_EPOCHS):
        lat, lon, h = _receiver_llh(k)
        hh = 17 * 3600 + 5 * 60 + 13 + k
        hhmmss = f"{int(hh // 3600) % 24:02d}{int((hh % 3600) // 60):02d}{hh % 60:05.2f}"
        la = abs(lat); lo = abs(lon)
        lat_nmea = f"{int(la):02d}{(la - int(la)) * 60:010.7f}"
        lon_nmea = f"{int(lo):03d}{(lo - int(lo)) * 60:010.7f}"
        nmea.append(f"$GPGGA,{hhmmss},{lat_nmea},N,{lon_nmea},W,1,15,1.0,"
                    f"{h + 32.65:.2f},M,-32.65,M,,*00")
        nmea.append(f"$GPRMC,{hhmmss},A,{lat_nmea},N,{lon_nmea},W,"
                    f"{SPEED_MS / 0.514444:.1f},0.0,020120,,,A*00")
    (tdir / "supplemental" / f"SPAN_{FIX_PHONE}_10Hz.nmea").write_text("\n".join(nmea) + "\n")
    return root


@pytest.fixture(scope="module")
def fixture_root(tmp_path_factory):
    return _write_fixture(tmp_path_factory.mktemp("gsdc_fix"))


@pytest.fixture(scope="module")
def fix_trace():
    return gsdc.TraceRef(FIX_COLLECTION, FIX_PHONE)


# --------------------------------------------------------------------------
# provenance constants
# --------------------------------------------------------------------------
def test_license_and_attribution_are_exact_strings():
    """The licence is CC-BY-4.0 and it was read from a STRUCTURED field. Pinned as
    a test because a licence recorded loosely is how a for-sale book ends up
    quoting a dataset it is not cleared to use."""
    assert gsdc.LICENSE == "CC-BY-4.0"
    assert "licenses[0].name" in gsdc.LICENSE_SOURCE
    assert "Attribution 4.0 International (CC BY 4.0)" in gsdc.LICENSE_SOURCE
    assert gsdc.CITE_KEYS == ("gsdc2021", "fu2020androidraw")
    assert "10.33012/2020.17628" in gsdc.ATTRIBUTION
    assert "CC BY 4.0" in gsdc.ATTRIBUTION


def test_the_host_environment_statement_is_quoted_not_paraphrased():
    """GSDC-2021 has no urban-canyon subset and the loader must not imply one."""
    s = gsdc.HOST_ENVIRONMENT_STATEMENT
    assert "highways with open sky" in s
    assert "sparse buildings, overpasses, or trees" in s
    for word in ("canyon", "downtown", "urban"):
        assert word not in s.lower()


def test_subset_file_list_is_four_files_per_trace_plus_the_shared_ones():
    files = gsdc.subset_files()
    assert len(files) == len(gsdc.SHARED_FILES) + 4 * len(gsdc.SUBSET)
    assert len({f for f in files}) == len(files)          # no duplicates
    phones = {t.phone for t in gsdc.SUBSET}
    collections = {t.collection for t in gsdc.SUBSET}
    assert len(phones) >= 3 and len(collections) >= 2      # the dispatch's floor


# --------------------------------------------------------------------------
# the epoch-label trap
# --------------------------------------------------------------------------
def test_implied_epoch_time_recovers_the_truth_grid_and_the_label_does_not(
        fixture_root, fix_trace):
    """The whole point of `epoch_time`. The fixture writes the label one second
    late exactly as the real files do, so this test fails if the loader ever
    starts trusting `millisSinceGpsEpoch`."""
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    der = gsdc.load_gsdc_derived(fixture_root, fix_trace, epoch_time="implied",
                                 join_gnsslog=False)
    # every epoch of the derived table lands on a truth timestamp, to the microsecond
    for t in der["t_gps_s"]:
        assert np.min(np.abs(truth["t_gps_s"] - t)) < 1e-6
    off = der["t_gps_s_label"] - der["t_gps_s_implied"]
    assert np.allclose(off, 1.0, atol=1e-3)


def test_the_label_mode_is_kept_and_is_measurably_worse(fixture_root, fix_trace):
    """NON-VACUITY for the trap: `label` must actually degrade a reconstruction,
    otherwise the test above is checking a distinction with no consequence."""
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    out = {}
    for mode in ("implied", "label"):
        der = gsdc.load_gsdc_derived(fixture_root, fix_trace, epoch_time=mode,
                                     join_gnsslog=False)
        errs = []
        for k in range(int(der["n_epochs"])):
            fix = gsdc.wls_fix(der, k)
            if fix is None:
                continue
            ref = np.stack([np.interp(der["t_gps_s"][k], truth["t_gps_s"],
                                      truth["ecef_m"][:, i]) for i in range(3)])
            errs.append(np.linalg.norm(fix["ecef_m"] - ref))
        out[mode] = float(np.median(errs))
    assert out["implied"] < 0.05          # exact geometry: sub-decimetre
    assert out["label"] > 10.0            # a second of travel at 25 m/s
    assert out["label"] > 100.0 * out["implied"]


def test_epoch_time_and_receiver_ref_reject_unknown_values(fixture_root, fix_trace):
    with pytest.raises(ValueError):
        gsdc.load_gsdc_derived(fixture_root, fix_trace, epoch_time="whatever")
    with pytest.raises(ValueError):
        gsdc.load_gsdc_derived(fixture_root, fix_trace, receiver_ref="whatever")


# --------------------------------------------------------------------------
# the pseudorange correction
# --------------------------------------------------------------------------
def test_corrected_pseudorange_reconstructs_the_injected_geometry(fixture_root, fix_trace):
    """corrected_pr - |sat_rx - truth| must equal the injected receiver clock bias
    EXACTLY (to file rounding), for every satellite of every epoch."""
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    der = gsdc.load_gsdc_derived(fixture_root, fix_trace, join_gnsslog=False)
    ei = der["epoch_index"]
    rx = np.stack([np.interp(der["t_gps_s"], truth["t_gps_s"], truth["ecef_m"][:, i])
                   for i in range(3)], axis=1)
    rng = np.linalg.norm(der["sat_pos_ecef_rx_m"] - rx[ei], axis=1)
    resid = der["corrected_pr_m"] - rng
    expected = CLOCK_BIAS0_M + CLOCK_DRIFT_MS * (der["t_gps_s"][ei] - T0_GPS_S)
    assert np.max(np.abs(resid - expected)) < 0.02       # 1 mm file rounding, x2 legs


def test_isrb_is_not_optional(fixture_root, fix_trace):
    """Dropping `isrbM` must visibly wreck the common-clock residual -- the fixture
    injects a per-constellation bias precisely so this cannot pass vacuously."""
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    der = gsdc.load_gsdc_derived(fixture_root, fix_trace, join_gnsslog=False)
    ei = der["epoch_index"]
    rx = np.stack([np.interp(der["t_gps_s"], truth["t_gps_s"], truth["ecef_m"][:, i])
                   for i in range(3)], axis=1)
    rng = np.linalg.norm(der["sat_pos_ecef_rx_m"] - rx[ei], axis=1)

    def spread(pr):
        out = []
        for k in range(int(der["n_epochs"])):
            m = ei == k
            if m.sum() < 4:
                continue
            r = pr[m] - rng[m]
            out.append(np.abs(r - np.median(r)))
        return float(np.median(np.concatenate(out)))
    with_isrb = spread(der["corrected_pr_m"])
    without = spread(der["corrected_pr_m"] + der["isrb_m"])
    assert with_isrb < 0.02
    # a RATIO, not an absolute floor: the size of the damage depends on how many
    # rows carry a non-zero inter-signal bias, which is a property of the fixture's
    # constellation mix rather than of the loader. On the real trace the same
    # comparison reads 12.65 m with against 219.93 m without.
    assert without > 100.0 * with_isrb


def test_sagnac_rotation_is_applied_and_matters(fixture_root, fix_trace):
    der = gsdc.load_gsdc_derived(fixture_root, fix_trace, join_gnsslog=False)
    d = np.linalg.norm(der["sat_pos_ecef_rx_m"] - der["sat_pos_ecef_tx_m"], axis=1)
    # omega * tau * |sat| is tens of metres at GNSS altitude -- never zero, never huge
    assert d.min() > 1.0 and d.max() < 200.0
    # and the rotation is about the Z axis only
    assert np.allclose(der["sat_pos_ecef_rx_m"][:, 2], der["sat_pos_ecef_tx_m"][:, 2])


def test_receiver_reference_defaults_to_the_baseline_not_to_truth(fixture_root, fix_trace):
    """Truth-free by default: the geometry must be referenced to the competition's
    own WLS solution. The fixture's baseline is offset from truth, so the two
    references give measurably different elevations."""
    a = gsdc.load_gsdc_derived(fixture_root, fix_trace, join_gnsslog=False)
    b = gsdc.load_gsdc_derived(fixture_root, fix_trace, join_gnsslog=False,
                               receiver_ref="truth")
    assert a["meta"]["receiver_reference"] == "baseline"
    assert b["meta"]["receiver_reference"] == "truth"
    assert not np.array_equal(a["ref_ecef_m"], b["ref_ecef_m"])


# --------------------------------------------------------------------------
# geometry
# --------------------------------------------------------------------------
def test_elevation_and_azimuth_match_the_injected_geometry(fixture_root, fix_trace):
    der = gsdc.load_gsdc_derived(fixture_root, fix_trace, receiver_ref="truth",
                                 join_gnsslog=False)
    targets = {(c, s, sig): el for c, s, sig, _cf, el in FIX_SATS}
    for j in range(der["elev_deg"].shape[0]):
        key = (int(der["constellation"][j]), int(der["svid"][j]),
               str(der["signal_type"][j]))
        assert abs(der["elev_deg"][j] - targets[key]) < 0.5
    assert np.all((der["azim_deg"] >= 0.0) & (der["azim_deg"] < 360.0))


def test_ned_rotation_is_orthonormal_and_down_is_down():
    r = gsdc.ned_rotation(LAT0, LON0)
    assert np.max(np.abs(r @ r.T - np.eye(3))) < 1e-12
    up_ecef = gsdc.llh_to_ecef(LAT0, LON0, 1.0) - gsdc.llh_to_ecef(LAT0, LON0, 0.0)
    assert (r @ up_ecef)[2] < -0.99          # a metre of height is a metre of -Down


# --------------------------------------------------------------------------
# the GnssLog join
# --------------------------------------------------------------------------
def test_gnsslog_join_is_complete_including_qzss_and_glonass(fixture_root, fix_trace):
    """The join must find EVERY row. QZSS is renumbered between the two files and
    GLONASS's carrier is FDMA, so a naive key misses both -- and the real data
    missed 3.78 % of rows, all QZSS, before the offset was applied."""
    der = gsdc.load_gsdc_derived(fixture_root, fix_trace)
    assert float(der["gnsslog_join_rate"]) == 1.0
    assert float(der["status_join_rate"]) == 1.0
    qz = der["constellation"] == 4
    assert qz.any() and np.all(np.isfinite(der["cn0_dbhz"][qz]))
    glo = der["constellation"] == 3
    assert glo.any() and np.all(np.isfinite(der["cn0_dbhz"][glo]))
    assert np.allclose(der["cn0_dbhz"], CN0_DBHZ)


def test_range_rate_keeps_androids_sign_convention(fixture_root, fix_trace):
    """THE SIGN GUARD. Android's PseudorangeRateMetersPerSecond is already a RANGE
    rate; the first draft of this loader negated it. The fixture injects
    `u . (v_sat - v_rx) + clock_drift`, so a flipped sign fails here by a factor
    of two in the wrong direction -- and the assertion below is written so that
    negating the loader's output CANNOT pass it."""
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    trace = gsdc.load_gsdc_trace(fixture_root, FIX_COLLECTION, FIX_PHONE, with_imu=False)
    der = trace["derived"]
    ei = der["epoch_index"]
    rx = np.stack([np.interp(der["t_gps_s"], truth["t_gps_s"], truth["ecef_m"][:, i])
                   for i in range(3)], axis=1)
    v_rx = np.stack([_receiver_vel_ecef(k) for k in range(N_EPOCHS)])
    kk = np.round(der["t_gps_s"] - T0_GPS_S).astype(int)[ei]
    d = der["sat_pos_ecef_rx_m"] - rx[ei]
    u = d / np.linalg.norm(d, axis=1)[:, None]
    predicted = np.sum(u * (der["sat_vel_ecef_ms"] - v_rx[kk]), axis=1) + CLOCK_DRIFT_MS
    assert np.max(np.abs(der["range_rate_ms"] - predicted)) < 0.05
    # non-vacuity: the flipped sign must be badly wrong, not merely different
    assert np.max(np.abs(-der["range_rate_ms"] - predicted)) > 100.0


def test_a_trace_without_status_records_still_loads(tmp_path):
    """Every Mi8 trace in the real subset logs NO `Status` records. That must be a
    NaN column, not an exception and not a silently wrong elevation."""
    root = _write_fixture(tmp_path / "nostatus", with_status=False)
    der = gsdc.load_gsdc_derived(root, gsdc.TraceRef(FIX_COLLECTION, FIX_PHONE))
    assert float(der["status_join_rate"]) == 0.0
    assert np.all(np.isnan(der["elev_deg_reported"]))
    assert np.all(np.isfinite(der["elev_deg"]))          # computed geometry survives


def test_string_valued_columns_survive_parsing(fixture_root, fix_trace):
    """`CodeType` is a letter in a file whose other columns are numbers; an early
    version of the parser raised on it."""
    parsed, meta = gsdc._parse_gnsslog(
        gsdc.trace_dir(gsdc.gsdc_root(fixture_root), fix_trace) / f"{FIX_PHONE}_GnssLog.txt",
        ("Raw",))
    assert parsed["Raw"]["CodeType"].dtype.kind in "US"
    assert "Version:" in meta["version"]


# --------------------------------------------------------------------------
# the inertial stream
# --------------------------------------------------------------------------
def test_imu_is_calibrated_aligned_and_says_what_its_zero_is(fixture_root, fix_trace):
    imu = gsdc.load_gsdc_imu(fixture_root, fix_trace)
    assert imu is not None
    assert imu.t[0] == 0.0 and np.all(np.diff(imu.t) > 0)
    assert abs(imu.fs_hz - IMU_HZ) < 0.5
    assert abs(imu.meta["t0_gps_s"] - T0_GPS_S) < 0.002
    assert abs(imu.meta["leap_seconds_implied_s"] - LEAP_S) < 0.002
    # calibrated: the injected bias is removed, so |f| is g plus the forward term
    assert abs(float(np.median(np.linalg.norm(imu.accel, axis=1))) - 9.80665) < 0.6
    assert imu.mag is not None
    assert abs(float(np.median(np.linalg.norm(imu.mag, axis=1)))
               - np.linalg.norm([22.0, 5.0, 42.0])) < 0.5
    assert "ANDROID DEVICE FRAME" in imu.meta["frame"]
    assert "NOT the book's FRD body frame" in imu.meta["frame"]


def test_a_trace_with_no_inertial_stream_returns_none(tmp_path):
    """Two traces in the real subset carry Raw and Status and NO IMU. The loader
    must say so rather than fabricate one."""
    root = _write_fixture(tmp_path / "noimu", with_imu=False)
    assert gsdc.load_gsdc_imu(root, gsdc.TraceRef(FIX_COLLECTION, FIX_PHONE)) is None
    trace = gsdc.load_gsdc_trace(root, FIX_COLLECTION, FIX_PHONE)
    assert trace["imu"] is None and trace["meta"]["has_imu"] is False


def test_a_log_without_bias_columns_loads_and_says_it_is_uncalibrated(tmp_path):
    """The May-2020 traces write UncalAccel with THREE columns and no bias, under
    the SAME GnssLogger version string as the six-column September ones. The header
    is the only authority. Two failure modes are guarded here: raising (which is
    what the first version did) and, worse, silently reporting an uncalibrated
    stream as calibrated."""
    root = _write_fixture(tmp_path / "nobias", with_bias_columns=False)
    tr = gsdc.TraceRef(FIX_COLLECTION, FIX_PHONE)
    imu = gsdc.load_gsdc_imu(root, tr)
    assert imu is not None
    present = imu.meta["bias_columns_present"]
    assert present == {"accel": False, "gyro": False, "mag": False}
    assert imu.meta["accel_bias_reported"] is None
    # and the values are the RAW uncalibrated ones: the injected accel bias survives
    ref = gsdc.load_gsdc_imu(_write_fixture(tmp_path / "withbias"), tr)
    assert ref.meta["bias_columns_present"]["accel"] is True
    delta = np.median(imu.accel - ref.accel[: imu.accel.shape[0]], axis=0)
    assert np.allclose(delta, [0.01, -0.02, 0.03], atol=1e-4)


def test_estimate_device_to_frd_recovers_the_injected_mounting(fixture_root, fix_trace):
    """The fixture builds its IMU through a known yaw-then-pitch rotation; the
    estimator must recover it from the specific force and a reference velocity
    alone."""
    imu = gsdc.load_gsdc_imu(fixture_root, fix_trace)
    t = np.arange(0.0, N_EPOCHS, 1.0)
    # a reference velocity whose longitudinal acceleration matches the fixture's
    speed = np.array([SPEED_MS + 1.5 * (IMU_HZ * 40.0 / (2.0 * math.pi * IMU_HZ))
                      * (1.0 - math.cos(2.0 * math.pi * tt / 40.0)) for tt in t])
    vel = np.stack([speed, np.zeros_like(speed), np.zeros_like(speed)], axis=1)
    est = gsdc.estimate_device_to_frd(imu, t, vel)
    truth_rot = _fixture_rotation()
    ang = np.degrees(np.arccos(np.clip(
        (np.trace(est["R_dev_to_frd"] @ truth_rot.T) - 1.0) / 2.0, -1.0, 1.0)))
    assert ang < 5.0, f"recovered mounting is {ang:.2f} deg from the injected one"
    assert est["corr_forward"] > 0.8
    assert abs(est["gravity_mean_ms2"] - 9.80665) < 0.2


# --------------------------------------------------------------------------
# the Ch9 feed
# --------------------------------------------------------------------------
def test_raw_epochs_feed_the_tight_filters_schema(fixture_root, fix_trace):
    from sim.tight import RawEpoch, SatObs, snapshot_solve
    trace = gsdc.load_gsdc_trace(fixture_root, FIX_COLLECTION, FIX_PHONE, with_imu=False)
    epochs, meta = gsdc.gsdc_raw_epochs(trace)
    assert len(epochs) == N_EPOCHS - 1               # the empty epoch has no rows at all
    assert all(isinstance(e, RawEpoch) for e in epochs)
    assert all(isinstance(s, SatObs) for e in epochs for s in e.sats)
    assert epochs[0].t == 0.0
    # the below-floor satellite is dropped, and the count is published
    assert meta["n_dropped_below_elev_floor"] == N_EPOCHS - 1
    assert all(s.elev_deg >= 5.0 for e in epochs for s in e.sats)
    # sat ids cannot collide across constellations
    ids = {s.sat_id for e in epochs for s in e.sats}
    expected = {c * 1000 + sv for c, sv, _sig, _cf, el in FIX_SATS if el >= 5.0}
    assert ids == expected
    # AND a dual-frequency satellite legitimately appears TWICE in one epoch under
    # ONE sat_id: `sat_id` names a SATELLITE, not a signal. A consumer that keys a
    # dict on it silently discards the second band; `signal_type` is what separates
    # them. Pinned so nobody "fixes" the duplication by dropping a measurement.
    first = epochs[0]
    dupes = [i for i in {s.sat_id for s in first.sats}
             if sum(1 for s in first.sats if s.sat_id == i) > 1]
    assert dupes, "the fixture must exercise the dual-frequency duplicate-id case"
    sn = snapshot_solve(epochs[0])
    assert sn.ok
    truth = trace["truth"]
    origin = gsdc.llh_to_ecef(truth["lat_deg"][0], truth["lon_deg"][0],
                              truth["height_ellipsoid_m"][0])
    rot = gsdc.ned_rotation(truth["lat_deg"][0], truth["lon_deg"][0])
    ref = rot @ (truth["ecef_m"][0] - origin)
    assert np.linalg.norm(sn.pos_ned[:2] - ref[:2]) < 0.5


def test_sigma_scale_is_zero_effect_at_one_and_exact_otherwise(fixture_root, fix_trace):
    """A new parameter defaults to bit-identity with what already shipped."""
    trace = gsdc.load_gsdc_trace(fixture_root, FIX_COLLECTION, FIX_PHONE, with_imu=False)
    a, _ = gsdc.gsdc_raw_epochs(trace)
    b, meta = gsdc.gsdc_raw_epochs(trace, sigma_scale=1.0)
    c, _ = gsdc.gsdc_raw_epochs(trace, sigma_scale=3.5)
    for ea, eb, ec in zip(a, b, c):
        for sa, sb, sc in zip(ea.sats, eb.sats, ec.sats):
            assert sa.pr_std_m == sb.pr_std_m
            assert sc.pr_std_m == pytest.approx(sa.pr_std_m * 3.5)
    assert meta["sigma_scale"] == 1.0


def test_sigma_from_modes_differ_and_reject_nonsense(fixture_root, fix_trace):
    trace = gsdc.load_gsdc_trace(fixture_root, FIX_COLLECTION, FIX_PHONE, with_imu=False)
    rep, _ = gsdc.gsdc_raw_epochs(trace, sigma_from="reported")
    elv, _ = gsdc.gsdc_raw_epochs(trace, sigma_from="elevation")
    con, _ = gsdc.gsdc_raw_epochs(trace, sigma_from="constant")
    s_rep = [s.pr_std_m for e in rep for s in e.sats]
    s_elv = [s.pr_std_m for e in elv for s in e.sats]
    s_con = [s.pr_std_m for e in con for s in e.sats]
    assert len(set(np.round(s_con, 9))) == 1            # constant really is constant
    assert len(set(np.round(s_elv, 6))) > 1             # elevation weighting varies
    assert not np.allclose(s_rep, s_elv)
    with pytest.raises(ValueError):
        gsdc.gsdc_raw_epochs(trace, sigma_from="nope")


def test_wls_fix_recovers_the_injected_position(fixture_root, fix_trace):
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    der = gsdc.load_gsdc_derived(fixture_root, fix_trace, join_gnsslog=False)
    errs, clks = [], []
    for k in range(int(der["n_epochs"])):
        fix = gsdc.wls_fix(der, k)
        if fix is None:
            continue
        ref = np.stack([np.interp(der["t_gps_s"][k], truth["t_gps_s"],
                                  truth["ecef_m"][:, i]) for i in range(3)])
        errs.append(np.linalg.norm(fix["ecef_m"] - ref))
        clks.append(fix["clock_bias_m"][0])
    assert np.max(errs) < 0.1
    expected0 = CLOCK_BIAS0_M
    assert abs(clks[0] - expected0) < 0.1


def test_wls_fix_publishes_a_usable_covariance(fixture_root, fix_trace):
    """A fix without a covariance cannot be consumed as a MEASUREMENT, only as a
    point. The block must be symmetric, positive definite, and the right size for
    the number of clock unknowns actually solved."""
    der = gsdc.load_gsdc_derived(fixture_root, fix_trace, join_gnsslog=False)
    fix = gsdc.wls_fix(der, 0)
    assert fix is not None
    c = fix["cov_ecef_m2"]
    assert c.shape == (3, 3)
    assert np.allclose(c, c.T)
    assert np.all(np.linalg.eigvalsh(c) > 0)
    assert fix["cov_full"].shape == (3 + len(fix["constellations"]),) * 2
    assert fix["dop_trace_m"] > 0
    # the fixture has no measurement noise, so the fix sits well inside its own
    # covariance: a NEES far below the chi-square-3 median rather than far above it
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    ref = np.stack([np.interp(der["t_gps_s"][0], truth["t_gps_s"],
                              truth["ecef_m"][:, i]) for i in range(3)])
    e = fix["ecef_m"] - ref
    assert float(e @ np.linalg.inv(c) @ e) < 6.25       # chi2_3 at 0.90


# --------------------------------------------------------------------------
# truth, baseline, manifest
# --------------------------------------------------------------------------
def test_truth_carries_its_datum_and_its_kind(fixture_root, fix_trace):
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    assert truth["meta"]["height_datum"] == "WGS84 ellipsoid"
    assert "SPAN" in truth["meta"]["kind"] and "lever arm compensated" in truth["meta"]["kind"]
    assert truth["t_gps_s"].shape[0] == N_EPOCHS
    assert np.allclose(np.diff(truth["t_gps_s"]), 1.0)


def test_span_nmea_reconstructs_ellipsoidal_height_from_msl_plus_geoid(
        fixture_root, fix_trace):
    """GGA's altitude is above MEAN SEA LEVEL; the CSV truth is above the
    ELLIPSOID. Adding the geoid separation from the same sentence is the only
    thing that makes the two comparable."""
    nm = gsdc.load_gsdc_span_nmea(fixture_root, fix_trace)
    csv_truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    assert nm is not None
    assert abs(nm["height_ellipsoid_m"][0] - csv_truth["height_ellipsoid_m"][0]) < 0.02
    assert abs(nm["speed_ms"][0] - SPEED_MS) < 0.2
    assert "NOT" in nm["meta"]["time_base"]


def test_baseline_is_present_and_is_not_truth(fixture_root, fix_trace):
    bl = gsdc.load_gsdc_baseline(fixture_root, fix_trace)
    truth = gsdc.load_gsdc_truth(fixture_root, fix_trace)
    assert bl is not None
    d = np.linalg.norm(bl["ecef_m"] - truth["ecef_m"], axis=1)
    assert d.min() > 0.5           # it is a WLS fix, deliberately offset
    assert "WLS" in bl["meta"]["kind"]


def test_manifest_records_size_and_md5_for_every_present_file(fixture_root, fix_trace):
    sub = (fix_trace,)
    path = gsdc.write_manifest(fixture_root, sub)
    man = json.loads(path.read_text())
    assert man["license"] == "CC-BY-4.0"
    assert man["attribution"] == gsdc.ATTRIBUTION
    assert man["subset"] == [fix_trace.key]
    present = [f for f in man["files"] if f.get("present")]
    assert len(present) >= 4
    for f in present:
        assert len(f["md5"]) == 32 and f["bytes"] > 0
    assert man["total_bytes"] == sum(f["bytes"] for f in present)


def test_missing_data_raises_with_fetch_instructions(tmp_path):
    with pytest.raises(DatasetNotFoundError):
        gsdc.load_gsdc_truth(tmp_path / "nothing", gsdc.TraceRef("a", "b"))
    assert "ACCEPT THE COMPETITION RULES" in gsdc.FETCH_INSTRUCTIONS
    assert "KAGGLE_API_TOKEN" in gsdc.FETCH_INSTRUCTIONS


def test_list_traces_reports_only_what_is_on_disk(fixture_root, fix_trace):
    assert gsdc.list_gsdc_traces(fixture_root, (fix_trace,)) == [fix_trace]
    assert gsdc.list_gsdc_traces(fixture_root, gsdc.SUBSET) == []


# --------------------------------------------------------------------------
# the Ch11 data-card registration
# --------------------------------------------------------------------------
_INVENTORY = CODE_DIR.parent / "figures" / "data" / "gsdc_inventory.npz"


@pytest.mark.skipif(not _INVENTORY.exists(), reason="gsdc_inventory.npz not committed")
def test_gsdc_registers_into_the_ch11_dataset_manifest():
    """The dataset must carry a card in the book's own versioning scheme, with a
    content hash over the RAW FILE LIST rather than over the derived cache."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ch11_data_card", CODE_DIR / "ch11" / "11_data_card.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    m = mod.Manifest()
    v, why = mod.gsdc_version(m)
    if v is None:
        pytest.skip(f"raw subset not on disk: {why}")
    assert v.dataset_id == "gsdc-2021-subset"
    assert v.license == "CC-BY-4.0"
    assert v.data_source_kind == "real"
    assert "10.33012/2020.17628" in v.citation
    assert v.n_units >= 3 and v.unit_name == "traces"
    assert len(v.content_hash) == 64
    card = mod.render_card(v, mod.GSDC_LIMITS)
    assert "CC-BY-4.0" in card
    # the limits are the point of the card: each of these is a measured constraint
    for phrase in ("NO URBAN CANYON", "DEVICE-CONFOUNDED", "NOT INERTIAL COVERAGE",
                   "DEVICE FRAME IS NOT THE VEHICLE FRAME"):
        assert phrase in card


@pytest.mark.skipif(not _INVENTORY.exists(), reason="gsdc_inventory.npz not committed")
def test_inventory_cache_carries_span_licence_and_the_confound():
    """R4.18: a cache states its population. And this one has to state the device
    confound, because its own sky keys invite the wrong reading."""
    z = np.load(_INVENTORY, allow_pickle=True)
    assert isinstance(str(z["span"]), str) and len(str(z["span"])) > 80
    assert str(z["license"]) == "CC-BY-4.0"
    assert "highways with open sky" in str(z["environment_statement"])
    how = json.loads(str(z["how_to_read"]))
    assert any("RECEIVER" in k or "RECEIVER" in v for k, v in how.items())
    assert float(z["confound__frac_low_most"]) - float(z["confound__frac_low_least"]) > 0.5
    assert int(z["confound__n_matched_epochs"]) > 500
    # the loader's docstring numbers are cache keys, not remembered ones
    assert float(z["verify__wls_implied_p50_m"]) < float(z["verify__wls_label_p50_m"])
    assert float(z["verify__doppler_sign_corr_as_logged"]) > 0.99
    # the residual decomposition, and the direction of each conclusion
    assert float(z["verify__resid_debiased_m"]) < float(z["verify__resid_perconst_clock_m"])
    assert float(z["verify__per_signal_offset_abs_max_m"]) > 10.0
    assert float(z["verify__pr_sigma_optimism_factor_debiased"]) > 1.0     # code optimistic
    assert float(z["verify__rr_sigma_optimism_factor"]) < 1.0             # Doppler conservative
    # the receiver's formal covariance is over-confident against survey-grade truth
    assert float(z["verify__wls_anees2"]) > 2.0
    assert float(z["verify__wls_nees2_n"]) > 500
    # de-biasing is what makes the elevation trend appear: lowest bin worst, top bin best
    lo = float(z["verify__resid_debiased_elev_5_15_p50_m"])
    hi = float(z["verify__resid_debiased_elev_60_90_p50_m"])
    assert lo > hi
    # and the top bin's EFFECTIVE sample size is published beside it, because it is small
    assert float(z["verify__n_signals_elev_60_90"]) < 10
    # ANEES is a mean, so its robust twins must ship beside it
    for k in ("verify__wls_anees2_trimmed99", "verify__wls_n_gross_outliers_over_100m",
              "verify__wls_nees2_p90"):
        assert k in z.files, k


@pytest.mark.skipif(not _INVENTORY.exists(), reason="gsdc_inventory.npz not committed")
def test_the_matched_epoch_device_comparison_is_published():
    """Ch11's device-population anchor: phones that logged one drive simultaneously,
    scored only on seconds present in all of them. The environment is not controlled
    for, it is identical -- which is the only reason a device-to-device spread from
    this corpus means anything."""
    z = np.load(_INVENTORY, allow_pickle=True)
    fleet = json.loads(str(z["fleet_json"]))
    assert len(fleet) >= 2
    multi = [v for v in fleet.values() if len(v["phones"]) >= 3]
    assert multi, "at least one collection must carry three simultaneous phone models"
    for v in fleet.values():
        assert v["n_matched_epochs"] >= 100
        for cell in v["phones"].values():
            # every cell carries the robust twins, never a bare ANEES
            for k in ("err_p50_m", "err_p95_m", "nees2_p50", "anees2",
                      "anees2_trimmed99", "n_gross_outliers_over_100m", "sats_p50"):
                assert k in cell, k
            assert cell["err_p95_m"] >= cell["err_p50_m"]
    # a real device spread exists with the environment held EXACTLY fixed
    assert float(z["fleet_err_p50_spread_max"]) > 1.5
    assert float(z["fleet_err_p50_min_m"]) < float(z["fleet_err_p50_max_m"])


# --------------------------------------------------------------------------
# smoke test against the real subset (skipped without the data)
# --------------------------------------------------------------------------
_REAL = gsdc.gsdc_root()
_HAVE_REAL = (_REAL / "train").exists() and bool(gsdc.list_gsdc_traces())


@pytest.mark.skipif(not _HAVE_REAL, reason="GSDC-2021 subset not downloaded")
def test_smoke_real_subset():
    """The real thing: every downloaded trace loads, and the reconstruction is
    checked against the competition's OWN baseline rather than against a number
    of mine."""
    traces = gsdc.list_gsdc_traces()
    assert len(traces) >= 3
    tr = gsdc.TraceRef("2020-09-04-US-SF-1", "Pixel4")
    if tr not in traces:
        tr = traces[0]
    trace = gsdc.load_gsdc_trace(None, tr.collection, tr.phone)
    der = trace["derived"]
    assert float(der["gnsslog_join_rate"]) > 0.99
    assert int(der["n_epochs"]) > 100
    # the implied grid must sit one second before the label, on real data too
    off = np.median(der["t_gps_s_label"] - der["t_gps_s_implied"])
    assert 0.95 < off < 1.05
    epochs, meta = gsdc.gsdc_raw_epochs(trace)
    from sim.tight import snapshot_solve
    truth = trace["truth"]
    origin = gsdc.llh_to_ecef(truth["lat_deg"][0], truth["lon_deg"][0],
                              truth["height_ellipsoid_m"][0])
    rot = gsdc.ned_rotation(truth["lat_deg"][0], truth["lon_deg"][0])
    tn = (truth["ecef_m"] - origin) @ rot.T
    errs = []
    for ep in epochs[:300]:
        sn = snapshot_solve(ep)
        if not sn.ok:
            continue
        tt = ep.t + meta["t0_gps_s"]
        ref = np.array([np.interp(tt, truth["t_gps_s"], tn[:, i]) for i in range(3)])
        errs.append(float(np.hypot(*(sn.pos_ned[:2] - ref[:2]))))
    assert len(errs) > 100
    assert np.median(errs) < 15.0        # generous: the competition baseline is ~3.7 m
