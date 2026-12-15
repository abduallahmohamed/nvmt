"""Figure: the shared signature of a stress event (fig:sc-stress),
sec:sc-stress.

VISUALIZE-ONLY. Reads Cody's committed cache `04_stress.npz`, a DOCUMENTED-
SYNTHETIC board-flex model (CH4-R5: no commercial-safe real stress/strain IMU+mag
dataset exists). No numbers computed here.

Two panels share the time axis, with the single mechanical event marked. At that
one event both signatures appear together: the inertial bias steps to a new
constant (top), and the corrected magnetometer norm departs from its geomagnetic
reference (bottom). The bias is shown as deviation from its pre-event mean, since
the small step (tenths of a deg/s) rides on a large constant offset. Every panel
carries the synthetic-model disclosure.

Run:  python3 figures/04_stress.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "04_stress"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
te = float(z["event_time_s"])
F = float(z["F_uT"])
tb, gb = z["t_bias_s"], z["gyro_bias_dps"]
tm, mnorm = z["t_s"], z["mag_norm_uT"]
step_true = z["gyro_bias_step_true_dps"]
norm_pre, norm_post = float(z["norm_err_pre_uT"]), float(z["norm_err_post_uT"])

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]
pre_mean = gb[tb < te].mean(0)
dev = gb - pre_mean                       # deviation from the pre-event bias

f, (axB, axM) = plt.subplots(2, 1, figsize=(5.6, 3.7), sharex=True,
                             gridspec_kw={"hspace": 0.16})

# ---- (a) inertial bias deviation, steps at the event ----
for i, (c, lab) in enumerate(zip([SLATE, TEAL, AMBER], ["x", "y", "z"])):
    axB.plot(tb, dev[:, i], color=c, lw=1.2, label=r"$b_{g,%s}$" % lab)
axB.axvline(te, color=CORAL, lw=1.2, ls="--")
axB.axhline(0, color=NEUTRAL_GRAY, lw=0.6, alpha=0.5)
axB.set_ylabel(r"gyro bias step (deg/s)")
# legend moved to the upper RIGHT: at upper left its third entry ("b_{g,z}")
# sat under the "mechanical stress event" event label (Vista 2026-08-26 sweep).
# The traces top out at +0.51 deg/s, below the card.
axB.legend(loc="lower right", bbox_to_anchor=(1, 1.05), fontsize=7.5, ncol=3, frameon=False, columnspacing=1.0, handlelength=1.2)
axB.annotate(r"bias steps to a new constant", xy=(te + 35, dev[tb >= te][:, 2].mean()),
             xytext=(te + 35, 0.66), fontsize=8, color=INK, ha="center", va="center",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.8))
axB.set_ylim(top=0.78)
axB.set_title(r"\textbf{(a)} inertial bias", fontsize=9, loc="left")
for s in ("right", "top"):
    axB.spines[s].set_visible(False)

# ---- (b) magnetometer norm departs from the field reference ----
axM.axhline(F, color=NEUTRAL_GRAY, lw=1.0, ls=":")
# 1.3 uT above the reference, not 0.4: the norm trace RIDES at F before the
# event and struck the label (Vista 2026-08-26).
axM.text(2, F + 1.3, r"WMM reference $F=%.0f$ $\mu$T" % F, fontsize=7.5,
         color=NEUTRAL_GRAY, ha="left", va="bottom")
axM.plot(tm, mnorm, color=SLATE, lw=1.0)
axM.axvline(te, color=CORAL, lw=1.2, ls="--")
axM.set_ylim(mnorm.min() - 1.2, mnorm.max() + 1.8)
axM.annotate((r"norm departs the reference" "\n" r"($%.1f\!\to\!%.1f$ $\mu$T error)") % (norm_pre, norm_post),
             xy=(te + 3, mnorm[(tm > te) & (tm < te + 8)].max()), xytext=(16, mnorm.max() + 0.6),
             fontsize=8, color=INK, ha="left", va="top",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.8))
axM.set_ylabel(r"$\lVert\mathbf{m}\rVert$ ($\mu$T)")
axM.set_xlabel("time (s)")
axM.set_xlim(tm.min(), tm.max())
axM.set_title(r"\textbf{(b)} magnetometer norm", fontsize=9, loc="left")
for s in ("right", "top"):
    axM.spines[s].set_visible(False)

# shared event label + synthetic disclosure
# horizontal at the top edge, ending just left of the event rule: the rotated
# version ran the full panel height and the stepping traces crossed it (Vista
# 2026-08-26 label-struck class)
axB.text(te - 0.8, axB.get_ylim()[1] * 0.99, "mechanical stress event",
         fontsize=7, color=CORAL, ha="right", va="top")
# top-RIGHT corner: the trace hugs the bottom band at both ends of the trial,
# so no bottom placement clears it (Vista 2026-08-26 strike); post-event it
# sits at ~50 while the top-right (above the event spike's reach) is empty.
axM.text(tm.max(), axM.get_ylim()[1] - 0.4, "documented-synthetic board-flex model",
         ha="right", va="top", fontsize=6.8, color=NEUTRAL_GRAY, style="italic")

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "dataset": "documented-synthetic board-flex stress model (CH4-R5; no commercial-safe real stress IMU+mag dataset exists)",
        "version": "coder-expert 04_stress.py / sim.scenarios.stress_event_log",
        "license": "nvmt code MIT (synthetic)",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "SYNTHETIC (disclosed in-figure + caption). At one mechanical event "
                "(t=%.0f s) two signatures appear together: the inertial gyro bias "
                "steps to a new constant (shown as deviation from the pre-event "
                "mean; true step %s deg/s) and the corrected magnetometer norm "
                "departs from the WMM reference F=%.0f uT (error %.2f->%.2f uT; "
                "hard-iron re-magnetization step). Ties Ch2 online-hard-iron recal by "
                "cref. VISUALIZE-only. -> imu-mems (Ivy) sign-off."
                % (te, np.round(step_true, 2).tolist(), F, norm_pre, norm_post),
    },
    seed=None,
    params={"event_time_s": te, "F_uT": F, "gyro_bias_step_true_dps": np.round(step_true, 3).tolist(),
            "norm_err_pre_uT": norm_pre, "norm_err_post_uT": norm_post,
            "incl_std_pre_deg": float(z["incl_std_pre_deg"]), "incl_std_post_deg": float(z["incl_std_post_deg"])},
)
