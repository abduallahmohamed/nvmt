"""The models behind `Tracker.predict` (Chapter 9). The roll-out is `prediction.core`."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from sim.tracker import ned_to_geodetic, rotmat

from .errors import ConfigError, NvmtError

NAMES = {"hold": "stay where you are", "cv": "constant velocity", "ca": "constant acceleration",
         "singer": "acceleration that fades", "ct": "coordinated turn",
         "learned": "trained on hand-held walking"}
HEAD = Path(__file__).with_name("data") / "walking_forecast_head.pt"


def model_settings(plat) -> dict:
    """Noise of each motion model for a platform, as `prediction.core.classical_forecaster`
    and `sim.motion` name it."""
    return {"stationary": {"q_pos": 0.02}, "cv": {"q_accel": plat["forecast_q"]},
            "ca": {"q_jerk": plat["jerk_q"]},
            "singer": {"sigma_accel": plat["singer_accel_ms2"], "tau": plat["singer_tau_s"]},
            "ct": {"q_accel": plat["turn_accel_q"], "q_omega": plat["turn_rate_q"]}}


def roll_out(kind, plat, p, v, a, P_pva, seconds, forecast_q=None):
    """(displacement (n, 2) m, its position covariance (n, 2, 2) m^2)."""
    from prediction.core import classical_forecaster
    rung = "stationary" if kind == "hold" else kind
    kw = model_settings(plat)[rung]
    if forecast_q is not None and rung == "cv":
        kw = {"q_accel": forecast_q}
    f = classical_forecaster(rung, anchor=lambda t, dim: (v, a, P_pva), horizons_s=seconds,
                             model_kwargs=kw, state_source="nvmt tracker")(0.0)
    return np.asarray(f.disp_mean_m), np.asarray(f.pos_cov_m2)


def forecast(tr, seconds):
    """`Prediction` from a `Tracker`."""
    from .tracker import Prediction
    if not len(seconds) or not np.isfinite(seconds).all() or (seconds <= 0).any() \
            or (np.diff(seconds) <= 0).any():
        raise NvmtError("predict() needs seconds above zero, in rising order.")
    s = tr.engine.state
    kind = tr.plat["forecast_model"] if tr.forecast == "auto" else tr.forecast
    if kind == "learned":
        disp, cov = _learned(tr, s, seconds)
    else:
        ix = np.array([0, 1, 3, 4])
        P = np.zeros((6, 6))
        P[:4, :4] = s.P[np.ix_(ix, ix)]
        # the acceleration is the filter's own change of speed over the last second, as the
        # book's comparison feeds it (`sim.metrics.tracker_state_source`)
        a = np.zeros(2)
        old = tr.engine.state_at(s.t - 1.0)
        if old is not None and s.t - old.t > 0.5:
            a = (s.x[1][:2] - old.x[1][:2]) / (s.t - old.t)
        P[[4, 5], [4, 5]] = 2.0 * np.diag(s.P)[3:5]
        disp, cov = roll_out(kind, tr.plat, s.x[0][:2], s.x[1][:2], a, P, seconds, tr.tuning.forecast_q)
    return make(Prediction, s.x[0], disp, cov, seconds, kind, tr.origin)


def make(Prediction, p, disp, cov, seconds, kind, origin):
    pos = p[:2] + disp
    lat, lon, _ = ned_to_geodetic(np.c_[pos, np.full(len(pos), p[2])], *origin)
    std = np.sqrt(np.stack([np.diag(c) for c in cov]))
    return Prediction(np.asarray(seconds), lat, lon, pos, std, NAMES[kind])


_head = {}


def _learned(tr, s, seconds):
    if not _head:
        try:
            import torch                                  # noqa: F401
        except ImportError as e:
            raise ConfigError('forecast "learned" needs PyTorch: pip install "nvmt[learned]"') from e
        from prediction.head import load_head_checkpoint
        from .stages import LearnedMotion
        _head["motion"] = LearnedMotion()
        _head["head"], _head["cfg"], _ = load_head_checkpoint(HEAD)
    from prediction.head import predict_forecasts
    steps = np.asarray(_head["cfg"].horizons_s, float)
    if not np.isin(np.round(seconds, 6), steps).all():
        raise NvmtError(f"The learned forecast only knows {', '.join(f'{h:g}' for h in steps)} s ahead.")
    first = tr.engine.state_at(s.t - 1.0)
    ts, gyr, acc = tr.engine.samples(s.t - 1.0, s.t)
    if first is None or len(ts) < 25:
        raise NvmtError("The learned forecast needs the last second of IMU data at 25 Hz or more.")
    v = first.x[1]
    course = np.arctan2(v[1], v[0])
    quats = [tr.engine.state_at(t).x[2] for t in ts]
    m = _head["motion"]
    x = m.network_input(ts, gyr, acc, rotmat(first.x[2]), quats)
    mean, cov = predict_forecasts(m.model, _head["head"], m.norm.apply(x), _head["cfg"])
    pick = [int(np.flatnonzero(np.isclose(steps, h))[0]) for h in seconds]
    c, n = np.cos(course), np.sin(course)
    R = np.array([[c, -n], [n, c]])
    P = s.P[:2, :2]
    return mean[0][pick] @ R.T, np.array([R @ cov[0][i] @ R.T + P for i in pick])
