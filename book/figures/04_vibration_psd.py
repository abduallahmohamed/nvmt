"""Figure: locating and suppressing a vibration line (fig:sc-vibration-psd),
sec:sc-vibration.

VISUALIZE-ONLY. Reads Cody's committed cache `04_vibration_psd.npz` (a REAL
comma2k19 vehicle segment): the power spectral density of a vibration-corrupted
inertial segment before and after a notch. No numbers computed here.

One panel, log-y PSD vs frequency. The motor/road energy sits as an identifiable
LINE against the broadband motion floor; a notch removes the in-band line and
leaves the motion. The line frequency and the real suppression (dB) are marked,
and the low-frequency motion band is shaded to show it is preserved.

Run:  python3 figures/04_vibration_psd.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "04_vibration_psd"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
freq = z["freq_hz"]
before, after = z["psd_before"], z["psd_after"]
f0 = float(z["notch_f0_hz"])
red_db = float(z["line_reduction_db"])

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]
MOTION_BAND = 5.0        # the low-frequency motion band (Hz)

f, ax = plt.subplots(figsize=(5.6, 3.1))

ax.axvspan(0, MOTION_BAND, color=TEAL, alpha=0.08, lw=0)
ax.text(MOTION_BAND * 0.5, 1.045, "motion\nband", ha="center", va="center",
        fontsize=7.5, color=TEAL, transform=ax.get_xaxis_transform())

ax.semilogy(freq, before, color=CORAL, lw=1.3, label="raw (vibration-corrupted)")
ax.semilogy(freq, after, color=TEAL, lw=1.2, label="after notch")

# mark the vibration line
ax.axvline(f0, color=NEUTRAL_GRAY, ls=":", lw=1.0)
i0 = int(np.argmin(np.abs(freq - f0)))
ax.annotate((r"vibration line %.1f\,Hz" % f0) + "\n" + (r"suppressed %.1f\,dB" % red_db),
            xy=(f0, before[i0]), xytext=(f0 + 6, before[i0] * 1.7),
            fontsize=8, color=INK, ha="left", va="center",
            arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.8))

ax.set_xlabel("frequency (Hz)")
ax.set_ylabel(r"acceleration PSD (m$^2$/s$^4$/Hz)")
ax.set_xlim(0, freq.max())
ax.set_ylim(top=before.max() * 4)          # headroom for the top annotation
ax.legend(loc="lower right", bbox_to_anchor=(1, 1.03), fontsize=8, frameon=False, ncol=2)
for s in ("right", "top"):
    ax.spines[s].set_visible(False)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "comma2k19 (MIT) vehicle segment %s; conditioning module" % str(z["segment"]),
        "version": "coder-expert 04_vibration_psd.py / nvmt conditioning",
        "license": "MIT (comma2k19); nvmt code MIT",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "PSD of a REAL vibration-corrupted vehicle inertial segment before "
                "and after a notch at %.1f Hz (the motor/road line), suppressed "
                "%.1f dB; the low-frequency motion band (<%.0f Hz) is preserved. "
                "Broadband floor unchanged. VISUALIZE-only from Cody's cache. -> "
                "imu-mems (Ivy) sign-off." % (f0, red_db, MOTION_BAND),
    },
    seed=None,
    params={"notch_f0_hz": f0, "line_reduction_db": red_db, "fs_hz": float(z["fs_hz"]),
            "accel_std_before": float(z["accel_std_before"]), "accel_std_after": float(z["accel_std_after"])},
)
