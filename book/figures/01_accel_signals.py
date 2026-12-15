"""Figure: accelerometer specific force through three canonical poses
(fig:accel-signals) -- at rest, hand forward-then-back, free fall.

Data: SYNTHETIC/didactic. This script only REPLOTS coder-expert's committed
cache `book/figures/data/01_accel_signals.npz` (built by
`book/code/01_accel_signals.py`: injected FRD motion profiles passed through
the MTi-7 70 ug/sqrt(Hz) white-noise floor -- NOT a recorded log). No
recompute here. FRD body frame throughout: x forward, y right, z DOWN, so at
rest the Down (z) axis reads -g (eq:accel-atrest).

Three stacked panels, each on its own time axis (the poses have different
durations):
  (a) AT REST: x,y ~ 0, z ~ -9.81; the "Down reads -g" sanity check.
  (b) HAND FORWARD-THEN-BACK: z pinned at -g; x writes a +/- doublet on the
      push and its mirror on the return. The cached round-trip integral of
      f_x is exactly 0 on truth vs a small measured drift (1.6e-3 m/s, a pure
      noise walk) -- the "you can't blindly integrate specific force" motive.
  (c) FREE FALL: all three axes fall to ~0 (weightless) then spike on impact
      (~8 g). Inset zooms the weightless window to show |f| ~ 0.

Run:  python3 figures/01_accel_signals.py
"""
import numpy as np
from matplotlib.transforms import blended_transform_factory
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, WBOX
from provenance import write_prov
import matplotlib.pyplot as plt


def panel_tag(ax, letter, kicker):
    """Bare bold panel tag + a light-gray descriptor kicker (no bold in-plot
    sentence-title; the scenario name reads as a quiet kicker per DESIGN.md)."""
    ax.text(0.015, 0.95, letter, transform=ax.transAxes, va="top", ha="left",
            fontsize=9, fontweight="bold")
    ax.text(0.062, 0.945, kicker, transform=ax.transAxes, va="top", ha="left",
            fontsize=7.2, color=NEUTRAL_GRAY)

NPZ = DATA / "01_accel_signals.npz"
z = np.load(NPZ, allow_pickle=True)
g = float(z["g"])

# x/y/z triad -> slate-blue / teal / amber (same per-axis convention as
# fig:accel-sixpos, fig:bias-vs-temp: the axis a reader has already learned).
CX, CY, CZ = WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]
BAND = "#EFE7DA"   # warm neutral shade for motion/phase bands (light, muted)

f, axes = plt.subplots(3, 1, figsize=(5.6, 6.4))
fa, fb, fc = axes
for ax in axes:
    ax.grid(False)          # reference axhlines carry the scale; no background grid


def plot_triad(ax, t, a, lw=1.0, labels=True):
    ax.plot(t, a[:, 0], color=CX, lw=lw, label=r"$f_x$ (fwd)" if labels else None)
    ax.plot(t, a[:, 1], color=CY, lw=lw, label=r"$f_y$ (right)" if labels else None)
    ax.plot(t, a[:, 2], color=CZ, lw=lw, label=r"$f_z$ (down)" if labels else None)


# ---------------------------------------------------------------- (a) at rest
t = z["rest_t"]; a = z["rest_accel"]
plot_triad(fa, t, a)
fa.axhline(-g, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fa.axhline(0.0, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fa.set_ylim(-11.2, 2.6)
fa.set_xlim(t[0], t[-1])
fa.set_ylabel(r"specific force (m/s$^2$)")
panel_tag(fa, "(a)", "at rest, level")
fa.annotate(r"$f_z$ (down) reads $-g=-9.81$", xy=(t[-1] * 0.62, -g),
            xytext=(t[-1] * 0.30, -6.4), fontsize=7.2, color=CZ, va="center",
            arrowprops=dict(arrowstyle="-|>", color=CZ, lw=0.8,
                            shrinkA=0, shrinkB=2))
# DIRECT end-labels replace the boxed legend: the 90 %-opaque legend patch at
# lower left painted over the f_z hero trace for the left 45 % of the panel --
# the one line this panel exists to show (Vista 2026-08-26 blocker). One tag
# per trace, at the right end, in the trace's own ink; f_z is named by the
# annotation above. The old "horizontals read ~0" note is subsumed by the two
# tags sitting on the zero rule.
btr_a = blended_transform_factory(fa.transAxes, fa.transData)
fa.text(0.99, 0.18, r"$f_x$ (fwd)", transform=btr_a, fontsize=6.6, color=CX,
        ha="right", va="bottom")
fa.text(0.99, -0.30, r"$f_y$ (right)", transform=btr_a, fontsize=6.6, color=CY,
        ha="right", va="top")

# --------------------------------------------------- (b) hand forward-then-back
t = z["hand_t"]; a = z["hand_accel"]
push, ret = z["hand_phases"]
fb.axvspan(push[0], push[1], color=BAND, zorder=0)
fb.axvspan(ret[0], ret[1], color=BAND, zorder=0)
plot_triad(fb, t, a, labels=False)
fb.axhline(-g, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fb.axhline(0.0, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fb.set_ylim(-11.5, 6.5)   # extra top headroom keeps the panel-title row clear
fb.set_xlim(t[0], t[-1])   #   of the +2.5 doublet peaks
fb.set_ylabel(r"specific force (m/s$^2$)")
panel_tag(fb, "(b)", "push forward, then pull back")
# push/return band labels placed BELOW the doublet in the clear mid-low band
# (kept off the panel title + off the traces)
fb.text(np.mean(push), -6.7, "push", fontsize=6.6, color=NEUTRAL_GRAY,
        ha="center", va="center")
fb.text(np.mean(ret), -6.7, "return", fontsize=6.6, color=NEUTRAL_GRAY,
        ha="center", va="center")
# name the doublet on the hero axis (x, slate), in clear space, pointing up to
# the descending edge of the push doublet
fb.annotate(r"accelerate ($+$), then stop ($-$)",
            xy=(np.mean(push) + 0.15, -2.3), xytext=(np.mean(push), -3.8),
            fontsize=6.8, color=CX, va="center", ha="center",
            arrowprops=dict(arrowstyle="-|>", color=CX, lw=0.8, shrinkB=3))
fb.text(np.mean(ret), -3.8, "mirror on return", fontsize=6.8, color=CX,
        va="center", ha="center")
# f_z: direct label at the left end of the trace (no arrow needed)
fb.text(0.06, -g + 0.55, r"$f_z$ holds at $-g$", fontsize=7.0, color=CZ,
        va="bottom", ha="left")
# the load-bearing claim: round-trip integral cancels on truth
i_true = float(z["hand_fx_integral_true"])
i_meas = float(z["hand_fx_integral_measured"])
fb.text(0.5, -0.23,
        r"$\int f_x\,dt \approx 0$ over the round trip"
        "\n"
        rf"(measured drift ${i_meas*1e3:.1f}\times10^{{-3}}$ m/s, pure noise):"
        "\n"
        r"raw specific force can't be integrated blindly",
        transform=fb.transAxes, fontsize=6.4, color=NEUTRAL_GRAY,
        va="top", ha="center")

# ------------------------------------------------------------- (c) free fall
t = z["freefall_t"]; a = z["freefall_accel"]
t_imp = float(z["freefall_impact_t"])
fc.axvspan(t[0], t_imp, color=BAND, zorder=0)
plot_triad(fc, t, a, labels=False)
fc.axhline(0.0, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fc.set_xlim(t[0], t[-1])
fc.set_ylim(-88, 52)
fc.set_xlabel("time (s)")
fc.set_ylabel(r"specific force (m/s$^2$)")
panel_tag(fc, "(c)", "free fall, then impact")
fc.annotate(r"weightless: $|f|\approx 0$",
            xy=(t_imp * 0.5, 0), xytext=(t_imp * 0.5, 30),
            fontsize=7.2, color=NEUTRAL_GRAY, ha="center", va="center",
            arrowprops=dict(arrowstyle="-|>", color=NEUTRAL_GRAY, lw=0.8, shrinkB=3))
peak_g = np.linalg.norm(a, axis=1).max() / g
fc.annotate(rf"impact spike $\approx {peak_g:.0f}\,g$", xy=(t_imp, a[:, 2].min()),
            xytext=(t_imp + 0.10, -70), fontsize=7.2, color=NEUTRAL_GRAY,
            va="center", ha="left",
            arrowprops=dict(arrowstyle="-|>", color=NEUTRAL_GRAY, lw=0.8, shrinkB=3))
# inset: zoom the weightless window to show |f| ~ 0 (not just a flat line at
# scale). PARKED IN THE EMPTY BOTTOM-LEFT (the traces ride y ~ 0 = y-frac 0.63
# until the impact; nothing lives below y-frac 0.4 left of the spike). It used
# to sit at [0.52, 0.58], where its title overhung the panel's top edge and
# its tick row floated on the main data (Vista 2026-08-26 blocker). Title now
# INSIDE the inset; ticks at the book's inset size, not 5.2 (sub-floor).
# Keep the inset tick band fully above the main bottom spine.
axins = fc.inset_axes([0.055, 0.20, 0.40, 0.33])
mfall = t < t_imp
axins.plot(t[mfall], a[mfall, 0], color=CX, lw=0.8)
axins.plot(t[mfall], a[mfall, 1], color=CY, lw=0.8)
axins.plot(t[mfall], a[mfall, 2], color=CZ, lw=0.8)
axins.axhline(0.0, color=NEUTRAL_GRAY, lw=0.6, ls=":")
axins.set_xlim(t[mfall][0], t_imp)
axins.set_ylim(-0.12, 0.12)
axins.grid(False)
axins.tick_params(labelsize=6.3)
axins.text(0.04, 0.94, "zoom: weightless window", transform=axins.transAxes,
           fontsize=6.2, color=NEUTRAL_GRAY, va="top", ha="left")
# tie the inset to the weightless window it zooms (leader + zoom rectangle)
zoom_indicator = fc.indicate_inset_zoom(
    axins, edgecolor=NEUTRAL_GRAY, alpha=0.5, lw=0.6)
# One right-side connector is enough to anchor the zoom. Left connectors
# would cross the inset y-label band after raising it above the main spine.
for connector in zoom_indicator.connectors[:2]:
    connector.set_visible(False)

# Reserve a separate band below (b) for its three-line integral note.
# Fixed panel boxes avoid repeating that large gap between (a) and (b).
fa.set_position([0.115, 0.755, 0.870, 0.230])
fb.set_position([0.115, 0.443, 0.870, 0.230])
fc.set_position([0.115, 0.065, 0.870, 0.230])
save(f, "01_accel_signals")

write_prov(
    "01_accel_signals",
    script="book/figures/01_accel_signals.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/code/01_accel_signals.py "
                     "(injected FRD specific-force profiles + apply_measurement_model "
                     "MTi-7 70 ug/sqrt(Hz) white-noise floor)",
        "cached_array": "book/figures/data/01_accel_signals.npz",
        "note": str(z["provenance"]) + " -- FRD body frame (x fwd, y right, z down); "
                "at rest Down reads -9.81 (eq:accel-atrest); hand round-trip "
                f"int f_x dt = {i_true:.0f} (truth) vs {i_meas:.2e} m/s (measured, "
                "noise walk); free-fall |f| ~ 0 then ~8 g impact.",
    },
    seed=int(z["seed"]),
    params={
        "fs_hz": float(z["fs_hz"]), "g": g,
        "noise_density_ug_sqrthz": float(z["noise_density_ug_sqrthz"]),
        "hand_fx_integral_true": i_true, "hand_fx_integral_measured": i_meas,
        "freefall_impact_t_s": t_imp,
        "freefall_peak_g": float(np.linalg.norm(z["freefall_accel"], axis=1).max() / g),
    },
)
