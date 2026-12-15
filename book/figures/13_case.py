"""Figure: one loop cycle walked end to end on a real failure packet.

VISUALIZE-ONLY. Reads `book/figures/data/13_loop_cycle.npz`, the INDEX cache whose
every value is a copy with its source artifact recorded in
`index__source_map_json`, and whose drift guard is
`python3 book/code/ch13/13_loop_cycle.py --check` (an emit-time comparison would
be a tautology, because the value was copied from the object it would be compared
against). The per-start validation arrays come from `13_loop_validation.npz`.
Computes nothing.

WHAT IT ARGUES (one thing): all four stages did their job, and the cycle still
ends in nothing shippable. Detect found it, propose converged on two repairs,
validation cured every start of the failure, and the gate -- on seeds nothing was
tuned against -- refused all five candidates.

⚠⚠ THE TWO POPULATIONS ARE KEPT APART ON THE PAGE, because the cache keeps them
apart in capitals: `gate288__*` are verdicts over the 288 starts the candidates
were VALIDATED on, and `gate__*` are over the 216 HELD-OUT starts. They are
different populations and no panel mixes them. The validate panel is 288; the
gate panel is 216, and each says its own n.

⚠⚠ THE PIN WAS NOT USED, AND NOTHING HERE MAY IMPLY IT WAS. The design called for
TWO independent controls on the holdout -- a pinned pre-diagnosis worktree and
tool denial -- and ONE held: `controls__pin_used` is False,
`controls__sandbox_pinned` is False, and `controls__holdout_carried_by` is "tool
denial". The holdout survives on the stronger control, but a control that was
DESIGNED is not a control that RAN. The gate panel therefore names tool denial
alone, and the count it prints is `n_rules_mechanically_enforced` against
`n_rules_total`, which is the honest pair.

⚠ DETECT FIRED ON MORE STARTS THAN FAILED, and the panel draws the gap rather
than hiding it: the truth-free gate fires on 38 starts while 34 never settle, and
the 4-start difference is sessions that tripped the detector and recovered. That
gap is the honest answer to "would a fleet have caught this" -- yes, with that
many extra alarms.

FOUR STAGES, ONE ROW EACH, each in its own unit and with its own n:
  DETECT   288 starts -> 34 never settle; the truth-free gate fires on 38.
  PROPOSE  80 calls -> 2 distinct candidates, 0 rejected (see `fig:sl-funnel`).
  VALIDATE 288 starts per candidate: baseline 34 never-settling -> 0 under both.
  GATE     216 held-out starts, 5 candidates -> 0 pass.

Run:  python3 book/figures/13_case.py
"""
import hashlib
import json

import numpy as np

from plotstyle import (save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       tint, grid_around, assert_grid_clear_of_text,
                       words_for_number)
from provenance import write_prov

import matplotlib.pyplot as plt

NAME = "13_case"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

z = np.load(DATA / "13_loop_cycle.npz", allow_pickle=True)
v = np.load(DATA / "13_loop_validation.npz", allow_pickle=True)
CACHE_COMMIT = str(z["git_commit"])
CYCLE = str(z["cycle_id"])

D_STARTS = int(z["detect__n_starts"])
D_NEVER = int(z["detect__n_never_settled"])
D_FIRED = int(z["detect__n_starts_truth_free_gate_fired"])
D_RECOVERED = int(z["detect__n_starts_fired_but_recovered"])
D_GATES = int(z["detect__n_gates_fired"])
D_GATES_IND = int(z["detect__n_gates_fired_independent"])

P_CALLS = int(z["propose__n_calls"])
P_REJECTED = int(z["propose__n_rejected"])
P_DISTINCT = int(z["propose__n_distinct_candidates"])

V_N = int(z["validate__n_candidates"])
V_BASE_NEVER = int(z["validate__baseline_n_never_settled"])
V_CAND = [str(s) for s in z["validate__candidate_names"]]
V_NEVER = {c: int(z[f"validate__{c}__n_starts_never_settled"]) for c in V_CAND}
V_STARTS = int(v[f"cand__{V_CAND[0]}__seg__all__n_starts"])
V_DISTINCT_STARTS = int(v[f"cand__{V_CAND[0]}__seg__all__n_distinct_starts"])

G_GATED = int(z["gate__n_candidates_gated"])
G_PASSED = int(z["gate__n_candidates_passed"])
G_HOLDOUT = int(z["gate__n_holdout_starts"])
G_NAMES = [str(s) for s in z["gate__candidate_names"]]
G_VERDICTS = [str(s) for s in z["gate__verdicts"]]
G_FAILED = {n: int(z[f"gate__{n}__n_gates_failed"]) for n in G_NAMES}

C_PIN = bool(z["controls__pin_used"])
C_SANDBOX = bool(z["controls__sandbox_pinned"])
C_CARRIED = str(z["controls__holdout_carried_by"])
C_RULES = int(z["controls__n_rules_total"])
C_ENFORCED = int(z["controls__n_rules_mechanically_enforced"])

# ── CACHE-FLAG ASSERTS ───────────────────────────────────────────────────────
assert D_FIRED - D_NEVER == D_RECOVERED, (
    "the fired/never-settled gap is no longer the recovered count; the detect "
    "row draws that gap as its own segment")
assert V_BASE_NEVER == D_NEVER, (V_BASE_NEVER, D_NEVER)
assert all(V_NEVER[c] == 0 for c in V_CAND), (
    "a candidate no longer cures every start; the validate row's zero is the "
    "row's whole content")
assert V_STARTS == D_STARTS and V_DISTINCT_STARTS < V_STARTS, (
    "the sweep's resolution changed: any sentence quoting 288 owes the 208")
assert G_PASSED == 0 and len(G_NAMES) == len(G_VERDICTS) == G_GATED
assert all(x == "FAIL" for x in G_VERDICTS)
assert P_REJECTED == 0 and P_DISTINCT == V_N == len(V_CAND)
# ⚠⚠ THE HOLDOUT CONTROL. Asserted so that no re-emission can quietly turn the
# pin on without this figure's gate row changing with it.
assert not C_PIN and not C_SANDBOX, (
    "the pin is now recorded as used; the gate row names tool denial ALONE and "
    "must be rewritten rather than re-rendered")
assert C_CARRIED == "tool denial", C_CARRIED
assert C_ENFORCED < C_RULES, (C_ENFORCED, C_RULES)

STAGES = [
    ("DETECT", "%d starts" % D_STARTS,
     [(D_NEVER, CORAL, "%s never settle" % words_for_number(D_NEVER)),
      (D_RECOVERED, AMBER, "%s fired and recovered" % words_for_number(D_RECOVERED)),
      (D_STARTS - D_FIRED, tint(NEUTRAL_GRAY, 0.80), "")],
     r"truth-free gate: %d starts; %s nonredundant gate definitions fired"
     % (D_FIRED, words_for_number(D_GATES_IND))),
    ("PROPOSE", "%d calls" % P_CALLS,
     [(P_CALLS, SLATE, "%s rejected" % words_for_number(P_REJECTED))],
     r"converge on %s distinct candidates: agreement, not selection"
     % words_for_number(P_DISTINCT)),
    ("VALIDATE", "%d starts, per candidate" % D_STARTS,
     [(V_BASE_NEVER, CORAL, "%s under the baseline" % words_for_number(V_BASE_NEVER)),
      (D_STARTS - V_BASE_NEVER, tint(NEUTRAL_GRAY, 0.80), "")],
     r"both candidates take it to %s of %d (%d distinct runs)"
     % (words_for_number(0), D_STARTS, V_DISTINCT_STARTS)),
    ("GATE", "%d held-out starts" % G_HOLDOUT,
     [(G_GATED, CORAL, "all %s candidates failed, %s passed"
       % (words_for_number(G_GATED), words_for_number(G_PASSED)))],
     r"on seeds no candidate was tuned against; holdout carried by %s alone"
     % C_CARRIED),
]

# ── FIGURE ───────────────────────────────────────────────────────────────────
f = plt.figure(figsize=(5.5, 3.78))
gs = f.add_gridspec(2, 1, height_ratios=[2.42, 0.80],
                    left=0.012, right=0.988, top=0.972, bottom=0.030,
                    hspace=0.10)
ax = f.add_subplot(gs[0, 0])
ax_n = f.add_subplot(gs[1, 0]); ax_n.axis("off")

TAG = dict(fontsize=8.0, color=INK, fontweight="bold")

# ── the four stages, one row each, each bar in ITS OWN unit ─────────────────
# ⚠ EVERY ROW IS NORMALISED TO ITS OWN n AND SAYS SO. The four stages count
# different things -- starts, calls, starts again, candidates -- so a shared
# count axis would put 288 beside 5 and invite a reading of attrition across
# units that do not compose. Each bar is the full width of its own population,
# partitioned; the population is named at the left of the row.
# ⚠ THE ROW NOTE GOES UNDER ITS BAR, NOT BESIDE IT. Beside it, each note needed
# 3.4 in in a 1.3 in column and dragged the canvas to 575 pt -- 45 % over
# \linewidth, which would have put every label under the 6 pt floor. Under the
# bar it has the full width and the bars get wider too.
BAR_L, BAR_R = 0.232, 0.985
ax.set_xlim(0, 1); ax.set_ylim(len(STAGES) - 0.44, -0.98)
for i, (name, unit, segs, note) in enumerate(STAGES):
    total = sum(n for n, _, _ in segs)
    x = BAR_L
    _labelled = []
    for n, col, lab in segs:
        w = (BAR_R - BAR_L) * n / total
        ax.add_patch(plt.Rectangle((x, i - 0.115), w, 0.23, facecolor=col,
                                   edgecolor="none", zorder=5))
        if lab:
            _labelled.append((x + w / 2.0, col, lab))
        x += w
    # TWO TIERS ABOVE THE BAR for a row with two labelled segments: the marks
    # they name are 34 and 4 of 288, so no horizontal arrangement separates
    # them. Each is anchored right of its own segment and tied back with a
    # leader, so the tie survives however thin the mark is.
    # ⚠ TIER ORDER IS BY POSITION, RIGHTMOST LOWEST, AND THAT IS A LINE-HYGIENE
    # RULE RATHER THAN a preference. Tiers assigned in segment order put the
    # RIGHTMOST segment's leader on the UPPER tier, so it rose vertically
    # straight through the lower label's text -- visible only in the built page,
    # not in the figure-level check. Giving the rightmost segment the tier
    # NEAREST the bar puts every upper leader to the LEFT of the text it used to
    # cross, and no leader can reach a label again.
    _labelled.sort(key=lambda t: -t[0])
    for _lab_i, (cx, col, lab) in enumerate(_labelled):
        y1 = i - (0.235 + 0.185 * _lab_i)
        ax.plot([cx, cx], [i - 0.135, y1], color=col, lw=0.7, zorder=6)
        ax.plot([cx, cx + 0.013], [y1, y1], color=col, lw=0.7, zorder=6)
        _t = ax.text(cx + 0.019, y1, lab, fontsize=6.3, color=col,
                     va="center", ha="left")
        # and the rule is then CHECKED, not trusted: every leader above this one
        # must sit left of where this label's text begins.
        for _cx2, _, _ in _labelled[_lab_i + 1:]:
            assert _cx2 < cx + 0.019, (name, lab, _cx2, cx)
    ax.text(BAR_L - 0.012, i - 0.055, name, fontsize=7.0, color=INK,
            va="center", ha="right", fontweight="bold")
    # a one-line unit is centred where it always was; a MULTI-LINE unit is
    # anchored by its TOP and started higher, so it grows downward into free
    # space instead of upward into the row's own name.
    _multi = "\n" in unit
    ax.text(BAR_L - 0.012, i + (0.055 if _multi else 0.105), unit,
            fontsize=6.2, color=NEUTRAL_GRAY, linespacing=1.32,
            va="top" if _multi else "center", ha="right")
    ax.text(BAR_L, i + 0.285, note, fontsize=6.3, color=NEUTRAL_GRAY,
            va="center", ha="left")
ax.axis("off")
ax.text(0.012, -0.80,
        r"One cycle, %s, walked end to end. Every row is the whole of its own "
        r"population, named at its left." "\n"
        r"The four stages count different things, so no bar is comparable with "
        r"the one above it."
        % CYCLE,
        fontsize=6.5, color=NEUTRAL_GRAY, va="center", ha="left", linespacing=1.44)

# ── the band: what the gate refused, and which control actually held ────────
ax_n.set_xlim(0, 1); ax_n.set_ylim(0, 1)
ax_n.add_patch(plt.Rectangle((0.0, 0.0), 1.0, 1.0, transform=ax_n.transAxes,
                             facecolor=tint(NEUTRAL_GRAY, 0.93), edgecolor="none",
                             zorder=0))
_band = (r"\textbf{The gate refused all %s.} %s from this cycle and %s from the "
         r"classical tuner, failing" "\n"
         r"between %d and %d of the %d rungs. The two 288-start verdicts and "
         r"these %d held-out verdicts are" "\n"
         r"DIFFERENT populations and are not mixed here." "\n"
         r"\textbf{One control held, not two.} The design called for a pinned "
         r"pre-diagnosis worktree AND tool" "\n"
         r"denial; the pin was \textbf{not used}, so the holdout rests on tool "
         r"denial alone, and %d of the %d" "\n"
         r"rules were mechanically enforced. A control that was designed is not "
         r"a control that ran."
         % (words_for_number(G_GATED), words_for_number(P_DISTINCT).capitalize(),
            words_for_number(G_GATED - P_DISTINCT),
            min(G_FAILED.values()), max(G_FAILED.values()),
            int(v[f"cand__{V_CAND[0]}__n_gates_evaluated"]), G_HOLDOUT,
            C_ENFORCED, C_RULES))
ax_n.text(0.014, 0.94, _band, transform=ax_n.transAxes, ha="left", va="top",
          fontsize=6.5, color=NEUTRAL_GRAY, linespacing=1.50)

assert_grid_clear_of_text(ax, name="case stages")

save(f, NAME)

# ── caption + alt text, offered to the section owner ─────────────────────────
_CAP = {
    "cycle": CYCLE, "d_starts": D_STARTS, "d_never": D_NEVER, "d_fired": D_FIRED,
    "d_recovered_word": words_for_number(D_RECOVERED),
    "d_ind": D_GATES_IND, "d_gates": D_GATES,
    "d_gates_word": words_for_number(D_GATES),
    "d_ind_word": words_for_number(D_GATES_IND),
    "d_ind_word_cap": words_for_number(D_GATES_IND).capitalize(),
    "p_calls": P_CALLS, "p_distinct_word": words_for_number(P_DISTINCT),
    "p_rejected_word": words_for_number(P_REJECTED),
    "v_distinct_starts": V_DISTINCT_STARTS,
    "g_holdout": G_HOLDOUT, "g_gated_word": words_for_number(G_GATED),
    "g_passed_word": words_for_number(G_PASSED),
    "c_carried": C_CARRIED, "c_enforced": C_ENFORCED, "c_rules": C_RULES,
}

CAPTION_PROPOSAL = (
    r"One loop cycle, %(cycle)s, walked end to end on the failure packet of "
    r"\cref{ch:specialized-agents}. Each row is the whole of its own population "
    r"and the populations differ, so no bar is comparable with the bar above it. "
    r"\textbf{Detect:} of %(d_starts)d starts, %(d_never)d never settle, and the "
    r"truth-free gate fires on %(d_fired)d, the difference being sessions that "
    r"tripped the detector and recovered. All %(d_ind_word)s nonredundant gate definitions "
    r"fire; the remaining non-control gate "
    r"is exactly the same statistic as one of them, so counting it as "
    r"separate evidence would be a monitor talking itself into confidence. "
    r"This count removes duplicate definitions; it does not establish statistical independence. "
    r"That gap is the honest answer to whether a fleet "
    r"would have caught this: yes, with that many extra alarms. "
    r"\textbf{Propose:} %(p_calls)d calls, %(p_rejected_word)s rejected, "
    r"converging on %(p_distinct_word)s distinct candidates, which is agreement "
    r"among models rather than selection. \textbf{Validate:} both candidates "
    r"take the sweep from %(d_never)d never-settling starts to none, over all "
    r"%(d_starts)d starts, of which %(v_distinct_starts)d are distinct runs. "
    r"\textbf{Gate:} on %(g_holdout)d held-out starts that no candidate was "
    r"tuned against, %(g_gated_word)s candidates were judged and "
    r"%(g_passed_word)s passed. The two 288-start verdicts and these held-out "
    r"verdicts are different populations and are not mixed. The holdout is "
    r"carried by %(c_carried)s alone: the design called for a pinned "
    r"pre-diagnosis worktree as well, and it was not used, so "
    r"%(c_enforced)d of the %(c_rules)d rules were mechanically enforced. A "
    r"control that was designed is not a control that ran. Proposal counts "
    r"and costs retain the original cycle; validation and gate results "
    r"reevaluate its existing candidates using full-marginal position-velocity "
    r"NEES under the original thresholds. No new proposals or search occurred."
    % _CAP)

ALT_TEXT_PROPOSAL = (
    "Four stacked rows, one per stage of the loop, each drawn as a single "
    "horizontal bar spanning the whole of that stage's own population, with the "
    "population named at the left. Detect: two hundred and eighty-eight starts, "
    "of which a coral segment of thirty-four never settle and an amber segment "
    "of four tripped the detector and recovered, the rest in grey. Propose: "
    "eighty calls in one unbroken slate bar, marked zero rejected. Validate: two "
    "hundred and eighty-eight starts per candidate, with the baseline's "
    "thirty-four never-settling starts in coral, annotated that both candidates "
    "take it to none. Gate: five candidates on two hundred and sixteen held-out "
    "starts, the whole bar coral, marked zero of five pass. A band beneath "
    "records that the five candidates failed between five and twenty of the "
    "twenty-one rungs, that the two validation-population verdicts and the "
    "held-out verdicts are different populations and are not mixed, and that one "
    "control held rather than two: the pin was not used, so the holdout rests on "
    "tool denial alone and three of the four rules were mechanically enforced.")

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "one loop cycle (%s) end to end: detect over the %d starts of "
                   "the Ch10 wrong-start sweep, propose over %d live CLI calls, "
                   "validate over the same %d starts per candidate, gate on %d "
                   "HELD-OUT starts (the same 36 cells at six seeds no candidate "
                   "was optimised against)"
                   % (CYCLE, D_STARTS, P_CALLS, D_STARTS, G_HOLDOUT),
        "version": "book/code/ch13/13_loop_cycle.py (INDEX cache; `--check` "
                   "re-reads every source from disk and is the drift guard) + "
                   "13_loop_validation.py",
        "license": "MIT (this repository's own code)",
        "cached_array": "book/figures/data/13_loop_cycle.npz + 13_loop_validation.npz",
        "cache_prov": ["book/figures/data/13_loop_cycle.prov.json", "book/figures/data/13_loop_validation.prov.json"],
        "cache_sha256": {n: hashlib.sha256((DATA / (n + ".npz")).read_bytes()).hexdigest() for n in ("13_loop_cycle", "13_loop_validation")},
        "evaluation_version": str(z["evaluation_version"]),
        "historical_productivity_note": str(z["historical_productivity_note"]),
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "detect__{n_starts,n_never_settled,n_starts_truth_free_gate_"
                     "fired,n_starts_fired_but_recovered,n_gates_fired,"
                     "n_gates_fired_independent}; propose__{n_calls,n_rejected,"
                     "n_distinct_candidates}; validate__{n_candidates,"
                     "baseline_n_never_settled,candidate_names,<c>__n_starts_"
                     "never_settled}; gate__{n_candidates_gated,n_candidates_"
                     "passed,n_holdout_starts,candidate_names,verdicts,"
                     "<c>__n_gates_failed}; controls__{pin_used,sandbox_pinned,"
                     "holdout_carried_by,n_rules_total,n_rules_mechanically_"
                     "enforced}",
        "note": (
            "⚠⚠ THE PIN WAS NOT USED AND NOTHING ON THIS PAGE IMPLIES IT WAS. "
            "The design called for TWO independent controls on the holdout, a "
            "pinned pre-diagnosis worktree and tool denial, and ONE held: "
            "`controls__pin_used` and `controls__sandbox_pinned` are both False "
            "and `controls__holdout_carried_by` is 'tool denial'. The gate row "
            "and the band name tool denial ALONE and print "
            "n_rules_mechanically_enforced against n_rules_total, which is the "
            "honest pair. An assert fails the render if the pin is ever "
            "recorded as used, so the claim cannot go stale silently. A CONTROL "
            "THAT WAS DESIGNED IS NOT A CONTROL THAT RAN. "
            "⚠⚠ TWO VERDICT POPULATIONS, KEPT APART: `gate288__*` are over the "
            "288 starts the candidates were validated on and `gate__*` are over "
            "the 216 HELD-OUT starts. No panel mixes them and the band says so. "
            "⚠ EVERY ROW IS ITS OWN POPULATION AND IS NORMALISED TO ITS OWN n. "
            "The four stages count starts, calls, starts and candidates -- four "
            "different units -- so a shared count axis would put 288 beside 5 "
            "and manufacture an attrition reading across units that do not "
            "compose. Each bar is the full width of its own population, "
            "partitioned, with the population named at its left and a line on "
            "the figure saying no bar is comparable with the one above it. "
            "THE DETECT ROW DRAWS THE FIRED-BUT-RECOVERED GAP as its own amber "
            "segment rather than hiding it: the truth-free gate fires on more "
            "starts than failed, and that gap is the honest answer to whether a "
            "fleet would have caught this."),
    },
    seed=None,
    params={
        "cycle_id": CYCLE,
        "detect": {"n_starts": D_STARTS, "n_never_settled": D_NEVER,
                   "n_truth_free_gate_fired": D_FIRED,
                   "n_fired_but_recovered": D_RECOVERED,
                   "n_gates_fired": D_GATES, "n_nonredundant_definitions": D_GATES_IND,
                   "deduplication_semantics": "Legacy cache key detect__n_gates_fired_independent counts definitions after duplicate groups collapse, not statistically independent signals."},
        "propose": {"n_calls": P_CALLS, "n_rejected": P_REJECTED,
                    "n_distinct": P_DISTINCT},
        "validate": {"n_candidates": V_N, "n_starts": D_STARTS,
                     "n_distinct_starts": V_DISTINCT_STARTS,
                     "baseline_n_never_settled": V_BASE_NEVER,
                     "candidate_n_never_settled": V_NEVER},
        "gate": {"n_gated": G_GATED, "n_passed": G_PASSED,
                 "n_holdout_starts": G_HOLDOUT,
                 "n_gates_failed": G_FAILED,
                 "verdicts": dict(zip(G_NAMES, G_VERDICTS))},
        "controls": {"pin_used": C_PIN, "sandbox_pinned": C_SANDBOX,
                     "holdout_carried_by": C_CARRIED,
                     "n_rules_total": C_RULES,
                     "n_rules_mechanically_enforced": C_ENFORCED},
        "populations_kept_apart": ["288 validation starts (gate288__*)",
                                   "216 held-out starts (gate__*)"],
        "asserts": [
            "the fired-minus-never-settled gap equals the recovered count, "
            "which is what the detect row's amber segment draws",
            "the validate baseline's never-settling count equals detect's",
            "every candidate cures every start, which is the validate row's "
            "whole content",
            "the sweep is 288 starts of which fewer are distinct runs (any "
            "sentence quoting 288 owes the 208)",
            "no candidate passes and every verdict is FAIL",
            "nothing was rejected at propose and distinct == the validated set",
            "⚠ the pin is still NOT used and the holdout is still carried by "
            "tool denial alone -- the render fails if that ever flips, so the "
            "one-control claim cannot go stale silently",
            "fewer rules are mechanically enforced than exist in total",
        ],
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
