"""Figure: a session's thermal profile + resulting IMU bias drift
(fig:thermal-profile).

Data: SYNTHETIC. Temperature curve = `sim.scenarios.warmup_curve`'s own
documented self-heating transient (20C -> 32C, tau=120s) PLUS three
labeled INTERNAL load events (compute burst, radio TX, screen on) modeled
as decaying/step temperature bumps, PLUS one EXTERNAL heat load -- sun on
the case, then shade -- modelled as a two-edged interval. An illustrative
session profile; no real device thermal log was available this session
(flagged as an open item, same pattern as fig:placement-steps).

THE EXTERNAL EVENT IS A MODELLING CHOICE, NOT A MEASUREMENT (imu-mems /
Ivy, 2026-09-19, no source attached): window 1100-1340 s, amplitude +8.0 C,
rise tau 45 s, fall tau 60 s. The window is the session's only clean gap --
the compute burst has decayed to 0.54 C by 1100 s and the residual sun is
0.55 C by the 1500 s radio event, so neither edge is confounded. It is
kept in its OWN constant and its OWN sidecar key, never folded into
EVENTS, because the chapter's claim is exactly which events are internal
and which one is not. The resulting gyro bias uses
the SAME corrected TCO_G = 0.015 deg/s/K as fig:gyro-bias-temp
(bosch2026bmi270); accel uses `accel_calibration.yaml`'s bias_tco
(coder-expert's committed config). Both driven through the real
`sim.imu_model.apply_measurement_model` noise engine.

Run:  python3 figures/01_thermal_profile.py
"""
import numpy as np
from plotstyle import fig, save, cache, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov
from sim import units
from sim.imu_model import AxisParams, IMUErrorParams, apply_measurement_model
from sim.scenarios import warmup_curve
from sim.config import imu_params_from_yaml

SEED = 20260705
FS_HZ = 5.0
DURATION_S = 2400.0  # 40 minute session
GYRO_TCO_DPS_PER_K = 0.015  # bosch2026bmi270, matches fig:gyro-bias-temp

T_START_C, T_END_C, TAU_WARMUP_S = 20.0, 32.0, 120.0

# INTERNAL load events: things the device did to itself.
EVENTS = [  # (label, start_s, amplitude_C, decay_tau_s or None=sustained step)
    ("compute first burst", 900.0, 5.0, 90.0),
    ("radio TX", 1500.0, 3.0, 40.0),
    ("screen ON", 2000.0, 4.0, None),
]
# Plotted as short NUMBERED tags (kept OFF the panel border, inside the axes)
# instead of full sentence labels -- the caption spells them out: (1) compute
# first burst, (2) radio TX, (3) screen ON.
#
# NUMBERS, NOT LETTERS, and the reason is cross-figure (viz-reviewer 2026-09-19):
# (a)/(b)/(c) now mean PANELS in both sibling figures of this wave,
# fig:accel-proofmass and fig:sc-clipping. A reader arriving from either one
# read this figure's event tags as panel tags. The chapter caption at
# 01-imu-eye-view.tex:2987 already numbers them 1/2/3, so the figure would
# otherwise contradict its own caption on the printed page.
EVENT_TAGS = ["(1)", "(2)", "(3)"]

# The ONE EXTERNAL event, deliberately separate from EVENTS above. Two edges,
# so it is drawn as an INTERVAL (a band) rather than a point tag: the device
# did nothing, the world warmed it up and then stopped.
EXTERNAL = {
    "label": "sun on the case, then shade",
    "t_on_s": 1100.0,
    "t_off_s": 1340.0,
    "amplitude_C": 8.0,
    "tau_rise_s": 45.0,
    "tau_fall_s": 60.0,
    "sanctioned_by": "imu-mems (Ivy) 2026-09-19 -- modelling choice, no source",
}


def external_T(t):
    """The external load: a rising exponential while the sun is on the case,
    then a decay from whatever it reached when the shade arrives."""
    t0, t1 = EXTERNAL["t_on_s"], EXTERNAL["t_off_s"]
    amp, tau_r, tau_f = (EXTERNAL["amplitude_C"], EXTERNAL["tau_rise_s"],
                         EXTERNAL["tau_fall_s"])
    rise = amp * (1.0 - np.exp(-np.maximum(t - t0, 0.0) / tau_r))
    at_off = amp * (1.0 - np.exp(-(t1 - t0) / tau_r))
    fall = at_off * np.exp(-np.maximum(t - t1, 0.0) / tau_f)
    return np.where(t < t0, 0.0, np.where(t <= t1, rise, fall))


def session_T_curve(t):
    T = warmup_curve(t, T_start_C=T_START_C, T_end_C=T_END_C, tau_s=TAU_WARMUP_S)
    for _, t0, amp, tau in EVENTS:
        if tau is None:
            T = T + amp * (t >= t0)
        else:
            bump = np.where(t >= t0, amp * np.exp(-(t - t0) / tau), 0.0)
            T = T + bump
    return T + external_T(t)


def compute():
    accel_cfg = imu_params_from_yaml("accel_calibration.yaml")
    gyro = AxisParams(
        noise_density=units.dps_to_radps(np.full(3, 0.003)),
        bias_instability=units.dph_to_radps(np.full(3, 6.0)),
        bias_instability_tau_s=100.0,
        bias_tco=units.dps_to_radps(np.full(3, GYRO_TCO_DPS_PER_K)),
    )
    params = IMUErrorParams(accel=accel_cfg.accel, gyro=gyro, T_ref_C=25.0)

    n = int(DURATION_S * FS_HZ)
    t = np.arange(n) / FS_HZ
    T = session_T_curve(t)
    f_true = np.tile(np.array([0.0, 0.0, units.G0]), (n, 1))
    w_true = np.zeros((n, 3))
    accel, gyro_meas, _ = apply_measurement_model(f_true, w_true, params, FS_HZ, SEED, T)

    gyro_bias_model_dph = units.radps_to_dph(params.gyro.bias_tco[0]) * (T - params.T_ref_C)
    accel_bias_model_mg = units.ms2_to_ug(params.accel.bias_tco[0]) / 1000.0 * (T - params.T_ref_C)

    # downstream consequence: heading drift accumulated over the first 5
    # minutes of warm-up vs. the (small) steady-state bias far from T_ref
    drift_warmup_5min_deg = float(np.mean(units.radps_to_dph(gyro_meas[:int(300 * FS_HZ), 0]))
                                    * 300.0 / 3600.0)
    # Bias excursions, in one place, from the SAME TCO the traces use. These
    # are cache scalars so the figure's annotation and the chapter's prose can
    # only ever quote ONE number each.
    tco_dph_per_K = float(units.radps_to_dph(params.gyro.bias_tco[0]))
    external_dph = tco_dph_per_K * EXTERNAL["amplitude_C"]
    warmup_dph = tco_dph_per_K * (T_END_C - T_START_C)
    largest_internal_dph = tco_dph_per_K * max(amp for _, _, amp, _ in EVENTS)

    return {
        "t_s": t, "T_C": T, "gyro_x_dph": units.radps_to_dph(gyro_meas[:, 0]),
        "tco_dph_per_K": tco_dph_per_K,
        "external_bias_excursion_dph": float(external_dph),
        "warmup_bias_excursion_dph": float(warmup_dph),
        "largest_internal_bias_excursion_dph": float(largest_internal_dph),
        "external_peak_T_C": float(T[(t >= EXTERNAL["t_on_s"])
                                     & (t <= EXTERNAL["t_off_s"])].max()),
        "gyro_bias_model_dph": gyro_bias_model_dph, "accel_bias_model_mg": accel_bias_model_mg,
        "drift_warmup_5min_deg": float(drift_warmup_5min_deg),
        # R4.18 span. Bare `str` on purpose (require_span isinstance check).
        "span": (
            "SYNTHETIC, ONE session: %g s (%g min) at %g Hz, %d samples, seed "
            "%d, accelerometer parameters from `accel_calibration.yaml` and a "
            "gyro whose temperature coefficient is set to %g dps/K. The truth "
            "is STATIONARY throughout -- specific force is gravity along z and "
            "the true rate is zero -- so every degree of heading on the page is "
            "error by construction and none of it is signal. Temperature "
            "follows the session warm-up curve defined in this script rather "
            "than a chamber log, and carries three INTERNAL load events plus "
            "ONE EXTERNAL one (sun on the case %g-%g s, +%g C, rise tau %g s, "
            "fall tau %g s) that is an imu-mems MODELLING CHOICE with no source "
            "attached, kept in its own constant and its own sidecar key. The "
            "bias-model traces are the ANALYTIC "
            "TCO line, not a fit to the sampled data. AXIS 0 only for both "
            "sensors. The 5-minute warm-up drift is integrated over the first "
            "300 s of this same run and is not a separate experiment."
            % (DURATION_S, DURATION_S / 60.0, FS_HZ, int(DURATION_S * FS_HZ),
               SEED, GYRO_TCO_DPS_PER_K, EXTERNAL["t_on_s"], EXTERNAL["t_off_s"],
               EXTERNAL["amplitude_C"], EXTERNAL["tau_rise_s"],
               EXTERNAL["tau_fall_s"])),
    }


d = cache("01_thermal_profile", compute)

f, (axT, axB) = fig(2, 1, figsize=(5.4, 4.200), sharex=True)

# The external event is an INTERVAL, not an instant: the three internal events
# get point tags, this one gets a band on BOTH panels so the reader can see the
# same span of time in the cause and in the consequence.
AMBER, AMBER_INK = WARM_PALETTE[3], "#805920"
EX_ON, EX_OFF = EXTERNAL["t_on_s"] / 60.0, EXTERNAL["t_off_s"] / 60.0
for _ax in (axT, axB):
    _ax.axvspan(EX_ON, EX_OFF, color=AMBER, alpha=0.14, lw=0, zorder=0)

axT.plot(d["t_s"] / 60, d["T_C"], lw=1.3, color=NEUTRAL_GRAY)
axT.set_ylim(top=d["T_C"].max() + 6)
ytop = axT.get_ylim()[1]
for tag, (label, t0, amp, tau) in zip(EVENT_TAGS, EVENTS):
    axT.axvline(t0 / 60, color="0.75", lw=0.7, ls=":")
    axT.annotate(tag, xy=(t0 / 60, ytop * 0.94), fontsize=7.5, color=NEUTRAL_GRAY,
                  va="top", ha="center")
# the two edges of the external event, named where each one happens
axT.text(0.5 * (EX_ON + EX_OFF), ytop * 0.94, "in sun", fontsize=7.5,
         color=AMBER_INK, va="top", ha="center", fontweight="bold")
# "shade" names the falling edge, so it sits just past it. NOT at 36 C in the
# wedge under that edge as first proposed: the fall has tau 60 s, so the curve
# is still at 36.1 C at 23.0 min and would run straight through the glyphs.
# Above the curve, just right of the band, is the only clear air adjacent to
# the edge it names.
# x-nudge, not a y-nudge: the label reads left-to-right away from the edge,
# so its LEFT edge is the closest point to the falling curve and moving it
# right gains clearance monotonically. Dropping y instead would put the
# curve THROUGH the label, since the curve is above the glyphs at the left
# end and below them at the right. Both levers are used, and the result is
# MEASURED off a 600 dpi render rather than estimated: glyph-to-curve
# clearance 2.62 pt in the figure, 2.51 pt on the page at 0.90\linewidth,
# against the 0.18 pt the viz-review measured (2026-09-19).
axT.text(EX_OFF + 0.78, 38.90, "shade", fontsize=7.5,
         color=AMBER_INK, va="center", ha="left", fontweight="bold")
axT.annotate("external heat:\nnothing the device did",
             xy=(EX_ON, 39.9), xytext=(14.35, 38.6),
             fontsize=7.2, color=NEUTRAL_GRAY, va="center", ha="right",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.6,
                             connectionstyle="arc3,rad=0.16"))
axT.set_ylabel(r"die temperature ($^\circ$C)")

axB.plot(d["t_s"] / 60, d["gyro_x_dph"], lw=0.5, color=WARM_PALETTE[0], alpha=0.5, label="gyro $x$ (noisy)")
axB.plot(d["t_s"] / 60, d["gyro_bias_model_dph"], lw=1.4, color=WARM_PALETTE[0], label="gyro bias model (TCO)")
axBR = axB.twinx()
axBR.spines["right"].set_visible(True)   # twin axis keeps its own right spine
axBR.plot(d["t_s"] / 60, d["accel_bias_model_mg"], lw=1.2, ls="--", color=WARM_PALETTE[3],
           label="accel $x$ bias model (TCO)")
axB.set_xlabel("time since power-on (min)")
axB.set_ylabel(r"gyro bias ($^\circ$/h)", color=WARM_PALETTE[0])
axBR.set_ylabel("accel bias (mg)", color=WARM_PALETTE[3])
axB.tick_params(axis="y", colors=WARM_PALETTE[0]); axBR.tick_params(axis="y", colors=WARM_PALETTE[3])
lines1, labels1 = axB.get_legend_handles_labels()
lines2, labels2 = axBR.get_legend_handles_labels()
axB.legend(lines1 + lines2, labels1 + labels2, loc="lower left",
           bbox_to_anchor=(0, 1.05), ncol=2, fontsize=7.2,
           frameon=False, borderaxespad=0)
axB.text(0.985, -0.38, f"heading drift in first 5 min (warm-up): {d['drift_warmup_5min_deg']:.1f}$^\\circ$",
          transform=axB.transAxes, fontsize=7.2, va="bottom", ha="right", color=NEUTRAL_GRAY)

# the consequence, stated over the event that causes it. Both numbers are
# cache SCALARS (TCO x sanctioned amplitude), never re-read off the plotted
# series, so figure and prose can only ever carry one value each.
# placed in the panel's one genuinely empty region, ON the band that names the
# event, so it needs no leader and crosses nothing (the top of this panel is
# occupied by the accel trace on the twin axis -- that is where it collided).
axB.text(0.5 * (EX_ON + EX_OFF), 130.0,
         "sun on the case: $+%.0f^\\circ$/h of gyro bias,\n"
         "larger than any internal event ($+%.0f^\\circ$/h),\n"
         "second only to warm-up ($+%.0f^\\circ$/h)"
         % (d["external_bias_excursion_dph"],
            d["largest_internal_bias_excursion_dph"],
            d["warmup_bias_excursion_dph"]),
         fontsize=7.2, color=AMBER_INK, va="center", ha="center")

axBR.grid(False)  # one grid scale; the twin contributes no extra rules
f.tight_layout(h_pad=2.2)
save(f, "01_thermal_profile")

write_prov(
    "01_thermal_profile",
    script="book/figures/01_thermal_profile.py",
    data_source={
        "kind": "synthetic",
        "generator": "sim.scenarios.warmup_curve + documented load-event bumps + "
                       "sim.imu_model.apply_measurement_model",
        "config": "book/code/sim/configs/accel_calibration.yaml (accel bias_tco) + "
                    "gyro TCO_G=0.015 deg/s/K (bosch2026bmi270, matches fig:gyro-bias-temp)",
        "note": "No real device thermal log was available this session (flagged, "
                 "same open item as fig:placement-steps) -- session profile is an "
                 "illustrative, documented synthetic scenario. The THREE INTERNAL "
                 "load events live under params.internal_events; the ONE EXTERNAL "
                 "event (sun on the case, then shade) lives under "
                 "params.external_event and is NOT folded into that list, because "
                 "the chapter's claim is precisely which events the device caused "
                 "and which one it did not. Its parameters are an imu-mems (Ivy) "
                 "modelling choice of 2026-09-19 with no source attached. "
                 "VIZ-REVIEW FIXES 2026-09-19: internal event tags renumbered "
                 "(a)/(b)/(c) -> (1)/(2)/(3), because letters mean PANELS in both "
                 "sibling figures of this wave and the chapter caption already "
                 "numbered them; the external note moved off internal event 1 into "
                 "the clear band over the warm-up plateau with its leader now "
                 "terminating on the BAND EDGE rather than on the curve; 'shade' "
                 "moved out of the wedge under the falling edge (tau 60 s puts the "
                 "curve at 36.1 C at 23.0 min, which would have run through the "
                 "glyphs) to clear air just past the band; and every note in the "
                 "figure raised to 7.2 pt native so nothing prints under 6.9 pt. FINAL NUDGE: 'shade' cleared the falling curve by only 0.18 pt, closable by press dot gain; moved right and up (the label reads away from the edge, so its LEFT edge is the closest point and moving right gains clearance monotonically, while dropping y would put the curve THROUGH it). MEASURED off a 600 dpi render, not estimated: 2.62 pt to the curve and 2.28 pt to the nearest rule in the figure, 2.51 pt and 2.18 pt on the page at 0.90 linewidth.",
    },
    seed=SEED,
    params={
        "duration_s": DURATION_S, "fs_hz": FS_HZ,
        "internal_events": EVENTS,
        "external_event": EXTERNAL,
        "gyro_tco_dps_per_K": GYRO_TCO_DPS_PER_K,
        "drift_warmup_5min_deg": d["drift_warmup_5min_deg"],
        "external_bias_excursion_dph": float(d["external_bias_excursion_dph"]),
        "warmup_bias_excursion_dph": float(d["warmup_bias_excursion_dph"]),
        "largest_internal_bias_excursion_dph":
            float(d["largest_internal_bias_excursion_dph"]),
    },
)
