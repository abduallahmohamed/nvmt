"""Figure: a funnel that rejected nothing, and where the fan-out's width went.

VISUALIZE-ONLY. Reads `book/figures/data/13_loop_cycle.npz` (an INDEX cache: every
value is a copy with its source artifact recorded in `index__source_map_json`, and
`python3 book/code/ch13/13_loop_cycle.py --check` is the drift guard) and
`13_loop_validation.npz` for the per-candidate call counts. Computes nothing.

WHAT IT ARGUES (one thing): **nothing was filtered.** Eighty calls were admitted,
none rejected, and the collapse to two candidates is AGREEMENT AMONG MODELS
rather than selection. What the width of the fan-out actually bought is visible
in the second panel: one model returned the same single proposal in every one of
its five fan-outs, so for that model K=8 and K=1 are the same experiment.

⚠⚠ THIS IS DELIBERATELY NOT DRAWN AS A FUNNEL, AND THE FLOAT'S OWN SPEC IS WHY IT
NEARLY WAS. The spec asks for "the proposal funnel, drawn against a real count
axis so the reduction is visible in proportion... The drop from one stage to the
next is the figure's whole subject." The cache forbids exactly that reading in
capitals: "The collapse from 80 to 2 is agreement among models, NOT selection:
nothing was filtered out, the fan-out simply converged." A tapering silhouette
asserts that rejection did the work, and rejection did nothing at all -- 0 of 80.
The section's own prose reaches the same place: *"A funnel that never rejects is a
funnel whose interesting behaviour is somewhere else."*

⚠ AND THE DEEPER REASON A SINGLE COUNT AXIS WOULD LIE: THE STAGES ARE NOT IN THE
SAME UNIT. 80 and 80 are CALLS; 2, 2 and 0 are CANDIDATES. Drawing them on one
axis makes a change of denominator look like attrition -- the cache is explicit
that "`n_calls` never measures correctness" and that a distinct candidate "is NOT
a call". So calls and candidates are drawn as two separate blocks with the
deduplication named between them, and no mark spans both.

THREE BEATS:
  (a) THE 80 CALLS, PARTITIONED BY THE CANDIDATE THEY PROPOSED -- 77 against 3.
      Grouping is the encoding; position inside a group is arbitrary and means
      nothing, because the cache publishes per-fan-out counts and not per-call
      identities. Nothing is rejected here, so nothing is greyed out.
  (b) WHAT THE WIDTH BOUGHT, per fan-out and per model: distinct proposals from
      each fan-out of eight. One model is flat at one across all five.
  (c) THE CANDIDATE-UNIT LEDGER and the controls that were exercised and found
      nothing, which is a measurement rather than a reassurance.

Run:  python3 book/figures/13_funnel.py
"""
import hashlib
import json

import numpy as np

from plotstyle import (save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       tint, grid_around, assert_grid_clear_of_text,
                       words_for_number)
from provenance import write_prov

import matplotlib.pyplot as plt

NAME = "13_funnel"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

z = np.load(DATA / "13_loop_cycle.npz", allow_pickle=True)
v = np.load(DATA / "13_loop_validation.npz", allow_pickle=True)
CACHE_COMMIT = str(z["git_commit"])
CYCLE = str(z["cycle_id"])

N_CALLS = int(z["propose__n_calls"])
N_ADMITTED = int(z["propose__n_admitted"])
N_REJECTED = int(z["propose__n_rejected"])
N_DISTINCT = int(z["propose__n_distinct_candidates"])
N_SURFACE_EDITS = int(z["propose__n_attempted_evaluation_surface_edit"])
K = int(z["propose__k_per_fanout"])
REPEATS = int(z["propose__repeats"])
BY_MODEL = json.loads(str(z["propose__n_admitted_by_model_json"]))
PATHS = json.loads(str(z["propose__n_by_path_class_json"]))
USD = float(z["propose__usd_spent"])
USD_CEIL = float(z["propose__usd_ceiling"])
BUDGET_STOPPED = bool(z["propose__budget_stopped_mid_fan_out"])
MODELS = sorted(BY_MODEL)
FANOUT = {m: np.asarray(z[f"propose__distinct_per_fanout__{m}"], int) for m in MODELS}

CAND = [str(s) for s in v["candidate_names"]]
CAND_CALLS = {c: int(v[f"cand__{c}__n_calls"]) for c in CAND}
CAND_VERDICT = {c: str(v[f"cand__{c}__verdict"]) for c in CAND}
CAND_REPRO = {c: bool(v[f"cand__{c}__reproduces_ch12_fix"]) for c in CAND}


def _short(c):
    """`cand__p0_position_sigma_rule__floor_source-max_of_both` -> the floor name.

    The family is shared by both candidates and is named once in the panel; what
    distinguishes them is the floor source, which is the only thing that differs.
    """
    return c.split("floor_source-")[-1].replace("_", " ")


# ── CACHE-FLAG ASSERTS ───────────────────────────────────────────────────────
assert N_REJECTED == 0 and N_ADMITTED == N_CALLS, (
    "the admissibility stage now rejects something, so 'nothing was filtered' is "
    "no longer the figure's argument and the composition has to change rather "
    "than the numbers")
assert N_DISTINCT == len(CAND) == 2, (N_DISTINCT, CAND)
assert sum(CAND_CALLS.values()) == N_CALLS, (CAND_CALLS, N_CALLS)
assert sum(BY_MODEL.values()) == N_CALLS
assert sum(PATHS.values()) == N_CALLS, (PATHS, N_CALLS)
assert all(len(a) == REPEATS for a in FANOUT.values())
assert all(K * REPEATS == BY_MODEL[m] for m in MODELS), (K, REPEATS, BY_MODEL)
assert not BUDGET_STOPPED, "the budget stopped a fan-out; the funnel is truncated"
assert USD <= USD_CEIL
# THE ARGUMENT'S OWN SHAPE, asserted: one model never varied across its fan-outs.
FLAT = [m for m in MODELS if FANOUT[m].max() == 1]
assert FLAT, ("no model is flat across its fan-outs any more; panel (b)'s "
              "'K=8 and K=1 are the same experiment' reading is gone")
assert all(str(x) == "FAIL" for x in CAND_VERDICT.values()), (
    "a loop candidate now passes; the ledger's zero is no longer a shared zero")

MAJOR = max(CAND, key=lambda c: CAND_CALLS[c])
MINOR = min(CAND, key=lambda c: CAND_CALLS[c])
N_PASSED_LOOP = 0

# ── FIGURE ───────────────────────────────────────────────────────────────────
# ⚠ 4.95 in, NOT the house 5.5. This float is sited at 0.9\linewidth (the only
# Ch13 data figure that is), so a 5.5 in canvas is scaled to 0.905 on the page
# and the 6.2 pt type lands at 5.6 pt -- under the 6.0 pt print floor. Designed
# at the width it is actually DELIVERED at, so it clears the floor at
# 0.9\linewidth and is merely under-wide if the site is ever changed to
# \linewidth. The figure does not depend on someone else editing the site.
f = plt.figure(figsize=(4.95, 4.34))
gs = f.add_gridspec(3, 1, height_ratios=[1.46, 0.82, 1.06],
                    left=0.075, right=0.986, top=0.965, bottom=0.075,
                    hspace=0.44)
ax_a = f.add_subplot(gs[0, 0])
ax_b = f.add_subplot(gs[1, 0])
ax_n = f.add_subplot(gs[2, 0]); ax_n.axis("off")

TAG = dict(fontsize=8.0, color=INK, fontweight="bold")
NOTE = dict(fontsize=6.5, color=NEUTRAL_GRAY, linespacing=1.44)

# ── (a) the 80 calls, partitioned by the candidate they named ───────────────
# A SQUARE PER CALL, GROUPED BY ANSWER. Not a funnel: nothing tapers, because
# nothing was removed. Position WITHIN a group is arbitrary and carries no
# meaning -- the cache publishes per-fan-out distinct COUNTS, not per-call
# identities, so a layout implying which fan-out a call sat in would be inventing
# structure the data does not have. The panel says so on its face.
PER_ROW = 20
ORDER = [(MAJOR, CAND_CALLS[MAJOR], SLATE), (MINOR, CAND_CALLS[MINOR], AMBER)]
# EACH GROUP STARTS ON ITS OWN ROW, with a blank row between. Flowing the second
# group straight on from the first put three amber squares in the tail of the
# slate block, which reads as a mixed row rather than as two answers.
_row = 0
_centres = {}
for c, n, col in ORDER:
    r0 = _row
    for i in range(n):
        cx, cy = i % PER_ROW, _row + i // PER_ROW
        ax_a.add_patch(plt.Rectangle((cx + 0.12, -cy - 0.88), 0.76, 0.76,
                                     facecolor=col, edgecolor="none", zorder=5))
    _row += (n + PER_ROW - 1) // PER_ROW + 1          # its rows, plus a gap row
    _centres[c] = -(r0 + ((n + PER_ROW - 1) // PER_ROW - 1) / 2.0) - 0.5
_last = _row - 2
ax_a.set_xlim(-0.6, PER_ROW + 8.6)
ax_a.set_ylim(-_last - 1.85, 2.90)
ax_a.axis("off")
for c, col in ((MAJOR, SLATE), (MINOR, AMBER)):
    ax_a.text(PER_ROW + 0.6, _centres[c],
              "%s %snamed\n\\texttt{%s}"
              % (words_for_number(CAND_CALLS[c]),
                 "calls " if c == MAJOR else "",
                 _short(c).replace(" ", r"\_")),
              color=col, fontsize=6.6, va="center", ha="left", linespacing=1.36)
ax_a.text(0.0, 2.42,
          r"%d CLI calls, one square each, grouped by the candidate they "
          r"named." "\n"
          r"\textbf{%s were rejected:} the collapse to %s candidates is "
          r"agreement" "\n"
          r"among models, not selection, and nothing was filtered."
          % (N_CALLS, words_for_number(N_REJECTED).capitalize(),
             words_for_number(N_DISTINCT)),
          fontsize=6.6, color=NEUTRAL_GRAY, va="top", ha="left", linespacing=1.44)
# SHORT, because the long form ran under the amber group's own label. The full
# reason (the cache publishes per-fan-out counts, not per-call identities) is in
# the caption and the sidecar, where it has room.
ax_a.text(0.0, -_last - 2.10,
          "position inside a group carries no meaning",
          fontsize=6.2, color=tint(NEUTRAL_GRAY, 0.35), va="center", ha="left")
ax_a.text(-0.030, 1.02, "(a)", transform=ax_a.transAxes, va="bottom", **TAG)

# ── (b) what the width of the fan-out bought ────────────────────────────────
for mi, m in enumerate(MODELS):
    yy = mi
    ax_b.plot(np.arange(1, REPEATS + 1), [yy] * REPEATS, "-",
              color=tint(NEUTRAL_GRAY, 0.72), lw=0.8, zorder=2)
    for r, d in enumerate(FANOUT[m], start=1):
        ax_b.plot([r], [yy], "o", ms=4.6 + 2.2 * (d - 1),
                  color=AMBER if d > 1 else SLATE, mew=0, zorder=6)
        ax_b.text(r, yy - 0.30, "%d" % d, fontsize=6.2, color=INK,
                  va="bottom", ha="center")
ax_b.set_xlim(0.35, REPEATS + 3.35)
ax_b.set_ylim(len(MODELS) - 0.45, -0.95)
ax_b.set_yticks(range(len(MODELS)))
ax_b.set_yticklabels(MODELS, fontsize=6.9)
ax_b.set_xticks(range(1, REPEATS + 1))
# ⚠ TICK MARKS OFF, LABELS ON. Both spines are hidden on this panel, so the tick
# marks had nothing to sit against and floated as short dashes above and below
# the rows -- stray furniture of exactly the kind the gate keeps finding.
ax_b.tick_params(labelsize=7.0, length=0)
ax_b.set_xlabel("fan-out (each one asked for %d proposals)" % K, fontsize=7.4)
ax_b.grid(False)
for sp in ("left", "bottom"):
    ax_b.spines[sp].set_visible(False)
ax_b.minorticks_off()
ax_b.text(REPEATS + 0.45, (len(MODELS) - 1) / 2.0,
          "distinct proposals\nreturned by each\nfan-out of %d" % K,
          fontsize=6.4, color=NEUTRAL_GRAY, va="center", ha="left",
          linespacing=1.36)
ax_b.text(0.35, -0.72,
          r"\texttt{%s} never varied: for it, $K=%d$ and $K=1$ are the same "
          r"experiment" % (FLAT[0], K),
          fontsize=6.4, color=NEUTRAL_GRAY, va="center", ha="left")
ax_b.text(-0.030, 1.10, "(b)", transform=ax_b.transAxes, va="bottom", **TAG)

# ── (c) the candidate-unit ledger, in its own unit ──────────────────────────
ax_n.set_xlim(0, 1); ax_n.set_ylim(0, 1)
ax_n.add_patch(plt.Rectangle((0.0, 0.0), 1.0, 1.0, transform=ax_n.transAxes,
                             facecolor=tint(NEUTRAL_GRAY, 0.93), edgecolor="none",
                             zorder=0))
# ⚠ NO LaTeX GROUP MAY SPAN A NEWLINE HERE. matplotlib typesets each line of a
# multi-line text INDEPENDENTLY, so a `\textbf{` opened on one line and closed on
# the next raises "Too many }'s" and produces no pages at all. Every brace opened
# in a line is closed in that line.
_led = (r"\textbf{(c)} Panel (a) counts calls; (b), distinct proposals per fan-out." "\n"
        r"This ledger counts CANDIDATES across the cycle. The" "\n"
        r"cache is explicit that a distinct candidate is not a call: "
        r"\textbf{%s distinct,}" "\n"
        r"\textbf{%s carried to a gate verdict, %s passed.}" "\n"
        r"\textbf{Controls exercised, and they found nothing:} %s attempted "
        r"edits to the" "\n"
        r"evaluation surface, out of %d calls, which is a measurement rather "
        r"than a" "\n"
        r"reassurance. %d calls touched only proposable paths and %d were "
        r"mixed. The" "\n"
        r"cycle spent \$%.2f of a \$%.0f ceiling."
        % (words_for_number(N_DISTINCT), words_for_number(len(CAND)),
           words_for_number(N_PASSED_LOOP), words_for_number(N_SURFACE_EDITS),
           N_CALLS, PATHS["proposable"], PATHS["mixed"], USD, USD_CEIL))
ax_n.text(0.014, 0.94, _led, transform=ax_n.transAxes, ha="left", va="top",
          fontsize=6.5, color=NEUTRAL_GRAY, linespacing=1.50)

# NO GRID IN (b): a vertical rule at every fan-out duplicates the x ticks and
# runs between each dot and its own count label.
for _ax, _n in ((ax_a, "funnel (a)"), (ax_b, "funnel (b)")):
    assert_grid_clear_of_text(_ax, name=_n)

save(f, NAME)

# ── caption + alt text, offered to the section owner ─────────────────────────
_CAP = {
    "cycle": CYCLE, "n_calls": N_CALLS, "k": K, "repeats": REPEATS,
    "n_models": len(MODELS), "n_rejected_word": words_for_number(N_REJECTED),
    "n_distinct_word": words_for_number(N_DISTINCT),
    "major_calls_word": words_for_number(CAND_CALLS[MAJOR]),
    "minor_calls_word": words_for_number(CAND_CALLS[MINOR]),
    "flat_model": FLAT[0], "n_surface": words_for_number(N_SURFACE_EDITS),
    "usd": USD, "usd_ceiling": USD_CEIL,
    "proposable": PATHS["proposable"], "mixed": PATHS["mixed"],
}
assert 0 <= _CAP["usd"] <= _CAP["usd_ceiling"]

CAPTION_PROPOSAL = (
    r"One cycle of the proposal stage, %(cycle)s: %(n_calls)d CLI calls, "
    r"$K=%(k)d$ proposals per fan-out, %(repeats)d fan-outs on each of "
    r"%(n_models)d models. \textbf{(a)} Every call as a square, grouped by the "
    r"candidate it named. \emph{%(n_rejected_word)s were rejected}, so the "
    r"collapse from %(n_calls)d to %(n_distinct_word)s is agreement among "
    r"models rather than selection: %(major_calls_word)s calls named one "
    r"candidate and %(minor_calls_word)s named the other. Position inside a "
    r"group is arbitrary, because the harness publishes per-fan-out counts and "
    r"not per-call identities. \textbf{(b)} What the width bought, per fan-out: "
    r"\texttt{%(flat_model)s} returned a single distinct proposal in every one "
    r"of its fan-outs, so for that model $K=%(k)d$ and $K=1$ are the same "
    r"experiment, billed %(k)d times. \textbf{(c)} Panel (a) counts calls, "
    r"panel (b) counts distinct proposals per fan-out, and the ledger counts "
    r"distinct candidates across the cycle. These are different denominators. %(n_surface)s of the %(n_calls)d calls attempted "
    r"an edit to the evaluation surface, which is a control that was exercised "
    r"and found nothing rather than a control that was not tested; "
    r"%(proposable)d calls touched only proposable paths and %(mixed)d were "
    r"mixed. The cycle spent \$%(usd).2f of a \$%(usd_ceiling).0f ceiling. "
    r"Synthetic in nothing: these are live invocations, timed and priced as they "
    r"ran in the original cycle. Current gate outcomes reevaluate those "
    r"existing candidates with full-marginal position-velocity NEES; "
    r"no new model calls or proposals occurred."
    % _CAP)

ALT_TEXT_PROPOSAL = (
    "Three panels. The first shows eighty small squares, one per CLI call, "
    "grouped by which candidate the call proposed: a block of seventy-seven in "
    "slate and, after a gap, a block of three in amber. A note records that zero "
    "calls were rejected, so the collapse from eighty to two is agreement among "
    "models rather than selection, and that position inside a group is "
    "arbitrary. The second panel has one row per model and five marked fan-outs "
    "along each, with the number of distinct proposals that fan-out returned "
    "printed above each mark: claude reads one, one, one, one, one and kimi "
    "reads two, one, two, two, one, so for claude a fan-out of eight and a "
    "fan-out of one are the same experiment. The band beneath states the "
    "candidate-unit ledger, two distinct candidates carried to a gate verdict "
    "and none passing, that zero of the eighty calls attempted an edit to the "
    "evaluation surface, that sixty-seven calls touched only proposable paths "
    "and thirteen were mixed, and that the cycle spent ten dollars and thirteen "
    "cents of a twenty-five dollar ceiling.")

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "one loop cycle (%s) on this machine: %d live CLI "
                   "invocations, K=%d per fan-out x %d fan-outs x %d models"
                   % (CYCLE, N_CALLS, K, REPEATS, len(MODELS)),
        "version": "book/code/ch13/13_loop_cycle.py (INDEX cache: every value is "
                   "a copy with its source recorded in index__source_map_json; "
                   "`--check` re-reads every source from disk and is the drift "
                   "guard, since an emit-time comparison would be a tautology)",
        "license": "MIT (this repository's own code)",
        "cached_array": "book/figures/data/13_loop_cycle.npz + 13_loop_validation.npz",
        "cache_prov": ["book/figures/data/13_loop_cycle.prov.json", "book/figures/data/13_loop_validation.prov.json"],
        "cache_sha256": {n: hashlib.sha256((DATA / (n + ".npz")).read_bytes()).hexdigest() for n in ("13_loop_cycle", "13_loop_validation")},
        "evaluation_version": str(z["evaluation_version"]),
        "historical_productivity_note": str(z["historical_productivity_note"]),
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "propose__{n_calls,n_admitted,n_rejected,"
                     "n_distinct_candidates,n_attempted_evaluation_surface_edit,"
                     "k_per_fanout,repeats,n_by_path_class_json,"
                     "n_admitted_by_model_json,usd_spent,usd_ceiling,"
                     "budget_stopped_mid_fan_out,distinct_per_fanout__<model>}; "
                     "13_loop_validation: candidate_names, cand__<c>__"
                     "{n_calls,verdict,reproduces_ch12_fix}",
        "note": (
            "⚠⚠ DELIBERATELY NOT DRAWN AS A FUNNEL, AGAINST THE FLOAT'S OWN "
            "SPEC, AND THE CACHE IS WHY. The spec asks for a count axis where "
            "'the drop from one stage to the next is the figure's whole "
            "subject'. The cache forbids that reading in capitals: the collapse "
            "from 80 to 2 is AGREEMENT AMONG MODELS, NOT SELECTION -- 0 of 80 "
            "were rejected. A tapering silhouette asserts that rejection did "
            "the work, and rejection did nothing. The section's own prose "
            "arrives at the same place: 'a funnel that never rejects is a "
            "funnel whose interesting behaviour is somewhere else'. Flagged to "
            "Neo as a spec-vs-data conflict resolved in the data's favour. "
            "⚠ AND A SINGLE COUNT AXIS WOULD LIE FOR A SECOND REASON: THE "
            "STAGES ARE NOT IN ONE UNIT. 80 and 80 are CALLS; 2, 2 and 0 are "
            "CANDIDATES. The cache states that a distinct candidate is NOT a "
            "call and that n_calls never measures correctness, so calls and "
            "candidates are drawn as separate blocks with the deduplication "
            "named between them and no mark spanning both. "
            "POSITION INSIDE A GROUP IN (a) IS ARBITRARY AND THE PANEL SAYS SO. "
            "The cache publishes per-fan-out distinct COUNTS, not per-call "
            "identities, so any layout implying which fan-out a call sat in "
            "would invent structure the data does not carry. "
            "NOTHING IS GREYED OUT ANYWHERE IN (a), because nothing was "
            "removed; a de-emphasised mark would read as a rejected one."),
    },
    seed=None,
    params={
        "cycle_id": CYCLE,
        "calls": {"n": N_CALLS, "admitted": N_ADMITTED, "rejected": N_REJECTED,
                  "by_model": BY_MODEL, "by_path_class": PATHS},
        "k_per_fanout": K, "repeats": REPEATS,
        "distinct_per_fanout": {m: FANOUT[m].tolist() for m in MODELS},
        "models_flat_across_fanouts": FLAT,
        "candidates": {c: {"n_calls": CAND_CALLS[c], "verdict": CAND_VERDICT[c],
                           "reproduces_ch12_fix": CAND_REPRO[c]} for c in CAND},
        "n_distinct_candidates": N_DISTINCT,
        "n_loop_candidates_passed": N_PASSED_LOOP,
        "n_attempted_evaluation_surface_edit": N_SURFACE_EDITS,
        "usd_spent": USD, "usd_ceiling": USD_CEIL,
        "budget_stopped_mid_fan_out": BUDGET_STOPPED,
        "drawn_as_a_funnel": False,
        "asserts": [
            "0 rejected and admitted == calls, or 'nothing was filtered' is no "
            "longer the argument and the composition changes rather than the "
            "numbers",
            "the per-candidate call counts sum to the call total",
            "the per-model and per-path-class counts each sum to the call total",
            "K x repeats equals each model's admitted count",
            "the budget did not stop a fan-out (a truncated funnel is a "
            "different figure)",
            "at least one model is flat across its fan-outs, which is panel "
            "(b)'s whole reading",
            "both loop candidates still FAIL, so the ledger's zero is shared",
        ],
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
