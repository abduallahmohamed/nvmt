"""Figure: consumer-vs-high-grade heating/cooling hysteresis loop
(fig:case-study-thermal), the sec:imu-case-study flagship.

Data: FULLY SYNTHETIC. Cached by coder-expert
(`book/code/01_case_study_thermal.py`, `sim.scenarios.chamber_cycle_curve`
-> `temperature_sweep` through both `sim/configs/thermal_hysteresis_
{consumer,highgrade}.yaml`, one heat-then-cool chamber round trip, binned
by heating/cooling leg via the sign of `np.gradient(T)`). This script only
REPLOTS the committed cache, no recompute. Documented phenomenological
hysteresis model (thermal die-lag + rate-dependent loop), order-of-
magnitude grounded in Ruzza et al. 2019 / Kim & Jung 2025 but NOT a
per-device datasheet claim -- no commercial-safe real thermal-CYCLE IMU
dataset exists (simulation-expert's exhaustive search, 2026-07-05 follow-up
3). Every number here is the model's, not a measurement -- caption (chapter
text) discloses "synthetic".

Plots residual accelerometer bias, axis x (mg) -- the axis the chapter's
own headline numbers are drawn from -- vs. die temperature, for BOTH
grades on ONE shared axis (not twinx -- tried first, but putting each
grade on its own auto-scaled y-range made the two loops look similarly
"thin" relative to their own axis, which erases exactly the contrast this
figure exists to show). On a single shared mg scale, the high-grade trace
is naturally compressed into a thin, nearly-flat band near zero -- which
IS the honest picture, since its whole point is that the residual is
small and its heating/cooling legs nearly coincide; the consumer trace
dominates the foreground with its clearly-diverging heating/cooling
branches, especially toward the chamber extremes. Heating/cooling legs
are distinguished by linestyle + marker shape (not color alone, per the
standing "no floating/overlapping, no color-only encoding" note): solid +
up-triangle for the heating leg, dashed + down-triangle for cooling. NaN
bins (a leg absent in that temperature bin) are left as NaN in the cached
arrays -- matplotlib's `ax.plot` breaks the line at a NaN rather than
interpolating across it, so no special handling is needed to honor "NaN
bins render as a break."

Run:  python3 figures/01_case_study_thermal.py
"""
import numpy as np
from plotstyle import fig, save, cache, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov

NPZ = DATA / "01_case_study_thermal_loop.npz"
T_REF_C = 25.0
AXIS = 0  # x-axis, matches the chapter's headline mid-sweep numbers


def compute():
    z = np.load(NPZ, allow_pickle=True)
    out = {"provenance": str(z["provenance"])}
    for grade in ("consumer", "highgrade"):
        out[f"{grade}_T_centers"] = z[f"{grade}_T_centers"]
        out[f"{grade}_heat_mg"] = z[f"{grade}_accel_heat_mg"][:, AXIS]
        out[f"{grade}_cool_mg"] = z[f"{grade}_accel_cool_mg"][:, AXIS]
        out[f"{grade}_midsweep_gap_mg"] = float(z[f"{grade}_midsweep_width_mg"])
        out[f"{grade}_seed"] = int(z[f"{grade}_seed"])
        out[f"{grade}_n_samples"] = int(z[f"{grade}_n_samples"])
    # R4.18 span. The SELECTION is the thing worth stating: the parent holds all
    # three accelerometer axes for both grades and this cache keeps exactly one,
    # so a reader comparing this figure against a whole-sensor number is
    # comparing different populations. Bare `str` on purpose (require_span).
    out["span"] = (
        "DERIVED from `01_case_study_thermal_loop.npz`, selecting ACCEL AXIS %d "
        "ONLY of the parent's three axes, for both grades, and keeping the "
        "parent's own temperature binning untouched -- no re-binning and no "
        "clip. The two grades are carried separately and are never pooled: "
        "consumer seed %d over %d samples, high-grade seed %d over %d samples. "
        "Parent span: %s"
        % (AXIS, int(z["consumer_seed"]), int(z["consumer_n_samples"]),
           int(z["highgrade_seed"]), int(z["highgrade_n_samples"]),
           str(z["span"])))
    return out


# NOTE: distinct name from coder-expert's source cache
# 01_case_study_thermal_loop.npz (see figure.md's cache-collision convention).
d = cache("01_case_study_thermal_fig", compute)

CONSUMER_COLOR = WARM_PALETTE[1]   # coral -- the "problem" trace
HIGHGRADE_COLOR = WARM_PALETTE[2]  # teal -- the "good"/near-closed trace

f, (ax, axg) = fig(2, 1, figsize=(5.6, 4.55), sharex=True,
                   gridspec_kw=dict(height_ratios=[2.6, 1.0], hspace=0.10))

Tc = d["consumer_T_centers"]
ax.plot(Tc, d["consumer_heat_mg"], "-", marker="^", ms=3.5, lw=1.3,
         color=CONSUMER_COLOR, label=r"consumer: heating ($\uparrow T$)")
ax.plot(Tc, d["consumer_cool_mg"], "--", marker="v", ms=3.5, lw=1.3,
         color=CONSUMER_COLOR, label=r"consumer: cooling ($\downarrow T$)")

Th = d["highgrade_T_centers"]
ax.plot(Th, d["highgrade_heat_mg"], "-", marker="^", ms=3.5, lw=1.1,
         color=HIGHGRADE_COLOR, label=r"high-grade: heating ($\uparrow T$)")
ax.plot(Th, d["highgrade_cool_mg"], "--", marker="v", ms=3.5, lw=1.1,
         color=HIGHGRADE_COLOR, label=r"high-grade: cooling ($\downarrow T$)")

# One shared y-scale (mg) for both grades -- deliberately NOT twinx (see
# module docstring): the high-grade trace reads as a thin, near-flat band
# near zero, which IS the honest visual, while consumer's clearly-wider
# heating/cooling divergence dominates the foreground.
all_vals = np.concatenate([d["consumer_heat_mg"], d["consumer_cool_mg"],
                             d["highgrade_heat_mg"], d["highgrade_cool_mg"]])
ax.set_ylim(np.nanmin(all_vals) - 2.5, np.nanmax(all_vals) * 1.28)

ax.axvline(T_REF_C, color="0.5", lw=0.8, ls=":")
ax.set_ylabel("residual accelerometer bias, axis $x$ (mg)")
# Separate encoding key above the upper axes, outside every grid/data line.
ax.legend(loc="lower center", bbox_to_anchor=(0.53, 1.055), ncol=2,
          fontsize=6.5, frameon=False, borderaxespad=0)
ax.tick_params(labelbottom=False)   # the gap strip owns the shared x labels

# ── (b) the loop, VISIBLE: heat−cool gap per grade on its own magnified scale ─
# The caption's "wide hysteresis loop" is 0.19 mg at mid-sweep (1.42 mg at the
# cold end) on a 60 mg shared axis -- 0.3 % of the panel height, invisible to
# the eye (Vista 2026-08-26 caption-vs-drawing). The strip below plots the
# SIGNED leg difference per grade on a magnified mg scale, the same device the
# sibling bias-vs-temperature figures use (mean-TCO-removed residual panels).
gap_c = d["consumer_heat_mg"] - d["consumer_cool_mg"]
gap_h = d["highgrade_heat_mg"] - d["highgrade_cool_mg"]
axg.plot(Tc, gap_c, "-", lw=1.4, color=CONSUMER_COLOR, zorder=4)
axg.plot(Th, gap_h, "-", lw=1.4, color=HIGHGRADE_COLOR, zorder=4)
axg.axhline(0.0, color=NEUTRAL_GRAY, lw=0.6, ls=":")
axg.axvline(T_REF_C, color="0.5", lw=0.8, ls=":")
gmax = np.nanmax(np.abs(np.concatenate([gap_c, gap_h])))
axg.set_ylim(-gmax * 1.25, gmax * 1.25)
axg.set_xlabel(r"die temperature $T$ ($^\circ$C)")
axg.set_ylabel("heating $-$ cooling (mg)", fontsize=7.6)
# direct end labels, no second legend: grade colors are learned in (a) above
axg.text(Tc[-1] + 0.5, gap_c[-1], "consumer", fontsize=6.6,
         color=CONSUMER_COLOR, va="center", ha="left")
axg.text(Th[-1] + 0.5, gap_h[-1], "high-grade", fontsize=6.6,
         color=HIGHGRADE_COLOR, va="center", ha="left")
ax.text(0.015, 1.025, "(a)", transform=ax.transAxes, fontsize=7, va="bottom")
axg.text(0.015, 0.985, "(b)", transform=axg.transAxes, fontsize=7, va="top")

# T_ref heating-vs-cooling gap -- the chapter's own headline numbers
# (mid-sweep window, same method as sim.selftest.test_thermal_hysteresis),
# read straight from the cache, not re-derived or hardcoded.
ax.text(0.60, 0.95,
         f"gap at $T_\\mathrm{{ref}}={T_REF_C:.0f}^\\circ$C:\n"
         f"consumer {d['consumer_midsweep_gap_mg']:.2f} mg vs.\n"
         f"high-grade {d['highgrade_midsweep_gap_mg']:.2f} mg"
         f" ($\\approx${d['consumer_midsweep_gap_mg']/d['highgrade_midsweep_gap_mg']:.1f}$\\times$)",
         transform=ax.transAxes, fontsize=6.5, color=NEUTRAL_GRAY, va="top", ha="left")

ax.text(0.985, 0.03, "synthetic model (documented, not measured)",
         transform=ax.transAxes, fontsize=6, color=NEUTRAL_GRAY, va="bottom", ha="right")

f.tight_layout()
save(f, "01_case_study_thermal")

write_prov(
    "01_case_study_thermal",
    script="book/figures/01_case_study_thermal.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/code/01_case_study_thermal.py "
                       "(sim.scenarios.chamber_cycle_curve + temperature_sweep, "
                       "binned by heating/cooling leg via np.gradient(T) sign)",
        "config": "book/code/sim/configs/thermal_hysteresis_consumer.yaml, "
                    "book/code/sim/configs/thermal_hysteresis_highgrade.yaml",
        "cached_array": "book/figures/data/01_case_study_thermal_loop.npz",
        "note": str(d["provenance"]) + " -- documented phenomenological hysteresis "
                 "model (thermal die-lag + tanh(dT/dt) rate/direction-dependent loop), "
                 "order-of-magnitude grounded in Ruzza et al. 2019 / Kim & Jung 2025, "
                 "NOT a per-device datasheet claim. No commercial-safe real thermal-"
                 "cycle IMU dataset exists (simulation-expert, 2026-07-05 follow-up 3).",
    },
    # int()/float() cast at the call site (not just in compute()): once the
    # cache round-trips through .npz, reloaded scalars come back as numpy
    # int64/float64, which json.dumps's default=str stringifies -- casting
    # here keeps the sidecar's seed/params clean native types on every run,
    # not just the first (a pre-existing quirk elsewhere in the registry,
    # e.g. fig:mag-ellipsoid's F_uT; avoided here since it's cheap to fix).
    seed=int(d["consumer_seed"]),
    params={
        "axis": "accel x", "t_ref_c": T_REF_C,
        "consumer_seed": int(d["consumer_seed"]), "highgrade_seed": int(d["highgrade_seed"]),
        "consumer_n_samples": int(d["consumer_n_samples"]),
        "highgrade_n_samples": int(d["highgrade_n_samples"]),
        "consumer_midsweep_gap_mg": float(d["consumer_midsweep_gap_mg"]),
        "highgrade_midsweep_gap_mg": float(d["highgrade_midsweep_gap_mg"]),
    },
)
