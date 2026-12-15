"""Figure: ODR-vs-cost tradeoff sketch (fig:odr-power, OPTIONAL per brief).

Data: the DATA-VOLUME curve uses the chapter's own exact byte arithmetic
(6-axis IMU, 2 bytes/channel -- sec:imu-odr "The cost of a high ODR",
200 Hz -> 2400 B/s -> ~200 MB/day), not a fabricated number. Power/compute
are MODELED as proportional to ODR (documented assumption, no per-part
datasheet power curve was available this session) -- shown normalized, not
claimed as measured. The captured-signal/anti-alias-margin curve is a
smooth saturating model that plateaus once ODR clears ~2x the pedestrian
f_max (~15 Hz, tab:odr-selection) -- illustrative, conceptual (normalized)
axes, as the brief allows. Pedestrian/vehicle operating points match
tab:odr-selection (50-100 Hz / 100-200 Hz+).

Run:  python3 figures/01_odr_power.py
"""
import numpy as np
from plotstyle import fig, save, cache, WARM_PALETTE, WBOX
from provenance import write_prov

ODR_MIN, ODR_MAX = 25.0, 1000.0
N_CHANNELS, BYTES_PER_SAMPLE = 6, 2
F_MAX_PEDESTRIAN_HZ = 15.0  # tab:odr-selection harmonics-to-~15Hz


def compute():
    odr = np.logspace(np.log10(ODR_MIN), np.log10(ODR_MAX), 300)
    bytes_per_s = N_CHANNELS * BYTES_PER_SAMPLE * odr
    mb_per_day = bytes_per_s * 86400.0 / 1e6
    power_norm = odr / odr.max()      # modeled proportional to ODR
    compute_norm = odr / odr.max()    # modeled proportional to ODR
    margin = 1.0 - np.exp(-odr / (2 * F_MAX_PEDESTRIAN_HZ) / 1.6)
    return {
        "odr_hz": odr, "bytes_per_s": bytes_per_s, "mb_per_day": mb_per_day,
        "power_norm": power_norm, "compute_norm": compute_norm, "margin_norm": margin,
        "check_200hz_bytes_per_s": float(N_CHANNELS * BYTES_PER_SAMPLE * 200.0),
        "check_200hz_mb_per_day": float(N_CHANNELS * BYTES_PER_SAMPLE * 200.0 * 86400.0 / 1e6),
        # R4.18 span. Bare `str`: a 0-d ndarray passes the npz test but fails
        # `sim.cache.require_span`'s isinstance check (sim/cache.py:46-48).
        "span": (
            "ANALYTIC MODEL, not a measurement: no sensor, no noise model, no "
            "seed and nothing sampled. %d points log-spaced over %g to %g Hz "
            "ODR, with bandwidth fixed at %d channels x %d bytes per sample. "
            "Bytes/s and MB/day are EXACT arithmetic on those constants. Power "
            "and compute are MODELLED as proportional to ODR and are published "
            "NORMALISED to their own maximum -- they are a shape, not a watt or "
            "a cycle count, and must not be read as measured draw. The margin "
            "curve is likewise a model, saturating against a pedestrian "
            "bandwidth of %g Hz. A FAST arm cannot differ from a FULL one here "
            "because nothing is sampled."
            % (300, ODR_MIN, ODR_MAX, N_CHANNELS, BYTES_PER_SAMPLE,
               F_MAX_PEDESTRIAN_HZ)),
    }


d = cache("01_odr_power", compute)

f, ax = fig(figsize=(5.2, 3.300))
axR = ax.twinx()
axR.spines["right"].set_visible(True)   # twin axis keeps its own right spine

odr = d["odr_hz"]
ax.plot(odr, d["mb_per_day"] / d["mb_per_day"].max(), lw=1.4, color=WARM_PALETTE[1],
         label="data volume (+ power, compute: same $\\propto$ ODR shape)")
axR.plot(odr, d["margin_norm"], lw=1.6, color=WARM_PALETTE[0], label="captured-signal / anti-alias margin")

sweet_lo, sweet_hi = 2 * F_MAX_PEDESTRIAN_HZ, 100.0
ax.axvspan(sweet_lo, sweet_hi, color=WARM_PALETTE[2], alpha=0.15, lw=0)
# Zone labels occupy the open strip between the cost and margin traces.
# No backing patch: the cost curve remains visible through the whole zone.
ax.text(np.sqrt(sweet_lo * sweet_hi), 0.24, "sweet\nspot", fontsize=7, ha="center",
        va="bottom", color=WARM_PALETTE[2], zorder=6)

for lo, hi, label, y in [(50, 100, "pedestrian", 0.90), (100, 200, "vehicle", 0.70)]:
    ax.axvspan(lo, hi, color="0.5", alpha=0.12, lw=0)
    ax.text(np.sqrt(lo * hi), y, label, fontsize=6.5, ha="center", color="0.35",
            zorder=6)

ax.grid(False)
axR.grid(False)
ax.set_xscale("log")
ax.set_xlabel("ODR $f_s$ (Hz, log scale)")
ax.set_ylabel("cost (data volume, power, compute)\nnormalized", color=WARM_PALETTE[1], fontsize=8)
axR.set_ylabel("captured-signal margin\n(normalized)", color=WARM_PALETTE[0], fontsize=8)
ax.tick_params(axis="y", colors=WARM_PALETTE[1]); axR.tick_params(axis="y", colors=WARM_PALETTE[0])
lines1, labels1 = ax.get_legend_handles_labels()
lines2, labels2 = axR.get_legend_handles_labels()
ax.legend(lines1 + lines2, labels1 + labels2, loc="lower left", bbox_to_anchor=(0, 1.03), fontsize=6.3)

save(f, "01_odr_power")

write_prov(
    "01_odr_power",
    script="book/figures/01_odr_power.py",
    data_source={
        "kind": "synthetic/modeled",
        "note": "data-volume curve = chapter's own exact byte arithmetic "
                 "(6ch x 2B x ODR); power/compute modeled proportional to ODR "
                 "(no datasheet power curve available); anti-alias margin is a "
                 "smooth saturating model referenced to 2x the pedestrian f_max "
                 "(~15 Hz, tab:odr-selection) -- conceptual/normalized axes.",
    },
    seed=None,
    params={
        "odr_range_hz": [ODR_MIN, ODR_MAX], "f_max_pedestrian_hz": F_MAX_PEDESTRIAN_HZ,
        "check_200hz_bytes_per_s": d["check_200hz_bytes_per_s"],
        "check_200hz_mb_per_day": d["check_200hz_mb_per_day"],
    },
)
