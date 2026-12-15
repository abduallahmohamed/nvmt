"""Figure: reading the magnetometer under rotation -- components trade, the
magnitude holds (fig:mag-signals).

ONE shared time axis, two 8-s segments of a controlled single-axis turn of a
clean magnetometer whose tip traces Earth's fixed field vector in the body frame:
 SEG 1 -- full 360 deg YAW about +z. The z (Down) component sits FLAT at B_V
     (~49 uT, on the rotation axis); the x,y components swing as a cos/-sin pair
     of amplitude B_H (~19 uT), a quarter turn apart.
 SEG 2 -- full 360 deg ROLL about +x. Now the x (North) component sits FLAT at
     B_H (~19 uT, on the rotation axis); y,z swing as a sin/cos pair of the
     larger amplitude B_V (~49 uT).
Overlaid through BOTH segments, the field magnitude ||m|| stays FLAT at F
(~52.6 uT) -- the rotation invariant behind the WMM norm check (sec:mag-manual-cal).
The takeaway: one component holds on the rotation axis, the other two trade,
and ||m|| never moves.

SYNTHETIC / didactic: a clean WMM Seattle Earth-field vector rotated through the
two turns per the _shared.md per-axis convention, plus a small MEMS-class noise
floor (ULISS mag is native non-uT, so there is no real trace). Caption +
provenance disclose. Data are READ from coder-expert's cached array; nothing is
recomputed here.

Data: `book/figures/data/01_mag_signals.npz` (book/code/01_mag_signals.py,
seed 20260707): F/B_H/B_V read LIVE from pygeomag WMM2025 (Seattle, 2026-07-07);
noise 0.20 uT/axis. Keys: t, mag_meas_uT (n,3), norm_meas_uT, mag_true_uT,
t_seg1_end, t_end, seg{1,2}_axis/label, F_uT, B_H_uT, B_V_uT, noise_std_uT.

Run:  python3 figures/01_mag_signals.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov

NPZ = DATA / "01_mag_signals.npz"
z = np.load(NPZ, allow_pickle=True)

t = z["t"]
mag = z["mag_meas_uT"]              # (n,3) body x,y,z
norm = z["norm_meas_uT"]            # ||m||, flat at F
F = float(z["F_uT"])               # 52.63
B_H = float(z["B_H_uT"])           # 19.06  horizontal (north)
B_V = float(z["B_V_uT"])           # 49.05  vertical (down)
t_seam = float(z["t_seg1_end"])    # 8.0
t_end = float(z["t_end"])          # 16.0

# per-axis triad colours (book convention: x/y/z = slate / teal / amber).
# ||m|| is the invariant hero -> heavy INK, structurally distinct from the trio.
SLATE, TEAL, AMBER = WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]

f, ax = fig(figsize=(5.6, 3.6))
ax.set_xlim(0, t_end)
ax.set_ylim(-62, 66)

# ---- structure: zero line + segment seam divider --------------------------
ax.axhline(0, color=NEUTRAL_GRAY, lw=0.6, ls=(0, (4, 4)), alpha=0.55, zorder=1)
ax.plot([t_seam, t_seam], [-60, 57], color=NEUTRAL_GRAY, lw=0.8,
        ls=(0, (3, 3)), alpha=0.7, zorder=1)

# ---- the four traces ------------------------------------------------------
ax.plot(t, mag[:, 0], color=SLATE, lw=1.0, zorder=3)   # x (north / forward)
ax.plot(t, mag[:, 1], color=TEAL,  lw=1.0, zorder=3)   # y (east / right)
ax.plot(t, mag[:, 2], color=AMBER, lw=1.1, zorder=3)   # z (down)
ax.plot(t, norm,      color=INK,   lw=1.9, zorder=4)   # ||m|| -- the invariant

ax.set_xlabel("time (s)")
ax.set_ylabel(r"body-axis field ($\mu$T)")

# ================= segment headers (outside, above the axes) =================
hdr = dict(transform=ax.transAxes, ha="center", va="bottom", fontsize=7.4,
           color=NEUTRAL_GRAY)
ax.text(0.25, 1.015, r"\textbf{1} \, yaw $360^\circ$ about $+z$", **hdr)
ax.text(0.75, 1.015, r"\textbf{2} \, roll $360^\circ$ about $+x$", **hdr)

# ================= ||m|| invariant label (top band, over the seam) ==========
ax.annotate(rf"$\lVert\mathbf{{m}}\rVert = F = {F:.1f}\,\mu$T \, (invariant)",
            xy=(t_seam, F), xytext=(t_seam, 61.5),
            fontsize=7.4, color=INK, ha="center", va="center", fontweight="bold",
            arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.6))

# ================= held-component teaching notes (identify x & z) ===========
# SEG 1: z holds at B_V, on the +z (yaw) axis. Clear band 22..46 uT in seg 1.
ax.annotate(r"$m_z$ held" "\n" r"(on $+z$ yaw axis)",
            xy=(2.4, B_V - 0.5), xytext=(2.4, 38),
            fontsize=6.8, color=AMBER, ha="center", va="center", fontweight="bold",
            arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.6,
                            connectionstyle="arc3,rad=0.0"))
# SEG 2: x holds at B_H, on the +x (roll) axis. Clear upper-mid pocket ~t=13.
ax.annotate(r"$m_x$ held" "\n" r"(on $+x$ roll axis)",
            xy=(13.2, B_H + 0.6), xytext=(13.2, 37),
            fontsize=6.8, color=SLATE, ha="center", va="center", fontweight="bold",
            arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.6,
                            connectionstyle="arc3,rad=0.0"))

# ================= m_y identity (its big seg-2 swing) =======================
ax.text(11.3, 45.0, r"$m_y$", fontsize=7.2, color=TEAL, fontweight="bold",
        ha="center", va="center")
# m_x, m_z already labelled above; give m_x its colour cue in seg 1 too where it
# is the small swinging pair-mate, so the seg-1 trio reads unambiguously.
ax.text(0.55, 25.5, r"$m_x$", fontsize=7.2, color=SLATE, fontweight="bold",
        ha="center", va="center")

# ================= the story (fills seg-1's empty lower band) ================
ax.text(3.8, -42,
        r"one component \textbf{holds} on the rotation" "\n"
        r"axis; the other two \textbf{trade} (sin/cos)," "\n"
        r"but $\lVert\mathbf{m}\rVert$ \textbf{never moves}",
        fontsize=6.9, color=INK, ha="center", va="center",
        bbox=dict(boxstyle="round,pad=0.4", fc="white", ec="none",
                  alpha=0.92))

save(f, "01_mag_signals")

write_prov(
    "01_mag_signals",
    script="book/figures/01_mag_signals.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/code/01_mag_signals.py (clean WMM Seattle Earth-field "
                     "vector rotated through a 360 deg yaw about +z then a "
                     "360 deg roll about +x, per the _shared.md per-axis "
                     "mag-under-rotation convention, + MEMS-class mag noise)",
        "cached_array": "book/figures/data/01_mag_signals.npz",
        "note": "synthetic/didactic: F/B_H/B_V read live from pygeomag WMM2025 "
                "(Seattle 2026-07-07); noise 0.20 uT/axis. ULISS mag is native "
                "non-uT so there is NO real trace. Not a recorded log.",
    },
    seed=int(z["seed"]),
    params={
        "F_uT": F,
        "B_H_uT": B_H,
        "B_V_uT": B_V,
        "inclination_deg": float(z["inclination_deg"]),
        "noise_std_uT": float(z["noise_std_uT"]),
        "t_seg1_end_s": t_seam,
        "t_end_s": t_end,
    },
)
