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

CORRECTED 2027-01 (errata 6): the cache behind this figure used to hold ten injected
errors on ONE noise realisation. It now holds 200 draws, each on its own noise. The
component drawn changed from forward to sideways (right), because that is the one the
changing turn actually improves; the forward one is stated in the caption.

WHAT IT ARGUES (one thing): a narrowing uncertainty band is not a converged estimate.
Both turning arms narrow the band to under half. Only one of them also shrinks the
error; the other ends with a LARGER error than it was given. Watching the covariance
alone tells you the wrong story.

WHY THE ENSEMBLE IS ON THE PAGE: reading a single trajectory is what produced the wrong
first answer to this experiment. Each panel draws draw 0 as a line (shape) and every
draw as a dot at both ends (claim).

LAYOUT: three panels on one shared y axis, left to right in increasing excitation. The
takeaway is the title. Every mark is labelled where it is drawn, once, so there is no
legend to decode: slate = what the filter CLAIMS (its band), ink = the estimates, gray
dashes = the true value.

DISPLAY TRANSFORM, DISCLOSED: the cache publishes the lever-arm ERROR and the
injected truth separately. This script plots the ESTIMATE, error + truth, because
that is the quantity the caption names ("an augmented parameter's estimate ...
and the true value"). Applying a cache's own published definition to make two of
its arrays comparable is a display transform, not a computation, and it is
recorded in the sidecar.

The lever arrays were re-emitted 2027-01 with fresh noise per draw.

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
AX = 1                                   # sideways (right) component of the FRD lever arm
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

# the finding the figure exists to draw: both bands close, one error does not. The
# 95 percent intervals carry the assert, so a kind ensemble cannot satisfy it alone.
ci = {a: np.asarray(z[f"headline__{a}_rms_err_final_over_injected_ci95"])[AX] for a in ARMS}
assert band_x["obs_constant_turn"] < 0.6 and ci["obs_constant_turn"][0] > 1.0, \
    "the constant-turn arm no longer shows a narrowed band with a grown error"
assert band_x["obs_straight"] > 0.95, "the straight arm's band is no longer flat"
assert band_x["obs_changing_turn"] < 0.6 and ci["obs_changing_turn"][1] < 1.0, \
    "the changing-turn arm no longer removes sideways error"

# Authored at the include width (0.92\linewidth = 5.06 in) so nothing is scaled down.
f, axes = plt.subplots(1, 3, figsize=(4.95, 2.75), sharey=True,
                       gridspec_kw=dict(wspace=0.10, left=0.115, right=0.992,
                                        bottom=0.165, top=0.735))
FS = 6.8
T0, T1 = float(t[0]), float(t[-1])
DOT_L, DOT_R = T0 - 20.0, T1 + 20.0
YMAX = 1.05 * max(float(np.abs(np.asarray(z[k])[:, AX]).max()) for k in
                  ["lever_draws_m"] + [f"{a}_lever_final_err_ensemble_m" for a in ARMS])

for k, (ax, arm) in enumerate(zip(axes, ARMS)):
    err = np.asarray(z[f"{arm}_lever_err_m"])[:, AX]
    sig = np.asarray(z[f"{arm}_lever_sigma_m"])[:, AX]
    est = TRUTH + err                       # display transform, disclosed above
    ens0 = TRUTH + np.asarray(z["lever_draws_m"])[:, AX]
    ens1 = TRUTH + np.asarray(z[f"{arm}_lever_final_err_ensemble_m"])[:, AX]

    ax.axhline(TRUTH, color=NEUTRAL_GRAY, lw=0.9, ls=(0, (4, 2.6)), alpha=0.7, zorder=4)
    ax.fill_between(t, est - sig, est + sig, color=tint(SLATE, 0.78), lw=0, zorder=2)
    ax.plot(t, est - sig, color=SLATE, lw=0.8, alpha=0.9, zorder=3)
    ax.plot(t, est + sig, color=SLATE, lw=0.8, alpha=0.9, zorder=3)
    ax.plot(t, est, color=INK, lw=1.15, zorder=5)
    for x, ens in ((DOT_L, ens0), (DOT_R, ens1)):
        ax.plot(np.full_like(ens, x), ens, ls="none", marker="o", ms=2.2,
                mfc=INK, mec="none", alpha=0.28, clip_on=False, zorder=6)

    ax.set_xlim(DOT_L - 12, DOT_R + 12)
    ax.set_ylim(TRUTH - YMAX, TRUTH + YMAX)
    ax.set_xticks([0, 150, 300])
    ax.grid(False)
    ax.tick_params(labelsize=6.5)
    ax.set_xlabel("time (s)", fontsize=7.3)
    ax.text(0.5, 1.235, f"({'abc'[k]}) {TITLES[arm]}", transform=ax.transAxes,
            fontsize=7.5, color=INK, ha="center", va="bottom")
    ax.text(0.5, 1.125, f"claimed spread {band_x[arm]:.2f}$\\times$", transform=ax.transAxes,
            fontsize=FS, color=SLATE, ha="center", va="bottom")
    ax.text(0.5, 1.015, f"actual error {err_x[arm]:.2f}$\\times$", transform=ax.transAxes,
            fontsize=FS, color=INK, ha="center", va="bottom")

axes[0].set_ylabel("lever arm, sideways\ncomponent (m)", fontsize=7.3)
# each mark named once, where it is drawn
axes[0].text(150, TRUTH + 0.60, "claimed $\\pm1\\sigma$", fontsize=6.5, color=SLATE,
             ha="center", va="bottom", zorder=8)
axes[0].text(150, TRUTH - 0.10, "one run", fontsize=6.5, color=INK, ha="center",
             va="top", zorder=8)
axes[0].text(6, TRUTH - 0.86 * YMAX, f"dots: {N_DRAWS} runs,\nstart and end", fontsize=6.5,
             color=INK, ha="left", va="center", zorder=8)
axes[1].text(290, TRUTH - 0.86 * YMAX, "dashes: true value", fontsize=6.5,
             color=NEUTRAL_GRAY, ha="right", va="center", zorder=8)
f.text(0.5, 0.985, "A narrowing band is not a converged estimate", fontsize=8.6,
       color=INK, ha="center", va="top", fontweight="bold")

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
        "note": "Synthetic exact truth; three yaw programs with shared path and sky and matched net yaw between turning arms. Lever-arm arrays re-emitted 2027-01 with fresh noise per draw (errata 6). Plot uses estimate = injected truth + cached error. Draw 0 provides the trace, all draws provide start/end dots, and annotations use cached ensemble ratios. The repaired scale/noQ/reopening experiment is not drawn in this figure.",
    },
    seed=20260729,
    params={
        "caption_proposal": "see the caption of fig:tc-observability",
        "alt_text_proposal": "Three panels compare straight, constant-turn and changing-turn motion. Both turning runs narrow the claimed uncertainty to under half. The error grows in the constant turn and shrinks in the changing turn.",
        "component": "sideways (index 1, right, of the FRD lever arm)",
        "injected_truth_m": TRUTH, "prior_sigma_m": PRIOR_SIG, "n_draws": N_DRAWS,
        "sigma_final_over_initial": band_x,
        "rms_err_final_over_injected": err_x,
        "rms_err_final_over_injected_ci95": {a: [float(x) for x in ci[a]] for a in ARMS},
        "err_over_sigma_sq_mean": eos_x,
        "vertical_component_note": "all three arms turn about Down only, so the down "
                                   "component's sigma ratio is ~0.998 in every arm; the "
                                   "figure states this rather than drawing it",
        "oracle_probe_not_drawn": "ORACLE_heading_pinned_* is a mechanism probe on an "
                                  "oracle diet and is deliberately absent from the figure",
    },
)
