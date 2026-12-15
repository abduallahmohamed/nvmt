"""Illustration: multipath and NLOS in an urban canyon (fig:gnss-multipath),
sec:gnss-environment.

TikZ line-art, urban-canyon cross-section. Two facades form a deep, narrow canyon
with a receiver (a pedestrian holding a phone) at street level. Reflection points
are computed in Python by the image method, so every bounce is a true specular
reflection (angle in = angle out), not eyeballed.

The physics (for navigation-gps / Nova sign-off):
  - Satellite A is visible: its DIRECT (line-of-sight) signal reaches the phone,
    AND a REFLECTED copy off the far facade arrives alongside it -- MULTIPATH,
    which distorts the measurement.
  - Satellite B is blocked by the near building: its direct ray is cut at the
    facade (occluded, an X), and only a REFLECTION off the far facade reaches the
    phone -- NLOS. That reflected path is unavoidably LONGER than the true
    (blocked) straight-line range, so it biases the pseudorange in ONE direction
    (positive). This one-signedness is why the errors are not zero-mean Gaussian.

Because the canyon interior is crossed by three diagonal ray paths, the colour
key + the one-signed-bias takeaway live in ONE clean panel (lower-left) rather
than as inline labels fighting the diagonals; only the blockage (X) and the
receiver are labelled in place. OCCLUSION is explicit: buildings are opaque
(drawn first), the blocked direct ray stops AT the facade (never through it),
every other ray travels in open sky/street and is drawn on top.

Run:  python3 figures/05_multipath.py
"""
import numpy as np
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "05_multipath"

# ---- canyon geometry (cm), deep + narrow cross-section ----
LB = (0.0, 2.9, 7.4)     # left building:  x0, x1(facade), top
RB = (6.3, 9.6, 8.0)     # right building: x0(facade), x1, top
RX = np.array([4.6, 1.05])              # phone / antenna (rays converge here)
A = np.array([4.9, 10.6])               # visible satellite
B = np.array([0.9, 10.8])               # blocked satellite

def reflect_point(src, rx, facade_x):
    img = np.array([2 * facade_x - rx[0], rx[1]])
    t = (facade_x - src[0]) / (img[0] - src[0])
    return np.array([facade_x, src[1] + t * (img[1] - src[1])])

def cross_x(src, dst, facade_x):
    t = (facade_x - src[0]) / (dst[0] - src[0])
    return np.array([facade_x, src[1] + t * (dst[1] - src[1])])

Rpt_A = reflect_point(A, RX, RB[0])          # A reflects off right facade
Rpt_B = reflect_point(B, RX, RB[0])          # B reflects off right facade (NLOS)
Blk_B = cross_x(B, RX, LB[1])                # B direct ray blocked at left facade

def xy(p):
    return f"({p[0]:.3f},{p[1]:.3f})"

true_B = np.linalg.norm(B - RX)
nlos_B = np.linalg.norm(B - Rpt_B) + np.linalg.norm(Rpt_B - RX)

def satellite(p, label, anchor, dx=0.0):
    x, y = p
    return rf"""
  \fill[figamber!22] ({x-0.55},{y+0.04}) rectangle ({x-0.20},{y-0.04});
  \fill[figamber!22] ({x+0.20},{y+0.04}) rectangle ({x+0.55},{y-0.04});
  \fill[figamber!85] ({x-0.17},{y-0.17}) rectangle ({x+0.17},{y+0.17});
  \draw[figink,line width=0.4pt] ({x-0.17},{y-0.17}) rectangle ({x+0.17},{y+0.17});
  \node[font=\scriptsize\bfseries,figink,anchor={anchor}] at ({x+dx},{y+0.24}) {{{label}}};
"""

def building(x0, x1, top, fill):
    s = rf"  \fill[{fill}] ({x0},0) rectangle ({x1},{top});" + "\n"
    s += rf"  \draw[figink,line width=0.6pt] ({x0},0) rectangle ({x1},{top});" + "\n"
    for wy in np.arange(0.9, top - 0.5, 0.95):
        for wx in np.arange(x0 + 0.34, x1 - 0.25, 0.66):
            s += (rf"  \fill[white] ({wx:.2f},{wy:.2f}) rectangle "
                  rf"({wx+0.32:.2f},{wy+0.46:.2f});" + "\n")
    return s

BODY = rf"""
\begin{{tikzpicture}}[>={{Latex[length=2.2mm]}}, line cap=round]

  %% ---- sky + ground ----
  \fill[figslate!5] (-0.3,0) rectangle (9.9,11.4);
  \draw[figgray!60,line width=0.9pt] (-0.3,0) -- (9.9,0);
  \fill[figgray!12] (-0.3,-0.4) rectangle (9.9,0);

  %% ---- buildings (opaque; drawn before the rays) ----
{building(*LB, "figslate!22")}{building(*RB, "figslate!22")}
  \node[font=\scriptsize,figgray] at (3.0,10.30) {{narrow sky strip}};

  %% ---- satellites ----
{satellite(A, "satellite A", "south", dx=0.18)}
{satellite(B, "satellite B (blocked)", "south west", dx=-0.35)}

  %% ---- satellite A: DIRECT (LOS) + REFLECTED copy (multipath) ----
  \draw[figteal,line width=1.1pt,-{{Latex[length=2.2mm]}}] {xy(A)} -- {xy(RX + np.array([0.02,0.06]))};
  \draw[figamber,line width=1.1pt] {xy(A)} -- {xy(Rpt_A)};
  \draw[figamber,line width=1.1pt,-{{Latex[length=2.2mm]}}] {xy(Rpt_A)} -- {xy(RX + np.array([0.12,0.02]))};
  \fill[figamber] {xy(Rpt_A)} circle (1.7pt);

  %% ---- satellite B: DIRECT ray stopped AT the near facade (occluded) + NLOS ----
  \draw[figgray!70,line width=0.9pt,dashed] {xy(B)} -- {xy(Blk_B)};
  % impact dot ON the wall where the direct ray is stopped
  \fill[figcoral] {xy(Blk_B)} circle (1.9pt);
  % the X sits fully ON the building silhouette (nudged left of the facade)
  \draw[figcoral,line width=1.5pt] ({Blk_B[0]-0.31:.3f},{Blk_B[1]-0.16:.3f})
    -- ({Blk_B[0]+0.01:.3f},{Blk_B[1]+0.16:.3f});
  \draw[figcoral,line width=1.5pt] ({Blk_B[0]-0.31:.3f},{Blk_B[1]+0.16:.3f})
    -- ({Blk_B[0]+0.01:.3f},{Blk_B[1]-0.16:.3f});
  \draw[figgray,line width=0.5pt] ({Blk_B[0]-0.35:.3f},{Blk_B[1]:.3f}) -- ({Blk_B[0]-0.85:.3f},{Blk_B[1]-0.35:.3f});
  \node[font=\scriptsize,figgray,anchor=north east,align=right,fill=white,inner sep=1.5pt] at ({Blk_B[0]-0.65:.3f},{Blk_B[1]-0.35:.3f})
    {{direct\\blocked}};
  \draw[figcoral,line width=1.2pt] {xy(B)} -- {xy(Rpt_B)};
  \draw[figcoral,line width=1.2pt,-{{Latex[length=2.2mm]}}] {xy(Rpt_B)} -- {xy(RX + np.array([0.14,-0.02]))};
  \fill[figcoral] {xy(Rpt_B)} circle (1.7pt);

  %% ---- pedestrian receiver (phone at RX) ----
  \draw[figink,line width=0.9pt] (4.15,0.30) -- (4.15,0.70);            % body
  \fill[figink] (4.15,0.84) circle (0.14);                             % head
  \draw[figink,line width=0.8pt] (4.15,0.30) -- (4.00,-0.06);          % leg
  \draw[figink,line width=0.8pt] (4.15,0.30) -- (4.30,-0.06);          % leg
  \draw[figink,line width=0.8pt] (4.15,0.60) -- (4.48,{RX[1]-0.08});   % arm to phone
  \fill[figslate!35] ({RX[0]-0.09},{RX[1]-0.16}) rectangle ({RX[0]+0.09},{RX[1]+0.10});
  \draw[figink,line width=0.6pt] ({RX[0]-0.09},{RX[1]-0.16}) rectangle ({RX[0]+0.09},{RX[1]+0.10});
  \draw[figgray,line width=0.5pt] ({RX[0]+0.12},{RX[1]-0.12}) -- (5.30,0.55);
  \node[font=\scriptsize\bfseries,figink,anchor=north] at (5.30,0.40) {{receiver}};

  %% ---- legend + one-signed-bias takeaway (one clean panel, lower-left) ----
  \begin{{scope}}[yshift=-5.0cm]
  %% NO hard rule around the legend panel (frameless doctrine, Vista 2026-08-26);
  %% the white fill alone separates it from the map.
  \draw[figteal,line width=1.2pt,-{{Latex[length=1.8mm]}}]  (0.42,4.00) -- (0.98,4.00);
  \node[font=\scriptsize,figink,anchor=west] at (1.06,4.00) {{direct (line of sight)}};
  \draw[figamber,line width=1.2pt,-{{Latex[length=1.8mm]}}] (0.42,3.58) -- (0.98,3.58);
  \node[font=\scriptsize,figink,anchor=west] at (1.06,3.58) {{reflected copy: multipath}};
  \draw[figcoral,line width=1.2pt,-{{Latex[length=1.8mm]}}] (0.42,3.16) -- (0.98,3.16);
  \node[font=\scriptsize,figink,anchor=west] at (1.06,3.16) {{NLOS: reflection only}};

  \node[font=\scriptsize,figink,align=left,anchor=north west,text width=46mm] at (4.80,4.15)
    {{A reflected path is \textbf{{longer}} than the true range, so NLOS adds a
      \textbf{{\textcolor{{figcoral}}{{positive, one-signed range bias}}}}, not zero-mean noise.}};
  \end{{scope}}
\end{{tikzpicture}}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ), no measured data; deep narrow "
                "urban-canyon cross-section. Reflection points computed in Python by "
                "the image method (true specular bounces). Satellite A visible: "
                "direct (LOS, teal) plus a reflected copy off the far facade "
                "(multipath, amber). Satellite B blocked by the near building: its "
                "direct ray is cut at the facade (occluded, X), only the reflection "
                "off the far facade reaches the receiver (NLOS, coral) on a path "
                "always LONGER than the true range => positive one-signed range bias "
                "(why GNSS errors are not zero-mean). Colour key + takeaway in one "
                "external footer band; buildings opaque, occlusion explicit. Concept/"
                "physics figure -> navigation-gps (Nova) sign-off.",
    },
    seed=None,
    params={"scene": "urban-canyon cross-section, cm units",
            "nlos_vs_true_range_display": [round(float(nlos_B), 2), round(float(true_B), 2)],
            "reflection_method": "image method (specular)",
            "style_source": "book/figures/tikzstyle.tex"},
)
