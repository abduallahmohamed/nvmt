"""Figure: what each score reads (fig:mp-scoring), sec:mp-contract of the
motion-prediction chapter.

Concept SCHEMATIC, three panels, no cache, no measured data, no axis numbers.
TAKEAWAY: one average number hides the tail, the miss and the wobble; only
coverage reads the covariance.

  (a) one forecast, scored. An anchor; what happened (ink) leaves it and bends;
      the forecast mean (coral) leaves it straight. At four horizon marks the
      displacement error e(h) of eq:mp-horizon-error is an amber segment between
      the two; the last is labelled FDE and a brace under the four marks reads
      "ADE = their average". The forecast's covariance ellipse at the last mark
      contains the true endpoint (coverage). Behind, a faint fan of N sample
      paths with the one nearest the truth highlighted (best of N).
  (b) many forecasts, one horizon: a schematic error DENSITY (a log-normal
      shape; errors are norms and cannot be negative, so no Gaussian) read at
      the median, at the ninetieth percentile and at a miss threshold; the
      miss rate is the shaded area beyond the threshold and the long right
      run of the curve is the tail. The request named a cumulative curve; its
      own wording ("the area beyond the threshold") is an area, which only a
      density shows as one. Flagged to the owner.
  (c) the same target time, forecast twice: two forecasts issued one after the
      other along the observed track land at two points; the distance between
      them is the revision, and forecast jitter is revision / time between
      issues (the chapter's definition, sec:mp-contract).

All shapes are drawing parameters (recorded in the sidecar); the only formulas
are geometric (the CDF shape, the sample fan), and none is a claim about data.
Signs: Tracer; Kalman (coverage); Neo (best of N).

LAYOUT PLAN (mm; drawn for width=\\linewidth = 101.6 mm)
  (a) x 0..100, y 0..44. Paths end at the last mark X4 = 66; the ellipse
      spans x 58.5..73.5. Right column x >= 75.5 carries the three path labels
      at their end heights (asserted >= 4 mm apart). "FDE" sits right of the
      last segment INSIDE the ellipse, where no path runs (all end at X4).
      Coverage label above the ellipse with a short leader to its top.
      ADE brace below the marks, under every path and above the panel floor.
  (b) x 2..47, y -42..-8; (c) x 55..100, same band. Labels (b) on the axis
      row and in the empty upper-left of the CDF; (c) annotation in the empty
      upper-left above the track.

Run:  python3 book/figures/09p_scoring.py
"""
import math
import re

from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09p_scoring"

# ---------------------------------------------------------------- panel (a)
AX, AY = 4.0, 12.0                      # anchor
MARKS = [18.0, 34.0, 50.0, 66.0]        # four horizon marks (x, mm)
X4 = MARKS[-1]
SLOPE = 0.13                            # forecast mean: straight roll-out
BEND = 0.0036                           # what happened: bends away


def y_fore(x):
    return AY + SLOPE * (x - AX)


def y_true(x):
    return y_fore(x) + BEND * (x - AX) ** 2


SAMPLE_C = [-0.0030, -0.0018, -0.0007, 0.0005, 0.0014, 0.0023]
BEST_C = min(SAMPLE_C, key=lambda c: abs(c - BEND))
assert BEST_C == 0.0023


def y_sample(x, c):
    return y_fore(x) + c * (x - AX) ** 2


ELL_RX, ELL_RY = 7.5, 16.5
E_CX, E_CY = X4, y_fore(X4)
# coverage: the true endpoint is inside the stated region
assert (y_true(X4) - E_CY) / ELL_RY < 0.95
# every sample endpoint lies inside the drawing band
assert all(y_sample(X4, c) > 4.0 for c in SAMPLE_C)

END_LABELS = {"true": y_true(X4), "best": y_sample(X4, BEST_C), "fore": y_fore(X4)}
ys = sorted(END_LABELS.values())
assert all(b - a >= 4.0 for a, b in zip(ys, ys[1:])), END_LABELS


def path(fn, x0, x1, n=40):
    return " -- ".join(f"({x0 + (x1 - x0) * i / n:.2f},{fn(x0 + (x1 - x0) * i / n):.2f})"
                       for i in range(n + 1))


# ---------------------------------------------------------------- panel (b)
# DENSITY, not the cumulative curve the request named: the request's own words
# ("the area beyond the threshold labelled miss rate") describe an area, which
# a density shows directly and a CDF only as a gap to 1. Flagged in the report.
BX0, BX1, BY0, BY1 = 3.0, 47.0, -36.0, -14.0
E_MAX = 44.0                         # schematic error axis span (drawing units)
MED, SIG = 10.0, 0.62                # log-normal shape: median, log-sd
P90 = MED * math.exp(1.2815516 * SIG)
THR = 17.5


def cdf(e):
    if e <= 0:
        return 0.0
    return 0.5 * (1.0 + math.erf(math.log(e / MED) / (SIG * math.sqrt(2.0))))


def pdf(e):
    if e <= 0:
        return 0.0
    return math.exp(-(math.log(e / MED)) ** 2 / (2 * SIG**2)) / (e * SIG * math.sqrt(2 * math.pi))


assert MED < THR < P90 < E_MAX
F_THR = cdf(THR)
PEAK = max(pdf(E_MAX * i / 400) for i in range(1, 401))


def bx(e):
    return BX0 + (BX1 - BX0) * e / E_MAX


def by(d):
    return BY0 + (BY1 - BY0) * d / PEAK


ES = [E_MAX * i / 160 for i in range(1, 161)]
PDF_PATH = f"({bx(0):.2f},{by(0):.2f}) -- " + " -- ".join(
    f"({bx(e):.2f},{by(pdf(e)):.2f})" for e in ES)
MISS_AREA = (f"({bx(THR):.2f},{by(0):.2f}) -- " + " -- ".join(
    f"({bx(e):.2f},{by(pdf(e)):.2f})" for e in [THR] + [e for e in ES if e > THR])
    + f" -- ({bx(E_MAX):.2f},{by(0):.2f}) -- cycle")
E_TAIL = 33.0

R = dict(
    AX=AX, AY=AY, X4=X4,
    FORE=path(y_fore, AX, X4), TRUE=path(y_true, AX, X4),
    BEST=path(lambda x: y_sample(x, BEST_C), AX, X4),
    SAMPLES="\n".join(
        rf"\draw[figcoral!38, line width=0.4pt] {path(lambda x, c=c: y_sample(x, c), AX, X4)};"
        for c in SAMPLE_C if c != BEST_C),
    SEGS="\n".join(
        rf"\draw[figamber, line width=1.25pt, line cap=round] ({x:.2f},{y_fore(x):.2f}) -- ({x:.2f},{y_true(x):.2f});"
        rf"\fill[figcoral] ({x:.2f},{y_fore(x):.2f}) circle (0.6mm);"
        rf"\fill[figink] ({x:.2f},{y_true(x):.2f}) circle (0.6mm);"
        for x in MARKS),
    ECX=E_CX, ECY=E_CY, ERX=ELL_RX, ERY=ELL_RY,
    YT=END_LABELS["true"], YB=END_LABELS["best"], YF=END_LABELS["fore"],
    FDEY=0.5 * (y_fore(X4) + y_true(X4)),
    M1=MARKS[0], ETOP=E_CY + ELL_RY, M3=MARKS[2],
    EHY=y_fore(MARKS[2]) + 2.6,
    # panel b
    BX0=BX0, BX1=BX1, BY0=BY0, BY1=BY1, PDF=PDF_PATH, MISS=MISS_AREA,
    XMED=bx(MED), XP90=bx(P90), XTHR=bx(THR), XEND=bx(E_MAX),
    YMED=by(pdf(MED)), YP90=by(pdf(P90)), YTOP=BY1,
    XTAIL=bx(E_TAIL), YTAIL=by(pdf(E_TAIL)),
    XMISS=bx(P90 + 2.0), YMISS=by(0.45 * pdf(P90 + 2.0)),
)

# ---------------------------------------------------------------- panel (c)
# observed track (teal), two issue points on it, two forecasts to one target
C_TRACK = [(55.5, -33.4), (61.0, -31.4), (66.5, -29.0), (71.0, -26.6)]
I1, I2 = C_TRACK[1], C_TRACK[3]
P1 = (88.5, -25.0)                    # where the first forecast puts the target
P2 = (86.5, -12.5)                    # where the re-issued forecast puts it
R.update(
    CTRACK=" ".join(f"({x},{y})" for x, y in C_TRACK),
    I1X=I1[0], I1Y=I1[1], I2X=I2[0], I2Y=I2[1],
    P1X=P1[0], P1Y=P1[1], P2X=P2[0], P2Y=P2[1],
)

BODY = r"""
\makeatletter\@namedef{S@7}{\gdef\tf@size{7}\gdef\sf@size{6}\gdef\ssf@size{5}}\makeatother
\usetikzlibrary{decorations.pathreplacing}
\begin{tikzpicture}[x=1mm, y=1mm, font=\scriptsize]
  % ======================= (a) one forecast, scored =========================
  \node[anchor=north west, font=\footnotesize, text=figink] at (-1,46) {(a)};
  % z0 the covariance ellipse (the stated region at the last mark)
  \draw[fill=figcoral!9, draw=figcoral!75, line width=0.7pt]
    (@ECX@,@ECY@) ellipse [x radius=@ERX@mm, y radius=@ERY@mm];
  % z1 the sample fan, then the best sample
  @SAMPLES@
  \draw[figslate, line width=0.85pt] @BEST@;
  % z2 forecast mean and what happened
  \draw[figcoral, line width=1.5pt, line cap=round] @FORE@;
  \draw[figink, line width=1.1pt, line cap=round] @TRUE@;
  % z3 the four displacement errors
  @SEGS@
  \fill[figink] (@AX@,@AY@) circle (0.95mm);
  \node[anchor=north, text=figink] at (@AX@+1,@AY@-1.3) {anchor};
  % right-column labels at the path ends
  \node[anchor=west, text=figink] at (@X4@+9.5,@YT@) {what happened};
  \node[anchor=west, text=figslate] at (@X4@+9.5,@YB@) {best of $N$};
  \node[anchor=west, text=figcoral!80!black] at (@X4@+9.5,@YF@) {forecast mean};
  \node[anchor=west, text=figgray] at (@X4@+9.5,@YF@-4.4) {$N$ sampled futures};
  \node[anchor=west, text=figambertext] at (@M3@+0.7,@EHY@) {$e(h)$};
  % FDE inside the ellipse, right of the last segment
  \node[anchor=west, text=figambertext, font=\scriptsize\bfseries] at (@X4@+0.9,@FDEY@) {FDE};
  % coverage
  \node[anchor=south, align=center, text=figink] (cov) at (@X4@-6,@ETOP@+2.6)
    {coverage: is the truth inside\\the stated region?};
  \draw[figgray!70, line width=0.4pt] (cov.south -| @X4@,0) -- (@X4@,@ETOP@);
  % ADE brace under the four marks
  \draw[figambertext, line width=0.6pt, decorate,
        decoration={brace, mirror, amplitude=1.4mm}]
    (@M1@,-0.6) -- (@X4@,-0.6);
  \node[anchor=north, text=figambertext] at ({(@M1@+@X4@)/2},-2.4) {ADE $=$ their average};

  % ======================= (b) many forecasts, one horizon ==================
  \node[anchor=north west, font=\footnotesize, text=figink] at (-1,-8) {(b)};
  \fill[figcoral!30] @MISS@;
  \draw[figgray!75, line width=0.45pt, dash pattern=on 0.7mm off 0.7mm] (@XMED@,@BY0@) -- (@XMED@,@YMED@);
  \draw[figgray!75, line width=0.45pt, dash pattern=on 0.7mm off 0.7mm] (@XP90@,@BY0@) -- (@XP90@,@YP90@);
  \draw[figcoral, line width=0.85pt] (@XTHR@,@BY0@) -- (@XTHR@,@YTOP@+1.5);
  \node[anchor=south west, text=figcoral!80!black] at (@XTHR@-1.2,@YTOP@+1.5) {miss threshold};
  \draw[figslate, line width=1.4pt, line cap=round, line join=round] @PDF@;
  \draw[figgray, line width=0.5pt] (@BX0@,@BY0@) -- (@XEND@+0.8,@BY0@);
  \node[anchor=north, text=figink] at (@XMED@,@BY0@-0.8) {median};
  \node[anchor=north, align=center, text=figink] at (@XP90@,@BY0@-0.8) {90th\\percentile};
  \node[anchor=north, text=figgray] at ({(@BX0@+@XEND@)/2-4},@BY0@-7.6) {error at one horizon};
  % miss rate: label in the clear space above the shaded area
  \node[anchor=south, text=figcoral!80!black] (mr) at (@XP90@+8.5,@BY0@+9.5) {miss rate};
  \draw[figgray!70, line width=0.4pt] (mr.south) -- (@XMISS@,@YMISS@);
  \node[anchor=south, text=figslate] (tl) at (@XTAIL@+4.5,@BY0@+3.2) {tail};
  \draw[figgray!70, line width=0.4pt] (tl.west) -- (@XTAIL@+0.4,@YTAIL@+0.5);

  % ======================= (c) the same target time, forecast twice =========
  \node[anchor=north west, font=\footnotesize, text=figink] at (52,-8) {(c)};
  \draw[figteal, line width=1.4pt, line cap=round]
    plot[smooth, tension=0.6] coordinates {@CTRACK@};
  \draw[-{Latex[length=1.9mm]}, figcoral!55, line width=0.9pt,
        dash pattern=on 1.4mm off 0.8mm]
    (@I1X@,@I1Y@) to[out=20, in=192] (@P1X@,@P1Y@);
  \draw[-{Latex[length=1.9mm]}, figcoral, line width=1.2pt]
    (@I2X@,@I2Y@) to[out=32, in=240] (@P2X@,@P2Y@);
  \fill[figink] (@I1X@,@I1Y@) circle (0.8mm);
  \fill[figink] (@I2X@,@I2Y@) circle (0.8mm);
  \node[anchor=north, text=figink] at (@I1X@,@I1Y@-1.2) {first issue};
  \node[anchor=north west, text=figink] at (@I2X@-1,@I2Y@-1.4) {re-issued};
  \draw[{Latex[length=1.5mm]}-{Latex[length=1.5mm]}, figamber, line width=0.95pt]
    (@P1X@+0.9,@P1Y@+1.4) -- (@P2X@+1.6,@P2Y@-1.2);
  \node[anchor=west, text=figambertext] at ({(@P1X@+@P2X@)/2+2.3},{(@P1Y@+@P2Y@)/2}) {revision};
  \node[anchor=north west, align=left, text=figgray] at (53.5,-12.6)
    {both arrows end\\at the same\\target time};
  \node[anchor=north west, align=left, text=figink] at (52.5,-37.2)
    {forecast jitter $=\dfrac{\text{revision}}{\text{time between issues}}$};
\end{tikzpicture}
"""

for k, v in R.items():
    BODY = BODY.replace(f"@{k}@", v if isinstance(v, str) else f"{v:.3f}")
assert not re.search(r"@[A-Z0-9_]+@", BODY), "unfilled placeholder"

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic/illustrative",
        "note": "schematic, no data and no cache. Three panels: one forecast scored "
                "(e(h) of eq:mp-horizon-error at four marks, FDE, ADE, covariance "
                "ellipse for coverage, best of N in a sample fan); a schematic "
                "log-normal cumulative error curve read at median, ninetieth "
                "percentile and a miss threshold; two issues of one target time "
                "and their revision (forecast jitter, sec:mp-contract). Every shape "
                "is a drawing parameter; no number is a claim.",
        "equations": ["eq:mp-horizon-error"],
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex + illustration_kit.tex",
        "illustrates": "eq:mp-horizon-error, tab:mp-metrics (sec:mp-contract)",
        "panel_a": {"marks_mm": MARKS, "forecast_slope": SLOPE, "truth_bend": BEND,
                    "sample_curvatures": SAMPLE_C, "best_of_N_curvature": BEST_C,
                    "ellipse_rx_ry_mm": [ELL_RX, ELL_RY]},
        "panel_b": {"shape": "log-normal density (the request said cumulative; "
                              "drawn as a density so the miss rate is an area)",
                    "median_units": MED, "log_sd": SIG,
                    "threshold_units": THR, "p90_units": round(P90, 3),
                    "miss_rate_schematic": round(1 - F_THR, 3)},
        "panel_c": {"issue_points_mm": [I1, I2], "landing_points_mm": [P1, P2]},
        "include": "width=\\linewidth",
    },
)
