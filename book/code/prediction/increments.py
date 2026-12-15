"""Window-increment streams for the `system` rungs of `09p_system_outage` (protocol A2
§2, §11.2, §13 item 5).

The complete tracker the predictor is scored on top of is the Ch6 EKF PLUS the Ch8
increment port (`sim.tracker.WindowIncrement`, fused by stochastic cloning). This
module builds the increments that port eats, lifted from `07_case_study.increments_for`
(l.226-252) so the Ch9 `system` arm runs the SAME construction Chapter 8 printed:

* `learned_increments` -- the Ch8 learned model's per-window displacement, frame
  `C_w_n` from the window's own yaw, R = diag(sigma * sqrt(factor))^2 with the vertical
  sigma 0.5 m. The factor is the VALIDATION recalibration (`07_recal_val`,
  RW3-J5) unless the caller asks for the test-derived one, which only the
  `system_ch8cal` cross-check arm does.
* `cv_increments` -- the Ch8 rung-4 constant-velocity increment at the tracker's OWN
  onset speed, R = 0.3^2 I. Pedestrian `system_cvinc`, car `system_r4` ("phone in car").
* `can_increments` -- the Ch8 ladder's rung 3 on the car: CAN wheel speed integrated
  over each window as a body-x displacement through the same port. Scale and lag are
  ARGUMENTS: they are calibration constants measured on car train+val segments only
  (protocol §2, §6.3), never defaulted here.

Windows are built by `calibration.ped_windows` (the one ULISS path; non-overlapping,
`L.EVAL_STRIDE_S`), so the increment times live on the route caches' clock exactly as
in `07_case_study`.
"""
from __future__ import annotations

from typing import Optional, Sequence

import numpy as np

from sim import learned_motion as L
from sim import tracker as T

INC_GATE_CHI2 = 100.0           # 07_case_study's increment gate, verbatim
CV_INC_SIGMA_M = 0.3            # 07_case_study's CV increment sigma, verbatim
VERTICAL_SIGMA_M = 0.5          # 07_case_study's vertical sigma, verbatim
CAN_INC_SIGMA_ALONG_M = None    # set from the train-segment CAN residual (§2); no default
SOURCE = "07_case_study.increments_for (l.226-252), lifted"


def _C_of(psi: float) -> np.ndarray:
    return np.array([[np.cos(psi), -np.sin(psi), 0.0],
                     [np.sin(psi), np.cos(psi), 0.0], [0.0, 0.0, 1.0]])


def recal_factor(*, fast: bool = False, source: str = "val") -> float:
    """The factor an increment arm applies. "val" = `07_recal_val`
    (`overconfidence_factor_val`, the APPLIED value after RW3-J5); "test" = the Ch8
    `07_window_autocorr` value, for the `system_ch8cal` cross-check ONLY."""
    from sim.cache import DATA_DIR
    suf = "_fast" if fast else ""
    if source == "val":
        return float(np.load(DATA_DIR / f"07_recal_val{suf}.npz")["overconfidence_factor_val"])
    if source == "test":
        return float(np.load(DATA_DIR / f"07_window_autocorr{suf}.npz")["overconfidence_factor"])
    raise ValueError(f"source must be 'val' or 'test', not {source!r}")


class LearnedWindows:
    """The Ch8 model's predictions on one record's windows, computed ONCE and sliced
    per gap (07_case_study does the same: one `L.predict`, many increment sets)."""

    def __init__(self, label: str, model, norm, device: str = "cpu"):
        from . import calibration as CAL
        self.label = str(label)
        self.ws = CAL.ped_windows([self.label])
        self.mean, self.sig = L.predict(model, self.ws, norm, device)

    def select(self, a: float, b: float) -> np.ndarray:
        ws = self.ws
        return np.where((ws.t_start_s >= a) & (ws.t_start_s + L.WINDOW_S <= b))[0]


def learned_increments(lw: LearnedWindows, a: float, b: float, factor: float) -> list:
    """Learned increments over [a, b] with R recalibrated by `factor` (07 l.239-241)."""
    out = []
    s = float(np.sqrt(float(factor)))
    for k in lw.select(a, b):
        z3 = np.array([lw.mean[k, 0], lw.mean[k, 1], 0.0])
        s3 = np.array([lw.sig[k, 0], lw.sig[k, 1], VERTICAL_SIGMA_M])
        w0 = float(lw.ws.t_start_s[k])
        out.append(T.WindowIncrement(w0, w0 + L.WINDOW_S, z3, np.diag((s3 * s) ** 2),
                                     _C_of(float(lw.ws.frame_yaw_rad[k])),
                                     gate_chi2=INC_GATE_CHI2))
    return out


def cv_increments(window_starts: Sequence[float], frame_yaw_rad: Sequence[float],
                  v_onset_ms: float, *, window_s: float = L.WINDOW_S) -> list:
    """Rung 4: the tracker's own onset speed held over the gap (07 l.249-251)."""
    out = []
    for w0, psi in zip(window_starts, frame_yaw_rad):
        out.append(T.WindowIncrement(float(w0), float(w0) + window_s,
                                     np.array([float(v_onset_ms) * window_s, 0.0, 0.0]),
                                     np.eye(3) * CV_INC_SIGMA_M ** 2, _C_of(float(psi)),
                                     gate_chi2=INC_GATE_CHI2))
    return out


def can_increments(can_t_s: np.ndarray, can_speed_ms: np.ndarray, a: float, b: float, *,
                   scale: float, lag_s: float, heading_rad_at,
                   sigma_along_m: float, sigma_cross_m: float,
                   window_s: float = 1.0) -> list:
    """Rung 3 (car): CAN speed integrated over each window as a body-x displacement.

    `scale` multiplies the bus speed (wheel odometry reads 0.8-1.2 % LOW against the
    pose, loader docstring); `lag_s` shifts the bus clock (t_true = t_can - lag_s).
    Both are measured on car TRAIN+VAL segments only and passed in. `heading_rad_at(t)`
    is the frame yaw at the window start, supplied by the caller from the filter's own
    state (no reference read). Sigmas are arguments for the same reason as the scale.
    """
    t = np.asarray(can_t_s, float) - float(lag_s)
    v = np.asarray(can_speed_ms, float).ravel() * float(scale)
    out = []
    w0 = float(a)
    while w0 + window_s <= float(b) + 1e-9:
        sel = (t >= w0) & (t <= w0 + window_s)
        if sel.sum() >= 2:
            d = float(np.trapezoid(v[sel], t[sel]))
            out.append(T.WindowIncrement(
                w0, w0 + window_s, np.array([d, 0.0, 0.0]),
                np.diag([sigma_along_m ** 2, sigma_cross_m ** 2, VERTICAL_SIGMA_M ** 2]),
                _C_of(float(heading_rad_at(w0))), gate_chi2=INC_GATE_CHI2))
        w0 += window_s
    return out


def car_segment_id(token: str, car_cache=None) -> str:
    """The comma2k19 segment id behind a car token, read from the committed car cache
    (never reconstructed from the token: the dongle id is not in it)."""
    from . import corpora as CO
    z = CO.load_car_cache() if car_cache is None else car_cache
    for k in (f"{token}__segment_id", f"{token}__segment"):
        if k in z.files:
            return str(z[k])
    raise KeyError(f"{token}: the car cache carries no segment id field")


def load_car_can(token: str, *, parquet_path: Optional[str] = None) -> dict:
    """CAN for one car token through the one comma2k19 loader (raw-faithful: m/s, the
    loader's zeroed clock). Raises `DatasetNotFoundError` offline. The CAN timestamp
    audit on TRAIN segments (§2) is a measurement, not done here."""
    from sim.loaders.comma2k19 import load_comma2k19_can
    sid = car_segment_id(token)
    for fi in (0, 1, 2):
        try:
            return load_comma2k19_can(sid, parquet_path=parquet_path, file_index=fi)
        except ValueError:
            continue
    raise KeyError(f"{sid} not found in the three demo parquets")


__all__ = ["CV_INC_SIGMA_M", "INC_GATE_CHI2", "LearnedWindows", "SOURCE",
           "VERTICAL_SIGMA_M", "can_increments", "car_segment_id", "cv_increments",
           "learned_increments", "load_car_can", "recal_factor"]
