"""Figure: reading the gyroscope -- still, rotating, and drifting (fig:gyro-signals).

Two stacked panels, sharing a time axis, over ONE continuous FRD rate log:
 (a) angular RATE. All three axes sit flat at their (nonzero) turn-on bias while
     the device is still; a clean +90 deg/s step appears on the yaw (z) channel
     during the 1 s rotation, x and y staying at bias. A zoom inset resolves the
     three biases (each axis at its own nonzero value) -- "still is not zero".
 (b) INTEGRATED yaw angle. The rotation ramps theta_z to ~90 deg; then, holding
     still, the constant bias makes the integrated angle DRIFT linearly (~+20 deg
     over the 40 s tail) away from the true 90 deg. The +-ARW*sqrt(t) white-noise
     envelope is drawn too: it is invisibly thin next to the bias ramp -- exactly
     the point (at this timescale bias, not white noise, dominates the error).

SYNTHETIC / didactic: this is an injected FRD rate profile passed through an
industrial-MEMS gyro noise model, NOT a recorded log (caption + provenance
disclose). Data are READ from coder-expert's cached array; nothing is recomputed
here.

Data: `book/figures/data/01_gyro_signals.npz` (book/code/01_gyro_signals.py,
seed 20260706): ND 0.003 deg/s/sqrt(Hz) white + 6 deg/h in-run bias (MTi-7 class)
+ a larger per-axis turn-on bias [+0.40, -0.60, +0.50] deg/s (consumer
zero-rate-offset class). Keys: rate_dps, angle_z_meas_deg, angle_z_true_deg,
angle_z_mean_deg, angle_env_{hi,lo}_deg, still_bias_dps, yaw_step_dps,
tail_drift_deg, phase boundaries t_still1_end/t_yaw_end/t_end.

Run:  python3 figures/01_gyro_signals.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov

NPZ = DATA / "01_gyro_signals.npz"
z = np.load(NPZ, allow_pickle=True)

t = z["t"]
rate = z["rate_dps"]
ang_meas = z["angle_z_meas_deg"]
ang_true = z["angle_z_true_deg"]
ang_mean = z["angle_z_mean_deg"]
env_hi = z["angle_env_hi_deg"]
env_lo = z["angle_env_lo_deg"]
bias = z["still_bias_dps"]
t_still1 = float(z["t_still1_end"])   # 3.0
t_yaw = float(z["t_yaw_end"])         # 4.0
tail_drift = float(z["tail_drift_deg"])       # ~20.27
env_end = float(z["arw_envelope_end_deg"])    # ~0.0199

# per-axis triad colours (book convention: x/y/z = slate / teal / amber)
SLATE, TEAL, AMBER = WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]

f, (axA, axB) = fig(2, 1, figsize=(5.5, 4.7),
                    gridspec_kw=dict(height_ratios=[1.0, 1.0], hspace=0.22))

# ============================ panel (a): RATE ==============================
# light shade marking the 1 s yaw maneuver
axA.axvspan(t_still1, t_yaw, color=AMBER, alpha=0.14, lw=0)
axA.axhline(0, color=NEUTRAL_GRAY, lw=0.6, ls=(0, (4, 4)), alpha=0.7)
axA.plot(t, rate[:, 0], color=SLATE, lw=0.6)
axA.plot(t, rate[:, 1], color=TEAL, lw=0.6)
axA.plot(t, rate[:, 2], color=AMBER, lw=0.9)
axA.set_ylabel(r"per-axis rate $\omega_k$ (deg/s)")
axA.set_ylim(-14, 104)
axA.set_xlim(0, t[-1])
axA.text(0.012, 0.94, "(a)", transform=axA.transAxes, fontsize=9, fontweight="bold",
         va="top")

# direct label the yaw step (hero event). GRAY straight leader so it is never
# mistaken for a rate trace; label sits in the clear just right of the spike,
# well left of the inset.
axA.annotate(r"$+90\,$deg/s yaw" "\n" r"step about $+z$",
             xy=(t_yaw - 0.3, 90), xycoords="data",
             # right of the step's falling edge (t=4): at x=7 the edge clipped
             # the label's left side (Vista 2026-08-26 label-struck class)
             xytext=(9.5, 55), textcoords="data",
             fontsize=7.0, color=AMBER, ha="center", va="center", fontweight="bold",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.6,
                             connectionstyle="arc3,rad=0.12"))
# phase tags along the bottom
axA.text(1.6, -11.5, "still", fontsize=6.5, color=NEUTRAL_GRAY, ha="center", va="bottom")
axA.text(30, -11.5, "still (long tail)", fontsize=6.5, color=NEUTRAL_GRAY,
         ha="center", va="bottom")

# --- zoom inset (right half): the three biases during a still window ---------
axin = axA.inset_axes([0.46, 0.30, 0.42, 0.54])
w = (t >= 6) & (t <= 20)   # a quiet still window
# The zero tick locates the reference; a redundant zero rule crossed omega_x.
axin.grid(False)
axin.plot(t[w], rate[w, 0], color=SLATE, lw=0.5)
axin.plot(t[w], rate[w, 1], color=TEAL, lw=0.5)
axin.plot(t[w], rate[w, 2], color=AMBER, lw=0.5)
axin.set_ylim(-1.05, 1.05)
axin.set_xlim(6, 20)
axin.set_xticks([])
axin.set_yticks([-1, 0, 1])
axin.tick_params(labelsize=6.2, length=2, pad=1)
axin.set_title(r"still $\neq$ zero: each axis at its own bias",
               fontsize=6.2, color=NEUTRAL_GRAY, pad=2)
# label each axis's bias at the LEFT START of its own trace, OFF the line
# (above/below it) -- the old right-tip labels sat ON the traces they name and
# their white bboxes ghost-erased the trace behind each word (Vista 2026-08-26
# label-struck class, x3 in this inset). No bbox: nothing behind them now.
axin.text(6.3, 0.70, rf"$\omega_z\!=\!{bias[2]:+.2f}$", fontsize=6.2, color=AMBER,
          va="bottom", ha="left")
axin.text(6.3, 0.18, rf"$\omega_x\!=\!{bias[0]:+.2f}$", fontsize=6.2, color=SLATE,
          va="top", ha="left")
axin.text(6.3, -0.44, rf"$\omega_y\!=\!{bias[1]:+.2f}$", fontsize=6.2, color=TEAL,
          va="bottom", ha="left")
for s in axin.spines.values():
    s.set_edgecolor(NEUTRAL_GRAY); s.set_linewidth(0.4)

# ====================== panel (b): INTEGRATED ANGLE ========================
axB.axvspan(t_still1, t_yaw, color=AMBER, alpha=0.14, lw=0)
# true rotation reference (flat 90 after the maneuver)
axB.plot(t, ang_true, color=NEUTRAL_GRAY, lw=1.0, ls=(0, (5, 3)))
# +-ARW*sqrt(t) white-noise envelope (deliberately near-invisible here)
axB.fill_between(t, env_lo, env_hi, color=AMBER, alpha=0.35, lw=0)
# the measured integrated angle: ramp then linear bias drift
axB.plot(t, ang_meas, color=AMBER, lw=1.0)
axB.set_ylabel(r"integrated yaw $\theta_z$ (deg)")
axB.set_xlabel("time (s)")
axB.set_ylim(-8, 126)
axB.set_xlim(0, t[-1])
axB.text(0.012, 0.94, "(b)", transform=axB.transAxes, fontsize=9, fontweight="bold",
         va="top")

# label the true-90 reference (just above the dashed line, mid-plot)
# BELOW the dashed reference at the left: above it, the drifting measured
# trace (already ~100 deg at t=23) struck the label's top (Vista 2026-08-26).
axB.text(8, 88.0, r"true rotation $=90^\circ$", fontsize=6.8, color=NEUTRAL_GRAY,
         va="top", ha="left")
# label the ramp (gray leader; label sits low-left, clear of the inset)
axB.annotate(r"rotation:" "\n" r"$\theta_z$ ramps to $90^\circ$",
             xy=(4.0, 70), xytext=(9.0, 34), fontsize=6.8, color=AMBER,
             ha="center", va="center",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.6,
                             connectionstyle="arc3,rad=0.15"))
# caliper: the growing bias-drift gap between measured and true at the tail end
xc = t[-1] - 0.4
axB.annotate("", xy=(xc, ang_meas[-1]), xytext=(xc, 90),
             arrowprops=dict(arrowstyle="<->", color=NEUTRAL_GRAY, lw=0.8))
axB.annotate(rf"bias drift: $+{tail_drift:.0f}^\circ$" "\n" r"over the $40\,$s still tail",
             xy=(xc, ang_meas[-1]), xytext=(30, 118),
             fontsize=7.0, color=NEUTRAL_GRAY, ha="center", va="center",
             arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.6,
                             connectionstyle="arc3,rad=0.0"))

# --- zoom inset (clear bottom-center): the ARW envelope is real but tiny -----
# The linear bias drift (~2 deg across the tail) dwarfs the +-0.02 deg white-
# noise band, so it must be SUBTRACTED to see the band at all: plot the residual
# (measured - deterministic mean drift) = the pure ARW walk, inside the growing
# +-ARW*sqrt(t) envelope. This is the whole point -- at 44 s the bias has moved
# the angle 20 deg while the white-noise walk is still only +-0.02 deg.
axin2 = axB.inset_axes([0.42, 0.15, 0.33, 0.30])
wt = t >= t_yaw
resid = ang_meas - ang_mean
axin2.fill_between(t[wt], (env_lo - ang_mean)[wt], (env_hi - ang_mean)[wt],
                   color=AMBER, alpha=0.40, lw=0)
axin2.axhline(0, color=NEUTRAL_GRAY, lw=0.5, ls=(0, (4, 3)), alpha=0.7)
axin2.plot(t[wt], resid[wt], color=AMBER, lw=0.6)
axin2.set_ylim(-0.053, 0.053)
axin2.set_xlim(t_yaw, t[-1])
axin2.set_xticks([])
axin2.set_yticks([-0.02, 0.02])
axin2.set_yticklabels([r"$-0.02^\circ$", r"$+0.02^\circ$"], fontsize=6.2)
axin2.tick_params(length=2, pad=1)
axin2.set_title(r"ARW walk, bias drift removed:" "\n"
                rf"$\pm$ARW$\sqrt{{t}}$ band ($1\sigma$) $=\pm{env_end:.2f}^\circ$ at $44\,$s",
                fontsize=6.2, color=NEUTRAL_GRAY, pad=2)
for s in axin2.spines.values():
    s.set_edgecolor(NEUTRAL_GRAY); s.set_linewidth(0.4)

# Insets and direct labels occupy clear regions, without background-grid masks.
for _ax in (axA, axB, axin2):
    _ax.grid(False)
save(f, "01_gyro_signals")

write_prov(
    "01_gyro_signals",
    script="book/figures/01_gyro_signals.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/code/01_gyro_signals.py (injected FRD rate profile "
                     "through sim industrial-MEMS gyro noise model)",
        "cached_array": "book/figures/data/01_gyro_signals.npz",
        "note": "synthetic/didactic: still / +90 deg/s yaw step / still tail; ND "
                "0.003 deg/s/sqrt(Hz), 6 deg/h in-run bias, turn-on bias "
                "[+0.40,-0.60,+0.50] deg/s. Not a recorded log.",
    },
    seed=20260706,
    params={
        "still_bias_dps": [float(b) for b in bias],
        "yaw_step_dps": float(z["yaw_step_dps"]),
        "tail_drift_deg": tail_drift,
        "arw_envelope_end_deg": env_end,
    },
)
