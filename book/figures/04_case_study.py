"""Figure: what conditioning buys, at two levels (fig:sc-case-study),
sec:sc-case-study. The chapter's worked-example (capstone) figure.

VISUALIZE-ONLY. Reads Cody's committed cache `04_case_study.npz` (REAL BROAD tap
and vibration trials vs OptiTrack truth). No numbers computed here.

Two panels, at the two levels conditioning acts on:
(a) SIGNAL level -- the work done: impulses flagged and repaired, and the
    vibration line suppressed. Real counts and dB from the cache.
(b) STATE level -- the honest attitude-error ladder, absolute error against
    optical truth, conditioning OFF vs ON, for the tap and vibration trials. The
    whole point is that OFF and ON barely differ: a competent filter already
    tolerates the residual, so signal cleaning does not move the attitude error
    here (its payoff lands downstream, in a tracker that double-integrates). Drawn
    to show the near-coincidence, NOT to manufacture a gap.

Run:  python3 figures/04_case_study.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "04_case_study"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
tap_off, tap_on = z["tap_off_p50p90max"], z["tap_on_p50p90max"]
vib_off, vib_on = z["vib_off_p50p90max"], z["vib_on_p50p90max"]
tap_acc, tap_gyr = int(z["tap_impulse_accel"]), int(z["tap_impulse_gyro"])
vib_acc, vib_gyr = int(z["vib_impulse_accel"]), int(z["vib_impulse_gyro"])
line_hz, line_db = float(z["vib_line_hz"]), float(z["vib_line_suppress_db"])

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

f, (axA, axB) = plt.subplots(1, 2, figsize=(6.6, 3.2),
                             gridspec_kw={"width_ratios": [0.95, 1.2], "wspace": 0.34})

# ============ (a) signal level: the HONEST per-sensor flag split ============
# accel = genuine impulses repaired (few); gyro = the detector OVER-flagging the
# continuous vibration (many) -- the honest lesson, not a triumphant total.
hh = 0.34
for i, (lab, acc, gyr) in enumerate([("tap", tap_acc, tap_gyr), ("vibration", vib_acc, vib_gyr)]):
    y = 1 - i
    axA.barh(y + hh / 2, acc, height=hh, color=TEAL, alpha=0.85)
    axA.barh(y - hh / 2, gyr, height=hh, color=CORAL, alpha=0.85)
    axA.text(acc + 90, y + hh / 2, "%d" % acc, va="center", ha="left", fontsize=7.5, color=TEAL)
    axA.text(gyr + 90, y - hh / 2, "%d" % gyr, va="center", ha="left", fontsize=7.5, color=CORAL)
from matplotlib.patches import Patch
axA.legend(handles=[Patch(color=TEAL, label="accel: samples flagged"),
                    Patch(color=CORAL, label="gyro: over-flags\n(noise floor pulled low by rest)")],
           loc="upper right", fontsize=6.6, frameon=True, framealpha=0.92, edgecolor="none", facecolor="white", handlelength=1.1)
axA.set_yticks([1, 0]); axA.set_yticklabels(["tap", "vibration"], fontsize=8)
axA.tick_params(axis="y", which="both", length=0)
axA.minorticks_off()          # Vista FIX 2026-09-22: minor ticks on a categorical axis
axA.grid(axis="y", visible=False)   # Vista FIX 2026-09-22: y-grid ran past the count labels
axA.set_xlim(0, max(tap_gyr, vib_gyr) * 1.30)
axA.set_ylim(-0.62, 1.62)
axA.set_xlabel("samples flagged")
axA.set_title(r"\textbf{(a)} signal level: what the detector flagged", fontsize=8.8, loc="left")
# footnote: ink/gray (not a third hue), shortened + wrapped to stay inside the
# panel, lifted off the x-axis, no double negative (Vista FIX 2026-09-22)
axA.text(40, -0.46, "$+$ vibration line (%.0f Hz)\nsuppressed %.1f dB" % (line_hz, line_db),
         ha="left", va="center", fontsize=7, color=NEUTRAL_GRAY)
for s in ("right", "top"):
    axA.spines[s].set_visible(False)

# ================= (b) state-level: the honest attitude-error ladder =================
# TAP ON TOP in both panels: (a) reads [tap, vibration] top-down, and (b)
# listed them in the OPPOSITE order -- a cross-panel reading hazard (Vista
# 2026-08-26). One order book-wide within a figure.
groups = [("tap", tap_off, tap_on, 1.0), ("vibration", vib_off, vib_on, 0.0)]
dy = 0.16
for name, off, on, y in groups:
    for arr, col, lab, yy in [(off, CORAL, "off", y + dy), (on, TEAL, "on", y - dy)]:
        p50, p90 = float(arr[0]), float(arr[1])
        axB.plot([p50, p90], [yy, yy], color=col, lw=5, solid_capstyle="round", alpha=0.85)
        axB.plot([p50], [yy], "o", color=col, ms=7, mec=INK, mew=0.5, zorder=5)
        axB.text(p50 - 0.06, yy, r"\,%.2f" % p50, ha="right", va="center", fontsize=7, color=col)
    axB.text(0.04, y, name, transform=axB.get_yaxis_transform(), ha="left", va="center",
             fontsize=8.5, color=INK)

# legend for off/on (upper area, clear of both groups)
axB.plot([], [], color=CORAL, lw=5, solid_capstyle="round", label="impulse repair off")
axB.plot([], [], color=TEAL, lw=5, solid_capstyle="round", label="impulse repair on")
axB.legend(loc="upper right", fontsize=7.5, frameon=True, framealpha=0.9,
           edgecolor="none", facecolor="white")

axB.set_yticks([])
axB.set_ylim(-0.55, 1.75)
xhi = max(float(tap_on[1]), float(vib_on[1])) + 0.35
axB.set_xlim(1.0, xhi)
# the honest takeaway, parked in the clear middle band between the two groups
axB.text(0.5 * (1.0 + xhi), 0.5,
         "off and on nearly coincide:\nthe filter already tolerates the residual",
         ha="center", va="center", fontsize=7.5, color=NEUTRAL_GRAY,
         bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="none", alpha=0.9))
axB.set_xlabel(r"attitude error vs.\ truth (deg)")
axB.set_title(r"\textbf{(b)} state level (dot P50, bar to P90)", fontsize=9, loc="left")
for s in ("right", "top", "left"):
    axB.spines[s].set_visible(False)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD (Laidig 2021) real tap trial %s + vibration trial %s vs OptiTrack truth"
                   % (str(z["tap_trial"]), str(z["vib_trial"])),
        "version": "coder-expert 04_case_study.py / nvmt conditioning + attitude filter",
        "license": "CC-BY-4.0 (BROAD); nvmt code MIT",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "Capstone two-level figure. (a) signal-level HONEST per-sensor split "
                "(Cody's aligned cache): accel samples flagged and repaired (tap %d, vib "
                "%d) vs the detector OVER-flagging the gyro (tap %d, vib %d) -- "
                "Cody2 isolated the cause: Hampel's noise floor is estimated GLOBALLY "
                "over the whole record, PULLED LOW by the quiet-rest phase, then "
                "applied to movement where that floor is too low, so the over-flag is "
                "a noise-floor artefact, NOT the continuous vibration -- the honest lesson, not a "
                "triumphant total; vibration line at %.0f Hz suppressed %.1f dB. "
                "(b) state-level HONEST "
                "ladder (dot=P50, bar to P90): absolute attitude error vs OptiTrack, "
                "conditioning OFF vs ON -- tap %.2f/%.2f -> %.2f/%.2f, vib %.2f/%.2f "
                "-> %.2f/%.2f deg. Off and on NEARLY COINCIDE (a competent filter "
                "tolerates the residual); drawn to show the near-flat truth, NOT to "
                "manufacture a gap. VISUALIZE-only. -> imu-mems (Ivy) sign-off."
                % (tap_acc, vib_acc, tap_gyr, vib_gyr, line_hz, line_db,
                   tap_off[0], tap_off[1], tap_on[0], tap_on[1],
                   vib_off[0], vib_off[1], vib_on[0], vib_on[1]),
    },
    seed=None,
    params={"tap_off_p50p90": tap_off[:2].tolist(), "tap_on_p50p90": tap_on[:2].tolist(),
            "vib_off_p50p90": vib_off[:2].tolist(), "vib_on_p50p90": vib_on[:2].tolist(),
            "tap_impulse_accel": tap_acc, "tap_impulse_gyro": tap_gyr,
            "vib_impulse_accel": vib_acc, "vib_impulse_gyro": vib_gyr,
            "vib_line_hz": line_hz, "vib_line_suppress_db": line_db},
)
