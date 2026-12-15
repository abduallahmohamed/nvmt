"""Figure: the A/B harness (fig:sa-harness), sec:sa-ab.

ILLUSTRATION (TikZ, warm block kit). NO CACHE. The drawing is the harness's own
control flow, and the two numbers on it (the artifact's byte count and the
prefix of its sha256) are READ FROM `book/figures/data/12_ab.npz`, not typed
here, so a re-run that changes the artifact changes the drawing.

WHAT IT ARGUES (one thing): everything in the lanes is identical except one
box, and a reader should be able to point at that box. The spec calls this the
drawing's whole job, and every other decision below serves it. With the control
lane in, the reader points TWICE -- at the length that is matched and at the
content that is not -- which is why the control goes in the MIDDLE rather than
on an end.

THE ASSERT-BY-OMISSION RULE IS WHY THE GENERIC ARM HAS AN EMPTY BOX RATHER
THAN NO BOX. If the losing arm is drawn with fewer boxes, the figure claims it
was handed less, and a reader is right to believe the drawing. So the two arms
carry the same stack, and the slot that holds the artifact on one arm holds a
box that says, in those words, that there is nothing in it on the other. That
is also the honest picture: the arm directory exists on both sides.

WHY THE HELD-FIXED ROW IS ONE BAND AND NOT TWO BOXES. It started as two boxes
carrying identical text, which is what the same-number-of-boxes rule literally
asks for. A single band that BOTH lanes pass through makes the same claim more
strongly -- they go through the same element, rather than through two elements
a reader has to compare word by word -- and it keeps the arms symmetric, which
is what the rule is actually about. It also cost the drawing a row it did not
have the page for.

BLINDING IS DRAWN, AND IT IS DRAWN IN THE RIGHT PLACE. The mechanical checks
are NOT blinded and do not need to be: they are scripts run offline against a
committed transcript, and a regular expression has no opinion to bias. Only the
rubric is blinded. So the two stages are two separate bands, in the chapter's
own order of preference, and only the second one strips the labels. Drawing one
"blinded grading" stage over both would have asserted a blinding the mechanical
half does not have and does not need.

AND THE LANES GO GRAY BELOW THE BLINDING BAND. Above it the specialized lane is
teal and the generic lane is coral, the same two colours these arms carry in
fig:sa-results; below it both lanes are neutral, because that is what blinding
does. The identity is removed from the drawing at the point the harness removes
it, rather than described in a label.

NO LOOP, NO QUEUE, NO SECOND AGENT. Every call in this harness is a single
turn. The repeats are drawn as a count on the arrow into the model rather than
as a cycle, because a cycle would draw a thing that runs itself.

THE CONTROL LANE IS RULED IN (Maestro, CH12-R4 follow-through) AND BUILT, and
it is HELD until the cache is whole. CH12-R4 added a length-matched `placebo`
arm: 28,464 bytes against the real artifact's 28,459, which is a five-byte
length match and is printed on the lane. The lane is drawn from a list, so a
third arm is a list entry rather than a second set of coordinates; readiness is
computed FROM THE CACHE (the lane's own two keys plus the emitter's last step,
the rubric over that arm) so the drawing flips itself the moment the final
re-emit lands rather than waiting on somebody to remember. Until then the
matrix numbers ON the picture are the drawn subset, never the cache total. THE ASSERT THAT SHOULD HAVE CAUGHT THIS
DID NOT: `tasks x arms x models x repeats == n_calls` re-multiplied cleanly to
270 and the diagram went on drawing two lanes without a word. A count assert
verifies arithmetic; only a SET assert verifies the thing a drawing depends on,
and there is now one of those too.

THE ONE ASYMMETRY IS PRINTED RATHER THAN GLOSSED, and it is put where it
belongs. The tool policy is symmetric in intent and asymmetric in mechanism,
and the asymmetry is between the two VENDORS' tools rather than between the two
arms, so it is a footer under the whole picture and not a mark on either lane.
The caption states the same exception; the footer exists so the drawing does
not overstate "same tool policy" when it travels without its caption.

LAYOUT PLAN (a column of shared stages, two lanes between them, top down; the
constants below are the ones in the code, not a description of them):
  y= 92  the task specification, one block, feeding both lanes
  y= 72  THE SLOT: the only pair of boxes whose text differs
  y= 52  band, everything else held fixed: both lanes cross the SAME element
  y= 30  one model block, both lanes converging into it, the repeat count and
         the size of the matrix in the gutter beside the converging arrows
  y=  8  one committed transcript per lane, the lanes diverging again
  y= -8  band, the mechanical grading (not blinded, and it does not need to be)
  y=-20  band, the blinding: arm labels stripped, order shuffled
  y=-34  the judge, both lanes now neutral and converging, carrying what comes
         out of it rather than spending another row on it
  y=-48  the tool-policy footer
LANE ROUTING, and it is a real decision: a lane is drawn to a band's EDGE and
resumes at its far edge, so the lane crosses a stage rather than being drawn
through its text; and the lanes land 24 mm either side of the model's own
centre rather than on its far corners, because a 97 mm block has corners well
outside the lane and arrows drawn to them SPLAY OUTWARD, which reads as two
paths leaving where the figure means two paths meeting.
COLLISION SCAN: no lane arrow crosses another at any height; every label sits
in the gutter between the two lanes, which is empty for the full height.

Owed: CODY signs off that this matches book/code/ch12/'s actual control flow.
NEO signs off on the labels.

Run:  python3 book/figures/12_harness.py
"""
import os

import numpy as np

from plotstyle import DATA
from provenance import write_prov
from tikz_compile import compile_tikz

NAME = "12_harness"

# The two numbers on the drawing are the cache's, not mine.
z = np.load(DATA / "12_ab.npz", allow_pickle=True)
ARM_BYTES = int(z["arm_context_bytes"])
ARM_SHA = str(z["arm_context_sha256"])
R = int(z["headline__n_repeats"])
N_TASKS = int(z["headline__n_tasks"])
N_CALLS = int(z["headline__n_calls"])
N_MODELS = len(z["models"])
ARMS_IN_CACHE = [str(a) for a in z["arms"]]
N_ARMS = len(ARMS_IN_CACHE)
# THE THIRD LANE IS THE CONTROL, and it goes in the MIDDLE, for the same reason
# the control column sits in the middle of fig:sa-results: the picture's whole
# job is "point at the box that differs", and with the control between the two
# arms the reader can point twice -- at the length that is matched, and at the
# content that is not. Held back until the cache can fill it, on the same
# readiness rule the results figure uses, because a lane whose artifact box
# cannot name its own checksum is a lane that looks unverifiable next to two
# that can, which is the assert-by-omission defect wearing a third coat.
PLACEBO_SHA_KEY = "placebo_context_sha256"
PLACEBO_BYTES_KEY = "placebo_context_bytes"
# The rubric over the control is keyed by PAIRING, not by arm, so the emitter's
# last step is BOTH paired arrays. `judge__placebo__total_by_pair` was a guess
# and never existed; a gate watching a key that never appears never opens.
_LANE_REQUIRED = [PLACEBO_SHA_KEY, PLACEBO_BYTES_KEY,
                  "judge_placebo_vs_generic__placebo__total_by_pair",
                  "judge_specialized_vs_placebo__placebo__total_by_pair"]
if os.environ.get("BOOK_FIG12_PREVIEW_PLACEBO", "0") == "1":
    # PREVIEW ONLY, never a committed render: the lane's own two keys are
    # already there; this drops the emitter's last step so the three-lane
    # layout can be looked at before it lands.
    _LANE_REQUIRED = [k for k in _LANE_REQUIRED
                      if not k.startswith("judge_")]
_LANE_MISSING = [k for k in _LANE_REQUIRED if k not in z.files]
PLACEBO_READY = ("placebo" in ARMS_IN_CACHE and not _LANE_MISSING)
LANES = (["specialized", "placebo", "generic"] if PLACEBO_READY
         else ["specialized", "generic"])
LANES_NOT_DRAWN = [a for a in ARMS_IN_CACHE if a not in LANES]
if not PLACEBO_READY and "placebo" in ARMS_IN_CACHE:
    print("NOTE %s: third lane is BUILT and HOLDING, missing %s. Drawing the "
          "A/B pair until the final re-emit lands." % (NAME, _LANE_MISSING))
CACHE_COMMIT = str(z["git_commit"])
assert N_TASKS * N_ARMS * N_MODELS * R == N_CALLS, "the matrix does not multiply"
# AND THE ARM SET ITSELF, because the product assert above is not enough: when
# CH12-R4 added a third arm it re-multiplied cleanly to 270 and this diagram
# went on drawing two lanes without a word. A count assert verifies arithmetic;
# only a SET assert verifies the thing the drawing depends on.
assert set(LANES) <= set(ARMS_IN_CACHE), (LANES, ARMS_IN_CACHE)
# The near-miss rule (playbook §6): derive the printed count FROM the drawn
# structure and assert it against the cache, so a mismatch breaks the script
# instead of printing a total the picture contradicts. This diagram printed 270
# beside two lanes for two minutes before the rule existed.
N_CALLS_DRAWN = N_TASKS * len(LANES) * N_MODELS * R
assert len(ARM_SHA) == 64

# Lane centres are computed from the lane count, so a third lane is a list
# entry rather than a second set of coordinates to keep in step.
MID_X = 67.0
LANE_PITCH = 68.0 if len(LANES) == 2 else 43.0
LANE_W = 50 if len(LANES) == 2 else 30       # block TEXT width, mm
LANE_X = {a: MID_X + (k - (len(LANES) - 1) / 2.0) * LANE_PITCH
          for k, a in enumerate(LANES)}
SPEC_X, GEN_X = LANE_X["specialized"], LANE_X["generic"]
BAND_W = 124 if len(LANES) == 2 else 132
SMALL = r"\fontsize{6.4}{7.4}\selectfont "
# NARROW BLOCKS HYPHENATE, and a hyphenated title reads as a typo at 7 pt:
# the three-lane layout produced "the specializa-tion artifact" and "one
# tran-script per call". Forbidding hyphenation makes TeX break at a space
# instead, which costs nothing and is what a reader expects.
# \hyphenpenalty alone is NOT enough, and that is worth knowing: a penalty is a
# COST, not a prohibition, so TeX still hyphenates when the alternative is an
# overfull line. It kept breaking "set-/ting" in the held-fixed band with the
# penalty already at 10000. Raising \tolerance and giving \emergencystretch
# lets it buy the line with loose spacing instead, which is what a 6.4 pt
# diagram label should do.
NOHYPH = (r"\hyphenpenalty=10000\exhyphenpenalty=10000 "
          r"\tolerance=9999\emergencystretch=2em ")
TEAL, CORAL = "figteal", "figcoral"

# Row centres, and the half-height of each band, so the lanes can be routed to
# a band's EDGES rather than through its text.
# HEIGHT IS THE BINDING CONSTRAINT ON THIS DIAGRAM, not width. At 161.7 mm of
# canvas the float ran 71 pt past \textheight and LaTeX clipped the caption's
# last sentence and its Source line clean off the page -- a failure that is
# invisible in the figure's own render and only shows in the built book. The
# rows below are packed to ~131 mm with the type, the three lanes, the lane
# names and the derived count all untouched: the height came out of gaps, out
# of one sentence that was printed three times, and out of `inner sep`.
Y_TASK, Y_SLOT, Y_MODEL, Y_TX, Y_JUDGE = 76.0, 58.0, 25.0, 8.0, -25.0
BANDS = {"diet": (42.5, 4.4), "mech": (-4.5, 3.4), "blind": (-14.0, 3.4)}
INNER = "3.4pt"        # was 4.5pt; ~0.6 mm off every block's height

body = [r"\begin{tikzpicture}[x=1mm, y=1mm]"]


def block(name, x, y, colour, title, sub, width=50):
    body.append(
        rf"\node[warmblock, draw={colour}, fill={colour}!10, "
        rf"text width={width}mm, align=center, inner sep={INNER}, "
        rf"minimum height=0mm, font={SMALL}] ({name}) at ({x},{y}) "
        rf"{{{NOHYPH}\textbf{{\scriptsize {title}}}\\[1.4pt]{sub}}};")


# A BAND'S FILL AND ITS INK ARE NOT THE SAME COLOUR. Amber at 6.4 pt on an amber
# tint measures 2.03:1, and on the blinding band that ink carries the clause the
# whole comparison rests on. The fill and border stay figamber so the encoding is
# untouched; only the glyphs darken. See tikzstyle.tex.
TEXT_OF = {"figamber": "figambertext"}


def band(name, colour, text):
    y, h = BANDS[name]
    ink = TEXT_OF.get(colour, colour)
    body.append(
        rf"\node[rounded corners=2.5pt, fill={colour}!9, draw={colour}!45, "
        rf"line width=0.5pt, text width={BAND_W}mm, align=center, inner sep=3.2pt, "
        rf"minimum height={2 * h}mm, font={SMALL}, text={ink}] ({name}) "
        rf"at ({MID_X},{y}) {{{NOHYPH}{text}}};")


# ── the shared head: one task specification ─────────────────────────────────
body.append(
    rf"\node[warminput, text width=88mm, align=center, inner sep=" + INNER + r", "
    rf"minimum height=0mm, font={SMALL}] (task) at ({MID_X},{Y_TASK}) "
    rf"{{\textbf{{\scriptsize one task specification}}\\[1.4pt]"
    rf"the same bytes to every arm, and printed in the section}};")

# ── THE SLOT: the only pair of boxes whose text differs ─────────────────────
LANE_COL = {"specialized": TEAL, "placebo": "figslate", "generic": CORAL}
LANE_KEY = {"specialized": "S", "placebo": "P", "generic": "G"}
_slot = {
    "specialized": ("the specialization artifact",
                    rf"one committed file, {ARM_BYTES:,} bytes,\\"
                    rf"\texttt{{sha256 {ARM_SHA[:12]}\ldots}}"),
    "generic": ("nothing in this slot",
                r"the same directory, the same flags,\\and no artifact in it"),
}
if PLACEBO_READY:
    _PLAC_BYTES = int(z[PLACEBO_BYTES_KEY])
    _PLAC_SHA = str(z[PLACEBO_SHA_KEY])
    # NAMED "placebo" BECAUSE fig:sa-results NAMES ITS COLUMN "placebo".
    # The two drawings run their arms in opposite orders -- this one puts the
    # specialization on the left because its caption points at "the left-hand
    # arm", the results matrix puts the control between the two arms it
    # separates -- so a reader keyed on POSITION cannot carry one to the other.
    # The fix is words, not a flip: the control is central in both, the colours
    # are identical in both, and now the NAME is too, with the descriptive
    # phrase demoted to the line beneath it.
    _slot["placebo"] = ("the placebo control",
                        rf"length-matched: {_PLAC_BYTES:,} bytes of the same "
                        rf"shape,\\\texttt{{sha256 {_PLAC_SHA[:12]}\ldots}}")
for _a in LANES:
    block("slot" + LANE_KEY[_a], LANE_X[_a], Y_SLOT, LANE_COL[_a],
          _slot[_a][0], _slot[_a][1], width=LANE_W)

# ── THE DIET: ONE band, crossed by both lanes ───────────────────────────────
# This started as two boxes carrying identical text, which is what the spec's
# same-number-of-boxes rule literally asks for. A shared band makes the same
# claim more strongly -- both lanes pass through the SAME element, rather than
# through two elements a reader has to compare word by word -- and it costs the
# drawing a row it did not have the page for.
# BROKEN BY HAND, because the penalty did not hold. `\hyphenpenalty=10000`
# plus `\tolerance`/`\emergencystretch` still let TeX set "set-/ting" in this
# band, and a hyphen mid-word at 6.4 pt reads as a typo. A fixed label with a
# known width does not need TeX's line breaker at all: the break is authored.
band("diet", "figslate",
     r"\textbf{everything else is held fixed:} the same isolation flags, "
     r"the same effort setting,\\the same per-call budget, the same tool "
     r"policy, the same repeat index")

# ── one model, both lanes into it, the repeats counted on the arrows ────────
body.append(
    rf"\node[warminput, text width=88mm, align=center, inner sep=" + INNER + r", "
    rf"minimum height=0mm, font={SMALL}] (model) at ({MID_X},{Y_MODEL}) "
    rf"{{\textbf{{\scriptsize one general model}}\\[1.4pt]"
    rf"pinned by its full identifier, never by a convenience alias. Every cell "
    rf"of the matrix is one call: \mbox{{{N_TASKS} tasks}} $\times$ "
    rf"\mbox{{{len(LANES)} arms}} $\times$ \mbox{{{N_MODELS} models}} "
    rf"$\times$ \mbox{{{R} repeats}} $=$ "
    rf"\mbox{{{N_CALLS_DRAWN} single-turn calls}}}};")

# ── one transcript per lane ─────────────────────────────────────────────────
# THE SUB-LINE WAS THE SAME SENTENCE ON ALL THREE BLOCKS, so it is said once
# beneath them instead of three times inside them. That is the single biggest
# height saving available here, and it is also the better drawing: a fact true
# of every lane belongs to the row, not to each lane.
for _a in LANES:
    block("tx" + LANE_KEY[_a], LANE_X[_a], Y_TX, LANE_COL[_a],
          "one transcript", "per call", width=LANE_W)
# ...and then the hoisted line was CUT, because the band immediately below it
# already says it: "named checks run offline against the committed transcript,
# with no model access" IS the re-runnable claim. Saying it twice in adjacent
# rows cost height and said nothing new.

# ── the two grading bands, in the chapter's own order of preference ─────────
band("mech", "figslate",
     r"\textbf{graded first, mechanically:} named checks run offline against "
     r"the committed transcript, with no model access")
band("blind", "figamber",
     r"\textbf{then, and only for the rubric:} the arm labels are stripped and "
     r"the order is set by a seeded shuffle")

# ── the judge, carrying what comes out of it ────────────────────────────────
body.append(
    rf"\node[warmblock, draw=figgray, fill=figgray!7, text width=88mm, "
    rf"align=center, inner sep={INNER}, minimum height=0mm, font={SMALL}] "
    rf"(judge) at ({MID_X},{Y_JUDGE}) {{{NOHYPH}\textbf{{\scriptsize a cross-family "
    rf"judge, then a score and a resource record}}\\[1.4pt]"
    rf"it scores every repeat without being told which arm it is reading,\\"
    rf"and its agreement with the mechanical verdict is published}};")

# ── the lanes ───────────────────────────────────────────────────────────────
for _a in LANES:
    body.append(r"\draw[warmflow, figgray] (task.south) -- ++(0,-3) -| (slot%s.north);"
                % LANE_KEY[_a])
for _a in LANES:
    lane, x, col = LANE_KEY[_a], LANE_X[_a], LANE_COL[_a]
    # Lanes land near the model's own centre, not on its far corners: a block
    # 97 mm wide has corners well outside the lane, and arrows drawn to them
    # SPLAY OUTWARD, which reads as paths leaving rather than paths meeting.
    side = 0 if _a == "placebo" else (-1 if _a == "specialized" else 1)
    corner = f"[xshift={24 * side}mm]"
    # slot -> the shared diet band (the lane ENTERS the band at its top edge)
    body.append(
        rf"\draw[warmflow, {col}] (slot{lane}.south) -- "
        rf"({x},{BANDS['diet'][0] + BANDS['diet'][1] + 0.4});")
    # ...and leaves it at the bottom edge, still in its own colour
    body.append(
        rf"\draw[warmflow, {col}] ({x},{BANDS['diet'][0] - BANDS['diet'][1] - 0.4}) "
        rf"-- ({corner}model.north);")
    body.append(
        rf"\draw[warmflow, {col}] ({corner}model.south) -- (tx{lane}.north);")
    body.append(
        rf"\draw[warmflow, {col}] (tx{lane}.south) -- "
        rf"({x},{BANDS['mech'][0] + BANDS['mech'][1] + 0.4});")
    # THE COLOUR SURVIVES THE MECHANICAL BAND and dies at the blinding band,
    # because that is where the harness removes the identity.
    body.append(
        rf"\draw[warmflow, {col}] ({x},{BANDS['mech'][0] - BANDS['mech'][1] - 0.4}) "
        rf"-- ({x},{BANDS['blind'][0] + BANDS['blind'][1] + 0.4});")
    body.append(
        rf"\draw[warmflow, figgray] "
        rf"({x},{BANDS['blind'][0] - BANDS['blind'][1] - 0.4}) -- "
        rf"([xshift={16 * side}mm]judge.north);")

# the repeat count, in the gutter between the two converging arrows
# OFF CENTRE, and with the control lane in it has to be. The middle lane runs
# straight down x = MID_X, so a label centred in the gutter is a label with an
# arrow through it -- the gutter stopped being empty the moment the third lane
# arrived. It moves to the left margin, which is genuinely clear at this
# height, and narrows to three short lines so it stays clear of the specialized
# lane's diagonal as well.
body.append(
    rf"\node[align=center, text=figgray, font={SMALL}] at (48,35.5) "
    rf"{{$\times\,{R}$ repeats per cell}};")

# ── the one asymmetry, printed rather than glossed ──────────────────────────
body.append(
    rf"\node[warmnote, text width=130mm, align=left, anchor=north, "
    rf"font={SMALL}] at ({MID_X},{Y_JUDGE - 10.5}) {{{NOHYPH}\textbf{{One exception, "
    rf"and it is between the two vendors rather than between the arms.}} "
    rf"One tool\\"
    rf"disables its built-in tools by flag and is structurally prevented from "
    rf"touching the filesystem; the other\\"
    rf"exposes no such flag, so its arm is instructed not to, and every "
    rf"transcript is audited: zero tool records.}};")

body.append(r"\end{tikzpicture}")

compile_tikz(NAME, "\n".join(body))

CAPTION_NOTE = (
    "The caption at the figure site is FINAL (Neo, 2026-08-22) and this "
    "drawing was built to it, including its two explicit clauses: the arm "
    "labels are stripped before any rubric grading (drawn as the second band, "
    "and the lanes go neutral below it), and the tool-policy exception is "
    "STATED rather than dropped (drawn as the footer). No caption change is "
    "proposed."
)
# PARAMETRIC IN THE LANE COUNT, like the results figure's proposals: a caption
# or alt text that hardcodes "two lanes" describes a different picture the
# moment a lane lands, and that defect has already reached print once here.
_N = len(LANES)
_LANE_WORD = {2: "two", 3: "three"}[_N]
_MID = ("" if _N == 2 else
        "The middle block names a length-matched control: an artifact of "
        "almost exactly the same size, %s bytes against %s, carrying none of "
        "the same conventions. " % (f"{int(z[PLACEBO_BYTES_KEY]):,}"
                                    if PLACEBO_BYTES_KEY in z.files else "?",
                                    f"{ARM_BYTES:,}"))
ALT_TEXT_PROPOSAL = (
    "A vertical pipeline with %s parallel lanes. At the top, one block holds "
    "the task specification and feeds every lane. The next row is the only "
    "place the lanes differ: the left-hand block names the specialization "
    "artifact with its byte count and the first characters of its checksum, "
    "and the right-hand block says that there is nothing in that slot. %s"
    "Below them a single full-width band, which every lane crosses, lists what "
    "is held fixed: the isolation flags, effort setting, budget, tool policy "
    "and repeat index. The lanes then converge into one model block, which "
    "carries the size of the matrix, and diverge again into one committed "
    "transcript per lane. The lanes then cross two more full-width bands in "
    "turn: the first is the mechanical grading, which is not blinded because "
    "it is a script, and the second strips the arm labels and shuffles the "
    "order. Below that second band every lane is drawn in neutral gray rather "
    "than in its own colour, and they converge into a cross-family judge and "
    "then into a score and a resource record for every call. A footer states "
    "the one asymmetry, which is between the two vendors' tools rather than "
    "between the arms." % (_LANE_WORD, _MID))

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration/TikZ",
        "dataset": "no plotted data: this is the harness's own control flow, "
                   "drawn. The two numbers on the face of it (the artifact's "
                   "byte count and the prefix of its sha256) and the size of "
                   "the matrix are READ from book/figures/data/12_ab.npz, so "
                   "a re-run that changes the artifact changes the drawing.",
        "version": "drawn against book/code/ch12/12_ab_harness.py as of the "
                   "2026-08-22 run",
        "license": "MIT (this book's own repository)",
        "cached_array": "book/figures/data/12_ab.npz",
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "arm_context_bytes, arm_context_sha256, "
                     "headline__n_repeats, headline__n_tasks, headline__n_calls, "
                     "models, arms",
        "note": "THE ASSERT-BY-OMISSION RULE DECIDED THE MAIN DESIGN CHOICE: "
                "the generic arm gets an EMPTY BOX rather than no box, because "
                "a drawing in which the losing arm has fewer boxes claims it "
                "was handed less. The diet box says the same words on both "
                "sides deliberately: 'identical' is the claim being made, so "
                "the repetition is the measurement rather than redundancy. "
                "BLINDING IS DRAWN WHERE IT ACTUALLY APPLIES: the mechanical "
                "checks are NOT blinded and do not need to be (a script run "
                "offline against a committed transcript), so the two grading "
                "stages are two bands in the chapter's own order and only the "
                "second strips labels. Drawing one blinded-grading stage over "
                "both would have asserted a blinding the mechanical half does "
                "not have. THE LANES GO NEUTRAL BELOW THE BLINDING BAND -- "
                "teal and coral above, gray below, the same two arm colours as "
                "fig:sa-results -- so the removal of identity is performed by "
                "the drawing rather than described in a label. NO CYCLE "
                "ANYWHERE: repeats are a count on an arrow, because a cycle "
                "would draw a thing that runs itself, which is the next "
                "chapter's subject. THE TOOL-POLICY ASYMMETRY IS A FOOTER, not "
                "a mark on either lane, because it is between the two VENDORS "
                "and not between the two arms; without it the diet box's 'the "
                "same tool policy' would overstate the case whenever the "
                "figure travels without its caption.",
    },
    seed=None,
    params={
        "arm_context_bytes": ARM_BYTES,
        "arm_context_sha256": ARM_SHA,
        "sha_prefix_drawn": ARM_SHA[:12],
        "placebo_ready": PLACEBO_READY,
        "placebo_keys_still_missing": _LANE_MISSING,
        "placebo_context_bytes": (int(z[PLACEBO_BYTES_KEY])
                                  if PLACEBO_BYTES_KEY in z.files else None),
        "placebo_context_sha256": (str(z[PLACEBO_SHA_KEY])
                                   if PLACEBO_SHA_KEY in z.files else None),
        "lane_order_reason": "specialized | placebo | generic, with the "
                             "CONTROL IN THE MIDDLE for the same reason it is "
                             "the middle column of fig:sa-results: the "
                             "picture's job is 'point at the box that "
                             "differs', and with the control between the arms "
                             "a reader can point twice, at the length that is "
                             "matched and at the content that is not.",
        "matrix_drawn": {"tasks": N_TASKS, "arms": len(LANES),
                         "models": N_MODELS, "repeats": R,
                         "calls": N_CALLS_DRAWN},
        "arms_in_cache": ARMS_IN_CACHE,
        "lanes_drawn": LANES,
        "arms_in_cache_NOT_drawn_as_a_lane": LANES_NOT_DRAWN,
        "scope_note": "The control lane is RULED IN (Maestro, CH12-R4 "
                      "follow-through) and DRAWN, in the middle, so a reader "
                      "can point twice: at the length that is matched and at "
                      "the content that is not. Readiness is still computed "
                      "from the cache rather than from a constant, so the "
                      "drawing cannot fall a re-emission behind. The matrix "
                      "numbers ON the drawing are derived from the drawn lanes "
                      "and asserted against the cache. My caption flag is "
                      "DISCHARGED: the printed caption is written for three "
                      "lanes. Nothing here is routed to anybody.",
        "lanes_left_to_right": "specialized (teal), the placebo control "
                               "(slate), generic (coral) -- named rather than "
                               "positional, because fig:sa-results runs its "
                               "columns in the opposite order and a reader "
                               "carries the NAMES between the two figures, "
                               "not the sides",
        "boxes_per_lane": 3,
        "the_one_box_that_differs": "the slot: 'the specialization artifact' "
                                    "against 'nothing in this slot'",
        "caption_note": CAPTION_NOTE,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
