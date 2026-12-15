"""fig:tc-observability -- an augmented state converges only under a motion that
excites it (sec:tc-unified, at the lever-arm concept site).

VISUALIZE-ONLY. Reads `book/figures/data/09_observability.npz` (Cody's augmented
-state experiment) and asserts the fairness conditions against
`09_scenario_observability.npz` (Sable's motion triple). SYNTHETIC with EXACT
INJECTED TRUTH, which is the only reason a true value is drawable at all -- the
caption must disclose it.

Three yaw programs share the same seed, sky, clock, duration and speed profile;
turning arms have matched net yaw. This figure draws only the lever-arm
experiment. Repaired scale-process-noise and reopening outputs share the cache
but are not drawn here; no reopening-jump claim follows from this figure.

WHAT IT ARGUES (one thing): a collapsing uncertainty band is not a converged
state. The constant-turn arm's band closes to 0.42 of its initial width -- nearly
what the genuinely-learning arm achieves -- while its error ends at 1.00 of what
was injected. Watching the covariance alone tells you the wrong story.

WHY THE ENSEMBLE IS ON THE PAGE. The cache's `draw_zero` definition warns that
"reading a single trajectory is what produced the wrong first answer to this
experiment; the trajectory is for the figure's shape and the ensemble keys are
for the claim." So each panel draws draw 0 as a line (shape) AND the whole
ten-draw ensemble as dots at both ends (claim). A panel that showed only the
line would be a kind-draw of a swept quantity.

LAYOUT PLAN -- three panels on one shared y axis, left to right in increasing
excitation:
  (a) straight, (b) constant turn rate, (c) changing turn rate.
  Each panel: a dashed gray truth line at the injected value (scaffold); the
  filter's +/-1 sigma band around its own estimate (slate tint, the CLAIM); draw
  0's estimate as a thin ink line (the shape); ten ink dots just outside each end
  of the axis carrying the ensemble at start and finish (the CLAIM's population).
  A two-line readout in each panel's clear top-left corner gives the band ratio
  in the band's own slate and the error ratio in the dots' own ink, so the
  readout keys itself. ONE annotation, on panel (b), carries the takeaway number.
  A gray footer states the display transform, the ensemble, the shared
  conditions, and the vertical-axis scope.

Warm palette roles: slate = what the filter CLAIMS to know (its band), ink = what
is TRUE (the errors), gray = truth reference and notes.

DISPLAY TRANSFORM, DISCLOSED: the cache publishes the lever-arm ERROR and the
injected truth separately. This script plots the ESTIMATE, error + truth, because
that is the quantity the caption names ("an augmented parameter's estimate ...
and the true value"). Applying a cache's own published definition to make two of
its arrays comparable is a display transform, not a computation, and it is
recorded in the sidecar.

The three-arm lever arrays are unchanged by the 2026-09-12 clone repair.

Run:  python3 figures/09_observability.py
"""
import hashlib
import numpy as np
import matplotlib.pyplot as plt

from plotstyle import DATA, save, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX, leader, tint
from provenance import write_prov

NAME = "09_observability"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE
z = np.load(DATA / "09_observability.npz", allow_pickle=True)
sc = np.load(DATA / "09_scenario_observability.npz", allow_pickle=True)

ARMS = [str(a) for a in z["arm_names"]]
TITLES = {"obs_straight": "straight",
          "obs_constant_turn": "constant turn rate",
          "obs_changing_turn": "changing turn rate"}
AX = 0                                   # forward component of the FRD lever arm
t = np.asarray(z["t_s"])
TRUTH = float(np.asarray(z["headline__lever_truth_frd_m"])[AX])
PRIOR_SIG = float(z["headline__lever_prior_sigma_m"])
N_DRAWS = int(z["headline__lever_n_draws"])

# ── fairness: the arms may differ ONLY in the yaw program ────────────────────
assert float(sc["arms_path_spread_m"]) < 0.01, "the three arms no longer share a path length"
assert float(sc["arms_n_visible_p50_spread"]) == 0.0, "the three arms no longer share a sky"
assert abs(float(z["headline__obs_constant_turn_yaw_net_change_deg"])
           - float(z["headline__obs_changing_turn_yaw_net_change_deg"])) < 0.1, \
    "the two turning arms are no longer matched on net yaw"
assert len(ARMS) == 3, "this figure is a TRIPLE; a two-arm cache cannot support it"

# ── the claim, per arm, straight from the ensemble keys ──────────────────────
band_x = {a: float(np.asarray(z[f"headline__{a}_sigma_final_over_initial"])[AX]) for a in ARMS}
err_x = {a: float(np.asarray(z[f"headline__{a}_rms_err_final_over_injected"])[AX]) for a in ARMS}
eos_x = {a: float(np.asarray(z[f"headline__{a}_err_over_sigma_sq_mean"])[AX]) for a in ARMS}

# the finding the figure exists to draw: one arm's band closes without its error
assert band_x["obs_constant_turn"] < 0.6 and err_x["obs_constant_turn"] > 0.95, \
    "the constant-turn arm no longer shows a collapsed band with an uncollapsed error"
assert band_x["obs_straight"] > 0.95, "the straight arm's band is no longer flat"
assert err_x["obs_changing_turn"] < 0.9, "the changing-turn arm no longer removes any error"

# Authored at the include width (0.92\linewidth = 5.06 in) so nothing is scaled
# down on the page: at 5.55 in the tight bbox came out 428 pt, which would have
# put the smallest type at 5.8 pt, under the 6 pt floor.
f, axes = plt.subplots(1, 3, figsize=(4.95, 2.58), sharey=True,
                       gridspec_kw=dict(wspace=0.10, left=0.115, right=0.992,
                                        bottom=0.375, top=0.905))

FS = 6.8
T0, T1 = float(t[0]), float(t[-1])
DOT_L, DOT_R = T0 - 17.0, T1 + 17.0

for k, (ax, arm) in enumerate(zip(axes, ARMS)):
    err = np.asarray(z[f"{arm}_lever_err_m"])[:, AX]
    sig = np.asarray(z[f"{arm}_lever_sigma_m"])[:, AX]
    est = TRUTH + err                       # display transform, disclosed above
    ens0 = TRUTH + np.asarray(z["lever_draws_m"])[:, AX]
    ens1 = TRUTH + np.asarray(z[f"{arm}_lever_final_err_ensemble_m"])[:, AX]

    ax.axhline(TRUTH, color=NEUTRAL_GRAY, lw=0.9, ls=(0, (4, 2.6)), alpha=0.7, zorder=2.5)
    ax.fill_between(t, est - sig, est + sig, color=tint(SLATE, 0.82), lw=0, zorder=2)
    ax.plot(t, est - sig, color=SLATE, lw=0.8, alpha=0.9, zorder=3)
    ax.plot(t, est + sig, color=SLATE, lw=0.8, alpha=0.9, zorder=3)
    ax.plot(t, est, color=INK, lw=1.15, zorder=5)

    for x, ens in ((DOT_L, ens0), (DOT_R, ens1)):
        ax.plot(np.full_like(ens, x), ens, ls="none", marker="o", ms=2.1,
                mfc=INK, mec="none", alpha=0.75, clip_on=False, zorder=6)

    ax.set_xlim(DOT_L - 10, DOT_R + 10)
    # asymmetric headroom: the readout needs a band of clear air above the widest
    # part of the sigma band AND above the highest ensemble dot (1.2 + 0.99).
    ax.set_ylim(TRUTH - 1.42, TRUTH + 1.62)
    ax.set_xticks([0, 150, 300])
    ax.grid(False)
    ax.tick_params(labelsize=6.5)
    ax.set_xlabel("time (s)", fontsize=7.3)
    ax.set_title(f"({'abc'[k]}) {TITLES[arm]}", fontsize=7.5, color=INK, pad=3.5)

    # the readout keys itself: band ratio in the band's slate, error ratio in ink
    ax.text(0.135, 0.975, f"band  {band_x[arm]:.2f}$\\times$", transform=ax.transAxes,
            fontsize=FS, color=SLATE, ha="left", va="top", zorder=8)
    ax.text(0.135, 0.868, f"error  {err_x[arm]:.2f}$\\times$", transform=ax.transAxes,
            fontsize=FS, color=INK, ha="left", va="top", zorder=8)

axes[0].set_ylabel("lever arm, forward\ncomponent (m)", fontsize=7.3)
axes[0].set_yticks([0.5, 1.0, 1.5, 2.0])

# the ONE in-figure annotation, on the arm the figure exists for
ct = axes[ARMS.index("obs_constant_turn")]
# No leader: the note sits inside the only panel it can be about, and a short
# leader to the band rendered as a stray caret.
ct.text(0.08, 0.035, f"band closes; error stays\n"
        f"mean $(e/\\sigma)^2$: {eos_x['obs_constant_turn']:.1f}\nnominal expectation: 1",
        transform=ct.transAxes, fontsize=6.5, color=INK, ha="left", va="bottom",
        zorder=9, bbox=WBOX)


# Footer at FIGURE level, hand-wrapped: anchored to the axes it overflowed the
# canvas to the right and the tight bbox silently grew the page.
f.text(0.012, 0.015,
       f"Truth dashed; the slate band is the filter's own $\\pm1\\sigma$; the line is draw 0, the dots all "
       f"{N_DRAWS} draws at each end.\n"
       f"band $=$ final over initial $1\\sigma$;  error $=$ final over injected RMS error, both over the ensemble.",
       fontsize=6.3, color=NEUTRAL_GRAY, ha="left", va="bottom", linespacing=1.45)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "cache": "book/figures/data/09_observability.npz",
        "fairness_cache": "book/figures/data/09_scenario_observability.npz",
        "cache_prov": "book/figures/data/09_observability.prov.json",
        "generator": "sim.gnss_scenario observability triple (Sable) + the augmented-state "
                     "experiment (Cody, book/code/09_observability.py)",
        "cache_sha256": hashlib.sha256((DATA / "09_observability.npz").read_bytes()).hexdigest(),
        "note": "Synthetic exact truth; three yaw programs with shared path and sky and matched net yaw between turning arms. Lever-arm arrays are unchanged by the 2026-09-12 clone repair. Plot uses estimate = injected truth + cached error. Draw 0 provides the trace, all ten draws provide start/end dots, and annotations use cached ensemble ratios. The repaired scale/noQ/reopening experiment is not drawn in this figure.",
    },
    seed=20260729,
    params={
        "caption_proposal": "A contracting uncertainty band does not establish convergence. In this synthetic experiment with exact injected truth, straight travel, constant turn rate and changing turn rate share the same path length and sky; the turning arms have matched net yaw. Each panel draws the forward lever-arm estimate and its reported one-sigma band for draw zero, plus all ten ensemble estimates at the start and end. The constant-turn arm contracts its band to %.2f of its initial width while its RMS error remains %.2f of its injected value. The changing-turn arm contracts both. Ratios are ensemble summaries; only the forward lever component is drawn." % (band_x["obs_constant_turn"], err_x["obs_constant_turn"]),
        "alt_text_proposal": "Three panels compare straight, constant-turn and changing-turn motion. The constant-turn uncertainty band narrows while the ensemble error remains; changing turn rate reduces the error. This figure contains no scale-state reopening comparison.",
        "component": "forward (index 0 of the FRD lever arm)",
        "injected_truth_m": TRUTH, "prior_sigma_m": PRIOR_SIG, "n_draws": N_DRAWS,
        "sigma_final_over_initial": band_x,
        "rms_err_final_over_injected": err_x,
        "err_over_sigma_sq_mean": eos_x,
        "vertical_component_note": "all three arms turn about Down only, so the down "
                                   "component's sigma ratio is ~0.998 in every arm; the "
                                   "figure states this rather than drawing it",
        "oracle_probe_not_drawn": "ORACLE_heading_pinned_* is a mechanism probe on an "
                                  "oracle diet and is deliberately absent from the figure",
    },
)
