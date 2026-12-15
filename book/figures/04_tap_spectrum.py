"""fig:sc-tap-spectrum — a tap fills the spectrum; a vibration occupies one
frequency (sec:sc-transients).

VISUALIZE-only: reads the committed cache book/figures/data/04_tap_spectrum.npz
(Sable). Each signal is shown in its OWN localizing domain, which IS the duality:

  LEFT (tap, REAL BROAD trial 24_disturbed_tapping_A) — the tap is localized in
  TIME, so it gets a time-trace strip (the impulse) above its STFT spectrogram,
  where it reads as a VERTICAL broadband stripe (energy at every frequency, one
  instant; spectral flatness 0.54, ~10 ms, no line to notch).

  RIGHT (vibration, power spectrum) — a vibration is localized in FREQUENCY, so
  it gets a power-spectrum panel. The CONTROLLED buzz (REAL BROAD trial
  26_disturbed_phone_vibration_A) is a sharp single line near 39 Hz — the
  textbook narrowband exemplar, separable by a notch. REAL ROAD vibration
  (comma2k19) is drawn beneath it as a broadband roughness FLOOR with only a weak
  line, NOT a pure tone (Sable's honesty finding; flatness 0.55). Each spectrum is
  normalized to its own peak so the SHAPE contrast (sharp line vs broad floor) reads.

DATA NOTE (flagged to team-lead / Sable): the cache's stft_vib_* arrays are the
comma2k19 ROAD segment (Nyquist 52 Hz), NOT the controlled BROAD buzz, so they do
not show a clean 39 Hz line; the buzz is available only as a PSD (psd_vib). This
figure therefore shows the buzz LINE via its power spectrum. If a true spectrogram
"horizontal line" is wanted in the right panel, Sable would add an STFT of trial
26 at fs 285.7 Hz and this script swaps it in.

Run: python3 figures/04_tap_spectrum.py
"""
import numpy as np
from plotstyle import (save, DATA, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX, leader)
import matplotlib.pyplot as plt

NAME = "04_tap_spectrum"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE

z = np.load(DATA / "04_tap_spectrum.npz", allow_pickle=True)
# tap time trace + spectrogram
tt, ta = z["tap_win_t_s"], z["tap_win_accel_ms2"]
tap_peak = float(z["tap_peak_ms2"])
tap_f, tap_t, tap_db = z["stft_tap_f_hz"], z["stft_tap_t_s"], z["stft_tap_db"]
tap_db = tap_db - tap_db.max()
tap_flat = float(z["tap_spectral_flatness"])
DBFLOOR = -40.0
# vibration power spectra (controlled buzz vs real road), each rel. to own peak
buzz_f = z["psd_f_vib_hz"]
buzz = 10.0 * np.log10(z["psd_vib"])
buzz = buzz - buzz.max()
road_f = z["psd_f_road_hz"]
road = 10.0 * np.log10(z["psd_road"])
road = road - road.max()
buzz_line = float(z["vibration_line_freq_hz"])
buzz_prom = float(z["vibration_line_prom_db"])

f = plt.figure(figsize=(5.607, 4.15))
gs = f.add_gridspec(2, 2, height_ratios=[1.0, 3.0], width_ratios=[1.05, 0.92],
                    hspace=0.80, wspace=0.62)
ax_tt = f.add_subplot(gs[0, 0])
ax_ts = f.add_subplot(gs[1, 0], sharex=ax_tt)
ax_v = f.add_subplot(gs[:, 1])

# ===== tap: time strip (the impulse) =====
ax_tt.plot(tt, ta, color=INK, lw=0.9)
ax_tt.set_ylabel("accel\n(m/s$^2$)", fontsize=7.5)
ax_tt.set_ylim(-tap_peak * 1.15, tap_peak * 0.95)
ax_tt.set_yticks([-150, 0, 100])
ax_tt.tick_params(labelbottom=False, labelsize=7)
ax_tt.grid(False)
ipk = int(np.argmax(np.abs(ta)))
ax_tt.annotate("one instant", xy=(tt[ipk], ta[ipk]),
               xytext=(tt[ipk] + 0.10, -tap_peak * 0.5),
               color=NEUTRAL_GRAY, fontsize=7.2, va="center", ha="left",
               arrowprops=leader(NEUTRAL_GRAY, rad=0.2))
ax_tt.set_title("Tap: broadband, one instant", fontsize=8.5, color=INK, pad=3)

# ===== tap spectrogram: vertical broadband stripe =====
m = ax_ts.pcolormesh(tap_t, tap_f, tap_db, cmap="viridis",
                     vmin=DBFLOOR, vmax=0, shading="auto", rasterized=True)
ax_ts.set_xlabel("time (s)")
ax_ts.set_ylabel("frequency (Hz)")
ax_ts.annotate("energy at every\nfrequency (flatness %.2f):\nno line to notch" % tap_flat,
               xy=(tap_t[len(tap_t) // 2 + 1], tap_f[-1]),
               # ⚠ ANCHORED IN AXES FRACTION ON THE LEFT, not at 60 % of the
               # data range. At 60 % the note's right edge sits close to the
               # panel edge, so any narrowing pushes it off the heatmap and
               # onto the COLORBAR and its label -- a cross-axes collision that
               # `assert_axes_clear_of_text` cannot see, and the exact defect
               # two canvas-narrowing attempts shipped. The pre-tap left of the
               # spectrogram is empty at every frequency, so the note sits on
               # dead space and its leader still points at the stripe.
               xytext=(0.035, 1.10), textcoords="axes fraction",
               color=INK, fontsize=7.0, va="bottom", ha="left",
               arrowprops=leader(INK, rad=0.2))
# ⚠ GUTTER BUDGET (Vista 2026-08-26 blocker): the colorbar lives in the SAME
# gutter as ax_v's ylabel + ytick labels, and at wspace=0.42 the ylabel
# "relative power (dB)" printed ON the colorbar ticks ("-20" struck through).
# The gutter is widened to wspace=0.62, paid for by slimming ax_v to 0.92 so
# the canvas (and the type floor) does not move. The bar's own unit rides on
# TOP of the bar, not beside it -- beside put it in the ylabel's band.
cb = f.colorbar(m, ax=ax_ts, fraction=0.05, pad=0.03, aspect=18)
cb.ax.set_title("dB", fontsize=7, pad=2)
cb.ax.tick_params(labelsize=7)

# ===== vibration: power spectrum (buzz line vs real-road broadband floor) =====
ax_v.plot(road_f, road, color=NEUTRAL_GRAY, lw=1.1, alpha=0.85, zorder=3)
ax_v.plot(buzz_f, buzz, color=TEAL, lw=2.2, solid_capstyle="round", zorder=5)
ax_v.set_xlim(0, 60)
ax_v.set_ylim(DBFLOOR, 22)
ax_v.set_xlabel("frequency (Hz)")
ax_v.set_ylabel("relative power (dB)")
ax_v.set_title("Vibration: one frequency, all time", fontsize=8.5, color=INK, pad=3)
ax_v.grid(False)
ax_v.grid(True, axis="y")
# direct labels
ax_v.annotate("controlled buzz:\none sharp line ($\\approx$%d Hz),\na notch removes it"
              % round(buzz_line),
              xy=(buzz_line, buzz[np.argmin(np.abs(buzz_f - buzz_line))]),
              xytext=(buzz_line + 3.0, 8.0), color=TEAL, fontsize=7.0,
              va="top", ha="left", arrowprops=leader(TEAL, rad=0.2))
ax_v.annotate("real road: broadband floor\n$+$ weak line; not a pure tone",
              xy=(24, road[np.argmin(np.abs(road_f - 24))]),
              xytext=(2, 18), color=NEUTRAL_GRAY, fontsize=7.0,
              va="top", ha="left", arrowprops=leader(NEUTRAL_GRAY, rad=-0.2))

save(f, NAME)

from provenance import write_prov
write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "note": "REAL segments. LEFT: BROAD tap trial 24_disturbed_tapping_A — time "
                "strip (peak 165 m/s2) + STFT spectrogram (nperseg=48, noverlap=40) = "
                "vertical broadband stripe (spectral flatness 0.54, ~10 ms, no line). "
                "RIGHT: power spectrum, each curve normalized to its own peak — "
                "CONTROLLED buzz trial 26_disturbed_phone_vibration_A (psd_vib): a "
                "sharp single line at 39.3 Hz (+28.4 dB prominence), the textbook "
                "narrowband exemplar; REAL ROAD comma2k19 (psd_road): a broadband "
                "roughness floor + weak ~15 Hz line, NOT a pure tone (flatness 0.55, "
                "Sable's honesty finding). DATA NOTE (flagged): the cache's stft_vib_* "
                "are the comma ROAD segment (Nyquist 52 Hz), not the controlled buzz, "
                "so the buzz line is shown via its PSD; a buzz STFT (trial 26, fs "
                "285.7) would let the right panel be a true spectrogram horizontal "
                "line. Owes imu-mems (Ivy) sign-off + caption alignment.",
        "cache": "book/figures/data/04_tap_spectrum.npz",
    },
    seed=None,
    params={"stft_nperseg": int(z["stft_nperseg"]), "stft_noverlap": int(z["stft_noverlap"]),
            "tap_spectral_flatness": tap_flat, "buzz_line_hz": buzz_line,
            "buzz_line_prom_db": buzz_prom, "db_floor": DBFLOOR,
            "right_panel": "power spectrum (buzz vs road), each rel. to own peak",
            "note": "stft_vib in cache is the comma road segment, not the buzz"},
)
