"""fig:tc-measurement -- what a tightly-coupled filter measures against
(sec:tc-measurement, drawn at the eq:tc-los concept site).

DATA-FREE TikZ SCHEMATIC (no numeric cache; nothing here is a measured or
simulated quantity, and no number is printed). The chapter's FIGURE-REQUEST asks
for a schematic; grounding the drawn sky in the synthetic scenario cache would
buy the reader nothing the drawing already says, and would oblige a caption
disclosure the drawing does not earn. So: pure illustration, disclosed in-figure
as "schematic, not to scale", data_source.kind = "illustration".

WHAT IT ARGUES (one thing): one satellite is one direction, one scalar, one row.

LAYOUT PLAN (screen-space cm; all coordinates computed in Python, emitted as
absolute TikZ points so occlusion and clearance are controlled explicitly):

  TOP -- the geometry, y in [-0.6, 5.6]
    * receiver at the origin: ink dot + slate ring, labelled \hat p, gray
      sub-label "receiver".  NO ground plane deliberately: this figure is about
      the measurement, not the horizon, and a plane forced the range dimension
      line to start inside a tinted surface (occlusion defect) for no gain.
    * four satellites on a fan at true screen angles 145 / 108 / 74 / 33 deg,
      each a small stylised teal glyph (body + two panels), labelled p_1..p_k.
    * four line-of-sight ARROWS, receiver -> satellite (Nova's sign constraint:
      reversing them inverts the sign of the position block and contradicts
      eq:tc-hrow's minus).  Three are context weight; the fourth (33 deg) is the
      hero, heavier, and carries the unit-vector label \mathring{u}^e_k -- the
      Earth-centred one, because the row strip below carries the rotated
      \mathring{u}^n_k and the footer names the rotation between them, so the
      frame trap the section teaches is visible in the drawing rather than absent
      from it (KalmanC9 ruling, 2026-07-29).
    * the hero's pseudorange DECOMPOSITION as a dimension line offset -90 deg
      from the ray (the free wedge below it): slate from receiver to satellite =
      geometric range, amber CONTINUING PAST the satellite along the SAME
      direction = the clock term.  The FIGREQ is explicit that the clock term is
      a LENGTH ALONG THE RANGE, never an angle or a shift of the receiver.
    * a colour-keyed equation under the dimension line ties the two segments to
      the two terms; the colours are the tie, so the dimension line itself
      carries no inline text and no leader is needed.

  BOTTOM -- the row it produces, y in [-2.0, -4.9]
    * a 7-cell strip in the state order of eq:tc-clockstate (position, velocity,
      attitude, gyro bias, accel bias, clock bias, clock drift), labelled
      h_k^T, with the position cell (hero) holding -(\mathring{u}^n_k)^T, the attitude
      cell the lever-arm term, the clock-bias cell exactly 1, the rest zero.
      The strip MAPS eq:tc-hrow rather than restating it: the equation gives the
      algebra, the strip gives the shape.
    * two annotations with short leaders: why the position block is negative,
      and why the clock entry is exactly one.

  FOOTER -- one gray line carrying the schematic disclosure, the ephemeris
    provenance, and the frame order (formed from Earth-centred positions, then
    rotated into the navigation frame before it meets the state).  The frame
    trap has its own paragraph; this figure names the order and stops there.
    Per the FIGREQ, the SAGNAC correction is deliberately NOT drawn -- it has its
    own fieldnote and would put two frame arguments in one drawing.

Z-ORDER: satellites and receiver after the arrows would let a head sit on a
glyph, so arrows stop 0.62 cm short of each satellite centre and the glyphs are
drawn last.  Nothing crosses anything: the dimension line lives in the empty
wedge below the hero ray, and the four rays share one origin so they can only
diverge.

Warm palette roles, held across the whole Ch9 set: slate = the filter / its
geometry, teal = the satellite side, amber = the receiver clock, gray = notes.

DOMAIN SIGN-OFF OWED (playbook section 6): navigation-gps (Nova) on the line-of-
sight direction and the range decomposition; sensor-fusion (Kalman) on the row.

Run:  python3 figures/09_measurement.py
"""
import numpy as np

from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09_measurement"

# ── the sky fan (screen angles in degrees, radii in display cm) ──────────────
# Chosen for CLEARANCE, not for realism: the 33 deg ray leaves an empty wedge
# below it for the dimension line, and the three context rays fan away from it.
SATS = [  # (angle_deg, radius, label, glyph_rotation_deg)
    (145.0, 4.35, r"\bm{p}_1", -18.0),
    (108.0, 4.90, r"\bm{p}_2", 8.0),
    (74.0, 4.30, r"\bm{p}_3", -6.0),
    (33.0, 4.90, r"\bm{p}_k", 14.0),   # the hero
]
HERO = 3
CLOCK_LEN = 0.95        # drawn length of the clock term (schematic; see footer)
DIM_OFFSET = 1.02       # perpendicular offset of the dimension line from the ray
ARROW_GAP = 0.56        # arrows stop this far short of the satellite centre


def polar(ang_deg, r):
    a = np.radians(ang_deg)
    return np.array([r * np.cos(a), r * np.sin(a)])


def unit(ang_deg):
    a = np.radians(ang_deg)
    return np.array([np.cos(a), np.sin(a)])


def pt(p):
    return f"({p[0]:.3f},{p[1]:.3f})"


# ── the geometry, resolved once so the emitted TikZ is pure drawing ──────────
sat_xy = [polar(a, r) for a, r, _, _ in SATS]
hero_ang, hero_r = SATS[HERO][0], SATS[HERO][1]
d = unit(hero_ang)                      # line-of-sight direction, receiver -> sat
perp = np.array([d[1], -d[0]])          # -90 deg: the free wedge below the ray
off = perp * DIM_OFFSET

rx_dim = off                            # dimension line, receiver end
sat_dim = sat_xy[HERO] + off            # ... at the satellite (range ends here)
end_dim = sat_xy[HERO] + d * CLOCK_LEN + off   # ... after the clock term

# label anchors: radially outward from each satellite, clear of the glyph
sat_label = [polar(a, r + 0.92) for a, r, _, _ in SATS]
# the unit-vector label sits on the OTHER side of the hero ray from the
# dimension line, at mid-ray, where the wedge to the next satellite is widest
u_label = polar(hero_ang, 0.55 * hero_r) - perp * 0.36

# ── the measurement row: cells in the state order of eq:tc-clockstate ────────
CELL_Y0, CELL_Y1 = -3.62, -2.72
STRIP_X0 = -4.20
CELLS = [  # (width, header, content, role)
    (1.78, r"position", r"$-(\mathring{\bm{u}}^{n}_{k})^{\!\top}$", "hero"),
    (1.00, r"velocity", r"$\bm{0}^{\!\top}$", "zero"),
    (2.92, r"attitude", r"$(\mathring{\bm{u}}^{n}_{k})^{\!\top}\bm{C}^{n}_{b}[\bm{l}^{b}\!\times]$", "mid"),
    (1.05, r"gyro\\bias", r"$\bm{0}^{\!\top}$", "zero"),
    (1.05, r"accel\\bias", r"$\bm{0}^{\!\top}$", "zero"),
    (0.66, r"clock\\bias", r"$1$", "clock"),
    (0.66, r"clock\\drift", r"$0$", "zero"),
]
GAP = 0.09
ROLE = {  # fill, draw, line width
    "hero": ("figslate!16", "figslate", 1.30),
    "mid": ("figslate!7", "figslate!55", 0.70),
    "zero": ("figgray!6", "figgray!42", 0.55),
    "clock": ("figamber!16", "figamber", 1.05),
}

cell_boxes = []
x = STRIP_X0
for w, header, content, role in CELLS:
    cell_boxes.append((x, x + w, header, content, role))
    x += w + GAP
STRIP_X1 = x - GAP
POS_CX = 0.5 * (cell_boxes[0][0] + cell_boxes[0][1])
CLK_CX = 0.5 * (cell_boxes[5][0] + cell_boxes[5][1])

# ── emit ─────────────────────────────────────────────────────────────────────
parts = []
A = parts.append

A(r"""\newcommand{\satglyph}[3]{%
  \begin{scope}[shift={(#1,#2)}, rotate=#3]
    \fill[figteal!42, draw=figteal, line width=0.35pt] (-0.62,-0.085) rectangle (-0.23,0.085);
    \fill[figteal!42, draw=figteal, line width=0.35pt] (0.23,-0.085) rectangle (0.62,0.085);
    \draw[figteal, line width=0.35pt] (-0.23,0)--(-0.17,0) (0.17,0)--(0.23,0);
    \fill[figteal!20, draw=figteal, line width=0.6pt, rounded corners=1pt]
      (-0.17,-0.145) rectangle (0.17,0.145);
  \end{scope}}
\begin{tikzpicture}[x=1cm, y=1cm]""")

# --- line-of-sight rays: receiver -> satellite (context tier, then the hero) --
for i, (ang, r, _, _) in enumerate(SATS):
    tip = polar(ang, r - ARROW_GAP)
    if i == HERO:
        continue
    A(rf"  \draw[-{{Latex[length=2.0mm,width=1.6mm]}}, figslate, line width=0.85pt, "
      rf"opacity=0.72] (0,0) -- {pt(tip)};")

hero_tip = polar(hero_ang, hero_r - ARROW_GAP)
A(rf"  \draw[-{{Latex[length=2.4mm,width=1.9mm]}}, figslate, line width=1.40pt] "
  rf"(0,0) -- {pt(hero_tip)};")
A(rf"  \node[font=\small, figslate, anchor=south east, inner sep=1pt] at {pt(u_label)} "
  rf"{{$\mathring{{\bm{{u}}}}^{{e}}_{{k}}$}};")

# --- the pseudorange decomposition, offset into the empty wedge --------------
# A DIMENSION LINE, not a second vector: thinner than the hero ray, pushed a full
# centimetre off it, plain end ticks and no head. At the first offset (0.58) the
# two strokes read as one railroad track and the decomposition disappeared.
tick = np.array([-d[1], d[0]]) * 0.17   # short ticks across the line
# WITNESS LINES first, in light gray: they tie each end of the dimension back to
# the feature it measures, which is what makes the stroke read as a LENGTH rather
# than as a second vector leaving the same dot as the hero line of sight.
A(rf"  \draw[figgray!45, line width=0.45pt] (0,0) -- {pt(rx_dim + perp * 0.10)};")
A(rf"  \draw[figgray!45, line width=0.45pt] {pt(sat_xy[HERO])} -- {pt(sat_dim + perp * 0.10)};")
for p in (rx_dim, sat_dim, end_dim):
    A(rf"  \draw[figgray!70, line width=0.55pt] {pt(p - tick)} -- {pt(p + tick)};")
A(rf"  \draw[figslate, line width=0.85pt] {pt(rx_dim)} -- {pt(sat_dim)};")
A(rf"  \draw[figamber, line width=0.85pt] {pt(sat_dim)} -- {pt(end_dim)};")

eq_at = np.array([1.55, -1.02])
A(rf"""  \node[anchor=north, align=center, inner sep=1pt] at {pt(eq_at)}
    {{$\hat{{\rho}}_k \;=\; \textcolor{{figslate}}{{\lVert \bm{{p}}_k - \hat{{\bm{{p}}}} \rVert}}
        \;+\; \textcolor{{figamber}}{{c\,\delta t}}$ \\[1pt]
      {{\scriptsize\color{{figgray}} predicted pseudorange \;=\;
        \textcolor{{figslate}}{{geometric range}} \;+\;
        \textcolor{{figamber}}{{clock term}}}}}};""")

# --- receiver + satellites drawn LAST so no arrowhead sits on a glyph --------
A(r"  \fill[figslate!25] (0,0) circle (0.145);")
A(r"  \fill[figink] (0,0) circle (0.072);")
# Reserved below-left lane: neither label touches the satellite-1 LOS.
A(r"  \node[anchor=north east, inner sep=1pt, font=\small] at (-0.20,-0.20) {$\hat{\bm{p}}$};")
A(r"  \node[anchor=north east, inner sep=1pt, font=\scriptsize, figgray] at (-0.20,-0.65) {receiver};")

for i, ((ang, r, lab, rot), p, lp) in enumerate(zip(SATS, sat_xy, sat_label)):
    A(rf"  \satglyph{{{p[0]:.3f}}}{{{p[1]:.3f}}}{{{rot:.1f}}}")
    font = r"\small" if i == HERO else r"\footnotesize"
    col = "figteal" if i == HERO else "figteal!85"
    A(rf"  \node[font={font}, {col}, inner sep=1pt] at {pt(lp)} {{${lab}$}};")

A(r"""  \node[anchor=north west, align=left, font=\scriptsize, color=figgray,
        text width=32mm] at (-5.20,0.40)
    {\hyphenpenalty=10000\relax Every satellite in the epoch contributes its own
     row, built the same way.};""")

# --- the row strip -----------------------------------------------------------
A(rf"""  \node[anchor=east, font=\small, inner sep=3pt] at ({STRIP_X0 - 0.22:.3f},{0.5 * (CELL_Y0 + CELL_Y1):.3f})
    {{$\bm{{h}}_k^{{\!\top}} =$}};""")
for x0, x1, header, content, role in cell_boxes:
    fill, draw, lw = ROLE[role]
    cx = 0.5 * (x0 + x1)
    A(rf"  \draw[rounded corners=2pt, fill={fill}, draw={draw}, line width={lw}pt] "
      rf"({x0:.3f},{CELL_Y0:.3f}) rectangle ({x1:.3f},{CELL_Y1:.3f});")
    A(rf"  \node[font=\scriptsize, figink, inner sep=1pt] at ({cx:.3f},{0.5 * (CELL_Y0 + CELL_Y1):.3f}) "
      rf"{{{content}}};")
    A(rf"""  \node[font=\scriptsize, color=figgray, anchor=south, align=center, inner sep=2pt]
        at ({cx:.3f},{CELL_Y1 + 0.05:.3f}) {{{header}}};""")

# --- the two annotations under the strip, each with a short leader -----------
A(rf"""  \node[anchor=north, align=center, font=\scriptsize, color=figslate,
        text width=51mm, inner sep=2pt] (posnote) at ({POS_CX:.3f},{CELL_Y0 - 0.34:.3f})
    {{the range \emph{{shortens}} as the antenna moves toward the satellite:
      hence the minus}};
  \draw[-{{Latex[length=1.5mm]}}, figslate!75, line width=0.5pt]
    (posnote.north) to[out=90,in=270] ({POS_CX:.3f},{CELL_Y0 - 0.03:.3f});""")
A(rf"""  \node[anchor=north, align=center, font=\scriptsize, color=figamber!85!figink,
        text width=41mm, inner sep=2pt] (clknote) at ({CLK_CX + 0.10:.3f},{CELL_Y0 - 0.34:.3f})
    {{the clock state is in metres, so this entry is exactly one}};
  \draw[-{{Latex[length=1.5mm]}}, figamber, line width=0.5pt]
    (clknote.north) to[out=90,in=270] ({CLK_CX:.3f},{CELL_Y0 - 0.03:.3f});""")

# --- footer: disclosure + provenance + frame order, one calm gray line -------
A(r"""  \node[anchor=north, align=center, font=\scriptsize, color=figgray,
        text width=122mm] at (0.50,-5.02)
    {Schematic, not to scale: the clock term is a small fraction of the range, drawn
     large enough to see. The line of sight is formed from Earth-centred satellite
     positions, then rotated into the navigation frame, where it becomes the
     $\mathring{\bm{u}}^{n}_{k}$ of the row above.};""")

A(r"\end{tikzpicture}")

BODY = "\n".join(parts)
compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art schematic (illustration/TikZ), NO numeric cache and NO "
                "printed number: nothing in this figure is a measured or simulated "
                "quantity. The chapter's FIGURE-REQUEST specifies a schematic. Drawn "
                "content: a receiver at the origin, four satellites on a screen-space "
                "fan, one line-of-sight ARROW per satellite pointing RECEIVER -> "
                "SATELLITE (Nova's sign constraint from eq:tc-los; reversing them "
                "would invert the sign of the position block and contradict "
                "eq:tc-hrow), the hero satellite's predicted pseudorange decomposed "
                "on a dimension line as geometric range (slate) plus the receiver "
                "clock term (amber) drawn as a LENGTH ALONG THE SAME DIRECTION past "
                "the satellite, and a seven-cell strip mapping eq:tc-hrow onto the "
                "state order of eq:tc-clockstate. The Sagnac correction is "
                "deliberately NOT drawn (its own fieldnote; two frame arguments in "
                "one drawing was excluded by the FIGREQ). The footer names the frame "
                "ORDER only: formed from Earth-centred positions, rotated into the "
                "navigation frame before it meets the state. Scale is disclosed "
                "in-figure. DOMAIN SIGN-OFF OWED: navigation-gps (Nova) on the "
                "line-of-sight direction + range decomposition, sensor-fusion "
                "(Kalman) on the row contents.",
    },
    seed=None,
    params={
        "satellite_screen_angles_deg": [s[0] for s in SATS],
        "satellite_screen_radii_cm": [s[1] for s in SATS],
        "hero_index": HERO,
        "clock_term_drawn_length_cm": CLOCK_LEN,
        "dimension_line_offset_cm": DIM_OFFSET,
        "row_cells_state_order": [c[1].replace("\\\\", " ") for c in CELLS],
        "notation": "the line-of-sight unit vector uses the book's ring accent "
                    "(\\unitv = \\mathring), never a hat -- Kalman's must-fix at "
                    "sign-off -- AND carries its FRAME: the drawn arrow is the "
                    "Earth-centred \\mathring{u}^e_k, the row strip the rotated "
                    "\\mathring{u}^n_k, and the footer names the rotation between them "
                    "(Kalman ruling, 2026-07-29). Bare was not wrong, but a section that "
                    "teaches a frame trap cannot have a drawing with no frame anywhere: "
                    "the trap would be invisible in the one artifact meant to show it. "
                    "sign-off; the hat is reserved for the position ESTIMATE",
        "palette_roles": "slate=filter/geometry, teal=satellite side, amber=receiver "
                         "clock, gray=notes",
        "style_source": "book/figures/tikzstyle.tex",
    },
)
