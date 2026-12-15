"""Figure: the precision ladder (fig:cs-tiers), sec:cs-tiers.

SCHEMATIC BANDS ON A REAL LOG AXIS, and the distinction matters. The AXIS is a
scale: decade ticks at 1 m, 10 m, 100 m, 1 km and 10 km, and nothing else. The
BANDS are schematic spans of the geographic feature each decision turns on, and
the figure claims NO dimension for any of them -- Nova's spec makes the band
edges conditional on a `10_sources`-style cache of sourced feature dimensions
that does not exist, and rules that absent it "the bands are drawn against the
decade ticks alone and the caption claims no dimension". So no band carries a
number, and the drawing says so on its face.

THE SINGLE TAKEAWAY IS THE ORDER-OF-MAGNITUDE SEPARATION, so the axis is
logarithmic and the bands are deliberately not equally spaced. A linear axis
would destroy the figure.

LANE IS A DIFFERENT REGIME, not one notch better than side-of-street: it is the
only rung this book's suite does not reach at power-on, and it is drawn
differently (gray, dashed, no fill weight) and said in words.

NO STANDARDS TARGET APPEARS HERE. Targets live in tab:cs-sources, labelled as
targets. Nova signs off: the drawing asserts a scale claim.

Run:  python3 book/figures/10_tiers.py
"""
import math

from provenance import write_prov
from tikz_compile import compile_tikz

NAME = "10_tiers"

# the axis: x_mm = X_AT_1M + MM_PER_DECADE * log10(metres)
X_AT_1M, MM_PER_DECADE = 16.0, 25.0
DECADES = [(1, "$1$\\,m"), (10, "$10$\\,m"), (100, "$100$\\,m"),
           (1000, "$1$\\,km"), (10000, "$10$\\,km")]


def xm(metres):
    return X_AT_1M + MM_PER_DECADE * math.log10(metres)


# (y, lo_m, hi_m, tier name, the decision it unlocks, reachable at power-on)
TIERS = [
    # `side` is which side of the band the labels hang on: the city band sits
    # at the far right of the axis, so its label goes LEFT into the empty
    # top-left quadrant. Labelling every row on the right made the canvas
    # 187 mm wide, which would have set \scriptsize at 4.6 pt on the page.
    (52.0, 1500.0, 15000.0, "which \\emph{city}",
     "which map to load, which magnetic model a heading needs", True),
    (38.0, 20.0, 80.0, "which \\emph{street}",
     "which road you are on, and which way it runs", True),
    (24.0, 4.0, 12.0, "which \\emph{side} of the street",
     "which pavement you are standing on", True),
    (11.8, 1.5, 3.5, "which \\emph{lane}",
     "which lane you are driving in", False),
]

body = [r"\begin{tikzpicture}[x=1mm, y=1mm]"]

# decade rules first, behind everything
for v, lab in DECADES:
    body.append(
        rf"\draw[figgray!30, line width=0.4pt, dash pattern=on 1.0pt off 1.4pt] "
        rf"({xm(v)},2.0) -- ({xm(v)},58.0);")
    body.append(
        rf"\node[anchor=north, font=\scriptsize, text=figgray] at ({xm(v)},1.4) "
        rf"{{{lab}}};")

body.append(
    rf"\draw[figgray, line width=0.6pt] ({xm(0.8)},2.0) -- ({xm(2.2e4)},2.0);")
body.append(
    rf"\node[anchor=north, font=\scriptsize, text=figgray] "
    rf"at ({(xm(0.8) + xm(2.2e4)) / 2},-2.6) "
    rf"{{horizontal position error the decision needs you to beat}};")

for y, lo, hi, name, decision, reachable in TIERS:
    x0, x1 = xm(lo), xm(hi)
    if reachable:
        body.append(
            rf"\draw[fill=figslate!22, draw=figslate!65, line width=0.7pt, "
            rf"rounded corners=1.5pt] ({x0},{y-3.2}) rectangle ({x1},{y+3.2});")
    else:
        body.append(
            rf"\draw[fill=figgray!8, draw=figgray!55, line width=0.7pt, "
            rf"rounded corners=1.5pt, dash pattern=on 1.8pt off 1.4pt] "
            rf"({x0},{y-3.2}) rectangle ({x1},{y+3.2});")
    # direct label, anchored to the band's own edge and never on it, on
    # whichever side of the band has the room
    left = lo > 1000.0
    anch, ax = ("east", x0 - 2.6) if left else ("west", x1 + 2.6)
    body.append(
        rf"\node[anchor={anch}, font=\scriptsize, text=figink, fill=white, "
        rf"inner sep=1.0pt] "
        rf"at ({ax},{y+1.9}) {{{name}}};")
    body.append(
        rf"\node[anchor={anch}, font=\scriptsize, text=figgray, fill=white, "
        rf"inner sep=1.0pt] "
        rf"at ({ax},{y-2.0}) {{{decision}}};")

# the lane rung is a different regime, and the drawing says so -- as a third
# line of the lane row's own label, so nothing sits on the axis
LANE_Y = TIERS[-1][0]
body.append(
    rf"\node[anchor=west, font=\scriptsize, text=figgray, fill=white, "
    rf"inner sep=1.0pt] "
    rf"at ({xm(TIERS[-1][2])+2.6},{LANE_Y-5.6}) "
    rf"{{dashed: the one rung this book's suite does not reach at power-on}};")

# THE DISCLOSURE, compressed to one line. The two-line version said what the
# caption says almost word for word ("the decade ticks are the scale ... the
# drawing claims no dimension for any of them"), which on the read-aloud test
# is the caption printed twice. What must stay on the drawing is the SCOPE tag
# that stops a reader measuring a band; that is one line, not three clauses.
body.append(
    rf"\node[anchor=north west, font=\scriptsize, text=figgray, align=left] "
    rf"at ({xm(0.8)},-8.0) "
    rf"{{The decade ticks are the scale; the bands are schematic and claim no "
    rf"dimension.}};")

body.append(r"\end{tikzpicture}")

compile_tikz(NAME, "\n".join(body))

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "generator": "illustration/TikZ (book/figures/tikzstyle.tex palette), "
                     "bands placed by hand against a real logarithmic axis",
        "dataset": "none: schematic bands, no corpus and no sourced feature "
                   "dimensions (disclosed on the drawing and in the caption)",
        "version": f"book/figures/{NAME}.py",
        "license": "n/a",
        "cached_array": None,
        "note": "The AXIS is a scale (decade ticks only); the BANDS are "
                "schematic and the figure claims no dimension for any of them, "
                "which is exactly the fallback Nova's spec rules for the case "
                "where a cache of sourced feature dimensions does not exist. "
                "It does not: `10_tiers` was declined by the cache owner on "
                "Nova's own if-and-only-if (no citable geometry standard). IF "
                "that cache ever lands with tier_name / feature_lo_m / "
                "feature_hi_m / feature_source_key rows, the band edges come "
                "from it and the caption names the source; the draw code reads "
                "the TIERS table at the top of this script and nothing else "
                "would have to change. The lane rung is drawn as a DIFFERENT "
                "REGIME (dashed, unfilled) because it is the one rung this "
                "book's suite does not reach at power-on. No standards target "
                "appears here: targets live in tab:cs-sources, labelled. "
                "Domain sign-off owed: Nova (the drawing asserts a scale claim).",
    },
    seed=None,
    params={
        "axis_decades_m": [v for v, _ in DECADES],
        "mm_per_decade": MM_PER_DECADE,
        "bands_m": {name.replace("\\emph{", "").replace("}", ""): [lo, hi]
                    for _, lo, hi, name, _, _ in TIERS},
        "band_edges_are_claimed": False,
        "reachable_at_power_on": {name.replace("\\emph{", "").replace("}", ""): r
                                  for _, _, _, name, _, r in TIERS},
    },
)
