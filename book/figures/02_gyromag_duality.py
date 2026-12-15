"""Figure: gyroscope-magnetometer duality (fig:oc-gyromag-duality), the
sec:oc-duality (§2.4) anchor, following MAGYC (arXiv:2412.09690).

For a world-constant field, the body-frame field derivative and the gyro obey
    d m_body/dt = -(omega x m_body).
Data: REAL BROAD `21_undisturbed_fast_combined` (gyro rad/s + mag uT,
CC-BY-4.0). Computed + cached by coder-expert (`book/code/02_gyromag_duality.py`,
Savitzky-Golay derivative); this script only REPLOTS
`book/figures/data/02_gyromag_duality.npz`, no recompute.

Two rows:
 ROW 1 (consistency, headline) -- measured d m/dt vs the gyro prediction
   -omega x m on the shown axis, over a short window. CLEAN: the two coincide
   (residual P50 19.6 uT/s = the mag-derivative noise floor). INJECTED: a
   CONTROLLED INJECTED hard-iron [15,-10,8] uT + gyro bias [20,-16,12] deg/s
   (native BROAD biases are ~0) splits them (residual P50 100.9 uT/s). The
   caption discloses the injection.
 ROW 2 (joint estimation, payoff) -- both biases recovered from ONE log,
   vs the fraction of the log used. The HARD-IRON is strongly observable and
   locks onto the injected truth (err 0.25 uT). The GYRO BIAS is the harder,
   less-observable MAGYC parameter: it only settles to within ~4.3 deg/s of
   truth (a real method floor from the mag-derivative noise, NOT drawn as
   nailed). Fitting both pulls the duality residual back down ~5x
   (P50 100.9 -> 19.5 uT/s).

Run:  python3 figures/02_gyromag_duality.py
"""
import numpy as np
from matplotlib.transforms import blended_transform_factory
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NPZ = DATA / "02_gyromag_duality.npz"
z = np.load(NPZ, allow_pickle=True)

ax = int(z["show_axis"])                      # 2 = z
AXN = ["x", "y", "z"][ax]
t = z["t_s"]
CX, CY, CZ = WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]
AXC = [CX, CY, CZ]
MEAS = INK                                    # measured dm/dt (the data)
PRED = WARM_PALETTE[2]                         # gyro prediction (the model)
GAP = WARM_PALETTE[1]                          # coral: the residual/split
WBOX = dict(facecolor="white", alpha=0.88, edgecolor="none", boxstyle="round,pad=0.2")

W0, W1 = 10.0, 16.0
m = (t >= W0) & (t <= W1)
tw = t[m]

f = plt.figure(figsize=(5.6, 6.1))
gs = f.add_gridspec(2, 2, height_ratios=[1.0, 1.0], hspace=0.82, wspace=0.28,
                    left=0.115, right=0.965, top=0.89, bottom=0.15)

# ── ROW 1: derivative consistency (clean | injected) ─────────────────────
p50c = float(z["consist_resid_clean_p50"])
p50i = float(z["consist_resid_inj_p50"])
r1lo, r1hi = -560, 560


def row1(axp, dmdt, pred, title, resid_p50, split):
    d, p = dmdt[m, ax], pred[m, ax]
    if split:
        axp.fill_between(tw, d, p, color=GAP, alpha=0.30, lw=0, zorder=1)
    axp.plot(tw, d, "-", lw=1.5, color=MEAS, zorder=3)
    axp.plot(tw, p, "-", lw=1.3, color=PRED, zorder=2,
             dashes=(4, 1.6) if not split else (None, None))
    axp.set_ylim(r1lo, r1hi)
    axp.set_xlim(W0, W1)
    axp.set_xlabel("time (s)", fontsize=8)
    axp.text(0.5, 1.27, title, transform=axp.transAxes, fontsize=7.4,
             ha="center", va="bottom", color=NEUTRAL_GRAY)
    axp.text(0.5, -0.39, rf"residual P50 {resid_p50:.0f}\,$\mu$T/s",
             transform=axp.transAxes, fontsize=6.6, ha="center", va="bottom",
             color=GAP if split else NEUTRAL_GRAY, bbox=None)


axa = f.add_subplot(gs[0, 0])
row1(axa, z["dmdt_clean"], z["pred_clean"],
     r"(a) duality holds: measured $\dot m$ $=$ gyro prediction", p50c, False)
axa.set_ylabel(rf"$\dot m_{AXN}$ ($\mu$T/s)")
# direct line labels once, in panel (a)
axa.text(0.02, 1.18, r"measured $\dot m$", transform=axa.transAxes, fontsize=6.6,
         color=MEAS, ha="left", va="top", bbox=None)
axa.text(0.02, 1.07, r"gyro $-\omega\times m$", transform=axa.transAxes,
         fontsize=6.6, color=PRED, ha="left", va="top", bbox=None)

axb = f.add_subplot(gs[0, 1])
row1(axb, z["dmdt_inj"], z["pred_inj"],
     r"(b) a hard-iron $+$ gyro bias breaks it", p50i, True)
axb.tick_params(labelleft=False)
axb.text(0.5, 0.90, r"the two split (residual)", transform=axb.transAxes,
         fontsize=6.4, color=GAP, ha="center", va="top", bbox=None)

# ── ROW 2: joint estimation (hard-iron | gyro bias) ──────────────────────
frac = z["conv_frac"]
conv_h = z["conv_b_hard_uT"]                   # (16,3)
conv_g = z["conv_b_gyro_dps"]
h_true = z["b_hard_true_uT"]
g_true = z["b_gyro_true_dps"]
h_err = float(z["b_hard_err_uT"])
g_err = float(z["b_gyro_err_dps"])


def row2(axp, conv, truth, ylab, title, err, err_unit, note, note_x=0.5):
    # Direct truth tags sit just above/below their rules; no backing hides
    # the final convergence samples at the right edge.
    btr = blended_transform_factory(axp.transAxes, axp.transData)
    for k in range(3):
        axp.axhline(truth[k], color=AXC[k], lw=0.8, ls=(0, (1, 2)), alpha=0.85)
        axp.plot(frac, conv[:, k], "-", lw=1.5, color=AXC[k])
        axp.text(0.985, truth[k] + (1.1 if truth[k] > 0 else -1.1), rf"${truth[k]:+.0f}$", transform=btr,
                 color=AXC[k], fontsize=6.4, ha="right",
                 va="bottom" if truth[k] > 0 else "top", zorder=6)
    axp.set_xlim(frac[0], 1.0)
    axp.set_xlabel("fraction of the log used", fontsize=8)
    axp.set_ylabel(ylab, fontsize=8.5)
    axp.text(0.5, 1.27, title, transform=axp.transAxes, fontsize=7.4,
             ha="center", va="bottom", color=NEUTRAL_GRAY)
    axp.text(0.5, -0.43, note, transform=axp.transAxes, fontsize=6.3,
             ha="center", va="bottom", color=NEUTRAL_GRAY, bbox=None)


axc = f.add_subplot(gs[1, 0])
row2(axc, conv_h, h_true, r"hard-iron $\hat b$ ($\mu$T)",
     "(c) hard-iron locks on (strongly observable)", h_err, r"$\mu$T",
     rf"converges to truth: err {h_err:.2f}\,$\mu$T")
axc.set_ylim(-16, 20)

axd = f.add_subplot(gs[1, 1])
row2(axd, conv_g, g_true, r"gyro bias $\hat b_g$ ($^\circ$/s)",
     "(d) gyro bias: the harder parameter", g_err, r"$^\circ$/s",
     rf"settles $\approx${g_err:.1f}$^\circ$/s off truth (method floor)",
     note_x=0.42)   # clear of the -16 truth end-tag at the right edge
axd.set_ylim(-20, 26)
# payoff: residual reduction from the joint fit (bridges row 1 -> row 2),
# parked in the empty mid-band between the amber and teal traces
axd.text(0.5, 0.52,
         rf"joint fit pulls the duality" "\n"
         rf"residual {p50i:.0f}$\to${float(z['resid_after_p50']):.0f}"
         r"\,$\mu$T/s ($\sim$5$\times$)",
         transform=axd.transAxes, fontsize=6.2, ha="center", va="center",
         color=INK, bbox=None)

save(f, "02_gyromag_duality")

write_prov(
    "02_gyromag_duality",
    script="book/figures/02_gyromag_duality.py",
    data_source={
        "kind": "real+injected",
        "dataset": "BROAD 21_undisturbed_fast_combined (Laidig 2021)",
        "version": "github.com/dlaidig/broad @ data_mat",
        "license": "CC-BY-4.0",
        "trial": str(z["trial"]),
        "cached_array": "book/figures/data/02_gyromag_duality.npz",
        "note": "REAL BROAD rotation (gyro + mag). Duality dm/dt = -(omega x m). "
                "The consistency SPLIT (row 1b) and the joint-estimation demo "
                "(row 2) use a CONTROLLED INJECTED hard-iron [15,-10,8] uT + gyro "
                "bias [20,-16,12] deg/s (native BROAD biases ~0) -- disclosed in "
                "the caption. Hard-iron recovered to 0.25 uT (strongly "
                "observable); gyro bias only to ~4.3 deg/s (the harder, less-"
                "observable MAGYC parameter, a real method floor -- NOT drawn as "
                "nailed). Duality residual P50 100.9->19.5 uT/s (~5x). Savitzky-"
                "Golay derivative (win 71, poly 3). " + str(z["provenance"]),
    },
    seed=int(z["seed"]),
    params={
        "trial": str(z["trial"]), "show_axis": AXN,
        "window_s": [W0, W1],
        "resid_clean_p50_uT_s": p50c, "resid_inj_p50_uT_s": p50i,
        "resid_after_p50_uT_s": float(z["resid_after_p50"]),
        "injected_hard_iron_uT": [float(v) for v in h_true],
        "injected_gyro_bias_dps": [float(v) for v in g_true],
        "b_hard_err_uT": h_err, "b_gyro_err_dps": g_err,
        "b_hard_rec_uT": [float(v) for v in z["b_hard_rec_uT"]],
        "b_gyro_rec_dps": [float(v) for v in z["b_gyro_rec_dps"]],
    },
)
