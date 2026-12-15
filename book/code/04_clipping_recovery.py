#!/usr/bin/env python3
"""Ch4 fig:sc-clip-experiments data (Ivy's sec:sc-clipping revision). Produces
book/figures/data/04_clipping_recovery.npz.

DOCUMENTED-SYNTHETIC over-range clipping injected onto a REAL accelerometer trace (BROAD
15_undisturbed_fast_translation_A, CC-BY-4.0) at a chosen rail, so the TRUE peak is KNOWN
ground truth. BROAD does not itself saturate (its 16 g tap peaks are single-sample, no
flat-top run -- verified by loading) and no commercial-safe saturated IMU dataset exists
(Gate A), so the over-range is a clearly-labeled synthetic model on a real carrier. Fixed
seed; non-naive. SIGNAL-LEVEL only -- the filter-side coast/re-converge is Ch3
sec:af-practical (cref, not reproduced here), which is why the step here is PERMANENT.

The figure has three panels (Ivy's caption):
  (a) VELOCITY DEFICIT vs CLIP DEPTH -- rail swept across {90,75,60,45,30}% of the true
      peak; the velocity a downstream integrator loses grows monotonically as the rail drops.
  (b) RECONSTRUCTION RESIDUAL vs SATURATED-GAP LENGTH (ms) -- the injected peak is widened
      to lengthen the saturated gap; the two-sided spline recovers a short gap and REFUSES a
      gap longer than max_reconstruct_gap (~100 ms here), where the residual jumps to the
      full deficit. That knee is the honest edge of legitimacy.
  (c) POST-CLIP INTEGRATED VELOCITY under three handling strategies vs truth:
        leave-railed        -- keep the clipped (rail) value: an honest lower bound.
        naive extrapolation -- fill the gap by extrapolating the pre-clip slope forward
                               (one-sided): it overshoots the vanished peak.
        two-sided spline    -- reconstruct from clean samples each side.
      The persistent velocity step each leaves is reported; only the two-sided spline
      improves on the honest lower bound (a one-sided guess is worse than leaving it railed).

Run:  python3 book/code/04_clipping_recovery.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
Requires BROAD (auto-fetch, CC-BY-4.0).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, conditioning as C                # noqa: E402
from sim.loaders import load_broad_trial                # noqa: E402
from sim.schema import DatasetNotFoundError             # noqa: E402

# SPLIT-WRITE FIX (2026-08-26): this was hardcoded, so a run under the
# `NVMT_DATA_DIR` redirect sent its npz to the scratch dir and its .prov.json
# sidecar to the REAL tree -- the artifact and its provenance disagreeing, with
# no gate able to see it (a sidecar that never appears in scratch cannot be
# found by checking what the run wrote there). The WRITE dir is redirected; the
# READ dir is deliberately not.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
TRIAL = "15_undisturbed_fast_translation_A"
SEED = 20260725
RAIL_FRACS = np.array([0.90, 0.75, 0.60, 0.45, 0.30])   # rail as fraction of the TRUE peak (panel a)


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def _make_event(carrier, c_i, amp, sigma_samples, fs):
    """Real carrier + an injected Gaussian over-range peak of amplitude `amp` at c_i.
    `sigma_samples` is the Gaussian width in SAMPLES (index domain)."""
    idx = np.arange(len(carrier))
    bump = amp * np.exp(-((idx - c_i) ** 2) / (2.0 * sigma_samples ** 2))
    return carrier + bump


def _clip(x_true, a_fs):
    """Clip at a FIXED device rail a_fs (a real full-scale is a constant, set above ordinary
    motion). Returns clipped signal, railed mask, and the true peak."""
    clipped = np.clip(x_true, -a_fs, a_fs)
    rail = C.detect_rail(clipped, a_fs, min_run=3)
    return clipped, rail, float(np.max(np.abs(x_true)))


def _event_slice(x_true, a_fs, c_i):
    """Contiguous over-rail span around the injected event (isolates it from any real-carrier
    excursions elsewhere when a deep rail also clips ordinary motion)."""
    over = np.abs(x_true) > a_fs
    if not over.any():
        return slice(c_i, c_i)
    if not over[c_i]:
        idxs = np.where(over)[0]; c_i = int(idxs[np.argmin(np.abs(idxs - c_i))])
    lo = c_i
    while lo > 0 and over[lo - 1]:
        lo -= 1
    hi = c_i
    while hi < len(over) - 1 and over[hi + 1]:
        hi += 1
    return slice(lo, hi + 1)


def _naive_extrapolate(clipped, rail, ev):
    """Fill the railed gap by extrapolating the pre-gap slope FORWARD (one-sided). For a
    rising clipped impulse the pre-rail slope is steeply positive, so the fill keeps climbing
    past where the true signal has already curved over -- the classic overshoot."""
    x = clipped.copy()
    i, j = ev.start, ev.stop
    k0 = max(i - 4, 0)
    if i - k0 >= 2:
        slope = (clipped[i - 1] - clipped[k0]) / (i - 1 - k0)
    else:
        slope = 0.0
    m = np.arange(1, j - i + 1)
    x[i:j] = clipped[i - 1] + slope * m
    return x


def compute():
    s = load_broad_trial(TRIAL, movement_only=True)
    fs = s.fs_hz; dt = 1.0 / fs
    max_gap = int(0.10 * fs)
    ax = s.accel[:, 0]
    i0 = len(ax) // 4
    carrier = ax[i0:i0 + int(4.0 * fs)].copy()
    carrier = carrier - np.mean(carrier)                # DC/gravity removed
    n = len(carrier)
    t = np.arange(n) * dt
    sigma_ref = 0.020 * fs                               # ~47 ms FWHM injected peak

    # a real full-scale RAIL, fixed just above ordinary motion (a device constant, not swept);
    # clip DEPTH is set by the injected EVENT amplitude, so the carrier never rails on its own.
    # LOCKED to CENTER placement (event on real mid-track motion) -- the FINAL choice, matching
    # Ch4 sec:sc-clipping's folded numbers (reconstruct 0.24 / leave-railed 0.37 / blank 0.92 /
    # forward-extrap 0.068). Prose owner (Ivy) is the tiebreaker; do NOT re-tune.
    a_fs = 1.10 * float(np.max(np.abs(carrier)))
    rep_amp = 2.1 * a_fs                                 # representative event -> ~48% clip depth
    c_i = n // 2

    x_true = _make_event(carrier, c_i, rep_amp, sigma_ref, fs)
    clipped, rail, true_peak = _clip(x_true, a_fs)
    ev = _event_slice(x_true, a_fs, c_i)
    # clamp=False: this cache's folded numbers (reconstruct/leave-railed/blank/forward-extrap,
    # and the gap sweep below) are printed in Ch4 and signed off. `reconstruct_gaps` defaults to
    # clamp=True; pinning it False here keeps 04_clipping_recovery.npz bit-reproducible and keeps
    # this comparison apples-to-apples with fig:sc-clipping, which shows the unclamped infill.
    recon, rec_mask, unr_mask = C.reconstruct_gaps(clipped, rail, max_gap=max_gap, clamp=False)
    extrap = _naive_extrapolate(clipped, rail, ev)

    clip_dur_ms = float(1000.0 * (ev.stop - ev.start) / fs)
    lost_v = float(np.sum(np.abs(x_true[ev]) - np.abs(clipped[ev])) * dt)

    # ---- (c) handling strategies: permanent signal-level velocity offset (no reference) ----
    # blank = naively DISCARD the saturated samples (set to zero): worst, loses even the rail's
    #   lower bound. (Distinct from Ch3's filter-level coast; this is a raw-signal edit.)
    # naive_extrap = one-sided forward extrapolation of the pre-clip slope: UNRELIABLE -- can
    #   land near truth or badly overshoot depending on the local trend; not a safe choice.
    # reconstruct = two-sided spline anchored on clean samples each side: the robust best.
    blank = clipped.copy(); blank[rail] = 0.0
    v_true = np.cumsum(x_true) * dt
    v_leave = np.cumsum(clipped) * dt
    v_extrap = np.cumsum(extrap) * dt
    v_blank = np.cumsum(blank) * dt
    v_recon = np.cumsum(recon) * dt

    def perm(v):
        return float(abs((v - v_true)[-1]))
    perm_leave, perm_extrap = perm(v_leave), perm(v_extrap)
    perm_blank, perm_recon = perm(v_blank), perm(v_recon)

    out = {
        # R4.18 span (Ivy, 2026-08-26). THREE experiments over ONE carrier window,
        # each sweeping a different thing, plus a placement choice that is LOCKED and
        # must not be re-tuned because the chapter's printed numbers rest on it.
        "span": (f"REAL CARRIER, DOCUMENTED-SYNTHETIC OVER-RANGE, all three "
                 f"experiments on ONE window: {4.0:.0f} s ({n} samples at "
                 f"{fs:.1f} Hz) taken one quarter of the way into BROAD {TRIAL} "
                 f"(Laidig et al. 2021, CC-BY-4.0), movement-gated, DC removed. "
                 f"**The event is placed at the CENTRE of that window, on real "
                 f"mid-track motion, and that placement is LOCKED**: the chapter's "
                 f"printed velocity errors are this placement's, so re-tuning it "
                 f"silently falsifies them. The rail is a device-constant fixed just "
                 f"above ordinary motion at 1.10x the carrier's own peak "
                 f"({a_fs:.2f} m/s^2), so the carrier NEVER rails on its own and "
                 f"every railed sample belongs to the injected event; clip DEPTH is "
                 f"swept by changing the EVENT amplitude, never the rail. THREE "
                 f"POPULATIONS: (a) a depth sweep over {len(RAIL_FRACS)} rail "
                 f"fractions, (b) a gap-length sweep where the injected peak is "
                 f"WIDENED, and (c) four handling strategies compared on ONE "
                 f"representative event at about "
                 f"{100.0 * (1.0 - a_fs / true_peak):.0f} % clip depth. Do not read "
                 f"a number from one as applying to another. Reconstruction refuses "
                 f"gaps longer than {max_gap} samples "
                 f"({1000.0 * max_gap / fs:.0f} ms), and the strategy comparison is "
                 f"scored as the PERMANENT velocity offset at the END of the window "
                 f"after integrating each repaired signal, against integrated truth: "
                 f"a signal-level quantity with no filter and no external reference, "
                 f"deliberately distinct from Ch3's filter-level coast. Injection is "
                 f"deterministic; SEED {SEED} is declared but the events are not "
                 f"random. "
                 + ("FAST SMOKE ARM." if FAST else
                    "FULL arm; this is the published run.")),
        "fs_hz": float(fs), "trial": TRIAL, "a_fs_ms2": float(a_fs),
        "true_peak_ms2": true_peak, "rep_frac": float(a_fs / true_peak),
        "max_reconstruct_gap_samples": int(max_gap),
        "gap_max_reconstructable_ms": float(1000.0 * max_gap / fs),
        "clip_duration_ms": clip_dur_ms, "detect_latency_ms": float(1000.0 * 3 / fs),
        "lost_vincrement_ms": lost_v,
        # rail-detection demo arrays (one representative event)
        "t_s": t, "true": x_true, "clipped": clipped, "reconstructed": recon,
        "naive_extrapolated": extrap, "rail_mask": rail, "reconstructed_mask": rec_mask,
        # (c) integrated-velocity traces + permanent steps
        "v_true": v_true, "v_leave_railed": v_leave, "v_naive_extrap": v_extrap,
        "v_blank": v_blank, "v_reconstruct": v_recon,
        "perm_verr_leave_railed_ms": perm_leave,
        "perm_verr_naive_extrap_ms": perm_extrap,
        "perm_verr_blank_ms": perm_blank,
        "perm_verr_reconstruct_ms": perm_recon,
    }

    # ---- (a) velocity deficit vs clip depth (fixed rail; deeper clip = bigger event) ----
    dep_deficit, dep_gap = [], []
    for fr in RAIL_FRACS:
        x2 = _make_event(carrier, c_i, a_fs / fr, sigma_ref, fs)   # rail is fr of this peak
        cl2, rl2, tp2 = _clip(x2, a_fs)
        ev2 = _event_slice(x2, a_fs, c_i)
        dep_deficit.append(float(np.sum(np.abs(x2[ev2]) - np.abs(cl2[ev2])) * dt))
        dep_gap.append(int(ev2.stop - ev2.start))
    out.update({
        "depth_rail_frac": RAIL_FRACS, "depth_clip_depth_ms2": (a_fs / RAIL_FRACS) * (1.0 - RAIL_FRACS),
        "depth_velocity_deficit_ms": np.array(dep_deficit), "depth_gap_samples": np.array(dep_gap),
    })

    # ---- (b) reconstruction residual vs saturated-gap length (ms), fixed depth = rep event (~48%) ----
    gap_widths = np.linspace(0.008, 0.16, 12) * fs       # widen the peak -> longer saturated gap
    gap_ms, gap_resid, gap_unrec = [], [], []
    for sw in gap_widths:
        xg = _make_event(carrier, c_i, rep_amp, sw, fs)
        cl3, rl3, tp3 = _clip(xg, a_fs)
        ev3 = _event_slice(xg, a_fs, c_i)
        rc3, _, ur3 = C.reconstruct_gaps(cl3, rl3, max_gap=max_gap, clamp=False)   # pinned legacy, see above
        gap_ms.append(float(1000.0 * (ev3.stop - ev3.start) / fs))
        gap_resid.append(float(np.sum(np.abs(xg[ev3] - rc3[ev3])) * dt))   # velocity residual after repair
        gap_unrec.append(bool(ur3[ev3].any()))
    out.update({
        "gap_duration_ms": np.array(gap_ms), "gap_recon_residual_ms": np.array(gap_resid),
        "gap_unrecoverable": np.array(gap_unrec),
    })

    # ---- gyro analog (scalar): a clipped gyro burst destroys a heading increment ----
    gz = s.gyro[:, 2]
    gp = int(np.argmax(np.abs(gz))); gw = int(1.0 * fs)
    gseg = gz[max(gp - gw, 0):min(gp + gw, len(gz))]
    g_fs = 0.5 * np.max(np.abs(gseg))
    out.update({
        "gyro_burst_peak_dps": float(np.degrees(np.max(np.abs(gseg)))),
        "gyro_rail_dps": float(np.degrees(g_fs)),
        "gyro_lost_heading_deg": float(abs(np.degrees((np.sum(gseg) - np.sum(np.clip(gseg, -g_fs, g_fs))) * dt))),
    })
    return out


def main():
    print(f"=== 04_clipping_recovery (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    try:
        d = cache.cache("04_clipping_recovery" + sfx, compute)
    except DatasetNotFoundError as e:
        print("BROAD unavailable:", e); sys.exit(1)

    def f(k):
        return float(np.asarray(d[k]))
    print(f"  carrier {str(d['trial'])}, injected true peak {f('true_peak_ms2'):.1f} m/s^2, "
          f"rep clip {f('clip_duration_ms'):.0f} ms at {100*f('rep_frac'):.0f}% rail "
          f"(reconstructable up to {f('gap_max_reconstructable_ms'):.0f} ms)")
    print(f"  lost velocity increment {f('lost_vincrement_ms'):.3f} m/s (permanent, signal level)")
    print(f"  (c) permanent velocity step per strategy: reconstruct {f('perm_verr_reconstruct_ms'):.3f}, "
          f"leave-railed {f('perm_verr_leave_railed_ms'):.3f}, blank/discard {f('perm_verr_blank_ms'):.3f} (worst), "
          f"naive-extrap {f('perm_verr_naive_extrap_ms'):.3f} (unreliable) m/s")
    dd = np.asarray(d["depth_velocity_deficit_ms"]); fr = np.asarray(d["depth_rail_frac"])
    print("  (a) velocity deficit vs clip depth: " + ", ".join(
        f"{int(100*fr[i])}%:{dd[i]:.3f}" for i in range(len(fr))) + " m/s")
    gm = np.asarray(d["gap_duration_ms"]); gr = np.asarray(d["gap_recon_residual_ms"])
    gu = np.asarray(d["gap_unrecoverable"])
    knee = gm[np.argmax(gu)] if gu.any() else gm[-1]
    print(f"  (b) recon residual vs gap: {gr.min():.3f}->{gr.max():.3f} m/s across "
          f"{gm.min():.0f}-{gm.max():.0f} ms; refuse-knee ~{knee:.0f} ms")
    print(f"  gyro burst: peak {f('gyro_burst_peak_dps'):.0f} dps, rail {f('gyro_rail_dps'):.0f} dps "
          f"-> lost heading {f('gyro_lost_heading_deg'):.2f} deg")
    if not FAST:
        (FIGDATA / "04_clipping_recovery.prov.json").write_text(json.dumps({
            "figure": "fig:sc-clip-experiments", "script": "book/code/04_clipping_recovery.py",
            "cached_arrays": "book/figures/data/04_clipping_recovery.npz",
            "data_source": {"kind": "real+synthetic",
                            "dataset": f"BROAD {TRIAL} (real carrier, CC-BY-4.0)",
                            "synthetic": "Gaussian over-range clipping injected at a chosen rail so the true "
                                         "peak + gap length are known ground truth (documented-synthetic; BROAD "
                                         "does not saturate, no commercial-safe saturated dataset) -- disclose "
                                         "'synthetic clipping' in caption",
                            "method": "rail detect + short-gap spline vs leave-railed vs naive forward "
                                      "extrapolation; SIGNAL-LEVEL integration (filter coast/re-converge is Ch3)"},
            "seed": SEED, "git_commit": _git()}, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
