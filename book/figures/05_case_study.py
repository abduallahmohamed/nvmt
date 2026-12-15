"""Figure: the GNSS conditioning module across environments
(fig:gnss-case-study), sec:gnss-case-study. The chapter's worked-example figure.

VISUALIZE-ONLY. Reads Cody's committed cache `05_case_study.npz`, DISCLOSED-
SYNTHETIC (the per-satellite simulator with injected truth). This remains a
controlled synthetic experiment by design, with disclosure in-figure. No real
corpus is read and no credential-blocked replacement is claimed.

(a) The per-environment horizontal-error distribution (raw), on a log axis: open
    sky is tight, and the error explodes at every percentile as the environment
    closes in through suburb to canyon.
(b) Raw versus retained conditioned summaries (dot P50, bar to P90,
    tick maximum). Raw uses all epochs; conditioned uses only finite,
    positive-trust survivors. Lower conditioned P50/P90 do not establish
    paired gains or separate re-solving from selection. The open-sky
    conditioned maximum is higher. Counts/fractions come from the source
    cache; do not infer the retained count from a potentially decimated CDF.

Run:  python3 figures/05_case_study.py
"""
import hashlib
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "05_case_study"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

ENVS = [("open_sky", "open sky", TEAL),
        ("suburban", "suburban", AMBER),
        ("urban_canyon", "urban canyon", CORAL)]

f, (axD, axL) = plt.subplots(1, 2, figsize=(6.466, 3.200),
                             gridspec_kw={"width_ratios": [1.0, 1.15], "wspace": 0.30})

# ============ (a) per-environment raw error CDFs (log-x) ============
for key, lab, col in ENVS:
    e = np.sort(z[f"{key}_raw_err"])
    cdf = np.arange(1, len(e) + 1) / len(e)
    axD.plot(e, cdf, color=col, lw=1.8, label=lab)
axD.set_xscale("log")
axD.set_xlim(1, 1500)
axD.set_ylim(0, 1.02)
axD.set_xlabel("horizontal position error (m)")
axD.set_ylabel("cumulative fraction")
axD.legend(loc="lower left", bbox_to_anchor=(0, 1.15), fontsize=7.5, frameon=False,
           title="raw, by environment", title_fontsize=7.5, ncol=3, columnspacing=1.0)
axD.set_title(r"\textbf{(a)} the environment worsens", fontsize=9, loc="left")
for s in ("right", "top"):
    axD.spines[s].set_visible(False)

# ============ (b) raw vs conditioned ladder per environment (log-x) ============
dy = 0.18
yt, ytl = [], []
urban_cond_p50 = None
n_epoch = int(z["n_epoch"])
retained = {key: int(round(n_epoch * (1.0 - float(z[f"{key}_flagged_frac"]))))
            for key, _, _ in ENVS}
for i, (key, lab, _) in enumerate(ENVS):
    y = (len(ENVS) - 1 - i)          # open sky at top
    raw = z[f"{key}_raw_p50p90max"]
    cond = z[f"{key}_cond_p50p90max"]
    flagged = float(z[f"{key}_flagged_frac"]) * 100
    for arr, col, yy in [(raw, CORAL, y + dy), (cond, TEAL, y - dy)]:
        p50, p90, mx = float(arr[0]), float(arr[1]), float(arr[2])
        axL.plot([p50, p90], [yy, yy], color=col, lw=5, solid_capstyle="round", alpha=0.85)
        axL.plot([mx, mx], [yy - 0.12, yy + 0.12], color=col, lw=1.8)          # worst tick
        axL.plot([p50], [yy], "o", color=col, ms=6.5, mec=INK, mew=0.5, zorder=5)
    yt.append(y)
    ytl.append("%s\n(%d/%d kept)" % (lab, retained[key], n_epoch))
    if key == "urban_canyon":
        urban_cond_p50 = float(cond[0])

axL.plot([], [], color=CORAL, lw=5, solid_capstyle="round", label="raw")
axL.plot([], [], color=TEAL, lw=5, solid_capstyle="round", label="conditioned")
axL.legend(loc="upper right", fontsize=7.5, frameon=True, framealpha=0.9, handlelength=1.3,
           edgecolor="none", facecolor="white")

# honest canyon caveat, in the clear bottom-left
axL.annotate(("canyon: %d/%d retained (%.0f\\%%)\nselected fixes,\nnot the raw population")
             % (retained["urban_canyon"], n_epoch, 100*(1-float(z["urban_canyon_flagged_frac"]))),
             xy=(urban_cond_p50, -dy), xytext=(0.02, -0.30), textcoords="axes fraction", fontsize=6.7, color=CORAL,
             ha="left", va="top")

axL.set_xscale("log")
axL.set_xlim(1, 2600)
axL.set_ylim(-0.68, 2.8)
axL.set_yticks(yt)
axL.set_yticklabels(ytl, fontsize=7.5)
axL.tick_params(axis="y", length=0)
axL.set_xlabel("horizontal position error (m)")
axL.set_title(r"\textbf{(b)} conditioning off vs on \textnormal{\footnotesize (dot P50, bar P90, tick worst)}",
              fontsize=8.5, loc="left")
# The bars compare different populations. The maximum tick explicitly preserves
# the open-sky regression; selection and re-solving are not separable here.
for s in ("right", "top"):
    axL.spines[s].set_visible(False)

# synthetic disclosure -- legible, in panel (b)'s clear upper-left corner
axL.text(1.15, 2.78, "disclosed-synthetic:\nsimulator, injected truth",
         ha="left", va="top", fontsize=6.7, color=NEUTRAL_GRAY, style="italic")

f.set_size_inches(6.466,3.8)
f.subplots_adjust(top=.72,bottom=.28)
save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "05_case_study.npz").read_bytes()).hexdigest(),
        "kind": "synthetic",
        "dataset": "DISCLOSED-SYNTHETIC per-satellite GNSS simulator (injected truth), 3 environments; synthetic experiment retained by design",
        "version": "coder-expert 05_case_study.py / nvmt GNSS conditioning",
        "license": "nvmt code MIT (synthetic)",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "SYNTHETIC (disclosed in-figure + caption). Raw CDFs worsen across "
                "environments. Raw P50/P90/max cover all epochs; conditioned "
                "summaries cover only finite positive-trust survivors. Lower "
                "selected P50/P90 do not measure a paired gain or isolate "
                "re-solving from selection. The open-sky maximum increases. "
                "Retained counts/fractions and all percentiles are carried in "
                "params directly from the producer's population metadata. "
                "Nova adjudication, 2026-09-12: canyon retains 9%, not 10%. "
                "No real-data replacement or authentication blockage is claimed.",
    },
    seed=None,
    params={e[0]: {"raw_p50p90max": z[f"{e[0]}_raw_p50p90max"].tolist(),
                   "cond_p50p90max": z[f"{e[0]}_cond_p50p90max"].tolist(),
                   "flagged_frac": float(z[f"{e[0]}_flagged_frac"]),
                   "raw_count": n_epoch, "retained_count": retained[e[0]]} for e in ENVS},
)
