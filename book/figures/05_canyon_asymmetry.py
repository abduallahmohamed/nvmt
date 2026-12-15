"""Illustration: the two sides of an urban canyon are not the same
(fig:gnss-canyon-asymmetry), sec:gnss-environment.

Companion to fig:gnss-multipath. That figure shows ONE receiver's direct /
multipath / NLOS rays; THIS one shows the LEFT-vs-RIGHT side-of-street ASYMMETRY
the canyon prose develops: each sidewalk sees a different half of the sky
directly and picks up non-line-of-sight reflections off the OPPOSITE facade, so
the same overhead constellation biases the two sides differently, and the fix is
weakest ACROSS the street.

TikZ line-art, canyon CROSS-SECTION (looking along the street axis). Two facades,
the street between them, and a narrow strip of open sky between the rooftops. All
reflection points are computed in Python by the image method (true specular
bounces), and all blockage points by line-facade intersection, so every ray is
geometrically honest.

The physics (for navigation-gps / Nova sign-off), by the mirror pair of
satellites:
  - Satellite on the RIGHT (Sat R), just above the right building: its DIRECT ray
    reaches the LEFT receiver (crosses the open strip, unblocked, teal); for the
    RIGHT receiver it is blocked by the near right building (direct cut at the
    facade, gray dashed + X) and arrives only as an NLOS reflection off the far
    LEFT facade (coral, a longer path).
  - Satellite on the LEFT (Sat L): the mirror -- DIRECT to the RIGHT receiver,
    blocked for the LEFT receiver, NLOS off the far RIGHT facade to the LEFT one.
Each NLOS path is unavoidably LONGER than the blocked true range, so it adds a
positive, one-signed range bias; the two sidewalks get opposite pulls. The strong
axis is ALONG the street (into the page); the weak, error-dominated axis is
ACROSS it.

OCCLUSION (HARD): buildings are opaque, drawn before the rays; a blocked direct
ray stops AT the near facade (never through the building) with an X; NLOS rays
break at the reflection point on the far facade (the bounce is drawn); no ray
passes through a wall.

Run:  python3 figures/05_canyon_asymmetry.py
"""
import numpy as np
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "05_canyon_asymmetry"

# ---- canyon geometry (display cm) ------------------------------------------
# mirror-symmetric about x = 5.0 so the two sides read as a clean, deliberate pair
LB = (-0.3, 3.0, 7.8)     # left building:  x0, facade x1, top
RB = (7.0, 10.3, 7.8)     # right building: facade x0, x1, top
SKYTOP = 11.6
Lr = np.array([3.6, 0.95])   # left-sidewalk receiver (near the left building)
Rr = np.array([6.4, 0.95])   # right-sidewalk receiver (near the right building)
SatL = np.array([2.55, 11.05])   # satellite high on the LEFT (above left roof)
SatR = np.array([7.45, 11.05])   # satellite high on the RIGHT (above right roof)


def reflect_point(src, rx, facade_x):
    """Specular bounce point on a vertical facade (image method)."""
    img = np.array([2 * facade_x - rx[0], rx[1]])
    t = (facade_x - src[0]) / (img[0] - src[0])
    return np.array([facade_x, src[1] + t * (img[1] - src[1])])


def cross_x(src, dst, facade_x):
    """Where the segment src->dst crosses a vertical facade."""
    t = (facade_x - src[0]) / (dst[0] - src[0])
    return np.array([facade_x, src[1] + t * (dst[1] - src[1])])


# NLOS reflections off the FAR facade
Rpt_R = reflect_point(SatR, Rr, LB[1])   # Sat R -> reflect off LEFT facade -> right rx
Rpt_L = reflect_point(SatL, Lr, RB[0])   # Sat L -> reflect off RIGHT facade -> left rx
# blocked direct rays cut at the NEAR facade
Blk_L = cross_x(Lr, SatL, LB[1])         # left rx: Sat L blocked at left facade
Blk_R = cross_x(Rr, SatR, RB[0])         # right rx: Sat R blocked at right facade

# range comparison (NLOS path length vs the blocked true range) for prov
nlos_R = np.linalg.norm(SatR - Rpt_R) + np.linalg.norm(Rpt_R - Rr)
true_R = np.linalg.norm(SatR - Rr)


def xy(p):
    return f"({p[0]:.3f},{p[1]:.3f})"


def satellite(p, label, anchor, dx=0.0, dy=0.30):
    x, y = p
    return rf"""
  \fill[figamber!22] ({x-0.55},{y+0.04}) rectangle ({x-0.20},{y-0.04});
  \fill[figamber!22] ({x+0.20},{y+0.04}) rectangle ({x+0.55},{y-0.04});
  \fill[figamber!85] ({x-0.17},{y-0.17}) rectangle ({x+0.17},{y+0.17});
  \draw[figink,line width=0.4pt] ({x-0.17},{y-0.17}) rectangle ({x+0.17},{y+0.17});
  \node[font=\scriptsize\bfseries,figink,anchor={anchor}] at ({x+dx},{y+dy}) {{{label}}};
"""


def building(x0, x1, top, fill):
    s = rf"  \fill[{fill}] ({x0},0) rectangle ({x1},{top});" + "\n"
    s += rf"  \draw[figink,line width=0.6pt] ({x0},0) rectangle ({x1},{top});" + "\n"
    for wy in np.arange(0.95, top - 0.5, 1.0):
        for wx in np.arange(x0 + 0.36, x1 - 0.28, 0.7):
            s += (rf"  \fill[white] ({wx:.2f},{wy:.2f}) rectangle "
                  rf"({wx+0.34:.2f},{wy+0.5:.2f});" + "\n")
    return s


def pedestrian(rx, mirror, label, lanchor):
    """Compact pedestrian holding a phone at antenna point rx. mirror=+1 faces
    right (phone to the right), -1 faces left."""
    m = mirror
    bx = rx[0] - m * 0.55            # body x, offset so the phone sits at rx
    return rf"""
  \draw[figink,line width=0.9pt] ({bx},0.28) -- ({bx},0.66);
  \fill[figink] ({bx},0.80) circle (0.13);
  \draw[figink,line width=0.8pt] ({bx},0.28) -- ({bx-0.14},-0.06);
  \draw[figink,line width=0.8pt] ({bx},0.28) -- ({bx+0.14},-0.06);
  \draw[figink,line width=0.8pt] ({bx},0.56) -- ({rx[0]-m*0.02},{rx[1]-0.10});
  \fill[figslate!35] ({rx[0]-0.09},{rx[1]-0.15}) rectangle ({rx[0]+0.09},{rx[1]+0.11});
  \draw[figink,line width=0.6pt] ({rx[0]-0.09},{rx[1]-0.15}) rectangle ({rx[0]+0.09},{rx[1]+0.11});
  \node[font=\scriptsize\bfseries,figink,anchor={lanchor}] at ({bx},0.98) {{{label}}};
"""


# blocked-sky tint above each building (satellites there are blocked for the
# near-side receiver); the central strip between the rooftops stays open sky.
blk_left = rf"\fill[figgray!9] ({LB[0]},{LB[2]}) rectangle ({LB[1]},{SKYTOP});"
blk_right = rf"\fill[figgray!9] ({RB[0]},{RB[2]}) rectangle ({RB[1]},{SKYTOP});"

BODY = rf"""
\begin{{tikzpicture}}[>={{Latex[length=2.2mm]}}, line cap=round]

  %% ---- sky + open strip + blocked-sky tint + ground ----
  \fill[figslate!5] (-0.3,0) rectangle (10.3,{SKYTOP});
  {blk_left}
  {blk_right}
  \fill[figgray!12] (-0.3,-0.30) rectangle (10.3,0);
  \draw[figgray!60,line width=0.9pt] (-0.3,0) -- (10.3,0);
  \node[font=\scriptsize,figslate!80,align=center] at ({(LB[1]+RB[0])/2:.2f},{SKYTOP-0.35:.2f})
    {{narrow open sky\\(along the street)}};

  %% ---- buildings (opaque; drawn before the rays) ----
{building(*LB, "figslate!22")}{building(*RB, "figslate!22")}

  %% ---- satellites (mirror pair) ----
{satellite(SatL, "Sat L", "east", dx=-0.62, dy=0.0)}
{satellite(SatR, "Sat R", "west", dx=0.62, dy=0.0)}

  %% ---- DIRECT rays (teal, hero): each receiver sees the OPPOSITE side ----
  \draw[figteal,line width=1.3pt,-{{Latex[length=2.2mm]}}] {xy(SatR)} -- {xy(Lr + np.array([0.02,0.10]))};
  \draw[figteal,line width=1.3pt,-{{Latex[length=2.2mm]}}] {xy(SatL)} -- {xy(Rr + np.array([-0.02,0.10]))};

  %% ---- NLOS reflections (coral) off the FAR facade, with the bounce ----
  \draw[figcoral,line width=1.1pt] {xy(SatR)} -- {xy(Rpt_R)};
  \draw[figcoral,line width=1.1pt,-{{Latex[length=2.2mm]}}] {xy(Rpt_R)} -- {xy(Rr + np.array([-0.14,0.02]))};
  \fill[figcoral] {xy(Rpt_R)} circle (1.7pt);
  \draw[figcoral,line width=1.1pt] {xy(SatL)} -- {xy(Rpt_L)};
  \draw[figcoral,line width=1.1pt,-{{Latex[length=2.2mm]}}] {xy(Rpt_L)} -- {xy(Lr + np.array([0.14,0.02]))};
  \fill[figcoral] {xy(Rpt_L)} circle (1.7pt);

  %% ---- blocked direct rays (gray dashed), cut AT the near facade + X ----
  \draw[figgray!70,line width=0.9pt,dashed] {xy(Lr)} -- {xy(Blk_L)};
  \fill[figcoral] {xy(Blk_L)} circle (1.7pt);
  \draw[figcoral,line width=1.4pt] ({Blk_L[0]-0.02:.3f},{Blk_L[1]-0.15:.3f}) -- ({Blk_L[0]-0.30:.3f},{Blk_L[1]+0.15:.3f});
  \draw[figcoral,line width=1.4pt] ({Blk_L[0]-0.02:.3f},{Blk_L[1]+0.15:.3f}) -- ({Blk_L[0]-0.30:.3f},{Blk_L[1]-0.15:.3f});
  \draw[figgray!70,line width=0.9pt,dashed] {xy(Rr)} -- {xy(Blk_R)};
  \fill[figcoral] {xy(Blk_R)} circle (1.7pt);
  \draw[figcoral,line width=1.4pt] ({Blk_R[0]+0.02:.3f},{Blk_R[1]-0.15:.3f}) -- ({Blk_R[0]+0.30:.3f},{Blk_R[1]+0.15:.3f});
  \draw[figcoral,line width=1.4pt] ({Blk_R[0]+0.02:.3f},{Blk_R[1]+0.15:.3f}) -- ({Blk_R[0]+0.30:.3f},{Blk_R[1]-0.15:.3f});

  %% ---- receivers (mirror pedestrians) ----
{pedestrian(Lr, +1, "left receiver", "east")}
{pedestrian(Rr, -1, "right receiver", "west")}

  %% ---- one clean key + takeaway band (soft tint, no hard border; Vista polish) ----
  \fill[figgray!7,rounded corners=3pt] (-0.3,-4.35) rectangle (10.3,-0.45);
  %% ray colour key (left column)
  \draw[figteal,line width=1.3pt,-{{Latex[length=1.8mm]}}] (0.15,-0.82) -- (0.75,-0.82);
  \node[font=\scriptsize,figink,anchor=west] at (0.85,-0.82) {{direct (line of sight)}};
  \draw[figcoral,line width=1.3pt,-{{Latex[length=1.8mm]}}] (0.15,-1.28) -- (0.75,-1.28);
  \node[font=\scriptsize,figink,anchor=west] at (0.85,-1.28) {{NLOS: reflection off the far facade}};
  \draw[figgray!70,line width=1.0pt,dashed] (0.15,-1.74) -- (0.75,-1.74);
  \node[font=\scriptsize,figink,anchor=west] at (0.85,-1.74) {{direct blocked by the near building}};
  %% anisotropy axes (left column, lower): along-street strong vs across-street weak
  \draw[figink,line width=0.8pt] (0.45,-2.24) circle (0.13);
  \fill[figink] (0.45,-2.24) circle (0.03);
  \node[font=\scriptsize,figink,anchor=west] at (0.85,-2.24) {{along street (into the page): \textbf{{strong}} axis}};
  \draw[figink,line width=0.8pt,{{Latex[length=1.6mm]}}-{{Latex[length=1.6mm]}}] (0.28,-2.70) -- (0.62,-2.70);
  \node[font=\scriptsize,figink,anchor=west] at (0.85,-2.70) {{across street: \textbf{{weak}} axis (error-dominated)}};
  %% takeaway in its own full-width row below the key
  \node[font=\scriptsize,figink,align=left,anchor=north west,text width=96mm] at (0.15,-3.25)
    {{\textbf{{Each sidewalk sees a different sky half}} and reflections off the
      \emph{{opposite}} facade, so the same constellation pulls the two sides in
      \textbf{{\textcolor{{figcoral}}{{different, one-signed}}}} directions --
      largest error \emph{{across}} the street.}};
\end{{tikzpicture}}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ), no measured data; urban-canyon "
                "cross-section (looking along the street). Reflection points computed "
                "in Python by the image method (true specular bounces); blockage "
                "points by line-facade intersection. Mirror satellite pair: Sat R "
                "(above the right building) is DIRECT to the LEFT receiver (teal, "
                "crosses the open strip), blocked by the near right building for the "
                "RIGHT receiver (gray dashed + X at the facade), reaching it only as "
                "an NLOS reflection off the far LEFT facade (coral, longer path); Sat "
                "L is the mirror. Each NLOS path is longer than the blocked true "
                "range => positive one-signed range bias, opposite on the two sides. "
                "Buildings opaque, drawn first; blocked rays stop at the near facade, "
                "NLOS rays break at the reflection point (occlusion explicit). Colour "
                "key + takeaway in one bottom band; across-street = weak "
                "(error-dominated), along-street (into page) = strong. Concept/"
                "physics figure -> navigation-gps (Nova) sign-off (geometry).",
    },
    seed=None,
    params={"left_building": LB, "right_building": RB,
            "left_receiver": Lr.tolist(), "right_receiver": Rr.tolist(),
            "sat_left": SatL.tolist(), "sat_right": SatR.tolist(),
            "nlos_vs_true_range_display_right": [round(float(nlos_R), 2), round(float(true_R), 2)],
            "reflection_method": "image method (specular)",
            "style_source": "book/figures/tikzstyle.tex"},
)
