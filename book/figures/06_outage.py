"""fig:ot-outage — coasting through a satellite outage (sec:ot-stream).

VISUALIZE-only: reads the committed REAL cache book/figures/data/06_outage.npz
(Sable): a satellite outage masked into the real ULISS pedestrian route.

Main panel: position error and the filter's reported 1-sigma vs time. While the
receiver is dark (shaded window) the error grows roughly as time squared and the
reported 1-sigma grows WITH it, so the filter stays honest about the drift (a
covariance that failed to grow would reject the returning fix). When fixes return
the position snaps back in a fast re-acquisition step, but the track is not fully
settled: heading re-converges far more slowly (observed only through turns), so
the error keeps wobbling until it settles on the order of a minute and a half.

(The duration-sweep numbers -- median/P90 drift vs 5/15/30/60 s outages -- are
kept in the provenance sidecar and the body prose; a sweep inset was dropped so
the main panel says one thing well.)

DATA/CAPTION NOTE (RESOLVED 2026-07-25): the committed rep_* window is a 15 s
outage reaching ~45 m error / ~27 m sigma; the chapter caption is aligned to this
15 s window (reconciled by Tracer). This figure is faithful to the cache. The
aggregate 30 s / 145 m median (uliss_p50_30s) lives in the body prose, not this
representative window.

Run: python3 figures/06_outage.py
"""
import hashlib
import numpy as np
from plotstyle import (fig, save, DATA, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX,
                       leader, hero, tint)

NAME = "06_outage"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE

z = np.load(DATA / "06_outage.npz", allow_pickle=True)
t = z["rep_t_s"]
err = z["rep_err_m"]
sig = z["rep_sigma_h_m"]
DUR = float(z["rep_dur_s"])                 # 15 s
step = float(z["rep_reacq_step_m"])         # 29.5 m snap-back
settle = float(z["rep_settle_s"])           # 92.8 s
coast_end = float(z["rep_coast_end_err_m"])  # 41.6 m
# duration sweep
dur = z["dur_s"]
p50 = z["uliss_p50_curve"]
p90 = z["uliss_p90_curve"]

f, ax = fig(figsize=(6.8, 3.5))

# outage window
ax.axvspan(0, DUR, color=tint(SLATE, 0.86), zorder=0)

# reported 1-sigma as a shaded envelope + line; error as the hero
ax.fill_between(t, 0, sig, color=tint(SLATE, 0.55), alpha=0.7, zorder=2, lw=0)
ax.plot(t, sig, color=SLATE, lw=1.2, alpha=0.9, zorder=3)
ax.plot(t, err, **hero(CORAL, lw=2.0))

# focus on this outage's coast + recovery (the route has a later, separate gap
# past ~95 s that is not part of this event)
XMAX = 95.0
YTOP = err.max() * 1.18
ax.set_xlim(t.min(), XMAX)
ax.set_ylim(0, YTOP)
ax.set_xlabel("time relative to outage start (s)")
ax.set_ylabel("horizontal position (m)")
ax.grid(False)
ax.grid(True, axis="y")
ax.axvline(DUR, color=NEUTRAL_GRAY, lw=0.8, ls=":", zorder=2)

# outage-window label (top of the shaded band)
ax.annotate("satellite outage (%d s)" % round(DUR), xy=(DUR / 2, YTOP * 0.995),
            color=NEUTRAL_GRAY, fontsize=7.4, ha="center", va="top")

# coast note (top-left corner) — both curves rise together = honest coasting
ax.annotate("coasting: error $\\propto t^2$\nand $\\sigma$ rises with it\n(the filter stays honest)",
            xy=(9.5, err[np.argmin(np.abs(t - 9.5))]), xytext=(t.min() + 0.5, YTOP * 0.90),
            color=INK, fontsize=7.1, ha="left", va="top",
            arrowprops=leader(NEUTRAL_GRAY, rad=-0.25))

# direct curve labels
ax.annotate("position error", xy=(38, err[np.argmin(np.abs(t - 38))]),
            xytext=(30, YTOP * 0.995), color=CORAL, fontsize=7.6, ha="left",
            va="top", fontweight="bold")
ax.annotate("reported $1\\sigma$", xy=(70.0, sig[np.argmin(np.abs(t - 70.0))]),
            xytext=(62.0, 8.0), color=SLATE, fontsize=7.4,
            ha="left", va="center", arrowprops=leader(SLATE, rad=0.2))

# snap-back
ax.annotate("fast snap-back\n($\\approx$%d m step)" % round(step),
            xy=(DUR + 0.5, err[np.argmin(np.abs(t - (DUR + 0.9)))]),
            xytext=(.23, 1.08), textcoords="axes fraction", color=INK, fontsize=7.1, ha="left",
            va="bottom", arrowprops=leader(NEUTRAL_GRAY, rad=0.0))

# slow heading-limited settle (upper-right clear zone, leader to the tail)
ax.annotate("from here the same path\nas with no outage",
            xy=(86, err[np.argmin(np.abs(t - 86))]), xytext=(46, YTOP * 0.93),
            color=INK, fontsize=7.1, ha="left", va="top", bbox=WBOX,
            arrowprops=leader(NEUTRAL_GRAY, rad=-0.28))

f.subplots_adjust(top=.78)
save(f, NAME)

from provenance import write_prov
write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "06_outage.npz").read_bytes()).hexdigest(),
        "kind": "real",
        "note": "REAL ULISS pedestrian route with a satellite outage masked in "
                "(06_outage.npz, Sable). Position error vs time grows ~t^2 while "
                "coasting (rep_err_m), reported 1-sigma grows with it (rep_sigma_h_m) "
                "= honest coasting. On fix return: fast snap-back (rep_reacq_step_m "
                "29.5 m), then within ~10 s the track is back on the no-outage path; "
                "the later wobble is in the no-outage run too. "
                "Duration-sweep numbers recorded in params (dur_s 5/15/30/60 -> P50 "
                "10/41/145/647 m, P90 30/126/566/3140 m); a sweep inset was dropped to "
                "keep the main panel focused. CAPTION (RESOLVED 2026-07-25): the rep_* "
                "window is 15 s / ~45 m / ~27 m sigma; the chapter caption is aligned "
                "to this 15 s window (Tracer). Figure is faithful to the cache; the "
                "aggregate 30 s / 145 m median lives in the body prose. Tracer-signed.",
        "cache": "book/figures/data/06_outage.npz",
    },
    seed=None,
    # `outage_resettle_s`, not `settle_s`: 06_coldstart's sidecar carried a key of
    # that name for a REPORTED-SIGMA settle (1.78 s) while this one is a post-outage
    # position-ERROR re-settle (~93 s). One name, one chapter, two quantities (CH6-R2).
    params={"rep_dur_s": DUR, "reacq_step_m": step, "outage_resettle_s": settle,
            "coast_end_err_m": coast_end,
            "sweep_dur_s": dur.tolist(), "sweep_p50_m": p50.tolist(),
            "sweep_p90_m": p90.tolist()},
)
