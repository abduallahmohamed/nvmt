"""fig:tc-unified-state -- the state, growing across the book (sec:tc-unified).

DATA-FREE TikZ diagram (illustration/TikZ, no numeric cache). Every dimension
drawn here is one the BOOK's own algebra prints; nothing is estimated here.

WHAT IT ARGUES (one thing): a state grows only where the evidence to observe it
grows. The growth bars are the structure; the EVIDENCE column is the point.

BLOCK COUNTS, each traceable to the chapter that prints it (FIGREQ correctness
constraint -- "do not draw sixteen"):
  * 6  = the attitude filter's own state, the error rotation plus the gyroscope
         bias (ch:attitude-filters, sec:af-mekf: `[atterr; delta b_g] in R^6`).
  * 15 = the inertial navigation error state of eq:ot-errorstate,
         `[dp; dv; atterr; db_g; db_a]`.
  * 17 = eq:tc-clockstate, the same fifteen plus the receiver clock bias and
         drift. Both clock states are carried IN METRES and metres per second
         (CH9-R6(iv)), and the figure says so where it names them.
  * 31 = seventeen plus the augmentation this section adds: the lever arm (3,
         the three columns eq:tc-leverarm gives the measurement model), the
         inter-sensor time offset (1), the magnetometer calibration (9 -- the
         book's own "nine parameters" for the ellipsoid fit, ch:online-
         calibration), and the motion-model scale (1).
  THE FOURTH TOTAL IS A CONFIGURATION, NOT A CONSTANT, and the figure says so
  on the page: a filter that releases only the hard-iron offset carries three
  calibration parameters instead of nine. Thirty-one is the state as drawn.

WHY THE LADDER IS IN THE TABLE'S ORDER AND THE BARS ARE NOT. The FIGREQ binds
this figure to tab:tc-schedule block for block, and that table groups by SHARED
EVIDENCE (position, velocity and attitude are one row; both inertial biases are
one row). The stages group by WHICH CHAPTER ADDS THE BLOCK, and the two
partitions genuinely cross: attitude arrives with the attitude filter while
position and velocity arrive with the tracker, yet all three share one evidence
row. Drawing one ordering for both would have forced either a split table row
or a repeated evidence phrase. So the bars carry the stages and the ladder
carries the table's eight rows verbatim, and each ladder row names the stage(s)
that contributed it. Nothing is reordered inside a printed equation: the bars
are ordered by arrival, and the figure discloses that in words rather than
letting a reader map the bar order onto eq:ot-errorstate's own ordering.

LAYOUT PLAN (display cm):
  * TOP -- four growth bars, left-aligned at x=0, width proportional to the
    state dimension at one unit per scalar element, so the growth is literally
    the length of the vector. Each bar's carried-over segments keep the tint of
    the stage that introduced them and the NEW segment is at full saturation:
    one hero per row, the rest demoted, no new hue anywhere.
  * BOTTOM -- the fully-augmented state opened up as an eight-row ladder in
    tab:tc-schedule's order: block name + dimension, the stage that adds it,
    and the evidence that observes it. The augmented state is therefore drawn
    ONCE, not twice.
  Z-ORDER is trivial: bars and ladder rows occupy disjoint bands, and no label
  overlaps another by construction (every column has its own x span).

Palette roles, identical to 09_schedule so the two figures read as one system:
  slate!45 = added by the attitude filter, slate = added by the outdoor
  tracker, amber = the receiver clock, sage = the calibration and mounting
  augmentation, gray = scaffold and every note.

DOMAIN SIGN-OFF OWED: Kalman -- (i) that the four totals are the ones the
chapter's algebra intends, (ii) the nine-parameter magnetometer block and the
"configuration, not a constant" note, (iii) that each ladder row's evidence
matches tab:tc-schedule.

Run:  python3 figures/09_unified_state.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09_unified_state"

# ── the four stages: (label, chapter phrase, running dimension, segments) ────
# A segment is (n_elements, colour) laid left to right. The LAST segment of
# each bar is the one that stage adds, and it is the only one at full
# saturation on that row.
CARRY_A = (6, "figslate!30")      # attitude error + gyroscope bias, carried
CARRY_B = (9, "figslate!35")      # position, velocity, accelerometer bias
CARRY_C = (2, "figamber!45")      # the two clock states, carried

STAGES = [
    ("the attitude filter", "ch:attitude-filters", 6,
     [(6, "figslate!55")],
     r"the error rotation and the gyroscope bias"),
    ("the outdoor tracker", "ch:outdoor-tracking", 15,
     [CARRY_A, (9, "figslate")],
     r"position, velocity and the accelerometer bias join them"),
    ("this chapter's measurement model", "sec:tc-measurement", 17,
     [CARRY_A, CARRY_B, (2, "figamber")],
     r"the receiver clock bias and drift, both in metres"),
    ("this chapter's fully-augmented filter", "sec:tc-unified", 31,
     [CARRY_A, CARRY_B, CARRY_C, (14, "figsage")],
     r"the parameters of the measurement chain itself"),
]

# ── the ladder: tab:tc-schedule's eight rows, in the table's own order ───────
# (block name, dimension, the stage colour(s) + stage phrase, the table's own
#  "observed by" cell). If the table is edited, this list is edited.
LADDER = [
    (r"position, velocity,\\attitude", 9, "figslate",
     r"attitude filter,\\then the tracker",
     r"every measurement the filter receives"),
    (r"gyroscope and\\accelerometer bias", 6, "figslate",
     r"attitude filter,\\then the tracker",
     r"sustained motion that separates bias from the signal it corrupts"),
    (r"receiver clock bias", 1, "figamber", r"this chapter",
     r"pseudorange, directly"),
    (r"receiver clock drift", 1, "figamber", r"this chapter",
     r"Doppler, and the clock bias over several epochs"),
    (r"inertial-to-antenna\\lever arm", 3, "figsage", r"this chapter",
     r"changing angular velocity"),
    (r"inertial-to-GNSS\\time offset", 1, "figsage", r"this chapter",
     r"motion dynamic enough that a timing error shows as a position error"),
    (r"magnetometer\\calibration", 9, "figsage", r"this chapter",
     r"rotation through varied attitudes"),
    (r"motion-model scale", 1, "figsage", r"this chapter",
     r"absolute position evidence while moving"),
]
assert sum(r[1] for r in LADDER) == STAGES[-1][2], "ladder must sum to the drawn state"
assert STAGES[1][2] == sum(n for n, _ in STAGES[1][3]) == 15
assert STAGES[2][2] == sum(n for n, _ in STAGES[2][3]) == 17

# ── geometry (cm). Sized against the INCLUDE width, not the canvas: at
# 0.95\linewidth the include is 376 pt = 13.26 cm, so a canvas kept at ~13.2 cm
# scales 1.0 and \scriptsize stays at its full 7 pt on the page.
BAR_W = 10.60                       # the 31-unit bar spans this
UNIT = BAR_W / 31.0
BAR_H = 0.46
BAR_PITCH = 1.10
BAR_TOP = 0.0                       # first bar's centre line
bar_y = [BAR_TOP - i * BAR_PITCH for i in range(4)]

LAD_TOP = bar_y[-1] - 2.20
ROW_H = 0.83
NAME_X, NAME_W = 0.0, 33            # block name column (x0, text width mm)
DIM_X = 3.52                        # the dimension chip
STAGE_X, STAGE_W = 4.16, 24
EV_X, EV_W = 6.98, 55

parts = [r"\begin{tikzpicture}[x=1cm, y=1cm]",
         # Hyphenation off at PICTURE scope -- align=left/center sets ragged
         # text and TeX hyphenates freely in ragged setting, so widening a node
         # does not stop it. Only an infinite penalty does.
         r"  \hyphenpenalty=10000 \exhyphenpenalty=10000 \relax"]
A = parts.append

# ── the growth bars ─────────────────────────────────────────────────────────
for (label, ref, dim, segs, sub), y in zip(STAGES, bar_y):
    A(rf"  \node[anchor=west, font=\scriptsize, color=figink] at (0,{y + 0.52:.3f}) "
      rf"{{\textbf{{{label}}}\;\; {{\color{{figgray}}{sub}}}}};")
    x0 = 0.0
    for n, colour in segs:
        w = n * UNIT
        A(rf"  \fill[{colour}, rounded corners=1.2pt] ({x0:.3f},{y - BAR_H / 2:.3f}) "
          rf"rectangle ({x0 + w:.3f},{y + BAR_H / 2:.3f});")
        x0 += w
    # internal element rules: one hairline per scalar element, so the bar reads
    # as a count and not as a smear of colour.
    for k in range(1, dim):
        xk = k * UNIT
        A(rf"  \draw[white, line width=0.35pt] ({xk:.3f},{y - BAR_H / 2:.3f}) -- "
          rf"({xk:.3f},{y + BAR_H / 2:.3f});")
    A(rf"  \node[anchor=west, font=\scriptsize, color=figink] "
      rf"at ({x0 + 0.18:.2f},{y:.3f}) {{\textbf{{{dim}}}}};")

# the one in-figure disclosure the bars need: the drawn order is arrival order
A(rf"  \node[anchor=north west, align=left, font=\scriptsize, color=figgray, text width=122mm] "
  rf"at (-0.02,{bar_y[-1] - 0.62:.3f}) {{One tick is one scalar state, and the blocks are laid "
  rf"out in the order they \emph{{arrive}} rather than the order the state equations print "
  rf"them in.}};")

# ── the ladder: the fully-augmented state opened up ──────────────────────────
A(rf"  \draw[figgray!30, line width=0.5pt] (0,{LAD_TOP + 0.74:.3f}) -- "
  rf"({EV_X + EV_W / 10.0:.2f},{LAD_TOP + 0.74:.3f});")
A(rf"  \node[anchor=west, font=\scriptsize, color=figink] at (0,{LAD_TOP + 0.46:.3f}) "
  rf"{{\textbf{{the thirty-one states, and the evidence each one needs}}}};")
for cx, tag in ((DIM_X - 0.62, "states"), (STAGE_X, "becomes a state in"), (EV_X, "observed by")):
    A(rf"  \node[anchor=west, font=\scriptsize\itshape, color=figgray!85] "
      rf"at ({cx:.2f},{LAD_TOP + 0.10:.3f}) {{{tag}}};")

for i, (name, dim, colour, stage, evidence) in enumerate(LADDER):
    y = LAD_TOP - 0.42 - i * ROW_H
    # a two-stage row gets a two-tone chip, so the chip never asserts one origin
    # for a block that two chapters build.
    if "then" in stage:
        A(rf"  \fill[figslate!55] ({NAME_X - 0.02:.2f},{y:.3f}) rectangle "
          rf"({NAME_X + 0.09:.2f},{y + 0.29:.3f});")
        A(rf"  \fill[figslate] ({NAME_X - 0.02:.2f},{y - 0.29:.3f}) rectangle "
          rf"({NAME_X + 0.09:.2f},{y:.3f});")
    else:
        A(rf"  \fill[{colour}] ({NAME_X - 0.02:.2f},{y - 0.29:.3f}) rectangle "
          rf"({NAME_X + 0.09:.2f},{y + 0.29:.3f});")
    A(rf"  \node[anchor=west, align=left, font=\scriptsize, color=figink, "
      rf"text width={NAME_W}mm] at ({NAME_X + 0.22:.2f},{y:.3f}) {{{name}}};")
    A(rf"  \node[anchor=east, font=\scriptsize, color=figgray] "
      rf"at ({DIM_X:.2f},{y:.3f}) {{{dim}}};")
    A(rf"  \node[anchor=west, align=left, font=\scriptsize, color=figgray, "
      rf"text width={STAGE_W}mm] at ({STAGE_X:.2f},{y:.3f}) {{{stage}}};")
    A(rf"  \node[anchor=west, align=left, font=\scriptsize, color=figink, "
      rf"text width={EV_W}mm] at ({EV_X:.2f},{y:.3f}) {{{evidence}}};")

FOOT_Y = LAD_TOP - 0.42 - (len(LADDER) - 1) * ROW_H - 0.72
# VISTA GATE (2026-07-29): the second sentence here was the caption's own closing
# sentence, near verbatim ("a block whose observing evidence your platform never
# produces does not belong in your state"). Read the two back to back and it
# survives twice, so it comes out of the FIGURE -- the caption owns it. What
# stays is the one thing the caption does NOT say. The hard sage rule also went:
# the tint alone carries the panel, and a ruled box is furniture (DESIGN 4).
A(rf"  \node[warmnote, fill=figsage!8, draw=none, anchor=north west, align=left, "
  rf"font=\scriptsize, text width=120mm] at (-0.10,{FOOT_Y:.3f}) "
  rf"{{Thirty-one is \emph{{this}} configuration, not a constant: release only the hard-iron "
  rf"offset and the calibration block is three states rather than nine.}};")

A(r"\end{tikzpicture}")

BODY = "\n".join(parts)
compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "VISTA GATE (2026-07-29), two fixes: the closing panel's second sentence was the caption's own closing sentence near verbatim, so it came out of the FIGURE (the caption owns it) and only the configuration-not-a-constant claim remains; and the panel's hard sage rule is gone, the tint alone carrying it. TikZ diagram (illustration/TikZ), no numeric cache. Every dimension "
                "drawn is one the book's own algebra prints, and none is computed here: "
                "6 = the attitude filter's error rotation plus gyroscope bias "
                "(ch:attitude-filters); 15 = eq:ot-errorstate; 17 = eq:tc-clockstate, "
                "the FIGREQ's explicit 'do not draw sixteen'; 31 = seventeen plus the "
                "lever arm (3, the three columns eq:tc-leverarm gives the measurement "
                "model), the inter-sensor time offset (1), the magnetometer calibration "
                "(9, the book's own nine-parameter ellipsoid fit in "
                "ch:online-calibration) and the motion-model scale (1). THE FOURTH TOTAL "
                "IS A CONFIGURATION, NOT A CONSTANT, and the figure says so on the page "
                "(hard-iron-only would carry three calibration states instead of nine) "
                "rather than presenting 31 as an architectural fact. The clock states are "
                "named as carried IN METRES per CH9-R6(iv). THE TWO ORDERINGS ARE "
                "DELIBERATE AND DISCLOSED: tab:tc-schedule groups by SHARED EVIDENCE "
                "(position, velocity and attitude are one row; both inertial biases are "
                "one row) while the stages group by WHICH CHAPTER ADDS THE BLOCK, and the "
                "two partitions cross -- attitude arrives with the attitude filter while "
                "position and velocity arrive with the tracker, yet all three share one "
                "evidence row. So the growth bars carry the stages and the ladder carries "
                "the table's eight rows in the table's own order with the table's own "
                "'observed by' text, which is how the two artifacts agree block for block "
                "without splitting a table row or repeating an evidence phrase. The bars "
                "are ordered by ARRIVAL, and the figure discloses that in words so no "
                "reader maps the bar order onto eq:ot-errorstate's printed ordering. The "
                "growth must not read as a recommended progression, so the closing panel "
                "carries the chapter's own constraint: a block whose observing evidence "
                "your platform never produces does not belong in your state. Palette roles "
                "identical to 09_schedule: slate = the navigation states (light tint = "
                "added by the attitude filter, full = added by the outdoor tracker), amber "
                "= the receiver clock, sage = the calibration and mounting augmentation, "
                "gray = scaffold and notes. DOMAIN SIGN-OFF OWED: Kalman -- the four "
                "totals, the nine-parameter magnetometer block with its "
                "configuration-not-a-constant note, and each ladder row's evidence against "
                "tab:tc-schedule.",
    },
    seed=None,
    params={
        "stage_dimensions": {s[0]: s[2] for s in STAGES},
        "dimension_sources": {
            "6": "ch:attitude-filters, sec:af-mekf -- [atterr; delta b_g] in R^6",
            "15": "eq:ot-errorstate",
            "17": "eq:tc-clockstate (clock bias + drift, in metres)",
            "31": "17 + lever arm 3 (eq:tc-leverarm) + time offset 1 + magnetometer "
                  "calibration 9 (ch:online-calibration's nine-parameter ellipsoid fit) "
                  "+ motion-model scale 1 -- a CONFIGURATION, disclosed as such on the page",
        },
        "ladder_source": "tab:tc-schedule (sec:tc-tuning), same eight rows, same order, "
                         "same 'observed by' text",
        "ladder_blocks": [r[0].replace("\\\\", " ") for r in LADDER],
        "style_source": "book/figures/tikzstyle.tex",
    },
)
