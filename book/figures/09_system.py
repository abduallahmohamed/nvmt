"""fig:tc-system -- the complete system, chapter by chapter (sec:tc-complete-system).

DATA-FREE TikZ diagram (illustration/TikZ, no numeric cache). The book's ONE
big-picture figure, and the chapter's only [p] float: it is sized to be read as
a poster at full page width rather than squeezed into a text-width slot.

WHAT IT ARGUES (one thing): the book builds one chain, and a real product is a
DELIBERATE CHOICE of blocks from it -- not a partial build of some ideal.

BLOCKS ARE LABELLED BY CHAPTER NAME, NEVER BY CHAPTER NUMBER. Chapter numbering
in this book has churned repeatedly (the motion-model chapter split in two, and
this chapter moved from seven to eight to nine), and a number baked into a
vector PDF is a stale surface waiting to happen. Every block carries the
chapter's short title instead, which is stable and reads better on a poster.

THE FOUR CORRECTNESS CONSTRAINTS FROM THE FIGREQ, AND HOW EACH IS DISCHARGED:
  1. The boundary encloses what sec:tc-unified actually absorbs and NO MORE:
     the navigation state, the clock states, the calibration parameters, the
     mounting geometry, the time offsets, and the motion model's PARAMETERS.
     The motion model itself and the conditioning stage stay OUTSIDE it, drawn
     upstream, and the scale chip inside says "the model stays upstream" in
     words -- rather than by a parameter arrow that would have to cross the
     whole diagram to reach the chip.
  2. The outdoor tracker is a COMPLETE SYSTEM IN ITS OWN RIGHT, not a
     subassembly. It is drawn at hero weight, it is the only block inside the
     region with its own labelled output to the track, and it carries the
     sentence in full. A dashed outline around a solid block reads as scope,
     not as ownership, and the two output arrows converging on one track are
     what make that unambiguous.
  3. Every block in the main path carries its chapter. A block with no chapter
     would be a block this book does not build, and there are none.
  4. What is MISSING is drawn OUTSIDE the boundary, in gray, in a band that
     says so: a map with landmarks and loop closure (nowhere in this book),
     cold start from genuinely nothing, and post-deployment monitoring (both
     of them chapters ahead). Otherwise the figure would promise work the book
     does not do -- or, as it did until 2026-08-22, DENY work the book does.

LAYOUT PLAN (display cm, y running downward from 0):
  * Two chains descend in parallel -- the inertial one on the left, the
    satellite one on the right -- through three rows each.
  * A fourth row holds the two things the conditioned inertial stream feeds
    that are not the estimator: the attitude filter and the motion model. The
    stream itself continues STRAIGHT DOWN its own chain lane, which is why
    those two blocks sit at 1.40 and 7.40 and leave that lane clear: an
    upstream trunk that has to move sideways to get past a block is exactly
    the crossing this layout exists to avoid, and a first pass that ran the
    trunk through a corridor at 4.15 crossed the arrow to the motion model on
    the way there. Every arrow leaves a NAMED NODE ANCHOR rather than a
    guessed offset from a block centre -- see block() for why that matters.
  * Five inputs then drop STRAIGHT DOWN into the estimator region, each at its
    own x, in a left-to-right order that matches their chains (inertial-side
    inputs left, satellite-side right). No input arrow crosses another, and
    none crosses a block, by construction. Their entry labels are STAGGERED on
    two rows inside the region, because five labels on one row cannot clear one
    another at this width.
  * The region holds the tracker's state, the clock states, and the three
    augmentation chips; the dashed outline spans all of them.
  Z-ORDER: the dashed region outline is drawn FIRST, so every block and every
  arrowhead sits on top of it and nothing is buried under a fill.

Palette roles, held across the chapter: slate = the estimator and its states,
teal = the satellite side, amber = the receiver clock, sage = the motion model
and the calibration/mounting augmentation, gray = raw inputs, scaffold, and
everything this book does not build.

DOMAIN SIGN-OFF OWED: Kalman -- that the boundary encloses exactly what
sec:tc-unified absorbs, and that the tracker reads as complete on its own.

Run:  python3 figures/09_system.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09_system"

# ── geometry (cm). Sized against the INCLUDE width, not the canvas: at
# 0.95\linewidth the include is 376 pt = 13.26 cm, so a canvas held at ~13.2 cm
# scales 1.0 and \scriptsize keeps its full 7 pt on the printed page. Height is
# budgeted against a [p] float, MEASURED rather than estimated: \textheight is
# 582.4 pt, this caption's box measures 105.2 pt at font=small, and
# \abovecaptionskip is 10 pt, so the drawing has 467.2 pt to work in. It lands
# at 454.5 pt, leaving about 13 pt -- thin enough that ONE extra caption line
# would overflow the float, which is flagged to Tex rather than assumed away.
LX, RX = 3.15, 10.05                # the two chain lanes
ROW = [-0.70, -2.40, -4.10]         # the three shared-pipeline rows
R4 = -6.20                          # attitude filter + motion model
# The conditioned-inertial trunk runs STRAIGHT DOWN the left chain's own lane
# (x = LX), which is why the two row-four blocks are placed to leave that lane
# clear: 0.35-2.45 and 5.15-9.65, so the trunk never detours around a block.
# A first pass put the trunk in a corridor at 4.15 and it crossed the arrow to
# the motion model on the way there -- an upstream trunk that has to move
# sideways is the crossing this layout exists to avoid.
AFX, MMX = 1.40, 7.40
RAW = 12.60                         # the raw-observable bypass lane
DROPS = (AFX, LX, MMX, RX, RAW)     # left-to-right, matching the two chains
REG_T, REG_B = -7.80, -13.25        # the dashed region
REG_L, REG_R = 0.10, 13.10
BLK_Y = -10.45                      # the tracker state + the clock states
CHIP_Y = -12.45
TRACK_Y = -14.05
MISS_Y = -14.90
OUT_LANE = 1.25                     # the tracker's own output leaves down this
                                    # free lane at the region's left, clear of
                                    # the chips, so it crosses nothing

parts = [r"\begin{tikzpicture}[x=1cm, y=1cm]",
         # Hyphenation off at PICTURE scope: align=center sets ragged text, and
         # TeX hyphenates freely in ragged setting to reduce raggedness, so
         # widening a node does NOT stop a break. Only an infinite penalty does.
         r"  \hyphenpenalty=10000 \exhyphenpenalty=10000 \relax"]
A = parts.append


def block(name, x, y, title, chapter, colour, tw=40, hero=False, sub=None,
          kind="warmblock"):
    """Every block is NAMED so arrows can leave from its real anchor.

    A first pass departed each arrow at a guessed offset from the block centre
    and every one of those guesses was too small: the arrows started INSIDE
    their own boxes and emerged through the border, which is why the pipeline
    connectors looked stubby and the fan to the motion model appeared to trace
    the block's bottom edge. A node's height is set by its content, so it can
    only be known by TikZ -- guessing it is the bug, and naming the node is the
    fix that makes the whole class impossible.
    """
    body = rf"\textbf{{{title}}}"
    if sub:
        body += rf"\\[1.5pt]{{\color{{figgray}}\scriptsize {sub}}}"
    body += rf"\\[2.5pt]{{\color{{figgray}}\scriptsize\itshape {chapter}}}"
    style = (rf"{kind}, draw={colour}, fill={colour}!12, text width={tw}mm, "
             rf"align=center, font=\scriptsize, minimum height=9mm")
    if hero:
        style += ", warmhero"
    A(rf"  \node[{style}] ({name}) at ({x:.2f},{y:.2f}) {{{body}}};")


def flow(a, b, colour, out=None, into=None, w=1.05, loose=None):
    """One arrow language for the whole figure: a single Latex head, one
    weight, the role colour, and a gentle bend only where a corner is needed.
    `a` and `b` are TikZ coordinate strings -- a named node anchor wherever a
    node is involved, an explicit pair only for the region edges."""
    path = a
    if out is None:
        path += f" -- {b}"
    else:
        ls = "" if loose is None else f", looseness={loose}"
        path += f" to[out={out}, in={into}{ls}] {b}"
    A(rf"  \draw[-{{Latex[length=2.4mm,width=1.9mm]}}, {colour}, line width={w}pt, "
      rf"rounded corners=2pt] {path};")


# ── the dashed region FIRST, so every block and head sits above it. FILL BEFORE
# STROKE: a fill drawn after its own outline erases half the dashes and nothing
# warns you -- a wrong-order fill buries elements silently.
A(rf"  \fill[figslate!4, rounded corners=6pt] ({REG_L},{REG_T}) rectangle ({REG_R},{REG_B});")
A(rf"  \draw[figslate!70, line width=1.1pt, rounded corners=6pt, "
  rf"dash pattern=on 3.2pt off 2.4pt] ({REG_L},{REG_T}) rectangle ({REG_R},{REG_B});")
A(rf"  \node[anchor=north west, align=left, font=\scriptsize, color=figslate] "
  rf"at ({REG_L + 0.22:.2f},{REG_T - 0.14:.2f}) "
  rf"{{\textbf{{one filter, all the states}} \;{{\color{{figgray}}\itshape "
  rf"this chapter -- everything inside this outline is estimated together}}}};")

# ── the inertial chain (left) ───────────────────────────────────────────────
block("imu", LX, ROW[0], "where the sensor sits", "Inside the IMU", "figgray",
      sub="what an inertial unit really reports", kind="warminput", tw=44)
block("cal", LX, ROW[1], "calibration", "Online Calibration", "figslate",
      sub="hard-iron, soft-iron, bias", tw=44)
block("cond", LX, ROW[2], "signal conditioning", "Conditioning the Signal", "figslate",
      sub="cleaned signals and health flags", tw=44)

# ── the satellite chain (right) ─────────────────────────────────────────────
block("sat", RX, ROW[0], "the satellite signal", "GNSS: The Signal from Space",
      "figgray", sub="what a pseudorange means", kind="warminput", tw=44)
block("obs", RX, ROW[1], "observable conditioning", "GNSS: The Signal from Space",
      "figteal", sub="what the city does to the signal", tw=44)
block("fix", RX, ROW[2], "position solution", "GNSS: The Signal from Space",
      "figteal", sub="a finished fix, computed from those epochs", tw=44)

# ── row four: what the conditioned stream feeds besides the estimator ───────
block("att", AFX, R4, "attitude filter", "Attitude Filters", "figslate",
      sub="the error-state estimator itself", tw=21)
block("mot", MMX, R4, "motion model", r"Classical Motion Models\\Learned Motion Models",
      "figsage", sub="displacement between fixes, its uncertainty calibrated", tw=42)

# ── the chain arrows, every one from a real node anchor ─────────────────────
flow("(imu.south)", "(cal.north)", "figslate")
flow("(cal.south)", "(cond.north)", "figslate")
flow("(sat.south)", "(obs.north)", "figteal")
flow("(obs.south)", "(fix.north)", "figteal")
# The conditioned stream fans OUTWARD from its own block edge: left to the
# attitude filter, right to the motion model, and straight down its own lane
# into the estimator. Every departure x is ordered the same way as its
# destination x, so the three cannot cross one another.
# The attitude-filter feed departs at exactly AFX, so it is a STRAIGHT DROP:
# between two vertical tangents 4.5 mm apart, any sideways offset becomes a
# visible hook, and the cheapest cure is to remove the offset.
flow(f"([xshift={(AFX - LX) * 10:.1f}mm]cond.south)", "(att.north)", "figslate")
# The motion-model feed leaves the block's EAST side instead of its underside:
# a lateral feed with only 4.5 mm of vertical run and 20 mm of lateral run
# cannot arc from the bottom edge without tracing it.
flow("(cond.east)", "([xshift=-14mm]mot.north)", "figslate", out=0, into=90,
     loose=0.6)
flow("(cond.south)", f"({LX},{REG_T + 0.02})", "figslate", w=1.25)
# the raw observables bypass the position solve entirely -- that bypass IS the
# tight interface, so it gets its own lane rather than a branch off the fix
flow("(obs.east)", f"({RAW},{REG_T + 0.02})", "figteal", out=0, into=100,
     w=1.25, loose=0.22)
# the remaining drops into the region
flow("(att.south)", f"({AFX},{REG_T + 0.02})", "figslate")
flow("(mot.south)", f"({MMX},{REG_T + 0.02})", "figsage")
flow("(fix.south)", f"({RX},{REG_T + 0.02})", "figteal")

# ── entry labels: CENTRED UNDER THEIR OWN ARROWHEAD, staggered on two rows.
#
# VISTA GATE (2026-07-29). These were previously anchored to the SIDE of each
# drop, on the reasoning that a label must not sit on the arrow it names. That
# reasoning was wrong at the scale it mattered: a side-anchored label sits well
# to the RIGHT of its own arrowhead, which puts it nearer the NEXT arrow, and on
# the two teal drops it inverted the reading outright -- a reader tracing the
# position-fix arrow down landed on "raw observables". Ownership beats
# non-overlap, and the arrows terminate AT the region's top edge, so a label
# BELOW that edge cannot sit on an arrow anyway.
#
# The test each label now passes: follow its drop downward and the FIRST label
# whose x-span you enter is its own. The rows are assigned to make that true --
# the position fix takes row one so its label is the first thing under it, and
# the raw lane takes row two, which it reaches with row one clear at that x.
# The rightmost label is right-aligned rather than centred because a centred one
# would overhang the canvas, and overhang here is not cosmetic: it would grow
# the bbox and eat the 11.3 pt of page headroom this [p] float has. Its span
# still CONTAINS its own arrowhead, which is what the ownership test needs.
ENTRY = [
    # (drop x, anchor, row y, text width mm, text)  -- spans in the comments
    (AFX,  "north",      REG_T - 0.52, 16, r"orientation"),          # 0.60-2.20
    (MMX,  "north",      REG_T - 0.52, 20, r"displacement"),         # 6.40-8.40
    (RX,   "north",      REG_T - 0.52, 20, r"a finished fix"),       # 9.05-11.05
    (LX,   "north",      REG_T - 1.06, 26, r"conditioned inertial"), # 1.85-4.45
    (13.05, "north east", REG_T - 1.06, 22, r"raw observables"),     # 10.85-13.05
]
for x, anch, y, tw, txt in ENTRY:
    A(rf"  \node[anchor={anch}, align=center, font=\scriptsize, color=figgray, "
      rf"text width={tw}mm] at ({x:.2f},{y:.2f}) {{{txt}}};")

# ── the states themselves ───────────────────────────────────────────────────
A(rf"  \node[warmblock, warmhero, draw=figslate, fill=figslate!14, text width=58mm, "
  rf"align=center, font=\scriptsize, minimum height=12mm] (trk) at (4.10,{BLK_Y:.2f}) "
  rf"{{\textbf{{the outdoor tracker}}\\[1.5pt]"
  rf"position, velocity, attitude and both inertial biases, in one state\\[2.5pt]"
  rf"{{\color{{figgray}}\scriptsize\itshape Outdoor Tracking}}\\[1pt]"
  rf"{{\color{{figslate}}\scriptsize a complete system on its own}}}};")
A(rf"  \node[warmblock, draw=figamber, fill=figamber!12, text width=40mm, "
  rf"align=center, font=\scriptsize, minimum height=12mm] at (10.35,{BLK_Y:.2f}) "
  rf"{{\textbf{{the receiver clock}}\\[1.5pt]bias and drift, carried in metres"
  rf"\\[2.5pt]{{\color{{figgray}}\scriptsize\itshape this chapter}}}};")

# Each chip names the block AND where it used to arrive from, which is the
# section's own list: calibration from an earlier stage, mounting from a tape
# measure, scale measured once on a corpus. Keeping them to three lines is what
# stops the row from overlapping the blocks above -- a five-line chip did.
CHIPS = [
    (3.45, r"sensor calibration", r"arrived from Online Calibration"),
    (7.30, r"lever arm, time offset", r"arrived from a tape measure"),
    (11.15, r"motion-model scale", r"the model stays upstream"),
]
for x, name, note in CHIPS:
    A(rf"  \node[warmblock, draw=figsage, fill=figsage!12, text width=30mm, "
      rf"align=center, font=\scriptsize, minimum height=10mm] at ({x:.2f},{CHIP_Y:.2f}) "
      rf"{{\textbf{{{name}}}\\[1.5pt]{{\color{{figgray}}\scriptsize\itshape {note}}}}};")

# ── two outputs, one track: the tracker is complete on its own ───────────────
# The tracker's own output leaves down the free lane at the region's left edge
# (clear of the leftmost chip, which starts at 1.85) rather than straight down
# from the block, where it would have run through two chips.
A(rf"  \node[warmio, anchor=north] at (6.60,{TRACK_Y + 0.34:.2f}) {{the track}};")
# Keep the entire bend BELOW the augmentation row. A single Bezier from
# tracker to track bows into the sensor-calibration card.
A(rf"  \draw[-{{Latex[length=2.4mm,width=1.9mm]}}, figslate, line width=1.05pt] "
  rf"([xshift={(OUT_LANE - 4.10) * 10:.1f}mm]trk.south) -- "
  rf"({OUT_LANE},{REG_B - 0.25:.2f}) to[out=-90,in=180] (5.55,{TRACK_Y + 0.12:.2f});")
# departs in the CLEAR GAP between the last two chips (9.08 to 9.37), not
# under a chip corner
flow(f"(9.22,{REG_B})", f"(7.65,{TRACK_Y + 0.12:.2f})", "figslate",
     out=-90, into=0, w=1.25)
A(rf"  \node[anchor=north east, align=right, font=\scriptsize, color=figgray, "
  rf"text width=32mm] at (5.55,{TRACK_Y - 0.28:.2f}) {{the tracker's own output}};")
A(rf"  \node[anchor=north west, align=left, font=\scriptsize, color=figgray, "
  rf"text width=34mm] at (7.65,{TRACK_Y - 0.28:.2f}) {{this chapter's, one filter}};")

# ── what is not built here, outside the boundary and saying so ──────────────
# CONTENT SWAP (2026-08-22), and it is a two-part fix, because the band asserted
# TWO retired claims and the FIGREQ only routed one:
#   (1) the first item was "optimizing over a window of past states at once",
#       which sec:tc-methods now covers earlier in this same chapter (CH9-R12).
#       Replaced by the mapping / loop-closure gap, mirroring the prose's own
#       words ("Nothing in this book builds a map ... carries landmarks ...
#       closes the loop back onto its own past trajectory").
#   (2) the HEADER said "not built in this book" over all three items, and that
#       is now false for the other two: cold start is its own chapter and the
#       monitoring material is the book's last part, both of them \subfile'd
#       into main.tex today. The prose already draws that distinction (one gap
#       is outside the book, two are chapters ahead); the band did not. Header
#       is now "still missing", which is the prose paragraph's own name for the
#       list, and each item carries its own coverage status.
# Length held at 171 characters against the retired 170 so the band still sets
# on TWO lines: this is the chapter's only [p] float and a third line costs
# about 12 pt against 11.6 pt of measured headroom.
A(rf"  \node[anchor=north, align=center, font=\scriptsize, color=figgray, "
  rf"text width=118mm, rounded corners=4pt, fill=figgray!8, inner sep=6pt] "
  rf"at (6.60,{MISS_Y:.2f}) {{\textbf{{still missing}}: a map, with landmarks and loop "
  rf"closure, which this book does not build. Cold start from genuinely nothing "
  rf"and monitoring after deployment are chapters ahead.}};")

A(r"\end{tikzpicture}")

BODY = "\n".join(parts)
compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "VISTA GATE (2026-07-29), three fixes, none of which grew the page: the five entry labels were anchored to the SIDE of their drops and therefore sat 130-205 px right of their own arrowheads, which on the two teal drops inverted the reading outright (tracing the position-fix arrow landed a reader on 'raw observables'); each label is now CENTRED under its own arrowhead and the two rows are assigned so that following any drop downward the FIRST label whose x-span you enter is its own, with the rightmost right-aligned rather than centred because a centred one would overhang the canvas and eat the float's 11.6 pt of page headroom, its span still containing its arrowhead. The motion-model block's chapter line was not a chapter title and is now two italic lines quoting the exact short titles. The missing-work band's hard dashed rule is gone, the soft tint carrying it. TikZ block diagram (illustration/TikZ), no numeric cache and no printed "
                "number. The book's single big-picture figure and the chapter's only [p] "
                "float, sized to be read as a poster. BLOCKS ARE LABELLED BY CHAPTER NAME, "
                "NEVER BY NUMBER: numbering in this book has churned repeatedly (the "
                "motion-model chapter split in two and this chapter moved from seven to "
                "eight to nine), and a number baked into a vector PDF is a stale surface "
                "waiting to happen. THE FOUR FIGREQ CORRECTNESS CONSTRAINTS, each "
                "discharged: (1) the dashed outline encloses exactly what sec:tc-unified "
                "absorbs and no more -- the navigation state, the clock states, the "
                "calibration parameters, the mounting geometry and time offset, and the "
                "motion model's PARAMETERS. The motion model itself and the conditioning "
                "stage stay OUTSIDE, drawn upstream, and the scale chip inside the outline "
                "says 'the model stays upstream' in words rather than by a parameter arrow "
                "that would have to cross the whole diagram to reach the chip. (2) "
                "The outdoor tracker is drawn as a COMPLETE SYSTEM IN ITS OWN RIGHT, not a "
                "subassembly: hero line weight, the sentence 'a complete system on its "
                "own' on the block, and its OWN labelled output arrow to the track "
                "alongside this chapter's, so two systems converge on one output rather "
                "than one containing the other. (3) Every block in the main path carries "
                "its chapter; there is no unattributed block. (4) What is missing -- a map "
                "with landmarks and loop closure, cold start from genuinely nothing, "
                "post-deployment monitoring -- is drawn OUTSIDE the outline in a soft gray "
                "band headed 'still missing', each item carrying its own coverage status, "
                "so the figure neither promises a chapter that does not exist nor denies "
                "one that does. CONTENT SWAP 2026-08-22, two retired claims in one band and "
                "the FIGREQ routed only the first: the band's opening item was 'optimizing "
                "over a window of past states at once', which sec:tc-methods now covers "
                "EARLIER IN THE SAME CHAPTER (CH9-R12), and it is replaced by the mapping / "
                "loop-closure gap in the prose's own words; separately the band's HEADER read "
                "'not built in this book' over all three items, which is false for the other "
                "two now that the cold-start chapter and the production-assessment chapter "
                "are both subfiled into main.tex, so the header is now the prose paragraph's "
                "own name for the list. A figure is where a retired claim survives a prose "
                "fix, in both directions. LAYOUT: the conditioned inertial stream runs "
                "down a dedicated corridor (x = 4.15, clear from 3.55 to 4.75) and the "
                "attitude filter and motion model are placed to leave it, because an "
                "upstream trunk detouring around a block is exactly the crossing this "
                "layout exists to avoid; the raw observables get their own bypass lane "
                "rather than a branch off the finished fix, because that bypass IS the "
                "tight interface. All five inputs drop straight down into the region at "
                "their own x, in an order matching their chains, so no input arrow crosses "
                "another or any block. Entry labels are staggered on two rows because five "
                "will not clear on one at this width. Palette roles held across the "
                "chapter: slate = the estimator and its states, teal = the satellite side, "
                "amber = the receiver clock, sage = the motion model and the "
                "calibration/mounting augmentation, gray = raw inputs, scaffold and "
                "everything this book does not build. DOMAIN SIGN-OFF OWED: Kalman -- that "
                "the outline encloses exactly what sec:tc-unified absorbs, and that the "
                "tracker reads as complete on its own.",
    },
    seed=None,
    params={
        "float_spec": "[p], the chapter's only one -- the FIGREQ asks for a figure "
                      "readable as a poster",
        "chapter_labels": ["Inside the IMU", "Online Calibration",
                           "Conditioning the Signal", "Attitude Filters",
                           "GNSS: The Signal from Space", "Outdoor Tracking",
                           "Classical Motion Models", "Learned Motion Models",
                           "this chapter"],
        "inside_the_outline": ["the tracker's fifteen navigation states",
                               "the receiver clock bias and drift",
                               "sensor calibration", "lever arm and time offset",
                               "the motion model's scale"],
        "outside_the_outline": ["sensor placement", "calibration stage",
                                "signal conditioning", "the attitude filter",
                                "satellite observable conditioning",
                                "the position solution", "the motion model itself",
                                "a map with landmarks and loop closure (not in this book)",
                                "cold start from genuinely nothing (a chapter ahead)",
                                "post-deployment monitoring (a chapter ahead)"],
        "style_source": "book/figures/tikzstyle.tex",
    },
)
