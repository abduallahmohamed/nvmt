"""Figure: the blinded rubric, and where it disagrees with the checks.

NO FIGURE SITE EXISTS FOR THIS YET, AND I DID NOT MAKE ONE. Ch12 has three
figure sites (fig:sa-anatomy, fig:sa-harness, fig:sa-results) and placement
belongs to Edith and Neo, not to me. This drawing was asked for by name in the
dispatch, so it is built, registered and reported as AWAITING A SITE. If it is
not wanted, deleting one script and one PDF is the whole cost; what must not
happen is a float appearing in the chapter because the figure agent liked it.

REAL DATA, VISUALIZE-ONLY. Reads `book/figures/data/12_ab.npz` and computes
nothing. Panel (a) counts published per-pair integers; panel (b) looks each
disagreement's score up in those same per-pair arrays by its (task, model,
repeat) key rather than recovering it from the rounded fraction the sidecar
prints, so no arithmetic stands between the cache and the drawing.

WHAT IT ARGUES (one thing): the blinded cross-family rubric agrees with this
chapter's thesis, and it is the weaker of the two graders, which is why the
chapter leads with the mechanical checks. Panel (a) is the agreement. Panel (b)
is the price: every single disagreement between the two graders runs the same
way -- the rubric marking well a cell the checks marked down, never the other
way round -- and it runs that way for the specialized arm too. The exact
threshold and the mechanical pass count are DERIVED and printed, because an
offline rescore moved both once already.

THE RUBRIC IS DRAWN AS A DISTRIBUTION, NEVER AS A MEAN. The cache is explicit:
"REPORTED AS MEDIAN WITH QUARTILES, NOT AS A BARE MEAN. Every repeat is judged,
so each cell has R verdicts and a spread exists to report." So panel (a) draws
every judged verdict per arm as a count and marks the published median and
quartiles; the means exist in the cache and appear nowhere on the page.

THE DISAGREEMENT PANEL IS NOT A RATE PER ARM, and that restraint matters. The
specialized-arm rows sit on ONE model and on a named handful of tasks -- read
`specialized_arm_disagreement_tasks` in the sidecar rather than a number typed
here, which is how "ONE task on ONE model" survived a rescore that made it two
-- and the chapter reports them as an existence proof rather than as a rate;
drawing a per-arm disagreement rate would turn a few vivid cells into a
statistic. The panel is therefore organised by TASK, which is the unit the
cells actually share.

LAYOUT PLAN:
  (a) left. Rubric total out of nine on the x axis, count on the y, two arms as
      paired thin bars. Each arm is direct-labelled in its own colour AND the
      label carries that arm's published median with its quartiles, so the
      summary rides on the distribution instead of needing furniture of its
      own beneath the axis. Both labels are hand-placed into measured clear
      air: anchored over each arm's own tallest bar, the generic label ran east
      across the specialized arm's 61-high column.
  (b) right. One row per task that has a disagreement, as many as the cache
      carries, ordered as in it. Rubric score on a shared x axis, one mark per
      disagreeing
      comparison, stacked where cells repeat a score, coloured by arm; each
      task named BESIDE its own row rather than above it, so no label can be
      nearer the next row than its own. The count and the rate sit below the
      rows, wrapped by hand to the panel's measured width, and the panel's y
      limits are sized from that block rather than from a constant.
Z-ORDER: grid under (and stopping where the rows stop, so it does not run
through the note), bars and marks over it, labels on top.

Run:  python3 book/figures/12_judge.py
"""
import json

import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       shade, grid_around, assert_grid_clear_of_text,
                       words_for_number)
from provenance import write_prov

NAME = "12_judge"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]
GEN, SPEC = CORAL, TEAL          # same arm colours as 12_results and 12_harness

z = np.load(DATA / "12_ab.npz", allow_pickle=True)

# THE JUDGED ARMS ARE DERIVED FROM WHAT WAS ACTUALLY JUDGED, not from the
# cache's arm list. CH12-R4 added a third arm (`placebo`) that the rubric was
# NOT run on, and reading `z["arms"]` here raised a KeyError on the first
# missing per-pair array -- a loud failure, but for the wrong reason. The
# blinded rubric covers the A/B pair, so this figure asks the cache which arms
# have judgements rather than assuming every arm does.
ARMS_IN_CACHE = [str(a) for a in z["arms"]]
ARMS = [a for a in ARMS_IN_CACHE if f"judge__{a}__total_by_pair" in z.files]
ARMS_NOT_JUDGED = [a for a in ARMS_IN_CACHE if a not in ARMS]
# THE THIRD ARM IS JUDGED, AND IT STILL DOES NOT BELONG ON THIS AXIS.
# The control was scored in TWO further paired contests
# (`judge_placebo_vs_generic__*`, `judge_specialized_vs_placebo__*`), so the
# cache does carry rubric numbers for it. They are not poolable with these
# ones, and the cache proves it rather than my asserting it: the SAME arm on
# the SAME task in the SAME order scores differently depending on which
# counterpart it was judged against (generic runs 7,8,7,8... against the
# specialized arm and 8,8,8,8... against the control). A rubric total is a
# verdict on a PAIR, not a property of a response, so three arms on one score
# axis would put three judging contexts on one scale and invite exactly the
# comparison the numbers cannot support. This panel is therefore ONE pairing,
# named on its face. The comparable quantity across pairings is the preferred
# ARM, not the total; a figure built on that would be a different figure.
OTHER_PAIRINGS = sorted(
    {k.split("__")[0] for k in z.files
     if k.startswith("judge_") and "_vs_" in k and k.endswith("total_by_pair")})
assert len(OTHER_PAIRINGS) == 2, OTHER_PAIRINGS
_g = np.asarray(z["judge__generic__total_by_pair"], int)
_g2 = np.asarray(z["judge_placebo_vs_generic__generic__total_by_pair"], int)
assert not np.array_equal(_g, _g2), (
    "the two pairings now agree on the generic arm; if a rubric total has "
    "become a property of the response rather than of the pair, this panel's "
    "one-pairing scope is no longer necessary -- revisit it")
TOTALS = {a: np.asarray(z[f"judge__{a}__total_by_pair"], int) for a in ARMS}
MED = {a: float(z[f"headline__judge__{a}__median_total_of_9"]) for a in ARMS}
P25 = {a: float(z[f"headline__judge__{a}__p25_total_of_9"]) for a in ARMS}
P75 = {a: float(z[f"headline__judge__{a}__p75_total_of_9"]) for a in ARMS}
LO = {a: int(z[f"headline__judge__{a}__min_total_of_9"]) for a in ARMS}
HI = {a: int(z[f"headline__judge__{a}__max_total_of_9"]) for a in ARMS}
N_PAIRS = int(z["headline__judge__n_pairs_scored"])
N_UNPARSED = int(z["headline__judge__n_pairs_unparsed"])
N_CELLS = int(z["headline__judge__n_cells_judged"])
PREF = {"specialized": float(z["headline__judge__specialized_preferred_frac"]),
        "generic": float(z["headline__judge__generic_preferred_frac"]),
        "tied": float(z["headline__judge__tied_frac"])}
SELF_AGREE = float(z["headline__judge__self_agreement_rate_over_repeats"])
MECH_AGREE = float(z["headline__judge__mechanical_agreement_rate"])
MECH_AGREE_N = int(z["headline__judge__mechanical_agreement_n"])
N_DIS = int(z["headline__n_rubric_vs_mechanical_disagreements"])
N_CMP = int(z["headline__n_rubric_vs_mechanical_comparisons"])
DIS_RATE = float(z["headline__rubric_vs_mechanical_disagreement_rate"])
DIS = json.loads(str(z["rubric_vs_mechanical_disagreements_json"]))
RUN_DATE = str(z["run_date"])
CACHE_COMMIT = str(z["git_commit"])
R = int(z["headline__n_repeats"])

# the per-pair key, so a disagreement row can be looked up rather than derived
PAIR_TASK = [str(t) for t in z["judge_task_ids"]]
PAIR_MODEL = [str(m) for m in z["judge_arm_models"]]
PAIR_REP = np.asarray(z["judge_repeats"], int)
PAIR_IX = {(PAIR_TASK[i], PAIR_MODEL[i], int(PAIR_REP[i])): i
           for i in range(len(PAIR_TASK))}

# ── CACHE-FLAG ASSERTS ──────────────────────────────────────────────────────
assert ARMS == ["generic", "specialized"], ARMS   # the pair the rubric covers
# NO LITERAL COUNT HERE. It used to read `== 90`, and when the harness grew a
# tenth task the figure stopped rendering instead of redrawing: right instinct,
# wrong instrument. The SHAPE is what must hold -- one judged pair per cell per
# repeat, over the task and model sets the cache actually carries -- and the
# count follows from it.
JUDGED_TASKS = sorted(set(PAIR_TASK))
JUDGED_MODELS = sorted(set(PAIR_MODEL))
assert len(JUDGED_TASKS) * len(JUDGED_MODELS) == N_CELLS, (
    len(JUDGED_TASKS), len(JUDGED_MODELS), N_CELLS)
for a in ARMS:
    assert len(TOTALS[a]) == N_PAIRS
    assert TOTALS[a].min() == LO[a] and TOTALS[a].max() == HI[a]
    assert TOTALS[a].min() >= 0 and TOTALS[a].max() <= 9
assert N_UNPARSED == 0, "an unparsed judgement would make the counts a subset"
assert len(PAIR_IX) == N_PAIRS, "the (task, model, repeat) key is not unique"
assert N_CELLS * R == N_PAIRS
assert N_CMP == 2 * N_PAIRS
assert len(DIS) == N_DIS
assert np.isclose(DIS_RATE, N_DIS / N_CMP)
# THE PANEL (b) CLAIM, held by an assert -- AS THE INVARIANT, not as the answer
# it happened to have. This read `mechanical_pass_rate == 0.0`, which is not the
# claim: it is what the claim looked like while every disagreeing cell happened
# to pass nothing at all. An offline rescore (CH12-R7) moved one cell to 2 of 5
# and the figure refused to draw a finding that had not actually changed. What
# panel (b) argues is DIRECTION -- every disagreement is the rubric marking well
# what the checks marked down, none the other way -- and direction is what is
# asserted here, at the cache's own half-of-full-marks threshold. A cache
# containing one running the other way still breaks this script.
assert all(d["rubric_fraction_of_9"] - d["mechanical_pass_rate"] >= 0.5
           for d in DIS), (
    "a disagreement now runs the other way (the checks marking well what the "
    "rubric marked down); panel (b), its note and the caption all assert one "
    "direction and must be redrawn rather than relabelled")
# ...and the SIZE of the mechanical side is read off the rows rather than
# assumed, because the note and the caption both print it. `mechanical_pass_
# rate` is the CELL's rate over its R repeats (fraction of repeats that passed
# EVERY named check), not the fraction of checks one answer passed: the note
# said "passed none of its named checks", which was never what this field
# measured -- a cell at 0.0 can pass one check of three on every repeat, and
# several here do.
MECH_MAX = max(d["mechanical_pass_rate"] for d in DIS)
MECH_MAX_N = int(round(MECH_MAX * R))
assert abs(MECH_MAX * R - MECH_MAX_N) < 1e-6, MECH_MAX
# ...and the rubric side of each row is LOOKED UP, not recovered from the
# rounded fraction the sidecar prints. The fraction is then checked against it.
DIS_SCORE = []
for d in DIS:
    rep = int(str(d["judged_transcript"]).rsplit("__r", 1)[1])
    i = PAIR_IX[(d["task_id"], d["arm_model"], rep)]
    total = int(TOTALS[d["arm"]][i])
    assert abs(total / 9.0 - float(d["rubric_fraction_of_9"])) < 5e-4, d
    DIS_SCORE.append(total)
DIS_SCORE = np.asarray(DIS_SCORE, int)
assert DIS_SCORE.min() >= 5, DIS_SCORE.min()
DIS_MIN = int(DIS_SCORE.min())
# ONE SENTENCE, THREE PLACES. The note, the caption and the alt text all state
# the same finding, and the only way three copies stay true through a re-emitted
# cache is for all three to be built from the same derived clauses. `_MECH_CLAUSE`
# carries the branch: at 0 the cell never passed, and "at most none" is not
# English.
_MECH_CLAUSE = (
    "on none of its %d repeats" % R if MECH_MAX_N == 0 else
    "on at most %d of its %d repeats" % (MECH_MAX_N, R))
_MECH_CLAUSE_WORDS = (
    "on none of its %s repeats" % words_for_number(R) if MECH_MAX_N == 0 else
    "on at most %s of its %s repeats"
    % (words_for_number(MECH_MAX_N), words_for_number(R)))
# The note block is composed HERE, before the canvas, because the panel's y
# limits are sized from how many lines it has (see below). Wrapped by hand to
# the panel's own width: at 6.4 pt this panel holds about 47 characters to the
# line, which is measured, not guessed -- the first draft ran a single
# 87-character line 4.2 in wide into a 2.3 in panel and took the canvas with it.
NOTE_LINES = (
    r"all %d comparisons where the two graders" % N_DIS,
    r"disagree, %.1f\%% of %d. Every one runs the"
    % (100.0 * DIS_RATE, N_CMP),
    r"same way: the rubric gave %d or more of 9" % DIS_MIN,
    r"to a cell that passed every named check",
    r"%s." % _MECH_CLAUSE)
N_NOTE_LINES = len(NOTE_LINES)
assert max(len(l) for l in NOTE_LINES) <= 47, (
    "a note line outruns the panel's measured 47-character width")
DIS_TASKS = []
for d in DIS:
    if d["task_id"] not in DIS_TASKS:
        DIS_TASKS.append(d["task_id"])
# the arms represented, so the panel's own key is derived rather than typed
DIS_ARMS = sorted({d["arm"] for d in DIS})
assert DIS_ARMS == ["generic", "specialized"], DIS_ARMS
N_SPEC_DIS = sum(1 for d in DIS if d["arm"] == "specialized")
SPEC_DIS_TASKS = {d["task_id"] for d in DIS if d["arm"] == "specialized"}
SPEC_DIS_MODELS = {d["arm_model"] for d in DIS if d["arm"] == "specialized"}
GEN_DIS_TASKS = {d["task_id"] for d in DIS if d["arm"] == "generic"}
# THE RESTRAINT THE PANEL EXERCISES, DERIVED RATHER THAN TYPED. This read
# `len(SPEC_DIS_TASKS) == 1 and len(SPEC_DIS_MODELS) == 1` -- true of the
# nine-task run and false the moment a tenth task landed, at which point the
# figure refused to draw a fact that had simply changed. What the panel needs
# is not that the number is ONE but that the specialized rows are FEW, NAMED,
# and CONTIGUOUS, so the tag can point at them as a block: that is what is
# asserted, and the count itself is read off the data wherever it is printed.
assert SPEC_DIS_TASKS and not (SPEC_DIS_TASKS & GEN_DIS_TASKS), (
    "a task disagreeing under BOTH arms cannot be grouped into one tagged "
    "block; the panel's row order and its tag both assume it does not")
assert N_SPEC_DIS < N_DIS - N_SPEC_DIS, (N_SPEC_DIS, N_DIS)
# generic rows first, then the specialized block, so ONE tag names the colour
DIS_TASKS = ([t for t in DIS_TASKS if t not in SPEC_DIS_TASKS]
             + [t for t in DIS_TASKS if t in SPEC_DIS_TASKS])

# ── CANVAS ──────────────────────────────────────────────────────────────────
f = fig(1, 2, figsize=(5.5, 2.55), gridspec_kw=dict(width_ratios=[1.0, 1.12]))
f, (ax_a, ax_b) = f[0], f[1]
f.subplots_adjust(left=0.075, right=0.995, top=0.90, bottom=0.235, wspace=0.30)

# ══ (a) the two distributions, drawn as distributions ═══════════════════════
SCORES = np.arange(0, 10)
W = 0.40
for k, a in enumerate(("generic", "specialized")):
    col = GEN if a == "generic" else SPEC
    counts = np.array([int(np.sum(TOTALS[a] == s)) for s in SCORES])
    assert counts.sum() == N_PAIRS
    ax_a.bar(SCORES + (k - 0.5) * W, counts, width=W, color=col, alpha=0.88,
             edgecolor="none", zorder=3)
    # The direct label CARRIES THE SUMMARY, so the panel needs no separate
    # median furniture under its axis: median with quartiles, never a mean,
    # because the cache's own definition of this quantity says so.
    # BOTH LABELS ARE PLACED BY HAND, right-aligned into measured clear air.
    # Anchored over each arm's own tallest bar, the generic one ran east across
    # the specialized arm's 61-high column at 9: a two-line label is wide, and
    # "above its own bar" is not the same as "clear of every other bar".
    lx, ly = (9.7, 66.0) if k else (7.6, 26.0)
    ax_a.text(lx, ly, "%s\nmedian %g, quartiles %g and %g"
              % ({"generic": "unbriefed", "specialized": "briefed"}[a], MED[a], P25[a], P75[a]), fontsize=6.6,
              color=shade(col, 0.15), ha="right", va="bottom", zorder=6,
              linespacing=1.35)

ax_a.set_xlim(-0.9, 9.7)
ax_a.set_ylim(0, 76)
ax_a.set_xticks(SCORES)
ax_a.set_xticklabels([str(s) for s in SCORES], fontsize=6.8)
ax_a.set_xlabel("blinded rubric total, out of 9", fontsize=7.2, labelpad=1.5)
ax_a.set_ylabel("judged repeats", fontsize=7.2, labelpad=2.0)
ax_a.tick_params(labelsize=6.8, length=2.0, width=0.5, pad=1.6)
ax_a.grid(False)

# THE Y GRID IS DRAWN LAST AND CLEAR OF BOTH LABELS. One of the two direct
# labels sat in a gap and the other did not -- same figure, same edit -- because
# the gap was a happy accident of where the bars ended rather than anything the
# code arranged. Measured interruption makes it deliberate for both.
grid_around(ax_a, [10, 20, 30, 40, 50, 60, 70], axis="y", alpha=0.30)
ax_a.text(0.0, 1.0, r"(a)", transform=ax_a.transAxes, fontsize=8.0, color=INK,
          ha="left", va="bottom")
# NAME THE PAIRING ON THE FACE OF THE PANEL -- a rubric total is a verdict on a
# pair, and the cache holds two more pairings involving the control, so without
# this the axis looks like an absolute score. BOTH LINES SIT ABOVE THE AXES.
# The first version put the pairing INSIDE the panel at the top right, which is
# space the teal direct label already occupied: two strings printed through each
# other, legible only because they were different colours. Header space is
# outside the data area and belongs to nobody else.
ax_a.text(1.0, 1.0,
          "briefed against unbriefed\n%d judged repeats per arm, %d cells"
          % (N_PAIRS, N_CELLS),
          transform=ax_a.transAxes, fontsize=6.4, color=NEUTRAL_GRAY,
          ha="right", va="bottom", linespacing=1.35)

# ══ (b) every disagreement, by task ═════════════════════════════════════════
ROW = {t: i for i, t in enumerate(DIS_TASKS)}
DOTS = []        # every drawn mark, counted against the cache below
seen = {}
for d, s in zip(DIS, DIS_SCORE):
    col = GEN if d["arm"] == "generic" else SPEC
    key = (d["task_id"], s)
    n = seen.get(key, 0)
    seen[key] = n + 1
    _dx, _dy = s + (n % 3 - 1) * 0.13, ROW[d["task_id"]] + (n // 3) * 0.19
    DOTS.append((_dx, _dy))
    ax_b.plot([_dx], [_dy], marker="o", ms=4.0, mfc=col, mec="white", mew=0.5,
              zorder=4)
    ax_b.plot([], [])  # keep the cycler untouched; every colour here is explicit

# THE GAP BELOW THE ROWS IS SIZED FROM WHAT HAS TO LIVE IN IT, not chosen. It
# was a constant 2.6 rows, tuned when the note ran to four lines and four tasks
# had a disagreement; a rescore made it five of each and the fifth line would
# have hung off the bottom of the panel in silence. Row pitch is one unit, the
# note's leading is 0.42 of one, and the assert below measures the result.
NOTE_TOP = len(DIS_TASKS) + 0.45
ax_b.set_ylim(NOTE_TOP + 0.42 * (N_NOTE_LINES - 1) + 0.45, -0.85)
# THE TASK LABELS MOVE BESIDE THEIR OWN ROWS, which is a structural fix and not
# a nudge. With the label ABOVE its group and the repeats staggering DOWNWARD, a
# row's lowest sub-row ends up nearer the NEXT row's label than its own -- 0.64
# pt at the closest, which at CMYK ink spread reads as contact -- and no amount
# of leading removes the ambiguity about which row a label belongs to. Beside
# the row there is no vertical crowding to manage at all. The axis pays for it
# in width: the panel is widened and its left end left empty, and the bottom
# spine is bounded to the data so the empty half does not read as an axis with
# nothing on it.
ax_b.set_xlim(-0.15, 9.7)
ax_b.set_yticks([])
ax_b.set_xticks([5, 6, 7, 8, 9])
ax_b.set_xticks([], minor=True)        # a linear axis keeps its minor ticks
ax_b.set_xticklabels(["5", "6", "7", "8", "9"], fontsize=6.8)
ax_b.tick_params(labelsize=6.8, length=2.0, width=0.5, pad=1.6)
ax_b.spines["left"].set_visible(False)
ax_b.spines["bottom"].set_bounds(4.6, 9.4)
ax_b.grid(False)
# The scaffold stops where the rows stop, and then stops again clear of any text
# it would otherwise cross -- WHICH THE COMMENT USED TO CLAIM AND THE CODE DID
# NOT DO. Four of these five rules ran straight through the teal tag, in the
# render, for as long as the tag has existed. They escaped the clearance check
# because they are `plot` calls: `assert_axes_clear_of_text` measures GRID lines,
# ticks, spines and `axvline`/`axhline`, and a rule hand-drawn as data is none of
# those. The drawing is deferred to `_draw_scaffold()` below, after the text
# exists to be measured. Same lesson as the last three widenings of that check:
# it is the INK that has to be clear of the type, whatever artist put it there.
SCAFFOLD_X = (5, 6, 7, 8, 9)
SCAFFOLD_TOP = len(DIS_TASKS) + 0.15
ax_b.set_xlabel("blinded rubric total awarded, out of 9", fontsize=7.2,
                labelpad=1.5)
# LEFT-ALIGNED at the panel's own left edge, which makes them a row-label
# column in the house idiom (cf. fig:sa-results panel (a)) and costs panel (a)
# no width. Right-aligning them against the data instead needed a wider panel
# and pushed panel (a)'s own direct label off its left edge.
# THE TEAL DOTS GET A TAG. Coral/teal = generic/specialized is established in
# panel (a)'s direct labels and in the caption, and a figure that travels
# without its caption cannot be read here: the panel's most striking feature is
# a small teal cluster among the coral ones and nothing on THIS panel says what
# teal means. Three words, in the colour they name -- and the tag counts its own
# tasks, because it named one for as long as there was one.
_spec_row = min(ROW[t] for t in SPEC_DIS_TASKS)
# ...ABOVE the cluster and right-aligned to the panel edge. To its right the
# tag leaves the canvas (the cluster's last dot is at the axis edge); to its
# left, on the row's own line, it lands on that row's task label. Above the row
# is the only clear air, and it is genuinely clear: the row above ends three
# scores to the left.
_spec_tag = ax_b.text(9.6, _spec_row - 0.45,
                      "the briefed arm" if len(SPEC_DIS_TASKS) == 1 else
                      "the briefed arm, %d tasks" % len(SPEC_DIS_TASKS),
                      fontsize=6.4, color=shade(SPEC, 0.15), ha="right",
                      va="center")

LABELS = []
for t, i in ROW.items():
    LABELS.append(ax_b.text(-0.08, i + 0.09, t, fontsize=6.6, color=INK,
                            ha="left", va="center"))
ax_b.text(0.0, 1.0, "(b)", transform=ax_b.transAxes, fontsize=8.0, color=INK,
          ha="left", va="bottom")
# The note goes BELOW the rows; its lines are composed above.
NOTE_TEXTS = [
    ax_b.text(-0.08, NOTE_TOP + 0.42 * j, line, fontsize=6.4,
              color=NEUTRAL_GRAY, ha="left", va="center")
    for j, line in enumerate(NOTE_LINES)]

# ── MEASURED, NOT EYEBALLED ─────────────────────────────────────────────────
# Vista measured 0.64 pt between a dot cluster and the NEXT row's label when the
# labels sat above their groups. They now sit beside their own rows, which makes
# that collision structurally impossible rather than merely unlikely -- and the
# guard below is what says so, on every build, instead of me saying so once.
f.canvas.draw()
_r = f.canvas.get_renderer()


def _draw_scaffold(pad_pt=1.6):
    """The five vertical rules, cut where they would cross a text box.

    Cut, not stopped: these rules run the height of the rows and the tag is a
    hole part way down one, so a stopped rule would leave the rows below it
    without their scaffold. (A rule that ENDS at a text block gets stopped
    instead -- cf. 12_results panel (c) -- because a 3 pt stub is a speck.)
    """
    boxes = [t.get_window_extent(_r) for t in LABELS + [_spec_tag]]
    inv = ax_b.transData.inverted()
    for xv in SCAFFOLD_X:
        px = ax_b.transData.transform((xv, 0.0))[0]
        cuts = []
        for bb in boxes:
            if bb.x0 - pad_pt * f.dpi / 72.0 <= px <= bb.x1 + pad_pt * f.dpi / 72.0:
                pad = pad_pt * f.dpi / 72.0
                y_hi = inv.transform((px, bb.y1 + pad))[1]
                y_lo = inv.transform((px, bb.y0 - pad))[1]
                cuts.append((min(y_hi, y_lo), max(y_hi, y_lo)))
        cuts.sort()
        segs, y = [], -0.85
        for c0, c1 in cuts:
            if c0 > y:
                segs.append((y, min(c0, SCAFFOLD_TOP)))
            y = max(y, c1)
        if y < SCAFFOLD_TOP:
            segs.append((y, SCAFFOLD_TOP))
        for y0, y1 in segs:
            if y1 - y0 > 0.06:          # anything shorter is a speck, not a rule
                ax_b.plot([xv, xv], [y0, y1], lw=0.4, color=NEUTRAL_GRAY,
                          alpha=0.22, zorder=0)


_draw_scaffold()
f.canvas.draw()
_lab_boxes = [t.get_window_extent(_r) for t in LABELS + [_spec_tag]]
# ...and no two text blocks in the panel may overlap each other either. The tag
# was placed three times before this: past the right edge, then on top of its
# own row's label. A guard that only watched dots would have passed both.
for _i in range(len(_lab_boxes)):
    for _j in range(_i + 1, len(_lab_boxes)):
        _a, _b = _lab_boxes[_i], _lab_boxes[_j]
        assert not (_a.x0 < _b.x1 and _b.x0 < _a.x1
                    and _a.y0 < _b.y1 and _b.y0 < _a.y1), (
            "two text blocks overlap in panel (b)")
_min_pt = min((min(abs(bb.x1 - ax_b.transData.transform((x, y))[0]),
                   abs(ax_b.transData.transform((x, y))[0] - bb.x0))
               if bb.y0 - 3 <= ax_b.transData.transform((x, y))[1] <= bb.y1 + 3
               else 1e9)
              for bb in _lab_boxes for (x, y) in DOTS) * 72.0 / f.dpi
assert _min_pt >= 1.3, (
    "a dot comes within %.2f pt of a row label in panel (b); the accepted "
    "floor is 1.3 pt, below which CMYK ink spread reads as contact" % _min_pt)
# ...and the NOTE BLOCK IS INSIDE THE PANEL, measured. The line count is now
# derived from the cache (a rescore added a fifth line and a fifth row at once),
# so the only thing standing between a longer note and a line hanging off the
# bottom edge is this.
_ax_box = ax_b.get_window_extent(_r)
for _t in NOTE_TEXTS:
    _nb = _t.get_window_extent(_r)
    assert _nb.y0 >= _ax_box.y0 - 0.5 and _nb.x1 <= _ax_box.x1, (
        "the note line %r runs off the panel by %.2f pt"
        % (_t.get_text(), max(_ax_box.y0 - _nb.y0, _nb.x1 - _ax_box.x1)
           * 72.0 / f.dpi))
# ...and the drawn marks are counted against the cache, per the near-miss rule:
# a number printed beside a hardcoded structure follows the cache while the
# structure does not, so derive the count FROM what is drawn and assert it.
assert len(DOTS) == N_DIS, (len(DOTS), N_DIS)
# ...and no grid line may cross any text in either panel, checked on the render
# rather than on the order the calls happen to be in.
assert_grid_clear_of_text(ax_a, name="judge panel (a)")
assert_grid_clear_of_text(ax_b, name="judge panel (b)")
# ...AND NEITHER MAY THE HAND-DRAWN SCAFFOLD, which that check cannot see (it is
# `plot` data, not furniture). Measured on the render, over the same text boxes
# the cutter used, so the cut is proved rather than assumed.
for _ln in ax_b.lines:
    _xd = _ln.get_xdata()
    if len(_xd) != 2 or _xd[0] != _xd[1] or _xd[0] not in SCAFFOLD_X:
        continue
    _p0 = ax_b.transData.transform((_xd[0], _ln.get_ydata()[0]))
    _p1 = ax_b.transData.transform((_xd[1], _ln.get_ydata()[1]))
    for _bb in _lab_boxes:
        assert not (_bb.x0 <= _p0[0] <= _bb.x1
                    and min(_p0[1], _p1[1]) < _bb.y1
                    and _bb.y0 < max(_p0[1], _p1[1])), (
            "a scaffold rule at %g crosses the text %r"
            % (_xd[0], [t.get_text() for t in LABELS + [_spec_tag]]))

save(f, NAME)

CAPTION_PROPOSAL = (
    r"The second grader, and the reason it is second. (a) Every one of the %d "
    r"judged repeats per arm, scored 0--9 by a blinded cross-family rubric "
    r"across %d cells, with each arm's published median and quartiles printed "
    r"in its own direct label; the means exist in the cache and are "
    r"deliberately not drawn, because a mean of nine hides a cell whose "
    r"repeats split. The rubric prefers the briefed arm on %.0f\%% of "
    r"pairs and the unbriefed arm on %.0f\%%, and it picks the same arm on all "
    r"%d repeats of a cell only %.0f\%% of the time. (b) Every comparison "
    r"where the rubric and the mechanical checks disagree: %d of %d, %.1f\%%, "
    r"and all of them run the same way, with the rubric awarding %s or more "
    r"marks out of nine to a cell that passed every named check %s. "
    r"The %d briefed-arm comparisons belong to %s %s on %s model and are "
    r"reported as an existence proof rather than as a rate. Overall the judge "
    r"matches the mechanical verdict on %.1f\%% of %d judged repeats, which "
    r"is why this chapter leads with the checks. Data: "
    r"\texttt{book/figures/data/12\_ab.npz}. "
    r"Source: \texttt{book/figures/12\_judge.py}."
    % (N_PAIRS, N_CELLS, 100 * PREF["specialized"], 100 * PREF["generic"], R,
       100 * SELF_AGREE, N_DIS, N_CMP, 100 * DIS_RATE,
       words_for_number(DIS_MIN), _MECH_CLAUSE_WORDS, N_SPEC_DIS,
       words_for_number(len(SPEC_DIS_TASKS)),
       "task" if len(SPEC_DIS_TASKS) == 1 else "tasks",
       words_for_number(len(SPEC_DIS_MODELS)),
       100 * MECH_AGREE, MECH_AGREE_N)
)
# EVERY NUMBER IN THIS BLOCK IS SPELLED OUT, WHICH IS EXACTLY HOW A STALE COUNT
# SURVIVES A RE-EMISSION: "the four tasks" and "five, on a single task" read as
# prose, not as data, and nothing checks them -- both went false the moment an
# offline rescore moved a cell. They are generated from the cache now, the two
# published medians included.
ALT_TEXT_PROPOSAL = (
    "Two panels. The left panel is a pair of count distributions of a blinded "
    "rubric's total out of nine, one bar per integer score for each arm. The "
    "briefed arm piles up at nine and the unbriefed arm spreads from zero to "
    "nine with its largest group in the middle. Each arm's label carries its "
    "own published median and quartiles: %s for the briefed arm and %s "
    "for the unbriefed one. The right panel has one row for each of "
    "the %s tasks where the rubric and the mechanical checks disagree, with "
    "a dot for every disagreeing comparison placed at the rubric score it was "
    "awarded. Every dot lies at %s or above, and every one of them "
    "belongs to a cell that passed every named check %s; most "
    "are unbriefed-arm comparisons and %s, on %s %s and %s model, are "
    "briefed-arm comparisons."
    % (words_for_number(MED["specialized"]), words_for_number(MED["generic"]),
       words_for_number(len(DIS_TASKS)), words_for_number(DIS_MIN),
       _MECH_CLAUSE_WORDS, words_for_number(N_SPEC_DIS),
       words_for_number(len(SPEC_DIS_TASKS)),
       "task" if len(SPEC_DIS_TASKS) == 1 else "tasks",
       words_for_number(len(SPEC_DIS_MODELS)))
)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "the blinded cross-family rubric over the same 180 live CLI "
                   "invocations as fig:sa-results, run %s. Kimi judges the "
                   "Claude arm's pairs and Claude judges the Kimi arm's, arm "
                   "labels hidden, order set by a seeded shuffle." % RUN_DATE,
        "version": "book/code/ch12/12_ab_stats.py; judgements in "
                   "book/code/ch12/judgements.json",
        "license": "MIT (this book's own repository)",
        "cached_array": "book/figures/data/12_ab.npz",
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "judge__<arm>__total_by_pair, judge_task_ids, "
                     "judge_arm_models, judge_repeats, "
                     "headline__judge__<arm>__median/p25/p75/min/max_total_of_9, "
                     "headline__judge__n_pairs_scored/_n_pairs_unparsed/"
                     "_n_cells_judged/_specialized_preferred_frac/"
                     "_generic_preferred_frac/_tied_frac/"
                     "_self_agreement_rate_over_repeats/_mechanical_agreement_"
                     "rate/_mechanical_agreement_n, "
                     "headline__n_rubric_vs_mechanical_disagreements/"
                     "_comparisons, headline__rubric_vs_mechanical_"
                     "disagreement_rate, rubric_vs_mechanical_disagreements_json",
        "note": "NO FIGURE SITE EXISTS FOR THIS YET AND NONE WAS CREATED. "
                "Placement belongs to the editor and the section owner; this "
                "was asked for by name in the dispatch, so it is built and "
                "registered as AWAITING A SITE. THE RUBRIC IS DRAWN AS A "
                "DISTRIBUTION AND NEVER AS A MEAN, because the cache's own "
                "definition of judge_total_of_9 requires the median with "
                "quartiles; both means are in the cache and appear nowhere on "
                "the page. PANEL (b) LOOKS EACH SCORE UP rather than "
                "recovering it from the rounded fraction the sidecar prints: "
                "the (task, model, repeat) key indexes the per-pair arrays, "
                "and the sidecar's fraction is then checked against the "
                "looked-up integer. THE ONE-DIRECTIONAL FINDING IS ASSERTED "
                "AS A DIRECTION, not as the value it happened to take: the "
                "rubric side exceeds the mechanical side by at least the "
                "cache's own half-of-full-marks threshold on every row, so a "
                "re-emitted cache containing one running the other way breaks "
                "this script instead of leaving the drawing to tell a story it "
                "no longer has. The earlier form asserted that the mechanical "
                "pass rate was exactly zero, which is not the claim, and an "
                "offline rescore (CH12-R7) that lifted one cell off zero "
                "stopped the render over a finding that had not changed. AND "
                "THE PANEL IS ORGANISED BY TASK, NOT BY ARM, deliberately: the "
                "specialized-arm comparisons sit on one model and on the "
                "tasks named in `specialized_arm_disagreement_tasks`, which "
                "the chapter reports as an existence proof, and a per-arm "
                "disagreement rate would turn a few vivid cells into a "
                "statistic.",
    },
    seed=None,
    params={
        "status": "AWAITING A FIGURE SITE (Edith/Neo own placement)",
        "arms_in_cache": ARMS_IN_CACHE,
        "arms_judged_and_drawn": ARMS,
        "arms_in_cache_with_no_judgements": ARMS_NOT_JUDGED,
        "other_pairings_in_cache_not_drawn": OTHER_PAIRINGS,
        "why_the_control_is_not_on_this_axis":
            "SCOPE, and it is forced by the data rather than chosen. The "
            "control IS judged, in two further paired contests. A rubric total "
            "is a verdict on a PAIR, not a property of a response: the same "
            "arm on the same task in the same order scores differently "
            "depending on its counterpart (generic 7,8,7,8... against the "
            "specialized arm; 8,8,8,8... against the control). Pooling three "
            "arms onto one score axis would put three judging contexts on one "
            "scale. This panel is one pairing and says so on its face; an "
            "assert fails if the pairings ever agree, which would mean the "
            "scope is no longer needed. The quantity that IS comparable across "
            "pairings is the preferred ARM, not the total -- a different "
            "figure, offered to Neo and Maestro rather than smuggled in here.",
        "n_judged_pairs_per_arm": N_PAIRS,
        "n_cells_judged": N_CELLS,
        "median_total_of_9": MED,
        "p25_total_of_9": P25,
        "p75_total_of_9": P75,
        "preferred_fraction": PREF,
        "self_agreement_rate_over_repeats": SELF_AGREE,
        "mechanical_agreement_rate": MECH_AGREE,
        "mechanical_agreement_n": MECH_AGREE_N,
        "n_disagreements": N_DIS,
        "n_comparisons": N_CMP,
        "disagreement_rate": DIS_RATE,
        "disagreement_tasks_in_drawn_order": DIS_TASKS,
        "n_specialized_arm_disagreements": N_SPEC_DIS,
        "specialized_arm_disagreement_tasks": sorted(SPEC_DIS_TASKS),
        "specialized_arm_disagreement_models": sorted(SPEC_DIS_MODELS),
        "min_rubric_total_among_disagreements_of_9": DIS_MIN,
        "max_mechanical_pass_count_among_disagreeing_cells": MECH_MAX_N,
        "what_mechanical_pass_rate_measures":
            "THE CELL'S RATE OVER ITS REPEATS, AND THE OLD WORDING SAID "
            "OTHERWISE. `mechanical_pass_rate` in "
            "`rubric_vs_mechanical_disagreements_json` is the fraction of a "
            "CELL's %d repeats that passed EVERY named check -- not the "
            "fraction of checks one answer passed. The note and the caption "
            "read 'passed none of its named checks', which is a stronger claim "
            "than the field supports and was false even while every row sat at "
            "zero: a cell at zero can pass one check of three on every repeat, "
            "and several of these do. Both now state the cell's pass count out "
            "of %d, derived." % (R, R),
        "means_not_drawn": {
            a: float(z[f"headline__judge__{a}__mean_total_of_9"]) for a in ARMS},
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
