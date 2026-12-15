#!/usr/bin/env python3
"""Ch10 cold start -- why "which side of the street am I on?" is a GEOMETRY question,
not a noise question (`sec:cs-tiers`, the side-of-street tier of CH10-R3).

Maestro ruling CH10-R3 (from Nova's scan, Q1): shadow matching is taught as the
PRINCIPLE with its citations, and the runnable artifact is a satellite-visibility
geometry demo. NO 3D city model, and none is needed -- the claim under test is
structural, so a straight canyon with two facades is the whole model:

    a satellite whose line of sight runs ALONG the street is unobstructed at almost
    any elevation, because there is no facade in its way; a satellite ACROSS the
    street has to clear a building. So an urban canyon does not attenuate the signal
    set evenly, it FILTERS IT BY AZIMUTH -- and the surviving set carries information
    mostly along the street. Cross-street error is therefore what the geometry leaves
    unconstrained, which is why averaging for longer does not fix it and a building
    model does.

This script measures that rather than asserting it, and it carries its own control:
with the building height set to zero the same code must report NO preferred
direction. If the open-sky control ever showed anisotropy, the finding would be an
artifact of the street frame rather than a property of the canyon.

Reuses the book's existing constellation geometry (`sim.gnss_constellation`, Ch9)
rather than inventing a sky: same Walker 24/6/2, same line-of-sight convention, same
`horizontal_information_geometry`. Disclosed synthetic constellation (a textbook
idealization, not a broadcast almanac) -- but nothing here depends on which
satellites are up, only on how azimuth filtering reshapes whatever set is.

Run:  python3 book/code/ch10/10_canyon_visibility.py    [NVMT_FAST=1]
Emits: book/figures/data/10_canyon_visibility{,_fast}.npz + .prov.json
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
sys.path.insert(0, str(CODE))
from sim import cache                                              # noqa: E402
from sim.gnss_constellation import (Constellation, anchor_frame,   # noqa: E402
                                    dop_from_los_ned,
                                    horizontal_information_geometry,
                                    transmit_geometry)

DATA_DIR = cache.DATA_DIR
IN_DIR = CODE.parent / "figures" / "data"
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SUFFIX = "_fast" if FAST else ""

# A mid-latitude urban site. Only the latitude matters (it sets which part of the sky
# is empty); the longitude is a phase.
LAT_DEG, LON_DEG, H_M = 48.85, 2.35, 60.0
BASE_MASK_DEG = 5.0          # the receiver's own elevation mask, before any building
SIGMA_PR_M = 5.0             # per-pseudorange 1-sigma, for turning DOP into metres
STREET_W_M = 20.0            # facade-to-facade street width
SIDE_OF_STREET_TIER_M = 5.0  # the tier this demo is about (CH10-R3 named tiers)


MIN_PAIR_SEPARATION_DEG = 0.5      # two satellites closer than this are one line of sight


def _first_nondegenerate_epoch(const, p_rx, C_e_n, epochs, mask_deg=BASE_MASK_DEG,
                               min_sep_deg=MIN_PAIR_SEPARATION_DEG):
    """The first epoch at which no two satellites above the horizon mask share a line of
    sight, plus the minimum pairwise separation actually achieved there.

    Raises rather than falling back: a figure that silently drew a degenerate sky would
    be worse than one that did not build.
    """
    best_t, best_sep = None, -1.0
    for t in epochs:
        tg = transmit_geometry(const, float(t), p_rx, C_e_n=C_e_n)
        up = np.asarray(tg.elevation_deg, float) > mask_deg
        u = np.asarray(tg.los_ned, float)[up]
        if len(u) < 2:
            continue
        cos = np.clip(u @ u.T, -1.0, 1.0)
        # the diagonal is each satellite against ITSELF; filling it with +1 would make
        # arccos 0 and hand the minimum back every time, which is how this guard failed
        # on its first run. -1 maps the self-pairs to 180 deg so they cannot win.
        np.fill_diagonal(cos, -1.0)
        sep = float(np.degrees(np.arccos(cos)).min())
        if sep > best_sep:
            best_t, best_sep = float(t), sep
        if sep >= min_sep_deg:
            return float(t), sep
    raise RuntimeError(
        f"no swept epoch has all visible satellites separated by >= {min_sep_deg} deg "
        f"(best was {best_sep:.4f} deg at t={best_t}); the constellation is degenerate "
        f"over this whole span and the figure must not be drawn from it")


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(CODE), text=True).strip()
    except Exception:
        return "unknown"


# --------------------------------------------------------------------------
def canyon_visible(az_deg, el_deg, street_bearing_deg, width_m, height_m,
                   cross_offset_m=0.0, base_mask_deg=BASE_MASK_DEG):
    """Which satellites clear the facades of a straight street canyon.

    The model is two infinite vertical walls of height `height_m`, parallel to
    `street_bearing_deg`, separated by `width_m`, with the receiver at
    `cross_offset_m` from the centreline (positive toward the +90 deg side).

    A line of sight at azimuth `az` leaves the receiver on a ground track making an
    angle phi = az - street_bearing with the street. Its CROSS-street progress per
    metre of ground track is |sin phi|, so it reaches the facade after a ground
    distance d_perp / |sin phi|, and the building blocks it unless

        tan(elevation) >= height * |sin phi| / d_perp.

    Two limits are the whole point of the figure. As phi -> 0 (a satellite up or down
    the street) the required elevation goes to zero: the canyon does not obstruct it
    at all. As phi -> 90 deg (across the street) the requirement is at its harshest,
    and for a tall enough canyon no satellite in that direction survives.
    """
    az = np.radians(np.asarray(az_deg, float))
    el = np.radians(np.asarray(el_deg, float))
    phi = az - np.radians(street_bearing_deg)
    s = np.sin(phi)
    # distance from the receiver to the facade the ground track is heading toward
    d_perp = np.where(s >= 0.0, width_m / 2.0 - cross_offset_m,
                      width_m / 2.0 + cross_offset_m)
    d_perp = np.maximum(d_perp, 1e-6)
    need_tan = height_m * np.abs(s) / d_perp
    return (el > np.radians(base_mask_deg)) & (np.tan(el) >= need_tan)


def street_frame_sigma(los_ned, street_bearing_deg, sigma_pr_m=SIGMA_PR_M):
    """Along-street and cross-street position 1-sigma (metres) from a visible set.

    Standard least-squares geometry: with `G = [-u_N, -u_E, -u_D, 1]` per satellite,
    the position+clock covariance is `sigma_pr^2 (G^T G)^-1`. The horizontal 2x2 block
    is then rotated into the street frame. Needs at least four satellites and a
    non-singular G; below that it returns NaN, which is the honest answer and is what
    `n_epochs_unsolvable` counts.
    """
    u = np.asarray(los_ned, float)
    if len(u) < 4:
        return float("nan"), float("nan"), 0
    G = np.hstack([-u, np.ones((len(u), 1))])
    try:
        Q = np.linalg.inv(G.T @ G)
    except np.linalg.LinAlgError:
        return float("nan"), float("nan"), len(u)
    if not np.all(np.isfinite(Q)) or np.linalg.cond(G.T @ G) > 1e12:
        return float("nan"), float("nan"), len(u)
    Ph = sigma_pr_m**2 * Q[:2, :2]                    # North/East block
    psi = np.radians(street_bearing_deg)
    # rows: along-street unit vector, cross-street unit vector, both in (N, E)
    Rst = np.array([[np.cos(psi), np.sin(psi)],
                    [-np.sin(psi), np.cos(psi)]])
    Pst = Rst @ Ph @ Rst.T
    if Pst[0, 0] < 0 or Pst[1, 1] < 0:
        return float("nan"), float("nan"), len(u)
    return float(np.sqrt(Pst[0, 0])), float(np.sqrt(Pst[1, 1])), len(u)


def _reproduce_ch9_number():
    """Before building on a peer's function, reproduce a number they already
    published with it (my standing rule -- a consumer once read this function's
    third field as an anisotropy and published a plausible number pointing the
    wrong way). Ch9 publishes `horizontal_information_anisotropy` per epoch and
    the two lines of sight of its worked epoch; the two must agree."""
    p = IN_DIR / "09_partial_visibility.npz"
    if not p.exists():
        return None
    z = np.load(p, allow_pickle=True)
    k = int(z["headline__ellipse_epoch_index"])
    published = float(z["horizontal_information_anisotropy"][k])
    mine = float(horizontal_information_geometry(z["ellipse_los_ned"]).anisotropy)
    rel = abs(mine - published) / published
    assert rel < 1e-3, (f"cannot reproduce Ch9's published anisotropy at epoch {k}: "
                        f"{published} vs {mine} (rel {rel:.2e}) -- do not build on this "
                        f"function until that is understood")
    print(f"  cross-check: Ch9's published horizontal-information anisotropy at its "
          f"worked epoch is {published:.6f}; recomputed here {mine:.6f} "
          f"(rel {rel:.1e}). Same function, same convention.")
    return published, mine, rel


# --------------------------------------------------------------------------
def sweep(const, p_rx, C_e_n, epochs_s, street_bearings, height_m,
          cross_offset_m=0.0):
    """One (canyon height, receiver offset) configuration over every epoch and every
    street bearing. Returns per-configuration aggregates plus the raw arrays the
    figure needs."""
    n_vis, sig_along, sig_cross, along_frac, anis = [], [], [], [], []
    align = []          # |cos| between the BEST-constrained information axis and the street
    n_unsolvable = 0
    for t in epochs_s:
        tg = transmit_geometry(const, float(t), p_rx, C_e_n=C_e_n)
        for psi in street_bearings:
            vis = canyon_visible(tg.azimuth_deg, tg.elevation_deg, psi,
                                 STREET_W_M, height_m, cross_offset_m)
            n_vis.append(int(vis.sum()))
            u = tg.los_ned[vis]
            a, c, n = street_frame_sigma(u, psi)
            if not np.isfinite(a):
                n_unsolvable += 1
            sig_along.append(a)
            sig_cross.append(c)
            # how much of the surviving set runs ALONG the street: |phi| within 30 deg
            if vis.any():
                phi = np.radians(tg.azimuth_deg[vis] - psi)
                # fold onto [0, 90]: a satellite behind you along the street is still
                # along the street
                dev = np.degrees(np.arcsin(np.clip(np.abs(np.sin(phi)), 0, 1)))
                along_frac.append(float(np.mean(dev <= 30.0)))
                if len(u) >= 2:
                    hi = horizontal_information_geometry(u)
                    anis.append(float(hi.anisotropy))
                    # THE structural claim, in one number and defined at any satellite
                    # count (which is why it, and not DOP, is the primary metric here):
                    # is the BEST-constrained horizontal direction the street axis? If
                    # so the WORST-constrained one is the street normal, i.e. the
                    # cross-street direction, by orthogonality. |cos| of the angle
                    # between them: 1 = perfectly aligned with the street, 0 = aligned
                    # across it. The null is NOT 0 -- for a uniformly random axis the
                    # median |cos| is cos(45 deg) = 0.7071, and that is the number an
                    # isotropic sky must produce. Published as `..._null` beside it so
                    # nobody reads 0.75 as "strongly aligned".
                    align.append(float(abs(np.cos(np.radians(hi.azimuth_deg - psi)))))
                else:
                    anis.append(float("nan"))
                    align.append(float("nan"))
            else:
                along_frac.append(float("nan"))
                anis.append(float("nan"))
                align.append(float("nan"))
    n_vis = np.asarray(n_vis, float)
    sig_along = np.asarray(sig_along, float)
    sig_cross = np.asarray(sig_cross, float)
    align = np.asarray(align, float)
    ratio = sig_cross / sig_along
    return {
        "height_m": float(height_m),
        "aspect_h_over_w": float(height_m / STREET_W_M),
        "cross_offset_m": float(cross_offset_m),
        "n_configs": int(n_vis.size),
        "n_epochs_unsolvable": int(n_unsolvable),
        "n_visible_median": float(np.median(n_vis)),
        "n_visible_min": float(n_vis.min()), "n_visible_max": float(n_vis.max()),
        "sigma_along_p50_m": float(np.nanmedian(sig_along)),
        "sigma_cross_p50_m": float(np.nanmedian(sig_cross)),
        "sigma_cross_p90_m": float(np.nanpercentile(sig_cross, 90)),
        "cross_over_along_p50_x": float(np.nanmedian(ratio)),
        "cross_over_along_p90_x": float(np.nanpercentile(ratio, 90)),
        "along_street_frac_of_visible_p50": float(np.nanmedian(along_frac)),
        "horizontal_anisotropy_p50": float(np.nanmedian(anis)),
        "major_axis_street_alignment_p50": float(np.nanmedian(align)),
        "major_axis_street_alignment_p90": float(np.nanpercentile(align, 90)),
        "major_axis_street_alignment_isotropic_null": float(np.cos(np.pi / 4)),
        "n_configs_with_alignment": int(np.isfinite(align).sum()),
        "frac_epochs_cross_sigma_under_tier": float(
            np.mean(np.nan_to_num(sig_cross, nan=np.inf) < SIDE_OF_STREET_TIER_M)),
        "frac_epochs_along_sigma_under_tier": float(
            np.mean(np.nan_to_num(sig_along, nan=np.inf) < SIDE_OF_STREET_TIER_M)),
        "_sig_along": sig_along, "_sig_cross": sig_cross, "_n_vis": n_vis,
        "_align": np.asarray(align, float),
    }


def main():
    n_epochs = 12 if FAST else 96
    n_bearings = 6 if FAST else 24
    heights = [0.0, 5.0, 10.0, 20.0, 40.0, 80.0] if not FAST else [0.0, 20.0, 80.0]

    const = Constellation()
    p_rx, C_e_n = anchor_frame(LAT_DEG, LON_DEG, H_M)
    # a whole sidereal-ish half day, so the result is not one lucky sky
    epochs_s = np.linspace(0.0, 43200.0, n_epochs, endpoint=False)
    street_bearings = np.linspace(0.0, 180.0, n_bearings, endpoint=False)

    print(f"Ch10 canyon visibility  (FAST={FAST})")
    print(f"  site {LAT_DEG} N {LON_DEG} E, Walker 24/6/2 (synthetic), "
          f"{n_epochs} epochs over 12 h x {n_bearings} street bearings "
          f"= {n_epochs * n_bearings} configurations per canyon height")
    print(f"  street width {STREET_W_M:.0f} m, receiver elevation mask "
          f"{BASE_MASK_DEG:.0f} deg, sigma_pseudorange {SIGMA_PR_M:.0f} m")
    repro = _reproduce_ch9_number()

    print("\nCANYON SWEEP -- the control is the first row: with no buildings the same "
          "code\n  must find NO preferred direction (cross/along ratio ~ 1).")
    print(f"{'H (m)':>7} {'H/W':>6} {'n_vis':>7} {'sig_along':>10} {'sig_cross':>10} "
          f"{'cross/along':>12} {'along-sat frac':>15} {'anis':>7} {'align':>7} {'unsolv':>7}")
    rows = []
    for h in heights:
        r = sweep(const, p_rx, C_e_n, epochs_s, street_bearings, h)
        rows.append(r)
        print(f"{h:7.0f} {r['aspect_h_over_w']:6.2f} {r['n_visible_median']:7.1f} "
              f"{r['sigma_along_p50_m']:10.2f} {r['sigma_cross_p50_m']:10.2f} "
              f"{r['cross_over_along_p50_x']:12.2f} "
              f"{r['along_street_frac_of_visible_p50']:15.3f} "
              f"{r['horizontal_anisotropy_p50']:7.2f} "
              f"{r['major_axis_street_alignment_p50']:7.3f} "
              f"{r['n_epochs_unsolvable']:4d}/{r['n_configs']:<4d}")

    open_sky = rows[0]
    assert abs(open_sky["cross_over_along_p50_x"] - 1.0) < 0.15, (
        f"the open-sky CONTROL shows anisotropy {open_sky['cross_over_along_p50_x']:.3f}; "
        f"with no buildings there is no street, so any departure from 1 means the street "
        f"frame itself is manufacturing the result")
    print(f"\n  CONTROL PASSES: with no buildings the cross/along ratio is "
          f"{open_sky['cross_over_along_p50_x']:.3f} -- the street frame invents nothing.")

    # ---- the cold-start question this exists to answer ---------------------
    print(f"\nSIDE-OF-STREET TIER -- can the geometry alone put you on the right side of "
          f"a {STREET_W_M:.0f} m street\n  (i.e. is the cross-street 1-sigma under "
          f"{SIDE_OF_STREET_TIER_M:.0f} m)?")
    print(f"{'H (m)':>7} {'H/W':>6} | {'frac epochs cross<tier':>23} "
          f"{'frac epochs along<tier':>23}")
    for r in rows:
        print(f"{r['height_m']:7.0f} {r['aspect_h_over_w']:6.2f} | "
              f"{r['frac_epochs_cross_sigma_under_tier']:23.3f} "
              f"{r['frac_epochs_along_sigma_under_tier']:23.3f}")

    # ---- being on one side of the street is itself asymmetric --------------
    # A receiver standing against one facade sees over that facade at a lower
    # elevation than over the far one. Same canyon, different visible set.
    print("\nRECEIVER OFFSET -- the same canyon read from the centre, and from 1 m off "
          "each facade (H = 20 m).\n  A canyon with equal facades, swept over every street "
          "bearing, is SYMMETRIC by construction,\n  so the two sides must come out "
          "statistically identical -- and they do. That is not the\n  claim. The claim is "
          "that at a GIVEN epoch the two sides see DIFFERENT satellites, which is\n  what "
          "shadow matching exploits, and that is measured separately below.")
    print(f"{'offset (m)':>11} {'n_vis':>7} {'anis':>8} {'align':>7} "
          f"{'along-sat frac':>15} {'solvable':>10}")
    off_rows = []
    for off in (-(STREET_W_M / 2 - 1.0), 0.0, (STREET_W_M / 2 - 1.0)):
        r = sweep(const, p_rx, C_e_n, epochs_s, street_bearings, 20.0, off)
        off_rows.append(r)
        print(f"{off:11.1f} {r['n_visible_median']:7.1f} "
              f"{r['horizontal_anisotropy_p50']:8.2f} "
              f"{r['major_axis_street_alignment_p50']:7.3f} "
              f"{r['along_street_frac_of_visible_p50']:15.3f} "
              f"{1 - r['n_epochs_unsolvable'] / r['n_configs']:10.3f}")

    # ---- the shadow-matching observable ------------------------------------
    # Aggregate statistics cannot show this and it would be easy to claim from the
    # offset table above, which is symmetric by construction. The question shadow
    # matching actually asks is whether, at ONE epoch, the set of satellites you can
    # see from one side of the street differs from the set you would see from the
    # other. If the sets are identical the side of the street is unobservable no
    # matter how good the receiver is; if they differ, visibility carries the
    # cross-street information the ranging geometry does not.
    print("\nSHADOW-MATCHING OBSERVABLE -- at a given epoch, do the two sides of the "
          "street see\n  DIFFERENT satellites? (per configuration, H = 20 m, receiver "
          "1 m off each facade)")
    off_a, off_b = -(STREET_W_M / 2 - 1.0), (STREET_W_M / 2 - 1.0)
    n_diff, n_tot, differ, jac = 0, 0, [], []
    both, disjoint, n_a, n_b = [], [], [], []
    for t in epochs_s:
        tg_t = transmit_geometry(const, float(t), p_rx, C_e_n=C_e_n)
        for psi in street_bearings:
            va = canyon_visible(tg_t.azimuth_deg, tg_t.elevation_deg, psi,
                                STREET_W_M, 20.0, off_a)
            vb = canyon_visible(tg_t.azimuth_deg, tg_t.elevation_deg, psi,
                                STREET_W_M, 20.0, off_b)
            d = int((va != vb).sum())
            union = int((va | vb).sum())
            inter = int((va & vb).sum())
            n_tot += 1
            n_diff += int(d > 0)
            differ.append(float(d))
            jac.append(float(d / union) if union else float("nan"))
            # A DISJOINT pair is only interesting if BOTH sides actually see
            # something: "we see different satellites" is vacuous when one side
            # sees none. Publish that denominator with the claim.
            both.append(bool(va.any() and vb.any()))
            disjoint.append(bool(inter == 0))
            n_a.append(int(va.sum())); n_b.append(int(vb.sum()))
    frac_differ = n_diff / n_tot
    print(f"  the visible SET differs between the two sides in "
          f"{frac_differ * 100:.1f} % of {n_tot} configurations; "
          f"median {np.median(differ):.1f} satellites differ, "
          f"mean {np.mean(differ):.2f}; median symmetric-difference-over-union "
          f"{np.nanmedian(jac):.3f}.")
    both = np.asarray(both); disjoint = np.asarray(disjoint)
    frac_both = float(both.mean())
    frac_disj_given_both = (float(disjoint[both].mean()) if both.any() else float("nan"))
    print(f"  DENOMINATOR, because 'the sets differ' is vacuous when one side sees "
          f"nothing: both sides see\n  at least one satellite in {frac_both * 100:.1f} % of "
          f"configurations (median count {np.median(n_a):.0f} and {np.median(n_b):.0f} per "
          f"side), and\n  RESTRICTED TO THOSE, the two sets are entirely DISJOINT in "
          f"{frac_disj_given_both * 100:.1f} % of them.")
    print("  That difference IS the cross-street information. It is carried by WHICH "
          "satellites are\n  visible, not by their ranges -- which is why a building "
          "model recovers what averaging cannot.")
    arrays_sm = {
        "shadowmatch_H20m__frac_configs_visible_set_differs": np.float64(frac_differ),
        "shadowmatch_H20m__n_configs": np.float64(n_tot),
        "shadowmatch_H20m__n_sats_differing_median": np.float64(np.median(differ)),
        "shadowmatch_H20m__n_sats_differing_mean": np.float64(np.mean(differ)),
        "shadowmatch_H20m__n_sats_differing_max": np.float64(np.max(differ)),
        "shadowmatch_H20m__symmetric_difference_over_union_median": np.float64(np.nanmedian(jac)),
        "shadowmatch_H20m__offsets_m": np.array([off_a, off_b], float),
        "shadowmatch_H20m__height_m": np.float64(20.0),
        "shadowmatch_H20m__frac_configs_both_sides_nonempty": np.float64(frac_both),
        "shadowmatch_H20m__frac_disjoint_given_both_nonempty": np.float64(frac_disj_given_both),
        "shadowmatch_H20m__n_visible_median_side_a": np.float64(np.median(n_a)),
        "shadowmatch_H20m__n_visible_median_side_b": np.float64(np.median(n_b)),
    }

    # ---- the azimuth filter itself, for the figure --------------------------
    tg = transmit_geometry(const, float(epochs_s[0]), p_rx, C_e_n=C_e_n)
    psi_fig = 0.0                                  # a North-South street, for drawing
    fig_vis = {h: canyon_visible(tg.azimuth_deg, tg.elevation_deg, psi_fig,
                                 STREET_W_M, h) for h in (0.0, 20.0, 80.0)}

    arrays = {
        "fig_sky_azimuth_deg": np.asarray(tg.azimuth_deg, float),
        "fig_sky_elevation_deg": np.asarray(tg.elevation_deg, float),
        "fig_street_bearing_deg": np.float64(psi_fig),
        "fig_epoch_t_s": np.float64(epochs_s[0]),
    }
    for h, m in fig_vis.items():
        arrays[f"fig_visible_H{int(h)}m"] = np.asarray(m, bool)
    # the mask CURVE the figure draws: required elevation vs azimuth
    az_grid = np.linspace(-180.0, 180.0, 721)
    for h in (5.0, 20.0, 80.0):
        need = np.degrees(np.arctan(h * np.abs(np.sin(np.radians(az_grid - psi_fig)))
                                    / (STREET_W_M / 2.0)))
        arrays[f"fig_mask_elevation_deg_H{int(h)}m"] = need
    arrays["fig_mask_azimuth_deg"] = az_grid

    arrays.update(arrays_sm)
    for r in rows:
        tag = f"H{int(r['height_m'])}m"
        for k, v in r.items():
            if k.startswith("_"):
                continue
            arrays[f"canyon_{tag}__{k}"] = np.float64(v)
        arrays[f"canyon_{tag}__sigma_cross_m"] = r["_sig_cross"]
        arrays[f"canyon_{tag}__sigma_along_m"] = r["_sig_along"]
    for r in off_rows:
        tag = f"off{int(round(r['cross_offset_m']))}m"
        for k, v in r.items():
            if k.startswith("_"):
                continue
            arrays[f"offset_{tag}__{k}"] = np.float64(v)
    arrays["canyon_json"] = json.dumps(
        [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows])
    arrays["offset_json"] = json.dumps(
        [{k: v for k, v in r.items() if not k.startswith("_")} for r in off_rows])

    # headline scalars
    tall = max(rows, key=lambda r: r["height_m"])
    typ = next(r for r in rows if r["height_m"] == 20.0)
    arrays["headline__open_sky_cross_over_along_x"] = np.float64(
        open_sky["cross_over_along_p50_x"])
    arrays["headline__open_sky_n_visible_median"] = np.float64(open_sky["n_visible_median"])
    arrays["headline__open_sky_sigma_cross_p50_m"] = np.float64(open_sky["sigma_cross_p50_m"])
    arrays["headline__open_sky_horizontal_anisotropy_p50"] = np.float64(
        open_sky["horizontal_anisotropy_p50"])
    arrays["headline__open_sky_major_axis_street_alignment_p50"] = np.float64(
        open_sky["major_axis_street_alignment_p50"])
    arrays["headline__major_axis_street_alignment_isotropic_null"] = np.float64(
        open_sky["major_axis_street_alignment_isotropic_null"])
    for label, r in (("typical_H20m", typ), ("tall_H%dm" % int(tall["height_m"]), tall)):
        arrays[f"headline__{label}_cross_over_along_x"] = np.float64(
            r["cross_over_along_p50_x"])
        arrays[f"headline__{label}_sigma_cross_p50_m"] = np.float64(r["sigma_cross_p50_m"])
        arrays[f"headline__{label}_sigma_along_p50_m"] = np.float64(r["sigma_along_p50_m"])
        arrays[f"headline__{label}_n_visible_median"] = np.float64(r["n_visible_median"])
        arrays[f"headline__{label}_along_street_frac_of_visible"] = np.float64(
            r["along_street_frac_of_visible_p50"])
        arrays[f"headline__{label}_horizontal_anisotropy_p50"] = np.float64(
            r["horizontal_anisotropy_p50"])
        arrays[f"headline__{label}_major_axis_street_alignment_p50"] = np.float64(
            r["major_axis_street_alignment_p50"])
        arrays[f"headline__{label}_frac_epochs_cross_under_{int(SIDE_OF_STREET_TIER_M)}m"] = \
            np.float64(r["frac_epochs_cross_sigma_under_tier"])
        arrays[f"headline__{label}_frac_epochs_along_under_{int(SIDE_OF_STREET_TIER_M)}m"] = \
            np.float64(r["frac_epochs_along_sigma_under_tier"])
        arrays[f"headline__{label}_frac_configs_unsolvable"] = np.float64(
            r["n_epochs_unsolvable"] / r["n_configs"])
    arrays["headline__shadowmatch_H20m_frac_configs_visible_set_differs"] = np.float64(
        frac_differ)
    arrays["headline__shadowmatch_H20m_n_sats_differing_median"] = np.float64(
        np.median(differ))
    arrays["headline__shadowmatch_H20m_n_configs_denominator"] = np.float64(n_tot)
    arrays["headline__shadowmatch_H20m_frac_configs_both_sides_nonempty"] = np.float64(
        frac_both)
    arrays["headline__shadowmatch_H20m_frac_disjoint_given_both_nonempty"] = np.float64(
        frac_disj_given_both)
    arrays["headline__n_configs_per_height"] = np.float64(rows[0]["n_configs"])
    arrays["headline__side_of_street_tier_m"] = np.float64(SIDE_OF_STREET_TIER_M)
    arrays["headline__street_width_m"] = np.float64(STREET_W_M)
    arrays["headline__sigma_pseudorange_m"] = np.float64(SIGMA_PR_M)
    if repro is not None:
        arrays["crosscheck__ch9_anisotropy_published"] = np.float64(repro[0])
        arrays["crosscheck__ch9_anisotropy_recomputed"] = np.float64(repro[1])
        arrays["crosscheck__ch9_anisotropy_rel_diff"] = np.float64(repro[2])

    arrays["span"] = (
        f"Synthetic Walker 24/6/2 constellation (sim.gnss_constellation, the same one "
        f"Ch9 uses), site {LAT_DEG} N {LON_DEG} E at {H_M:.0f} m, {n_epochs} reception "
        f"epochs spread over 12 h x {n_bearings} street bearings spanning 0-180 deg = "
        f"{rows[0]['n_configs']} configurations at EACH of the "
        f"{len(heights)} canyon heights {heights}. No real dataset and no 3D city model "
        f"is involved: the canyon is two infinite parallel facades. Aggregates are "
        f"medians over all configurations at a height unless a key says otherwise.")
    arrays["definitions"] = json.dumps({
        "canyon_model": ("two infinite vertical facades of the stated height, parallel to "
                         f"the street bearing, {STREET_W_M:.0f} m apart. A line of sight at "
                         "azimuth az is blocked unless tan(elevation) >= height * "
                         "|sin(az - street_bearing)| / (distance to the facade the ground "
                         "track heads toward). Deliberately the SIMPLEST model that has the "
                         "structural property under test; it has no cross streets, no gaps, "
                         "no varying heights, and no reflections, so it says nothing about "
                         "multipath and must never be quoted as an urban accuracy figure."),
        "sigma_along_cross": (f"sigma_pr^2 (G^T G)^-1 with G = [-u_N, -u_E, -u_D, 1] over the "
                              f"VISIBLE set, horizontal block rotated into the street frame. "
                              f"sigma_pr = {SIGMA_PR_M:.0f} m, a stated tuning constant, so "
                              "every metre figure here scales linearly with it and is a "
                              "GEOMETRY statement wearing metric units, not a measured urban "
                              "accuracy. NaN below four satellites or on a singular geometry, "
                              "counted by n_epochs_unsolvable and never silently dropped from "
                              "a percentile (nan-aware medians; the tier fractions count an "
                              "unsolvable epoch as NOT meeting the tier, which is the "
                              "conservative reading)."),
        "along_street_frac_of_visible": ("fraction of the VISIBLE satellites whose azimuth is "
                                         "within 30 deg of the street axis, folded onto "
                                         "[0, 90] so that up-street and down-street both "
                                         "count as along. This is the azimuth filter stated "
                                         "directly, independent of any covariance."),
        "control": ("the height = 0 row is a CONTROL, not a data point: with no buildings "
                    "there is no street, so the cross/along ratio must be 1. The script "
                    "asserts it. A street frame applied to an isotropic sky that reported "
                    "anisotropy would mean the frame, not the canyon, was producing the "
                    "result."),
        "receiver_offset": ("positive offsets are toward the +90 deg side of the street "
                            "bearing. NOTE what these rows do and do not say: a canyon with "
                            "EQUAL facades, swept over every street bearing, is symmetric by "
                            "construction, so the two offsets are statistically identical and "
                            "the measured numbers confirm it. What they do show is that "
                            "standing against a facade rather than mid-street roughly halves "
                            "the fraction of epochs with a solvable four-satellite geometry. "
                            "The asymmetry shadow matching exploits is a PER-EPOCH one and is "
                            "measured separately by the shadowmatch_H20m__* keys: at a given epoch "
                            "the two sides see different satellite SETS."),
        "shadowmatch": ("per configuration, the symmetric difference between the visible sets "
                        "seen from the two offsets. This is the observable shadow matching is "
                        "built on, stated without any 3D city model: if the sets never differed, "
                        "cross-street position would be unobservable from visibility too. It is "
                        "a FEASIBILITY statement about this idealized canyon, not a claim about "
                        "achievable shadow-matching accuracy -- the cited papers own that."),
        "constellation": ("synthetic Walker 24/6/2, a textbook idealization and not a "
                          "broadcast almanac (sim.gnss_constellation states its own limits). "
                          "The finding is about how azimuth filtering reshapes a visible set, "
                          "which does not depend on which satellites are up; the 12 h x 24 "
                          "bearings sweep exists so it does not rest on one sky."),
    })
    arrays["how_to_read"] = (
        "The finding is the RATIO and the azimuth fraction, not the metres. Every metre in "
        "this cache is proportional to the stated 5 m pseudorange sigma and comes from a "
        "canyon with no cross streets and no multipath, so it is a geometry statement in "
        "metric clothing. Quote it as 'cross-street uncertainty is N times the along-street "
        "uncertainty in a canyon of this aspect ratio', never as 'GNSS is N metres wrong "
        "across the street in cities'. The height = 0 row is a control that must read 1.")
    arrays["source_kind"] = "synthetic (constellation geometry + an analytic canyon mask)"
    arrays["git_commit"] = _git()

    name = f"10_canyon_visibility{SUFFIX}"
    cache.require_span(name, arrays)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(DATA_DIR / f"{name}.npz", **arrays)
    headline = {k: float(arrays[k]) for k in sorted(arrays) if k.startswith("headline__")}
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:cs-canyon-visibility (sec:cs-tiers, the side-of-street tier)",
        "script": "book/code/ch10/10_canyon_visibility.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": "synthetic",
        "sources": ["sim.gnss_constellation Walker 24/6/2 (synthetic, disclosed)",
                    "analytic street-canyon elevation mask defined in this script"],
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "how_to_read": str(arrays["how_to_read"]),
        "headline_numbers": headline,
        "cites_the_prose_needs": [
            "groves2011shadowmatching / wang2013shadowmatching / adjrad2017intelligent -- "
            "the PRINCIPLE this demo motivates; Cici verifies, Nova cites",
            "weng2025sidewalk -- the pedestrian successor (no number quoted from it)"],
        "git_commit": arrays["git_commit"],
    }, indent=1))
    # ---- `10_visibility`: the FIGURE cache, to the schema the chapter declares ----
    # `fig:cs-visibility`'s spec in 10-cold-start-problem.tex:657-662 names the cache and
    # its key list. That contract is the prose's, not mine, so this emits exactly those
    # names rather than making the figure agent map my aggregate keys onto them. One
    # epoch, one satellite set, two candidate positions differing ONLY in which pavement
    # they stand on -- which is the "one variable" the spec insists on.
    fig_h, fig_psi = 20.0, 0.0
    off_a2, off_b2 = -(STREET_W_M / 2 - 1.0), (STREET_W_M / 2 - 1.0)
    # THE FIGURE EPOCH IS CHOSEN, NOT INHERITED, and t=0 is exactly the one to avoid.
    # A Walker pattern's planes come in pairs 180 deg apart in right ascension, and a
    # pair shares its LINE OF NODES: at the pattern's zero epoch one satellite sits at
    # the ascending node of one plane and another at the descending node of its partner,
    # putting them at the SAME point in space. At t=0 this constellation puts G01 and
    # G14 484 m apart at a range of 22 864 km -- 0.0012 deg of arc, i.e. one line of
    # sight wearing two labels. That is an artifact of the idealization, it carries no
    # extra information, and on a sky plot it draws as one marker on top of another,
    # which reads as a bug. `_first_nondegenerate_epoch` steps forward until every
    # visible pair is separated, and `min_pair_separation_deg` ships in the cache so the
    # guard is checkable rather than trusted. (Found by Fig reading the emitted arrays.)
    fig_t, fig_sep = _first_nondegenerate_epoch(const, p_rx, C_e_n, epochs_s)
    tgv = transmit_geometry(const, float(fig_t), p_rx, C_e_n=C_e_n)
    up = np.asarray(tgv.elevation_deg, float) > BASE_MASK_DEG      # above the horizon mask
    va = canyon_visible(tgv.azimuth_deg, tgv.elevation_deg, fig_psi, STREET_W_M, fig_h, off_a2)
    vb = canyon_visible(tgv.azimuth_deg, tgv.elevation_deg, fig_psi, STREET_W_M, fig_h, off_b2)
    vis_arrays = {
        "street_azimuth_deg": np.float64(fig_psi),
        "street_width_m": np.float64(STREET_W_M),
        "facade_height_m": np.float64(fig_h),
        "sat_az_deg": np.asarray(tgv.azimuth_deg, float)[up],
        "sat_el_deg": np.asarray(tgv.elevation_deg, float)[up],
        "sat_id": np.asarray(const.sat_ids)[up],
        "visible_side_a": np.asarray(va, bool)[up],
        "visible_side_b": np.asarray(vb, bool)[up],
        "n_disagree": np.float64(int((va[up] != vb[up]).sum())),
        "n_above_horizon": np.float64(int(up.sum())),
        "n_visible_side_a": np.float64(int(va[up].sum())),
        "n_visible_side_b": np.float64(int(vb[up].sum())),
        "candidate_offset_a_m": np.float64(off_a2),
        "candidate_offset_b_m": np.float64(off_b2),
        "epoch_t_s": np.float64(fig_t),
        "min_pair_separation_deg": np.float64(fig_sep),
        "mask_rule": ("a satellite is blocked unless tan(elevation) >= facade_height * "
                      "|sin(azimuth - street_azimuth)| / d, with d the distance from the "
                      "candidate to the facade its ground track heads toward "
                      "(street_width/2 -/+ candidate offset). No building model, no "
                      "reflections, two infinite parallel facades of equal height."),
        "span": (f"ONE reception epoch (t = {fig_t:.0f} s, CHOSEN as the first at which no two "
                 f"visible satellites share a line of sight; see "
                 f"min_pair_separation_deg) of the synthetic Walker "
                 f"24/6/2 constellation at {LAT_DEG} N {LON_DEG} E, all "
                 f"{int(up.sum())} satellites above the {BASE_MASK_DEG:.0f} deg horizon "
                 f"mask, evaluated from TWO candidate positions on one "
                 f"{STREET_W_M:.0f} m street with {fig_h:.0f} m facades. A single epoch by "
                 f"design (the figure's own spec); the population version of the same "
                 f"question is 10_canyon_visibility, which sweeps 2304 configurations."),
        "source_kind": "synthetic",
        "git_commit": arrays["git_commit"],
    }
    cache.require_span("10_visibility" + SUFFIX, vis_arrays)
    np.savez(DATA_DIR / f"10_visibility{SUFFIX}.npz", **vis_arrays)
    (DATA_DIR / f"10_visibility{SUFFIX}.prov.json").write_text(json.dumps({
        "figure": "fig:cs-visibility (sec:cs-sidestreet); spec at "
                  "book/chapters/10-cold-start-problem.tex:657-662",
        "script": "book/code/ch10/10_canyon_visibility.py",
        "cached_arrays": f"book/figures/data/10_visibility{SUFFIX}.npz",
        "kind": "synthetic",
        "sources": ["sim.gnss_constellation Walker 24/6/2 (synthetic, DISCLOSED -- the "
                    "caption must say so; no real almanac epoch was available)"],
        "span": vis_arrays["span"],
        "definitions": {"mask_rule": vis_arrays["mask_rule"],
                        "n_disagree": ("satellites whose visibility differs between the two "
                                       "candidate pavements, counted over the "
                                       f"{int(up.sum())} above the horizon mask. This is the "
                                       "quantity the caption may state.")},
        "headline_numbers": {k: float(vis_arrays[k]) for k in
                             ("n_disagree", "n_above_horizon", "n_visible_side_a",
                              "n_visible_side_b", "street_width_m", "facade_height_m",
                              "street_azimuth_deg")},
        "git_commit": arrays["git_commit"],
    }, indent=1))
    print(f"\nFIGURE CACHE 10_visibility{SUFFIX}: {int(up.sum())} satellites above the "
          f"{BASE_MASK_DEG:.0f} deg mask; side A sees {int(va[up].sum())}, side B sees "
          f"{int(vb[up].sum())}, n_disagree = {int((va[up] != vb[up]).sum())}.")
    print(f"Cached {DATA_DIR / ('10_visibility' + SUFFIX)}.npz")

    print(f"\nCached {DATA_DIR / name}.npz  ({len(arrays)} keys)")
    print("\nHEADLINE SCALARS the prose may quote:")
    for k, v in headline.items():
        print(f"   {k:70s} {v}")
    print("\nDone.")


if __name__ == "__main__":
    main()
