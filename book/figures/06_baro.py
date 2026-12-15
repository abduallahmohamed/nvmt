"""Figure: what the barometer buys (fig:ot-baro), sec:ot-baro.  New 2026-09-22 (RW2-R4).

VISUALIZE-ONLY. Reads two committed caches, computes no physics:
  * `06_baro_real.npz` (Sable): REAL ULISS S1/TEST_01 BMP280 pressure record, the
    hypsometric relative height, GNSS ellipsoidal height and raw vAcc.
  * `06_baro.npz` (Cody): unprefixed keys = SYNTHETIC exact-truth arm (25 seed-paired
    runs of sim.tracker, first seed as time series); u_* keys = the REAL ULISS
    record run through both filters (fused height, no vertical truth).
The only arithmetic here is frame alignment: the GNSS/fused series of `06_baro.npz`
are heights relative to the tracker anchor, so the anchor is recovered as
gnss_height_ell_m - u_gnss_h_m (asserted CONSTANT), and the barometric height is
placed in the same frame with the cache's own median offset
(baro_height_rel_m + gnss_minus_baro_offset_median_m - anchor).  The transient
windows come from the cache parameter transients_start_frac_amp_pa_hold_s_tau_s
(start = frac * synth_dur_s, width = hold).

Single takeaway (Edith, trimmed to the cache): the barometer steadies the vertical,
and its own offset has to be a state.  Panel (b) is the outage arm: inside the gap the
offset estimate is frozen (no fix makes it observable), so the pressure step inside the
window passes into height.  Horizontal error is NOT drawn (spec); no cause is annotated
for the outage arm's horizontal change (not established, Kalman 2026-09-22).

LAYOUT PLAN (a claim about the drawing; keep in sync with the code)
  Canvas 5.5 x 5.4 in.  (b) redrawn 2026-09-22 on the OUTAGE arm (synth_outage_*,
  window synth_outage_window_s, per the cache's own "figure" field).  Colour identity: TEAL = barometer-aided filter everywhere;
  gray = the 15-state baseline and the GNSS reference; slate = raw barometric
  height and (light, opaque) the GNSS outage window; amber = transient windows
  (opaque, drawn over the outage); ink dashed = injected truth.  No legends:
  every series is direct-labelled at a clear spot in its own colour.  y headroom in
  (a) (top to 19.5 m) is a dedicated label row for the two top annotations.
  (a) full width, top.  REAL, UNSCORED.  The satellite-height label carries a
      leader to the GNSS dots near 112 s (Vista2).  x 0 to 348 s, y = height relative to the
      tracker anchor (m).  GNSS fixes as small gray dots with a light gray vAcc
      band; raw barometric height as a thin slate line (all 50 Hz samples);
      fused height (u_h_est_baro_m) as the teal hero.  One annotation: the level
      change at baro_rel_1s_max_t_s, "about 6 m, unscored: the reference is
      planar" with a leader.  REAL tag top right.
  (b) left column, two stacked axes sharing t (0 to 90 s), SYNTHETIC tag top right.
      (b, top) GNSS fix rug along the top edge (its gap is the outage, from the
      data; asserted empty inside the window), "GNSS outage" label in the gap.
      Signed vertical error est - true, first seed of the outage arm: baseline gray with
      its +-1 sigma band, baro-aided teal with its band; the two labels sit
      above and below both bands, never on them.  Warm-up (t < warm_s)
      shaded gray and labelled.  Transient windows shaded amber in both axes.
      (b, bottom) datum offset b_baro: injected truth ink dashed, estimate teal
      with its +-1 sigma band; the transient label sits here, right-aligned 1 s
      left of the earlier of the outage start and the first transient.  Error axis
      runs from -3.4 m to 3.0 m so no warm-up trace squares off at the limit.
  (b, right strip) spans both (b) rows: 25-run paired slopegraph of the mean
      absolute vertical error INSIDE the outage window, baseline column to baro column, improved runs in
      teal, worse in gray; the count label is DERIVED from the arrays and
      asserted equal to n_runs_baro_better.

Run:  python3 book/figures/06_baro.py              (FULL arm -> out/)
      FIG_ARM=fast python3 book/figures/06_baro.py   (FAST arm -> scratch dir)
"""
import hashlib
import os
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import plotstyle
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX, tint, shade
from provenance import write_prov
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec

NAME = "06_baro"
ARM = os.environ.get("FIG_ARM", "full")
assert ARM in ("full", "fast"), ARM
SYN = "06_baro" + ("_fast" if ARM == "fast" else "")
if ARM == "fast":
    plotstyle.OUT = Path(os.environ.get("FIG_FAST_OUT", tempfile.mkdtemp()))
R = np.load(DATA / "06_baro_real.npz", allow_pickle=True)
S = np.load(DATA / f"{SYN}.npz", allow_pickle=True)
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE
FS = 8.0
GRAY_L = "#9A9A9A"


def r(x, nd=0):
    q = Decimal(1).scaleb(-nd)
    return str(Decimal(repr(float(x))).quantize(q, rounding=ROUND_HALF_UP))


# ---- asserts: every claim the drawing embodies ------------------------------
assert str(R["data_source"]) == "real"
assert str(S["real_record"]) == str(R["record"])
assert np.allclose(R["gnss_t_s"], S["real_gnss_t_s"]), "real GNSS epochs differ between caches"
_anchor = R["gnss_height_ell_m"] - S["real_gnss_h_m"]
assert np.ptp(_anchor) < 1e-6, "tracker anchor is not a constant offset"
ANCHOR = float(np.median(_anchor))
O = "synth_outage_"                    # panel (b) arm, per the cache's own "figure" field
assert "synth_outage_*" in str(S["arm_prefixes"]) or "synth_outage_" in str(S["arm_prefixes"])
_better = S[O + "run_mean_abs_vert_baro_m"] < S[O + "run_mean_abs_vert_nobaro_m"]
N_BETTER, N_RUNS = int(_better.sum()), int(S["synth_n_mc"])
assert N_BETTER == int(S[O + "n_runs_baro_better"]) and len(_better) == N_RUNS
OUT_W = [float(x) for x in S[O + "window_s"]]
_fix = S[O + "gnss_fix_t_s"]
assert not np.any((_fix > OUT_W[0]) & (_fix < OUT_W[1])), "a GNSS fix lies inside the outage"
# "The barometer lowers the vertical error inside the outage" is asserted on the FULL
# arm only; the FAST smoke arm (5 runs x 60 s) is near-even, so it renders with a warning.
if float(S[O + "vert_p50_baro_m"]) >= float(S[O + "vert_p50_nobaro_m"]) or N_BETTER * 2 <= N_RUNS:
    assert ARM == "fast", "FULL arm no longer shows a lower vertical error in the outage"
    print("WARNING (%s arm): outage claim does not hold here; FULL arm only" % ARM)

fig = plt.figure(figsize=(5.5, 5.4))
gs = GridSpec(2, 1, figure=fig, height_ratios=[1.45, 2.3], hspace=0.30,
              left=0.09, right=0.915, top=0.955, bottom=0.07)
gb = GridSpecFromSubplotSpec(2, 2, subplot_spec=gs[1], height_ratios=[1.25, 0.95],
                             width_ratios=[4.4, 1.0], hspace=0.10, wspace=0.10)
axA = fig.add_subplot(gs[0])
axE = fig.add_subplot(gb[0, 0])
axD = fig.add_subplot(gb[1, 0], sharex=axE)
axS = fig.add_subplot(gb[:, 1])
for ax in (axA, axE, axD, axS):
    ax.grid(False)
    ax.tick_params(labelsize=FS)

# ================================ (a) REAL ===================================
gt, gh, gv = S["real_gnss_t_s"], S["real_gnss_h_m"], R["gnss_vacc_m"]
shift = float(R["gnss_minus_baro_offset_median_m"]) - ANCHOR
axA.fill_between(gt, gh - gv, gh + gv, color=GRAY_L, alpha=0.22, lw=0, zorder=1)
axA.plot(gt, gh, "o", ms=1.6, color=NEUTRAL_GRAY, alpha=0.8, mew=0, zorder=3)
axA.plot(R["t_s"], R["baro_height_rel_m"] + shift, color=SLATE, lw=0.35, alpha=0.75,
         zorder=2)
axA.plot(S["real_t_s"], S["real_h_est_baro_m"], color=TEAL, lw=1.6, zorder=4,
         solid_capstyle="round")
axA.set_xlim(0, 350)
axA.set_ylim(-9, 19.5)
axA.set_ylabel("relative height (m)", fontsize=FS)
axA.set_xlabel("time (s)", fontsize=FS, labelpad=1)
# direct labels
axA.annotate("satellite height and\nits reported accuracy band",
             xy=(112, float(np.interp(112, gt, gh)) + 0.5), xytext=(6, 16.3),
             fontsize=FS - 0.4, color=NEUTRAL_GRAY, ha="left", va="center",
             linespacing=1.05,
             arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.5, shrinkA=2,
                             shrinkB=1, connectionstyle="arc3,rad=-0.2"))
axA.annotate("barometric height (raw 50 Hz)", xy=(95, float(np.interp(95, R["t_s"],
             R["baro_height_rel_m"])) + shift - 0.6), xytext=(62, -6.8),
             fontsize=FS - 0.4, color=SLATE, ha="left", va="center",
             arrowprops=dict(arrowstyle="-", color=SLATE, lw=0.5, shrinkA=1, shrinkB=1))
axA.annotate("fused height\n15+1 states", xy=(160, float(np.interp(160, S["real_t_s"],
             S["real_h_est_baro_m"])) + 0.3), xytext=(142, 9.6),
             fontsize=FS - 0.4, color=TEAL, ha="left", va="center", linespacing=1.05,
             arrowprops=dict(arrowstyle="-", color=TEAL, lw=0.5, shrinkA=1, shrinkB=1))
tp, hp = float(R["baro_rel_1s_max_t_s"]), float(R["baro_rel_1s_max_m"]) + shift
axA.annotate(r"level change of about %s\,m," "\n" r"unscored: the reference is planar"
             % r(R["baro_rel_1s_max_m"]),
             xy=(tp, hp + 0.8), xytext=(262, 16.6), fontsize=FS - 0.4, color=INK,
             ha="center", va="center", linespacing=1.05, bbox=WBOX,
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.6, shrinkA=1,
                             shrinkB=1))

# ============================== (b) SYNTHETIC ================================
t = S[O + "t_s"]
warm = float(S["synth_warm_s"])
dur = float(S["synth_dur_s"])
trans = np.asarray(S["synth_transients_start_frac_amp_pa_hold_s_tau_s"], float)
for ax in (axE, axD):
    # context fills are OPAQUE and ordered (outage under transient) so overlaps never
    # mix into a new, meaningless hue
    ax.axvspan(0, warm, color="#EDEDED", lw=0, zorder=0)
    ax.axvspan(*OUT_W, color=tint(SLATE, 0.84), lw=0, zorder=0.1)
    for fr, amp, hold, tau in trans:
        ax.axvspan(fr * dur, fr * dur + hold, color=tint(AMBER, 0.72), lw=0, zorder=0.2)
# (b, top) signed vertical error with 1-sigma bands
en, eb = S[O + "vert_err_nobaro_m"], S[O + "vert_err_baro_m"]
sn, sb = S[O + "sigma_h_nobaro_m"], S[O + "sigma_h_baro_m"]
axE.fill_between(t, -sn, sn, color=GRAY_L, alpha=0.25, lw=0, zorder=1)
axE.fill_between(t, -sb, sb, color=tint(TEAL, 0.55), alpha=0.45, lw=0, zorder=2)
axE.axhline(0, color=NEUTRAL_GRAY, lw=0.5, alpha=0.5, zorder=1)
axE.plot(t, en, color=NEUTRAL_GRAY, lw=1.0, zorder=3)
axE.plot(t, eb, color=TEAL, lw=1.6, zorder=4, solid_capstyle="round")
axE.set_ylim(-3.4, 3.0)   # below the traces' warm-up minimum, so nothing squares off
# GNSS fix rug along the top edge: its gap IS the outage, drawn from the data
axE.plot(_fix, np.full_like(_fix, 2.88), "|", ms=3.5, mew=0.6, color=NEUTRAL_GRAY, zorder=5)
axE.text(0.5 * (OUT_W[0] + OUT_W[1]), 2.65, "GNSS outage", fontsize=FS - 0.4, color=SLATE,
         ha="center", va="top", bbox=WBOX, zorder=6)
axE.set_xlim(0, dur)
axE.set_ylabel("height error (m)", fontsize=FS)
plt.setp(axE.get_xticklabels(), visible=False)
axE.text(warm / 2, 2.65, "warm-up", fontsize=FS - 0.6, color=NEUTRAL_GRAY,
         ha="center", va="top")
axE.text(0.99 * dur, 2.35, r"baseline, 15 states, $\pm1\sigma$", fontsize=FS - 0.4,
         color=NEUTRAL_GRAY, ha="right", va="center")
axE.text(0.99 * dur, -2.55, r"with barometer, 15+1, $\pm1\sigma$", fontsize=FS - 0.4,
         color=TEAL, ha="right", va="center")

# (b, bottom) datum offset: truth vs estimate
bt, be, sbp = S[O + "b_p_true_m"], S[O + "b_p_est_m"], S[O + "sigma_bp_m"]
axD.fill_between(t, be - sbp, be + sbp, color=tint(TEAL, 0.55), alpha=0.45, lw=0,
                 zorder=1)
axD.plot(t, bt, color=INK, lw=1.0, ls="--", zorder=3)
axD.plot(t, be, color=TEAL, lw=1.6, zorder=4, solid_capstyle="round")
axD.set_ylim(-1.8, 2.2)
axD.set_ylabel(r"offset $b_{\mathrm{baro}}$ (m)", fontsize=FS)
axD.set_xlabel("time (s)", fontsize=FS, labelpad=1)
axD.text(0.99 * dur, 1.55, "estimate", fontsize=FS - 0.4, color=TEAL, ha="right", va="center")
axD.text(0.99 * dur, -1.25, "injected drift", fontsize=FS - 0.4, color=INK, ha="right",
         va="center")
t0 = trans[0, 0] * dur
axD.text(min(t0, OUT_W[0]) - 1.0, -1.35, "transient\n(illustrative)", fontsize=FS - 0.6, color=shade(AMBER, 0.35),
         ha="right", va="center", linespacing=1.0)

# (b, right strip) 25 seed-paired runs
xn, xb = 0.0, 1.0
for vn, vb, ok in zip(S[O + "run_mean_abs_vert_nobaro_m"], S[O + "run_mean_abs_vert_baro_m"],
                      _better):
    c = TEAL if ok else NEUTRAL_GRAY
    axS.plot([xn, xb], [vn, vb], color=c, lw=0.7, alpha=0.8 if ok else 0.9, zorder=2)
    axS.plot([xn], [vn], "o", ms=2.4, color=NEUTRAL_GRAY, mew=0, zorder=3)
    axS.plot([xb], [vb], "o", ms=2.4, color=c, mew=0, zorder=3)
axS.set_xlim(-0.35, 1.35)
axS.set_xticks([xn, xb])
axS.set_xticklabels(["15", "15+1"], fontsize=FS)
axS.set_xlabel("states", fontsize=FS, labelpad=1)
axS.yaxis.tick_right()
axS.yaxis.set_label_position("right")
axS.spines["left"].set_visible(False)
axS.spines["right"].set_visible(True)
axS.set_ylabel("mean $|$height error$|$ in the outage (m)", fontsize=FS - 0.4)
lo = min(S[O + "run_mean_abs_vert_baro_m"].min(), S[O + "run_mean_abs_vert_nobaro_m"].min())
hi = max(S[O + "run_mean_abs_vert_baro_m"].max(), S[O + "run_mean_abs_vert_nobaro_m"].max())
axS.set_ylim(lo - 0.1, hi * 1.16)
axS.text(0.5, hi * 1.13, "%d of %d runs\nlower with it" % (N_BETTER, N_RUNS),
         fontsize=FS - 0.4, color=TEAL, ha="center", va="top", linespacing=1.05)

# tags
def tag(ax, letter, sub, y):
    """Bare bold panel tag + gray subtitle at a fixed 16 pt offset (no overlap)."""
    ax.text(0.0, y, r"\textbf{(%s)}" % letter, transform=ax.transAxes, fontsize=FS,
            ha="left", va="bottom")
    ax.annotate(sub, xy=(0.0, y), xycoords="axes fraction", xytext=(16, 0),
                textcoords="offset points", fontsize=FS, color=NEUTRAL_GRAY,
                ha="left", va="bottom")


tag(axA, "a", "a real walk, ULISS", 1.03)
axA.text(1.0, 1.03, r"\textbf{REAL}, unscored", transform=axA.transAxes, fontsize=FS,
         color=TEAL, ha="right", va="bottom")
tag(axE, "b", "one exact-truth run through a GNSS outage", 1.04)
axS.text(1.0, 1.04, r"\textbf{SYNTHETIC}", transform=axS.transAxes, fontsize=FS,
         color=CORAL, ha="right", va="bottom")

save(fig, NAME)

if ARM == "full":
    write_prov(
        NAME,
        script=f"book/figures/{NAME}.py",
        data_source={
            "kind": "real+synthetic",
            # keys are cache STEMS: the freshness gate resolves a hash map's keys as
            # book/figures/data/<stem>.npz (a ".npz" key became ".npz.npz")
            "cache_sha256": {
                "06_baro_real": hashlib.sha256((DATA / "06_baro_real.npz").read_bytes()).hexdigest(),
                "06_baro": hashlib.sha256((DATA / "06_baro.npz").read_bytes()).hexdigest()},
            "dataset": "(a) REAL ULISS S1/TEST_01 BMP280 + u-blox NAV-PVT (Fu et al. 2023, "
                       "DOI 10.57745/ZCBIIB), UNSCORED (2-D reference); (b) DISCLOSED-SYNTHETIC "
                       "sim.tracker exact-truth runs with Sable's synthetic barometer (noise from "
                       "the real BMP280, random-walk datum, weather trend, two illustrative "
                       "transients), 25 seed-paired runs",
            "version": "Sable book/code/06_baro_data.py; Cody book/code/06_baro.py "
                       "(sim.baro.BaroAidedEKF vs sim.tracker.LooselyCoupledEKF)",
            "license": "Etalab Open License 2.0 (ULISS); MIT (synthetic, nvmt)",
            "cached_array": "book/figures/data/06_baro_real.npz + book/figures/data/06_baro.npz",
            "note": "(a) real walk: GNSS height with raw vAcc band, raw barometric height "
                    "(median-offset aligned, cache key), fused 15+1 height; level change of "
                    "about %s m at %s s annotated as UNSCORED. (b) OUTAGE arm (synth_outage_*), "
                    "first seed: GNSS fix rug with the outage gap %s-%s s shaded; signed vertical "
                    "error, baseline vs barometer, each with +-1 sigma; offset estimate vs "
                    "injected drift with +-1 sigma (frozen inside the outage); transient windows "
                    "shaded (illustrative); 25-run paired strip of mean |vertical error| inside "
                    "the outage, %d of %d lower with the barometer (derived, asserted vs "
                    "synth_outage_n_runs_baro_better). Horizontal not drawn; no cause annotated."
                    % (r(R["baro_rel_1s_max_m"]), r(R["baro_rel_1s_max_t_s"]), r(OUT_W[0]),
                       r(OUT_W[1]), N_BETTER, N_RUNS),
        },
        seed=int(S["synth_seeds"][0]),
        params={
            "arm": ARM,
            "anchor_ell_m": ANCHOR,
            "baro_shift_m": shift,
            "panels": ["(a) REAL unscored: GNSS+vAcc, raw baro, fused 15+1",
                       "(b) SYNTHETIC first seed: vertical error both arms +-1 sigma; "
                       "datum offset est vs true; right strip 25 paired runs inside the outage"],
            "transient_windows_s": [[float(fr * dur), float(fr * dur + hold)]
                                    for fr, _, hold, _ in trans],
            "n_runs_better_drawn": N_BETTER,
            "n_runs": N_RUNS,
            "outage_drawn": True,
            "outage_window_s": OUT_W,
            "panel_b_arm": "synth_outage_",
        },
    )
