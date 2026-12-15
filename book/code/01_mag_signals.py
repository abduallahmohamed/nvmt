#!/usr/bin/env python3
"""Ch1 sec:mag-signals -- "Reading the Magnetometer: The Field Vector in the
Body Frame". Cached arrays behind the time plot fig:mag-signals.

DATA: SYNTHETIC/DIDACTIC. A clean Earth field is rotated through two controlled
single-axis turns; the point of the figure is the SHAPE of the per-axis field
components (one holds, two trade a sine/cosine) and the invariance of the field
MAGNITUDE, not a recorded log. No real trace is used: ULISS's magnetometer is
in native (non-uT) Xsens units and was never verified to physical microtesla
(see simulation-expert.md / _shared.md), so a real overlay would be unitless.
Disclose "synthetic" in the caption (imu-mems-expert already did -- see
fig:mag-signals). No real data claimed.

FRAME + SIGN CONVENTION (must match Ivy's eq:mag-body / sec:mag-signals and the
per-axis mag-under-rotation convention in _shared.md exactly): NED nav frame,
FRD body frame (x forward, y right, z down), right-hand rule. A clean
magnetometer reads Earth's field vector expressed in the body frame,

    m^b = C_n^b(theta) m_E^n,    m_E^n = (B_H, 0, B_V),

with B_H = F cos I (horizontal, north) and B_V = F sin I (vertical, down;
B_V > 0 in the northern hemisphere). The device starts level and north-facing,
so m^b_start = (B_H, 0, B_V). A rotation about ANY single body axis leaves THAT
axis's field component fixed and rotates the other two into each other (a
sine/cosine trade), so ||m^b|| is invariant under any rotation.

The record is one continuous log through two full turns sharing one time axis:

  SEGMENT 1 -- full 360 deg YAW about +z:
      z holds flat at B_V;  x = B_H cos(psi),  y = -B_H sin(psi).
      (nose-right = north swings +x -> -y, consistent with the gyro yaw sign.)
      The x and y traces are quarter-turn-apart sinusoids of amplitude B_H.

  SEGMENT 2 -- full 360 deg ROLL about +x:
      x holds flat at B_H;  y = B_V sin(phi),  z = B_V cos(phi).
      The y and z traces are quarter-turn-apart sinusoids of amplitude B_V.

The field magnitude ||m|| is overlaid as a fourth trace, FLAT at F through both
segments -- the rotation invariant that makes the norm check (sec:mag-manual-cal,
||m|| = F) work. On truth it is exactly F; with sensor noise it is F plus a tiny
zero-mean wobble.

Earth-field numbers are read live from the World Magnetic Model at the book's
worked Seattle location (wmm.seattle_field(), F ~= 53 uT, inclination I ~= 68
deg) -- never hardcoded, per the book-wide WMM policy. A small MEMS-class
per-axis magnetometer noise is added through the sim engine (mag_model) so the
reader sees what a clean part would actually stream.

Reuses the sim engine only (mag_model.apply_mag_model, wmm.seattle_field); no
new sensor modeling.

Run:
    python3 book/code/01_mag_signals.py
    NVMT_FAST=1 python3 book/code/01_mag_signals.py
"""
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import wmm, cache  # noqa: E402
from sim.mag_model import MagErrorParams, apply_mag_model  # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FIGDATA.mkdir(parents=True, exist_ok=True)
FAST = os.environ.get("NVMT_FAST", "0") == "1"

SEED = 20260707
FS_HZ = 100.0                       # ULISS/MTi-7-class magnetometer output rate

# Small MEMS-class per-axis magnetometer white noise (uT std). A consumer/
# industrial magnetometer streams a per-sample noise floor of order a few
# tenths of a microtesla; kept small so the didactic sinusoids read clean.
MAG_NOISE_STD_UT = 0.20

# Seattle geomagnetic reference date (fixed so the WMM lookup is deterministic).
import datetime as _dt  # noqa: E402
REF_DATE = _dt.date(2026, 7, 7)


def _segment_truth(F_uT, incl_deg, n_seg):
    """Build the noiseless body-frame field for the two single-axis turns,
    following the per-axis convention in _shared.md exactly.

    Returns (m_true, seg_bounds, B_H, B_V) where m_true is (2*n_seg, 3), the two
    segments concatenated on one time axis, both starting from the same level,
    north-facing orientation m^b_start = (B_H, 0, B_V).
    """
    incl = np.deg2rad(incl_deg)
    B_H = F_uT * np.cos(incl)       # horizontal (north) component
    B_V = F_uT * np.sin(incl)       # vertical (down) component, > 0 (N. hemisphere)

    # angle sweeps 0 -> 2*pi across each segment (a full 360 deg turn). Using
    # endpoint=False keeps the two segments the same length and avoids a
    # duplicated 0 == 2*pi sample at the segment seam.
    ang = np.linspace(0.0, 2.0 * np.pi, n_seg, endpoint=False)

    # SEGMENT 1 -- yaw about +z: z holds at B_V; x = B_H cos psi; y = -B_H sin psi.
    seg1 = np.column_stack([B_H * np.cos(ang), -B_H * np.sin(ang),
                            np.full(n_seg, B_V)])
    # SEGMENT 2 -- roll about +x: x holds at B_H; y = B_V sin phi; z = B_V cos phi.
    seg2 = np.column_stack([np.full(n_seg, B_H), B_V * np.sin(ang),
                            B_V * np.cos(ang)])

    m_true = np.vstack([seg1, seg2])
    return m_true, B_H, B_V


def compute():
    # --- clean Earth field, read live from the WMM (never hardcoded) ---------
    field = wmm.seattle_field(date=REF_DATE)
    F_uT = float(field["F_uT"])
    incl_deg = float(field["inclination_deg"])

    # segment length (samples). One full 360 deg turn per segment.
    seg_s = 4.0 if FAST else 8.0
    n_seg = int(round(seg_s * FS_HZ))
    n = 2 * n_seg
    t = np.arange(n) / FS_HZ

    m_true, B_H, B_V = _segment_truth(F_uT, incl_deg, n_seg)

    # --- add small MEMS-class noise through the sim engine (eq:mag-model with
    #     identity soft-iron, zero hard-iron: m_tilde = m_true + n_m) ----------
    params = MagErrorParams(
        hard_iron=np.zeros(3),
        soft_iron=np.eye(3),
        noise_std_uT=np.full(3, MAG_NOISE_STD_UT),
        F_uT=F_uT,
    )
    m_meas, _comps = apply_mag_model(m_true, params, SEED)

    norm_true = np.linalg.norm(m_true, axis=1)      # exactly F everywhere
    norm_meas = np.linalg.norm(m_meas, axis=1)      # F + tiny wobble

    seg1 = slice(0, n_seg)
    seg2 = slice(n_seg, n)

    # --- reported numbers ----------------------------------------------------
    # norm invariance: max deviation of the measured norm from F.
    norm_dev_true = float(np.max(np.abs(norm_true - F_uT)))
    norm_dev_meas = float(np.max(np.abs(norm_meas - F_uT)))

    # "held" component flatness: z through the yaw (seg1), x through the roll
    # (seg2). On truth these are exactly constant; report the measured spread
    # (peak-to-peak) to confirm they are flat to within the noise floor.
    held_seg1_z_true = float(B_V)
    held_seg2_x_true = float(B_H)
    held_seg1_z_ptp = float(np.ptp(m_meas[seg1, 2]))    # measured z range over yaw
    held_seg2_x_ptp = float(np.ptp(m_meas[seg2, 0]))    # measured x range over roll
    held_seg1_z_true_ptp = float(np.ptp(m_true[seg1, 2]))  # == 0.0 (exactly held)
    held_seg2_x_true_ptp = float(np.ptp(m_true[seg2, 0]))  # == 0.0 (exactly held)

    return {
        # R4.18 span (Ivy, 2026-08-26). Two things a generated span would miss: the
        # WMM EPOCH (the field magnitude every number here scales with is a dated
        # model lookup, not a constant), and the fact that the two segments are
        # separate turns joined on one time axis rather than one continuous motion.
        "span": (f"SYNTHETIC/didactic, TWO single-axis turns concatenated on one time "
                 f"axis and NOT one continuous motion: a full 360 deg yaw about +z, "
                 f"then a full 360 deg roll about +x, each {seg_s:.0f} s and "
                 f"{n_seg} samples at {FS_HZ:.0f} Hz, {n} samples in total, seed "
                 f"{SEED}. Each turn sweeps 0 to 2 pi with endpoint=False, so the "
                 f"segments are the same length and the seam carries no duplicated "
                 f"0 == 2 pi sample. Both start from the same level, north-facing "
                 f"orientation. The Earth field is a REAL WMM lookup for Seattle at "
                 f"the PINNED epoch {REF_DATE.isoformat()} (F = {F_uT:.2f} uT, "
                 f"inclination {incl_deg:.2f} deg), read live and never hardcoded, so "
                 f"every uT value here moves with that epoch. Error model is "
                 f"deliberately MINIMAL: identity soft-iron, ZERO hard-iron, only "
                 f"{MAG_NOISE_STD_UT} uT per-axis white noise, so this cache shows "
                 f"the rotation geometry and the norm invariant and is NOT evidence "
                 f"about calibration error. No real magnetometer trace is used "
                 f"anywhere here: ULISS mag is in native non-uT units. "
                 + (f"FAST SMOKE ARM: {seg_s:.0f} s per turn; NOT the published run."
                    if FAST else
                    f"FULL arm: {seg_s:.0f} s per turn; this is the published run.")),
        "provenance": np.array(
            "synthetic/didactic (clean WMM Seattle Earth field rotated through a "
            "full 360 deg yaw about +z then a full 360 deg roll about +x, per the "
            "_shared.md per-axis mag-under-rotation convention, with small "
            "MEMS-class mag noise; ULISS mag is native non-uT so NO real trace) "
            "-- see 01_mag_signals.py docstring"),
        "seed": np.array(SEED),
        "fs_hz": np.array(FS_HZ),
        "noise_std_uT": np.array(MAG_NOISE_STD_UT),
        # --- Earth-field constants (from WMM, not hardcoded) ---
        "F_uT": np.array(F_uT),
        "inclination_deg": np.array(incl_deg),
        "B_H_uT": np.array(B_H),
        "B_V_uT": np.array(B_V),
        "wmm_source": np.array(field["source"]),
        # --- segment layout ---
        "n_seg": np.array(n_seg),
        "t_seg1_end": np.array(n_seg / FS_HZ),   # yaw -> roll boundary (s)
        "t_end": np.array(n / FS_HZ),
        # axis of rotation per segment (unit body-frame vectors): +z then +x
        "seg1_axis": np.array([0.0, 0.0, 1.0]),  # yaw about +z (Down)
        "seg2_axis": np.array([1.0, 0.0, 0.0]),  # roll about +x (Forward)
        "seg1_label": np.array("yaw 360 deg about +z"),
        "seg2_label": np.array("roll 360 deg about +x"),
        # --- traces ---
        "t": t,
        "mag_meas_uT": m_meas,          # (n,3) measured body-frame field x,y,z
        "mag_true_uT": m_true,          # (n,3) injected truth (noiseless)
        "norm_meas_uT": norm_meas,      # (n,) ||m|| measured -- flat at F
        "norm_true_uT": norm_true,      # (n,) ||m|| truth == F exactly
        # --- headline numbers ---
        "norm_dev_true_uT": np.array(norm_dev_true),
        "norm_dev_meas_uT": np.array(norm_dev_meas),
        "held_seg1_z_true_uT": np.array(held_seg1_z_true),
        "held_seg2_x_true_uT": np.array(held_seg2_x_true),
        "held_seg1_z_ptp_uT": np.array(held_seg1_z_ptp),
        "held_seg2_x_ptp_uT": np.array(held_seg2_x_ptp),
        "held_seg1_z_true_ptp_uT": np.array(held_seg1_z_true_ptp),
        "held_seg2_x_true_ptp_uT": np.array(held_seg2_x_true_ptp),
    }


def main():
    print(f"=== 01_mag_signals (FAST={FAST}) ===")
    name = "01_mag_signals" + ("_fast" if FAST else "")
    d = cache.cache(name, compute)

    F = float(d["F_uT"])
    print("\n-- clean Earth field (WMM Seattle, read live) --")
    print(f"  F = {F:.3f} uT   inclination I = {float(d['inclination_deg']):.3f} deg")
    print(f"  B_H = F cos I = {float(d['B_H_uT']):.3f} uT  (horizontal, north)")
    print(f"  B_V = F sin I = {float(d['B_V_uT']):.3f} uT  (vertical, down)")

    print("\n-- ||m|| is the rotation invariant (should hold flat at F) --")
    print(f"  max |‖m‖ - F| on truth:    {float(d['norm_dev_true_uT']):.3e} uT (exact)")
    print(f"  max |‖m‖ - F| measured:    {float(d['norm_dev_meas_uT']):.4f} uT "
          f"(noise only, {float(d['noise_std_uT']):.2f} uT/axis std)")

    print("\n-- the 'held' component is flat per segment --")
    print(f"  SEGMENT 1 (yaw about +z): z holds at B_V = {float(d['held_seg1_z_true_uT']):.3f} uT; "
          f"measured z peak-to-peak = {float(d['held_seg1_z_ptp_uT']):.4f} uT "
          f"(truth ptp = {float(d['held_seg1_z_true_ptp_uT']):.1e})")
    print(f"  SEGMENT 2 (roll about +x): x holds at B_H = {float(d['held_seg2_x_true_uT']):.3f} uT; "
          f"measured x peak-to-peak = {float(d['held_seg2_x_ptp_uT']):.4f} uT "
          f"(truth ptp = {float(d['held_seg2_x_true_ptp_uT']):.1e})")

    print("\nDone.")


if __name__ == "__main__":
    main()
