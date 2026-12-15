"""Figure: the tracker end to end on a real outdoor route (fig:ot-benchmark),
sec:ot-case-study. The chapter's worked-pipeline (capstone) figure.

VISUALIZE-ONLY. Reads Cody's committed cache `06_benchmark.npz` (the ULISS `u_*`
pedestrian anchor: the loosely-coupled tracker run end to end against an
independent foot-mounted reference trajectory). Numbers match the benchmark cache
and the examplebox prose; nothing is computed here.

(a) The estimated ground track over the independent foot-truth reference, with the
    tail region -- where satellite geometry weakens and the track diverges most --
    marked (max 44.6 m).
(b) The honest metrics ladder: total horizontal error as median (dot) -> P90 (bar)
    -> tail/P99 (tick), plus the median along/cross-track decomposition. Reported
    without a bare mean, the point of the section.

Axes of the map are the foot-truth's aligned local horizontal plane (x, y in m),
not asserted to be East/North.

Run:  python3 book/figures/06_benchmark.py              (FULL arm -> out/)
      FIG_ARM=fast python3 book/figures/06_benchmark.py  (FAST cache -> scratch dir)
"""
import hashlib
import os
import tempfile
from pathlib import Path
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, leader
from provenance import write_prov
import plotstyle
import matplotlib.pyplot as plt

NAME = "06_benchmark"
ARM = os.environ.get("FIG_ARM", "full")
assert ARM in ("full", "fast"), ARM
_SUF = "_fast" if ARM == "fast" else ""
if ARM == "fast":        # smoke render: never overwrite the book PDF or its sidecar
    plotstyle.OUT = Path(os.environ.get("FIG_FAST_OUT", tempfile.mkdtemp()))
z = np.load(DATA / f"{NAME}{_SUF}.npz", allow_pickle=True)
est, tru, perr = z["u_est_xy"], z["u_truth_xy"], z["u_perr"]
p50, p90, p99 = float(z["u_pos_err_p50_m"]), float(z["u_pos_err_p90_m"]), float(z["u_pos_err_p99_m"])
along, cross = float(z["u_along_p50_m"]), float(z["u_cross_p50_m"])
track_len = float(z["u_track_len_m"])
imax = int(np.argmax(perr))

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

f, (axM, axL) = plt.subplots(1, 2, figsize=(6.5, 3.3),
                             gridspec_kw={"width_ratios": [1.25, 1.0], "wspace": 0.30})

# ============ (a) estimated track vs foot-truth reference ============
axM.plot(tru[:, 0], tru[:, 1], color=NEUTRAL_GRAY, lw=2.2, alpha=0.55,
         label="reference (foot truth)", solid_capstyle="round")
axM.plot(est[:, 0], est[:, 1], color=TEAL, lw=1.3, label="estimated track")
axM.plot(*est[0], "s", color=INK, ms=5, zorder=6)
axM.text(est[0, 0] - 4, est[0, 1] + 2, "start", fontsize=7.5, color=INK, ha="right")
# tail: the worst-error point, connector est<->truth
axM.plot([tru[imax, 0], est[imax, 0]], [tru[imax, 1], est[imax, 1]],
         color=CORAL, lw=1.0, ls=":")
axM.plot(*est[imax], "o", color=CORAL, ms=6, mec=INK, mew=0.5, zorder=6)
# the worst point sits at the bottom-RIGHT corner (axes frac 0.73, 0.05),
# hard against the panel edge -- anchoring the note at xy+(5,8) in data coords
# pushed it OUT of the axes and over panel (b)'s row labels, destroying both
# strings (Vista 2026-08-26 blocker). Composition, measured against the cache:
# the top strip is empty right of x-frac 0.32 (the track leaves it only at the
# start), so the LEGEND moves to the upper right and the note takes the
# vacated lower-left (no track below y-frac 0.16 for x-frac < 0.62), with a
# shallow leader that runs UNDER the dotted connector to the coral dot.
axM.annotate((r"worst error: %.0f\,m" % perr.max()),
             xy=(est[imax, 0], est[imax, 1]), xycoords="data",
             xytext=(0.03, 0.03), textcoords="axes fraction",
             fontsize=7.5, color=CORAL, ha="left", va="bottom",
             arrowprops=leader(CORAL, rad=-0.08, lw=0.8))
axM.set_xlabel("x (m)")
axM.set_ylabel("y (m)")
axM.set_aspect("equal", adjustable="datalim")
axM.set_title(r"\textbf{(a)} estimated track vs reference \textnormal{\footnotesize (real pedestrian)}",
              fontsize=9, loc="left")
axM.legend(loc="upper right", fontsize=7.5, frameon=True, framealpha=0.9,
           edgecolor="none", facecolor="white")
for s in ("right", "top"):
    axM.spines[s].set_visible(False)

# ============ (b) metrics ladder ============
rows = [("horizontal\n(total)", p50, p90, p99, 2),
        ("along-track", along, None, None, 1),
        ("cross-track", cross, None, None, 0)]
for lab, med, hi, tail, y in rows:
    if hi is not None:
        axL.plot([med, hi], [y, y], color=SLATE, lw=5, solid_capstyle="round", alpha=0.85)
        axL.plot([tail, tail], [y - 0.16, y + 0.16], color=CORAL, lw=2.2)
        axL.annotate(r"P90 %.1f" % hi, (hi, y), (hi, y + 0.26), fontsize=7.5,
                     color=SLATE, ha="center", va="bottom")
        axL.annotate(r"tail %.1f" % tail, (tail, y), (tail, y + 0.26), fontsize=7.5,
                     color=CORAL, ha="center", va="bottom")
    axL.plot([med], [y], "o", color=TEAL, ms=8, mec=INK, mew=0.6, zorder=5)
    axL.annotate((r"%.1f" % med) + ("" if hi is not None else r"\,m (median)"),
                 (med, y), (med if hi is not None else med + 1.0, y - 0.30), fontsize=8, color=INK if hi is None else TEAL,
                 ha="center" if hi is not None else "left", va="top")

axL.set_yticks([r[4] for r in rows])
axL.set_yticklabels([r[0] for r in rows], fontsize=8)
axL.set_ylim(-0.7, 2.7)
axL.set_xlim(0, p99 * 1.12)
axL.set_xlabel("horizontal position error (m)")
axL.set_title(r"\textbf{(b)} error ladder \textnormal{\footnotesize (no mean)}", fontsize=9, loc="left")
# key
axL.text(0.98, 0.97, r"$\bullet$ median \quad \rule{5mm}{1.2mm} P50$\to$P90 \quad $|$ tail",
         transform=axL.transAxes, ha="right", va="top", fontsize=6.8, color=NEUTRAL_GRAY)
axL.text(0.98, 0.155, r"median %.1f\,m over a %.0f\,m walk" % (p50, track_len),
         transform=axL.transAxes, ha="right", va="bottom", fontsize=7.5, color=INK)
for s in ("right", "top"):
    axL.spines[s].set_visible(False)

save(f, NAME)
if ARM != "full":
    raise SystemExit(0)       # fast smoke render: no sidecar

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS (Fu 2023) pedestrian anchor vs INDEPENDENT foot-mounted truth; loosely-coupled tracker (sim/tracker.py)",
        "version": "coder-expert 06_tracker_benchmark.py / sim.tracker",
        "license": "Etalab Open License 2.0 (ULISS data); nvmt code MIT",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "cache_sha256": hashlib.sha256((DATA / f"{NAME}.npz").read_bytes()).hexdigest(),
        "producer_provenance": f"book/figures/data/{NAME}.prov.json",
        "refresh_scope": "2026-09-12 full-marginal NEES repair changes synthetic keys only. This figure draws unchanged real ULISS accuracy arrays; no NEES or global consistency verdict is drawn.",
        "note": "Capstone end-to-end figure. (a) estimated ground track over the "
                "independent foot-truth reference (aligned local horizontal x,y; NOT "
                "asserted E/N), tail region (max %.1f m, ~75%% along) marked. (b) "
                "non-naive ladder: total horizontal P50 %.2f -> P90 %.2f -> tail(P99) "
                "%.2f m, plus median along %.2f / cross %.2f decomposition, over a "
                "%.0f m walk. Numbers match the benchmark cache + examplebox prose; "
                "no bare mean. VISUALIZE-only. -> motion-tracking (Tracer) sign-off."
                % (perr.max(), p50, p90, p99, along, cross, track_len),
    },
    seed=None,
    params={"p50_m": p50, "p90_m": p90, "p99_m": p99, "along_p50_m": along,
            "cross_p50_m": cross, "track_len_m": track_len, "max_err_m": float(perr.max())},
)
