"""Figure: flagship log-log Allan-deviation diagnostic (fig:allan-deviation).

Data: REAL PRIMARY = TUM VI `imu-static` (Schubert et al. 2018, CC BY 4.0),
57.2h stationary log, gyro axis 0 -- shows all three Allan-curve regions
cleanly across its full ~14-hour tau range (this is what the task/Maestro
dispatch asks the flagship to be built from). SYNTHETIC overlay = our own
generator with EXACTLY documented injected {white noise, bias instability}
params + fixed seed (book/code/01_noise_budget.py, seed 20260705) -- its
6-hour run does not reach a visible +1/2 (RRW) region (see the NaN
`gyro_RRW_deg_h_sqrth_axis0` in its cache; DOCUMENTED, not hidden), so it is
shown only over the range where it is informative, as a "verifiable read-off"
cross-check against the real curve's white-noise/floor shape.

Reuses `sim.allan.fit_allan_slopes` (the EXACT function that already produced
the cached ARW/BI/RRW numbers) to re-derive the floor tau / tau=1s read-off
for plotting annotations -- cheap, deterministic, not a re-simulation.

Run:  python3 figures/01_allan_deviation.py
"""
import numpy as np
from plotstyle import fig, save, cache, DATA
from provenance import write_prov
from sim import units
from sim.allan import fit_allan_slopes

REAL_NPZ = DATA / "01_noise_budget_tumvi_real.npz"
SYN_NPZ = DATA / "01_noise_budget_synthetic.npz"


def compute():
    zr = np.load(REAL_NPZ, allow_pickle=True)
    zs = np.load(SYN_NPZ, allow_pickle=True)

    tau_r, sig_r = zr["gyro_tau_axis0"], zr["gyro_sigmaA_axis0"]  # rad/s (SI)
    tau_s, sig_s = zs["gyro_tau_axis0"], zs["gyro_sigmaA_axis0"]

    fit_r = fit_allan_slopes(tau_r, sig_r)
    fit_s = fit_allan_slopes(tau_s, sig_s)

    return {
        "tau_real_s": tau_r, "sigmaA_real_degh": units.radps_to_dph(sig_r),
        "tau_syn_s": tau_s, "sigmaA_syn_degh": units.radps_to_dph(sig_s),
        "real_ARW_deg_sqrth": float(zr["gyro_ARW_deg_sqrth_axis0"]),
        "real_BI_deg_h": float(zr["gyro_BI_deg_h_axis0"]),
        "real_RRW_deg_h_sqrth": float(zr["gyro_RRW_deg_h_sqrth_axis0"]),
        "syn_ARW_deg_sqrth": float(zs["gyro_ARW_deg_sqrth_axis0"]),
        "syn_BI_deg_h": float(zs["gyro_BI_deg_h_axis0"]),
        "tau_floor_real_s": fit_r["tau_floor_s"],
        "sigmaA_floor_real_degh": units.radps_to_dph(fit_r["bias_instability_floor"]),
        "tau_floor_syn_s": fit_s["tau_floor_s"],
        "sigmaA_floor_syn_degh": units.radps_to_dph(fit_s["bias_instability_floor"]),
        "real_hours": float(zr["hours"]), "real_fs_hz": float(zr["fs_hz"]),
        "syn_duration_s": float(zs["duration_s"]), "syn_fs_hz": float(zs["fs_hz"]),
        "syn_seed": int(zs["seed"]),
        # R4.18 span. WRITTEN, not generated, and every number in it is READ
        # from the parent caches so the sentence cannot drift from the data it
        # describes. Bare `str` on purpose: `np.array("...")` is a 0-d ndarray,
        # which the npz test accepts but `sim.cache.require_span` rejects
        # (isinstance check, sim/cache.py:46-48) -- a str satisfies both gates.
        "span": (
            "Allan deviation of ONE gyro axis, axis 0 (x), on two populations "
            "that are plotted together and must not be pooled. REAL: the TUM VI "
            "`imu-static` record, %.1f h at %g Hz (~%.1f M samples), the whole "
            "record rather than a clip, and axis 0 alone -- no axis is averaged "
            "in and no other axis appears. SYNTHETIC cross-check: a single "
            "injected-truth run of %.0f s at %g Hz, seed %d, same axis, present "
            "only to show the estimator recovers a known answer. Sample counts "
            "are what distinguish a FULL run from a NVMT_FAST smoke artifact "
            "here; a smoke run is orders of magnitude shorter and its tau axis "
            "stops far earlier."
            % (float(zr["hours"]), float(zr["fs_hz"]),
               float(zr["hours"]) * 3600.0 * float(zr["fs_hz"]) / 1e6,
               float(zs["duration_s"]), float(zs["fs_hz"]), int(zs["seed"]))),
    }


d = dict(np.load(DATA / "01_allan_deviation.npz", allow_pickle=True))

# Layout: upper annotation band, three readouts; trace axes below it.
f, ax = fig(figsize=(5.0, 3.8))
f.subplots_adjust(left=0.13, right=0.98, bottom=0.14, top=0.64)

# real TUM VI curve — the flagship trace
ax.loglog(d["tau_real_s"], d["sigmaA_real_degh"], lw=1.8,
          label=r"real: TUM VI \texttt{imu-static}, gyro $x$ (57\,h)")
# synthetic overlay — clipped to the region it actually informs (pre-floor)
mask_syn = d["tau_syn_s"] <= d["tau_floor_syn_s"] * 6
ax.loglog(d["tau_syn_s"][mask_syn], d["sigmaA_syn_degh"][mask_syn], lw=1.4, ls="--",
          label="synthetic: injected-truth cross-check (seed 20260705)")

# --- slope guide lines, anchored to the real curve ---
tau_r, sig_r = d["tau_real_s"], d["sigmaA_real_degh"]
i1 = int(np.argmin(np.abs(tau_r - 1.0)))
tau1, sig1 = tau_r[i1], sig_r[i1]
tau_floor, sig_floor = d["tau_floor_real_s"], d["sigmaA_floor_real_degh"]
tau_end, sig_end = tau_r[-1], sig_r[-1]

t_arw = np.array([tau_r[0], tau_floor])
ax.loglog(t_arw, sig1 * (t_arw / tau1) ** (-0.5), color="0.35", lw=1.0, ls=":")
t_bi = np.array([tau_floor / 3, tau_floor * 3])
ax.loglog(t_bi, np.full(2, sig_floor), color="0.35", lw=1.0, ls=":")
t_rrw = np.array([tau_floor, tau_end])
ax.loglog(t_rrw, sig_end * (t_rrw / tau_end) ** 0.5, color="0.35", lw=1.0, ls=":")

# region shading
ax.axvspan(tau_r[0], tau_floor, color="0.85", alpha=0.35, lw=0)
ax.axvspan(tau_floor, tau_end, color="0.6", alpha=0.15, lw=0)

# Read-off markers retain the source values. Labels live outside the axes,
# separated into three columns with leaders to the measured read-off marks.
ax.plot([tau1], [sig1], "o", color="black", ms=4, zorder=5)
ax.plot([tau_floor], [sig_floor], "s", color="black", ms=4, zorder=5)
notes = [
    ((tau1, sig1), (0.02, 1.16),
     f"ARW: slope $-\\tfrac12$\n$\\tau=1$ s: {d['real_ARW_deg_sqrth']:.2f}$^\\circ/\\sqrt{{h}}$"),
    ((tau_floor, sig_floor), (0.43, 1.16),
     f"bias instability\nslope 0: {d['real_BI_deg_h']:.1f}$^\\circ$/h"),
    ((tau_end, sig_end), (0.78, 1.16),
     f"RRW: slope $+\\tfrac12$\n{d['real_RRW_deg_h_sqrth']:.1f}$^\\circ$/h/$\\sqrt{{h}}$")]
for target, anchor, label in notes:
    ax.annotate(label, xy=target, xytext=anchor, textcoords="axes fraction",
                fontsize=7, ha="left", va="bottom", annotation_clip=False,
                arrowprops=dict(arrowstyle="-", lw=0.6, color="0.35", shrinkA=4, shrinkB=4))
ax.grid(False)

ax.set_xlabel(r"averaging time $\tau$ (s)")
ax.set_ylabel(r"Allan deviation $\sigma_A(\tau)$ ($^\circ$/h)")
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.43), fontsize=7.2, borderaxespad=0)
save(f, "01_allan_deviation")

write_prov(
    "01_allan_deviation",
    script="book/figures/01_allan_deviation.py",
    data_source={
        "kind": "real+synthetic",
        "real": {
            "dataset": "TUM VI imu-static", "version": "Schubert et al. 2018, IROS",
            "license": "CC BY 4.0", "cite_key": "schubert2018tumvi",
            "cached_array": "book/figures/data/01_noise_budget_tumvi_real.npz",
            "generator": "book/code/01_noise_budget.py (via book/code/sim/loaders/tumvi.py)",
        },
        "synthetic": {
            "generator": "book/code/sim/scenarios.static_log + book/code/01_noise_budget.py",
            "config": "book/code/sim/configs/noise_budget.yaml",
            "cached_array": "book/figures/data/01_noise_budget_synthetic.npz",
        },
    },
    seed=d["syn_seed"],
    params={
        "axis": "gyro x (axis0)",
        "real_hours": d["real_hours"], "real_fs_hz": d["real_fs_hz"],
        "syn_duration_s": d["syn_duration_s"], "syn_fs_hz": d["syn_fs_hz"],
        "real_ARW_deg_sqrth": d["real_ARW_deg_sqrth"], "real_BI_deg_h": d["real_BI_deg_h"],
        "real_RRW_deg_h_sqrth": d["real_RRW_deg_h_sqrth"],
        "syn_ARW_deg_sqrth": d["syn_ARW_deg_sqrth"], "syn_BI_deg_h": d["syn_BI_deg_h"],
    },
)
