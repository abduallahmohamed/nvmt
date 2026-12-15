"""Figure: where the precision goes (fig:ot-frames), sec:ot-frames.

VISUALIZE-ONLY. Reads Cody's committed cache `06_frames_precision.npz`. Two
panels:

(a) the two fusion-frame pipelines. Fusing in an Earth-centered frame carries no
    tangent-plane approximation; anchoring a local tangent (NED) frame and
    reconstructing geodetic output adds a tangent approximation AND exposes the
    storage precision.
(b) reconstruction error vs distance from the anchor (log-log), the quantified
    core (Tracer signs this off): SINGLE-precision storage sits on a flat
    ~0.2 m floor regardless of distance -- a pure data-type artifact; DOUBLE
    precision has no such floor (round-trip ~1e-9 m); the only error that then
    rises is the flat-tangent Earth-curvature term, which overtakes the float32
    floor by ~1.4 km and becomes significant over tens of km (per CH6-R3: use
    float64 + re-anchor; local-frame fusion is not inherently lossy).

No numbers computed here; every value comes from the cache.

Run:  python3 figures/06_frames_precision.py
"""
import hashlib
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

NAME = "06_frames_precision"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
d = z["distance_m"]
f32, f64, cv = z["err_float32_m"], z["err_float64_m"], z["err_curvature_m"]
f32_floor = float(np.mean(f32))
cross = float(np.exp(np.interp(np.log(f32_floor), np.log(cv), np.log(d))))  # log-log: curvature is a power law

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

f, (axS, axP) = plt.subplots(1, 2, figsize=(6.6, 3.2),
                             gridspec_kw={"width_ratios": [0.95, 1.15], "wspace": 0.26})

# ================= (a) the two pipelines =================
axS.set_xlim(0, 10); axS.set_ylim(0, 10); axS.axis("off")

def box(ax, x, y, w, h, text, fc, ec):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                 boxstyle="round,pad=0.02,rounding_size=0.12",
                 fc=fc, ec=ec, lw=1.0, mutation_aspect=0.9))
    ax.text(x, y, text, ha="center", va="center", fontsize=7.7, color=INK)

def arrow(ax, x0, x1, y):
    ax.annotate("", xy=(x1, y), xytext=(x0, y),
                arrowprops=dict(arrowstyle="-|>", color=NEUTRAL_GRAY, lw=1.0))

xs = [1.45, 3.9, 6.35, 8.85]
BW = 2.05     # box width (widened so "reconstruct geodetic" fits inside the border)
# row A: fuse in ECEF (the clean path)
axS.text(0.25, 8.7, r"\textbf{Fuse in Earth-centered frame}", fontsize=7.7, color=TEAL, ha="left")
axS.text(0.25, 7.95, r"no tangent approximation", fontsize=7.7, color=NEUTRAL_GRAY, ha="left")
for x, t in zip(xs, ["geodetic", "ECEF", "fuse", "geodetic\nout"]):
    box(axS, x, 6.6, BW, 1.05, t, "white", TEAL)
for a, b in zip(xs[:-1], xs[1:]):
    arrow(axS, a + BW / 2, b - BW / 2, 6.6)

# row B: anchor local NED + reconstruct (the path with two traps)
axS.text(0.25, 4.35, r"\textbf{Anchor local tangent \& reconstruct}", fontsize=7.7, color=AMBER, ha="left")
axS.text(0.25, 3.6, r"tangent approx.\ $+$ storage precision", fontsize=7.7, color=NEUTRAL_GRAY, ha="left")
for x, t in zip(xs, ["geodetic", "NED\nanchor", "fuse", "rebuild\ngeodetic"]):
    box(axS, x, 2.2, BW, 1.05, t, "white", AMBER)
for a, b in zip(xs[:-1], xs[1:]):
    arrow(axS, a + BW / 2, b - BW / 2, 2.2)
axS.set_title(r"\textbf{(a)} two fusion frames", fontsize=9.0, loc="left")

# ================= (b) reconstruction error vs distance =================
# directly labelled (no legend): each curve carries a colour-matched annotation
axP.loglog(d, f32, "o-", color=CORAL, lw=1.7, ms=4)
axP.loglog(d, cv, "s-", color=AMBER, lw=1.7, ms=4)
axP.loglog(d, f64, "^-", color=TEAL, lw=1.5, ms=4)

axP.axvline(cross, color=NEUTRAL_GRAY, ls=":", lw=0.9)
axP.annotate(r"curvature overtakes the" "\n" r"float32 floor ($\approx\!%.1f$\,km)" % (cross / 1000),
             xy=(cross, f32_floor), xytext=(cross * 1.4, 2e-5),
             fontsize=7.7, color=NEUTRAL_GRAY, ha="left", va="center",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.7))
axP.text(1.3, f32_floor * 2.4, (r"\textbf{single precision} floor $\approx\!%.1f$\,m" % f32_floor)
         + "\n" + r"(data-type artifact, any distance)", fontsize=7.7, color=CORAL,
         ha="left", va="bottom")
axP.text(1.3e3, 230, r"\textbf{tangent curvature}:" "\n" r"significant over tens of km",
         fontsize=7.7, color=AMBER, ha="left", va="center")
axP.text(1.3, 4e-9, r"\textbf{double precision}: round-trip negligible", fontsize=7.7,
         color=TEAL, ha="left", va="bottom")

axP.set_xlabel("distance from anchor (m)")
axP.set_ylabel("reconstruction error (m)")
axP.set_ylim(1e-10, 3e3)
axP.set_title(r"\textbf{(b)} where the precision goes", fontsize=9.0, loc="left")
# MAJOR grid only: on a log-log panel spanning 13 decades of y, which="both"
# draws ~40 minor lines -- the densest grid left in the book, a picket fence
# (Vista 2026-08-26). Decade lines are the reference a log axis needs.
axP.grid(True, which="major", alpha=0.25)
for s in ("right", "top"):
    axP.spines[s].set_visible(False)


for artist in list(axP.texts):
    artist.remove()
f.set_size_inches(6.6,4.15)
f.subplots_adjust(left=.02,right=.985,top=.87,bottom=.32,wspace=.38)
axP.grid(False)
notes=[(CORAL,r'single precision: $\approx %.1f$ m floor (any distance)'%f32_floor),
       (AMBER,'tangent curvature: significant over tens of km'),
       (TEAL,'double precision: round-trip negligible'),
       (NEUTRAL_GRAY,r'curvature overtakes float32 at $\approx %.1f$ km'%(cross/1000))]
for i,(color,label) in enumerate(notes):
    f.text(.50,.21-i*.046,label,fontsize=7.7,color=color,ha='center',va='top')


save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "06_frames_precision.npz").read_bytes()).hexdigest(),
        "kind": "computed",
        "dataset": "numerical precision/curvature study (geodetic<->NED reconstruction), sim frame utilities",
        "version": "coder-expert 06_ot_figures.py",
        "license": "nvmt code MIT",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "(a) two fusion-frame pipelines: ECEF (no tangent approx) vs "
                "anchored-NED+reconstruct (tangent approx + storage precision). "
                "(b) reconstruction error vs distance (log-log): single-precision "
                "storage = flat ~%.2f m floor (data-type artifact, distance-"
                "independent); double-precision round-trip negligible (~1e-9 m); the "
                "flat-tangent curvature term rises with distance, overtaking the "
                "float32 floor by ~%.1f km and reaching %.0f m at 100 km "
                "(significant over tens of km). CH6-R3: use float64 + re-anchor; "
                "local-frame fusion is NOT inherently lossy. VISUALIZE-only from the "
                "cache. -> motion-tracking (Tracer) sign-off."
                % (f32_floor, cross / 1000, cv.max()),
    },
    seed=None,
    params={"f32_floor_m": f32_floor, "curvature_max_m": float(cv.max()),
            "crossover_km": cross / 1000, "f64_max_m": float(f64.max())},
)
