"""Figure: the full capstone pipeline (calibration + attitude filter;
conditioning sits upstream) end to end on real data
(fig:af-case-study), sec:af-case-study capstone.

Data: REAL BROAD (Laidig 2021, CC-BY-4.0), the capstone AttitudePipeline
(sim/pipeline.py) run end to end vs OptiTrack truth. Computed + cached by
coder-expert (`book/code/03_case_study`); this script only REPLOTS
`book/figures/data/03_case_study.npz`, no recompute.

Two panels, honest to what the pipeline actually buys:
 (a) CLEAN trial -- the CALIBRATION story. A CONTROLLED INJECTED
     miscalibration (hard-iron (15,-10,8) uT + gyro bias (2,-1.5,1) deg/s,
     disclosed) is recovered by the calibration stack: heading error
     with calibration stays low while the same pipeline WITHOUT calibration
     drifts and swings, a 3.4x heading-P90 improvement (5.2 vs 17.6 deg).
 (b) DISTURBANCE trial -- the GATE story, honestly MODEST. Through a real
     magnet event (field norm departing from the reference), the
     inclination-consistency gate trims the heading tail (P90 5.3 -> 4.7,
     worst 7.9 -> 7.3 deg) while the median is essentially unchanged. The
     field norm on the right axis shows where the disturbance is. No drama is
     drawn that the data does not support.

Run:  python3 figures/03_case_study.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NPZ = DATA / "03_case_study.npz"
z = np.load(NPZ, allow_pickle=True)

PROB = WARM_PALETTE[1]      # coral = no-cal / gate-off (the worse config)
GOOD = WARM_PALETTE[2]      # teal  = with-cal / gate-on (the pipeline)
WBOX = dict(facecolor="white", alpha=0.9, edgecolor="none", boxstyle="round,pad=0.2")

# scalars
cal_gain = float(z["case_clean_cal_gain"])
cal_p90 = float(z["case_clean_hdg_p90"])
nocal_p90 = float(z["case_clean_nocal_hdg_p90"])
on_tail, off_tail = float(z["case_dist_on_hdg_tail"]), float(z["case_dist_off_hdg_tail"])
on_p90, off_p90 = float(z["case_dist_on_hdg_p90"]), float(z["case_dist_off_hdg_p90"])
on_p50, off_p50 = float(z["case_dist_on_hdg_p50"]), float(z["case_dist_off_hdg_p50"])
F_ref = float(z["dist_F_ref_uT"])
ih = z["inj_hard_iron_uT"]; ig = z["inj_gyro_bias_dps"]
# format the injected values EXACTLY as disclosed (gyro bias has a .5 term;
# rounding it to an integer would misstate the disclosure)
HI = f"({ih[0]:g},{ih[1]:g},{ih[2]:g})"
GB = f"({ig[0]:g},{ig[1]:g},{ig[2]:g})"

f, (axa, axb) = fig(2, 1, figsize=(5.6, 6.2),
                    gridspec_kw={"hspace": 1.0, "left": 0.10, "right": 0.885,
                                 "top": 0.92, "bottom": 0.095})

# ── (a) CLEAN trial: calibration recovers the injected miscal ─────────────
ta = z["clean_t_s"]
axa.plot(ta, z["clean_hd_off_deg"], "-", lw=0.9, color=PROB, alpha=0.85,
         label="no calibration")
axa.plot(ta, z["clean_hd_on_deg"], "-", lw=1.3, color=GOOD,
         label="full pipeline (calibrated)")
axa.set_xlim(0, ta.max())
axa.set_ylim(0, max(76.0, float(np.nanmax(z["clean_hd_off_deg"])) * 1.06))
axa.set_xlabel("time (s)", fontsize=8)
axa.set_ylabel(r"heading error (deg)", fontsize=8.5)
axa.legend(loc="lower left", bbox_to_anchor=(0, 1.035), ncol=2, fontsize=6.6, frameon=False, handlelength=1.6)
axa.text(0.5, 1.22, "(a) clean trial: calibration recovers an injected miscalibration",
         transform=axa.transAxes, fontsize=7.4, ha="center", va="bottom",
         color=NEUTRAL_GRAY)
axa.text(0.985, -0.36,
         rf"injected: hard-iron ${HI}\,\mu$T, gyro bias ${GB}\,^\circ$/s" "\n"
         rf"$\Rightarrow$ recovered: heading P90 {nocal_p90:.1f}$^\circ$ "
         rf"$\to$ {cal_p90:.1f}$^\circ$ (${cal_gain:.1f}\times$ better)",
         transform=axa.transAxes, fontsize=6.3, ha="right", va="top",
         color=INK, bbox=None)

# ── (b) DISTURBANCE trial: the gate trims a MODEST tail ───────────────────
tb = z["dist_t_s"]
# field norm on a twin axis (context: where the magnet event is)
axb2 = axb.twinx()
axb2.spines["right"].set_visible(True)   # twin axis keeps its own right spine
axb2.plot(tb, z["dist_field_norm_uT"], "-", lw=0.7, color=NEUTRAL_GRAY, alpha=0.45)
axb2.axhline(F_ref, color=NEUTRAL_GRAY, lw=0.7, ls="--", alpha=0.7)
axb2.set_ylim(10, 82)
axb2.set_ylabel(r"field norm ($\mu$T)", fontsize=8, color=NEUTRAL_GRAY)
axb2.tick_params(axis="y", labelsize=7, colors=NEUTRAL_GRAY)
# 5 uT below the rule, not 1.5: at 1.5 the field-norm trace, riding back at
# ~F_ref after the event, struck the label (Vista 2026-08-26).
axb2.text(tb.max() * 0.99, F_ref - 5.0, rf"$F_\mathrm{{ref}}={F_ref:.0f}$",
          fontsize=6.0, color=NEUTRAL_GRAY, ha="right", va="top")

axb.plot(tb, z["dist_hd_off_deg"], "-", lw=0.9, color=PROB, alpha=0.85,
         label="magnetometer always on", zorder=5)
axb.plot(tb, z["dist_hd_on_deg"], "-", lw=1.2, color=GOOD,
         label="field-norm gated", zorder=6)
axb.set_xlim(0, tb.max())
axb.set_ylim(0, 9.6)
axb.set_zorder(axb2.get_zorder() + 1)         # heading traces above field norm
axb.patch.set_visible(False)
axb.set_xlabel("time (s)", fontsize=8)
axb.set_ylabel(r"heading error (deg)", fontsize=8.5)
axb.legend(loc="lower left", bbox_to_anchor=(0, 1.035), ncol=2, fontsize=6.6, frameon=False, handlelength=1.6)
axb.text(0.5, 1.22, "(b) disturbance trial: the gate trims a modest tail, not a catastrophe",
         transform=axb.transAxes, fontsize=7.4, ha="center", va="bottom",
         color=NEUTRAL_GRAY)
# metrics as a 2-line block, centered right of the upper-left legend
axb.text(0.5, -0.36,
         rf"worst {off_tail:.1f}$\to${on_tail:.1f}$^\circ$, P90 {off_p90:.1f}$\to${on_p90:.1f}$^\circ$" "\n"
         rf"median {off_p50:.1f}$\to${on_p50:.1f}$^\circ$ (essentially unchanged)",
         transform=axb.transAxes, fontsize=6.2, ha="center", va="top",
         color=INK, bbox=None)

axb2.grid(False)
save(f, "03_case_study")

write_prov(
    "03_case_study",
    script="book/figures/03_case_study.py",
    data_source={
        "kind": "real+injected",
        "dataset": "BROAD (Laidig 2021): clean 19_undisturbed_slow_combined_240s, "
                   "disturbed 28_disturbed_stationary_magnet_A",
        "version": "capstone AttitudePipeline sim/pipeline.py; harness book/code/03_case_study",
        "license": "CC-BY-4.0",
        "cached_array": "book/figures/data/03_case_study.npz",
        "note": "REAL BROAD end-to-end capstone pipeline vs OptiTrack. (a) CLEAN "
                f"trial with a CONTROLLED INJECTED miscalibration (hard-iron {HI} uT, "
                f"gyro bias {GB} deg/s, disclosed) recovered "
                f"by the calibration: heading P90 {nocal_p90:.1f}->{cal_p90:.1f} "
                f"deg ({cal_gain:.1f}x). (b) DISTURBANCE trial: inclination gate trims "
                f"a MODEST tail (worst {off_tail:.2f}->{on_tail:.2f}, P90 {off_p90:.2f}->"
                f"{on_p90:.2f}, median ~unchanged) -- drawn honestly, no false drama. "
                + str(z["provenance"]),
    },
    seed=int(z["seed"]) if str(z["seed"]).isdigit() else 20260713,
    params={
        "clean_trial": str(z["clean_trial"]), "dist_trial": str(z["dist_trial"]),
        "injected_hard_iron_uT": [float(v) for v in ih],
        "injected_gyro_bias_dps": [float(v) for v in ig],
        "recovered_hard_iron_uT": [float(v) for v in z["recovered_hard_iron_uT"]],
        "recovered_gyro_bias_dps": [float(v) for v in z["recovered_gyro_bias_dps"]],
        "clean_cal_gain": cal_gain, "clean_cal_p90": cal_p90, "clean_nocal_p90": nocal_p90,
        "dist_on_off_tail": [on_tail, off_tail], "dist_on_off_p90": [on_p90, off_p90],
        "dist_on_off_p50": [on_p50, off_p50], "dist_F_ref_uT": F_ref,
        "dist_gated_frac": float(z["dist_gated_frac"]),
    },
)
