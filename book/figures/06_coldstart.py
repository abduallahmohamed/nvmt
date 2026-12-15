"""Figure: the cold-start barrier (fig:ot-coldstart), sec:ot-coldstart.

VISUALIZE-ONLY. Reads Cody's committed cache `06_coldstart.npz` (REAL ULISS route,
`sim.tracker.evaluate_uliss_route` on `06_uliss_track_real.npz`). No numbers
computed here.

Two stacked panels share time. (a) position error and reported sigma: the filter is
anchored at the first GNSS fix, so the ERROR has no transient; only the reported sigma
comes down. (b) the filter's reported heading sigma about the VERTICAL. No heading error
is drawn because the record has no attitude reference.

REDRAWN 2026-12-15. The old window (0 to 60 s) was labelled "walking straight". Nobody
walks in it: the foot reference does not move until `walk_start_s`, and the sensor is
turned fast during `fast_turning_start_s`..`fast_turning_end_s`. The window now runs past
the start of the walk and marks both intervals from the cache. Why the sensor was turned
is not recorded, so the figure does not say.

Run:  python3 figures/06_coldstart.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "06_coldstart"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
t = z["t_s"]
pos_err, pos_sig, head_sig = z["pos_err_m"], z["reported_sigma_m"], z["heading_sigma_deg"]
pos_sigma_settle_s = float(z["pos_sigma_settle_s"])
warm_p50 = float(z["pos_err_warm_p50_m"])
h_steady = float(z["heading_sigma_steady_deg"])
h_init = float(z["heading_sigma_init_deg"])
walk = float(z["walk_start_s"])
turn0, turn1 = float(z["fast_turning_start_s"]), float(z["fast_turning_end_s"])

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]
WIN = 160.0
m = t <= WIN
assert turn1 < walk < WIN - 20.0, "the window must hold both marked intervals"

f, (axP, axH) = plt.subplots(2, 1, figsize=(5.6, 3.9), sharex=True,
                             # 0.30: panel (b)'s left-aligned title must clear (a)'s spine
                             gridspec_kw={"height_ratios": [1.0, 1.15], "hspace": 0.30})
for ax in (axP, axH):
    ax.axvspan(turn0, turn1, color=NEUTRAL_GRAY, alpha=0.10, lw=0, zorder=0)
    # a thin filled span, not axvline: the house restyle greys reference rules, and this
    # one must not be mistaken for a gridline or for panel (a)'s dashed rule
    ax.axvspan(walk - 0.25, walk + 0.25, color=INK, lw=0, zorder=2)
    for s in ("right", "top"):
        ax.spines[s].set_visible(False)

# ---- (a) anchored position error and its reported sigma ----
axP.fill_between(t[m], 0, pos_sig[m], color=SLATE, alpha=0.15, lw=0)
axP.plot(t[m], pos_sig[m], color=SLATE, lw=1.0, ls=(0, (4, 1.2)), label=r"reported $\sigma$")
axP.plot(t[m], pos_err[m], color=CORAL, lw=1.4, label="error vs.\\ foot truth")
axP.axhline(warm_p50, color=CORAL, lw=0.8, ls=":", alpha=0.7)
axP.axvline(pos_sigma_settle_s, color=NEUTRAL_GRAY, ls="--", lw=0.9)
# The rule marks where the REPORTED sigma settles, not where the error does (CH6-R2).
axP.text(turn1 + 1.5, 11.6, "dashed: first full minute with\nreported $\\sigma$ below threshold starts",
         fontsize=6.8, color=NEUTRAL_GRAY, ha="left", va="top")
axP.text(turn1 + 4.5, 3.9, r"the reported $\sigma$ comes down;" "\n"
         r"the error has no start-up transient", fontsize=6.8, color=INK, ha="left", va="top",
         bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none"))
axP.set_ylabel("position (m)")
axP.set_ylim(0, 12)
axP.legend(loc="upper right", fontsize=6.8, borderaxespad=0.1, handlelength=1.1, handletextpad=0.4,
           frameon=True, facecolor="white", edgecolor="none", framealpha=1.0)  # masks the grid
axP.set_title(r"\textbf{(a)} position: not the barrier", fontsize=9, loc="left")

# ---- (b) heading sigma about the vertical ----
axH.plot(t[m], head_sig[m], color=AMBER, lw=1.5)
axH.axhline(h_steady, color=NEUTRAL_GRAY, ls=":", lw=0.9)
top = 205.0                                      # headroom for the two interval labels
assert float(z["heading_sigma_max_window_deg"]) < 155.0
axH.text((turn0 + turn1) / 2, top - 4, "standing, sensor\nbeing turned", fontsize=7.0,
         color=INK, ha="center", va="top")
axH.text(walk + 2.0, top - 4, "walking starts", fontsize=7.0, color=INK, ha="left", va="top")
axH.text((turn1 + walk) / 2, top - 4, "standing, sensor nearly still", fontsize=7.0,
         color=INK, ha="center", va="top")
axH.set_ylabel(r"heading $\sigma$ (deg)")
axH.set_xlabel("time from power-on (s)")
axH.set_xlim(0, WIN)
axH.set_ylim(0, top)
axH.set_yticks([0, 50, 100, 150])
axH.set_title(r"\textbf{(b)} heading: the real barrier", fontsize=9, loc="left")

# A footer keys what is ON the page. The heading rule is the LATER steady value; the settle
# time is a crossing of three times it plus a dwell, never an arrival at it.
f.subplots_adjust(bottom=0.195)
f.text(0.012, 0.046,
       r"dotted rules: in (a) the P50 position error after the first 10\,s, $%.2f$\,m;" % warm_p50,
       fontsize=6.8, color=NEUTRAL_GRAY, ha="left", va="bottom")
f.text(0.012, 0.005,
       r"in (b) the steady heading $\sigma$, $%.2f^\circ$; the reported $\sigma$ "
       r"first holds below $3\times$ it at $%.0f$\,s"
       % (h_steady, float(z["heading_sigma_settle_s"])),
       fontsize=6.8, color=NEUTRAL_GRAY, ha="left", va="bottom")

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "REAL ULISS S1/TEST route (Fu 2023, Etalab-2.0) vs independent foot truth; sim.tracker.evaluate_uliss_route on 06_uliss_track_real.npz",
        "version": "coder-expert 06_ot_figures.py compute_coldstart / sim.tracker",
        "license": "Etalab Open License 2.0 (ULISS data); nvmt code MIT",
        "cached_array": f"book/figures/data/{NAME}.npz",
        # This note is a GENERATED f-string and the .prov.json is overwritten on every
        # render, so it is fixed HERE and never in the json (CH6-R2 correction). The old
        # wording contradicted itself: the error "locks ... after a sub-2 s settle" and
        # yet this was "not a position transient". Both cannot be true; the second is.
        "note": "REAL ULISS cold-start (kind=real; supersedes the earlier synthetic "
                "render + its mislabeled prov). (a) position is ANCHORED AT THE FIRST "
                "FIX, so its error against the independent foot truth has NO transient "
                "to settle -- it sits at the consumer-GNSS accuracy from the start "
                "(warm-span P50 %.1f m). What settles in %.2f s is the filter's own "
                "REPORTED position 1-sigma (pos_sigma_settle_s), which is a statement "
                "about confidence, not about error. (b) HEADING reported 1-sigma, about "
                "the VERTICAL, is the real barrier: ~%.0f deg at power-on. The person "
                "STANDS until %.1f s (the foot reference does not move; GNSS speed median "
                "%.2f m/s, at most %.1f, during the turning) while the sensor is turned fast from %.1f to %.1f s; why is "
                "not recorded. The uncertainty jumps during the turning, sits near 16 to "
                "21 deg while the sensor is nearly still, and falls after walking starts. Its later "
                "steady value is ~%.1f deg. "
                "ULISS carries no attitude "
                "truth, so this is a reported sigma too, never a measured heading "
                "error. VISUALIZE-only. -> motion-tracking (Tracer) sign-off."
                % (warm_p50, pos_sigma_settle_s, h_init, walk,
                   float(z["standing_gnss_speed_median_ms"]), float(z["standing_gnss_speed_max_ms"]),
                   turn0, turn1, h_steady),
    },
    seed=None,
    params={"pos_sigma_settle_s": pos_sigma_settle_s,
            "heading_sigma_settle_s": float(z["heading_sigma_settle_s"]),
            "pos_err_warm_p50_m": warm_p50, "heading_sigma_init_deg": h_init,
            "heading_sigma_steady_deg": h_steady, "window_s": WIN,
            "walk_start_s": walk, "fast_turning_start_s": turn0, "fast_turning_end_s": turn1,
            **{key: float(z[key]) for key in ("heading_sigma_max_window_deg",
                "heading_sigma_max_window_start_s", "heading_sigma_max_window_end_s")}},
)
