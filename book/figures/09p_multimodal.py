"""Figure: why the average of two futures is not a future (fig:mp-multimodal),
sec:mp-contract of the motion-prediction chapter.

REDRAW (Fig4, RW3 2026-11-13) on the user's own example: a pedestrian walking
straight along a side street, with a shop door on the building side and a
crossing on the road side. Concept figure, no data, no cache.

It draws exactly one thing: eq:mp-collapse. Two equally weighted futures, one
into the shop, one across the road, each with per-axis spread sigma, a
distance d apart. Moment matching collapses them to ONE Gaussian whose mean
sits halfway between (on the pavement, where neither future goes) and whose
standard deviation along the separation is

    sigma_c = sqrt(sigma^2 + d^2/4)   >   d/2   for every d,

so the collapsed mean is less than one collapsed standard deviation from
either mode. The two calipers (KEPT from the earlier drawing) make the
inequality visible: SIGMA_C is COMPUTED from SIGMA and D and asserted to
exceed D/2, so the picture cannot drift from the algebra. The d/sigma ratio is
the earlier drawing's (13/40) and is recorded in the sidecar.

INSET: the same street at small scale with a known route drawn through the
crossing; the shop mode is greyed out, one mode is left ("with a route: one
future"), which is the chapter's way out (sec:mp-intent).

CHAPTER ROLE COLOURS (shared with 09p_taxonomy / 09p_prior / 09p_connectivity):
  teal  = observed (the track that has happened)
  slate = a mode of the honest mixture (and the route in the inset)
  coral = the collapsed object this chapter warns about
  gray  = scaffold (street, candidate paths, calipers, reference ticks)

LAYOUT PLAN (mm; plan view; walker moves left to right; drawn for \\linewidth)
  strips, top to bottom: building y 54..62 (door at x 66..74), pavement
  34..54, kerb 34, road 8..34 (zebra crossing x 64..76), far pavement 2..8.
  z1 walker track y 43, x 6..39; walker glyph at NOW (40,43).
  z1 candidate paths: along the pavement then up to the door / down the kerb
     onto the crossing; they end at the mode ellipse boundaries.
  z2 modes: slate ellipses at (70, 49) and (70, 49 - d).
  z3 collapsed: coral 1-sigma contour (outline only) and mean dot ON THE
     PAVEMENT (asserted 34 < mean < 54). Label to the upper right
     (x >= 79.5, y 40) with a leader drawn BEFORE the contour.
  z4 calipers measured DOWNWARD from the mean (into the empty road on the
     right), so the label space above stays clear: d/2 at x 86, sigma_c at 93.
     The one note "sigma_c > d/2 for every d" sits under them.
  inset: framed white panel x 1..37, y 1..31 over the empty left road, so it
     hides nothing the main scene uses (asserted: walker track y > inset top).

Run:  python3 book/figures/09p_multimodal.py
"""
import math
import re

from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09p_multimodal"

# ---- street (mm)
Y_FAR0, Y_ROAD0, Y_KERB, Y_WALL, Y_TOP = 2.0, 8.0, 34.0, 54.0, 62.0
X0, X1 = 0.0, 100.0
CROSS_X0, CROSS_X1 = 64.0, 76.0
DOOR_X0, DOOR_W = 67.0, 6.0

# ---- the mixture
MX = 70.0                  # horizon instant (both modes evaluated here)
Y_SHOP = 47.0              # shop mode mean (on the pavement, in front of the door)
D = 20.0                   # separation between the modes
SIGMA = D * 13.0 / 40.0    # per-mode sd along the separation (earlier ratio)
SIGMA_X = 6.0              # across the separation (drawing only)
Y_ROADM = Y_SHOP - D       # crossing mode mean
SIGMA_C = math.sqrt(SIGMA**2 + D**2 / 4.0)
assert SIGMA_C > D / 2.0, "sigma_c must exceed d/2 -- the figure's entire claim"
Y_MEAN = 0.5 * (Y_SHOP + Y_ROADM)
assert Y_KERB < Y_MEAN < Y_WALL, "the collapsed mean must sit on the pavement"
assert Y_SHOP + SIGMA < Y_WALL - 0.3, "shop mode must leave the door visible"
assert CROSS_X0 < MX < CROSS_X1 and Y_ROAD0 < Y_ROADM < Y_KERB

NOW = (40.0, 42.0)
INSET = (1.0, 1.0, 33.0, 26.0)       # x0, y0, x1, y1
assert NOW[1] - 2.5 > INSET[3] + 2, "inset must not touch the walker's lane"

CAL_D, CAL_S = 86.0, 93.0            # caliper x positions


def street(prefix=""):
    """TikZ for the static street, in scene millimetres."""
    stripes = "\n".join(
        rf"\fill[white] ({CROSS_X0},{y:.2f}) rectangle ({CROSS_X1},{y + 1.7:.2f});"
        for y in [Y_ROAD0 + 1.2 + 3.2 * i for i in range(8)] if y + 1.7 < Y_KERB - 0.6)
    return rf"""
  \fill[figgray!13] ({X0},{Y_WALL}) rectangle ({X1},{Y_TOP});
  \fill[figamber!7] ({X0},{Y_KERB}) rectangle ({X1},{Y_WALL});
  \fill[figgray!24] ({X0},{Y_ROAD0}) rectangle ({X1},{Y_KERB});
  \fill[figamber!7] ({X0},{Y_FAR0}) rectangle ({X1},{Y_ROAD0});
  {stripes}
  \draw[figgray!80, line width=0.9pt] ({X0},{Y_WALL}) -- ({X1},{Y_WALL});
  \draw[figgray!70, line width=0.7pt] ({X0},{Y_KERB}) -- ({X1},{Y_KERB});
  \draw[figgray!70, line width=0.7pt] ({X0},{Y_ROAD0}) -- ({X1},{Y_ROAD0});
  \kitdoortop{{{DOOR_X0}}}{{{Y_WALL}}}{{{DOOR_W}}}{{figgray}}
"""


def ellipse(cx, cy, rx, ry, style):
    return rf"\draw[{style}] ({cx:.3f},{cy:.3f}) ellipse [x radius={rx:.3f}mm, y radius={ry:.3f}mm];"


SHOP_PATH = rf"({NOW[0] + 1.6},{NOW[1] + 0.6}) to[out=6, in=200] ({MX - SIGMA_X + 0.4},{Y_SHOP - 1.5})"
ROAD_PATH = (rf"({NOW[0] + 1.6},{NOW[1] - 0.6}) to[out=-4, in=150] "
             rf"({MX - SIGMA_X + 0.6},{Y_ROADM + 3.0})")

R = dict(
    STREET=street(),
    MX=MX, YS=Y_SHOP, YR=Y_ROADM, YM=Y_MEAN, YSC=Y_MEAN - SIGMA_C,
    MODE_S=ellipse(MX, Y_SHOP, SIGMA_X, SIGMA, "fill=figslate!20, draw=figslate, line width=0.9pt"),
    MODE_R=ellipse(MX, Y_ROADM, SIGMA_X, SIGMA, "fill=figslate!20, draw=figslate, line width=0.9pt"),
    COLL=ellipse(MX, Y_MEAN, SIGMA_X, SIGMA_C, "draw=figcoral, line width=1.35pt"),
    SHOP_PATH=SHOP_PATH, ROAD_PATH=ROAD_PATH,
    NX=NOW[0], NY=NOW[1],
    CD=CAL_D, CS=CAL_S,
    DMID=Y_MEAN - D / 4.0, SMID=Y_MEAN - SIGMA_C / 2.0,
    IX0=INSET[0], IY0=INSET[1], IX1=INSET[2], IY1=INSET[3],
)

# ---- inset: the same street at small scale, route through the crossing
K = (INSET[2] - INSET[0] - 0.8) / (X1 - X0)
INS_SHIFT = (INSET[0] + 0.5, INSET[1] + 0.2)
R.update(
    KS=K, ISX=INS_SHIFT[0], ISY=INS_SHIFT[1],
    I_MODE_S=ellipse(MX, Y_SHOP, SIGMA_X, SIGMA,
                     "draw=figgray!55, dash pattern=on 0.7mm off 0.6mm, line width=0.5pt, fill=figgray!8"),
    I_MODE_R=ellipse(MX, Y_ROADM, SIGMA_X, SIGMA, "fill=figslate!25, draw=figslate, line width=0.7pt"),
)

BODY = r"""
\makeatletter\@namedef{S@7}{\gdef\tf@size{7}\gdef\sf@size{6}\gdef\ssf@size{5}}\makeatother
\begin{tikzpicture}[x=1mm, y=1mm, font=\scriptsize]
  % ================= z0 the street ===================================
  \begin{scope}
  @STREET@
  \end{scope}
  \node[anchor=east, text=figink] at (64.5,58) {into the shop, $w = 1/2$};
  \node[anchor=east, align=right, text=figink] at (61.5,19.5) {across the road,\\$w = 1/2$};

  % ================= z1 the walk so far and the two candidate paths ======
  \draw[figteal, line width=1.4pt, line cap=round]
    plot[smooth, tension=0.7] coordinates {(5,41.2) (14,42.3) (23,41.6) (31,42.4) (@NX@-2.2,@NY@)};
  \foreach \p in {(5,41.2),(14,42.3),(23,41.6),(31,42.4)} \fill[figteal] \p circle (0.6mm);
  \kitwalkertop{@NX@}{@NY@}{0}{figteal}
  \node[anchor=north, text=figink] at (@NX@,@NY@-2.8) {now};
  \draw[-{Latex[length=1.8mm]}, figgray!75, line width=0.6pt,
        dash pattern=on 1.2mm off 0.9mm] @SHOP_PATH@;
  \draw[-{Latex[length=1.8mm]}, figgray!75, line width=0.6pt,
        dash pattern=on 1.2mm off 0.9mm] @ROAD_PATH@;

  % ================= z2 the two honest modes ===========================
  @MODE_S@
  @MODE_R@
  \fill[figslate] (@MX@,@YS@) circle (0.7mm);
  \fill[figslate] (@MX@,@YR@) circle (0.7mm);

  % reference ticks to the calipers (start outside the ellipses)
  \draw[figgray!60, line width=0.4pt, dashed] (@MX@+7,@YM@) -- (@CS@+1.5,@YM@);
  \draw[figgray!60, line width=0.4pt, dashed] (@MX@+7,@YR@) -- (@CD@+1.5,@YR@);
  \draw[figgray!60, line width=0.4pt, dashed] (@MX@+1.5,@YSC@) -- (@CS@+1.5,@YSC@);

  % ================= z3 the collapsed Gaussian ==========================
  \draw[figcoral!70, line width=0.5pt] (79.2,@YM@+4.3) -- (@MX@+0.9,@YM@+0.5);
  @COLL@
  \fill[figcoral] (@MX@,@YM@) circle (1.0mm);
  \node[anchor=west, align=left, text=figcoral!85!black, font=\scriptsize\bfseries] at (79.3,@YM@+4.3)
    {the average:\\neither};

  % ================= z4 the calipers, to scale =========================
  \draw[{Latex[length=1.5mm]}-{Latex[length=1.5mm]}, figgray, line width=0.6pt]
    (@CD@,@YM@) -- (@CD@,@YR@);
  \node[anchor=east, fill=figgray!24, inner sep=0.8pt, text=figink, font=\small] at (@CD@-0.8,@DMID@) {$d/2$};
  \draw[{Latex[length=1.5mm]}-{Latex[length=1.5mm]}, figcoral, line width=0.95pt]
    (@CS@,@YM@) -- (@CS@,@YSC@);
  \node[anchor=west, fill=figgray!24, inner sep=0.8pt, text=figcoral!85!black, font=\small] at (@CS@+0.8,@SMID@) {$\sigma_{\mathrm{c}}$};
  \node[anchor=north, align=center, fill=figgray!24, inner sep=1pt, text=figink] at (89.5,@YSC@-1.6)
    {$\sigma_{\mathrm{c}} > d/2$\\for every $d$};

  % ================= inset: with a route, one future =====================
  \fill[white, rounded corners=1.2pt] (@IX0@,@IY0@) rectangle (@IX1@,@IY1@);
  \begin{scope}
    \clip[rounded corners=1.2pt] (@IX0@,@IY0@) rectangle (@IX1@,@IY1@);
    \begin{scope}[shift={(@ISX@,@ISY@)}, scale=@KS@]
      @STREET@
      @I_MODE_S@
      @I_MODE_R@
      \draw[figteal, line width=0.8pt] (5,41.5) -- (@NX@,@NY@);
      \draw[-{Latex[length=1.4mm]}, figslate, line width=0.9pt, line cap=round]
        (@NX@,@NY@) to[out=0, in=90] (@MX@,@YR@+2) -- (@MX@,3);
      \fill[figteal!70!black] (@NX@,@NY@) circle (0.75mm);
    \end{scope}
  \end{scope}
  \draw[figgray!80, line width=0.5pt, rounded corners=1.2pt] (@IX0@,@IY0@) rectangle (@IX1@,@IY1@);
  \node[anchor=north west, fill=white, inner sep=1pt, text=figslate!85!black] at (@IX0@+0.6,@IY1@+0.1)
    {with a route: one future};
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
        "note": "concept TikZ figure, NO numeric data and no cache. A geometric "
                "instance of eq:mp-collapse on the user's side-street example: a "
                "pedestrian walking along the pavement, two equally weighted futures "
                "(into the shop door, across the road at the crossing; slate 1-sigma "
                "ellipses, d apart) and the moment-matched Gaussian between them "
                "(coral 1-sigma contour, outline only) whose mean lies on the "
                "pavement. sigma_c = sqrt(sigma^2 + d^2/4) is COMPUTED and asserted "
                "> d/2, so the two calipers differ by construction. Inset: same "
                "street with a known route through the crossing, shop mode greyed.",
        "equations": ["eq:mp-collapse"],
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex + illustration_kit.tex "
                        "(kitwalkertop, kitdoortop)",
        "illustrates": "eq:mp-collapse (sec:mp-contract); inset: sec:mp-intent",
        "sigma_along_separation_mm": round(SIGMA, 4),
        "sigma_across_mm": SIGMA_X,
        "mode_separation_d_mm": D,
        "d_over_sigma": round(D / SIGMA, 4),
        "sigma_c_mm_computed": round(SIGMA_C, 4),
        "ratio_halfd_over_sigmac": round((D / 2.0) / SIGMA_C, 4),
        "weights": [0.5, 0.5],
        "inset_scale": K,
        "chapter_role_colors": "teal=observed track, slate=a mixture mode and the "
                               "route, coral=the collapsed object, gray=scaffold",
        "include": "width=\\linewidth (chapter currently has 0.88\\linewidth; "
                   "request: change to \\linewidth)",
    },
)
