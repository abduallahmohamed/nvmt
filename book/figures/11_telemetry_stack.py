"""Figure: what actually leaves a shipped device (fig:pa-telemetry-stack),
sec:pa-telemetry.

NO NEW CACHE, BY INSTRUCTION, and the two numbers that could drift are COMPUTED
FROM COMMITTED CODE at draw time rather than copied out of a spec comment:

  rung (1) the raw stream   -> `broad_population.load(...)` gives the sample
                               count of one real BROAD trial; bytes are
                               samples x 9 channels x 4 B.
  rung (3) the session record -> `sim.telemetry.byte_budget()` on
                               `sim.telemetry.SCHEMA`.

That matters more than it sounds. The schema has already moved twice this wave
(35 fields / 53 B, then 43 / 65 B, and it is 50 / 74 B as this renders), and a
figure that hardcoded any of those would have gone quietly stale while still
looking authoritative. If the schema moves again, this drawing moves with it.

RUNG (2) IS A DESIGN STATEMENT, NOT A MEASUREMENT, and the drawing says so in
those words: 8 quantities x 16 bins x 2 B is the richest thing a device could
plausibly keep and still defend, written out here rather than measured anywhere.

LABEL DISCIPLINE (Neo signs these off): rung (3) is "the session record", never
"the anonymized record". Nothing here is anonymized -- it is AGGREGATED, and the
schema contains no location at all.

THE PRIVACY BOUNDARY sits between rungs (2) and (3) and it is the only line the
data crosses; rungs (1) and (2) live on the device. The label is SCOPED to this
schema, because as a general rule it would be false: sec:pa-aggregate
recommends sending fixed-bin histograms precisely because they compose across a
fleet (Neo's fix 1, discharged).

NO DECADE GRID IN (a), and removing it is what fixes Vista's "six struck lines".
The masking was working -- all six text lines carry a white bbox and no gridline
showed through any of them -- but that is the defect read the other way round:
six white boxes were SHREDDING eight gridlines into fragments, and a grid
chopped into pieces is scruff rather than a reference. It is also redundant,
which is what settles it: every bar carries its exact byte count as a direct
label at its own end and the decade ticks carry the scale.

Run:  python3 book/figures/11_telemetry_stack.py
"""
import importlib.util
import pathlib
import sys

import numpy as np
from matplotlib.patches import FancyBboxPatch

from plotstyle import fig, save, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX, tint
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "11_telemetry_stack"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

CODE = pathlib.Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE))
from sim import telemetry as tel                          # noqa: E402


def _load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pop = _load_module(CODE / "ch11" / "broad_population.py", "broad_population")
TRIAL = "32_disturbed_attached_magnet_1cm"     # the trial the field note names
gyr, _acc, _mag, _mv, _q, FS = pop.load(TRIAL)

N_SAMPLES, N_CHANNELS, BYTES_PER_SAMPLE = int(len(gyr)), 9, 4
RAW_B = N_SAMPLES * N_CHANNELS * BYTES_PER_SAMPLE
DUR_S = N_SAMPLES / float(FS)

# rung (2): a declared design figure, written out, never measured
HIST_QUANTITIES, HIST_BINS, HIST_BYTES_PER_BIN = 8, 16, 2
HIST_B = HIST_QUANTITIES * HIST_BINS * HIST_BYTES_PER_BIN

BUDGET = tel.byte_budget()
REC_B = int(BUDGET["bytes_per_session"])
PAYLOAD_B = int(BUDGET["payload_bytes"])
HEADER_B = int(BUDGET["header_bytes"])
FAMILIES = dict(BUDGET["per_family_bytes"])
N_FIELDS = int(BUDGET["n_fields"])

# --- the four asserts the spec requires, one per claim the render embodies ---
assert REC_B == PAYLOAD_B + HEADER_B, (REC_B, PAYLOAD_B, HEADER_B)
assert sum(FAMILIES.values()) == PAYLOAD_B, (FAMILIES, PAYLOAD_B)
assert RAW_B > 1e4 * REC_B, (RAW_B, REC_B)
assert max(FAMILIES, key=FAMILIES.get) == "health", FAMILIES

RUNGS = [
    (RAW_B, "the raw sensor stream", SLATE,
     "%s samples $\\times$ %d channels $\\times$ %d\\,B, one real %.0f\\,s trial"
     % (f"{N_SAMPLES:,}", N_CHANNELS, BYTES_PER_SAMPLE, DUR_S),
     "answers anything, including a bit-exact replay"),
    (HIST_B, "per-session histograms", TEAL,
     "%d quantities $\\times$ %d bins $\\times$ %d\\,B, a design statement rather than a measurement"
     % (HIST_QUANTITIES, HIST_BINS, HIST_BYTES_PER_BIN),
     "answers the shape of anything you binned; no ordering, no replay"),
    (REC_B, "the session record", AMBER,
     "%d\\,B payload over %d declared fields, plus an %d\\,B header"
     % (PAYLOAD_B, N_FIELDS, HEADER_B),
     "answers only what those %d fields were chosen for" % N_FIELDS),
]

f, (axl, axf) = fig(1, 2, figsize=(5.35, 3.35),
                    gridspec_kw={"width_ratios": [2.35, 1.0], "wspace": 0.30,
                                 "left": 0.040, "right": 0.995,
                                 "top": 0.905, "bottom": 0.175})

# ── (a) the ladder, on a logarithmic size axis ──────────────────────────────
# each rung carries four lines of text, so the rows need ~1.7 units of room and
# 2.7 of pitch. At a pitch of 1.0 they overprinted one another completely.
ys = [5.4, 2.7, 0.0]
for y, (val, title, col, how, answers) in zip(ys, RUNGS):
    axl.add_patch(FancyBboxPatch((0.5, y - 0.17), val - 0.5, 0.34,
                                 boxstyle="round,pad=0.0,rounding_size=0.07",
                                 facecolor=tint(col, 0.82), edgecolor=tint(col, 0.28),
                                 lw=0.8, zorder=3))
    axl.text(0.62, y + 0.26, title, fontsize=7.2, color=INK, ha="left",
             va="bottom", zorder=6, bbox=WBOX)
    axl.text(val * 1.35, y, "%s\\,B" % f"{val:,}", fontsize=7.0, color=col,
             ha="left", va="center", zorder=6, bbox=WBOX)
    axl.text(0.62, y - 0.30, how, fontsize=6.5, color=NEUTRAL_GRAY, ha="left",
             va="top", zorder=6, bbox=WBOX)
    axl.text(0.62, y - 0.72, answers, fontsize=6.5, color=tint(col, 0.12),
             ha="left", va="top", zorder=6, bbox=WBOX)

# the privacy boundary: between rungs (2) and (3), the only line data crosses
axl.axhline(1.24, color=CORAL, lw=0.9, ls=(0, (3.0, 2.0)), zorder=5)
# TWO SIDE TAGS, matching `fig:pa-loop`'s -- IN WORDS, NEVER BY POSITION, because
# the two figures draw the device on OPPOSITE sides of their boundary. In the
# loop the device is BELOW the line; here rungs (1) and (2) live on the device
# and sit ABOVE it, and only rung (3) crosses. A reader who learned "below = the
# device" from one figure and carried it here would read this one backwards, so
# each side says which side it is rather than relying on the reader's memory of
# a convention that is not one.
# THE RULE'S OWN LABEL IS SHORTENED TO MAKE ROOM, and the shortening is what the
# tags buy: its second clause said "nothing above it leaves the device", which
# is now the "above" tag, said in the place it applies. Neo's scoping ("in this
# schema") is kept verbatim -- that was the point of their fix 1 -- and FLAGGED
# to them because the sentence they signed off is now split across three labels.
axl.text(0.62, 1.30, "the privacy boundary, in this schema",
         # 6.5, not 6.4: at 0.88\linewidth this was the smallest type in the
         # figure and it printed 6.02 pt, a hundredth over the floor. There is
         # room on the row, so the margin is free.
         fontsize=6.5, color=CORAL, ha="left", va="bottom", style="italic",
         zorder=6, bbox=WBOX)
_tag_above = axl.text(1.6e7, 1.32, "above: on the device", fontsize=6.5,
                      color=NEUTRAL_GRAY, ha="right", va="bottom", zorder=6)
_tag_below = axl.text(1.6e7, 1.16, "below: what you may hold", fontsize=6.5,
                      color=NEUTRAL_GRAY, ha="right", va="top", zorder=6)

axl.set_xscale("log")
axl.set_xlim(0.5, 2.4e7)
# -1.32, not -1.10: the last rung's "answers ..." line sat 2.7 pt off the x
# spine (Vista measured 3.6), close enough to read as resting on it. The
# rungs are at fixed y, so opening the floor costs nothing but air.
axl.set_ylim(-1.32, 6.15)
axl.set_yticks([])
axl.tick_params(axis="x", labelsize=6.8)
axl.tick_params(axis="x", which="minor", length=0)
axl.set_xlabel("bytes per session (log scale)", fontsize=7.4)
for sp in ("left", "right", "top"):
    axl.spines[sp].set_visible(False)
# NO DECADE GRID, and removing it is what fixes Vista's "six struck lines".
# The masking was working -- every one of the six text lines carries a white
# bbox and no gridline showed through any of them -- but that is the defect
# read the other way round: SIX WHITE BOXES WERE SHREDDING EIGHT GRIDLINES into
# fragments, and a grid chopped into pieces is scruff, not a reference. It is
# also redundant here, which is what settles it: every bar carries its exact
# byte count as a direct label at its own end, and the decade ticks under the
# axis carry the scale. A stroke that survives deletion without losing
# information should not be drawn (DESIGN section 4).
axl.grid(False)
axl.text(0.0, 1.02, "(a)", transform=axl.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

# ── (b) where the record's bytes go ─────────────────────────────────────────
# display names only; the schema keys are the schema's
FAM_DISPLAY = {"identity": "version identity"}
order = sorted(FAMILIES.items(), key=lambda kv: kv[1])
fy = np.arange(len(order))
for y, (fam, b) in zip(fy, order):
    col = AMBER if fam == "health" else tint(NEUTRAL_GRAY, 0.35)
    axf.barh([y], [b], height=0.62, color=tint(col, 0.30 if fam == "health" else 0.55),
             edgecolor="none", zorder=3)
    axf.text(b + 0.9, y, "%d" % b, fontsize=6.5, color=NEUTRAL_GRAY, ha="left",
             va="center", zorder=5, bbox=WBOX)
    axf.text(-0.9, y, FAM_DISPLAY.get(fam, fam), fontsize=6.5, color=INK,
             ha="right", va="center", bbox=WBOX)
axf.set_xlim(0, max(FAMILIES.values()) * 1.42)
axf.set_ylim(-0.95, len(order) - 0.30)
axf.set_yticks([])
axf.tick_params(axis="x", labelsize=6.8)
axf.set_xlabel("bytes of the %d\\,B payload" % PAYLOAD_B, fontsize=7.4)
for sp in ("left", "right", "top"):
    axf.spines[sp].set_visible(False)
axf.grid(False)
axf.text(0.0, 1.02, "(b)", transform=axf.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")
axf.text(max(FAMILIES.values()) * 1.40, -0.80,
         "per-sensor health is the largest\nfamily, at %.0f\\,\\%% of the payload"
         % (100 * FAMILIES["health"] / PAYLOAD_B),
         fontsize=6.5, color=AMBER, ha="right", va="bottom", linespacing=1.4,
         bbox=WBOX)

# the rule's name and the "above" tag share one row: assert they do not touch,
# because all three strings are literals a later edit could lengthen.
f.canvas.draw()
_r = axl.texts[[t.get_text() for t in axl.texts].index(
    "the privacy boundary, in this schema")]
_x1 = _r.get_window_extent().transformed(axl.transData.inverted()).x1
_x0 = _tag_above.get_window_extent().transformed(axl.transData.inverted()).x0
assert _x0 > _x1 * 1.6, ("the boundary name and its 'above' tag now collide",
                         _x1, _x0)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD magnetic-disturbance attitude corpus (Laidig 2021, "
                   "CC BY 4.0), trial %s: %d samples at %.2f Hz, %.1f s"
                   % (TRIAL, N_SAMPLES, FS, DUR_S),
        "version": "book/code/ch11/broad_population.py + book/code/sim/telemetry.py",
        "license": "CC BY 4.0 (BROAD); nvmt code MIT",
        "cached_array": None,
        "note": "NO NEW CACHE, by the spec's instruction. The two numbers that "
                "could drift are COMPUTED FROM COMMITTED CODE at draw time: the "
                "raw-stream size from broad_population.load's sample count, and "
                "the session record from sim.telemetry.byte_budget() on the live "
                "SCHEMA. The schema has already moved twice this wave (35 fields "
                "/ 53 B, then 43 / 65 B, and 50 / 74 B as this renders), so a "
                "copied number would have gone stale while still looking "
                "authoritative. RUNG (2) IS A DECLARED DESIGN FIGURE, NOT A "
                "MEASUREMENT -- 8 quantities x 16 bins x 2 B -- and the drawing "
                "says so in those words. Rung (3) is labelled 'the session "
                "record', never 'the anonymized record': nothing here is "
                "anonymized, it is aggregated, and the schema carries no "
                "location at all. Sign-off owed: Sable (the ladder), Neo (the "
                "labels and where the boundary sits).",
    },
    seed=None,
    params={
        "trial": TRIAL,
        "n_samples": N_SAMPLES,
        "sample_rate_hz": float(FS),
        "duration_s": DUR_S,
        "raw_stream_bytes": RAW_B,
        "raw_stream_formula": "samples x %d channels x %d B"
                              % (N_CHANNELS, BYTES_PER_SAMPLE),
        "histogram_bytes": HIST_B,
        "histogram_is_a_design_statement": True,
        "bytes_per_session": REC_B,
        "payload_bytes": PAYLOAD_B,
        "header_bytes": HEADER_B,
        "n_fields": N_FIELDS,
        "per_family_bytes": FAMILIES,
        "raw_over_record_x": RAW_B / REC_B,
        "computed_at_draw_time": ["broad_population.load", "sim.telemetry.byte_budget"],
    },
)
