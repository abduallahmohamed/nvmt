"""nvmt GNSS signal conditioning -- the standalone pre-fusion GNSS cleaner Ch5 builds
(book/chapters/05-gnss.tex sec:gnss-conditioning), the GNSS counterpart to the inertial
conditioner of Ch4.

The GNSS signal is outlier-prone, biased, and non-Gaussian in harsh environments
(multipath/NLOS add a one-signed range bias, sec:gnss-errors). A Gaussian fusion filter
swallows that whole and reports confidence it has not earned, so the fix is cleaned
BEFORE any filter sees it. The module applies five defenses in order, cheap to involved:

  1. mask by signal quality   -- drop satellites below an elevation or C/N0 cutoff.
  2. weight, don't discard     -- weight each surviving satellite by elevation + C/N0.
  3. gate on geometry          -- reject a fix whose DOP is too weak to trust.
  4. detect + exclude outliers -- residual-based RAIM/FDE: solve, find the satellite whose
                                  pseudorange residual is far from the consensus, drop it, re-solve.
  5. robust estimate           -- a Huber M-estimator so an outlier that slips the gates
                                  still cannot drag the fit (grows linearly, not quadratically).

Output: a cleaned position fix + a per-epoch QUALITY FLAG (trust, rejected-satellite
count, HDOP) that the Ch6 tracker consumes -- the SAME reject-before-you-fuse interface
as the Ch4 inertial conditioner. This is a FIRST, stateless version (each epoch judged
on its own); carrying trust across time is the filter's job (Ch6).

Positioning convention: satellites are 3D points; the receiver solves for position +
clock bias by (robust, weighted) nonlinear least squares on the pseudoranges
rho_i = |p_sat_i - p| + c*dt + error (eq:pseudorange). Distances in metres.
"""
from dataclasses import dataclass, field
from typing import Optional
import numpy as np

# per-epoch GNSS quality flags (bitmask), mirroring sim.conditioning's interface
GNSS_OK = 0
GNSS_SAT_EXCLUDED = 1        # >=1 satellite rejected by RAIM/FDE
GNSS_MASKED = 2             # >=1 satellite dropped by the elevation/C-N0 mask
GNSS_HIGH_DOP = 4           # geometry gate tripped -> low-confidence fix
GNSS_TOO_FEW_SATS = 8       # fewer than 4 usable satellites -> no fix


GNSS_INCONSISTENT = 16      # satellites still disagree after cleaning -> low-confidence fix


def gnss_trust(flags, hdop, hdop_max=6.0):
    """Per-epoch trust in [0,1] for the downstream tracker: 0 if no fix, the geometry is
    beyond `hdop_max`, or the fix stayed inconsistent after cleaning; else a smooth
    1/HDOP-scaled weight (reject-before-you-fuse)."""
    flags = np.asarray(flags); hdop = np.asarray(hdop, float)
    bad = ((flags & GNSS_TOO_FEW_SATS).astype(bool) | (flags & GNSS_INCONSISTENT).astype(bool)
           | (hdop > hdop_max) | ~np.isfinite(hdop))
    return np.where(bad, 0.0, np.clip(1.0 / np.maximum(hdop, 1.0), 0.0, 1.0))


# ---------------------------------------------------------------------------
# defenses 1-2: quality mask and weighting
# ---------------------------------------------------------------------------
def elevation_cn0_mask(elev_deg, cn0_dbhz, elev_min=10.0, cn0_min=30.0):
    """Defense 1: keep only satellites above the elevation cutoff AND the C/N0 cutoff.
    Low, weak satellites are the multipath/NLOS-prone ones -- drop them cheaply."""
    return (np.asarray(elev_deg) >= elev_min) & (np.asarray(cn0_dbhz) >= cn0_min)


def elevation_cn0_weights(elev_deg, cn0_dbhz):
    """Defense 2: per-satellite measurement weight from elevation and C/N0. Standard
    elevation weighting w ~ sin^2(elev) (low satellites down-weighted), scaled by a C/N0
    term so a strong high satellite dominates. Returns weights (not variances)."""
    el = np.radians(np.asarray(elev_deg, float))
    cn0 = np.asarray(cn0_dbhz, float)
    w_el = np.sin(np.maximum(el, np.radians(2.0))) ** 2
    w_cn0 = 10 ** ((cn0 - 40.0) / 10.0)                 # relative to a 40 dB-Hz reference
    return w_el * np.clip(w_cn0, 0.1, 10.0)


# ---------------------------------------------------------------------------
# positioning + geometry (defenses 3-5 build on these)
# ---------------------------------------------------------------------------
def _geometry_matrix(sat_pos, p):
    los = sat_pos - p
    rng = np.linalg.norm(los, axis=1, keepdims=True)
    u = los / rng                                        # unit LOS receiver->satellite
    return np.hstack([-u, np.ones((len(sat_pos), 1))]), rng.ravel()


def dop(sat_pos, p):
    """Dilution of precision from the geometry at receiver position p. Returns
    (GDOP, HDOP, VDOP) -- how much satellite geometry amplifies ranging error into
    position error (sec:gnss-errors). Widely-spread satellites -> low DOP."""
    G, _ = _geometry_matrix(sat_pos, p)
    try:
        Q = np.linalg.inv(G.T @ G)
    except np.linalg.LinAlgError:
        return np.inf, np.inf, np.inf
    d = np.diag(Q)
    gdop = float(np.sqrt(max(d.sum(), 0)))
    hdop = float(np.sqrt(max(d[0] + d[1], 0)))
    vdop = float(np.sqrt(max(d[2], 0)))
    return gdop, hdop, vdop


def solve_position(sat_pos, pseudorange, weights=None, p0=None, iters=10,
                   huber_delta=None):
    """Weighted (optionally Huber-robust) least-squares position + clock-bias fix from
    pseudoranges rho_i = |p_sat_i - p| + c*dt + err. Gauss-Newton on [p(3), c*dt]. With
    `huber_delta` set, re-weights each iteration by the Huber function (defense 5) so a
    large residual grows the cost only linearly. Returns (p, clock, residuals)."""
    pr = np.asarray(pseudorange, float)
    n = len(sat_pos)
    w = np.ones(n) if weights is None else np.asarray(weights, float)
    x = np.zeros(4) if p0 is None else np.array([*p0, 0.0], float)

    def _step(ww):
        G, rng = _geometry_matrix(sat_pos, x[:3])
        resid = pr - (rng + x[3])
        W = np.diag(ww)
        return np.linalg.solve(G.T @ W @ G, G.T @ W @ resid), resid

    # plain weighted Gauss-Newton to convergence first (stable)
    for _ in range(iters):
        try:
            dx, resid = _step(w)
        except np.linalg.LinAlgError:
            break
        x = x + dx
        if np.linalg.norm(dx[:3]) < 1e-4:
            break
    # then, if requested, a few Huber IRLS refinement steps on the CONVERGED residuals
    # (grow the cost only linearly past `huber_delta` robust deviations) -- done after
    # convergence so a large transient residual cannot destabilize the fit.
    if huber_delta is not None:
        for _ in range(5):
            _, rng = _geometry_matrix(sat_pos, x[:3])
            resid = pr - (rng + x[3])
            # floor the robust scale at the pseudorange noise level (~3 m): on a clean
            # geometry the MAD collapses toward zero, which would make the Huber weight
            # tiny good-satellite residuals as outliers and wreck a perfectly good fix.
            s = max(1.4826 * np.median(np.abs(resid - np.median(resid))), 3.0)
            r = np.abs(resid) / s
            ww = w * np.where(r <= huber_delta, 1.0, huber_delta / np.maximum(r, 1e-9))
            try:
                dx, _ = _step(ww)
            except np.linalg.LinAlgError:
                break
            x = x + dx
            if np.linalg.norm(dx[:3]) < 1e-4:
                break
    _, rng = _geometry_matrix(sat_pos, x[:3])
    resid = pr - (rng + x[3])
    return x[:3], x[3], resid


def raim_fde(sat_pos, pseudorange, weights, threshold_m=30.0, max_exclude=2, huber_delta=None):
    """Defense 4: residual-based RAIM/FDE. Solve, then if the largest normalized residual
    exceeds `threshold_m`, drop that satellite and re-solve, up to `max_exclude` times
    (needs redundancy: a 5th satellite to detect, a 6th to exclude and keep a fix).
    Returns (p, clock, kept_mask, n_excluded)."""
    sat_pos = np.asarray(sat_pos, float); pr = np.asarray(pseudorange, float)
    keep = np.ones(len(pr), bool)
    n_excl = 0
    # detection uses a ROBUST (Huber) solve so a single outlier does not drag the fit
    # and inflate the residual scale that judges it (the classic masking effect: a plain
    # solve spreads the bias across every residual, hiding the culprit). With Huber the
    # outlier is down-weighted, its residual shows the full bias, and it stands out.
    hd = huber_delta if huber_delta is not None else 1.5
    while n_excl < max_exclude:
        idx = np.where(keep)[0]
        if len(idx) < 5:                                # need a spare to test the others
            break
        p, c, resid = solve_position(sat_pos[idx], pr[idx], weights[idx], huber_delta=hd)
        s = max(1.4826 * np.median(np.abs(resid - np.median(resid))), 3.0)
        worst = int(np.argmax(np.abs(resid)))
        # exclude only a CLEAR outlier: large in metres AND far above the residual spread
        if np.abs(resid[worst]) > threshold_m and np.abs(resid[worst]) > 5.0 * s and len(idx) > 5:
            keep[idx[worst]] = False; n_excl += 1
        else:
            break
    idx = np.where(keep)[0]
    p, c, _ = solve_position(sat_pos[idx], pr[idx], weights[idx], huber_delta=huber_delta)
    return p, c, keep, n_excl


# ---------------------------------------------------------------------------
# the conditioning pipeline: the five defenses in order
# ---------------------------------------------------------------------------
@dataclass
class GNSSConditioningConfig:
    elev_min_deg: float = 10.0
    cn0_min_dbhz: float = 30.0
    hdop_max: float = 6.0
    raim_threshold_m: float = 30.0
    raim_max_exclude: int = 2
    huber_delta: float = 1.5
    max_resid_rms_m: float = 12.0        # post-fit consistency: flag a fix whose satellites
    use_mask: bool = True                #   still disagree by more than this after cleaning
    use_weighting: bool = True
    use_dop_gate: bool = True
    use_raim: bool = True
    use_huber: bool = True


@dataclass
class GNSSFixResult:
    position: np.ndarray           # (3,) cleaned position fix, NaN if no fix
    clock_bias: float
    hdop: float
    vdop: float
    n_used: int
    n_excluded: int
    n_masked: int
    flags: int
    resid_rms: float = 0.0

    @property
    def trust(self):
        return float(gnss_trust(np.array([self.flags]), np.array([self.hdop]))[0])


class GNSSConditioner:
    """Config-driven GNSS conditioner: raw per-satellite measurements for one epoch in ->
    cleaned fix + quality flag out, applying the five defenses in order. Stateless."""

    def __init__(self, config: Optional[GNSSConditioningConfig] = None):
        self.cfg = config or GNSSConditioningConfig()

    def condition_epoch(self, sat_pos, pseudorange, elev_deg, cn0_dbhz) -> GNSSFixResult:
        cfg = self.cfg
        sat_pos = np.asarray(sat_pos, float); pr = np.asarray(pseudorange, float)
        elev = np.asarray(elev_deg, float); cn0 = np.asarray(cn0_dbhz, float)
        flags = GNSS_OK
        # (1) mask
        if cfg.use_mask:
            keep = elevation_cn0_mask(elev, cn0, cfg.elev_min_deg, cfg.cn0_min_dbhz)
        else:
            keep = np.ones(len(pr), bool)
        n_masked = int((~keep).sum())
        if n_masked:
            flags |= GNSS_MASKED
        sat_pos, pr, elev, cn0 = sat_pos[keep], pr[keep], elev[keep], cn0[keep]
        if len(pr) < 4:
            return GNSSFixResult(np.full(3, np.nan), np.nan, np.inf, np.inf, len(pr), 0,
                                 n_masked, flags | GNSS_TOO_FEW_SATS, np.inf)
        # (2) weight
        w = elevation_cn0_weights(elev, cn0) if cfg.use_weighting else np.ones(len(pr))
        # (4)+(5) RAIM/FDE with a robust (Huber) inner solve
        hd = cfg.huber_delta if cfg.use_huber else None
        if cfg.use_raim:
            p, c, kept, n_excl = raim_fde(sat_pos, pr, w, cfg.raim_threshold_m,
                                          cfg.raim_max_exclude, huber_delta=hd)
        else:
            p, c, _ = solve_position(sat_pos, pr, w, huber_delta=hd)
            kept = np.ones(len(pr), bool); n_excl = 0
        if n_excl:
            flags |= GNSS_SAT_EXCLUDED
        # (3) geometry gate on the surviving set
        gdop, hdop, vdop = dop(sat_pos[kept], p)
        if cfg.use_dop_gate and hdop > cfg.hdop_max:
            flags |= GNSS_HIGH_DOP
        # post-fit consistency: satellites still disagreeing after cleaning => low confidence
        _, rng = _geometry_matrix(sat_pos[kept], p)
        resid = pr[kept] - (rng + c)
        resid_rms = float(np.sqrt(np.mean(resid ** 2)))
        if resid_rms > cfg.max_resid_rms_m:
            flags |= GNSS_INCONSISTENT
        return GNSSFixResult(p, c, hdop, vdop, int(kept.sum()), n_excl, n_masked, flags, resid_rms)


# ---------------------------------------------------------------------------
# synthetic per-environment GNSS scenario (injected truth) -- open/suburban/urban.
# Real GSDC-2021 per-satellite raw data is the intended anchor (owed once the loader
# lands); this validates the ladder on exact truth + a controlled multipath model.
# ---------------------------------------------------------------------------
ENVIRONMENTS = {
    # Multi-constellation counts (GPS+Galileo+GLONASS+BeiDou): even a canyon leaves several.
    #                n_sats  el_min  multipath_frac  multipath_bias_m  noise_m  visible_az_span_deg
    "open_sky":     (16,     10.0,   0.03,           25.0,             1.0,     360.0),
    "suburban":     (12,     20.0,   0.15,           45.0,             2.0,     280.0),
    "urban_canyon": (8,      35.0,   0.35,           80.0,             4.0,     110.0),  # clustered -> high DOP
}


def _sat_positions(az_deg, el_deg, R=2.02e7):
    az = np.radians(az_deg); el = np.radians(el_deg)
    return np.stack([R * np.cos(el) * np.cos(az), R * np.cos(el) * np.sin(az),
                     R * np.sin(el)], axis=1)


def simulate_gnss_epoch(env="suburban", seed=0, receiver=np.zeros(3), clock_m=1000.0):
    """One epoch of per-satellite GNSS measurements for an environment: satellite
    geometry (canyon = few, clustered, high in a narrow azimuth strip -> high DOP),
    pseudoranges = true range + clock + Gaussian noise + one-signed multipath bias on a
    fraction of satellites (heavy-tailed, biased -- the non-Gaussian signature). Returns
    (sat_pos, pseudorange, elev_deg, cn0_dbhz, truth_position, is_multipath)."""
    n, el_min, mp_frac, mp_bias, noise, az_span = ENVIRONMENTS[env]
    rng = np.random.default_rng(seed)
    az = rng.uniform(0, az_span, n) + rng.uniform(0, 360 - az_span)   # canyon: narrow strip
    el = rng.uniform(el_min, 85.0, n)
    sat_pos = _sat_positions(az, el)
    p_true = np.asarray(receiver, float)
    rng_true = np.linalg.norm(sat_pos - p_true, axis=1)
    cn0 = np.clip(52 - (85 - el) * 0.25 + rng.normal(0, 1.5, n), 20, 52)   # low sats weaker
    sat_noise = noise / np.sin(np.radians(np.maximum(el, 5.0)))            # low sats noisier
    pr = rng_true + clock_m + rng.normal(0, 1.0, n) * sat_noise
    is_mp = rng.random(n) < mp_frac
    pr[is_mp] += rng.uniform(0.3, 1.0, is_mp.sum()) * mp_bias              # one-signed bias
    cn0[is_mp] -= rng.uniform(3, 10, is_mp.sum())                         # multipath sats read weaker
    return sat_pos, pr, el, cn0, p_true, is_mp
