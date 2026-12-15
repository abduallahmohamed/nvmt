"""Figure: aliasing demo, 95 Hz sampled at 100 Hz folds to a 5 Hz ghost
(fig:aliasing-demo). Didactic/synthetic (injected truth is the point).

Data: cached by coder-expert (`book/code/01_aliasing_demo.py`), fixed seed
20260705, verified to 2e-13 (machine precision) that the sampled points
exactly match a 5 Hz "ghost" sinusoid. Time panel: true 95 Hz tone (fine
curve) + its samples at fs=100 Hz, connected to reveal the spurious 5 Hz
waveform. Frequency panel: true tone at 95 Hz and its aliased image at
5 Hz, with the Nyquist line at 50 Hz between them.

Run:  python3 figures/01_aliasing_demo.py
"""
import numpy as np
from plotstyle import fig, save, cache, DATA, WARM_PALETTE
from provenance import write_prov

NPZ = DATA / "01_aliasing_demo.npz"


def compute():
    z = np.load(NPZ, allow_pickle=True)
    out = {k: z[k] for k in z.files}
    # R4.18 span. This cache is a VERBATIM COPY of its parent -- every key is
    # passed through untouched -- so the population is the parent's exactly and
    # the parent's own span is quoted rather than paraphrased. Written as a bare
    # `str` (not `np.array`): a 0-d ndarray passes the npz test but fails
    # `sim.cache.require_span`'s isinstance check.
    out["span"] = (
        "DERIVED, a verbatim copy of `01_aliasing_demo.npz` with no selection, "
        "no re-binning and no clip -- this figure plots the parent's arrays as "
        "they are, and the time-domain panel merely ZOOMS the x-limit to the "
        "first 0.6 s for legibility without dropping any cached sample. Parent "
        "span: " + str(z["span"]))
    return out


d = cache("01_aliasing_demo_fig", compute)

f, (axT, axF) = fig(2, 1, figsize=(5.2, 4.4))

# --- time domain ---
t_end = 0.6  # zoom to a readable window
mT = d["t_dense_s"] <= t_end
mS = d["t_sampled_s"] <= t_end
axT.plot(d["t_dense_s"][mT], d["x_dense_truth"][mT], lw=0.8, color="0.6",
          label=f"true {d['f_true_hz']:.0f} Hz tone")
axT.plot(d["t_dense_s"][mT], d["ghost_dense"][mT], lw=1.3, ls="--", color=WARM_PALETTE[1],
          label=f"aliased {d['f_alias_hz']:.0f} Hz ghost (what the sampler sees)")
axT.plot(d["t_sampled_s"][mS], d["x_sampled"][mS], "o", ms=4.5, color=WARM_PALETTE[0],
          label=f"samples at $f_s={d['fs_hz']:.0f}$ Hz")
axT.set_xlabel("time (s)"); axT.set_ylabel("amplitude")
axT.text(0.01, 1.025, "(a)", transform=axT.transAxes, fontsize=9, fontweight="bold", va="bottom")
# Dedicated legend lane above the waveform: every crest and sample is visible.
axT.legend(loc="lower center", bbox_to_anchor=(0.5, 1.06), fontsize=6.5,
           frameon=False, borderaxespad=0)

# --- frequency domain ---
axF.semilogy(d["freq_truth_hz"], d["psd_truth"] + 1e-300, lw=0.9, color="0.6",
              label="true spectrum (dense)")
# The existing sampled PSD is defined only through its own Nyquist.
# Draw the validated producer series, not a synthetic line or guide-as-data.
mspec = d["freq_sampled_hz"] <= d["f_nyquist_hz"]
axF.semilogy(d["freq_sampled_hz"][mspec], d["psd_sampled"][mspec],
              lw=1.3, color=WARM_PALETTE[1], label="sampled spectrum")
axF.set_ylim(1e-14, 1e2)
axF.axvline(d["f_nyquist_hz"], color="0.3", lw=1.0, ls="-")
# label lifted two decades off the floor: at 1e-12 it sat ON the dense
# spectrum's floor segment (Vista 2026-08-26)
axF.annotate(f"$f_N={d['f_nyquist_hz']:.0f}$ Hz", xy=(d["f_nyquist_hz"], 1e-12), fontsize=7,
              xytext=(d["f_nyquist_hz"] + 2, 2e-10), va="center")
axF.axvline(d["f_true_hz"], color="0.4", lw=1.0, ls=":")
axF.annotate(f"dense truth PSD\n{d['f_true_hz']:.0f} Hz", xy=(d["f_true_hz"], 10),
              xytext=(d["f_true_hz"] - 22, 10), fontsize=6.5, va="center")
axF.axvline(d["f_alias_hz"], color=WARM_PALETTE[1], lw=1.2, ls="--")
axF.annotate(f"sampled PSD: aliased image\n$f_s-f={d['f_alias_hz']:.0f}$ Hz", xy=(d["f_alias_hz"], 10),
              xytext=(d["f_alias_hz"] + 4, 10), fontsize=6.5, color=WARM_PALETTE[1], va="center")
axF.set_xlim(0, d["fs_hz"])
axF.set_xlabel("frequency (Hz)"); axF.set_ylabel("PSD (log scale)")
axF.text(0.02, 1.025, "(b)", transform=axF.transAxes, fontsize=9, fontweight="bold", va="bottom")

f.tight_layout()
save(f, "01_aliasing_demo")

write_prov(
    "01_aliasing_demo",
    script="book/figures/01_aliasing_demo.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/code/01_aliasing_demo.py",
        "cached_array": "book/figures/data/01_aliasing_demo.npz",
        "note": "sampled points verified to match the signed-fold ghost waveform "
                 "to 2e-13 (machine precision); eq:alias-fold (magnitude form) unaffected",
    },
    seed=int(d["seed"]),
    params={
        "f_true_hz": float(d["f_true_hz"]), "fs_hz": float(d["fs_hz"]),
        "f_nyquist_hz": float(d["f_nyquist_hz"]), "f_alias_hz": float(d["f_alias_hz"]),
        "phase_rad": float(d["phase_rad"]),
        "sampled_spectrum_keys": ["freq_sampled_hz", "psd_sampled"],
        "sampled_spectrum_plot_interval_hz": [0.0, float(d["f_nyquist_hz"])],
    },
)
