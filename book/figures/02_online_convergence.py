"""Figure: online hard-iron calibration converging on a real rotation trial
(fig:oc-online-convergence), the sec:oc-case-study result (1).

Data: REAL BROAD (myon aktos-t, TU-Berlin, Laidig 2021, CC-BY-4.0),
trial `06_undisturbed_fast_rotation_A`, with a KNOWN injected hard-iron
offset b_true=[15,-10,8] uT so the online recursive-LS sphere tracker's
convergence can be scored against a target. Computed + cached by
coder-expert (`book/code/02_mag_online_calibration.py`); this script only
REPLOTS `book/figures/data/02_online_convergence.npz`, no recompute.

HONESTY (belongs in the LaTeX caption too): the hard-iron is INJECTED
because the clean sensor's native offset (0.135 uT) is far too small to
watch converge. This is real BROAD rotation data with a controlled injected
hard-iron offset. The cache's `provenance` key documents it; the caption
mirrors it.

Two panels:
 (a) The three bias components b_x,b_y,b_z tracked online from a zero seed,
     zoomed to the 0-25 s convergence window. They overshoot during warm-up
     (the rotation has not yet excited every orientation, so the fit is
     briefly confident-but-wrong), then lock onto the injected target within
     5.39 s (<1 uT of the target). Per-axis slate/teal/amber triad colors
     match the book-wide x/y/z convention.
 (b) Field magnitude over the FULL trial: raw |m| (muted, wanders with
     orientation because the hard-iron makes the magnitude direction-
     dependent) vs corrected |m - b_hat| (flat, lands on the fitted sphere
     radius). The fitted radius ~44.2 uT sits ~5.6 uT BELOW the WMM Berlin
     reference (49.8 uT) -- the honest indoor-distortion lesson the chapter
     makes: a building distorts the field it sits in, so a self-consistent
     indoor calibration need not match the outdoor model value.

Run:  python3 figures/02_online_convergence.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov

NPZ = DATA / "02_online_convergence.npz"
z = np.load(NPZ, allow_pickle=True)

t = z["t_s"]
b = z["bias_est_uT"]                       # (n,3)
b_true = z["b_true_uT"]
b_final = z["b_final_uT"]
conv_time = float(z["conv_time_s"])
F_batch = float(z["F_batch_uT"])
F_wmm = float(z["F_wmm_uT"])
norm_before = z["norm_before_uT"]
norm_after = z["norm_after_uT"]
final_err = float(z["final_err_true_uT"])

# book-wide per-axis triad: x=slate, y=teal, z=amber
CX, CY, CZ = WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]
AXCOL = [CX, CY, CZ]
AXNAME = ["x", "y", "z"]

f, (axa, axb) = fig(2, 1, figsize=(5.5, 5.1),
                     gridspec_kw={"height_ratios": [1.05, 1.0], "hspace": 0.70})

# ── (a) bias components converging (0-25 s window) ────────────────────────
WIN = 25.0
m = t <= WIN
for k in range(3):
    axa.plot(t[m], b[m, k], "-", lw=1.5, color=AXCOL[k])
    # dotted target line + right-edge direct label
    axa.axhline(b_true[k], color=AXCOL[k], lw=0.8, ls=(0, (1, 2)), alpha=0.8)
    # offset clear of the dotted target line: flush against it, the settled
    # trace's noise struck the words (Vista 2026-08-26 label-struck class)
    axa.text(WIN * 0.995, b_true[k] + (1.8 if b_true[k] >= 0 else -1.8),
             rf"$b_{AXNAME[k]}\!\to\!{b_true[k]:+.0f}$",
             color=AXCOL[k], fontsize=7.0, ha="right",
             va="bottom" if b_true[k] >= 0 else "top")

# convergence marker + label (placed in the clear lower band left of the settled
# lines; the settled traces sit at 15/8/-10 so y<-14 is empty for t>5)
axa.axvline(conv_time, color=NEUTRAL_GRAY, lw=0.9, ls="--")
# moved UP beside the rule (was at -34): the warm-up leader to the early
# dip crossed this note on its way down (Vista 2026-08-26). The band
# y<-14 for t>5 is empty of settled traces, so both notes stack there.
axa.text(15.5, -16.5,
         rf"first within $1\,\mu$T" "\n" rf"at {conv_time:.2f}\,s",
         color=NEUTRAL_GRAY, fontsize=6.8, ha="left", va="top")

# warm-up annotation near the early bz overshoot (~2.5 s, bz~-32); text parked
# in the clear settled-region band to the right so it never crosses a trace
# text lower in the same empty band, leader running LEFT along it to the dip:
# from (12.5,-22.5) the leader crossed the "first within" note.
axa.annotate("warm-up: too few orientations\nseen, fit briefly wrong",
             xy=(t[np.argmin(abs(t - 2.6))], b[np.argmin(abs(t - 2.6)), 2]), xytext=(8.0, -27.0),
             color=NEUTRAL_GRAY, fontsize=6.8, ha="left", va="top",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.7,
                             connectionstyle="arc3,rad=0.12"))

axa.axhline(0, color=NEUTRAL_GRAY, lw=0.5, alpha=0.4)
axa.set_xlim(0, WIN)
axa.set_ylim(-37, 25)
axa.set_xlabel("time (s)")
axa.set_ylabel(r"hard-iron estimate $\hat{b}$ ($\mu$T)")
# x 0.015 -> 0.30: the zero-seed swing reaches the top strip at t<5 and
# ghosted through the title's card (Vista 2026-08-26). For t>5 the strip
# y>20 is empty (the traces settle at 15/8/-10).
axa.text(0.30, 0.965, "(a) online bias estimate converges from a zero seed",
         transform=axa.transAxes, fontsize=7.2, va="top", ha="left",
         color=NEUTRAL_GRAY,
         bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=0.15))

# ── (b) field magnitude before/after over the full trial ──────────────────
axb.plot(t, norm_before, "-", lw=0.6, color=NEUTRAL_GRAY, alpha=0.5,
         label=r"raw $\|m\|$ (with hard-iron)")
axb.plot(t, norm_after, "-", lw=1.3, color=WARM_PALETTE[2],
         label=rf"corrected $\|m-\hat{{b}}\|$ (flat at {F_batch:.1f}\,$\mu$T)")

axb.axhline(F_batch, color=WARM_PALETTE[2], lw=0.9, ls="-", alpha=0.9)
axb.axhline(F_wmm, color=NEUTRAL_GRAY, lw=1.0, ls="--")

# A dashed key and an outside caliper identify the model-to-fit gap without
# crossing the full-trial observations.
axb.plot([0.02, 0.075], [-0.43, -0.43], transform=axb.transAxes,
         color=NEUTRAL_GRAY, lw=1.0, ls="--", clip_on=False)
axb.text(0.09, -0.40, rf"WMM Berlin {F_wmm:.1f}\,$\mu$T",
         transform=axb.transAxes, color=NEUTRAL_GRAY, fontsize=6.9,
         ha="left", va="top")
axb.annotate("", xy=(1.025, F_wmm), xytext=(1.025, F_batch),
             xycoords=axb.get_yaxis_transform(),
             arrowprops=dict(arrowstyle="|-|,widthA=0.2,widthB=0.2", color=NEUTRAL_GRAY, lw=0.8, shrinkA=0, shrinkB=0),
             annotation_clip=False)
axb.text(0.53, -0.40, rf"{F_wmm - F_batch:.1f}\,$\mu$T indoor gap",
         transform=axb.transAxes, color=NEUTRAL_GRAY, fontsize=6.7,
         ha="left", va="top")

axb.set_xlim(0, t.max())
axb.set_ylim(20, 66)
axb.set_xlabel("time (s)")
axb.set_ylabel(r"field magnitude $\|m\|$ ($\mu$T)")
axb.legend(loc="lower center", bbox_to_anchor=(0.5, 1.04), fontsize=6.6, frameon=False, handlelength=1.6,
           ncol=2, columnspacing=1.2)
axb.text(0.015, 1.19,
         "(b) corrected samples land on the sphere across the whole rotation",
         transform=axb.transAxes, fontsize=7.2, va="bottom", ha="left",
         color=NEUTRAL_GRAY,
         bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=0.15))

save(f, "02_online_convergence")

write_prov(
    "02_online_convergence",
    script="book/figures/02_online_convergence.py",
    data_source={
        "kind": "real+injected",
        "dataset": "BROAD (myon aktos-t, TU-Berlin, Laidig 2021)",
        "version": "github.com/dlaidig/broad @ data_mat",
        "license": "CC-BY-4.0",
        "trial": str(z["trial"]),
        "cached_array": "book/figures/data/02_online_convergence.npz",
        "injected_hard_iron_uT": [float(v) for v in b_true],
        "note": "REAL BROAD undisturbed fast-rotation data with a CONTROLLED "
                "INJECTED hard-iron offset b_true=[15,-10,8] uT (the clean "
                "sensor's native 0.135 uT offset is too small to visualize "
                "convergence). Online recursive-LS sphere tracker converges to "
                "batch within 1e-7 and to the injected target within "
                f"{conv_time:.2f} s. Fitted indoor radius {F_batch:.2f} uT sits "
                f"below WMM Berlin {F_wmm:.2f} uT (real building distortion). "
                + str(z["provenance"]),
    },
    seed=int(z["seed"]),
    params={
        "trial": str(z["trial"]),
        "injected_b_true_uT": [float(v) for v in b_true],
        "b_final_uT": [float(v) for v in b_final],
        "conv_time_s": conv_time,
        "final_err_to_true_uT": final_err,
        "F_batch_uT": F_batch,
        "F_wmm_uT": F_wmm,
        "window_s": WIN,
    },
)
