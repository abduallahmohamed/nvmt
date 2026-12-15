"""Figure: accelerometer PSD, walking (real) vs. driving (synthetic)
(fig:psd-walk-drive) -- LOAD-BEARING.

Per the Maestro/cite-verifier ruling (agent-system/memory/_shared.md,
"macdougall citation-scope fix"): the chapter cites THIS figure (not an
external paper) as the empirical evidence that pedestrian accelerometer
energy spreads into harmonics out to ~10-15 Hz. Data:
  - WALKING = REAL ULISS S1/TEST_01 (Fu 2023, Etalab Open License 2.0),
    real MTi-7 accelerometer Welch PSD, computed by coder-expert
    (`book/code/01_psd_walk_drive.py`). Cadence peak lands at 2.00 Hz;
    cumulative power reaches 97.2%/98.6% by 10/15 Hz -- i.e. only
    2.8%/1.4% of total power sits above 10/15 Hz, but that IS
    measurable, real, harmonic content (not zero) -- the claim this
    figure exists to support.
  - DRIVING = CLEARLY-LABELED SYNTHETIC/representative vehicle spectrum
    (documented vibration lines at 1.2/8/25/50/75 Hz, run through the
    identical Welch pipeline; no measured vehicle log is used).

Run:  python3 figures/01_psd_walk_drive.py
"""
import numpy as np
from plotstyle import fig, save, cache, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov

BUNDLE_NPZ = DATA / "01_psd_walk_drive.npz"
WALK_REAL_NPZ = DATA / "01_psd_walk_drive_walking_real.npz"


def compute():
    zb = np.load(BUNDLE_NPZ, allow_pickle=True)
    zw = np.load(WALK_REAL_NPZ, allow_pickle=True)
    return {
        "freq_walk_hz": zb["freq_walk_hz"], "psd_walk": zb["psd_walk"],
        "cadence_peak_hz": float(zb["cadence_peak_hz"]), "fs_walk_hz": float(zb["fs_walk_hz"]),
        "freq_drive_hz": zb["freq_drive_hz"], "psd_drive": zb["psd_drive"],
        "fs_drive_hz": float(zb["fs_drive_hz"]), "drive_lines_hz": zb["drive_lines_hz"],
        "candidate_fs_hz": float(zb["candidate_fs_hz"]), "candidate_fN_hz": float(zb["candidate_fN_hz"]),
        "walk_source": str(zb["walk_source"]), "drive_source": str(zb["drive_source"]),
        "cum_power_frac_10hz": float(zw["cum_power_frac_10hz"]),
        "cum_power_frac_15hz": float(zw["cum_power_frac_15hz"]),
        "duration_s": float(zw["duration_s"]),
        # R4.18 span. Bare `str` on purpose (require_span isinstance check).
        "span": (
            "DERIVED, TWO REAL recordings compared in one frame and never "
            "pooled: a WALKING spectrum (%s, sampled at %g Hz) and a DRIVING "
            "spectrum (%s, %g Hz). They are separate records from separate "
            "sources -- the panel exists to contrast their band occupancy, so "
            "any statistic pooling them is meaningless. The cumulative-power "
            "fractions and the %.1f s duration come from a THIRD parent, "
            "`01_psd_walk_drive_walking_real.npz`, and describe the WALKING "
            "record ONLY; they say nothing about the driving one. Candidate "
            "sample rate and its Nyquist are design constants carried through, "
            "not measurements. Bundle parent span: %s Walking parent span: %s"
            % (str(zb["walk_source"]), float(zb["fs_walk_hz"]),
               str(zb["drive_source"]), float(zb["fs_drive_hz"]),
               float(zw["duration_s"]), (str(zb["span"]) if "span" in zb.files else "parent records no span"), (str(zw["span"]) if "span" in zw.files else "parent records no span"))),
    }


d = cache("01_psd_walk_drive_fig", compute)

f, (axL, axR) = fig(1, 2, figsize=(6.8, 3.2))

MOTION_BAND_HZ = 15.0

# --- walking (real) ---
axL.loglog(d["freq_walk_hz"], d["psd_walk"], lw=1.2, color=WARM_PALETTE[0])
axL.axvspan(d["freq_walk_hz"][1], MOTION_BAND_HZ, color="0.85", alpha=0.5, lw=0)
axL.axvline(d["candidate_fN_hz"], color=WARM_PALETTE[1], lw=1.1, ls="--")
# label sits directly ABOVE the dashed Nyquist line (which is its own pointer --
# no diagonal leader), in the clear band over the well-decayed tail. White bbox
# so the dashed line + grid don't strike through the text.
axL.text(d["candidate_fN_hz"], 1.5, f"candidate $f_N={d['candidate_fN_hz']:.0f}$ Hz\n($f_s={d['candidate_fs_hz']:.0f}$ Hz)",
         fontsize=7.5, color=WARM_PALETTE[1], ha="center", va="top",
         bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
axL.axvline(d["cadence_peak_hz"], color="0.3", lw=0.8, ls=":")
axL.annotate(f"cadence {d['cadence_peak_hz']:.2f} Hz\n+ harmonics",
              xy=(d["cadence_peak_hz"], np.max(d["psd_walk"])),
              xytext=(d["cadence_peak_hz"] * 1.3, np.max(d["psd_walk"]) * 0.5),
              fontsize=7.2, arrowprops=dict(arrowstyle="-", lw=0.6))
# narrow, stacked block parked in the empty lower-left wedge (the PSD sits high
# here; the descending noisy tail only reaches the floor on the right), so it
# clears the curve while leaving the cadence peak + 2-15 Hz harmonics untouched.
axL.text(0.03, 0.035,
          "cumulative power\n"
          f"{d['cum_power_frac_10hz']*100:.1f}\\% by 10 Hz\n"
          f"{d['cum_power_frac_15hz']*100:.1f}\\% by 15 Hz\n"
          "(real harmonics to 10--15 Hz)",
          transform=axL.transAxes, fontsize=7.2, va="bottom", ha="left",
          color=NEUTRAL_GRAY,
          bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.75))
axL.set_xlabel("frequency (Hz)"); axL.set_ylabel(r"accel PSD (m$^2$/s$^4$/Hz)")
axL.text(0.03, 0.95, "(a)", transform=axL.transAxes, fontsize=9, fontweight="bold", va="top")

# --- driving (synthetic / representative) ---
axR.loglog(d["freq_drive_hz"], d["psd_drive"], lw=1.2, color=WARM_PALETTE[4])
# Freeze a data-derived vertical range before external annotation/grid layout.
# Presentation padding only; every positive PSD sample remains in view.
drive_positive = d["psd_drive"][d["psd_drive"] > 0]
axR.set_ylim(float(drive_positive.min()) / 2, float(drive_positive.max()) * 4)
axR.axvspan(d["freq_drive_hz"][1], MOTION_BAND_HZ, color="0.85", alpha=0.5, lw=0)
fN_drive = d["fs_drive_hz"] / 2
axR.axvline(fN_drive, color=WARM_PALETTE[1], lw=1.1, ls="--")
# An external annotation lane above the data leaves all high-frequency spikes
# intact. The short leader ends at the top of the 50 Hz Nyquist guide.
axR.annotate( f"$f_N={fN_drive:.0f}$ Hz\n($f_s={d['fs_drive_hz']:.0f}$ Hz)",
         xy=(fN_drive, 1.0), xycoords=axR.get_xaxis_transform(),
         xytext=(0.82, 1.11), textcoords="axes fraction",
         fontsize=7.5, color=WARM_PALETTE[1], ha="center", va="bottom",
         arrowprops=dict(arrowstyle="-", color=WARM_PALETTE[1], lw=0.6),
         annotation_clip=False)
for fl in d["drive_lines_hz"]:
    axR.axvline(fl, color="0.5", lw=0.5, ls=":")
axR.set_xlabel("frequency (Hz)"); axR.set_ylabel(r"accel PSD (m$^2$/s$^4$/Hz)")
axR.text(0.03, 0.95, "(b)", transform=axR.transAxes, fontsize=9, fontweight="bold", va="top")
axR.text(0.03, 0.035, "representative vehicle spectrum (synthetic):\ndocumented vibration lines, not measured",
          transform=axR.transAxes, fontsize=7.2, va="bottom", ha="left",
          color=NEUTRAL_GRAY,
          bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.75))

for ax in (axL, axR):
    ax.set_xlim(left=max(d["freq_walk_hz"][1] * 0.8, 0.05))

f.tight_layout()
save(f, "01_psd_walk_drive")

write_prov(
    "01_psd_walk_drive",
    script="book/figures/01_psd_walk_drive.py",
    data_source={
        "kind": "real+synthetic",
        "walking": {
            "dataset": "ULISS S1/TEST_01", "version": "Fu 2023",
            "license": "Etalab Open License 2.0", "cite_key": "fu2023uliss",
            "cached_arrays": ["book/figures/data/01_psd_walk_drive.npz",
                                "book/figures/data/01_psd_walk_drive_walking_real.npz"],
            "generator": "book/code/01_psd_walk_drive.py (Welch PSD)",
        },
        "driving": {
            "kind": "synthetic / representative", "note": d["drive_source"],
            "cached_array": "book/figures/data/01_psd_walk_drive.npz",
        },
    },
    # Walking panel is real data (no RNG). Driving panel is synthetic,
    # generated by book/code/01_psd_walk_drive.py::synthetic_vehicle_psd()
    # with its default seed=20260705 (called unmodified from main()) --
    # recorded here for the driving/synthetic panel only.
    seed=20260705,
    params={
        "cadence_peak_hz": d["cadence_peak_hz"], "candidate_fs_hz": d["candidate_fs_hz"],
        "candidate_fN_hz": d["candidate_fN_hz"], "cum_power_frac_10hz": d["cum_power_frac_10hz"],
        "cum_power_frac_15hz": d["cum_power_frac_15hz"], "drive_lines_hz": d["drive_lines_hz"].tolist(),
    },
)
