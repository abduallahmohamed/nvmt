"""Figure: detecting and repairing a tap (fig:sc-transients), sec:sc-transients.

VISUALIZE-ONLY. Reads Cody's committed cache `04_transients.npz` (a REAL BROAD
tapping trial): a tap-corrupted inertial trace, the Hampel-detected impulse
windows, and the repaired signal. No numbers computed here.

One panel on the most-tapped accelerometer axis: the raw trace with its impulse
spikes, the shaded detected-impulse windows, and the repaired trace overlaid. A
separate zoom panel over one impulse shows the key claim -- the spike is removed while the
surrounding motion is left untouched. The flagged-impulse count (real) is
annotated.

Run:  python3 figures/04_transients.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "04_transients"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
t = z["t_s"]
ax = int(np.argmax(np.ptp(z["accel_raw"], 0)))          # most-tapped axis
raw = z["accel_raw"][:, ax]
rep = z["accel_repaired"][:, ax]
mask = z["impulse_mask"]
n_imp = int(z["n_impulse_total"])
frac = float(z["impulse_frac_pct"])
amax = float(z["accel_max_raw_ms2"])

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

f, (axm, axi) = plt.subplots(2, 1, figsize=(5.6, 4.8), gridspec_kw=dict(hspace=0.85, height_ratios=[1.3, 1]))

# shaded detected-impulse windows (draw once, from the mask runs). `mask` is
# `impulse_mask` -- the UNION flag across accel+gyro, any axis, movement-gated
# (RW2-R12, Fig's call, 2026-09-22): no per-axis-only mask is cached, and
# deriving one here would mean re-deriving a physics flag rather than reading
# it, so the shading stays ANY-AXIS. The caption must say "flags from any
# axis" to match -- a window can shade here with no visible change on the
# plotted axis because the flag fired on a different axis or sensor.
def runs(m):
    idx = np.where(np.diff(np.r_[0, m.astype(int), 0]))[0]
    return list(zip(idx[::2], idx[1::2]))
for a, b in runs(mask):
    axm.axvspan(t[a], t[min(b, len(t) - 1)], color=AMBER, alpha=0.18, lw=0)

axm.plot(t, raw, color=CORAL, lw=0.9, alpha=0.85, label="raw (tapped)")
axm.plot(t, rep, color=TEAL, lw=1.0, label="repaired (Hampel)")
axm.set_xlabel("time (s)")
axm.set_ylabel(r"(a) accelerometer, axis %s (m/s$^2$)" % "xyz"[ax])
axm.set_xlim(t[0], t[-1])
axm.legend(loc="lower right", bbox_to_anchor=(1, 1.03), ncol=2, fontsize=8, frameon=False)
# moved INSIDE the axes, top-left empty corner (Vista FIX 2026-09-22: was
# floating below the axes in the inter-panel gap, beside the xlabel)
axm.annotate(r"%d samples flagged (%.1f\%%);" "\n" r"peak %.0f m/s$^2$ (norm) removed" % (n_imp, frac, amax),
             xy=(0.02, 0.95), xycoords="axes fraction", ha="left", va="top",
             fontsize=8, color=INK)
for s in ("right", "top"):
    axm.spines[s].set_visible(False)

# separate zoom panel over the largest impulse: sharp spike removed, real signal kept
ic = int(np.argmax(np.abs(raw)))
w = 26
lo, hi = max(0, ic - w), min(len(t), ic + w)

for a, b in runs(mask):
    axi.axvspan(t[a], t[min(b, len(t) - 1)], color=AMBER, alpha=0.18, lw=0)
axi.plot(t[lo:hi], raw[lo:hi], color=CORAL, lw=1.0)
axi.plot(t[lo:hi], rep[lo:hi], color=TEAL, lw=1.3)
axi.set_xlim(t[lo], t[hi - 1])
mraw = raw[lo:hi]
# zoom to the RAW extremes (Vista FIX 2026-09-22: was the repaired-only scale,
# which clipped the removed spike at the panel edge -- "sharp spike removed"
# was unverifiable because the spike itself was cropped off).
axi.set_ylim(mraw.min() - 6, mraw.max() + 6)
axi.minorticks_off()   # even grid weights (Vista FIX 2026-09-22: minor
                        # gridlines doubled up with major at a few ticks)
axi.tick_params(labelsize=6.2)
axi.text(0.5, 1.04, r"one tap (zoom): sharp spike removed", transform=axi.transAxes,
         ha="center", va="bottom", fontsize=6.8, color=NEUTRAL_GRAY)
axi.set_xlabel("time (s)")
axi.set_ylabel(r"(b) accelerometer, axis %s (m/s$^2$)" % "xyz"[ax])

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD (Laidig 2021) real tapping trial %s; conditioning module" % str(z["trial"]),
        "version": "coder-expert 04_transients.py / nvmt conditioning",
        "license": "CC-BY-4.0 (BROAD data); nvmt code MIT",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "Hampel detect-and-repair on a REAL tap-corrupted accelerometer axis "
                "(axis %s, most tapped). Raw spikes to %.0f m/s^2 (norm, whole gated "
                "trial); %d samples flagged (%.1f%%) and repaired; shaded windows = "
                "detected impulses; "
                "separate zoom panel shows the spike removed while the surrounding motion is "
                "left untouched. VISUALIZE-only from Cody's cache. -> imu-mems (Ivy) "
                "sign-off." % ("xyz"[ax], amax, n_imp, frac),
    },
    seed=None,
    params={"axis": "xyz"[ax], "n_impulse": n_imp, "impulse_frac_pct": frac,
            "accel_max_raw_ms2": amax, "fs_hz": float(z["fs_hz"])},
)
