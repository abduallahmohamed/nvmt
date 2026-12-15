"""nvmt capstone: the configurable attitude pipeline (Ch3 sec:af-library).

One entry point that unifies Ch1-Ch3: raw gyro/accel/mag in -> a
configuration-driven CALIBRATION stack (the Ch1/Ch2 methods, each switchable)
-> a selectable 3DOF FILTER (complementary / gradient / Kalman / VQF) ->
calibrated, disturbance-gated attitude out, plus health signals (the Ch2
field-norm and inclination self-consistency checks).

The calibration stages mirror the validated Ch2 implementations
(`book/code/02_*_calibration.py`): a stillness gyro-bias estimate, a
batch hard-iron sphere fit, and an ||a||=g accel scale+bias fit. The filters
are `sim.attitude`. Everything is deterministic (no RNG in the pipeline
itself).
"""
from dataclasses import dataclass, field
from typing import Optional
import numpy as np

from . import attitude as _att


G_MAG = 9.80665


# --------------------------------------------------------------------------
# calibration stages (mirror the Ch2 implementations)
# --------------------------------------------------------------------------
def estimate_gyro_bias(gyr, fs, win_s=1.0):
    """Gyro bias from the stillest windows: rolling gyro std gate, then the
    median gyro over the accepted (still) samples (true rate ~ 0 when still)."""
    n = len(gyr)
    w = max(3, int(win_s * fs))
    # rolling std via cumulative sums (per axis), then norm
    step = max(1, n // 4000)
    idx = np.arange(0, n, step)
    stds = np.array([gyr[max(0, i-w):i+w].std(axis=0) for i in idx])
    stdn = np.linalg.norm(stds, axis=1)
    thr = np.percentile(stdn, 30)                # the stillest ~30% of windows
    still_idx = idx[stdn <= thr]
    if len(still_idx) < 5:
        return np.zeros(3)
    sel = np.concatenate([np.arange(max(0, i-w), min(n, i+w)) for i in still_idx])
    return np.median(gyr[np.unique(sel)], axis=0)


def estimate_hard_iron(mag):
    """Batch hard-iron sphere fit (Ch2): ||m||^2 = 2 m.b + c -> b, F."""
    A = np.column_stack([2.0 * mag, np.ones(len(mag))])
    y = (mag ** 2).sum(axis=1)
    theta, *_ = np.linalg.lstsq(A, y, rcond=None)
    b = theta[:3]
    F = float(np.sqrt(max(theta[3] + b @ b, 1e-9)))
    return b, F


def estimate_accel_cal(acc, w_gate=0.3):
    """Accel scale+bias so ||S(a-b)||=g, on quasi-static samples (Ch2)."""
    from scipy.optimize import least_squares
    an = np.linalg.norm(acc, axis=1)
    qs = np.abs(an - G_MAG) < w_gate * G_MAG
    a = acc[qs] if qs.sum() > 50 else acc

    def resid(x):
        return np.linalg.norm((a - x[3:]) * x[:3], axis=1) - G_MAG

    sol = least_squares(resid, np.array([1, 1, 1, 0, 0, 0.0]), method="lm")
    return np.abs(sol.x[:3]), sol.x[3:]


# --------------------------------------------------------------------------
# health signals (Ch2 self-consistency)
# --------------------------------------------------------------------------
def onboard_dip_deg(acc, mag):
    """Angle between gravity (accel) and the field -- constant when the field
    is clean, breaks under disturbance. Onboard, no attitude reference."""
    gu = acc / np.linalg.norm(acc, axis=1, keepdims=True)
    mu = mag / np.linalg.norm(mag, axis=1, keepdims=True)
    return np.degrees(np.arccos(np.clip((gu * mu).sum(axis=1), -1.0, 1.0)))


@dataclass
class PipelineConfig:
    calibrate_gyro_bias: bool = True
    calibrate_hard_iron: bool = True
    calibrate_accel: bool = True
    filter: str = "mekf"                     # mekf | mahony | madgwick | vqf
    use_mag: bool = True                     # 9DOF vs 6DOF
    disturbance_gating: bool = True
    mag_gate_uT: float = 8.0                 # field-norm gate for mag rejection
    filter_params: dict = field(default_factory=dict)


@dataclass
class PipelineResult:
    quat: np.ndarray                         # (N,4) scalar-first, ENU body->nav
    gyro_bias: np.ndarray
    hard_iron: np.ndarray
    accel_scale: np.ndarray
    accel_bias: np.ndarray
    field_norm_uT: np.ndarray                # health: corrected field magnitude
    dip_deg: np.ndarray                      # health: accel-vs-mag dip
    mag_gated: np.ndarray                    # bool per sample (mag update rejected)
    F_ref_uT: float


class AttitudePipeline:
    """Configurable raw-sensors -> calibration -> filter -> attitude pipeline."""

    def __init__(self, config: Optional[PipelineConfig] = None):
        self.cfg = config or PipelineConfig()

    def run(self, gyr, acc, mag, fs) -> PipelineResult:
        cfg = self.cfg
        gyr = np.asarray(gyr, float).copy()
        acc = np.asarray(acc, float).copy()
        mag = None if mag is None else np.asarray(mag, float).copy()

        # ---- calibration stack ----
        b_g = np.zeros(3); b_hi = np.zeros(3); s_a = np.ones(3); b_a = np.zeros(3)
        F_ref = 0.0
        if cfg.calibrate_gyro_bias:
            b_g = estimate_gyro_bias(gyr, fs); gyr = gyr - b_g
        if cfg.calibrate_accel:
            s_a, b_a = estimate_accel_cal(acc); acc = (acc - b_a) * s_a
        if mag is not None:
            if cfg.calibrate_hard_iron:
                b_hi, F_ref = estimate_hard_iron(mag); mag = mag - b_hi
            else:
                F_ref = float(np.median(np.linalg.norm(mag, axis=1)))

        # ---- health signals (on the calibrated streams) ----
        fn = np.linalg.norm(mag, axis=1) if mag is not None else np.zeros(len(gyr))
        dip = onboard_dip_deg(acc, mag) if mag is not None else np.zeros(len(gyr))

        # ---- filter ----
        use_mag = cfg.use_mag and mag is not None
        m_in = mag if use_mag else None
        gated = np.zeros(len(gyr), dtype=bool)
        fname = cfg.filter.lower()
        if fname == "vqf":
            from vqf import offlineVQF
            out = offlineVQF(np.ascontiguousarray(gyr), np.ascontiguousarray(acc),
                             np.ascontiguousarray(mag) if use_mag else None, 1.0/fs)
            q = out["quat9D" if use_mag else "quat6D"]
        elif fname == "mekf":
            mag_gate = cfg.mag_gate_uT if (cfg.disturbance_gating and use_mag) else None
            filt = _att.MEKF(mag_gate=mag_gate, mag_F_ref=(F_ref if mag_gate else None),
                             **cfg.filter_params)
            q = filt.run(gyr, acc, m_in, fs)
            gated = getattr(filt, "gated_mask_", gated)
        elif fname in ("mahony", "madgwick"):
            q = _att.run_filter(fname, gyr, acc, m_in, fs, **cfg.filter_params)
        else:
            raise ValueError(f"unknown filter '{cfg.filter}'")

        return PipelineResult(
            quat=q, gyro_bias=b_g, hard_iron=b_hi, accel_scale=s_a, accel_bias=b_a,
            field_norm_uT=fn, dip_deg=dip, mag_gated=gated, F_ref_uT=F_ref)
