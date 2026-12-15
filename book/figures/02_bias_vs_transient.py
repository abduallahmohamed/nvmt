"""Figure: the same gated calibrator with a magnet on the device and a magnet in
the room (fig:oc-bias-vs-transient), the sec:oc-case-study key distinction.

Data: REAL BROAD (myon aktos-t, TU-Berlin, Laidig 2021, CC-BY-4.0). Two
disturbance trials, SAME gated online hard-iron tracker on both, computed +
cached by coder-expert (`book/code/02_mag_online_calibration.py`); this
script only REPLOTS `book/figures/data/02_bias_vs_transient.npz`. Every
percentage and seed time drawn here is read from that cache.
  LEFT  `36_disturbed_attached_magnet_5cm`  = a magnet RIGIDLY ATTACHED to
        the sensor body -> a constant body-fixed hard-iron offset, absorbed
        as bias.
  RIGHT `28_disturbed_stationary_magnet_A`  = a magnet FIXED IN THE ROOM.
        Only the samples taken near it fit no common sphere; the gate drops
        most of those and keeps the rest of the trial.

Single takeaway: once the estimate has settled, the gate drops a small share
of samples on both trials. The gate switches on at `*_warmup_s`, set per trial
by the seed rule; before that (shaded) every sample is kept.
 Row 1 -- the gate's decision variable vs time, with the +/- 5 uT band.
 Row 2 -- inclination (dip-angle), from OptiTrack attitude, same marks.
Both rows share a y-scale across the two columns. Rejected samples are crosses
as well as coral, so the two classes survive greyscale printing.

Run:  python3 figures/02_bias_vs_transient.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NPZ = DATA / "02_bias_vs_transient.npz"
z = np.load(NPZ, allow_pickle=True)

GATE = float(z["gate_uT"])
INCL_WMM = float(z["incl_wmm_deg"])
KEEP_C = WARM_PALETTE[2]    # teal   -> kept (fed to the fit)
GATE_C = WARM_PALETTE[1]    # coral  -> rejected (dropped)

COLS = [
    ("hard", "Body-fixed hard-iron", "absorbed as bias",
     "attached magnet, 5\\,cm"),
    ("trans", "Environmental transient", "disturbed samples rejected",
     "magnet fixed in the room"),
]

f = plt.figure(figsize=(5.6, 6.2))
gs = f.add_gridspec(2, 2, height_ratios=[1.0, 1.0],
                    hspace=0.85, wspace=0.22,
                    left=0.11, right=0.975, top=0.78, bottom=0.15)

WBOX = dict(facecolor="white", alpha=0.85, edgecolor="none",
            boxstyle="round,pad=0.15")  # keeps labels off gridlines

# shared y-limits across each row (common axis = honest contrast). Inclination
# window holds 99.8% of both trials (bulk ~59-88 deg); the transient's rare
# sub-window dip excursions are the long tail, annotated below.
# row 1 is the gate DECISION variable: signed field-norm residual
# ||m - b_hat|| - F_hat at decision time. The few seed-phase points beyond the
# window are counted below the panel, not stretched into a mostly-empty axis.
resid_lo, resid_hi = -42, 42
incl_lo, incl_hi = 52, 92

axes = {}
for j, (pfx, title, verdict, sub) in enumerate(COLS):
    t = z[f"{pfx}_t_s"]
    resid = z[f"{pfx}_gate_resid_uT"]          # the gate's DECISION variable
    gated = z[f"{pfx}_gated_mask"].astype(bool)
    warmup = float(z[f"{pfx}_warmup_s"])       # seed window: gate is OFF
    gated_frac = float(z[f"{pfx}_gated_frac"])

    ti = z[f"{pfx}_t_incl_s"]
    incl = z[f"{pfx}_incl_after_deg"]
    # the dip trace sits on its own (finite-attitude) timeline, so take each
    # point's kept/rejected state from the nearest-in-time gate sample
    gi = gated[np.abs(ti[:, None] - t[None, :]).argmin(axis=1)]
    incl_std_after = float(z[f"{pfx}_incl_std_after_deg"])

    # ── Row 1: the gate decision itself ──────────────────────────────────
    # y = signed residual ||m - b_hat|| - F_hat at decision time; a sample is
    # gated when |residual| > 5 uT. Plotting the decision variable (not the
    # final-bias norm) makes band-membership == color BY CONSTRUCTION: coral
    # (rejected) lies outside the +/-5 band, teal (kept) inside.
    ax1 = f.add_subplot(gs[0, j])
    # seed window where the gate is OFF -- the one place a kept point may sit
    # outside the band, so mark it distinctly (amber vspan, not the gray band)
    ax1.axvspan(0, warmup, color=WARM_PALETTE[3], alpha=0.16, lw=0)
    ax1.axvline(warmup, color=INK, lw=0.8, ls=":")
    ax1.text(warmup + 0.02 * t.max(), 35, rf"gate on from {warmup:.1f}\,s",
             fontsize=6.8, ha="left", va="center", color=INK, bbox=WBOX)
    ax1.axhspan(-GATE, GATE, color=NEUTRAL_GRAY, alpha=0.16, lw=0)
    ax1.axhline(0, color=NEUTRAL_GRAY, lw=0.7, ls="--")
    ax1.scatter(t[~gated], resid[~gated], s=3.5, c=KEEP_C, alpha=0.65,
                edgecolors="none", rasterized=True)
    ax1.scatter(t[gated], resid[gated], s=11, c=GATE_C, marker="x",
                linewidths=0.8, rasterized=True, zorder=3)
    ax1.set_ylim(resid_lo, resid_hi)
    ax1.set_xlim(0, 1.015 * t.max())   # keep the last crosses whole
    # hero label: rejected share of the samples after the gate switches on
    ax1.text(0.5, 1.06, rf"\textbf{{{gated_frac*100:.1f}\% rejected}}",
             transform=ax1.transAxes, fontsize=9.5, ha="center", va="bottom",
             color=GATE_C)
    # flag rare tails beyond the window (kept honest, not stretched into view);
    # bottom-right corner, clear of the hero
    n_out = int((resid > resid_hi).sum() + (resid < resid_lo).sum())
    if n_out > 0:
        ax1.text(0.02, -0.35,
                 rf"$\updownarrow$ {n_out} beyond $\pm{abs(resid_lo):.0f}\,\mu$T",
                 transform=ax1.transAxes, fontsize=6.2, ha="left", va="bottom",
                 color=GATE_C, bbox=None)
    # seed-phase key, below the panel, clear of the data
    ax1.text(0.02, -0.49, "shaded: seed phase (gate off)",
             transform=ax1.transAxes, fontsize=6.2, ha="left", va="top",
             color=NEUTRAL_GRAY)
    if j == 0:
        ax1.set_ylabel(r"gate residual $\|m-\hat b\|-\hat F$ ($\mu$T)",
                       fontsize=8.5)
        # label the acceptance band, just above it on the right (clear in the
        # hard panel where kept residuals stay inside +/-5)
        ax1.text(0.975, -0.35, rf"gate: $|\mathrm{{resid}}|<{GATE:.0f}\,\mu$T",
                 transform=ax1.transAxes, fontsize=6.5, ha="right", va="bottom",
                 color=NEUTRAL_GRAY, bbox=None)
        # inline kept/gated key in the empty lower band of the hard panel
        h_keep = plt.Line2D([], [], marker="o", ls="", ms=4, color=KEEP_C,
                            label="kept (feeds the fit)")
        h_gate = plt.Line2D([], [], marker="x", ls="", ms=4, color=GATE_C,
                            label="rejected (dropped)")
        ax1.legend(handles=[h_keep, h_gate], loc="lower left", bbox_to_anchor=(0, -0.84), ncol=1,
                   fontsize=6.4, framealpha=0.9, handletextpad=0.4,
                   borderpad=0.4, labelspacing=0.3)
    else:
        ax1.tick_params(labelleft=False)
    ax1.set_xlabel("time (s)", fontsize=8)

    # column header: verdict stack above the top panel
    ax1.text(0.5, 1.47, rf"\textbf{{{title}}}", transform=ax1.transAxes,
             fontsize=8.6, ha="center", va="bottom", color=INK)
    ax1.text(0.5, 1.34, verdict, transform=ax1.transAxes,
             fontsize=7.6, ha="center", va="bottom",
             color=KEEP_C if j == 0 else GATE_C)
    ax1.text(0.5, 1.23, sub, transform=ax1.transAxes,
             fontsize=6.8, ha="center", va="bottom", color=NEUTRAL_GRAY,
             style="italic")

    # ── Row 2: inclination (dip) consistency ─────────────────────────────
    ax2 = f.add_subplot(gs[1, j])
    ax2.axhline(INCL_WMM, color=NEUTRAL_GRAY, lw=0.9, ls="--")
    ax2.scatter(ti[~gi], incl[~gi], s=3.5, c=KEEP_C, alpha=0.6,
                edgecolors="none", rasterized=True)
    ax2.scatter(ti[gi], incl[gi], s=11, c=GATE_C, marker="x",
                linewidths=0.8, rasterized=True, zorder=3)
    ax2.set_ylim(incl_lo, incl_hi)
    ax2.set_xlim(0, 1.015 * ti.max())
    ax2.text(0.5, -0.42, rf"dip spread $\sigma={incl_std_after:.1f}^\circ$",
             transform=ax2.transAxes, fontsize=6.9, ha="center", va="bottom",
             color=NEUTRAL_GRAY, bbox=None)
    # transient: flag the rare long-tail excursions that fall below the window
    n_below = int((incl < incl_lo).sum())
    if n_below > 0:
        ax2.text(0.5, -0.54,
                 rf"+ rare tail to ${incl.min():.0f}^\circ$ (long tail) $\downarrow$",
                 transform=ax2.transAxes, fontsize=6.6, ha="center", va="bottom",
                 color=GATE_C, bbox=None)
    if j == 0:
        ax2.set_ylabel(r"inclination (dip) ($^\circ$)")
        ax2.text(0.035, -0.56, rf"WMM {INCL_WMM:.0f}$^\circ$",
                 transform=ax2.transAxes, fontsize=6.5, ha="left", va="bottom",
                 color=NEUTRAL_GRAY, bbox=None)
    else:
        ax2.tick_params(labelleft=False)
    ax2.set_xlabel("time (s)", fontsize=8)
    axes[pfx] = (ax1, ax2)

save(f, "02_bias_vs_transient")

write_prov(
    "02_bias_vs_transient",
    script="book/figures/02_bias_vs_transient.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD (myon aktos-t, TU-Berlin, Laidig 2021)",
        "version": "github.com/dlaidig/broad @ data_mat",
        "license": "CC-BY-4.0",
        "trials": {
            "hard_iron": str(z["hard_trial"]),
            "transient": str(z["trans_trial"]),
        },
        "cached_array": "book/figures/data/02_bias_vs_transient.npz",
        "note": "REAL BROAD, same gated online hard-iron tracker on both. "
                "Row 1 plots the gate's DECISION variable, the signed field-"
                "norm residual ||m - b_hat|| - F_hat at decision time (cache "
                "keys hard/trans_gate_resid_uT), colored by gated_mask -- so "
                "band-membership (|resid|<5 uT) equals color by construction. "
                "The t<warmup_s seed window, set per trial by the seed rule, "
                "is shaded; the gate is off there. Rejected shares count the "
                "samples after it: "
                f"attached_magnet_5cm {100 * float(z['hard_gated_frac']):.1f}% "
                f"(gate on at {float(z['hard_warmup_s']):.1f} s), "
                f"stationary_magnet_A {100 * float(z['trans_gated_frac']):.1f}% "
                f"(gate on at {float(z['trans_warmup_s']):.1f} s). Row 2 "
                "inclination (dip) from OptiTrack opt_quat attitude; WMM2020 "
                f"Berlin reference dip {INCL_WMM:.2f} deg. " + str(z["provenance"]),
    },
    seed=int(z["seed"]),
    params={
        "gate_uT": GATE,
        "row1_variable": "signed gate residual ||m-b_hat||-F_hat at decision time",
        "hard_warmup_s": float(z["hard_warmup_s"]),
        "trans_warmup_s": float(z["trans_warmup_s"]),
        "hard_gated_frac": float(z["hard_gated_frac"]),
        "trans_gated_frac": float(z["trans_gated_frac"]),
        "hard_incl_std_after_deg": float(z["hard_incl_std_after_deg"]),
        "trans_incl_std_after_deg": float(z["trans_incl_std_after_deg"]),
        "incl_wmm_deg": INCL_WMM,
        "shared_resid_ylim": [resid_lo, resid_hi],
        "shared_incl_ylim": [incl_lo, incl_hi],
    },
)
