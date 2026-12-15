"""The `09p_system_outage` arm roster: the predictor as an ADDITION to the complete
tracker (protocol A2 §11.2; rulings RW3-J1..J4, RW3-K1..K6).

    L0  coast                  Ch6 EKF, no increments, no forecast (== 09p_case_study
                               `baseline`, test-pinned)
    L1  system                 ped: + Ch8 learned increments, VALIDATION recal factor
                               car: + CAN wheel speed, Ch8 ladder rung 3 (J3)
    L1  system_cvinc           ped: + Ch8 CV increment (rung 4)            [repo]
    L1  system_r4              car: + CV increment, "phone in car" (J3)   [car box]
    L2  system_cv              system + onset CV prior                    [repo]
    L2  system_pseudo          system + onset head prior (bridge)         [repo]
    L2  system_pseudo_rx_ci    system + head re-issued every 5 s, CI fusion (K1)
    L2  system_pseudo_rx_naive system + head re-issued, plain KF update, "naive re-issue"
    L3  system_route           car: prior-drive polyline, rank-1 cross-track (K2/K3)
    L3  system_route_osm       car: OSM polyline (J6)
    L3  oracle_route           both: reference polyline, labelled UPPER BOUND (J4)
    x   system_ch8cal          ped: system with the TEST-derived Ch8 factor; reproduces
                               07_case_study, never printed

WHY A NEW MODULE and not `dropout.py` (protocol §13 item 6 names dropout.py): the
RW3-J5 re-emits of `09p_case_study` / `09p_doublecount` hash `dropout.py`,
`integration.py` and `corpora.py` in their sidecars. Editing those files after the
re-emit would make every sidecar describe code that never ran. This module IMPORTS
them and changes nothing in them; `DR.run_arm`'s no-increment path is reused, so
`coast` is `baseline` by construction.

§12 SIGNED (Kalman, A3 §14): re-issue + CI and the oracle route with Schmidt-consider
are implemented (`prediction/tracker_sys.py`, `prediction/route.py`). The deployable
routes `system_route` / `system_route_osm` were NOT run (RW3-R10) and raise.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np

from . import core as C
from . import corpora as CO
from . import dropout as DR
from .integration import CoastingPriorHook, dropout_fixes

PROTOCOL = "agent-system/memory/scans/2026-11-13-ch9-rw3-case-study-protocol.md"

SYSTEM_ARMS = ("coast", "system", "system_cvinc", "system_r4", "system_cv",
               "system_pseudo", "system_pseudo_rx_ci", "system_pseudo_rx_naive",
               "system_route", "system_route_osm", "oracle_route", "system_ch8cal",
               "system_refcourse", "system_pseudo_rx_ci_refcourse", "system_gyroframe",
               "system_pseudo_rx_ci_gyroframe", "system_cvinc_refcourse",
               "oracle_route_refcourse", "oracle_route_gyroframe")

# increments: which stream the arm fuses through the Ch8 port ("system" resolves per
#   platform: ped learned_val, car can).
# prior: None, or the dropout.WIRING arm whose onset hook it adds.
# reissue_s: None = forecast once at onset; float = re-issued every that many seconds.
# fusion: "kf" plain update, "ci" covariance intersection (K1).
# route: None or the polyline source token.
# corpora: where the arm runs. print: §11.4 placement.
WIRING_SYS = {
    "coast":         dict(increments=None, prior=None, reissue_s=None, fusion=None,
                          route=None, corpora=("ped", "car", "carshift"), print="main"),
    "system":        dict(increments="system", prior=None, reissue_s=None, fusion=None,
                          route=None, corpora=("ped", "car", "carshift"), print="main"),
    "system_cvinc":  dict(increments="cv", prior=None, reissue_s=None, fusion=None,
                          route=None, corpora=("ped",), print="repo"),
    "system_r4":     dict(increments="cv", prior=None, reissue_s=None, fusion=None,
                          route=None, corpora=("car", "carshift"), print="car box",
                          label="phone in car"),
    "system_cv":     dict(increments="system", prior="cv", reissue_s=None, fusion="kf",
                          route=None, corpora=("ped", "car", "carshift"), print="repo"),
    "system_pseudo": dict(increments="system", prior="pseudo", reissue_s=None,
                          fusion="kf", route=None, corpora=("ped", "car", "carshift"),
                          print="repo, one sentence (bridge to legacy)",
                          label="naive (onset-only)"),
    "system_pseudo_rx_ci": dict(increments="system", prior="pseudo", reissue_s=5.0,
                                fusion="ci", route=None,
                                corpora=("ped", "car", "carshift"),
                                print="main (headline predictor)"),
    "system_pseudo_rx_naive": dict(increments="system", prior="pseudo", reissue_s=5.0,
                                   fusion="kf", route=None,
                                   corpora=("ped", "car", "carshift"),
                                   print="one sentence in main", label="naive re-issue"),
    "system_route":     dict(increments="system", prior=None, reissue_s=None,
                             fusion="scalar_cross_track", route="prior_drive",
                             corpora=("car",), print="route box"),
    "system_route_osm": dict(increments="system", prior=None, reissue_s=None,
                             fusion="scalar_cross_track", route="osm",
                             corpora=("car",), print="route box"),
    "oracle_route":     dict(increments="system", prior=None, reissue_s=None,
                             fusion="scalar_cross_track", route="oracle",
                             corpora=("ped", "car"), print="route box",
                             label="upper bound"),
    "system_ch8cal":    dict(increments="learned_test", prior=None, reissue_s=None,
                             fusion=None, route=None, corpora=("ped",), print="never",
                             frame="refcourse"),
    # RW3-R11 labelled twins (never headline)
    "system_refcourse": dict(increments="system", prior=None, reissue_s=None, fusion=None,
                             route=None, corpora=("ped", "car", "carshift"), print="repo",
                             frame="refcourse", label="reference-course frame (upper bound, uses truth)"),
    "system_pseudo_rx_ci_refcourse": dict(increments="system", prior="pseudo", reissue_s=5.0,
                             fusion="ci", route=None, corpora=("ped", "car", "carshift"),
                             print="repo", frame="refcourse",
                             label="reference-course frame (upper bound, uses truth)"),
    "system_gyroframe": dict(increments="system", prior=None, reissue_s=None, fusion=None,
                             route=None, corpora=("ped", "car", "carshift"), print="repo",
                             frame="gyro", label="open-loop gyro frame"),
    "system_pseudo_rx_ci_gyroframe": dict(increments="system", prior="pseudo", reissue_s=5.0,
                             fusion="ci", route=None, corpora=("ped", "car", "carshift"), print="repo",
                             frame="gyro", label="open-loop gyro frame"),
    "oracle_route_refcourse": dict(increments="system", prior=None, reissue_s=None,
                             fusion="scalar_cross_track", route="oracle", corpora=("ped", "car"),
                             print="repo", frame="refcourse", label="upper bound, reference-course frame"),
    "oracle_route_gyroframe": dict(increments="system", prior=None, reissue_s=None,
                             fusion="scalar_cross_track", route="oracle", corpora=("ped", "car"),
                             print="repo", frame="gyro", label="upper bound, gyro frame"),
    "system_cvinc_refcourse": dict(increments="cv", prior=None, reissue_s=None, fusion=None,
                             route=None, corpora=("ped",), print="never", frame="refcourse"),
}
for _a, _w in WIRING_SYS.items():
    _w.setdefault("frame", None if _w["increments"] is None else "tracker")

# RW3-R10: deployable car routes were NOT run (they reach about 2 of 6 segments).
STUB_ARMS = {
    "system_route": "NOT RUN (RW3-R10): deployable prior-drive route dropped",
    "system_route_osm": "NOT RUN (RW3-R10): deployable OSM route dropped",
}

ARM_DENOTES_SYS = {
    "WHAT AN ARM IS": "a FILTER RUN over one masked gap, scored in position. system_* "
                      "tokens are filter runs, not forecasters (cf. 09p_horizon).",
    "coast": "the Ch6 inertial coast: no increments, no forecast. IS 09p_case_study "
             "`baseline` (test-pinned).",
    "system": "the complete tracker. ped: + Ch8 learned window increments, sigma "
              "recalibrated by the VALIDATION factor (07_recal_val). car: + CAN wheel "
              "speed through the same increment port (Ch8 rung 3, RW3-J3).",
    "system_r4": "phone in car: + constant-velocity increment at the tracker's own onset "
                 "speed; no CAN bus.",
    "system_ch8cal": "system with Ch8's TEST-derived factor; a cross-check that "
                     "reproduces 07_case_study, never a result.",
    "system_cv": "system + a constant-velocity roll-out of the filter's own posterior "
                 "offered once at onset (legacy `cv` wiring).",
    "system_pseudo": "naive (onset-only): system + the learned head's forecast offered "
                     "ONCE at onset as a plain Kalman pseudo-measurement, cross block "
                     "ignored (legacy `pseudo` wiring, validation inflation).",
    "system_pseudo_rx_ci": "system + the head's forecast RE-ISSUED every 5 s through the "
                           "gap, each packet fused by COVARIANCE INTERSECTION (P/omega, "
                           "R/(1-omega), omega minimising det of the posterior position "
                           "block on [0.05, 0.95]); the gate uses S_CI. Dividing by omega "
                           "inflates the WHOLE covariance (position, velocity, attitude, "
                           "biases and clone rows): conservative by design. No "
                           "head-to-increment cross-covariance exists, so the "
                           "cross-covariance route is not used.",
    "system_pseudo_rx_naive": "naive re-issue: the same re-issued packets as rx_ci, plain "
                              "Kalman update (prices the double count).",
    "oracle_route": "UPPER BOUND: system + a scalar cross-track packet at 1 Hz against the "
                    "scored record's own DP-simplified reference with one seeded lateral "
                    "offset, R = sigma_w^2, offset as a Schmidt-consider bias "
                    "(sigma_b = sigma_cross_val). Leakage L-a..L-c declared.",
}


def roster_hash() -> str:
    """sha256 of the roster and its wiring; pinned by a test so no arm can change
    without amending the protocol (§6.4 test 1)."""
    blob = json.dumps({"roster": list(SYSTEM_ARMS), "wiring": WIRING_SYS},
                      sort_keys=True, default=list)
    return hashlib.sha256(blob.encode()).hexdigest()


# --------------------------------------------------------------------------
# the gap grid, placements, key grammar (§4, §6.4)
# --------------------------------------------------------------------------

GAP_GRID_S = {"ped": (10.0, 30.0, 60.0, 120.0), "car": (5.0, 10.0, 20.0, 30.0),
              "carshift": (5.0, 10.0, 20.0, 30.0)}
GAP_GRID_J7_S = (60.0, 90.0, 120.0)                       # car contrast box, if J7 lands
PLACEMENT = {"ped": dict(start_offset_s=30.0, tail_margin_s=30.0, step_s=15.0,
                         recovery_s=30.0),
             "car": dict(start_offset_s=10.0, tail_margin_s=15.0, step_s=2.5,
                         recovery_s=15.0),
             "carshift": dict(start_offset_s=10.0, tail_margin_s=15.0, step_s=2.5,
                              recovery_s=15.0)}


def dense_grid(record, corpus: str, gap_s: float) -> list:
    """§4: first start = overlap start + offset; last = overlap end - G - margin;
    fixed stride. Computed per record via `dropout.placement_grid` (never hardcoded).
    Snapping to window anchors is the emitter's job (both epochs published)."""
    p = PLACEMENT[corpus]
    return DR.placement_grid(record, gap_s=float(gap_s), step_s=p["step_s"],
                             start_offset_s=p["start_offset_s"],
                             end_margin_s=float(gap_s) + p["tail_margin_s"])


def nonoverlap_subset(starts: Sequence[float], gap_s: float, recovery_s: float) -> list:
    """Indices of a greedy earliest-first subset whose [t0, t0 + G + recovery] windows
    are disjoint (§4/§7: power is counted on this subset)."""
    out, busy_until = [], -np.inf
    for i in np.argsort(np.asarray(starts, float), kind="stable"):
        t0 = float(starts[i])
        if t0 >= busy_until:
            out.append(int(i))
            busy_until = t0 + float(gap_s) + float(recovery_s)
    return sorted(out)


def gap_tag(gap_s: float) -> str:
    """`g60p0s` for 60 s, `g02p5s` for 2.5 s (mirrors the `h2p0s` horizon tag)."""
    whole = int(np.floor(float(gap_s) + 1e-9))
    tenth = int(round((float(gap_s) - whole) * 10))
    return f"g{whole:02d}p{tenth}s"


def key(corpus: str, arm: str, gap_s: float, metric: str, stat: str,
        stratum: Optional[str] = None) -> str:
    """`<corpus>_<arm>__g<GG>p<d>s[__<stratum>]__<metric>__<stat>` (§6.4)."""
    if arm not in SYSTEM_ARMS:
        raise KeyError(arm)
    mid = f"__{stratum}" if stratum else ""
    return f"{corpus}_{arm}__{gap_tag(gap_s)}{mid}__{metric}__{stat}"


# --------------------------------------------------------------------------
# running an arm
# --------------------------------------------------------------------------

@dataclass
class SystemRun:
    arm: str
    res: object
    hook: Optional[CoastingPriorHook]
    gap_s: tuple
    n_increments: int
    fixes_masked: int


def _framed(streams, sname, frame, corpus):
    """RW3-R11. Streams arrive in their NATIVE frame: ped learned/cv in the Ch8 window
    frame (reference course), car can/cv in the gyro frame, plus `<name>_refcourse` for
    the car. `tracker` marks each increment so `SystemEKF` frames it by the tracker's own
    course at window start."""
    import copy
    if frame == "tracker":
        out = []
        for w in streams[sname]:
            w2 = copy.copy(w); w2.frame = "tracker"; out.append(w2)
        return out
    if frame == "refcourse" and corpus != "ped":
        return list(streams[f"{sname}_refcourse"])
    if frame == "gyro" and corpus == "ped":          # RW3-R12: ped native frame is refcourse
        return list(streams[f"{sname}_gyro"])
    return list(streams[sname])


def increments_stream_for(arm: str, corpus: str) -> Optional[str]:
    w = WIRING_SYS[arm]["increments"]
    if w == "system":
        return "learned_val" if corpus == "ped" else "can"
    return w


def run_system_arm(record, cfg, *, arm: str, corpus: str, t_start_s: float,
                   gap_s: float, streams: dict, tuned: Optional[dict] = None,
                   head_forecaster=None, inflate_factor: float = 1.0,
                   ladder: Sequence[float] = C.HORIZON_LADDER_S,
                   reissue_anchors: Optional[Sequence[float]] = None,
                   route: Optional[dict] = None, jitter_forecasts=None) -> SystemRun:
    """One (record, placement, arm) filter run on `SystemEKF`.

    `streams` maps a stream name ("learned_val", "learned_test", "cv", "can") to the
    `WindowIncrement`s ALREADY restricted to this gap. `head_forecaster(t_anchor)` returns
    the head `Forecast` at a window anchor. Onset arms reuse `dropout._forecast_at_onset`
    + `CoastingPriorHook` unchanged; re-issue arms use `ReissuingPriorHook` at
    `reissue_anchors` (the window anchors nearest t0 + 5k); `oracle_route` takes
    `route = dict(poly_ned, offset_m, sigma_w, sigma_b)`.
    """
    from .route import OracleRouteHook
    from .tracker_sys import run_system_tracker
    if arm not in WIRING_SYS:
        raise KeyError(f"{arm!r} is not in the roster {SYSTEM_ARMS}")
    if arm in STUB_ARMS:
        raise NotImplementedError(f"{arm}: {STUB_ARMS[arm]}")
    w = WIRING_SYS[arm]
    if corpus not in w["corpora"]:
        raise ValueError(f"{arm} does not run on {corpus} (protocol §11.2)")
    t_end = float(t_start_s) + float(gap_s)
    kept = dropout_fixes(record.fixes, t_start_s, t_end)
    sname = increments_stream_for(arm, corpus)
    inc = None
    if sname is not None:
        if sname not in streams:
            raise KeyError(f"{arm} needs the {sname!r} increment stream")
        inc = _framed(streams, sname, w["frame"], corpus)
    hook = None
    gate = float(cfg["gate_chi2"])
    if w["prior"] is not None:
        wiring = DR.WIRING[w["prior"]]
        infl = float(inflate_factor) if wiring["inflate"] == "measured" else 1.0
        if wiring["mean_source"] == "head" and head_forecaster is None:
            raise ValueError(f"{arm} needs a head forecaster")
        if w["reissue_s"] is None:
            # the head answers only its window anchors: ask at the snapped onset anchor
            hf0 = (None if head_forecaster is None else
                   (lambda _t, a=float(t_start_s), h=head_forecaster: h(a)))
            make, _r = DR._forecast_at_onset(
                wiring["mean_source"], tuned=dict(tuned or {}),
                head_forecaster=hf0, ladder=tuple(ladder), gap_s=float(gap_s))
            hook = CoastingPriorHook(
                t_onset_s=float(t_start_s), make_forecast=make,
                covariance_mode=wiring["covariance_mode"], t_end_s=t_end,
                gate_chi2=gate, inflate=infl, label=arm, apply=bool(wiring["apply"]))
        else:
            hook = ReissuingPriorHook(
                issue_anchors=list(reissue_anchors), t_end_s=t_end,
                head_forecaster=head_forecaster, tuned=dict(tuned or {}),
                ladder=tuple(ladder), covariance_mode=wiring["covariance_mode"],
                gate_chi2=gate, inflate=infl, fusion=w["fusion"], label=arm)
    elif w["route"] == "oracle":      # all oracle_route* framings
        hook = OracleRouteHook(t_onset_s=float(t_start_s), t_end_s=t_end,
                               gate_chi2=gate, **route)
    if jitter_forecasts is not None and hook is not None and w["prior"] is not None:
        hook = _JitterTap(hook, jitter_forecasts, float(t_start_s), t_end)
    res = run_system_tracker(record, cfg, fixes=kept, prior_hook=hook, increments=inc)
    return SystemRun(arm=arm, res=res, hook=hook, gap_s=(float(t_start_s), t_end),
                     n_increments=0 if inc is None else len(inc),
                     fixes_masked=len(record.fixes) - len(kept))


class ReissuingPriorHook:
    """The head forecast RE-ISSUED through the gap (K1): at the first epoch at or after
    each issue anchor (window anchors nearest t0 + 5k, k = 0, 1, ...), a forecast is made
    from the filter's posterior at that epoch and its rungs are queued; a rung is kept
    only if it falls before the NEXT issue (strictly) and inside the gap, so packets of
    two issues never share an epoch. `fusion` ("ci" or "kf") is stamped on every packet.
    """

    def __init__(self, *, issue_anchors, t_end_s, head_forecaster, tuned, ladder,
                 covariance_mode, gate_chi2, inflate, fusion, label):
        from .integration import forecast_priors
        self._fp = forecast_priors
        self.issue = sorted(float(a) for a in issue_anchors)
        self.t_end = float(t_end_s)
        self.head = head_forecaster
        self.tuned, self.ladder = tuned, tuple(ladder)
        self.mode, self.gate, self.inflate = covariance_mode, gate_chi2, float(inflate)
        self.fusion, self.label = fusion, label
        self.k = 0
        self.offered, self._pending = [], []
        self.n_issues = 0

    def __call__(self, view):
        if self.k < len(self.issue) and view.t >= self.issue[self.k]:
            a = self.issue[self.k]
            nxt = self.issue[self.k + 1] if self.k + 1 < len(self.issue) else self.t_end
            self.k += 1
            remaining = self.t_end - float(view.t)
            if remaining > min(self.ladder) - 1e-9:
                fc = self.head(a)
                make, _r = DR._forecast_at_onset(
                    "head", tuned=self.tuned, head_forecaster=(lambda _t, f=fc: f),
                    ladder=self.ladder, gap_s=remaining)
                pk = self._fp(make(view), np.asarray(view.pos, float).copy(),
                              covariance_mode=self.mode, t_anchor_s=view.t,
                              gate_chi2=self.gate, inflate=self.inflate, label=self.label)
                keep = []
                for q in pk:
                    if q.t < nxt - 1e-9 or (nxt == self.t_end and q.t <= self.t_end):
                        q.fusion = self.fusion
                        keep.append(q)
                self._pending += keep
                self.n_issues += 1
        due = [q for q in self._pending if q.t <= view.t]
        if due:
            self._pending = [q for q in self._pending if q.t > view.t]
            self.offered += due
        return due


class _JitterTap:
    """Wraps a prior hook and records a DIAGNOSTIC forecast at every 1 s window anchor in
    the gap (NOT fused): absolute m_t(h) = filter position at t + head displacement at h,
    for h in {1, 2}. Feeds `scoring_outage.fc_revision_m`."""

    def __init__(self, inner, forecasts: dict, t0: float, t1: float):
        self.inner, self.fc = inner, forecasts
        self.anchors = sorted(a for a in forecasts if t0 - 1e-9 <= a < t1)
        self.rows = []                       # (t_anchor, h, x, y)
        self.offered = getattr(inner, "offered", [])

    def __call__(self, view):
        while self.anchors and view.t >= self.anchors[0]:
            a = self.anchors.pop(0)
            f = self.fc[a]
            for h in (1.0, 2.0):
                k = f.at(h)
                m = np.asarray(view.pos, float)[:2] + np.asarray(f.disp_mean_m[k], float)
                self.rows.append((a, h, m[0], m[1]))
        out = self.inner(view)
        self.offered = getattr(self.inner, "offered", [])
        return out

    @property
    def n_issues(self):
        return getattr(self.inner, "n_issues", 1 if self.offered else 0)


def ci_update(*a, **k):
    from .tracker_sys import ci_update as f
    return f(*a, **k)


def scalar_cross_track_update(*a, **k):
    from .tracker_sys import scalar_cross_track_update as f
    return f(*a, **k)


def reissue_anchors(anchors, t0: float, t1: float, every_s: float = 5.0) -> list:
    """Window anchors nearest t0 + k * every_s, k = 0, 1, ..., strictly inside the gap."""
    a = np.asarray(anchors, float)
    out = []
    k = 0
    while t0 + k * every_s < t1 - 1e-9:
        j = int(np.argmin(np.abs(a - (t0 + k * every_s))))
        if a[j] < t1 and (not out or a[j] > out[-1]):
            out.append(float(a[j]))
        k += 1
    return out


__all__ = ["ARM_DENOTES_SYS", "GAP_GRID_J7_S", "GAP_GRID_S", "PLACEMENT",
           "ReissuingPriorHook", "STUB_ARMS", "SYSTEM_ARMS", "reissue_anchors",
           "SystemRun", "WIRING_SYS", "ci_update", "dense_grid", "gap_tag",
           "increments_stream_for", "key", "nonoverlap_subset", "roster_hash",
           "run_system_arm", "scalar_cross_track_update"]
