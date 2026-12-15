"""Tests for the Ch5 GNSS conditioning module (`sim.gnss_conditioning`): the weighted/
robust position solver, DOP, the five-defense ladder (mask, weight, DOP gate, RAIM
exclusion, Huber), and the per-epoch quality flag. All on the synthetic per-environment
scenario with exact injected truth, fixed seeds, offline + deterministic.
"""
import numpy as np
import pytest

from sim import gnss_conditioning as G


def test_position_solver_recovers_truth_clean():
    sat, pr, el, cn0, pt, mp = G.simulate_gnss_epoch("open_sky", seed=1)
    p, c, resid = G.solve_position(sat, pr)
    assert np.linalg.norm(p - pt) < 5.0            # clean open sky -> metre-level
    assert abs(c - 1000.0) < 5.0                    # clock bias recovered


def test_dop_increases_in_canyon():
    hdops = {}
    for env in ("open_sky", "urban_canyon"):
        hs = [G.dop(G.simulate_gnss_epoch(env, seed=s)[0], np.zeros(3))[1] for s in range(20)]
        hdops[env] = np.median(hs)
    assert hdops["urban_canyon"] > 2.5 * hdops["open_sky"]   # clustered geometry -> high DOP


def test_elevation_cn0_mask_and_weights():
    keep = G.elevation_cn0_mask(np.array([5., 40., 80.]), np.array([25., 45., 50.]),
                                elev_min=10.0, cn0_min=30.0)
    assert list(keep) == [False, True, True]        # low-elev + weak dropped
    w = G.elevation_cn0_weights(np.array([10., 80.]), np.array([40., 40.]))
    assert w[1] > w[0]                              # a high satellite outweighs a low one


def test_raim_excludes_a_biased_satellite():
    sat, pr, el, cn0, pt, mp = G.simulate_gnss_epoch("open_sky", seed=3)
    pr = pr.copy(); pr[0] += 120.0                  # inject a clear NLOS outlier on sat 0
    w = G.elevation_cn0_weights(el, cn0)
    p, c, kept, n_excl = G.raim_fde(sat, pr, w, threshold_m=30.0, max_exclude=2)
    assert not kept[0]                              # the biased satellite is excluded
    assert n_excl >= 1
    assert np.linalg.norm((p - pt)[:2]) < 10.0      # and the fix is rescued


def test_conditioning_cuts_the_tail():
    """The chapter's thesis: the median moves little, the P90 tail shrinks (heavy tail
    is where conditioning earns its keep)."""
    cond = G.GNSSConditioner()
    raw, con = [], []
    for s in range(200):
        sat, pr, el, cn0, pt, mp = G.simulate_gnss_epoch("suburban", seed=1000 + s)
        raw.append(np.linalg.norm((G.solve_position(sat, pr)[0] - pt)[:2]))
        r = cond.condition_epoch(sat, pr, el, cn0)
        if np.isfinite(r.position).all() and r.trust > 0:
            con.append(np.linalg.norm((r.position - pt)[:2]))
    raw, con = np.array(raw), np.array(con)
    assert np.percentile(con, 90) < 0.75 * np.percentile(raw, 90)    # the tail comes in
    assert np.percentile(con, 50) <= np.percentile(raw, 50) + 1.0    # median not made worse


def test_canyon_flags_low_confidence():
    """The module does not invent a fix the geometry never allowed: in a canyon it flags
    most epochs low-confidence (trust 0) rather than reporting confident wrong answers."""
    cond = G.GNSSConditioner()
    flagged = 0
    for s in range(100):
        sat, pr, el, cn0, pt, mp = G.simulate_gnss_epoch("urban_canyon", seed=s)
        r = cond.condition_epoch(sat, pr, el, cn0)
        if (not np.isfinite(r.position).all()) or r.trust == 0.0:
            flagged += 1
    assert flagged > 50                             # the majority are flagged, not trusted


def test_too_few_satellites_no_fix():
    sat, pr, el, cn0, pt, mp = G.simulate_gnss_epoch("open_sky", seed=2)
    r = G.GNSSConditioner().condition_epoch(sat[:3], pr[:3], el[:3], cn0[:3])
    assert not np.isfinite(r.position).all()
    assert (r.flags & G.GNSS_TOO_FEW_SATS) and r.trust == 0.0


def test_quality_flag_and_trust_interface():
    trust = G.gnss_trust(np.array([G.GNSS_OK, G.GNSS_TOO_FEW_SATS, G.GNSS_INCONSISTENT]),
                         np.array([1.5, 1.5, 1.5]))
    assert trust[0] > 0 and trust[1] == 0.0 and trust[2] == 0.0
    # high DOP zeros the trust even without a flag
    assert G.gnss_trust(np.array([G.GNSS_OK]), np.array([12.0]))[0] == 0.0


def test_deterministic():
    a = G.simulate_gnss_epoch("suburban", seed=5)[1]
    b = G.simulate_gnss_epoch("suburban", seed=5)[1]
    assert np.array_equal(a, b)
