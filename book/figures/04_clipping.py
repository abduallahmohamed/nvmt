"""Figure: reconstructing a short clip, flagging a long one (fig:sc-clipping),
sec:sc-clipping.

VISUALIZE-ONLY. Reads Cody's committed cache `04_clipping.npz` (documented-
synthetic clipping injected on a REAL BROAD trace). No numbers computed here;
every printed number is a cache SCALAR (or a ratio of cache scalars), never
re-derived from the plotted series.

Three panels. (a) the 4 s recorded trace for context, with the two railed events
tagged; (b) ZOOM on the long saturated stretch -- the true signal climbs far past
the rail, the sensor pins it, and NO reconstruction curve is drawn: flagged, not
fabricated; (c) ZOOM on the short gap -- the spline infill (teal, the hero) is
visibly a different curve from the railed samples and lands near the true peak.

WHY THE ZOOMS EXIST (2026-09-19, user review of printed Fig 4.7: "I don't see
where the clipped signal is reconstructed, I don't see any green curve where you
have flagged the peak"). The previous single-panel version drew the teal
`reconstructed` series across the WHOLE 4 s trace on top of everything, so teal
read as "the signal" rather than as "the repair"; the reconstruction itself is 20
samples (70 ms = 1.7% of the axis) deviating at most 0.84 m/s^2 on a 55 m/s^2
axis -- roughly 3 pt tall on the printed page, and buried under its own colour.
Teal is now used ONLY where a reconstruction exists, and panel (c) puts that
70 ms on a scale where it is unmistakable.

Run:  python3 figures/04_clipping.py
"""
import numpy as np
from plotstyle import (save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       hero, context, scaffold, leader, tint)
from provenance import write_prov
from sim.conditioning import inside_rail_split
import matplotlib.pyplot as plt

NAME = "04_clipping"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
t = z["t_s"]
true, clipped, recon = z["true"], z["clipped"], z["reconstructed"]
rm, um, railm = z["reconstructed_mask"], z["unrecoverable_mask"], z["rail_mask"]
rail = float(z["a_fs_ms2"])
fs = float(z["fs_hz"])
true_pk, rec_pk = float(z["true_peak_ms2"]), float(z["recovered_peak_ms2"])
err_pct = float(z["peak_recovery_err_pct"])
long_pk = float(z["long_excursion_true_peak_ms2"])
n_rec, n_unr = int(z["n_reconstructed"]), int(z["n_unrecoverable"])

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

# --- durations + the recovered fraction, from cache SCALARS only ------------
ms_rec = 1000.0 * n_rec / fs           # 70 ms  (short, reconstructed)
ms_unr = 1000.0 * n_unr / fs           # 266 ms (long, flagged unrecoverable)
# how much of the excursion PAST the rail the spline actually gets back
exc_frac = (rec_pk - rail) / (true_pk - rail)


def _idx_span(m, pad=0):
    i = np.where(m)[0]
    return max(i.min() - pad, 0), min(i.max() + pad, len(t) - 1)


u0, u1 = _idx_span(um)                 # long saturated stretch
r0, r1 = _idx_span(rm)                 # short clipped gap (2 rail runs, 1 clean
                                       # sample between: the spline bridges both)

f = plt.figure(figsize=(4.72, 4.05))
gs = f.add_gridspec(2, 2, height_ratios=[1.06, 1.0], hspace=0.46, wspace=0.28,
                    left=0.125, right=0.985, top=0.935, bottom=0.095)
axA = f.add_subplot(gs[0, :])
axB = f.add_subplot(gs[1, 0])
axC = f.add_subplot(gs[1, 1])


def draw_rails(ax, label_at=None):
    for s in (+rail, -rail):
        ax.axhline(s, **scaffold(NEUTRAL_GRAY, ls=":", lw=0.8, alpha=0.75))
    if label_at is not None:
        x, y, ha = label_at
        ax.text(x, y, r"rail $\pm%.0f$ m/s$^2$" % rail, fontsize=6.6,
                color=NEUTRAL_GRAY, ha=ha, va="bottom", zorder=7)


def panel_tag(ax, s):
    ax.text(0.0, 1.035, s, transform=ax.transAxes, fontsize=7.4, color=INK,
            ha="left", va="bottom", fontweight="bold")


def draw_lost(ax):
    """Tint what the rail threw away: the area between rail and truth."""
    for sgn in (+1, -1):
        lim = sgn * rail
        w = (true > lim) if sgn > 0 else (true < lim)
        ax.fill_between(t, lim, true, where=w, color=CORAL, alpha=0.16, lw=0,
                        zorder=1, interpolate=True)


def draw_truth(ax, lw=1.0):
    ax.plot(t, true, **scaffold(NEUTRAL_GRAY, lw=lw, ls=(0, (4.2, 2.0)),
                                alpha=0.95, zorder=2))


def draw_recorded(ax, lw=0.95, railed_lw=2.2):
    """The trace as the sensor delivered it: thin ink, with the railed runs
    called out in coral -- the corruption, in the book's corruption colour."""
    ax.plot(t, clipped, **context(INK, lw=lw, alpha=0.80, zorder=3))
    seg = np.where(railm, clipped, np.nan)
    ax.plot(t, seg, color=CORAL, lw=railed_lw, solid_capstyle="butt", zorder=5)


# =========================== (a) the 4 s trace ==============================
draw_lost(axA)
draw_truth(axA)
draw_recorded(axA, railed_lw=2.0)
draw_rails(axA, label_at=(3.95, rail + 1.3, "right"))

# the two events, tagged to the zoom panels that open them up
axA.axvspan(t[u0] - 0.02, t[u1] + 0.02, color=CORAL, alpha=0.085, lw=0, zorder=0)
axA.axvspan(t[r0] - 0.035, t[r1] + 0.035, color=TEAL, alpha=0.16, lw=0, zorder=0)
for x, s, c in ((0.5 * (t[u0] + t[u1]), "(b)", CORAL),
                (0.5 * (t[r0] + t[r1]), "(c)", TEAL)):
    axA.text(x, 33.4, s, fontsize=7.2, color=c, ha="center", va="center",
             fontweight="bold", zorder=7)

# direct labels replace the legend: they establish the encoding for (b) and (c)
axA.annotate("true signal (unclipped)", xy=(0.955, 23.4), xytext=(1.20, 27.4),
             fontsize=6.9, color=NEUTRAL_GRAY, ha="left", va="center",
             arrowprops=leader(NEUTRAL_GRAY, rad=0.22))
axA.annotate("recorded", xy=(2.30, 0.9), xytext=(2.44, 10.4), fontsize=6.9,
             color=INK, ha="left", va="center", arrowprops=leader(INK, rad=0.22))

axA.set_ylabel(r"accelerometer (m/s$^2$)", fontsize=7.8)
axA.set_xlabel("time (s)", fontsize=7.8, labelpad=1.5)
axA.set_xlim(t[0], t[-1])
axA.set_ylim(true.min() - 3.2, long_pk + 8.0)
axA.set_yticks([-20, -10, 0, 10, 20])
panel_tag(axA, "(a)")

# ================= (b) the long stretch: flagged, not filled =================
draw_lost(axB)
draw_truth(axB, lw=1.15)
draw_recorded(axB, lw=1.15, railed_lw=2.6)
draw_rails(axB)
# NOTHING teal is drawn here. That absence is the panel's argument.
axB.annotate("true peak %.1f,\nnever recorded" % long_pk,
             xy=(0.895, 28.0), xytext=(1.075, 26.2),
             fontsize=6.5, color=NEUTRAL_GRAY, ha="center", va="center",
             arrowprops=leader(NEUTRAL_GRAY, rad=0.25))
axB.annotate("%.0f ms at the rail:\n" % ms_unr
             + r"\textbf{flagged}, not filled",
             xy=(0.5 * (t[u0] + t[u1]), rail - 0.35),
             xytext=(0.5 * (t[u0] + t[u1]), rail - 6.1),
             fontsize=6.5, color=CORAL, ha="center", va="center",
             arrowprops=leader(CORAL, rad=0.0, lw=0.8))
axB.set_xlim(t[u0] - 0.075, t[u1] + 0.215)
axB.set_ylim(rail - 8.9, long_pk + 2.8)
axB.set_yticks([12, 18, 24, 30])
axB.set_xticks([0.7, 0.9, 1.1])
axB.set_xlabel("time (s)", fontsize=7.4, labelpad=1.5)
axB.set_ylabel(r"m/s$^2$", fontsize=7.4, labelpad=1.5)
panel_tag(axB, "(b)")

# ================ (c) the short gap: the spline, made visible ================
draw_lost(axC)
draw_truth(axC, lw=1.15)
draw_recorded(axC, lw=1.15, railed_lw=2.3)
draw_rails(axC)

# THE HERO: the reconstruction, drawn ONLY where a reconstruction exists
sl = slice(r0, r1 + 1)
axC.plot(t[sl], recon[sl], **hero(TEAL, lw=2.8, zorder=8))
k = r0 + int(np.argmin(recon[sl]))
# the cache stores the two peaks as MAGNITUDES; this event is a negative
# excursion, so take the sign from the datum and the value from the scalar
# (and assert the two still agree, so a cache regen can't silently mislabel).
sgn = -1.0 if recon[k] < 0 else 1.0
rec_pk_signed, true_pk_signed = sgn * rec_pk, sgn * true_pk
assert abs(recon[k] - rec_pk_signed) < 1e-6, "cache recovered_peak_ms2 drifted"
axC.plot([t[k]], [recon[k]], "o", ms=3.6, color=TEAL, mec="white", mew=0.7,
         zorder=9)

kt = r0 + int(np.argmin(true[sl]))
# the true peak is labelled from DIRECTLY BELOW it -- the only approach that
# crosses nothing: every route from above has to cut the teal reconstruction.
axC.annotate(r"true peak $%.1f$" % true_pk_signed, xy=(t[kt], true_pk_signed - 0.28),
             xytext=(t[kt], -21.55),
             fontsize=6.5, color=NEUTRAL_GRAY, ha="center", va="center",
             arrowprops=leader(NEUTRAL_GRAY, rad=0.0))
axC.annotate("spline recovers $%.1f$\n" % rec_pk_signed
             + r"(%.0f\%% short)" % err_pct,
             xy=(t[k] + 0.0016, recon[k]), xytext=(2.0225, -14.55),
             fontsize=6.5, color=TEAL, ha="center", va="center",
             arrowprops=leader(TEAL, rad=0.30, lw=0.8))
# NOTE: the recovered-excursion fraction (30% of the height past the rail)
# is NOT printed here -- a third number collides with the teal label in a 2.1 in
# panel, and the geometry already shows it (teal sits well above the dashed
# trough, with the lost area tinted between). It stays in the prov sidecar
# params as `recovered_excursion_frac`, and the caption carries the claim.

axC.set_xlim(1.9525, 2.0415)
axC.set_ylim(-22.1, -13.45)
axC.set_yticks([-20, -18, -16, -14])
axC.set_xticks([1.96, 2.00, 2.04])
axC.set_xlabel("time (s)", fontsize=7.4, labelpad=1.5)
axC.set_ylabel(r"m/s$^2$", fontsize=7.4, labelpad=1.5)
panel_tag(axC, "(c)")

for ax in (axA, axB, axC):
    ax.tick_params(labelsize=6.9)
    ax.grid(False)

save(f, NAME)

# ONE evaluator, same call Cody's book/code/04_clipping.py makes into the data
# sidecar's headline_numbers.inside_rail_split -- quoted here too so the render
# sidecar and the data sidecar always agree on this number.
_split = inside_rail_split(clipped, recon, rm, true, t)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real+synthetic",
        "dataset": "documented-synthetic clipping injected on REAL BROAD trial %s" % str(z["trial"]),
        "version": "coder-expert 04_clipping.py / nvmt conditioning",
        "license": "CC-BY-4.0 (BROAD trace); synthetic clip; nvmt code MIT",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "SYNTHETIC clipping (disclosed) at rail +/-%.1f m/s^2 on a real "
                "trace. Three panels: (a) the 4 s trace for context with both "
                "railed events tagged; (b) ZOOM on the LONG stretch (%.0f ms, "
                "n_unrecoverable=%d) -- a GENUINE over-range, true climbs to "
                "%.1f m/s^2 (key long_excursion_true_peak_ms2) all above the "
                "rail, the sensor pins it, the module flags it UNRECOVERABLE and "
                "NO reconstruction curve is drawn (flagged, not fabricated); "
                "(c) ZOOM on the SHORT gap (%.0f ms, n_reconstructed=%d, two rail "
                "runs bridged by one clean sample) -- spline infill recovers the "
                "peak to %.2f of a true %.2f (%.0f%% short, i.e. %.0f%% of the "
                "excursion past the rail). REDRAW 2026-09-19 after a user review "
                "of printed Fig 4.7 ('I don't see where the clipped signal is "
                "reconstructed'): the old single panel drew the teal recon series "
                "across the WHOLE trace, so teal read as 'the signal' and the "
                "actual 70 ms / 0.84 m/s^2 repair was ~3 pt tall and buried under "
                "its own colour. Teal now appears ONLY where a reconstruction "
                "exists. Zero numbers changed; all printed values are cache "
                "scalars or ratios of them. KNOWN CACHE ARTEFACT, shown honestly, "
                "not smoothed: over the FIRST rail run (t 1.960-1.981) the spline "
                "rises back INSIDE the rail (to -17.2 where truth is -18.9), i.e. "
                "it is worse than keeping the railed sample there; it recovers "
                "the peak only over the second run. -> imu-mems (Ivy) sign-off. "
                "VISUALIZE-only."
                % (rail, ms_unr, n_unr, long_pk, ms_rec, n_rec, rec_pk, true_pk,
                   err_pct, 100.0 * exc_frac),
    },
    seed=None,
    params={"rail_ms2": rail, "true_peak_ms2": true_pk, "recovered_peak_ms2": rec_pk,
            "peak_recovery_err_pct": err_pct, "n_reconstructed": n_rec,
            "n_unrecoverable": n_unr, "fs_hz": fs,
            "reconstructed_gap_ms": ms_rec, "unrecoverable_gap_ms": ms_unr,
            "recovered_excursion_frac": exc_frac,
            "long_excursion_true_peak_ms2": long_pk},
    extra={"headline_numbers": {"inside_rail_split": _split}},
)
