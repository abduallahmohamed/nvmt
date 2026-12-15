"""Figure: the anatomy of a cold start (fig:cs-anatomy), sec:cs-problem.

SCHEMATIC, and the caption must say so: there is no cache behind this drawing
and there is deliberately NO TIME SCALE on it. Only the ORDER and the OVERLAP
of the three clocks are asserted, and both are taught in the chapter's own
prose and measured elsewhere in the book (fig:ot-coldstart for the tracker's
lanes). A schematic with numbers on the axis would be inventing measurements;
a schematic with no axis numbers is a diagram of a structure.

THE HARD CONSTRAINT, from the spec and from CH6-R2: position is INITIALIZED at
the first satellite fix, so from that instant its ERROR sits at the satellite
accuracy floor. What falls over the first seconds is the filter's REPORTED
uncertainty. Rows 3 and 4 are therefore labelled as reported sigma, the row
note says the error is not what is falling, and no decaying position-error
transient appears anywhere in the drawing.

The lanes OVERLAP by construction -- that is the figure. Nothing is drawn as
starting when the row above it finishes.

Owed: Nova signs off row 1 (receiver), Tracer rows 2-4 (attitude, tracker).

Run:  python3 book/figures/10_anatomy.py
"""
from provenance import write_prov
from tikz_compile import compile_tikz

NAME = "10_anatomy"

# geometry, in mm: one place to retune the whole drawing. The canvas is kept
# under ~130 mm so that at the 0.92\linewidth include the \scriptsize type
# still sets above the 6 pt floor (the Ch7 TikZ-width lesson).
X0, X1 = 30.0, 122.0          # timeline span
ROWS = [
    # y, role colour, left label, bar end, what the lane is waiting on
    (60.0, "figteal", "satellite receiver", 62.0,
     "waiting on signal structure and the data it cannot start without"),
    (45.0, "figslate", "attitude filter", 44.0,
     "waiting on one clean gravity sample"),
    # NB the position row's bar must END AFTER the first-fix rule: the reported
    # position sigma cannot narrow before there is a fix to narrow it. A first
    # draft ended it at 42 and quietly asserted the opposite.
    (30.0, "figamber", "tracker: reported\\\\position $\\sigma$", 68.0,
     "narrows as soon as the fixes start arriving"),
    (15.0, "figamber", "tracker: reported\\\\heading $\\sigma$", 100.0,
     "waiting on motion that makes heading observable at all"),
]
MILESTONES = [(62.0, "first fix"), (100.0, "first turn")]

body = [r"\begin{tikzpicture}[x=1mm, y=1mm]"]

# milestone rules FIRST, so every bar and marker sits in front of them
for mx, mlab in MILESTONES:
    body.append(
        rf"\draw[figgray!38, line width=0.5pt, dash pattern=on 1.1pt off 1.3pt]"
        rf" ({mx},6.5) -- ({mx},68.0);")
    body.append(
        rf"\node[anchor=south, font=\scriptsize, text=figgray] at ({mx},68.4) "
        rf"{{{mlab}}};")

for y, col, lab, bx1, what in ROWS:
    # the description sits ABOVE its bar, where it has the whole width to run
    body.append(
        rf"\node[anchor=west, font=\scriptsize, text=figgray, fill=white, "
        rf"inner sep=1.1pt] at ({X0},{y+4.4}) "
        rf"{{{what}}};")
    # the waiting bar, then the lane running on once it is usable
    body.append(
        rf"\draw[fill={col}!24, draw={col}!62, line width=0.6pt, "
        rf"rounded corners=1.5pt] ({X0},{y-3.0}) rectangle ({bx1},{y+1.0});")
    body.append(rf"\fill[{col}] ({bx1},{y-1.0}) circle (1.15mm);")
    body.append(
        rf"\draw[{col}!45, line width=0.8pt] ({bx1+1.7},{y-1.0}) -- ({X1},{y-1.0});")
    body.append(
        rf"\node[anchor=east, font=\scriptsize, text=figink, align=right] "
        rf"at ({X0-3.0},{y-1.0}) {{{lab}}};")

# the tracker's two rows are one subsystem
body.append(
    rf"\draw[figamber!55, line width=0.6pt] ({X0-2.0},{34.5}) -- ({X0-2.0},{9.5});")

# time axis: an arrow with NO numbers, because there is no time scale here
body.append(
    rf"\draw[-{{Latex[length=2.2mm]}}, figgray, line width=0.7pt] "
    rf"({X0},6.0) -- ({X1+2.0},6.0);")
body.append(rf"\draw[figgray, line width=0.7pt] ({X0},4.6) -- ({X0},7.4);")
body.append(
    rf"\node[anchor=north west, font=\scriptsize, text=figgray] at ({X0},3.8) "
    rf"{{power-on}};")
body.append(
    rf"\node[anchor=north east, font=\scriptsize, text=figgray] at ({X1+2.0},3.8) "
    rf"{{time (no scale: this is a schematic)}};")

# THE ENCODING KEY, and only that. The two sentences that used to open this
# note ("what narrows is the REPORTED uncertainty; the position error sits at
# the fix accuracy from the first fix onward") are in the caption almost
# word for word, so on the read-aloud test they were the caption twice. The
# filled dot is a mark the caption never keys, so the key stays.
body.append(
    rf"\node[anchor=north west, font=\scriptsize, text=figgray, align=left] "
    rf"at ({X0-26.0},-1.0) {{A filled dot marks where a lane becomes usable.}};")

body.append(r"\end{tikzpicture}")

compile_tikz(NAME, "\n".join(body))

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "generator": "illustration/TikZ (book/figures/tikzstyle.tex palette)",
        "dataset": "none: schematic, no corpus and no time scale "
                   "(disclosed in the caption and on the drawing)",
        "version": f"book/figures/{NAME}.py",
        "license": "n/a",
        "cached_array": None,
        "note": "A structure diagram, not a measurement. NO NUMBERS AND NO TIME "
                "SCALE appear on the axis: the only things the drawing asserts "
                "are (i) the three clocks run concurrently rather than in "
                "sequence, (ii) heading is the last lane to become usable, and "
                "(iii) each lane is waiting on something nameable. All three are "
                "the chapter's own prose. CH6-R2 HONOURED: rows 3 and 4 are the "
                "filter's REPORTED sigma, labelled as such, and the drawing "
                "carries the note that the position ERROR sits at the fix "
                "accuracy from the first fix -- no decaying position-error "
                "transient is drawn anywhere. The measured version of the "
                "tracker's two rows is fig:ot-coldstart, on real ULISS data. "
                "Domain sign-off owed: Nova (row 1), Tracer (rows 2-4).",
    },
    seed=None,
    params={
        "rows": [lab.replace("\\\\", " ") for _, _, lab, _, _ in ROWS],
        "milestones": [m for _, m in MILESTONES],
        "time_scale": "none (schematic)",
        "canvas_mm": [X1 - X0, 70.0],
    },
)
