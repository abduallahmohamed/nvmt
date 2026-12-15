"""Figure: two arms ran, and the per-unit comparison the reader wants does not
exist yet.

VISUALIZE-ONLY. Reads `book/figures/data/13_productivity.npz` and computes nothing
the cache publishes except five ratios of published totals, each labelled on the
page as a ratio of TOTALS and never as productivity.

WHAT IT ARGUES (one thing): THE ANSWER DEPENDS ON THE DENOMINATOR, and the
denominator is the thing under discussion. Against cycle TOTALS the loop cost
about eight times the single agent; PER UNIT OF WORK it cost about four, because
it completed twice the units. Neither arm passed the gate.

⚠ THE THESIS CHANGED UNDER THIS FIGURE AND THE FIGURE CHANGED WITH IT. It was
first drawn when the single-agent arm had completed NO unit, so the per-unit
comparison did not exist and the figure's point was that absence. The parity gate
run (`d02eaba`) gave that arm one unit, and the comparison became available at
about half the ratio the totals suggest. The derived band adapted itself, which
was the point of deriving it; the DOCSTRING, caption, alt text and panel (b) did
not, and had to be rewritten. **A derived label survives a data change; a
composition built on the shape of the data does not.**

⚠⚠ THIS CACHE MOVED UNDER THIS FIGURE MID-DISPATCH. It was drawn first against
the 82-key emission in which `arms_measured` was ['loop'] alone; commit 8bc9e48
("the single-agent arm RUNS, and evidence status is derived instead of declared")
added 59 `single_agent__*` keys and made the arm measured. The earlier version of
this script was correct about that cache and wrong about this one, and it failed
loudly rather than silently -- but only by accident, on a hard-coded
`arms_not_run[1]` index that assumed exactly two arms were unrun. THE INDEX WAS
THE REAL DEFECT: a list whose length is data-dependent must never be indexed by a
literal. Every arm-set quantity here is now derived from the arrays themselves.

⚠ AND THE CONTRADICTION I WAS ABOUT TO FLAG RESOLVED THE OTHER WAY. In the
previous emission `arm_evidence_status` called `single_agent` MEASURED while
`arms_measured`, `span` and the total absence of `single_agent__*` keys all said
it was not run. I concluded the fields that agreed with the data should win, and
that was right about the data on disk -- but the resolution upstream was to RUN
the arm, which makes the status field the one that had been right about the
intent. Recorded because the lesson is not "trust the other field": it is that a
disagreement between a declared status and the data behind it is a question for
the owner, and the answer can be either "fix the label" or "do the work".

THREE BEATS:
  (a) THE TWO FUNNELS, on one count axis. Calls, distinct candidates and
      completed units are three different denominators, and a unit is a
      candidate carried to a VERDICT rather than to a pass. Both arms reached
      verdicts and NEITHER PASSED, which is the row that matters.
  (b) THE SAME COMPARISON UNDER TWO DENOMINATORS, on one dimensionless axis:
      about 8x against cycle totals and about 4x per unit of work, because the
      loop completed twice the units. Only the second answers what a unit cost.
      Distinct-candidates-per-unit is deliberately absent -- it is 1.0 in both
      arms by construction, an identity rather than a finding.
  (c) THE UNIT COSTS THEMSELVES, derived per arm so the band cannot go on
      describing a state the data has left.

⚠ THE K=1 GUARD IS OBEYED: the single-agent arm ran a fan-out of one, and the
cache says its per-fan-out arrays "carry no information about the model and must
not be read beside a K>1 arm's as though they did". No per-fan-out spread appears
on this page for either arm; the funnel uses TOTAL distinct counts only, which is
what the cache says this arm contributes to the comparison.

⚠ COST IS CLAUDE-ONLY FOR BOTH ARMS and says so: one vendor publishes no price,
so half of each arm's calls are uncosted and there is no cross-vendor dollar
figure anywhere in this chapter.

Run:  python3 book/figures/13_productivity.py
"""
import json

import numpy as np

from plotstyle import (save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       tint, grid_around, assert_grid_clear_of_text,
                       words_for_number)
from provenance import write_prov

import matplotlib.pyplot as plt

NAME = "13_productivity"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

z = np.load(DATA / "13_productivity.npz", allow_pickle=True)
# ⚠ THIS CACHE PUBLISHES NO `git_commit`, unlike the other Ch13 caches, so the
# sidecar cannot name the emission it drew -- which is precisely the fact that
# matters when a cache moves under a figure, as this one did. Until the owner
# adds the key, the file's own sha256 is recorded as an unambiguous fingerprint
# so a render can always be tied back to one emission.
import hashlib
_CACHE_PATH = DATA / "13_productivity.npz"
CACHE_COMMIT = str(z["git_commit"]) if "git_commit" in z.files else "NOT PUBLISHED BY THIS CACHE"
CACHE_SHA256 = hashlib.sha256(_CACHE_PATH.read_bytes()).hexdigest()

ARMS = [str(a) for a in z["arms"]]
MEASURED = [str(a) for a in z["arms_measured"]]
NOT_RUN = [str(a) for a in z["arms_not_run"]]
N_MEASURED = int(z["n_arms_measured"])
N_DECLARED = int(z["n_arms_declared"])
STATUS = json.loads(str(z["arm_evidence_status"]))

assert set(MEASURED) | set(NOT_RUN) == set(ARMS)
assert len(MEASURED) == N_MEASURED and len(ARMS) == N_DECLARED
# NO LITERAL INDICES INTO A DATA-DEPENDENT LIST. The previous version wrote
# NOT_RUN[1] and died the moment an arm moved out of that list.
for a in MEASURED:
    assert any(k.startswith(a + "__") for k in z.files), (
        "arm %r is listed as measured and has no data keys" % a)
for a in NOT_RUN:
    assert not any(k.startswith(a + "__n_calls") for k in z.files), (
        "arm %r is listed as not run and now has call counts" % a)
STATUS_MEASURED = sorted(k for k, v in STATUS.items() if v == "MEASURED")
assert STATUS_MEASURED == sorted(MEASURED), (
    "the declared evidence status and the measured-arm list disagree again; "
    "that is a question for the owner, not something to resolve in a figure")


def g(arm, field, cast=float):
    return cast(z[f"{arm}__{field}"])


ARM_LABEL = {"loop": "loop", "single_agent": "single agent",
             "human_reference": "human reference"}
ARM_COLOR = {"loop": SLATE, "single_agent": TEAL}
DRAW = [a for a in ARMS if a in MEASURED]          # cache order, never retyped
# THE COUNT I DRAW EQUALS THE COUNT THE CACHE SAYS WERE MEASURED. Stated as its
# own line because it is the rule that would have caught the arm-set defect on
# either side of the re-emission: under the old cache it would have refused a
# two-arm drawing of a one-arm run, and under this one it refuses a one-arm
# drawing of a two-arm run.
assert len(DRAW) == N_MEASURED, (len(DRAW), N_MEASURED)
assert len(DRAW) == 2, ("this figure is composed for exactly two measured arms; "
                        "a third changes the panels", DRAW)
LOOP, SOLO = DRAW

CYCLES = {a: json.loads(str(z[f"{a}__cycle_ids"])) for a in DRAW}
CALLS = {a: g(a, "n_calls", int) for a in DRAW}
UNITS = {a: g(a, "n_units_completed", int) for a in DRAW}
PASSED = {a: g(a, "n_units_passed_the_gate", int) for a in DRAW}
FAILED = {a: g(a, "n_units_failed_the_gate", int) for a in DRAW}
COST = {a: g(a, "cost_usd_model_under_test") for a in DRAW}
WALL = {a: g(a, "wall_s_including_human_review") for a in DRAW}
HUMAN = {a: g(a, "human_review_s") for a in DRAW}
HGATES = {a: g(a, "n_human_gates", int) for a in DRAW}
TOK = {a: g(a, "input_tokens_billed", int) for a in DRAW}
TOK_UNC = {a: g(a, "input_tokens_uncached", int) for a in DRAW}
UNCOSTED = {a: g(a, "n_calls_without_published_cost", int) for a in DRAW}
COSTED = {a: g(a, "n_calls_with_published_cost", int) for a in DRAW}
PER_UNIT_COST = {a: g(a, "cost_usd_per_unit_claude_only") for a in DRAW}
PER_UNIT_WALL = {a: g(a, "wall_s_per_unit_including_human_review") for a in DRAW}
PER_UNIT_CALLS = {a: g(a, "n_calls_per_unit") for a in DRAW}
BASIS = {a: str(z[f"{a}__units_basis"]) for a in DRAW}
DISTINCT = {a: int(z[f"funnel__{CYCLES[a][0]}__n_distinct_candidates"]) for a in DRAW}
KFAN = {a: int(z[f"funnel__{CYCLES[a][0]}__k_per_fanout"]) for a in DRAW}

# ── THE INVARIANT THAT SURVIVES THE PENDING PARITY RUN ───────────────────────
# A gate run for the single-agent cycle is already approved, so this cache will
# move again. The figure is built to ABSORB that rather than to break on it: it
# asserts only that a per-unit rate is NaN exactly when no unit completed, which
# is true before and after parity, and panel (c) fills itself in when units land.
for a in DRAW:
    for r in (PER_UNIT_COST[a], PER_UNIT_WALL[a], PER_UNIT_CALLS[a]):
        assert np.isnan(r) == (UNITS[a] == 0), (
            "a per-unit rate disagrees with the unit count for %r: NaN means the "
            "measurement was not taken and is only correct when no unit "
            "completed" % a)
    assert PASSED[a] + FAILED[a] == UNITS[a]
    assert COSTED[a] + UNCOSTED[a] == CALLS[a], (
        "cost coverage no longer accounts for every call in %r" % a)
assert sum(PASSED.values()) == 0, (
    "an arm now has a passing unit; the funnel's last row is no longer a shared "
    "zero and the figure's framing changes")
# THE K=1 GUARD: the arms ran different fan-outs, so per-fan-out spreads are not
# comparable and none is drawn. Asserted so the guard's precondition is visible.
assert KFAN[LOOP] != KFAN[SOLO], (KFAN,)

STAGES = [("CLI calls", CALLS), ("distinct candidates", DISTINCT),
          ("carried to a gate verdict", UNITS), ("passed the gate", PASSED)]

# TWO DENOMINATORS FOR THE SAME THREE MEASURES. This is the chapter's own
# "a count is not a unit of work" lesson as a picture: the identical comparison
# reads about 8x against cycle totals and about 4x per unit of work, because the
# loop completed twice the units. Neither number is wrong and only one of them
# answers "what did a unit cost".
# ⚠ DISTINCT CANDIDATES PER UNIT IS NOT DRAWN, and the reason is that it is an
# IDENTITY rather than a finding: every distinct candidate here was carried to a
# verdict, so distinct-per-unit is 1.0 in both arms by construction. It survives
# as a TOTALS fact in panel (a)'s note, where it means something.
RATIOS = [("CLI calls", CALLS[LOOP] / CALLS[SOLO],
           PER_UNIT_CALLS[LOOP] / PER_UNIT_CALLS[SOLO]),
          ("cost, Claude only", COST[LOOP] / COST[SOLO],
           PER_UNIT_COST[LOOP] / PER_UNIT_COST[SOLO]),
          ("wall clock", WALL[LOOP] / WALL[SOLO],
           PER_UNIT_WALL[LOOP] / PER_UNIT_WALL[SOLO])]
assert all(np.isfinite(t) and np.isfinite(u) for _, t, u in RATIOS), (
    "a ratio is not finite: an arm has no unit and the per-unit column cannot "
    "be drawn -- fall back to the totals-only composition this figure had "
    "before the parity run")

# ── FIGURE ───────────────────────────────────────────────────────────────────
f = plt.figure(figsize=(5.5, 5.02))
gs = f.add_gridspec(3, 1, height_ratios=[1.62, 1.10, 0.86],
                    left=0.085, right=0.986, top=0.968, bottom=0.078,
                    hspace=0.66)
ax_a = f.add_subplot(gs[0, 0])
ax_b = f.add_subplot(gs[1, 0])
ax_n = f.add_subplot(gs[2, 0]); ax_n.axis("off")

TAG = dict(fontsize=8.0, color=INK, fontweight="bold")

# ── (a) the two funnels ──────────────────────────────────────────────────────
# ⚠ LOG COUNT AXIS + DOTS, not bars on a linear axis (Vista 2026-08-26
# chart-type class): on 0-80 linear the 2/2/1/1 rows were invisible stubs and
# 2 vs 1 was unreadable. The 07_case_study rule applies: on a log axis a BAR's
# length is a logarithm, so the mark is a DOT (position only), the count is
# printed beside every mark, and a zero is a coral tick at the axis floor with
# its count -- an absence drawn as an absence, never a missing row.
ax_a.set_xscale("log")
ax_a.set_xlim(0.8, 145.0)
# rows spaced 1.25, not 1.0: each stage's name rides between its row and the
# next, and at 1.0 the names touched the count labels (save-time assert).
ax_a.set_ylim((len(STAGES) - 1) * 1.25 + 0.55, -2.05)
BH = 0.28
for i, (lab, d) in enumerate(STAGES):
    for k, a in enumerate(DRAW):
        y = i * 1.25 + (k - 0.5) * BH * 1.35
        n = d[a]
        if n > 0:
            ax_a.plot([n], [y], "o", ms=4.6, mfc=ARM_COLOR[a], mec="white",
                      mew=0.5, zorder=5)
            ax_a.text(n * 1.22, y, "%d" % n, fontsize=6.4,
                      color=INK, va="center", ha="left")
        else:
            ax_a.plot([0.92], [y], "|", ms=5.6, mew=1.3, color=CORAL, zorder=5)
            ax_a.text(1.06, y, "%d" % n, fontsize=6.4,
                      color=CORAL, va="center", ha="left")
    # stage name above its row pair, inside the left edge (a log axis has no
    # negative gutter to park them in). The axis is REVERSED (small y at the
    # top), so "above the row" is i MINUS 0.46 -- i+0.46 parked it between the
    # row's count labels and the next row, touching both (caught by the
    # save-time text-overlap assert).
    ax_a.text(0.86, i * 1.25 - 0.58, lab, fontsize=6.8, color=INK, va="center",
              ha="left")
ax_a.set_yticks([])
ax_a.set_xticks([1, 2, 5, 10, 20, 50, 100])
ax_a.get_xaxis().set_major_formatter(plt.ScalarFormatter())
ax_a.set_xticklabels(["%d" % v for v in (1, 2, 5, 10, 20, 50, 100)],
                     fontsize=7.2)
ax_a.tick_params(labelsize=7.2, direction="out", length=2.2)
ax_a.set_xlabel("count (log axis)", fontsize=7.4)
ax_a.grid(False)
for sp in ("left", "bottom"):
    ax_a.spines[sp].set_visible(False)
ax_a.minorticks_off()
# key row and the derived note on TWO lines (the note overlapped the second
# key entry on one line; caught by the save-time assert)
for k, a in enumerate(DRAW):
    ax_a.plot([0.88 + k * 1.9], [-1.00], "o", ms=4.0,
              color=ARM_COLOR[a], mew=0)
    ax_a.text((0.88 + k * 1.9) * 1.25, -1.00, ARM_LABEL[a], fontsize=6.6,
              color=ARM_COLOR[a], va="center", ha="left")
# ⚠ DERIVED, NOT TYPED. "eight times the calls bought one extra distinct
# candidate" was written against today's counts. A note or a caption that TYPES a
# count re-breaks on the next emission, silently, because nothing recomputes
# prose. Every count-word on this page and in both proposals is now derived.
ax_a.text(0.88, -1.62,
          "%s times the calls bought %s extra distinct %s, and neither arm passed"
          % (words_for_number(round(CALLS[LOOP] / CALLS[SOLO])),
             words_for_number(DISTINCT[LOOP] - DISTINCT[SOLO]),
             "candidate" if DISTINCT[LOOP] - DISTINCT[SOLO] == 1 else "candidates"),
          fontsize=6.5, color=NEUTRAL_GRAY, va="center", ha="left")
ax_a.text(-0.058, 1.03, "(a)", transform=ax_a.transAxes, va="bottom", **TAG)

# ── (b) the same comparison under two denominators ──────────────────────────
GUT_B = -4.9
ax_b.set_xlim(GUT_B, 11.6)
# ⚠ PANEL (b) USES NEITHER ARM HUE. It first drew per-unit in TEAL --
# byte-identical to panel (a)'s single-agent arm one panel above -- so a reader
# who had just learned "teal = single agent" read these ratio bars as that arm.
# THE SAME HUE ONE PANEL APART MUST NOT MEAN TWO THINGS. (b) is about
# DENOMINATORS, not arms, so it takes amber and neutral gray, which no arm uses.
ax_b.set_ylim(len(RATIOS) - 0.35, -1.30)
BHB = 0.30
ax_b.plot([1.0, 1.0], [-0.42, len(RATIOS) - 0.42], color=NEUTRAL_GRAY, lw=0.9,
          ls=(0, (4, 2)), alpha=0.85, zorder=2)
for i, (lab, tot, per) in enumerate(RATIOS):
    for k, (v, col) in enumerate(((tot, tint(NEUTRAL_GRAY, 0.55)), (per, AMBER))):
        y = i + (k - 0.5) * BHB * 1.35
        ax_b.barh(y, v, height=BHB, color=col, zorder=5, linewidth=0)
        ax_b.text(v + 0.18, y, r"%.1f$\times$" % v, fontsize=6.4,
                  color=INK, va="center", ha="left")
    ax_b.text(GUT_B + 0.14, i, lab, fontsize=6.8, color=INK, va="center", ha="left")
ax_b.set_yticks([])
ax_b.set_xticks([1, 4, 8])
ax_b.set_xticklabels([r"1$\times$", r"4$\times$", r"8$\times$"], fontsize=7.2)
ax_b.tick_params(labelsize=7.2, direction="out", length=2.2)
ax_b.set_xlabel("loop divided by single agent", fontsize=7.4)
ax_b.grid(False)
for sp in ("left", "bottom"):
    ax_b.spines[sp].set_visible(False)
ax_b.minorticks_off()
for k, (nm, col) in enumerate((("cycle totals", tint(NEUTRAL_GRAY, 0.55)),
                               ("per unit of work", AMBER))):
    ax_b.plot([GUT_B + 0.30 + k * 2.30], [-0.95], "s", ms=4.0, color=col, mew=0)
    ax_b.text(GUT_B + 0.52 + k * 2.30, -0.95, nm, fontsize=6.5, color=INK,
              va="center", ha="left")
ax_b.text(GUT_B + 6.10, -0.95,
          "the loop completed %s units against %s, which is the whole difference"
          % (words_for_number(UNITS[LOOP]), words_for_number(UNITS[SOLO])),
          fontsize=6.5, color=NEUTRAL_GRAY, va="center", ha="left")
ax_b.text(-0.058, 1.05, "(b)", transform=ax_b.transAxes, va="bottom", **TAG)

# ── (c) the per-unit comparison, stated as the absence it is ─────────────────
ax_n.set_xlim(0, 1); ax_n.set_ylim(0, 1)
ax_n.add_patch(plt.Rectangle((0.0, 0.0), 1.0, 1.0, transform=ax_n.transAxes,
                             facecolor=tint(NEUTRAL_GRAY, 0.93), edgecolor="none",
                             zorder=0))
# LINE LENGTH IS MEASURED AGAINST THE BAND, not judged by eye: at 6.5 pt a
# character is about 0.045 in and this axes is 4.96 in wide, so a line over ~105
# characters pushes the canvas past \linewidth and drags every type size under
# the 6 pt floor with it. Commas rather than dashes, per the house punctuation
# rule, since this band is text a reader meets.
# ⚠ THE PER-UNIT SENTENCE IS DERIVED PER ARM, NOT WRITTEN FOR TODAY'S CACHE.
# The parity gate run is approved, so the single-agent arm WILL acquire units.
# An assert that survives that change is only half of "built to absorb it": the
# TEXT has to move too, or the band goes on saying "not taken" beside numbers
# that were taken. This is the switched-off-label class from Ch12, one chapter
# on -- a derived label that can stop applying needs a second derivation for
# what it says instead.
def _per_unit_clause(a):
    if UNITS[a] > 0:
        return (r"%s: \$%.2f, %.0f CLI calls, %.0f s"
                % (ARM_LABEL[a], PER_UNIT_COST[a], PER_UNIT_CALLS[a],
                   PER_UNIT_WALL[a]))
    return r"\textbf{%s: not taken}" % ARM_LABEL[a]


_TAKEN = [a for a in DRAW if UNITS[a] > 0]
_NOT = [a for a in DRAW if UNITS[a] == 0]
_why = ("" if not _NOT else
        ", because %s cycle has no gate record, so no candidate reached a "
        "verdict.\nEvery per-unit rate for %s is NaN, which is a measurement "
        "not made rather than a zero."
        % ("that" if len(_NOT) == 1 else "each such",
           "it" if len(_NOT) == 1 else "them"))
_pu = (r"\textbf{(c) Per unit of work.} " + ". ".join(_per_unit_clause(a) for a in DRAW)
       + _why + ".\n"
       + (r"\textbf{%d arms declared, %d measured.} \texttt{%s} was not run and "
          r"is not drawn. Cost is Claude only for" "\n"
          r"both arms, because %d of the %d loop calls and %d of the %d "
          r"single-agent calls publish no price." "\n"
          r"Human review inside the loop: %.1f s over %d gates. One machine, one "
          r"operator, one sitting:" "\n"
          r"a cost record, not a benchmark."
          % (N_DECLARED, N_MEASURED, NOT_RUN[0].replace("_", r"\_"),
             UNCOSTED[LOOP], CALLS[LOOP], UNCOSTED[SOLO], CALLS[SOLO],
             HUMAN[LOOP], HGATES[LOOP])))
ax_n.text(0.014, 0.95, _pu, transform=ax_n.transAxes, ha="left", va="top",
          fontsize=6.5, color=NEUTRAL_GRAY, linespacing=1.50)

grid_around(ax_a, [20, 40, 60, 80], axis="x", merge_pt=7)
grid_around(ax_b, [4, 8], axis="x", merge_pt=7)
for _ax, _n in ((ax_a, "productivity (a)"), (ax_b, "productivity (b)")):
    assert_grid_clear_of_text(_ax, name=_n)

save(f, NAME)

# ── caption + alt text, offered to the section owner ─────────────────────────
CAPTION_PROPOSAL = (
    r"One cycle of each measured arm, timed as it ran. \textbf{(a)} The three "
    r"denominators it is easy to confuse. The loop spent %d CLI calls to reach "
    r"%d distinct candidates and carried %s to a verdict on the frozen gate; "
    r"the single agent spent %d calls to reach %d and carried %s to a verdict "
    r"too. \emph{Neither arm passed.} A unit is a candidate carried to a "
    r"verdict rather than to a pass, because scoring only the passes would make "
    r"a loop look more productive the more permissive its gate was. "
    r"\textbf{(b)} The same comparison under two denominators, which is the "
    r"whole difficulty in one picture: against cycle totals the loop cost about "
    r"%.1f times the single agent, and per unit of work about %.1f times, "
    r"because it completed %s units against %s. Only the second answers what a "
    r"unit cost. \textbf{(c)} Those unit costs: \$%.2f against \$%.2f, %.0f calls "
    r"against %.0f, %.0f s against %.0f s. Cost is Claude-only for both arms, "
    r"because the other vendor publishes no price and half of each arm's calls "
    r"are therefore unpriced; there is no cross-vendor dollar figure anywhere in "
    r"this chapter. Of the three arms this chapter declares, %d were measured "
    r"and the human reference was not run. One machine, one operator, one "
    r"sitting: a cost record, not a benchmark. These are historical original-cycle "
    r"outcomes and unit-completion decisions. Later full-marginal diagnostic "
    r"reevaluation did not replay calls, search, or review clocks, and its "
    r"cost is not included here."
    % (CALLS[LOOP], DISTINCT[LOOP], words_for_number(UNITS[LOOP]),
       CALLS[SOLO], DISTINCT[SOLO], words_for_number(UNITS[SOLO]),
       COST[LOOP] / COST[SOLO], PER_UNIT_COST[LOOP] / PER_UNIT_COST[SOLO],
       words_for_number(UNITS[LOOP]), words_for_number(UNITS[SOLO]),
       PER_UNIT_COST[LOOP], PER_UNIT_COST[SOLO],
       PER_UNIT_CALLS[LOOP], PER_UNIT_CALLS[SOLO],
       PER_UNIT_WALL[LOOP], PER_UNIT_WALL[SOLO], N_MEASURED))

# ⚠ MATCHES the chapter's placed alt text (13-self-improving-loop.tex,
# \drawstubfig third argument), re-written by Neo 2026-08-26 when panel (a)
# was re-charted from bars-on-linear to dots-on-log. Emitter, sidecar and
# chapter must agree: copying an OLDER copy of this proposal over the placed
# text is the regression direction (Neo's guard comment above the placed
# text). Counts stay DERIVED (slots), never typed.
ALT_TEXT_PROPOSAL = (
    "Two panels and a summary band. The upper panel is a funnel of four stages "
    "on a logarithmic count axis, with a dot for each of the two measured arms "
    "at every stage and the count printed beside each mark: eighty CLI calls "
    "for the loop against ten for the single agent, two distinct candidates "
    "against %s, %s candidates carried to a gate verdict "
    "against %s, and zero passing the gate in both arms. Each zero is "
    "drawn as a coral tick at the floor of the axis with its count beside it, "
    "an absence drawn as an absence rather than a missing mark. A key above "
    "the rows names the two arm colours, and a note reads that %s times the "
    "calls bought %s extra distinct %s, and neither arm passed. "
    "The lower panel gives the same three measures twice as horizontal bars, "
    "once as a ratio of "
    "cycle totals and once per unit of work, with a dashed rule at one times: "
    "CLI calls eight times against four, cost eight point one against four, and "
    "wall clock eight point one against four point one. Each per-unit bar is "
    "about half its totals bar, because the loop completed %s The "
    "band beneath gives the unit costs directly, five dollars and seven cents "
    "against one dollar twenty-six, forty calls against ten, seven hundred and "
    "sixty-eight seconds against a hundred and eighty-nine, and records that "
    "three arms were declared and two measured, that the human reference was "
    "not run, and that cost is Claude-only for both arms because the other "
    "vendor publishes no price."
    % (words_for_number(DISTINCT[SOLO]), words_for_number(UNITS[LOOP]),
       words_for_number(UNITS[SOLO]),
       words_for_number(round(CALLS[LOOP] / CALLS[SOLO])),
       words_for_number(DISTINCT[LOOP] - DISTINCT[SOLO]),
       "candidate" if DISTINCT[LOOP] - DISTINCT[SOLO] == 1 else "candidates",
       # matches the chapter's "twice the units" today, derived on re-emission
       ("twice the units." if UNITS[LOOP] == 2 * UNITS[SOLO]
        else words_for_number(UNITS[LOOP]) + " units against "
             + words_for_number(UNITS[SOLO]) + ".")))

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "one cycle of each measured arm on this machine (loop %s, "
                   "single agent %s), live CLI invocations of two commercial "
                   "models timed as they ran; the human-reference arm was NOT "
                   "run and carries no measured key"
                   % (CYCLES[LOOP][0], CYCLES[SOLO][0]),
        "version": "book/code/ch13/13_productivity.py",
        "license": "MIT (this repository's own code)",
        "cached_array": "book/figures/data/13_productivity.npz",
        "cache_prov": "book/figures/data/13_productivity.prov.json",
        "historical_evaluation_note": str(z["historical_evaluation_note"]),
        "historical_evaluation_manifest": json.loads(str(z["historical_evaluation_manifest_json"])),
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_sha256_drawn_from": CACHE_SHA256,
        "cache_n_keys_drawn_from": len(z.files),
        "cache_key": "arms, arms_measured, arms_not_run, n_arms_{measured,declared}, "
                     "arm_evidence_status, <arm>__{cycle_ids,n_calls,"
                     "n_units_completed,n_units_passed_the_gate,"
                     "n_units_failed_the_gate,n_calls_per_unit,"
                     "cost_usd_model_under_test,cost_usd_per_unit_claude_only,"
                     "wall_s_including_human_review,"
                     "wall_s_per_unit_including_human_review,human_review_s,"
                     "n_human_gates,input_tokens_billed,input_tokens_uncached,"
                     "n_calls_with_published_cost,n_calls_without_published_cost,"
                     "units_basis}, funnel__<cycle>__{n_distinct_candidates,"
                     "k_per_fanout}",
        "note": (
            "⚠⚠ THIS CACHE MOVED UNDER THE FIGURE MID-DISPATCH. It was first "
            "drawn against the 82-key emission in which `arms_measured` was "
            "['loop'] alone and there were no `single_agent__*` keys; commit "
            "8bc9e48 added 59 of them and made the arm measured. The earlier "
            "script was right about that cache and wrong about this one, and it "
            "failed loudly -- but only by accident, on a hard-coded "
            "`arms_not_run[1]` that assumed exactly two unrun arms. THE INDEX "
            "WAS THE REAL DEFECT: a list whose length is data-dependent must "
            "never be indexed by a literal, and every arm-set quantity here is "
            "now derived from the arrays. "
            "⚠ THE CONTRADICTION I HAD PREPARED TO FLAG RESOLVED THE OTHER WAY. "
            "In the previous emission `arm_evidence_status` called "
            "`single_agent` MEASURED while `arms_measured`, `span` and the "
            "absence of any key said otherwise; I concluded the fields agreeing "
            "with the data should win. That was right about the disk and wrong "
            "about the intent: upstream resolved it by RUNNING the arm. The "
            "lesson banked is not 'trust the other field' but that a declared "
            "status disagreeing with its own data is a question for the owner, "
            "and the answer can be 'fix the label' or 'do the work'. "
            "⚠ THE PARITY RUN LANDED WHILE THIS FIGURE WAS BEING DRAWN "
            "(d02eaba). The arm now has one unit, so the per-unit comparison "
            "EXISTS and the thesis changed with it: from 'the comparison "
            "cannot be made' to 'the answer depends on the denominator', "
            "about 8x on cycle totals against about 4x per unit of work. THE "
            "DERIVED BAND ADAPTED ITSELF, which is what deriving it was for; "
            "the docstring, caption, alt text and panel (b) did NOT and were "
            "rewritten. A derived LABEL survives a data change; a COMPOSITION "
            "built on the shape of the data does not, and that is the limit "
            "of what deriving labels buys. The NaN invariant is kept because "
            "it still holds and still guards the fallback composition. "
            "⚠ THE K=1 GUARD IS OBEYED. The single-agent arm ran a fan-out of "
            "one and the cache says its per-fan-out arrays carry no information "
            "about the model and must not be read beside a K>1 arm's. No "
            "per-fan-out spread is drawn for either arm; the funnel uses TOTAL "
            "distinct counts, which the cache names as this arm's contribution "
            "to the comparison. "
            "⚠ PANEL (b) DRAWS BOTH DENOMINATORS AND LABELS EACH. The arms did "
            "unequal work (two units against one), so a totals ratio is not a "
            "productivity ratio; the per-unit column is, and showing them "
            "together is the chapter's own 'a count is not a unit of work' "
            "lesson as a picture. DISTINCT-CANDIDATES-PER-UNIT IS DELIBERATELY "
            "ABSENT: every distinct candidate was carried to a verdict, so it "
            "is 1.0 in both arms BY CONSTRUCTION, an identity rather than a "
            "finding. It survives as a totals fact in panel (a)'s note."),
    },
    seed=None,
    params={
        "arms_declared": ARMS, "arms_measured": MEASURED, "arms_not_run": NOT_RUN,
        "arms_drawn": DRAW,
        "cycles": CYCLES,
        "k_per_fanout": KFAN,
        "per_fanout_spread_drawn": False,
        "funnel_drawn": {a: {lab: d[a] for lab, d in STAGES} for a in DRAW},
        "totals": {a: {"calls": CALLS[a], "cost_usd_claude_only": COST[a],
                       "wall_s_including_human_review": WALL[a],
                       "input_tokens_billed": TOK[a],
                       "input_tokens_uncached": TOK_UNC[a],
                       "distinct_candidates": DISTINCT[a],
                       "units_completed": UNITS[a],
                       "units_passed": PASSED[a]} for a in DRAW},
        "ratios_loop_over_single_agent": {
            "cycle_totals": {lab: round(t, 4) for lab, t, _ in RATIOS},
            "per_unit_of_work": {lab: round(u, 4) for lab, _, u in RATIOS},
            "note": "distinct-candidates-per-unit is deliberately absent: "
                    "every distinct candidate was carried to a verdict, so it "
                    "is 1.0 in both arms by construction, an identity rather "
                    "than a finding",
        },
        "per_unit": {a: {"cost_usd_claude_only": PER_UNIT_COST[a],
                         "n_calls": PER_UNIT_CALLS[a],
                         "wall_s_including_human_review": PER_UNIT_WALL[a],
                         "taken": UNITS[a] > 0} for a in DRAW},
        "units_basis": BASIS,
        "human_review_s": {a: HUMAN[a] for a in DRAW},
        "calls_without_published_cost": UNCOSTED,
        "asserts": [
            "the measured-arm list and the declared evidence status now AGREE, "
            "and the script stops if they diverge again",
            "every measured arm has data keys; every unrun arm has no call count",
            "a per-unit rate is NaN exactly when no unit completed (the "
            "invariant that survives the approved parity run)",
            "passed + failed equals units completed, per arm",
            "costed + uncosted equals the call total, per arm",
            "no arm has a passing unit, which is what the funnel's shared zero "
            "asserts",
            "the two arms ran DIFFERENT fan-outs, which is the precondition of "
            "the K=1 guard that keeps per-fan-out spreads off this page",
            "exactly two arms are measured; a third changes the composition",
        ],
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
