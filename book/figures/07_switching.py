"""Figure: no one model owns the whole sequence (fig:mm-switching),
sec:mm-switching.

VISUALIZE-ONLY. Both panels read `book/figures/data/07_switching.npz`. Real
ULISS track S2/TEST_06, clipped to the inertial span (R4.16(i)); the bank and
the four single-model rows come from the same code path, the same 1 Hz fixes and
the same initial state, so they differ in the bank and in nothing else. No rung
is ever shown the foot reference; it only scores.

TOP: the bank's mode probabilities, stacked so they visibly sum to one. The
record OPENS with a stationary phase (`still_anchor_s`) and then walks and turns
-- there is no mid-walk stop in this corpus and none is drawn or implied. Two
disclosures the cache asks to be carried, both on the panel: the stand PRECEDES
any motion, which is the easier regime (biases still undisturbed, R4.16(iii)),
and the track was not shopped for -- only two tracks in the cleared corpus have
a stand of 20 s or more, both at the record start, and this is the held-out
subject's of the two.

BOTTOM: the position error of each single-model tracker and of the bank, on a
log axis because the stationary rung's error while walking is an order of
magnitude above everything else. Errors are scored without looking ahead (the
`causal_*` keys): the latest estimate is carried forward to each reference sample. The fixes' own error floor is drawn as scaffold,
because every well-behaved row sits close to it and a reader who cannot see the
floor will over-read the gaps between them.

WHAT IS **NOT** CLAIMED. The bank does not win, under either scoring
(asserted on the causal medians): the bank lands just above the best single row and roughly an order of
magnitude better than the worst; both ratios are computed from cache scalars at
draw time and never transcribed here.
That is the honest reading of "the bank's advantage comes from following the
change" -- it buys robustness to being wrong about which model to pick, not peak
accuracy -- and it is what the annotation says.

THE BANK DOES NOT DETECT TURNS, and the figure says so on the panel that would
otherwise imply otherwise. `turn_rung_responds_at_any_tuning` is False and the
script asserts it: the coordinated-turn rung gains no probability on turning
fixes, and the cache establishes that this is structural rather than a tuning
failure (largest lift anywhere on a 40-point 2-D tuning grid spanning five
orders of magnitude is negative). At a 1 Hz sub-metre fix rate a walking
pedestrian's turn rate simply is not observable from position. So the switch
the panel shows is standing-versus-walking, and the caption must not claim the
bank follows the turns -- "begins standing still, then walks and turns" is fine
as a description of the RECORD.

(An earlier flag here -- that `best_model_share` disagreed with the per-row
`single__*__best_share` scalars -- is RETRACTED: the re-emitted cache has them
agreeing exactly, 0.1115 / 0.2490 / 0.28775 / 0.35175.)

Run:  python3 book/figures/07_switching.py
"""
import matplotlib.patheffects as pe
import hashlib
import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint, scaffold)
from provenance import write_prov

NPZ = DATA / "07_switching.npz"
z = np.load(NPZ, allow_pickle=True)

MODES = [str(s) for s in z["mode_names"]]
# coral = stationary (the rung that fails once the walk starts), slate + amber =
# the two constant-velocity rungs, sage = coordinated turn, ink = the bank
MCOL = [WARM_PALETTE[1], WARM_PALETTE[0], WARM_PALETTE[3], WARM_PALETTE[4]]
BANK = INK

mt = np.asarray(z["mode_t_s"], float)
mp = np.asarray(z["mode_prob"], float)
# causal scoring (2027-01, errata): estimates carried forward, never joined to the next fix
et = np.asarray(z["causal_err_t_s"], float)
es = np.asarray(z["causal_err_single_m"], float)
eb = np.asarray(z["causal_err_bank_m"], float)
STILL = float(z["still_anchor_s"])
FLOOR = float(z["fix_floor_p50_m"])
TEND = float(z["clip_end_s"])

assert bool(z["mode_prob_rows_sum_to_one"]), "mode probabilities no longer sum to 1"
assert float(z["causal_bank_p50_m"]) > float(z["causal_best_single_p50_m"]), "the bank now beats the best single row"
assert not bool(z["turn_rung_responds_at_any_tuning"]), \
    "the turn rung now responds -- the no-turn-detection caveat must be redrawn"
assert np.allclose(z["best_model_share"],
                   [float(z[f"single__{k}__best_share"]) for k in
                    ("stationary", "constant_velocity_steady",
                     "constant_velocity_agile", "coordinated_turn")]), \
    "best_model_share and the per-row shares disagree again"

DEC = 5                                  # display decimation only; no number uses it

f, (axt, axb) = fig(2, 1, figsize=(5.25, 4.35), sharex=True,
                    gridspec_kw={"height_ratios": [1.0, 1.25], "hspace": 0.58,
                                 "left": 0.098, "right": 0.795,
                                 "top": 0.965, "bottom": 0.095})

# ── (a) which model the bank believes ────────────────────────────────────────
axt.stackplot(mt, mp.T, colors=[tint(c, 0.30) for c in MCOL], edgecolor="none")
axt.set_xlim(0, TEND)
axt.set_ylim(0, 1)
axt.set_yticks([0, 0.5, 1.0])
axt.set_ylabel("mode probability", fontsize=8.4)
axt.tick_params(labelsize=7.4)
axt.grid(False)

# the opening stationary phase, named on the axis it belongs to
axt.axvline(STILL, **scaffold(lw=0.8, ls="--", alpha=0.7, zorder=6))
axb.axvline(STILL, **scaffold(lw=0.8, ls="--", alpha=0.7, zorder=6))
# The inert-rung disclaimer lives HERE, on the panel whose bands assert that every
# rung is one the bank discriminates -- not in panel (b) as a fifth line of prose.
# The caption owns the reason (fix rate and accuracy); the figure states the fact.
axt.text(0.0, -0.14,
         rf"standing until {STILL:.0f}\,s, then walking and turning (the stand"
         "\n"
         r"precedes any motion, the easier regime); the turn rung never responds",
         transform=axt.transAxes, fontsize=6.3, color=NEUTRAL_GRAY, ha="left", va="top", zorder=8,
         linespacing=1.4)

# direct labels: each band named at its own right edge, in its own colour
edges = np.concatenate([[0.0], np.cumsum(mp[-1])])
for i, (name, col) in enumerate(zip(MODES, MCOL)):
    mid = 0.5 * (edges[i] + edges[i + 1])
    axt.text(TEND * 1.015, mid, name.replace(", ", ",\n"), color=col,
             fontsize=6.6, ha="left", va="center", linespacing=1.3)

# ── (b) what each of them costs ──────────────────────────────────────────────
for i, (name, col) in enumerate(zip(MODES, MCOL)):
    axb.plot(et[::DEC], es[i][::DEC], "-", color=col, lw=0.75, alpha=0.7, zorder=3)
# white-cased so the bank reads on top of the four rows without erasing them
axb.plot(et[::DEC], eb[::DEC], "-", color=BANK, lw=1.15, zorder=5,
         path_effects=[pe.Stroke(linewidth=2.3, foreground="white"), pe.Normal()])
axb.axhline(FLOOR, **scaffold(lw=0.9, ls=":", alpha=0.9, zorder=2))

axb.set_yscale("log")
axb.set_ylim(0.05, 95)
axb.set_xlim(0, TEND)
axb.set_xlabel("time along the record (s)", fontsize=8.4)
axb.set_ylabel("position error (m, log scale)", fontsize=8.4)
axb.tick_params(labelsize=7.4)
axb.grid(False)
axb.grid(axis="y", alpha=0.18, lw=0.35)

axb.text(TEND * 1.015, FLOOR, "the fixes' own\nerror floor", color=NEUTRAL_GRAY,
         fontsize=6.4, ha="left", va="center", linespacing=1.3)
axb.text(TEND * 1.015, float(z["causal_single__stationary__p50_moving_m"]),
         "stationary rung,\nonce walking", color=MCOL[0], fontsize=6.4,
         ha="left", va="center", linespacing=1.3)
axb.text(TEND * 1.015, 2.5, "the bank", color=BANK, fontsize=6.8,
         ha="left", va="center", fontweight="bold")

# THE takeaway: the bank does not win, and that is the point
bp, best, worst = (float(z["causal_bank_p50_m"]),
                   float(z["causal_best_single_p50_m"]),
                   float(z["causal_worst_single_p50_m"]))
# ONE line (DESIGN 0.1): the caption carries the bank-vs-best pair and the reason
# the turn rung is inert, so the only thing left for the figure to add is where the
# bank sits against the WORST row -- which is what "not having to pick" is worth.
axb.text(0.5 * TEND, 32.0,
         rf"the bank's median: {bp / best:.2f}$\times$ the best single row, "
         rf"{worst / bp:.0f}$\times$ better than the worst",
         fontsize=6.2, color=NEUTRAL_GRAY, ha="center", va="center",
         bbox=WBOX, zorder=8)

for ax, tag in ((axt, "(a)"), (axb, "(b)")):
    ax.text(0.0, 1.01, tag, transform=ax.transAxes, fontsize=7.2,
            color=NEUTRAL_GRAY, ha="left", va="bottom")

axb.text(1.0, -.24, "values below 0.05 m lie outside this view",
         transform=axb.transAxes,fontsize=6.3,color=NEUTRAL_GRAY,ha="right",va="top")

save(f, "07_switching")

write_prov(
    "07_switching",
    script="book/figures/07_switching.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "07_switching.npz").read_bytes()).hexdigest(),
        "kind": "real",
        "dataset": "ULISS (Fu 2023) track S2/TEST_06, clipped to the inertial span "
                   "(R4.16(i)); 1 Hz NAV-PVT fixes as measurements, foot reference "
                   "for scoring only",
        "version": "book/code/07_switching emitter -> 07_switching.npz",
        "license": "Etalab Open License 2.0 (doi 10.57745/ZCBIIB)",
        "cached_array": "book/figures/data/07_switching.npz",
        "cache_key": "mode_t_s, mode_prob, mode_names, causal_err_t_s, "
                     "causal_err_single_m, causal_err_bank_m, still_anchor_s, "
                     "fix_floor_p50_m, causal_bank_p50_m, "
                     "causal_best_single_p50_m, causal_worst_single_p50_m, "
                     "n_models_leading_over_5pct, mode_leader_changes",
        "note": "An interacting multiple model bank over four rungs, with each "
                "rung also run alone through the same code path. The record OPENS "
                "with a stationary phase and then walks and turns; there is no "
                "mid-walk stop in this corpus and none is drawn. The bank does "
                "NOT beat the best single row (asserted at draw time on "
                "the causal medians) and the annotation says so. Traces are "
                "decimated by 2 for file size; every printed number comes from a "
                "cache SCALAR, never from the decimated series. THE BANK DOES "
                "NOT DETECT TURNS (turn_rung_responds_at_any_tuning = False, "
                "asserted at draw time; largest lift over a 40-point tuning grid "
                "is negative) -- a walking pedestrian's turn rate is not "
                "observable from 1 Hz sub-metre fixes, and the panel says so, so "
                "the caption must not claim turn following. An earlier flag that "
                "best_model_share disagreed with the per-row shares is RETRACTED: "
                "the re-emitted cache has them agreeing, and the script asserts "
                "it. "
                + str(z["span"]),
    },
    seed=int(z["seed"]),
    params={
        "route_track": str(z["route_track"]),
        "modes": MODES,
        "still_anchor_s": STILL,
        "dwell_s": float(z["dwell_s"]),
        "fix_interval_s": float(z["fix_interval_s"]),
        "fix_floor_p50_m": FLOOR,
        "bank_p50_m": bp, "best_single_p50_m": best, "worst_single_p50_m": worst,
        "bank_vs_best_single_x": bp / best,
        "bank_vs_worst_single_x": bp / worst,
        "mode_leader_changes": int(z["mode_leader_changes"]),
        "n_models_leading_over_5pct": int(z["n_models_leading_over_5pct"]),
        "best_model_share": np.asarray(z["best_model_share"], float).tolist(),
        "turn_rung_lift": float(z["turn_rung_lift"]),
        "turn_rung_responds_at_any_tuning": bool(z["turn_rung_responds_at_any_tuning"]),
        "R_over_reported_x": float(z["R_over_reported_x"]),
        "display_decimation": DEC,
        "stand_precedes_dynamics": "the stand comes BEFORE any motion, the easier "
                                   "regime (biases undisturbed); a bank meeting a "
                                   "stop mid-walk would face a harder problem and "
                                   "this corpus cannot show it",
        "track_choice_is_not_a_selection": "only two tracks in the cleared corpus "
                                           "have a stand of 20 s or more and both "
                                           "are at the record start; this is the "
                                           "held-out subject's of the two",
    },
)
