"""Reported HEADING uncertainty of the book's trackers, and two motion-onset detectors.

WHY THIS EXISTS. Every tracker in this book carries its attitude error in BODY axes
(`q <- q (x) dq`), so the third attitude entry of the error state, `P_diag[:, 8]`, is the
variance of a rotation about the SENSOR's z axis. That is heading only while the sensor is
level. READ `P_diag[8]` AS "BODY Z", NEVER AS HEADING. Heading is rotation about the
vertical, and with R = rotmat(q), body -> NED, its variance is

    var_heading = (R P_theta R^T)[2, 2] = r^T P_theta r,   r = third row of R,

which needs the off-diagonal attitude terms that `P_diag` does not carry. Found
2026-12-15: on the real pedestrian record the two differ by up to a factor of eight while
the person turns the sensor over in the hand.

WHY NOT A FIELD ON `sim.tracker.TrackResult`. `sim/tracker.py` is hash-pinned by the Ch12/Ch13
evaluation manifests (MP-R14, shared-conventions "HASH-PINNED SOURCE FILES"): any edit
blocks the build. `HeadingLoggingEKF` therefore uses the one extension point that exists,
the read-only hook of `prediction.tracker_ext`. The hook returns nothing, so the filter
arithmetic and every parent output stay bit-identical (`tests/test_heading.py`).

KNOWN AND LEFT ALONE: the `P0_heading` prior is set on the same body-z entry. For a tilted
first sample it is not a heading prior either; measured on the real record, correcting it
moves the position percentiles by 0.1 m or less, so the prior stays as it is.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field, fields

import numpy as np

from prediction.tracker_ext import PriorInjectingEKF, PriorTrackResult

from . import tracker as T

__all__ = ["heading_variance", "HeadingTrackResult", "HeadingLoggingEKF",
           "heading_logged", "walk_interval_s", "fast_turning_interval_s",
           "FAST_TURN_DEG_S", "FAST_TURN_WINDOW_S", "WALK_STEP_M", "WALK_NET_M",
           "WALK_HOLD_S"]


def heading_variance(P_att, quat):
    """Variance (rad^2) of the rotation about NED Down, from the 3x3 body-frame attitude
    block and the scalar-first body->NED quaternion of the SAME epoch."""
    r = T.rotmat(np.asarray(quat, float))[2]
    return float(r @ np.asarray(P_att, float) @ r)


@dataclass
class HeadingTrackResult(PriorTrackResult):
    head_var: np.ndarray = field(default_factory=lambda: np.zeros(0))  # (N,) rad^2, about vertical


@dataclass
class HeadingLoggingEKF(PriorInjectingEKF):
    """The Ch6 tracker, bit for bit, plus `head_var` at the epoch `P_diag` is logged."""

    def run(self, *args, increments=None, prior_hook=None, **kw):
        if increments or prior_hook is not None:
            # the hook fires BEFORE a cloning window closes, so with increments it would
            # log a different epoch from `P_diag`
            raise NotImplementedError("head_var is logged for GNSS/INS runs only")
        log = []

        def hook(view):
            log.append(heading_variance(view.P[6:9, 6:9], view.quat))

        base = super().run(*args, prior_hook=hook, **kw)
        return HeadingTrackResult(
            **{f.name: getattr(base, f.name) for f in fields(PriorTrackResult)},
            head_var=np.array(log))


@contextmanager
def heading_logged():
    """Within the block, evaluators of the pinned `sim.tracker` that build their own
    `LooselyCoupledEKF` (`evaluate_uliss_route`, `run_comma2k19_cache`) return results
    that also carry `head_var`. Restored on exit."""
    original = T.LooselyCoupledEKF
    T.LooselyCoupledEKF = HeadingLoggingEKF
    try:
        yield
    finally:
        T.LooselyCoupledEKF = original


# --------------------------------------------------------------------------
# What the person and the sensor were doing (ULISS records)
# --------------------------------------------------------------------------
WALK_STEP_M = 0.02          # a foot-reference step that counts as movement (10 Hz samples)
WALK_HOLD_S = 5.0           # ... and it must open a stretch this long
WALK_NET_M = 2.0            # ... that covers at least this net distance (0.4 m/s)
FAST_TURN_DEG_S = 60.0      # 1 s median angular rate above this is "being turned fast":
FAST_TURN_WINDOW_S = 1.0    # walking has a median near 20 deg/s on both records


def walk_interval_s(foot_t, foot_xy):
    """(start, end) of walking after t = 0, from the foot-mounted reference. Start: first
    step above `WALK_STEP_M` from which the foot covers `WALK_NET_M` net within
    `WALK_HOLD_S`, so one shuffled foot does not count. End: the mirror image."""
    t, xy = np.asarray(foot_t, float), np.asarray(foot_xy, float)
    step = np.linalg.norm(np.diff(xy, axis=0), axis=1) > WALK_STEP_M

    def net(i, j):
        return np.linalg.norm(xy[j] - xy[i]) >= WALK_NET_M

    start = end = float("nan")
    for i in np.flatnonzero(step & (t[:-1] >= 0.0)):
        if net(i, min(np.searchsorted(t, t[i] + WALK_HOLD_S), len(t) - 1)):
            start = float(t[i]); break
    for i in np.flatnonzero(step & (t[:-1] >= 0.0))[::-1]:
        if net(np.searchsorted(t, t[i + 1] - WALK_HOLD_S), i + 1):
            end = float(t[i + 1]); break
    return start, end


def fast_turning_interval_s(imu_t, gyro_rads, before_s=np.inf):
    """(start, end, seconds) of fast sensor turning before `before_s`: first and last
    instant the 1 s median angular rate exceeds `FAST_TURN_DEG_S`, and the total time it
    does. (nan, nan, 0) when it never does."""
    t = np.asarray(imu_t, float)
    w = np.degrees(np.linalg.norm(np.asarray(gyro_rads, float), axis=1))
    dt = float(np.median(np.diff(t))); n = int(round(FAST_TURN_WINDOW_S / dt))
    med = np.median(np.lib.stride_tricks.sliding_window_view(w, n), axis=1)
    tm = t[n // 2:n // 2 + len(med)]
    hit = tm[(med > FAST_TURN_DEG_S) & (tm < before_s)]
    if not hit.size:
        return float("nan"), float("nan"), 0.0
    return float(hit[0]), float(hit[-1]), float(hit.size * dt)
