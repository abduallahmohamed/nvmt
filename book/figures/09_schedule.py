"""fig:tc-schedule -- one filter does not mean one update rate (sec:tc-tuning).

DATA-FREE TikZ timeline (illustration/TikZ, no numeric cache, and deliberately
NO NUMBERS ON THE AXIS).

WHAT IT ARGUES (one thing): the blocks of one large state are corrected on
entirely different schedules, ordered by when the evidence that observes each
one arrives.

THE ROWS ARE tab:tc-schedule's LAST COLUMN, DRAWN IN TIME. The FIGREQ is
explicit that the two artifacts must agree block for block, so the eight rows
below are transcribed from that table in its own order, and each row's SCHEDULE
string is the table's own scheduling cell. If the table is edited, this list is
edited. Two artifacts on one page disagreeing about when the clock drift is
corrected is a defect a reader finds before any gate does.

CORRECTNESS CONSTRAINTS honoured (all three from the FIGREQ):
  1. NO HERTZ, no numbers, no tick values. The axis is labelled "one second" and
     nothing finer, because the rates belong to the platform and the receiver
     rather than to the architecture. Only ORDERING and relative spacing are
     drawn, and the figure says so on the axis.
  2. PROPAGATION IS NEVER DRAWN AS SKIPPED. This is an assert-by-omission trap:
     the paragraph after the figure refutes exactly the folklore that declining
     to correct a block saves the propagation, so a timeline with gaps in the
     propagation lane would assert the thing the text denies. Every row
     therefore carries a CONTINUOUS propagation rule for the whole second, and
     the correction marks sit ON that rule. A separate full-width band states
     that propagation runs unbroken for every block.
  3. The three regimes must read as three, not as a ramp: navigation states on
     every step, clock states when their own measurement arrives, calibration
     and mounting blocks only when the motion makes them observable.

LAYOUT PLAN (display cm):
  * one time axis at the bottom spanning the second; eight rows above it.
  * left column: block names, right-aligned, outside the lane area.
  * each row = a continuous light propagation rule across the full second, plus
    correction marks at that block's own cadence.
  * right column: the scheduling phrase from the table, in gray.
  * rows are grouped by regime with a hairline between groups, so the three
    cadences read as three.
  Z-ORDER: correction marks are drawn after the propagation rules so a mark
  never disappears under a lane; nothing else overlaps by construction.

Warm palette roles (chapter-wide): slate = the navigation states, amber = the
receiver clock, sage = the slow calibration and mounting blocks, gray = the
propagation scaffold and all notes.

DOMAIN SIGN-OFF OWED: Kalman -- that every row's cadence matches the table's
scheduling column, and that the propagation band says the right thing.

Run:  python3 figures/09_schedule.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09_schedule"

# ── the rows: tab:tc-schedule, in the table's own order ─────────────────────
# (block, role colour, correction phase-fractions across the drawn second,
#  the table's own scheduling phrase)
INERTIAL = [i / 20.0 + 0.025 for i in range(20)]      # "every step"
EPOCH = [0.12, 0.37, 0.62, 0.87]                      # epochs carrying a pseudorange
DOPPLER = [0.12, 0.62]                                # a subset: Doppler-bearing epochs
RARE = [0.62]                                         # evidence that arrives occasionally
NEVER = []                                            # frozen for this second

ROWS = [
    ("position, velocity,\\\\attitude", "figslate", INERTIAL,
     "propagate and correct every step"),
    ("gyroscope and\\\\accelerometer bias", "figslate", INERTIAL,
     "correct every step; expect slow convergence"),
    ("receiver clock bias", "figamber", EPOCH,
     "correct on every epoch that carries a pseudorange"),
    ("receiver clock drift", "figamber", DOPPLER,
     "correct on Doppler; propagate otherwise"),
    ("inertial-to-antenna\\\\lever arm", "figsage", NEVER,
     "release only on a platform that rotates; frozen here"),
    ("inertial-to-GNSS\\\\time offset", "figsage", RARE,
     "correct opportunistically; freeze when benign"),
    ("magnetometer\\\\calibration", "figsage", NEVER,
     "correct when the rotation ladder is satisfied"),
    ("motion-model scale", "figsage", EPOCH,
     "correct while fixes arrive; freeze through an outage"),
]
GROUP_AFTER = {1, 3}          # hairlines after the navigation and the clock groups

# ── geometry (cm) ────────────────────────────────────────────────────────────
# Lane length is a FIT constant, not a taste one: at 8.6 cm the canvas came out
# 466 pt and the 0.92\linewidth include scaled to 0.78, putting \scriptsize at
# 5.5 pt -- far under the 6 pt floor.
LANE_L, LANE_R = 0.0, 6.40          # the drawn second
ROW_H = 0.86
NAME_X = LANE_L - 0.25              # block names end here
SCHED_X = LANE_R + 0.30             # scheduling phrases start here
TOP = 0.0
ys = [TOP - (i + 0.5) * ROW_H for i in range(len(ROWS))]
AXIS_Y = ys[-1] - 0.72


def x(frac):
    return LANE_L + frac * (LANE_R - LANE_L)


# Hyphenation OFF for the whole picture. `align=center`/`align=left` set ragged
# text, and TeX hyphenates freely in ragged setting to reduce raggedness -- so
# widening a node does NOT stop it. Only an infinite hyphen penalty does.
parts = [r"\begin{tikzpicture}[x=1cm, y=1cm]",
         r"  \hyphenpenalty=10000 \exhyphenpenalty=10000 \relax"]
A = parts.append

for i, ((name, colour, marks, sched), y) in enumerate(zip(ROWS, ys)):
    # THE PROPAGATION RULE: continuous for the whole second, every block, always.
    A(rf"  \draw[figgray!38, line width=0.7pt] ({LANE_L},{y:.3f}) -- ({LANE_R},{y:.3f});")
    for m in marks:
        A(rf"  \draw[{colour}, line width=1.5pt] ({x(m):.3f},{y - 0.175:.3f}) -- "
          rf"({x(m):.3f},{y + 0.175:.3f});")
    if not marks:
        # kept SHORT and inside the lane: the long form overran the scheduling
        # column, which already says why this block is not corrected.
        A(rf"  \node[font=\scriptsize, color=figgray, anchor=south] "
          rf"at ({x(0.5):.3f},{y + 0.07:.3f}) {{\emph{{propagated only}}}};")
    A(rf"  \node[anchor=east, align=right, font=\scriptsize, color=figink, text width=24mm] "
      rf"at ({NAME_X},{y:.3f}) {{{name}}};")
    A(rf"  \node[anchor=west, align=left, font=\scriptsize, color=figgray, text width=46mm] "
      rf"at ({SCHED_X},{y:.3f}) {{{sched}}};")
    if i in GROUP_AFTER:
        yb = y - ROW_H / 2
        A(rf"  \draw[figgray!25, line width=0.4pt] ({NAME_X - 2.45},{yb:.3f}) -- "
          rf"({SCHED_X + 4.25},{yb:.3f});")

# ── the time axis: an extent, never a rate ──────────────────────────────────
A(rf"  \draw[{{Latex[length=2.0mm]}}-{{Latex[length=2.0mm]}}, figgray, line width=0.7pt] "
  rf"({LANE_L},{AXIS_Y:.3f}) -- ({LANE_R},{AXIS_Y:.3f});")
A(rf"  \node[anchor=north, font=\scriptsize, color=figink] "
  rf"at ({(LANE_L + LANE_R) / 2:.2f},{AXIS_Y - 0.14:.3f}) {{one second}};")
A(rf"  \node[anchor=north, align=center, font=\scriptsize, color=figgray, text width=100mm] "
  rf"at ({(LANE_L + LANE_R) / 2:.2f},{AXIS_Y - 0.60:.3f}) "
  rf"{{Spacing shows \emph{{ordering}}, not rate.}};")

# ── the propagation band: the assert-by-omission guard, stated in words ─────
A(rf"  \node[warmnote, fill=figgray!7, draw=none, anchor=north, align=center, "
  rf"font=\scriptsize, text width=108mm] at ({(LANE_L + LANE_R) / 2:.2f},{AXIS_Y - 1.32:.3f}) "
  rf"{{The thin gray rule under every row runs unbroken for the whole second: \textbf{{every block "
  rf"is propagated on every step}}, whether or not it is corrected. Declining a correction does not "
  rf"skip the covariance.}};")

A(r"\end{tikzpicture}")

BODY = "\n".join(parts)
compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ timeline (illustration/TikZ), no numeric cache and NO NUMBER "
                "ANYWHERE ON THE AXIS. The eight rows are tab:tc-schedule's own rows in "
                "the table's own order, and each row's right-hand phrase is that table's "
                "own scheduling cell, because the FIGREQ requires the two artifacts to "
                "agree block for block -- if the table is edited, this row list is "
                "edited. All three FIGREQ correctness constraints honoured: (1) NO HERTZ "
                "and no tick values; the axis is labelled 'one second' and nothing finer, "
                "and the figure states on the page that the spacing shows ordering only, "
                "because the rates belong to the platform and the receiver rather than to "
                "the architecture; (2) PROPAGATION IS NEVER DRAWN AS SKIPPED -- this is an "
                "assert-by-omission trap, since the paragraph after the figure refutes "
                "exactly the folklore that declining a correction saves the propagation, "
                "so every row carries a CONTINUOUS gray propagation rule across the whole "
                "second with the correction marks sitting on it, and a note band says so "
                "in words; (3) the three regimes read as three, separated by hairlines: "
                "navigation states on every step, clock states when their own measurement "
                "arrives, calibration and mounting blocks only when the motion makes them "
                "observable. The two blocks with no correcting evidence in the drawn "
                "second are labelled as propagated-only rather than left as an empty lane, "
                "so an empty row cannot be misread as a missing row. Palette roles held "
                "across the chapter: slate = navigation states, amber = the receiver "
                "clock, sage = the slow calibration and mounting blocks, gray = "
                "propagation scaffold and notes. DOMAIN SIGN-OFF OWED: Kalman, that every "
                "row's cadence matches the table's scheduling column.",
    },
    seed=None,
    params={
        "rows_source": "tab:tc-schedule (sec:tc-tuning), same order, same scheduling text",
        "rows": [r[0].replace("\\\\", " ") for r in ROWS],
        "correction_marks_per_row": {r[0].replace("\\\\", " "): len(r[2]) for r in ROWS},
        "axis": "one second, unlabelled -- ordering only, no hertz by construction",
        "style_source": "book/figures/tikzstyle.tex",
    },
)
